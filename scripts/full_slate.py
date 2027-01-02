#!/usr/bin/env python3
"""Full-slate automation helpers (Phase 1 manual dispatch, Phase 2 schedule).

Pure-stdlib helpers used by ``.github/workflows/refresh-fantasy-report.yml``.
Keeping schedule parsing, status generation, directory syncing,
frozen-bundle installation and the commit allowlist here (rather than in
YAML) makes them unit-testable.

Privacy boundary: this module never reads ESPN credentials or raw ESPN
snapshots. The public slate is issued separately with ``--without-espn``;
the fantasy surface is sanitized by ``prepare_github_report.py`` before it
reaches the staging directory this module syncs into ``docs/report/``.
"""
import argparse
import csv
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
import ssl
import sys
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
EASTERN = ZoneInfo("America/New_York")
SEASON_ID = 20262027

ALLOWED_EXACT = {"docs/status.json"}
ALLOWED_PREFIXES = (
    "docs/games/",
    "docs/team-model/",
    "docs/report/",
    # Frozen public-safe Kalshi benchmark artifacts (market quotes +
    # public model probabilities only; scan-public still applies).
    "docs/history/kalshi_benchmark_",
    "outputs/per_game_forecast/frozen/daily_",
)
FORBIDDEN_TOKENS = (b"espn_s2", b"swid", b"league_id", b"data/raw/espn")
FORBIDDEN_CSV_FIELDS = {"espn_player_id", "fantasy_team_id", "fantasy_team_name"}


def _truthy(value):
    return str(value).strip().lower() in {"true", "1", "yes"}


# Phase 2 schedule: GitHub cron is UTC-only, so the workflow registers
# hourly crons 14:15-20:15 UTC and this guard resolves them by the
# Eastern clock. 10:15 ET is 15:15 UTC in EST and 14:15 UTC in EDT
# (primary); the following five hourly crons are status-gated backups
# (11:15-15:15 ET in EST, 11:15-15:15 ET in EDT, plus a 16:15 ET
# summer backup from 20:15 UTC). The one wrong-season cron (14:15 UTC
# in EST) lands at 09:15 ET and is skipped as too early. A delayed
# primary that starts after 11:00 ET also lands in the backup branch
# and still publishes if nothing has.
#
# Guard catch-up (Dec. 2026): GitHub delivered this repo's scheduled runs
# 14-17 hours late, so a legitimate primary/backup cron arrived after
# midnight ET the next day and the pre-10 branch discarded it even though
# that day was unpublished. The workflow therefore passes the triggering
# cron (github.event.schedule) through, and a pre-10 arrival from a
# legitimate primary/backup cron for the current UTC offset publishes
# Eastern today as a catch-up when today is unpublished. The wrong-season
# cron still skips pre-10 so normal days keep the 10:15 primary timing
# (and fresher lineups). The primary branch is also gated on
# docs/status.json so an early manual/rescue publish is never duplicated
# by an on-time scheduled primary.
#
# Afternoon backups + early catch-up floor (Dec. 16, 2026): the Dec. 16
# catch-ups arrived 02:22/02:41 ET and failed in finalize_daily_bundle
# because prior-day (West Coast) boxscores were not yet complete, and
# with only three crons no daytime attempt remained. Hourly afternoon
# backup crons mean a moderately delayed delivery still lands in
# daytime, and a heavily delayed one arrives spread across the small
# hours toward morning instead of compressed at 02:00. A legitimate
# catch-up arriving before 06:00 ET now skips cleanly
# (scheduled_skip_too_early_catchup) instead of issuing into incomplete
# prior-day data, publishing a failed status, and burning odds credits;
# the later crons that day remain as attempts. From 06:00 ET a catch-up
# proceeds as before.
PRIMARY_ET_HOUR = 10
BACKUP_ET_HOUR = 11
EARLIEST_CATCHUP_ET_HOUR = 6
# Issue #13: a fixed 10:15 ET primary cannot cover an early slate
# (Dec. 20 first puck 08:00 ET). When the official schedule's first
# puck drop is before noon ET, pre-10 scheduled crons at/after the
# 06:00 floor publish as scheduled_early_slate instead of skipping
# as wrong-season. Ordinary evening slates keep 10:15 timing.
EARLY_SLATE_FIRST_PUCK_ET_HOUR = 12
# Dec. 28, 2026: a 14:00 ET first puck was treated as ordinary, so the
# first attempt was the 10:15 primary and a delayed GitHub delivery
# published at 16:37, after puck drop. Tier the guard: first puck
# noon-16:00 ET (afternoon slate) publishes from the 09:15 ET cron
# already registered in the workflow (14:15 UTC EST / 13:15 UTC EDT),
# giving a 14:00 slate a 4h45m buffer plus hourly backups for about
# one hour of lineup freshness. First puck at/after 16:00 keeps the
# 10:15 primary.
AFTERNOON_SLATE_FIRST_PUCK_ET_HOUR = 16
AFTERNOON_SLATE_PUBLISH_ET_HOUR = 9
DEFAULT_WARNING_LEAD_MINUTES = 90
# Primary plus five hourly status-gated backups.
LEGITIMATE_CRON_COUNT = 6


