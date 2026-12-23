"""Kalshi winner-market benchmark: exact mapping and paired scoring.

Market quotes are a read-only benchmark, never a model input. Capture in
CI is degraded-safe: a missing, ambiguous, live, or rule-changed quote
quarantines that game and is counted, never guessed and never allowed to
block slate publication. Promotion of any market blend challenger requires
at least PROMOTION_GATE_PAIRED_GAMES paired games scored on identical
games plus a pre-registered margin (blend Brier better than direct-team
by >= 0.005 with no log-loss regression).
"""
import math
import json
from datetime import datetime, timezone
from pathlib import Path
import statistics

PROMOTION_GATE_PAIRED_GAMES = 60
PROMOTION_MARGIN_BRIER = 0.005

# NHL abbrev -> Kalshi ticker code, explicit aliases only (no fuzzy match).
TEAM_CODE_ALIASES = {"LAK": "LA", "NJD": "NJ", "SJS": "SJ", "TBL": "TB"}

# Pre-registered paired series, scored on identical games only. Blends are
# fixed direct-team / de-vigged-market weights; no fitted weight.
PAIRED_SERIES = (
    "market_midpoint",
    "market_devigged",
    "direct_team",
    "calibrated",
    "goal_history",
    "player_sum",
    "blend_75_25",
    "blend_50_50",
)


