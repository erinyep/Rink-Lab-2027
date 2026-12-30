#!/usr/bin/env python3
"""Phase 3 postgame scoring helpers.

Orchestrates scoring a saved pregame frozen bundle against official final
boxscores and publishing a dated public scorecard under
``docs/history/postgame_<date>/``. The heavy scoring math stays in
``evaluate_public_daily.py`` / ``evaluate_daily_forecasts.py``; this module
handles date resolution, bundle discovery, targeted actuals acquisition,
team-probability recovery from git history (``docs/team-model/`` is
overwritten by the next issue), scorecard summarisation, the permanent
scoreboard, and the publish allowlist.

Privacy boundary: public NHL data only. No ESPN credentials, raw ESPN
snapshots, or fantasy roster detail are read or published here.
"""
import argparse
import csv
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import ssl
import subprocess
import sys
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.fantasy.challenger_review import build_challenger_review  # noqa: E402
from src.fantasy.sog_bias_shadow import build_sog_bias_shadow_review  # noqa: E402
from src.fantasy.model_scoreboard import render_model_scoreboard_html  # noqa: E402
from src.fantasy.kalshi_benchmark import (  # noqa: E402
    discover_benchmark, paired_probabilities, promotion_gate_progress,
    benchmark_gate_exclusion, card_market_gate_exclusion,
    score_paired)
EASTERN = ZoneInfo("America/New_York")
SEASON_ID = 20262027

ALLOWED_PREFIX = "docs/history/postgame_"
ALLOWED_EXACT = {
    "docs/history/postgame_index.json",
    "docs/history/postgame_scoreboard.json",
    "docs/model-scoreboard/index.html",
    "docs/surprise/index.html",
    "docs/surprise/review.json",
}


def _fetch_json(url):
    request = Request(url, headers={"User-Agent": "Rink-Lab/0.1",
                                    "Accept": "application/json"})
    try:
        import truststore
        context = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except ImportError:
        context = ssl.create_default_context()
    # The NHL API occasionally truncates chunked responses; a bounded retry
    # keeps a transient read failure from failing the whole scorecard.
    last_error = None
    for _ in range(3):
        try:
            with urlopen(request, timeout=60, context=context) as response:
                return response.read()
        except Exception as error:  # noqa: BLE001 - re-raised after retries
            last_error = error
    raise last_error


def sha256_bytes(payload):
    return hashlib.sha256(payload).hexdigest()


def sha256_file(path):
    return sha256_bytes(Path(path).read_bytes())


TERMINAL_POSTGAME_STATUSES = {
    "scored", "skipped_no_games", "no_saved_forecast"}


def _index_entries(index):
    """{date: status} from a postgame_index list, ignoring bad rows."""
    entries = {}
    if isinstance(index, list):
        for row in index:
            if isinstance(row, dict) and row.get("date"):
                try:
                    entries[date.fromisoformat(str(row["date"]))] = \
                        row.get("status")
                except ValueError:
                    continue
    return entries


def resolve_target(event_name, date_input="", today=None, index=None):
    """Resolve {date, proceed, reason} for a postgame run.

    A manual dispatch naming a date scores exactly that date. A
    scheduled (or blank manual) run catches up the oldest missing
    date after the latest indexed date, through yesterday Eastern:
    with a single daily cron, a run delayed past midnight used to
    target the new yesterday and skip the missed date permanently
    (Dec. 27, 2026). Gaps before the latest indexed date are left
    alone (e.g. Dec. 13 was never issued). When yesterday is already
    indexed terminal, proceed is False so backup crons no-op instead
    of re-scoring. A pending_games yesterday is retried. Missing or
    unreadable index falls back to yesterday, as before.

    Postgame scoring only makes sense for a completed Eastern date,
    so a target date that is today or in the future is rejected
    rather than scoring unfinished games as finals.
    """
    today = today or datetime.now(EASTERN).date()
    yesterday = today - timedelta(days=1)
    if event_name == "workflow_dispatch" and str(date_input).strip():
        target = date.fromisoformat(str(date_input).strip())
        if target >= today:
            raise ValueError(
                f"Postgame target {target} is not a completed Eastern "
                f"date (today is {today})")
        return {"date": target.isoformat(), "proceed": True,
                "reason": "manual_date"}
    entries = _index_entries(index)
    if not entries:
        return {"date": yesterday.isoformat(), "proceed": True,
                "reason": "yesterday_no_index"}
    latest = max(entries)
    if latest < yesterday:
        return {"date": (latest + timedelta(days=1)).isoformat(),
                "proceed": True, "reason": "catchup_oldest_missing"}
    if entries.get(yesterday) in TERMINAL_POSTGAME_STATUSES:
        return {"date": yesterday.isoformat(), "proceed": False,
                "reason": "already_indexed"}
    return {"date": yesterday.isoformat(), "proceed": True,
            "reason": "yesterday_pending_or_unindexed"}