def _legitimate_cron_hours(now):
    """UTC hours of the primary/backup crons for now's Eastern offset."""
    offset_hours = now.utcoffset().total_seconds() / 3600
    # EST (UTC-5): primary 15:15 UTC, backups 16:15-20:15 UTC.
    # EDT (UTC-4): primary 14:15 UTC, backups 15:15-19:15 UTC.
    # (20:15 UTC in EDT lands 16:15 ET in the status-gated backup
    # branch; it is not a legitimate catch-up cron pre-10.)
    primary_utc = int(PRIMARY_ET_HOUR - offset_hours)
    return set(range(primary_utc, primary_utc + LEGITIMATE_CRON_COUNT))


def _is_legitimate_cron(schedule_cron, now):
    parts = str(schedule_cron or "").split()
    if len(parts) != 5:
        return False
    minute, hour = parts[0], parts[1]
    return minute in {"15", "45"} and hour.isdigit() and \
        int(hour) in _legitimate_cron_hours(now)


def status_published_for(status, target_date):
    """True when docs/status.json already records today's full slate.

    Counts a published public slate and an empty-slate skip; a partial
    failure that published the public surface therefore suppresses the
    backup (the failed fantasy surface stays visible in status and the
    run exits non-zero, rather than issuing a second frozen bundle).
    """
    if not isinstance(status, dict):
        return False
    if status.get("target_date") != str(target_date):
        return False
    public = (status.get("surfaces") or {}).get("public") or {}
    return public.get("status") in {"published", "skipped_no_games"}


