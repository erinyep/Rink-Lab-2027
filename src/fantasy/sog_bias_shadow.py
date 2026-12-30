"""Shadow challenger for the selected SOG model's volume bias.

The selected ``calibrated_opponent_sog_trial`` beats default on player
SOG MAE but systematically under-predicts volume: over the scored
2026-12-07 to 2026-12-28 frozen releases (121 games, 4,343 matched
player-games) it predicted 6,365.2 shots against 6,710 actual
(actual/predicted = 1.054). Shrunk means can be MAE-optimal while
biased as count means, so this challenger is judged primarily as a
count-mean correction: paired Poisson negative log likelihood and
absolute bias on identical player-games, with MAE reported as a
guardrail rather than the promotion metric (retrospectively the
correction worsens MAE slightly while improving Poisson NLL; that
tradeoff is exactly what prospective evidence must settle).

The shadow is a single derived column on calibrated-model rows of the
frozen public bundle: ``expected_shots_if_plays * 1.04``. The factor is
a conservative shrinkage of the observed 1.054 ratio, pre-registered
here and in ``config/daily_forecast_trial.json`` before any prospective
game is scored. It is not a selectable model row, never enters fantasy
or team totals, and does not change the selected SOG policy. Only
bundles issued after this change carry the column, so every scored
paired game is prospective by construction; legacy bundles contribute
nothing and are never backfilled.

Promotion gate (human review required, never automatic): at least 60
paired games, paired Poisson NLL delta (shadow - base) <= -0.001 per
player-game, and smaller absolute bias than the base model. The
retrospective numbers above are the training rationale for the factor,
not validation evidence.
"""
import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

BASE_MODEL = "calibrated_opponent_sog_trial"
SHADOW_FIELD = "expected_shots_sog_bias_shadow_if_plays"
SHADOW_FACTOR = 1.04
SHADOW_STATUS = "shadow_only_not_selected_not_fantasy"
GATE_PAIRED_GAMES = 60
GATE_NLL_DELTA = -0.001
PAIRED_COLUMNS = (
    "game_id", "player_games", "base_predicted_total",
    "shadow_predicted_total", "actual_total", "base_bias",
    "shadow_bias", "base_mae", "shadow_mae", "base_poisson_nll",
    "shadow_poisson_nll",
)


def shadow_config():
    """The pre-registered shadow specification recorded at issuance."""
    return {
        "status": SHADOW_STATUS,
        "base_model": BASE_MODEL,
        "field": SHADOW_FIELD,
        "factor": SHADOW_FACTOR,
        "gate_paired_games": GATE_PAIRED_GAMES,
        "gate_poisson_nll_delta_max": GATE_NLL_DELTA,
        "gate_requires_smaller_absolute_bias": True,
        "promotion": "human_review_only_no_automatic_promotion",
        "factor_derivation": (
            "Conservative shrinkage of actual/predicted=1.054 for the "
            "selected calibrated SOG model over scored frozen releases "
            "2026-12-07..2026-12-28 (121 games, 4343 player-games, "
            "predicted 6365.2 vs actual 6710). Retrospective rationale "
            "only; prospective paired games are the validation."),
    }


def validate_shadow_config(config):
    """Fail closed if an issue-time config drifts from the registration."""
    expected = shadow_config()
    if not isinstance(config, dict):
        raise ValueError("SOG bias shadow config missing")
    for key in ("status", "base_model", "field", "factor",
                "gate_paired_games", "gate_poisson_nll_delta_max"):
        if config.get(key) != expected[key]:
            raise ValueError(
                f"SOG bias shadow {key} differs from pre-registered "
                f"{expected[key]!r}")
    return expected


def add_sog_bias_shadow(frame, config=None):
    """Add the shadow SOG column to calibrated-model rows only.

    Other model rows get NaN so the shadow can never be mistaken for a
    selectable model mean. The base column is untouched.
    """
    spec = validate_shadow_config(config or shadow_config())
    missing = {"model", "expected_shots_if_plays"} - set(frame)
    if missing:
        raise ValueError(
            "SOG bias shadow needs " + ", ".join(sorted(missing)))
    result = frame.copy()
    base = result["model"].eq(spec["base_model"])
    if not base.any():
        raise ValueError("SOG bias shadow base model absent from bundle")
    means = pd.to_numeric(result.loc[base, "expected_shots_if_plays"],
                          errors="raise")
    if not (np.isfinite(means) & means.gt(0)).all():
        raise ValueError("SOG bias shadow base means must be positive")
    result[SHADOW_FIELD] = np.nan
    result.loc[base, SHADOW_FIELD] = means * spec["factor"]
    return result


