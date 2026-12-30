"""Pregame participation-context logging for frozen daily bundles.

The frozen bundle previously recorded only ``selected_for_trial`` and
``selection_reason`` in the public player projections. The lineup audit
fields that explain *how* a selected skater got into the assumed lineup
(published projected lineup vs. last-game heuristic vs. replacement, and
whether he played the team's previous game) stayed in the private inputs,
so postgame scoring could count selected nonparticipants but could not
classify them by any pregame-known context.

This module derives one deterministic, pregame-known label per
player-game and freezes it with the projections. It is deliberately
*not* an actual scratch reason: a healthy scratch, a late injury, and a
coach's decision are indistinguishable at issuance, and no label here
claims otherwise. Cross-tabulating the label with the already-frozen
``injury_status`` and ``roster_source`` fields after the game is what
separates, for example, published-lineup misses from heuristic
replacements who had not played the previous game. No participation
probability is fitted and no selection rule changes.
"""
import numpy as np
import pandas as pd

PARTICIPATION_CONTEXT_FIELD = "participation_context_reason"
PARTICIPATION_CONTEXT_FIELDS = (
    "played_last_team_game",
    "eligible_for_trial",
    "heuristic_selected_for_trial",
    "published_lineup_applied",
    PARTICIPATION_CONTEXT_FIELD,
)
PARTICIPATION_CONTEXT_REASONS = (
    "selected_published_projected_lineup_unconfirmed",
    "selected_heuristic_last_game_appearance",
    "selected_heuristic_replacement_no_last_game",
    "not_selected_excluded_by_saved_injury_label",
    "not_selected_outside_published_projected_lineup",
    "not_selected_missing_model_history",
    "not_selected_outside_trial_lineup",
)
LEGACY_NOT_LOGGED = "not_logged_in_frozen_bundle"


def _truthy(series):
    """Boolean series from native bools or CSV round-tripped strings."""
    if series.dtype == bool:
        return series.fillna(False)
    return series.map(
        lambda value: value is True
        or (isinstance(value, (int, float, np.integer, np.floating))
            and not pd.isna(value) and value == 1)
        or str(value).strip().lower() in {"true", "1", "yes"})


def _column(frame, name, default=False):
    if name in frame:
        return _truthy(frame[name])
    return pd.Series(default, index=frame.index, dtype=bool)


def add_participation_context(frame):
    """Return a copy with the pregame participation-context label added.

    Requires ``selected_for_trial`` and ``selection_reason`` (already in
    every frozen bundle). The lineup-audit fields are optional so older
    in-flight bundles degrade to the heuristic labels instead of failing
    issuance; new bundles carry them explicitly.
    """
    missing = {"selected_for_trial", "selection_reason"} - set(frame)
    if missing:
        raise ValueError(
            "Participation logging needs " + ", ".join(sorted(missing)))
    result = frame.copy()
    selected = _truthy(result["selected_for_trial"])
    published = _column(result, "published_lineup_applied")
    played_last = _column(result, "played_last_team_game")
    selection_reason = result["selection_reason"].fillna("").astype(str)

    reason = pd.Series("not_selected_outside_trial_lineup",
                       index=result.index, dtype=object)
    reason = reason.mask(
        selection_reason.eq("missing_model_history"),
        "not_selected_missing_model_history")
    reason = reason.mask(
        selection_reason.eq("outside_published_projected_lineup"),
        "not_selected_outside_published_projected_lineup")
    reason = reason.mask(
        selection_reason.eq("excluded_by_saved_injury_label"),
        "not_selected_excluded_by_saved_injury_label")
    reason = reason.mask(
        selected & ~played_last,
        "selected_heuristic_replacement_no_last_game")
    reason = reason.mask(
        selected & played_last,
        "selected_heuristic_last_game_appearance")
    # A complete published projected lineup overrides the heuristic, so
    # its label wins over the played-last-game distinction.
    reason = reason.mask(
        selected & published,
        "selected_published_projected_lineup_unconfirmed")
    result[PARTICIPATION_CONTEXT_FIELD] = reason
    return result


def validate_participation_context(frame):
    """Fail closed on unknown labels or selection/label disagreement."""
    if PARTICIPATION_CONTEXT_FIELD not in frame:
        return False
    reasons = frame[PARTICIPATION_CONTEXT_FIELD].fillna("").astype(str)
    unknown = sorted(set(reasons) - set(PARTICIPATION_CONTEXT_REASONS))
    if unknown:
        raise ValueError(
            "Unknown participation context reason: " + ", ".join(unknown))
    selected = _truthy(frame["selected_for_trial"])
    if not (reasons.str.startswith("selected_") == selected).all():
        raise ValueError(
            "Participation context reason disagrees with selected_for_trial")
    # The label is a player-game fact; model rows must not disagree.
    per_player = frame.groupby(["game_id", "player_id"])[
        PARTICIPATION_CONTEXT_FIELD].nunique()
    if not per_player.eq(1).all():
        raise ValueError(
            "Participation context reason differs across models for a "
            "player-game")
    return True


def summarize_selected_nonparticipants(scored):
    """Break selected nonparticipants down by frozen pregame context.

    ``scored`` is one row per forecast player-game (any single model, or
    already de-duplicated) with ``selected_for_trial`` and
    ``actual_toi_minutes`` (missing for nonparticipants). Legacy bundles
    without the logging fields are reported as not logged rather than
    reconstructed after the fact.
    """
    columns = [PARTICIPATION_CONTEXT_FIELD, "injury_status",
               "roster_source", "selected_nonparticipants"]
    if scored.empty:
        return pd.DataFrame(columns=columns)
    frame = scored.copy()
    if PARTICIPATION_CONTEXT_FIELD not in frame:
        frame[PARTICIPATION_CONTEXT_FIELD] = LEGACY_NOT_LOGGED
    for name, default in [("injury_status", "UNKNOWN"),
                          ("roster_source", "unknown")]:
        if name not in frame:
            frame[name] = default
        frame[name] = frame[name].fillna(default)
    absent = frame[_truthy(frame["selected_for_trial"])
                   & frame["actual_toi_minutes"].isna()]
    if absent.empty:
        return pd.DataFrame(columns=columns)
    summary = (absent.groupby(
        [PARTICIPATION_CONTEXT_FIELD, "injury_status", "roster_source"],
        dropna=False).size().rename("selected_nonparticipants")
        .reset_index())
    return summary.sort_values(
        ["selected_nonparticipants", PARTICIPATION_CONTEXT_FIELD],
        ascending=[False, True]).reset_index(drop=True)[columns]