def _parse_first_puck(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(EASTERN)


def is_early_slate(first_puck_drop, now=None,
                   warning_lead_minutes=DEFAULT_WARNING_LEAD_MINUTES):
    """True when first puck is too early for the 10:15 ET primary.

    Early means first puck before noon ET, or within the warning lead
    of the primary issuance window. Unknown schedule is not early:
    ordinary guard behaviour (and its fresher lineups) is preserved,
    and a schedule-source failure never blocks the primary.
    """
    first = _parse_first_puck(first_puck_drop)
    if first is None:
        return False
    primary = first.replace(hour=PRIMARY_ET_HOUR, minute=15, second=0,
                            microsecond=0)
    return first.hour < EARLY_SLATE_FIRST_PUCK_ET_HOUR or \
        first - primary <= timedelta(minutes=warning_lead_minutes)


def is_afternoon_slate(first_puck_drop):
    """True when first puck is noon-16:00 ET (the 09:15 publish tier).

    Unknown schedule is not an afternoon slate: ordinary guard
    behaviour is preserved and a schedule-source failure never
    moves publication earlier.
    """
    first = _parse_first_puck(first_puck_drop)
    if first is None:
        return False
    noon = first.replace(hour=EARLY_SLATE_FIRST_PUCK_ET_HOUR, minute=0,
                         second=0, microsecond=0)
    cutoff = first.replace(hour=AFTERNOON_SLATE_FIRST_PUCK_ET_HOUR,
                           minute=0, second=0, microsecond=0)
    return noon <= first < cutoff


def resolve_mode(event_name, date_input="", full_slate="", include_fantasy="",
                 today=None, now=None, status=None, schedule_cron="",
                 first_puck_drop="", warning_lead_minutes=DEFAULT_WARNING_LEAD_MINUTES,
                 fantasy_report=None):
    """Resolve workflow inputs and, for scheduled runs, the Phase 2 guard.

    Manual ``workflow_dispatch`` keeps Phase 1 behaviour: the caller may
    choose a date, enable the full slate, or skip fantasy, and an explicit
    rerun may issue a new frozen bundle for the same date. Scheduled runs
    always target Eastern today with the full slate plus fantasy, subject
    to the Eastern-clock primary/backup guard described above.
    """
    now = now or datetime.now(EASTERN)
    today = today or now.date()
    if event_name == "schedule":
        # The frozen public release and the mutable private report have
        # independent freshness. Recover only the stale fantasy surface,
        # including on a confirmed no-games day, never re-issue public.
        if (fantasy_report is not None and now.hour >= EARLIEST_CATCHUP_ET_HOUR
                and status_published_for(status, today.isoformat())
                and fantasy_report.get("date") != today.isoformat()):
            return {"date": today.isoformat(), "full_slate": False,
                    "include_fantasy": True, "proceed": True,
                    "trigger": "scheduled_fantasy_only_stale"}
        if now.hour < PRIMARY_ET_HOUR:
            if status_published_for(status, today.isoformat()):
                return {"date": today.isoformat(), "full_slate": True,
                        "include_fantasy": True, "proceed": False,
                        "trigger":
                            "scheduled_catchup_noop_already_published"}
            if is_early_slate(first_puck_drop, now, warning_lead_minutes):
                if now.hour < EARLIEST_CATCHUP_ET_HOUR:
                    return {"date": today.isoformat(), "full_slate": True,
                            "include_fantasy": True, "proceed": False,
                            "trigger": "scheduled_skip_too_early_catchup"}
                # Early slate: publish now, independent of whether this
                # cron is the wrong-season one. Missing lineups degrade
                # downstream; they never block early issuance.
                return {"date": today.isoformat(), "full_slate": True,
                        "include_fantasy": True, "proceed": True,
                        "trigger": "scheduled_early_slate"}
            if (is_afternoon_slate(first_puck_drop)
                    and now.hour >= AFTERNOON_SLATE_PUBLISH_ET_HOUR):
                # Afternoon slate: publish from the 09:15 ET cron
                # instead of waiting for the 10:15 primary, so a
                # delayed delivery still lands pregame. Missing
                # lineups degrade downstream; they never block.
                return {"date": today.isoformat(), "full_slate": True,
                        "include_fantasy": True, "proceed": True,
                        "trigger": "scheduled_afternoon_slate"}
            if _is_legitimate_cron(schedule_cron, now):
                if now.hour < EARLIEST_CATCHUP_ET_HOUR:
                    # Too early: prior-day boxscores may still be
                    # incomplete (Dec. 16 02:22/02:41 ET failures).
                    # Skip cleanly; later crons today remain attempts
                    # and no failed status is published.
                    return {"date": today.isoformat(), "full_slate": True,
                            "include_fantasy": True, "proceed": False,
                            "trigger": "scheduled_skip_too_early_catchup"}
                # A legitimate primary/backup cron delivered hours late:
                # publish Eastern today rather than discarding the run
                # and losing the day's slate.
                return {"date": today.isoformat(), "full_slate": True,
                        "include_fantasy": True, "proceed": True,
                        "trigger": "scheduled_catchup"}
            return {"date": today.isoformat(), "full_slate": True,
                    "include_fantasy": True, "proceed": False,
                    "trigger": "scheduled_skip_wrong_season_cron"}
        if now.hour == PRIMARY_ET_HOUR:
            if status_published_for(status, today.isoformat()):
                return {"date": today.isoformat(), "full_slate": True,
                        "include_fantasy": True, "proceed": False,
                        "trigger":
                            "scheduled_primary_noop_already_published"}
            return {"date": today.isoformat(), "full_slate": True,
                    "include_fantasy": True, "proceed": True,
                    "trigger": "scheduled_primary"}
        if status_published_for(status, today.isoformat()):
            return {"date": today.isoformat(), "full_slate": True,
                    "include_fantasy": True, "proceed": False,
                    "trigger": "scheduled_backup_noop_already_published"}
        return {"date": today.isoformat(), "full_slate": True,
                "include_fantasy": True, "proceed": True,
                "trigger": "scheduled_backup"}
    if event_name != "workflow_dispatch":
        # No other trigger is registered; fail closed rather than publish.
        return {"date": today.isoformat(), "full_slate": False,
                "include_fantasy": True, "proceed": False,
                "trigger": "unsupported_event"}
    target = today
    if str(date_input).strip():
        target = date.fromisoformat(str(date_input).strip())
    include = True if str(include_fantasy).strip() == "" else _truthy(include_fantasy)
    return {"date": target.isoformat(), "full_slate": _truthy(full_slate),
            "include_fantasy": include, "proceed": True,
            "trigger": "manual_dispatch"}


def parse_schedule(payload, target_date, season_id=SEASON_ID):
    """Extract one date's regular-season games from an NHL schedule payload."""
    if not isinstance(payload.get("gameWeek"), list):
        raise ValueError("Malformed NHL schedule response")
    if sum(d.get("date") == target_date for d in payload["gameWeek"]) != 1:
        raise ValueError("Official schedule omitted or duplicated target date")
    games = []
    for day in payload["gameWeek"]:
        if day.get("date") != target_date:
            continue
        for game in day.get("games", []):
            if game.get("season") != season_id or game.get("gameType") != 2:
                continue
            start = game.get("startTimeUTC")
            games.append({
                "game_id": game.get("id"),
                "away": game.get("awayTeam", {}).get("abbrev"),
                "home": game.get("homeTeam", {}).get("abbrev"),
                "start_time_utc": start,
                "start_time_et": _to_eastern(start),
            })
    games.sort(key=lambda g: g["start_time_utc"] or "")
    return {
        "date": target_date,
        "season_id": season_id,
        "games": games,
        "game_count": len(games),
        "empty": not games,
        "first_puck_drop_utc": games[0]["start_time_utc"] if games else None,
        "first_puck_drop_et": games[0]["start_time_et"] if games else None,
    }


def fetch_schedule(target_date, season_id=SEASON_ID):
    url = f"https://api-web.nhle.com/v1/schedule/{target_date}"
    request = Request(url, headers={"User-Agent": "Rink-Lab/0.1",
                                    "Accept": "application/json"})
    try:
        import truststore
        context = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except ImportError:  # local test environments without the forecast deps
        context = ssl.create_default_context()
    with urlopen(request, timeout=60, context=context) as response:
        payload = json.loads(response.read())
    result = parse_schedule(payload, target_date, season_id)
    result["source_url"] = url
    result["retrieved_at_utc"] = datetime.now(timezone.utc).isoformat()
    return result


def _to_eastern(value):
    if not value:
        return None
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(EASTERN).isoformat()


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sync_directory(source, destination):
    """Replace destination contents with source contents (staging -> docs).

    Only ever called after the producing step succeeded, so a failed build
    cannot leave a half-written public page in the commit.
    """
    source, destination = Path(source), Path(destination)
    if not source.is_dir():
        raise ValueError(f"Staging directory missing: {source}")
    destination.mkdir(parents=True, exist_ok=True)
    wanted = {p.relative_to(source) for p in source.rglob("*") if p.is_file()}
    for existing in sorted(destination.rglob("*"), reverse=True):
        if existing.is_file() and existing.relative_to(destination) not in wanted:
            existing.unlink()
    for relative in sorted(wanted):
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / relative, target)
    return sorted(str(p) for p in wanted)