def _poisson_nll(mean, actual):
    mean = np.asarray(mean, dtype=float)
    actual = np.asarray(actual, dtype=float)
    if not (np.isfinite(mean) & (mean > 0)).all():
        raise ValueError("Poisson NLL needs positive finite means")
    if not (np.isfinite(actual) & (actual >= 0)).all():
        raise ValueError("Poisson NLL needs nonnegative actuals")
    log_factorial = np.array([math.lgamma(y + 1) for y in actual])
    return mean - actual * np.log(mean) + log_factorial


def paired_game_rows(scored, config=None):
    """One paired row per game from scored frozen projections.

    ``scored`` carries every model row with ``actual_shots`` joined;
    only calibrated-model rows with a positive-TOI appearance and a
    frozen shadow value enter, so base and shadow are compared on
    identical player-games. Legacy bundles without the shadow column
    return an empty frame: no retrospective backfill.
    """
    spec = validate_shadow_config(config or shadow_config())
    if SHADOW_FIELD not in scored:
        return pd.DataFrame(columns=list(PAIRED_COLUMNS))
    frame = scored[scored["model"].eq(spec["base_model"])
                   & scored["actual_shots"].notna()
                   & scored[SHADOW_FIELD].notna()].copy()
    if frame.empty:
        return pd.DataFrame(columns=list(PAIRED_COLUMNS))
    if frame.duplicated(["game_id", "player_id"]).any():
        raise ValueError("Duplicate paired SOG shadow player-game")
    expected = frame["expected_shots_if_plays"] * spec["factor"]
    if not np.allclose(frame[SHADOW_FIELD], expected, rtol=1e-9, atol=1e-9):
        raise ValueError(
            "Frozen SOG shadow values differ from the pre-registered "
            "factor; refusing to score a different challenger")
    frame["_base_nll"] = _poisson_nll(
        frame["expected_shots_if_plays"], frame["actual_shots"])
    frame["_shadow_nll"] = _poisson_nll(
        frame[SHADOW_FIELD], frame["actual_shots"])
    rows = []
    for game_id, group in frame.groupby("game_id"):
        rows.append({
            "game_id": game_id,
            "player_games": len(group),
            "base_predicted_total": float(
                group["expected_shots_if_plays"].sum()),
            "shadow_predicted_total": float(group[SHADOW_FIELD].sum()),
            "actual_total": float(group["actual_shots"].sum()),
            "base_bias": float(
                (group["expected_shots_if_plays"]
                 - group["actual_shots"]).mean()),
            "shadow_bias": float(
                (group[SHADOW_FIELD] - group["actual_shots"]).mean()),
            "base_mae": float(
                (group["expected_shots_if_plays"]
                 - group["actual_shots"]).abs().mean()),
            "shadow_mae": float(
                (group[SHADOW_FIELD] - group["actual_shots"]).abs().mean()),
            "base_poisson_nll": float(group["_base_nll"].mean()),
            "shadow_poisson_nll": float(group["_shadow_nll"].mean()),
        })
    return pd.DataFrame(rows, columns=list(PAIRED_COLUMNS)).sort_values(
        "game_id").reset_index(drop=True)


def summarize_paired(rows):
    """Player-game-weighted paired summary over per-game rows."""
    if rows is None or len(rows) == 0:
        return {"paired_games": 0, "player_games": 0}
    weight = rows["player_games"].astype(float)
    total = float(weight.sum())

    def weighted(column):
        return float((rows[column].astype(float) * weight).sum() / total)

    summary = {
        "paired_games": int(len(rows)),
        "player_games": int(total),
        "base_predicted_total": float(rows["base_predicted_total"].sum()),
        "shadow_predicted_total": float(
            rows["shadow_predicted_total"].sum()),
        "actual_total": float(rows["actual_total"].sum()),
        "base_bias": weighted("base_bias"),
        "shadow_bias": weighted("shadow_bias"),
        "base_mae": weighted("base_mae"),
        "shadow_mae": weighted("shadow_mae"),
        "base_poisson_nll": weighted("base_poisson_nll"),
        "shadow_poisson_nll": weighted("shadow_poisson_nll"),
    }
    summary["mae_delta"] = summary["shadow_mae"] - summary["base_mae"]
    summary["poisson_nll_delta"] = (
        summary["shadow_poisson_nll"] - summary["base_poisson_nll"])
    return summary