def resolve_target_date(event_name, date_input="", today=None, index=None):
    """Target date only; see resolve_target for catch-up semantics."""
    return resolve_target(event_name, date_input, today, index)["date"]


def discover_bundles(frozen_root, target_date):
    """Saved pregame issues for a date, oldest first.

    Bundle directories are named ``daily_<date>_<issue timestamp>Z`` and
    carry a manifest with ``released_at_utc``; the manifest date must match
    the target so a misnamed directory is never scored as another date.
    """
    frozen_root = Path(frozen_root)
    found = []
    if not frozen_root.is_dir():
        return found
    for bundle in sorted(frozen_root.glob(f"daily_{target_date}_*")):
        manifest_path = bundle / "manifest.json"
        if not bundle.is_dir() or not manifest_path.is_file():
            continue
        manifest = json.loads(manifest_path.read_text())
        if manifest.get("date") != target_date:
            continue
        found.append({
            "path": str(bundle),
            "name": bundle.name,
            "released_at_utc": manifest.get("released_at_utc"),
            "games": manifest.get("games"),
            "pregame_games": manifest.get("pregame_games"),
            "manifest_sha256": sha256_file(manifest_path),
        })
    found.sort(key=lambda item: (item["released_at_utc"] or "", item["name"]))
    return found


def team_model_for_date(team_dir, target_date):
    """Return the team-model directory if it still holds the target date."""
    team_dir = Path(team_dir)
    manifest_path = team_dir / "manifest.json"
    if not manifest_path.is_file():
        return None
    manifest = json.loads(manifest_path.read_text())
    if manifest.get("date") != target_date:
        return None
    if not (team_dir / "team_win_probabilities.csv").is_file():
        return None
    return str(team_dir)


def recover_team_model_from_git(target_date, out_dir, repo_root=ROOT):
    """Recover an overwritten docs/team-model release from git history.

    ``docs/team-model/`` holds only the latest issue, so scoring an older
    date (or scoring after today's issue) needs the historical version.
    Searches commits touching the manifest for one whose date matches and
    extracts that tree's team-model files. Returns the output path or None.
    """
    repo_root = Path(repo_root)
    log = subprocess.run(
        ["git", "-C", str(repo_root), "log", "--all", "--format=%H",
         "--", "docs/team-model/manifest.json"],
        capture_output=True, text=True)
    if log.returncode != 0:
        return None
    for commit in log.stdout.split():
        show = subprocess.run(
            ["git", "-C", str(repo_root), "show",
             f"{commit}:docs/team-model/manifest.json"],
            capture_output=True, text=True)
        if show.returncode != 0:
            continue
        try:
            manifest = json.loads(show.stdout)
        except json.JSONDecodeError:
            continue
        if manifest.get("date") != target_date:
            continue
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        for name in manifest.get("files", {}):
            blob = subprocess.run(
                ["git", "-C", str(repo_root), "show",
                 f"{commit}:docs/team-model/{name}"],
                capture_output=True)
            if blob.returncode == 0:
                (out_dir / name).write_bytes(blob.stdout)
        (out_dir / "manifest.json").write_text(show.stdout)
        if (out_dir / "team_win_probabilities.csv").is_file():
            return str(out_dir)
        return None
    return None


def parse_schedule_games(payload, target_date, season_id=SEASON_ID):
    if not isinstance(payload.get("gameWeek"), list):
        raise ValueError("Malformed NHL schedule response")
    games = []
    for day in payload["gameWeek"]:
        if day.get("date") != target_date:
            continue
        for game in day.get("games", []):
            if game.get("season") != season_id or game.get("gameType") != 2:
                continue
            games.append({
                "game_id": game.get("id"),
                "away": game.get("awayTeam", {}).get("abbrev"),
                "home": game.get("homeTeam", {}).get("abbrev"),
                "start_time_utc": game.get("startTimeUTC"),
                "game_state": game.get("gameState"),
            })
    games.sort(key=lambda g: g["start_time_utc"] or "")
    return games