def install_frozen_bundle(source, destination_root):
    """Copy a staged frozen bundle into the repo; never overwrite one."""
    source, destination_root = Path(source), Path(destination_root)
    if not (source / "manifest.json").is_file():
        raise ValueError(f"Frozen bundle manifest missing: {source}")
    destination = destination_root / source.name
    if destination.exists():
        # Idempotent rerun of the same issue is fine only if byte-identical.
        staged = {p.relative_to(source): sha256_file(p)
                  for p in source.rglob("*") if p.is_file()}
        existing = {p.relative_to(destination): sha256_file(p)
                    for p in destination.rglob("*") if p.is_file()}
        if staged != existing:
            raise ValueError(
                f"Frozen bundle already exists with different contents: {destination}")
        return destination
    destination_root.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, destination)
    return destination


def validate_allowlisted(paths):
    """Reject any staged path outside the Phase 1 publication allowlist."""
    rejected = []
    for raw in paths:
        path = str(raw).strip().strip('"')
        if not path:
            continue
        if path in ALLOWED_EXACT or path.startswith(ALLOWED_PREFIXES):
            continue
        rejected.append(path)
    if rejected:
        raise ValueError("Paths outside full-slate allowlist: " + ", ".join(rejected))
    return True


def scan_public_paths(paths):
    """Fail closed if a public surface carries private ESPN identifiers."""
    for root in paths:
        root = Path(root)
        files = [root] if root.is_file() else [p for p in root.rglob("*") if p.is_file()]
        for path in files:
            payload = path.read_bytes()
            lowered = payload.lower()
            for token in FORBIDDEN_TOKENS:
                if token in lowered:
                    raise ValueError(f"Private token {token.decode()} in public file {path}")
            if path.suffix == ".csv" and payload:
                header = payload.splitlines()[0].decode(errors="replace")
                fields = {field.strip() for field in header.split(",")}
                bad = fields & FORBIDDEN_CSV_FIELDS
                if bad:
                    raise ValueError(f"Private fields {sorted(bad)} in public file {path}")
    return True