def _bootstrap_nll_delta(rows, draws=4000, seed=20261230):
    """Game-cluster percentile interval for the paired NLL delta."""
    if len(rows) < 2:
        return None
    weight = rows["player_games"].to_numpy(dtype=float)
    delta_sum = ((rows["shadow_poisson_nll"] - rows["base_poisson_nll"])
                 .to_numpy(dtype=float) * weight)
    rng = np.random.default_rng(seed)
    samples = []
    for start in range(0, draws, 100):
        size = min(100, draws - start)
        indices = rng.integers(0, len(rows), size=(size, len(rows)))
        samples.extend(
            (delta_sum[indices].sum(axis=1)
             / weight[indices].sum(axis=1)).tolist())
    return np.quantile(samples, [.025, .975]).tolist()


def build_sog_bias_shadow_review(history_dir):
    """Cumulative prospective gate progress from scored postgame folders.

    Reads only ``sog_bias_shadow_paired.csv`` files written by the
    evaluator for bundles that carried the frozen shadow column.
    Duplicate games and changed archived files fail closed, matching
    the winner-model challenger review.
    """
    history_dir = Path(history_dir)
    frames, seen_games, dates = [], set(), []
    for path in sorted(history_dir.glob(
            "postgame_*/sog_bias_shadow_paired.csv")):
        card_path = path.parent / "scorecard.json"
        if card_path.exists():
            card = json.loads(card_path.read_text())
            if card.get("status") != "scored":
                continue
            if path.parent.name != "postgame_" + str(card.get("date")):
                raise ValueError("SOG shadow folder/date mismatch")
            dates.append(card["date"])
        manifest_path = path.parent / "manifest.json"
        if manifest_path.exists():
            expected = json.loads(manifest_path.read_text()).get(
                "files", {}).get("sog_bias_shadow_paired.csv")
            if expected and hashlib.sha256(
                    path.read_bytes()).hexdigest() != expected:
                raise ValueError(
                    "Changed archived SOG shadow scores: " + str(path))
        with path.open(newline="") as handle:
            rows = list(csv.DictReader(handle))
        if not rows:
            continue
        frame = pd.DataFrame(rows)
        for column in PAIRED_COLUMNS:
            frame[column] = pd.to_numeric(frame[column], errors="raise")
        games = set(frame["game_id"].astype(int))
        if seen_games.intersection(games):
            raise ValueError("SOG shadow game repeated across scored dates")
        seen_games.update(games)
        frames.append(frame)
    paired = (pd.concat(frames, ignore_index=True) if frames
              else pd.DataFrame(columns=list(PAIRED_COLUMNS)))
    summary = summarize_paired(paired)
    nll_delta = summary.get("poisson_nll_delta")
    bias_improved = (
        summary["paired_games"] > 0
        and abs(summary["shadow_bias"]) < abs(summary["base_bias"]))
    sample_gate_met = summary["paired_games"] >= GATE_PAIRED_GAMES
    margin_met = bool(
        nll_delta is not None and nll_delta <= GATE_NLL_DELTA
        and bias_improved)
    return {
        "schema_version": 1,
        "status": SHADOW_STATUS,
        "base_model": BASE_MODEL,
        "field": SHADOW_FIELD,
        "factor": SHADOW_FACTOR,
        "dates_scored": sorted(dates),
        **summary,
        "poisson_nll_delta_ci95_game_cluster": _bootstrap_nll_delta(paired),
        "gate": {
            "minimum_paired_games": GATE_PAIRED_GAMES,
            "poisson_nll_delta_max": GATE_NLL_DELTA,
            "requires_smaller_absolute_bias": True,
            "sample_gate_met": sample_gate_met,
            "margin_met": margin_met,
            "promotion_status": (
                "gate_met_human_review_required"
                if sample_gate_met and margin_met
                else "shadow_only_gate_not_met"),
        },
        "note": (
            "Paired identical player-games from frozen bundles carrying "
            "the shadow column; legacy bundles are never backfilled. "
            "MAE is a guardrail, not the promotion metric: shrunk means "
            "can win MAE while under-predicting count volume. No "
            "automatic promotion; selected SOG policy unchanged."),
    }