def _parse_time(value):
    if value is None:
        return None
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _float(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _truthy(value):
    return value is True or str(value).strip().lower() in {"true", "1", "yes"}


def devig_pair(midpoint_a, midpoint_b):
    """Normalize two quoted midpoints to fair probabilities summing to 1."""
    a, b = _float(midpoint_a), _float(midpoint_b)
    if a is None or b is None or a <= 0 or b <= 0 or a >= 1 or b >= 1:
        return None, None
    total = a + b
    return a / total, b / total


def expected_event_tickers(date_value, home, away):
    """Exact Kalshi event tickers for one fixture (both team orders)."""
    day = datetime.fromisoformat(str(date_value)[:10]).strftime("%y%b%d").upper()
    home_code = TEAM_CODE_ALIASES.get(home, home)
    away_code = TEAM_CODE_ALIASES.get(away, away)
    return {
        f"KXNHLGAME-{day}{home_code}{away_code}",
        f"KXNHLGAME-{day}{away_code}{home_code}",
    }


def map_games(probabilities, markets, contracts):
    """Exact-fixture mapping with per-game quarantine.

    probabilities: rows with game_id, date, start_time_utc, home, away,
    home_win_probability, away_win_probability, issued_at_utc and optional
    calibrated_*/baseline_*_win_probability.
    markets: normalized snapshot rows (series, ticker, event_ticker,
    yes_bid, yes_ask, quoted_midpoint, spread, sampled_at_utc, ...).
    contracts: ticker -> raw Kalshi market dict (settlement rules).

    Returns (mapped_rows, quarantined) where mapped_rows has one row per
    team for fully mapped games only and quarantined lists
    {game_id, home, away, reason} for every rejected game.
    """
    winner_markets = [m for m in markets if m.get("series") == "KXNHLGAME"]
    mapped, quarantined = [], []
    for game in probabilities:
        game_id = game.get("game_id")
        home, away = game.get("home"), game.get("away")
        reason = None
        rows = []
        try:
            start = _parse_time(game.get("start_time_utc"))
            if start is None:
                raise ValueError("missing_start_time")
            events = expected_event_tickers(game.get("date"), home, away)
            sides = (
                (home, game.get("home_win_probability"),
                 game.get("calibrated_home_win_probability"),
                 game.get("baseline_home_win_probability")),
                (away, game.get("away_win_probability"),
                 game.get("calibrated_away_win_probability"),
                 game.get("baseline_away_win_probability")),
            )
            for team, model_p, calibrated_p, baseline_p in sides:
                code = TEAM_CODE_ALIASES.get(team, team)
                candidates = [
                    m for m in winner_markets
                    if m.get("event_ticker") in events
                    and str(m.get("ticker", "")).endswith("-" + code)
                ]
                if len(candidates) != 1:
                    raise ValueError(
                        "ambiguous_or_missing_market" if candidates
                        else "missing_market")
                quote = candidates[0]
                contract = contracts.get(quote.get("ticker")) or {}
                sampled = _parse_time(quote.get("sampled_at_utc"))
                if sampled is None or sampled >= start:
                    raise ValueError("live_or_untimestamped_quote")
                if "official final result" not in str(
                        contract.get("rules_secondary", "")).lower():
                    raise ValueError("settlement_rules_require_review")
                midpoint = _float(quote.get("quoted_midpoint"))
                if not _truthy(quote.get("two_sided_quote")) \
                        or midpoint is None or not 0 < midpoint < 1:
                    raise ValueError("one_sided_or_invalid_quote")
                if _float(model_p) is None:
                    raise ValueError("missing_model_probability")
                rows.append({
                    "game_id": game_id,
                    "date": game.get("date"),
                    "start_time_utc": game.get("start_time_utc"),
                    "team": team,
                    "is_home": team == home,
                    "ticker": quote.get("ticker"),
                    "contract_title": quote.get("title"),
                    "yes_sub_title": contract.get("yes_sub_title"),
                    "sampled_at_utc": quote.get("sampled_at_utc"),
                    "model_issued_at_utc": game.get("issued_at_utc"),
                    "model_probability": _float(model_p),
                    "calibrated_probability": _float(calibrated_p),
                    "goal_history_probability": _float(baseline_p),
                    "yes_bid": _float(quote.get("yes_bid")),
                    "yes_ask": _float(quote.get("yes_ask")),
                    "quoted_midpoint": midpoint,
                    "spread": _float(quote.get("spread")),
                    "volume": _float(quote.get("volume")),
                    "open_interest": _float(quote.get("open_interest")),
                    "two_sided_quote": True,
                    "minutes_before_puck_drop":
                        (start - sampled).total_seconds() / 60.0,
                    "rules_primary": contract.get("rules_primary"),
                    "rules_secondary": contract.get("rules_secondary"),
                    "market_updated_at": contract.get("updated_time"),
                    "last_trade_time": None,
                    "orderbook_depth": None,
                    "status": "pregame_quote_benchmark_not_model_input",
                })
            home_row = next(r for r in rows if r["is_home"])
            away_row = next(r for r in rows if not r["is_home"])
            fair_home, fair_away = devig_pair(
                home_row["quoted_midpoint"], away_row["quoted_midpoint"])
            if fair_home is None:
                raise ValueError("devig_failed")
            home_row["devigged_probability"] = fair_home
            away_row["devigged_probability"] = fair_away
            for row in rows:
                row["market_minus_model_pp"] = (
                    row["quoted_midpoint"] - row["model_probability"]) * 100
        except ValueError as error:
            reason = str(error)
        if reason:
            quarantined.append({"game_id": game_id, "home": home,
                                "away": away, "reason": reason})
        else:
            mapped.extend(rows)
    return mapped, quarantined


def benchmark_status(mapped, quarantined, games_total, artifact_path=None,
                     sampled_at_utc=None, error=None):
    """Public-safe capture status for docs/status.json (never raises)."""
    games_mapped = len({r["game_id"] for r in mapped})
    spreads = [r["spread"] for r in mapped if r.get("spread") is not None]
    if error:
        status = "degraded_capture_failed"
    elif games_mapped and games_mapped == games_total:
        status = "captured"
    elif games_mapped:
        status = "partial_degraded"
    else:
        status = "degraded_no_games_mapped"
    sampled = sampled_at_utc or (
        max((r["sampled_at_utc"] for r in mapped), default=None))
    return {
        "source": "Kalshi KXNHLGAME public quotes via "
                  "scripts/capture_kalshi_benchmark.py",
        "status": status,
        "benchmark_only_not_model_input": True,
        "games_mapped": games_mapped,
        "games_total": games_total,
        "games_quarantined": len(quarantined),
        "quarantined": quarantined,
        "median_spread": statistics.median(spreads) if spreads else None,
        "sampled_at_utc": sampled,
        "artifact_path": artifact_path,
        "promotion_gate_paired_games": PROMOTION_GATE_PAIRED_GAMES,
        "error": error,
    }


def discover_benchmark(history_dir, target_date):
    """Benchmark directory for a date, or None (never backfills).

    Prefers the exact kalshi_benchmark_<date> directory; otherwise the
    latest timestamped same-date suffix, deterministically.
    """
    history_dir = Path(history_dir)
    exact = history_dir / f"kalshi_benchmark_{target_date}"
    if (exact / "winner_benchmark.csv").is_file():
        return exact
    candidates = sorted(
        p for p in history_dir.glob(f"kalshi_benchmark_{target_date}_*")
        if (p / "winner_benchmark.csv").is_file())
    return candidates[-1] if candidates else None


def benchmark_gate_exclusion(benchmark_dir):
    """Inspect the saved capture manifest, never infer gate eligibility from a path suffix.

    A late/reference-only capture may be scored descriptively but cannot contribute
    to the prospective market trial. Missing or malformed provenance is not evidence
    of gate eligibility.
    """
    manifest = Path(benchmark_dir) / "manifest.json"
    try:
        metadata = json.loads(manifest.read_text())
    except (OSError, ValueError):
        return "missing_or_invalid_benchmark_manifest"
    if not isinstance(metadata, dict):
        return "missing_or_invalid_benchmark_manifest"
    if _truthy(metadata.get("excluded_from_gate")):
        return "capture_manifest_excluded_from_gate"
    if str(metadata.get("capture_label", "")).startswith("late"):
        return "late_reference_capture"
    return None


def card_market_gate_exclusion(history_dir, card):
    """Honor provenance on both new and already-published scorecards.

    Do not rewrite archived scorecards or re-discover another capture: use precisely
    the benchmark path recorded when the scorecard was built.
    """
    market = card.get("market_benchmark") or {}
    if _truthy(market.get("excluded_from_gate")):
        return market.get("gate_exclusion_reason") or "scorecard_excluded_from_gate"
    ref = market.get("benchmark_path")
    if not ref:
        # Older synthetic/local scorecards may have no recorded provenance.
        return None
    name = Path(ref).name
    day = str(card.get("date", ""))
    prefix = f"kalshi_benchmark_{day}"
    if name != prefix and not name.startswith(prefix + "_"):
        return "invalid_benchmark_path"
    return benchmark_gate_exclusion(Path(history_dir) / name)


def paired_probabilities(benchmark_rows, outcomes):
    """Home-win probabilities per series on identical games only.

    benchmark_rows: winner_benchmark rows (both teams per game).
    outcomes: game_id -> {home, home_win (0/1), player_sum_home_probability}.
    A game contributes only when every pre-registered series is present;
    otherwise it is excluded from all series (identical-games rule).
    Returns list of per-game dicts with home_win and one key per series.
    """
    by_game = {}
    for row in benchmark_rows:
        by_game.setdefault(str(row.get("game_id")), []).append(row)
    paired = []
    for game_id, rows in sorted(by_game.items()):
        outcome = outcomes.get(game_id) or outcomes.get(_int_or_none(game_id))
        if outcome is None or len(rows) != 2:
            continue
        home_rows = [r for r in rows
                     if str(r.get("team")) == str(outcome.get("home"))]
        if len(home_rows) != 1:
            continue
        home = home_rows[0]
        away = next(r for r in rows if r is not home)
        midpoint = _float(home.get("quoted_midpoint"))
        devigged = _float(home.get("devigged_probability"))
        if devigged is None:
            devigged, _ = devig_pair(midpoint, away.get("quoted_midpoint"))
        direct = _float(home.get("model_probability"))
        series = {
            "market_midpoint": midpoint,
            "market_devigged": devigged,
            "direct_team": direct,
            "calibrated": _float(home.get("calibrated_probability")),
            "goal_history": _float(home.get("goal_history_probability")),
            "player_sum": _float(outcome.get("player_sum_home_probability")),
        }
        if direct is not None and devigged is not None:
            series["blend_75_25"] = 0.75 * direct + 0.25 * devigged
            series["blend_50_50"] = 0.50 * direct + 0.50 * devigged
        if any(series.get(name) is None
               or not 0 <= series[name] <= 1 for name in PAIRED_SERIES):
            continue
        paired.append({"game_id": game_id,
                       "home_win": int(outcome["home_win"]), **series})
    return paired


def _int_or_none(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def score_paired(paired):
    """Brier / log-loss / favorite accuracy per series, games always shown."""
    metrics = {}
    for name in PAIRED_SERIES:
        if not paired:
            metrics[name] = {"games": 0, "brier": None, "log_loss": None,
                             "favorite_accuracy": None}
            continue
        brier, log_loss, favorites = [], [], []
        for game in paired:
            p, y = game[name], game["home_win"]
            brier.append((p - y) ** 2)
            log_loss.append(-math.log(min(max(p if y else 1 - p, 1e-12), 1.0)))
            if p != 0.5:
                favorites.append(float((p > 0.5) == bool(y)))
        metrics[name] = {
            "games": len(paired),
            "brier": sum(brier) / len(brier),
            "log_loss": sum(log_loss) / len(log_loss),
            "favorite_accuracy": (sum(favorites) / len(favorites)
                                  if favorites else None),
        }
    return metrics


def promotion_gate_progress(paired_games):
    """Gate state for reporting; promotion itself stays a human decision."""
    return {
        "paired_games": paired_games,
        "promotion_gate_paired_games": PROMOTION_GATE_PAIRED_GAMES,
        "gate_met": paired_games >= PROMOTION_GATE_PAIRED_GAMES,
        "pre_registered_margin": (
            f"blend Brier better than direct_team by "
            f">={PROMOTION_MARGIN_BRIER} with no log-loss regression"),
    }