def parse_fantasy_coverage(log_text):
    match = re.search(
        r"Fantasy forecast coverage: skaters (\d+)/(\d+); goalies (\d+)/(\d+); "
        r"NHL identity source (present|missing)", log_text or "")
    if not match:
        return None
    return {
        "skaters_matched": int(match.group(1)),
        "skaters_eligible": int(match.group(2)),
        "goalies_matched": int(match.group(3)),
        "goalies_eligible": int(match.group(4)),
        "nhl_identity_source": match.group(5),
    }


def _read_json(path):
    if not path:
        return None
    path = Path(path)
    return json.loads(path.read_text()) if path.is_file() else None


def lineup_coverage_summary(snapshot_dir=None, schedule=None):
    """Summarize projected lineup/goalie capture for docs/status.json.

    Reads only the public NHL lineup snapshot (coverage.csv,
    projected_lineups.csv, manifest.json). A missing snapshot is a degraded
    capture, not an error: the slate still publishes with trial lineups and
    the status records that coverage was zero.
    """
    schedule = schedule or {}
    teams_total = 2 * schedule.get("game_count", 0) or None
    summary = {
        "source": "NHL.com projected lineup articles via scripts/snapshot_nhl_lineups.py",
        "capture_status": "not_captured",
        "captured_at_utc": None,
        "teams_total": teams_total,
        "teams_with_projected_lineup": 0,
        "teams_with_projected_goalie": 0,
        "teams_with_fallback_goalie": 0,
        "teams_with_carry_forward_lines": 0,
        "fallback_goalie_sources": {},
        "degraded_teams": {},
        "degraded_team_details": {},
        "capture_failure": None,
        "goalie_status": "projected_not_confirmed",
    }
    if not snapshot_dir or not Path(snapshot_dir).is_dir():
        summary["capture_status"] = "capture_failed_or_unavailable"
        return summary
    snapshot_dir = Path(snapshot_dir)
    manifest = _read_json(snapshot_dir / "manifest.json") or {}
    summary["captured_at_utc"] = manifest.get("retrieved_at_utc")
    failure = manifest.get("capture_failure")
    if isinstance(failure, dict):
        # Safe summary only: exception class + file:line, never a message.
        summary["capture_failure"] = {
            "exception_class": failure.get("exception_class"),
            "location": failure.get("location"),
        }
    coverage_path = snapshot_dir / "coverage.csv"
    if coverage_path.is_file():
        with coverage_path.open(newline="") as handle:
            coverage = list(csv.DictReader(handle))
        if teams_total is None:
            teams_total = len(coverage) or None
            summary["teams_total"] = teams_total
        for row in coverage:
            if row.get("status") == "projected_lineup_available":
                summary["teams_with_projected_lineup"] += 1
            else:
                summary["degraded_teams"][row.get("team")] = row.get("status")
                if row.get("detail"):
                    # Safe detail only (HTTP status / exception class),
                    # written by snapshot_nhl_lineups.classify_capture_error.
                    summary["degraded_team_details"][row.get("team")] = row["detail"]
    lineups_path = snapshot_dir / "projected_lineups.csv"
    if lineups_path.is_file():
        with lineups_path.open(newline="") as handle:
            goalie_teams = {row.get("team") for row in csv.DictReader(handle)
                            if row.get("projected_status") == "projected_goalie"
                            and row.get("match_status") == "matched"}
        summary["teams_with_projected_goalie"] = len(goalie_teams)
    if coverage_path.is_file():
        for row in coverage:
            if row.get("goalie_source"):
                summary["teams_with_fallback_goalie"] += 1
                summary["fallback_goalie_sources"][row.get("team")] = row["goalie_source"]
            if row.get("lineup_source") == "carry_forward_last_game":
                summary["teams_with_carry_forward_lines"] += 1
    covered = summary["teams_with_projected_lineup"]
    if teams_total and covered == teams_total:
        summary["capture_status"] = "complete"
    elif covered:
        summary["capture_status"] = "partial_degraded"
    else:
        summary["capture_status"] = "capture_failed_or_unavailable"
    return summary