def acquire_actuals(target_date, out_dir, fetcher=_fetch_json):
    """Download only the target date's schedule + final boxscores.

    Unlike acquire_current_game_history.py (whole season, for training),
    postgame scoring needs one date. Unfinished/postponed games are listed
    as pending, never scored as finals.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    schedule_url = f"https://api-web.nhle.com/v1/schedule/{target_date}"
    payload = fetcher(schedule_url)
    games = parse_schedule_games(json.loads(payload), target_date)
    sources = []
    finals, pending = [], []
    for game in games:
        if game["game_state"] not in ("OFF", "FINAL"):
            pending.append(game)
            continue
        url = (f"https://api-web.nhle.com/v1/gamecenter/"
               f"{game['game_id']}/boxscore")
        box_payload = fetcher(url)
        box = json.loads(box_payload)
        if (box.get("id") != game["game_id"] or box.get("season") != SEASON_ID
                or box.get("gameType") != 2
                or box.get("gameState") not in ("OFF", "FINAL")
                or box.get("gameDate") != target_date):
            raise ValueError(f"Invalid final boxscore for game {game['game_id']}")
        name = f"boxscore_{game['game_id']}.json"
        (out_dir / name).write_bytes(box_payload)
        sources.append({"file": name, "url": url,
                        "sha256": sha256_bytes(box_payload)})
        finals.append(game)
    metadata = {
        "season_id": SEASON_ID,
        "game_type": 2,
        "target_date": target_date,
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "schedule_url": schedule_url,
        "games_scheduled": len(games),
        "final_games": len(finals),
        "pending_games": pending,
        "sources": sources,
    }
    (out_dir / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    metadata["actuals_sha256"] = sha256_bytes(
        "".join(sorted(s["sha256"] for s in sources)).encode())
    return metadata


def _read_csv_rows(path):
    path = Path(path)
    if not path.is_file():
        return []
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def _float(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def blend_starter_brier(bundle_dir, actuals_dir):
    """Multiclass Brier for the projected-goalie blend challenger.

    Returns None when the frozen bundle predates blend columns or no
    team-game has a complete blend. An actual starter missing from the
    candidate set counts as an omitted class with probability zero, the
    same convention as score_goalies for the provisional shares.
    """
    projections = _read_csv_rows(Path(bundle_dir) / "goalie_projections.csv")
    if not projections or "start_share_projected_blend_trial" not in projections[0]:
        return None
    actuals = _read_csv_rows(Path(actuals_dir) / "goalie_game_stats.csv")
    starters = {}
    for row in actuals:
        if str(row.get("starter")).lower() in ("true", "1"):
            starters[(row["game_id"], row["team"])] = row["player_id"]
    # One row per candidate: blend columns repeat across goalie models.
    candidates = {}
    for row in projections:
        if row.get("issue_timing") != "pregame":
            continue
        key = (row["game_id"], row["team"], row["player_id"])
        candidates.setdefault(key, row)
    groups = {}
    for (game_id, team, _), row in candidates.items():
        groups.setdefault((game_id, team), []).append(row)
    losses, scored, represented = [], 0, 0
    for (game_id, team), rows in sorted(groups.items()):
        starter = starters.get((game_id, team))
        probs = [_float(r.get("start_share_projected_blend_trial")) for r in rows]
        if starter is None or any(p is None for p in probs):
            continue
        if not math.isclose(sum(probs), 1.0, abs_tol=1e-6):
            continue
        target = [1.0 if r["player_id"] == starter else 0.0 for r in rows]
        omitted = 0.0 if any(target) else 1.0
        losses.append(sum((p - y) ** 2 for p, y in zip(probs, target)) + omitted)
        scored += 1
        represented += int(any(target))
    if not scored:
        return None
    return {"team_games_scored": scored,
            "actual_starter_in_candidates": represented,
            "brier": sum(losses) / len(losses)}


def market_paired_scoring(target_date, evaluate_dir, history_dir=None):
    """Paired market/model scoring for one date, identical games only.

    Joins the frozen Kalshi benchmark for the date (if any) with final
    outcomes and player-sum probabilities from team_games.csv. A date
    with no benchmark contributes no market score; historical prices are
    never backfilled. Returns (summary, paired_rows).
    """
    history_dir = Path(history_dir) if history_dir else ROOT / "docs/history"
    benchmark_dir = discover_benchmark(history_dir, target_date)
    if benchmark_dir is None:
        return {"status": "no_benchmark", "paired_games": 0,
                "metrics": {}, **promotion_gate_progress(0)}, []
    outcomes = {}
    for row in _read_csv_rows(Path(evaluate_dir) / "team_games.csv"):
        home_score, away_score = _float(row.get("home_score")), _float(row.get("away_score"))
        if home_score is None or away_score is None or home_score == away_score:
            continue
        outcomes[str(row["game_id"])] = {
            "home": row["home"],
            "home_win": int(home_score > away_score),
            "player_sum_home_probability":
                _float(row.get("original_home_probability")),
        }
    benchmark_rows = _read_csv_rows(benchmark_dir / "winner_benchmark.csv")
    paired = paired_probabilities(benchmark_rows, outcomes)
    exclusion = benchmark_gate_exclusion(benchmark_dir)
    eligible = 0 if exclusion else len(paired)
    summary = {
        **promotion_gate_progress(eligible),
        "status": "scored" if paired else "no_paired_games",
        "benchmark_path": f"docs/history/{benchmark_dir.name}",
        "benchmark_games": len({r.get("game_id") for r in benchmark_rows}),
        "paired_games": len(paired),
        "metrics": score_paired(paired),
        "gate_eligible_paired_games": eligible,
        "excluded_from_gate": bool(exclusion),
        "gate_exclusion_reason": exclusion,
        "note": "Identical games only; blends are fixed direct-team / "
                "de-vigged-market weights. Market is a benchmark, not "
                "a model input.",
    }
    return summary, paired


def summarize_scorecard(target_date, bundle, evaluate_dir, actuals_meta,
                        team_model_status, earlier_issues=(), history_dir=None):
    """Build the machine-readable scorecard from evaluate_public_daily output."""
    evaluate_dir = Path(evaluate_dir)
    winners = {r["model"]: r for r in _read_csv_rows(evaluate_dir / "winner_metrics.csv")}
    player_metrics = _read_csv_rows(evaluate_dir / "player_metrics.csv")
    coverage_rows = _read_csv_rows(evaluate_dir / "coverage.csv")
    coverage = coverage_rows[0] if coverage_rows else {}
    starter_rows = [r for r in _read_csv_rows(evaluate_dir / "goalie_starter_scores.csv")
                    if r.get("scoring_status") == "scored"]
    # Provisional starter Brier: one model row per team-game; average the
    # baseline model's rows so challenger models do not double-count.
    baseline_starters = [r for r in starter_rows
                         if r.get("model") == "goalie_history_baseline"] or starter_rows
    starter_brier = None
    if baseline_starters:
        values = [_float(r.get("brier_score")) for r in baseline_starters]
        values = [v for v in values if v is not None]
        if values:
            starter_brier = sum(values) / len(values)
    selected_played = None
    scored_rows = _read_csv_rows(evaluate_dir / "player_projections_scored.csv")
    if scored_rows:
        selected = {(r["game_id"], r["player_id"]) for r in scored_rows
                    if str(r.get("selected_for_trial")).lower() in ("true", "1")}
        selected_played = len({(r["game_id"], r["player_id"]) for r in scored_rows
                               if (r["game_id"], r["player_id"]) in selected
                               and _float(r.get("actual_toi_minutes")) is not None})
    actual_participants = _float(coverage.get("actual_participants"))
    market_benchmark, _paired = market_paired_scoring(
        target_date, evaluate_dir, history_dir=history_dir)
    return {
        "schema_version": 1,
        "date": target_date,
        "status": "scored",
        "bundle": bundle,
        "earlier_issues_same_date": list(earlier_issues),
        "team_model_status": team_model_status,
        "actuals": {
            "final_games": actuals_meta.get("final_games"),
            "pending_games": actuals_meta.get("pending_games", []),
            "actuals_sha256": actuals_meta.get("actuals_sha256"),
            "source": "NHL public API final boxscores + landing scoring summary",
        },
        "winner_metrics": {
            model: {
                "games": _float(row.get("games")),
                "brier": _float(row.get("brier")),
                "log_loss": _float(row.get("log_loss")),
                "favorite_accuracy": _float(row.get("favorite_accuracy")),
                "goal_mae": _float(row.get("goal_mae")),
                "predicted_goals": _float(row.get("predicted_goals")),
                "actual_goals": _float(row.get("actual_goals")),
            } for model, row in sorted(winners.items())
        },
        "player_metrics": [
            {"model": r["model"], "category": r["category"],
             "rows": _float(r.get("rows")), "mae": _float(r.get("mae")),
             "bias": _float(r.get("bias")),
             "predicted_total": _float(r.get("predicted_total")),
             "actual_total": _float(r.get("actual_total"))}
            for r in player_metrics
        ],
        "coverage": {
            "games": _float(coverage.get("games")),
            "actual_participants": actual_participants,
            "modeled_participants": _float(coverage.get("modeled_participants")),
            "unmodeled_participants": _float(coverage.get("unmodeled_participants")),
            "selected_player_games": _float(coverage.get("selected_player_games")),
            "selected_nonparticipants": _float(coverage.get("selected_nonparticipants")),
            "selected_played": selected_played,
            "played_not_selected": (
                int(actual_participants - selected_played)
                if actual_participants is not None and selected_played is not None
                else None),
        },
        "market_benchmark": market_benchmark,
        "goalie_starters": {
            "provisional_brier": starter_brier,
            "team_games_scored": len(baseline_starters),
        },
    }


def actuals_only_scorecard(target_date, actuals_meta, status, note):
    return {
        "schema_version": 1,
        "date": target_date,
        "status": status,
        "note": note,
        "bundle": None,
        "earlier_issues_same_date": [],
        "team_model_status": "not_applicable",
        "actuals": {
            "final_games": actuals_meta.get("final_games"),
            "pending_games": actuals_meta.get("pending_games", []),
            "actuals_sha256": actuals_meta.get("actuals_sha256"),
            "source": "NHL public API final boxscores",
        },
        "winner_metrics": {},
        "market_benchmark": {"status": "no_benchmark", "paired_games": 0,
                             "metrics": {}, **promotion_gate_progress(0)},
        "player_metrics": [],
        "coverage": {},
        "goalie_starters": {},
    }


def _fmt(value, digits=3):
    return "—" if value is None else f"{value:.{digits}f}"


def render_summary_markdown(scorecard):
    date = scorecard["date"]
    lines = [f"# Postgame scorecard — {date}", ""]
    if scorecard["status"] != "scored":
        lines += [f"Status: **{scorecard['status']}**. {scorecard.get('note', '')}",
                  "",
                  f"Final games: {scorecard['actuals'].get('final_games')}. "
                  "No forecast was reconstructed for this date.", ""]
        return "\n".join(lines)
    bundle = scorecard["bundle"] or {}
    lines += [
        f"Scored frozen pregame issue `{bundle.get('name')}` "
        f"(released {bundle.get('released_at_utc')}) against official final "
        "boxscores. Player means are conditional on playing; raw direct-team "
        "probabilities are selected, calibration/goal-history/blend remain "
        "challengers.",
        "",
        "## Team win probabilities",
        "",
        "| Model | Games | Brier | Log loss | Favorite acc. | Goal MAE | Pred goals | Actual goals |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for model, m in scorecard["winner_metrics"].items():
        lines.append(
            f"| {model} | {_fmt(m['games'], 0)} | {_fmt(m['brier'])} | "
            f"{_fmt(m['log_loss'])} | {_fmt(m['favorite_accuracy'])} | "
            f"{_fmt(m['goal_mae'])} | {_fmt(m['predicted_goals'], 1)} | "
            f"{_fmt(m['actual_goals'], 0)} |")
    if scorecard["team_model_status"] != "scored":
        lines += ["", f"Team-model status: {scorecard['team_model_status']} — "
                      "direct/calibrated/goal-history rows may be absent."]
    market = scorecard.get("market_benchmark") or {}
    lines += ["", "## Market benchmark (paired, identical games only)", ""]
    if market.get("paired_games"):
        if market.get("excluded_from_gate"):
            lines += ["Reference-only capture, excluded from the prospective promotion gate: " +
                      str(market.get("gate_exclusion_reason")), ""]
        lines += [
            f"Kalshi benchmark `{market.get('benchmark_path')}`: "
            f"{market['paired_games']} paired games. Blends are fixed "
            "direct-team / de-vigged-market weights; market prices are a "
            "benchmark, not a model input. Promotion gate: "
            f"{market.get('promotion_gate_paired_games')} paired games "
            f"({market.get('pre_registered_margin')}).",
            "",
            "| Series | Games | Brier | Log loss | Favorite acc. |",
            "|---|---:|---:|---:|---:|",
        ]
        for series, m in market["metrics"].items():
            lines.append(
                f"| {series} | {_fmt(m['games'], 0)} | {_fmt(m['brier'])} | "
                f"{_fmt(m['log_loss'])} | {_fmt(m['favorite_accuracy'])} |")
    else:
        lines.append(
            "No paired market score for this date "
            f"(status: {market.get('status', 'no_benchmark')}); historical "
            "prices are never backfilled.")
    lines += ["", "## Skaters (selected vs default)", "",
              "| Category | Model | Rows | MAE | Bias | Pred total | Actual total |",
              "|---|---|---:|---:|---:|---:|---:|"]
    focus = {"shots": {"calibrated_opponent_sog_trial", "default"},
             "toi_minutes": {"usage_toi_only_trial", "default"}}
    for row in scorecard["player_metrics"]:
        if row["model"] in focus.get(row["category"], {"default"}):
            lines.append(
                f"| {row['category']} | {row['model']} | {_fmt(row['rows'], 0)} | "
                f"{_fmt(row['mae'])} | {_fmt(row['bias'])} | "
                f"{_fmt(row['predicted_total'], 1)} | {_fmt(row['actual_total'], 1)} |")
    cov = scorecard["coverage"]
    lines += ["", "## Coverage", "",
              f"- Actual participants: {_fmt(cov.get('actual_participants'), 0)}; "
              f"modeled: {_fmt(cov.get('modeled_participants'), 0)}; "
              f"unmodeled: {_fmt(cov.get('unmodeled_participants'), 0)}",
              f"- Selected player-games: {_fmt(cov.get('selected_player_games'), 0)}; "
              f"selected who did not play: {_fmt(cov.get('selected_nonparticipants'), 0)}; "
              f"played but not selected: {_fmt(cov.get('played_not_selected'), 0)}",
              "", "## Goalie starters", ""]
    starters = scorecard["goalie_starters"]
    lines.append(f"- Provisional-share Brier: {_fmt(starters.get('provisional_brier'))} "
                 f"over {_fmt(starters.get('team_games_scored'), 0)} team-games")
    blend = starters.get("projected_blend_trial")
    if blend:
        lines.append(f"- Projected-goalie blend challenger Brier: {_fmt(blend['brier'])} "
                     f"over {blend['team_games_scored']} team-games")
    else:
        lines.append("- Projected-goalie blend challenger: not in this frozen bundle")
    if scorecard["earlier_issues_same_date"]:
        lines += ["", "Earlier same-date issues preserved and not scored here: "
                  + ", ".join(i["name"] for i in scorecard["earlier_issues_same_date"])]
    lines += ["", "Machine-readable detail: `scorecard.json` plus the CSV "
                  "files from the evaluation. `manifest.json` records hashes.", ""]
    return "\n".join(lines)


def finalize_scorecard_manifest(folder):
    """Hash final staged bytes after summary rewrites and paired CSV creation.

    Retain the evaluator's provenance, but do not reuse an obsolete README hash
    or omit the scorecard/benchmark artifacts. Historical vintages are untouched.
    """
    folder = Path(folder)
    path = folder / "manifest.json"
    manifest = json.loads(path.read_text()) if path.exists() else {}
    manifest["files"] = {file.name: sha256_file(file) for file in sorted(folder.iterdir())
                         if file.is_file() and file.name != "manifest.json"}
    manifest["postgame_scoring_code_sha256"] = sha256_file(Path(__file__))
    path.write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def build_scoreboard(history_dir):
    """Aggregate every published postgame scorecard into index + scoreboard."""
    history_dir = Path(history_dir)
    cards = []
    for path in sorted(history_dir.glob("postgame_*/scorecard.json")):
        try:
            cards.append(json.loads(path.read_text()))
        except json.JSONDecodeError:
            continue
    cards.sort(key=lambda c: c["date"])
    index = [{"date": c["date"], "status": c["status"],
              "path": f"postgame_{c['date']}/"} for c in cards]
    scored = [c for c in cards if c["status"] == "scored"]

    def aggregate(subset):
        models = {}
        for card in subset:
            for model, m in card.get("winner_metrics", {}).items():
                if m.get("brier") is None or not m.get("games"):
                    continue
                entry = models.setdefault(model, {"games": 0, "_brier": 0.0,
                                                  "_log": 0.0, "_fav": 0.0})
                entry["games"] += m["games"]
                entry["_brier"] += m["brier"] * m["games"]
                if m.get("log_loss") is not None:
                    entry["_log"] += m["log_loss"] * m["games"]
                if m.get("favorite_accuracy") is not None:
                    entry["_fav"] += m["favorite_accuracy"] * m["games"]
        return {model: {"games": e["games"],
                        "brier": e["_brier"] / e["games"],
                        "log_loss": e["_log"] / e["games"],
                        "favorite_accuracy": e["_fav"] / e["games"]}
                for model, e in sorted(models.items())}

    def rolling(days):
        if not scored:
            return {}
        latest = date.fromisoformat(scored[-1]["date"])
        return aggregate([c for c in scored
                          if (latest - date.fromisoformat(c["date"])).days < days])

    all_market_cards = [c for c in scored
                        if (c.get("market_benchmark") or {}).get("paired_games")]
    exclusions = {c["date"]: reason for c in all_market_cards
                  if (reason := card_market_gate_exclusion(history_dir, c))}
    market_cards = [c for c in all_market_cards if c["date"] not in exclusions]
    market_totals = {}
    for card in market_cards:
        for series, m in card["market_benchmark"]["metrics"].items():
            if m.get("brier") is None or not m.get("games"):
                continue
            entry = market_totals.setdefault(
                series, {"games": 0, "_brier": 0.0, "_log": 0.0, "_fav": 0.0})
            entry["games"] += m["games"]
            entry["_brier"] += m["brier"] * m["games"]
            if m.get("log_loss") is not None:
                entry["_log"] += m["log_loss"] * m["games"]
            if m.get("favorite_accuracy") is not None:
                entry["_fav"] += m["favorite_accuracy"] * m["games"]
    paired_total = max((e["games"] for e in market_totals.values()),
                       default=0)
    market_scoreboard = {
        "dates_with_benchmark": [c["date"] for c in market_cards],
        "excluded_reference_captures": [
            {"date": c["date"], "paired_games": c["market_benchmark"]["paired_games"],
             "reason": exclusions[c["date"]]}
            for c in all_market_cards if c["date"] in exclusions],
        "paired_games": paired_total,
        "metrics": {series: {
            "games": e["games"], "brier": e["_brier"] / e["games"],
            "log_loss": e["_log"] / e["games"],
            "favorite_accuracy": e["_fav"] / e["games"]}
            for series, e in sorted(market_totals.items())},
        **promotion_gate_progress(paired_total),
        "note": "Paired identical-games market/model comparison; no "
                "model-policy change before the gate and margin are met.",
    }
    scoreboard = {
        "schema_version": 1,
        "challenger_comparisons": build_challenger_review(history_dir),
        "sog_bias_shadow": build_sog_bias_shadow_review(history_dir),
        "market_benchmark": market_scoreboard,
        "dates_scored": [c["date"] for c in scored],
        "season_winner_metrics": aggregate(scored),
        "rolling_7_day_winner_metrics": rolling(7),
        "rolling_30_day_winner_metrics": rolling(30),
        "note": "Game-weighted means over saved pregame issues only; "
                "actuals-only and skipped dates contribute no forecast score.",
    }
    return index, scoreboard


def validate_allowlisted(paths):
    rejected = []
    for raw in paths:
        path = str(raw).strip().strip('"')
        if not path:
            continue
        if path in ALLOWED_EXACT or path.startswith(ALLOWED_PREFIX):
            continue
        rejected.append(path)
    if rejected:
        raise ValueError("Paths outside postgame allowlist: " + ", ".join(rejected))
    return True


def preserve_previous_vintage(existing_dir, staging_dir):
    """Keep a superseded actuals vintage instead of rewriting history."""
    existing = Path(existing_dir) / "scorecard.json"
    staging = Path(staging_dir)
    if not existing.is_file() or not (staging / "scorecard.json").is_file():
        return None
    old = json.loads(existing.read_text())
    new = json.loads((staging / "scorecard.json").read_text())
    old_hash = (old.get("actuals") or {}).get("actuals_sha256")
    new_hash = (new.get("actuals") or {}).get("actuals_sha256")
    if not old_hash or old_hash == new_hash:
        return None
    vintage = staging / "vintages" / old_hash[:12]
    vintage.mkdir(parents=True, exist_ok=True)
    shutil.copy2(existing, vintage / "scorecard.json")
    readme = Path(existing_dir) / "README.md"
    if readme.is_file():
        shutil.copy2(readme, vintage / "README.md")
    # Carry forward any vintages already preserved by earlier reruns.
    old_vintages = Path(existing_dir) / "vintages"
    if old_vintages.is_dir():
        for item in old_vintages.rglob("*"):
            if item.is_file():
                target = staging / "vintages" / item.relative_to(old_vintages)
                target.parent.mkdir(parents=True, exist_ok=True)
                if not target.exists():
                    shutil.copy2(item, target)
    return str(vintage)


def safe_failure_summary(stage, log_text, exit_code):
    """One-line ::error:: summary for a failed sub-command log.

    Follows the refresh workflow's safe-summary pattern: stage, exit code,
    exception class, and source basename:line only. Raw log lines, paths,
    and messages are never emitted, so nothing private can leak into the
    public workflow log even though postgame inputs are public NHL data.
    """
    stage = re.sub(r"[^A-Za-z0-9_.-]", "-", str(stage)) or "postgame"
    frames = re.findall(r'File "([^"]+)", line (\d+)', log_text or "")
    location = "unknown source line"
    for path, line in reversed(frames):
        location = f"{Path(path).name}:{line}"
        break
    last = next((line.strip() for line in reversed((log_text or "").splitlines())
                 if line.strip()), "")
    match = re.search(r"([A-Za-z_][A-Za-z0-9_]*(?:Error|Exception))", last)
    kind = match.group(1) if match else "PostgameStageError"
    return (f"::error::Postgame {stage} failed "
            f"({kind} at {location}; exit code {exit_code}); "
            f"detailed log suppressed.")


def _emit(values):
    for key, value in values.items():
        print(f"{key}={str(value).lower() if isinstance(value, bool) else value}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("resolve-date")
    p.add_argument("--event", required=True)
    p.add_argument("--date-input", default="")
    p.add_argument("--index", type=Path,
                   default=ROOT / "docs/history/postgame_index.json",
                   help="postgame index for oldest-missing catch-up")

    p = sub.add_parser("plan")
    p.add_argument("--date", required=True)
    p.add_argument("--frozen-root", type=Path,
                   default=ROOT / "outputs/per_game_forecast/frozen")
    p.add_argument("--team-model-dir", type=Path, default=ROOT / "docs/team-model")
    p.add_argument("--team-recovery-out", type=Path)
    p.add_argument("--out", type=Path)

    p = sub.add_parser("acquire")
    p.add_argument("--date", required=True)
    p.add_argument("--out", required=True, type=Path)

    p = sub.add_parser("summarize")
    p.add_argument("--date", required=True)
    p.add_argument("--plan-json", required=True, type=Path)
    p.add_argument("--evaluate-dir", required=True, type=Path)
    p.add_argument("--actuals-meta", required=True, type=Path)
    p.add_argument("--actuals-dir", type=Path,
                   help="Enriched actuals dir for blend starter scoring")
    p.add_argument("--out", required=True, type=Path)

    p = sub.add_parser("actuals-only")
    p.add_argument("--date", required=True)
    p.add_argument("--actuals-meta", required=True, type=Path)
    p.add_argument("--status", required=True)
    p.add_argument("--note", required=True)
    p.add_argument("--out", required=True, type=Path)

    p = sub.add_parser("scoreboard")
    p.add_argument("--history-dir", type=Path, default=ROOT / "docs/history")

    p = sub.add_parser("preserve-vintage")
    p.add_argument("--existing", required=True, type=Path)
    p.add_argument("--staging", required=True, type=Path)

    p = sub.add_parser("safe-failure-summary")
    p.add_argument("--stage", required=True)
    p.add_argument("--log", required=True, type=Path)
    p.add_argument("--exit-code", required=True, type=int)

    p = sub.add_parser("check-staged")
    p.add_argument("--paths-file", type=Path)

    args = parser.parse_args(argv)
    if args.command == "resolve-date":
        index = None
        try:
            index = json.loads(args.index.read_text())
        except (OSError, ValueError):
            index = None
        _emit(resolve_target(args.event, args.date_input, index=index))
    elif args.command == "plan":
        bundles = discover_bundles(args.frozen_root, args.date)
        team_dir = team_model_for_date(args.team_model_dir, args.date)
        team_status = "scored" if team_dir else "unavailable_overwritten"
        if not team_dir and args.team_recovery_out:
            recovered = recover_team_model_from_git(
                args.date, args.team_recovery_out)
            if recovered:
                team_dir, team_status = recovered, "recovered_from_git_history"
        plan = {
            "date": args.date,
            "bundles": bundles,
            "bundle": bundles[-1] if bundles else None,
            "earlier_issues_same_date": bundles[:-1],
            "team_model_dir": team_dir,
            "team_model_status": team_status if bundles else "not_applicable",
        }
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(plan, indent=2) + "\n")
        _emit({"has_bundle": bool(bundles),
               "bundle_path": plan["bundle"]["path"] if bundles else "",
               "team_model_dir": team_dir or "",
               "team_model_status": plan["team_model_status"]})
    elif args.command == "acquire":
        meta = acquire_actuals(args.date, args.out)
        _emit({"games_scheduled": meta["games_scheduled"],
               "final_games": meta["final_games"],
               "pending_games": len(meta["pending_games"]),
               "empty": meta["games_scheduled"] == 0})
    elif args.command == "summarize":
        plan = json.loads(args.plan_json.read_text())
        meta = json.loads(args.actuals_meta.read_text())
        if "actuals_sha256" not in meta:
            meta["actuals_sha256"] = sha256_bytes(
                "".join(sorted(s["sha256"] for s in meta.get("sources", []))).encode())
        card = summarize_scorecard(
            args.date, plan["bundle"], args.evaluate_dir, meta,
            plan["team_model_status"], plan.get("earlier_issues_same_date", []))
        if args.actuals_dir and plan["bundle"]:
            card["goalie_starters"]["projected_blend_trial"] = blend_starter_brier(
                plan["bundle"]["path"], args.actuals_dir)
        args.out.mkdir(parents=True, exist_ok=True)
        _summary, paired = market_paired_scoring(args.date, args.evaluate_dir)
        if paired:
            with (args.out / "market_paired_scores.csv").open(
                    "w", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(paired[0]))
                writer.writeheader()
                writer.writerows(paired)
        (args.out / "scorecard.json").write_text(json.dumps(card, indent=2) + "\n")
        (args.out / "README.md").write_text(render_summary_markdown(card))
        finalize_scorecard_manifest(args.out)
        print("Scorecard:", args.out / "scorecard.json")
    elif args.command == "actuals-only":
        meta = json.loads(args.actuals_meta.read_text())
        if "actuals_sha256" not in meta:
            meta["actuals_sha256"] = sha256_bytes(
                "".join(sorted(s["sha256"] for s in meta.get("sources", []))).encode())
        card = actuals_only_scorecard(args.date, meta, args.status, args.note)
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "scorecard.json").write_text(json.dumps(card, indent=2) + "\n")
        (args.out / "README.md").write_text(render_summary_markdown(card))
        finalize_scorecard_manifest(args.out)
        print("Scorecard:", args.out / "scorecard.json")
    elif args.command == "scoreboard":
        index, scoreboard = build_scoreboard(args.history_dir)
        (args.history_dir / "postgame_index.json").write_text(
            json.dumps(index, indent=2) + "\n")
        (args.history_dir / "postgame_scoreboard.json").write_text(
            json.dumps(scoreboard, indent=2) + "\n")
        # Presentation only: readable panel from the same aggregates.
        panel = args.history_dir.parent / "model-scoreboard" / "index.html"
        panel.parent.mkdir(parents=True, exist_ok=True)
        panel.write_text(render_model_scoreboard_html(scoreboard))
        print(f"Scoreboard dates: {scoreboard['dates_scored']}")
    elif args.command == "preserve-vintage":
        print("Preserved vintage:",
              preserve_previous_vintage(args.existing, args.staging) or "none")
    elif args.command == "safe-failure-summary":
        log_text = (args.log.read_text(errors="replace")
                    if args.log.is_file() else "")
        print(safe_failure_summary(args.stage, log_text, args.exit_code))
    elif args.command == "check-staged":
        text = (args.paths_file.read_text() if args.paths_file
                else sys.stdin.read())
        validate_allowlisted(text.splitlines())
        print("Staged paths are within the postgame allowlist.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
