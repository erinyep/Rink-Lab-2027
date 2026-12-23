"""Paired, game-level evidence from already-scored frozen pregame releases.

No models are fitted or promoted here. Historical evidence is descriptive;
the prospective review window begins when this comparison protocol was added.
Intervals are exploratory percentile bootstrap intervals, not sequentially
valid tests or corrections for comparing multiple challengers.
"""
import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from .kalshi_benchmark import card_market_gate_exclusion

PROSPECTIVE_FROM = "2026-12-21"
CHALLENGERS = ("calibrated_team_trial", "original_player_sum",
               "goal_history_baseline", "walkforward_refit_challenger",
               "market_devigged", "blend_75_25", "blend_50_50")
MARKET = ("market_devigged", "blend_75_25", "blend_50_50")
METRICS = ("brier", "log_loss", "favorite_correct")


def _rows(path):
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def _losses(probability, outcome):
    p, y = float(probability), float(outcome)
    if not math.isfinite(p) or not 0 <= p <= 1 or y not in (0, 1):
        raise ValueError("Invalid archived probability or outcome")
    return ((p-y)**2, -math.log(max(p if y else 1-p, 1e-12)),
            None if p == .5 else float((p > .5) == bool(y)))


def _score(row):
    values = tuple(float(row[k]) if row.get(k) not in (None, "") else None
                   for k in METRICS)
    if any(v is None or not math.isfinite(v) or v < 0 for v in values[:2]):
        raise ValueError("Invalid archived loss")
    if values[0] > 1 or values[2] not in (None, 0, 1):
        raise ValueError("Invalid archived Brier or pick result")
    return values


def _paired_summary(pairs, draws=4000, seed=20261221):
    """One resampled unit per game; keep baseline/challenger paired."""
    pairs = sorted(pairs, key=lambda r: (r[0], r[1]))
    n = len(pairs)
    result = {"games": n, "date_from": pairs[0][0] if n else None,
              "date_through": pairs[-1][0] if n else None,
              "game_ids": [p[1] for p in pairs], "metrics": {}}
    for i, metric in enumerate(METRICS):
        # Pick accuracy excludes ties on either side for a paired comparison.
        valid = [(r[2][i], r[3][i]) for r in pairs
                 if r[2][i] is not None and r[3][i] is not None]
        count = len(valid)
        if not count:
            result["metrics"][metric] = {"games": 0, "baseline": None,
                "challenger": None, "delta": None, "delta_ci95": None}
            continue
        values = np.asarray(valid)
        differences = values[:, 1] - values[:, 0]
        interval = None
        if count >= 2:
            rng = np.random.default_rng(seed)
            # Bounded batches avoid allocating draws x season-size arrays.
            samples = []
            for start in range(0, draws, 100):
                indices = rng.integers(0, count, size=(min(100, draws-start), count))
                samples.extend(differences[indices].mean(axis=1).tolist())
            interval = np.quantile(samples, [.025, .975]).tolist()
        result["metrics"][metric] = {"games": count,
            "baseline": float(values[:, 0].mean()),
            "challenger": float(values[:, 1].mean()),
            "delta": float(differences.mean()), "delta_ci95": interval}
    return result