def build_status(target_date, schedule=None, public_status="skipped",
                 fantasy_status="skipped", include_fantasy=True,
                 frozen_manifest_path=None, frozen_bundle_path=None,
                 fantasy_manifest_path=None, fantasy_coverage=None,
                 workflow_run_url=None, generated_at=None, lineup_inputs=None,
                 market_benchmark=None,
                 mode="full_slate_manual_dispatch"):
    """Build docs/status.json content; each surface reports its own state."""
    generated = generated_at or datetime.now(timezone.utc)
    schedule = schedule or {}
    frozen = _read_json(frozen_manifest_path) or {}
    fantasy_manifest = _read_json(fantasy_manifest_path) or {}
    public = {"status": public_status, "lineup_inputs": lineup_inputs,
              # Kalshi benchmark capture is degraded-safe; its status is
              # always recorded so a missing capture is never silent.
              "market_benchmark": market_benchmark or {
                  "status": "not_captured",
                  "benchmark_only_not_model_input": True,
                  "games_mapped": 0, "games_total": None,
                  "artifact_path": None}}
    if frozen:
        public.update({
            "issued_at_utc": frozen.get("released_at_utc"),
            "issued_at_et": _to_eastern(frozen.get("released_at_utc")),
            "bundle_path": frozen_bundle_path,
            "bundle_manifest_sha256": sha256_file(frozen_manifest_path),
            "games": frozen.get("games"),
            "pregame_games": frozen.get("pregame_games"),
            "late_games": frozen.get("late_games"),
            "rows": frozen.get("rows"),
            "availability": frozen.get("availability"),
            "source_cutoffs": {
                "statistical_history_last_game_date":
                    frozen.get("statistical_history_last_game_date"),
                "moneypuck_latest_game_date": frozen.get("moneypuck_latest_game_date"),
                "moneypuck_retrieved_at_utc": frozen.get("moneypuck_retrieved_at_utc"),
            },
        })
    fantasy = {"status": fantasy_status, "included": bool(include_fantasy)}
    if fantasy_manifest:
        fantasy.update({
            "report_date": fantasy_manifest.get("date"),
            "report_created_at": fantasy_manifest.get("report_created_at"),
        })
    if fantasy_coverage:
        fantasy["coverage"] = fantasy_coverage
    return {
        "schema_version": 2,
        "mode": mode,
        "target_date": target_date,
        "generated_at_utc": generated.isoformat(),
        "generated_at_et": generated.astimezone(EASTERN).isoformat(),
        "workflow_run_url": workflow_run_url,
        "slate": {
            "games": schedule.get("game_count"),
            "empty": schedule.get("empty"),
            "first_puck_drop_utc": schedule.get("first_puck_drop_utc"),
            "first_puck_drop_et": schedule.get("first_puck_drop_et"),
        },
        "surfaces": {"public": public, "fantasy": fantasy},
    }


def refresh_fantasy_surface(status, report_manifest, target_date, run_url=None):
    """Update only fantasy metadata on an existing same-date public status."""
    if not status or status.get("target_date") != target_date:
        return None
    if not report_manifest or report_manifest.get("date") != target_date:
        raise ValueError("Fantasy report manifest date mismatch")
    # Retain the frozen public status and its original workflow metadata.
    status = json.loads(json.dumps(status))
    status.setdefault("surfaces", {})["fantasy"] = {
        "status": "published", "included": True,
        "report_date": report_manifest["date"],
        "report_created_at": report_manifest.get("report_created_at"),
        "refresh_workflow_run_url": run_url,
    }
    return status