def build_challenger_review(history_dir):
    """Read only current, scored date folders (never their vintage copies).

The upstream evaluator verifies final outcomes, frozen hashes and pregame
timing. This layer verifies its loss-file hash when present, rejects duplicate
game/model keys, and uses the exact same games for each paired comparison.
Missing challenger rows remain coverage gaps, never imputed predictions.
"""
    pairs = {model: [] for model in CHALLENGERS}
    seen_games, missing, excluded_market_dates = set(), [], {}
    for path in sorted(Path(history_dir).glob("postgame_*/scorecard.json")):
        card = json.loads(path.read_text())
        if card.get("status") != "scored":
            continue
        day = card["date"]
        if path.parent.name != "postgame_" + day:
            raise ValueError("Scorecard folder/date mismatch")
        scores_path = path.parent / "winner_scores.csv"
        if not scores_path.exists():
            missing.append(day)
            continue
        manifest_path = path.parent / "manifest.json"
        if manifest_path.exists():
            expected = json.loads(manifest_path.read_text()).get("files", {}).get("winner_scores.csv")
            if expected and hashlib.sha256(scores_path.read_bytes()).hexdigest() != expected:
                raise ValueError("Changed archived winner scores: " + day)
        scores = {}
        for row in _rows(scores_path):
            key = (row["game_id"], row["model"])
            if key in scores:
                raise ValueError("Duplicate game/model in archived scores")
            if row["model"] == "coin_flip":
                continue
            scores[key] = _score(row)
        reference = {gid: loss for (gid, model), loss in scores.items()
                     if model == "direct_team"}
        if seen_games.intersection(reference):
            raise ValueError("Game repeated across scored dates")
        seen_games.update(reference)
        for model in CHALLENGERS:
            if model in MARKET:
                continue
            for gid, baseline in reference.items():
                if (gid, model) in scores:
                    pairs[model].append((day, gid, baseline, scores[gid, model]))
        market_path = path.parent / "market_paired_scores.csv"
        if not market_path.exists():
            continue
        exclusion = card_market_gate_exclusion(history_dir, card)
        if exclusion:
            excluded_market_dates[day] = exclusion
            continue
        if manifest_path.exists():
            expected = json.loads(manifest_path.read_text()).get("files", {}).get("market_paired_scores.csv")
            if expected and hashlib.sha256(market_path.read_bytes()).hexdigest() != expected:
                raise ValueError("Changed archived market scores: " + day)
        market_seen = set()
        for row in _rows(market_path):
            gid = row["game_id"]
            if gid in market_seen:
                raise ValueError("Duplicate market game")
            market_seen.add(gid)
            if gid not in reference:
                continue
            baseline = _losses(row["direct_team"], row["home_win"])
            if any(abs(a-b) > 1e-9 for a, b in zip(baseline[:2], reference[gid][:2])):
                raise ValueError("Market and model reference scores differ")
            for model in MARKET:
                if row.get(model) not in (None, ""):
                    pairs[model].append((day, gid, baseline,
                                        _losses(row[model], row["home_win"])))
    comparisons = {}
    for model, rows in pairs.items():
        # Preserve the existing pre-registered market trial and its accrued
        # games; the new non-market comparison protocol starts today.
        effective_from = "2026-12-16" if model in MARKET else PROSPECTIVE_FROM
        prospective = _paired_summary([r for r in rows if r[0] >= effective_from])
        brier = prospective["metrics"]["brier"]["delta"]
        logloss = prospective["metrics"]["log_loss"]["delta"]
        minimum = 60 if model in ("blend_75_25", "blend_50_50") else None
        comparisons[model] = {
            "historical_descriptive": _paired_summary(rows),
            "prospective_from": effective_from,
            "prospective": prospective,
            "minimum_paired_games": minimum,
            "sample_gate_met": minimum is not None and prospective["games"] >= minimum,
            "point_estimate_margin_met": brier is not None and brier <= -.005 and logloss <= 0,
            "promotion_status": "challenger_only_human_review_required",
        }
    return {"schema_version": 1, "baseline": "direct_team",
        "prospective_from": PROSPECTIVE_FROM,
        "bootstrap": {"unit": "game", "draws": 4000, "seed": 20261221,
                      "interval": "paired percentile 95%"},
        "missing_loss_file_dates": missing,
        "excluded_market_dates": excluded_market_dates,
        "direct_games_available": len(seen_games), "comparisons": comparisons,
        "note": "Deltas are challenger minus direct-team on identical games. "
                "Negative loss deltas favor the challenger. Historical results "
                "are descriptive; new prospective tracking starts 2026-12-21, "
                "preserving the market trial's 2026-12-16 start. "
                "Intervals are exploratory, not sequentially or multiplicity "
                "adjusted. No automatic promotion. Non-blend sample thresholds "
                "require owner approval; all model policies remain unchanged."}