def safe_failure_summary(stage, log_text, exit_code):
    """One-line ::error:: summary for a failed full-slate stage log.

    Extends the postgame (PR #4) and lineup-capture (PR #27) pattern to
    the full-slate workflow: stage, exit code, exception class, and
    source basename:line only. Raw log lines, messages, values, and
    directory paths are never emitted, so nothing private (ESPN data,
    credentials, URLs) can leak into the public workflow log from a
    suppressed stage log. Every emitted token is either a literal, a
    sanitized identifier, or digits, so log content cannot inject a
    second workflow annotation.

    A subprocess wrapper traceback (CalledProcessError) is unwrapped to
    the inner exception and its deepest frame when the inner traceback
    is in the log; when only the forecast subprocess marker survives
    (issue_daily_forecasts.py captures its child's output), the marker's
    script and exception class are reported without a line number
    rather than blaming the wrapper's frame.
    """
    stage = re.sub(r"[^A-Za-z0-9_.-]", "-", str(stage)).strip("-.") \
        or "full-slate"
    try:
        exit_code = int(exit_code)
    except (TypeError, ValueError):
        exit_code = 1
    text = log_text or ""

    kind = None
    location = "unknown source line"
    marker = re.search(
        r"Forecast subprocess failed: ([A-Za-z0-9_.-]+\.py) "
        r"\(exit code \d+; ([A-Za-z_][A-Za-z0-9]*)\)", text)
    exceptions = list(re.finditer(
        r"(?m)^(?:[A-Za-z_][A-Za-z0-9_]*\.)*"
        r"([A-Za-z_][A-Za-z0-9]*(?:Error|Exception)"
        r"|KeyboardInterrupt|SystemExit|StopIteration)(?::|\s|$)", text))
    # Prefer the root exception over a trailing subprocess wrapper.
    root = next((m for m in reversed(exceptions)
                 if m.group(1) != "CalledProcessError"), None)
    if root is not None:
        kind = root.group(1)
        frames = re.findall(r'File "([^"]+)", line (\d+)',
                             text[:root.start()])
        for path, line in reversed(frames):
            name = re.sub(r"[^A-Za-z0-9_.-]", "-", Path(path).name)
            if name.endswith(".py"):
                location = f"{name}:{line}"
                break
    elif marker is not None:
        kind = marker.group(2)
        location = f"in {marker.group(1)}"
    elif exceptions:
        kind = exceptions[-1].group(1)
    else:
        kind = "UnknownError"

    where = location if location.startswith("in ") else f"at {location}"
    summary = (f"::error::Full-slate {stage} failed "
               f"({kind} {where}; exit code {exit_code}); "
               f"detailed log suppressed.")
    # Aggregate fantasy coverage counts were already public in the
    # report-build annotation; keep them ahead of the summary.
    coverage = re.search(
        r"Fantasy forecast coverage: skaters \d+/\d+; goalies \d+/\d+; "
        r"NHL identity source (?:present|missing)", text)
    if coverage:
        summary = coverage.group(0) + "\n" + summary
    return summary


def _emit_outputs(values):
    for key, value in values.items():
        print(f"{key}={str(value).lower() if isinstance(value, bool) else value}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("resolve-mode")
    p.add_argument("--event", required=True)
    p.add_argument("--date-input", default="")
    p.add_argument("--full-slate", default="")
    p.add_argument("--include-fantasy", default="")
    p.add_argument("--status-json", type=Path,
                   help="Existing docs/status.json for the backup guard")
    p.add_argument("--fantasy-manifest", type=Path,
                   help="Existing report manifest for independent fantasy freshness")
    p.add_argument("--schedule-cron", default="",
                   help="Triggering cron (github.event.schedule), used to "
                        "tell a delayed legitimate cron from the "
                        "wrong-season cron in the pre-10 catch-up branch")
    p.add_argument("--first-puck-drop-et", default="",
                   help="Official schedule first puck drop (ISO, ET or UTC); "
                        "enables the issue #13 early-slate path pre-10 ET")
    p.add_argument("--warning-lead-minutes", type=int,
                   default=DEFAULT_WARNING_LEAD_MINUTES)

    p = sub.add_parser("check-schedule")
    p.add_argument("--date", required=True)
    p.add_argument("--season", type=int, default=SEASON_ID)
    p.add_argument("--schedule-file", type=Path,
                   help="Parse a saved NHL schedule payload instead of fetching")
    p.add_argument("--out", type=Path)

    p = sub.add_parser("sync-dir")
    p.add_argument("--source", required=True, type=Path)
    p.add_argument("--dest", required=True, type=Path)

    p = sub.add_parser("install-frozen")
    p.add_argument("--source", required=True, type=Path)
    p.add_argument("--dest-root", required=True, type=Path)

    p = sub.add_parser("scan-public")
    p.add_argument("paths", nargs="+", type=Path)

    p = sub.add_parser("check-staged")
    p.add_argument("--paths-file", type=Path,
                   help="File with one staged path per line (default: stdin)")

    p = sub.add_parser("lineup-coverage")
    p.add_argument("--snapshot", type=Path,
                   help="Projected-lineup snapshot directory; omit if capture failed")
    p.add_argument("--schedule-json", type=Path)
    p.add_argument("--out", required=True, type=Path)

    p = sub.add_parser("refresh-fantasy-status")
    p.add_argument("--status-json", type=Path, required=True)
    p.add_argument("--fantasy-manifest", type=Path, required=True)
    p.add_argument("--date", required=True)
    p.add_argument("--workflow-run-url")

    p = sub.add_parser("safe-failure-summary")
    p.add_argument("--stage", required=True)
    p.add_argument("--log", required=True, type=Path)
    p.add_argument("--exit-code", required=True, type=int)

    p = sub.add_parser("build-status")
    p.add_argument("--date", required=True)
    p.add_argument("--schedule-json", type=Path)
    p.add_argument("--public-status", default="skipped")
    p.add_argument("--fantasy-status", default="skipped")
    p.add_argument("--include-fantasy", default="true")
    p.add_argument("--frozen-manifest", type=Path)
    p.add_argument("--frozen-bundle-path")
    p.add_argument("--fantasy-manifest", type=Path)
    p.add_argument("--fantasy-log", type=Path)
    p.add_argument("--lineup-coverage-json", type=Path)
    p.add_argument("--market-benchmark-json", type=Path,
                   help="Kalshi benchmark capture status JSON from "
                        "scripts/capture_kalshi_benchmark.py")
    p.add_argument("--workflow-run-url")
    p.add_argument("--mode", default="full_slate_manual_dispatch")
    p.add_argument("--out", required=True, type=Path)

    args = parser.parse_args(argv)
    if args.command == "resolve-mode":
        _emit_outputs(resolve_mode(args.event, args.date_input,
                                   args.full_slate, args.include_fantasy,
                                   status=_read_json(args.status_json),
                                   schedule_cron=args.schedule_cron,
                                   first_puck_drop=args.first_puck_drop_et,
                                   warning_lead_minutes=args.warning_lead_minutes,
                                   fantasy_report=(_read_json(args.fantasy_manifest) or {}
                                                   if args.fantasy_manifest else None)))
    elif args.command == "check-schedule":
        date.fromisoformat(args.date)  # validate before any network call
        if args.schedule_file:
            result = parse_schedule(json.loads(args.schedule_file.read_text()),
                                    args.date, args.season)
        else:
            result = fetch_schedule(args.date, args.season)
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(result, indent=2) + "\n")
        _emit_outputs({"empty": result["empty"], "games": result["game_count"],
                       "first_puck_drop_utc": result["first_puck_drop_utc"] or "",
                       "first_puck_drop_et": result["first_puck_drop_et"] or ""})
    elif args.command == "sync-dir":
        print("Synced:", ", ".join(sync_directory(args.source, args.dest)))
    elif args.command == "install-frozen":
        print("Frozen bundle:", install_frozen_bundle(args.source, args.dest_root))
    elif args.command == "scan-public":
        scan_public_paths(args.paths)
        print("Public scan passed:", ", ".join(str(p) for p in args.paths))
    elif args.command == "check-staged":
        text = (args.paths_file.read_text() if args.paths_file
                else sys.stdin.read())
        validate_allowlisted(text.splitlines())
        print("Staged paths are within the full-slate allowlist.")
    elif args.command == "lineup-coverage":
        summary = lineup_coverage_summary(
            args.snapshot, schedule=_read_json(args.schedule_json))
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(summary, indent=2) + "\n")
        _emit_outputs({"capture_status": summary["capture_status"],
                       "teams_with_projected_lineup": summary["teams_with_projected_lineup"],
                       "teams_total": summary["teams_total"] or "",
                       "teams_with_projected_goalie": summary["teams_with_projected_goalie"]})
    elif args.command == "refresh-fantasy-status":
        status = refresh_fantasy_surface(_read_json(args.status_json),
                                         _read_json(args.fantasy_manifest),
                                         args.date, args.workflow_run_url)
        if status is not None:
            args.status_json.write_text(json.dumps(status, indent=2) + "\n")
    elif args.command == "safe-failure-summary":
        # Never fail: a missing/unreadable log still yields a summary,
        # and the workflow exits with the stage's own exit code.
        try:
            log_text = args.log.read_text(errors="replace")
        except OSError:
            log_text = ""
        print(safe_failure_summary(args.stage, log_text, args.exit_code))
    elif args.command == "build-status":
        coverage = None
        if args.fantasy_log and args.fantasy_log.is_file():
            coverage = parse_fantasy_coverage(
                args.fantasy_log.read_text(errors="replace"))
        status = build_status(
            args.date,
            schedule=_read_json(args.schedule_json),
            public_status=args.public_status,
            fantasy_status=args.fantasy_status,
            include_fantasy=_truthy(args.include_fantasy),
            frozen_manifest_path=args.frozen_manifest,
            frozen_bundle_path=args.frozen_bundle_path,
            fantasy_manifest_path=args.fantasy_manifest,
            fantasy_coverage=coverage,
            lineup_inputs=_read_json(args.lineup_coverage_json),
            market_benchmark=_read_json(args.market_benchmark_json),
            workflow_run_url=args.workflow_run_url or None,
            mode=args.mode,
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(status, indent=2) + "\n")
        print("Status:", args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
