#!/usr/bin/env python3
"""Slate-aware publication watchdog (issue #13).

Audits docs/status.json against the official schedule for one date and
classifies publication health without touching frozen bundles or
reconstructing forecasts:

- ``no_games``: empty slate; a skipped_no_games status is healthy.
- ``published``: public slate published pregame for every game and the
  fantasy surface is current (or not included).
- ``partial_public_fantasy_stale``: public published but fantasy
  missing/stale/failed -- flagged separately, never a reason to issue
  a second frozen bundle.
- ``late_games``: published, but some games were already underway.
- ``missing_warning``: unpublished and within the warning lead
  (default 90 minutes) of first puck drop.
- ``missing_late``: unpublished at/after first puck drop.
- ``waiting``: unpublished but comfortably before first puck / primary.
- ``source_failure``: schedule source failed; health is unknown, which
  is distinguished from a confirmed missing publication.
- ``stale_status``: status.json is for another date and first puck is
  inside the warning window (reported alongside missing_*).
- ``postgame_stale``: yesterday's postgame scorecard is not indexed
  terminal by noon ET (checked when a postgame index is supplied).

``late_games`` alerts only on the first hourly audit after the status
was generated; later audits keep the state but alert ``none``, so one
late publication does not fail the watchdog every hour all evening.

The audit is read-only and public-safe: it reads only docs/status.json
and the public schedule summary produced by full_slate check-schedule.
"""
import argparse
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from full_slate import (  # noqa: E402
    DEFAULT_WARNING_LEAD_MINUTES, EASTERN, _parse_first_puck,
    is_early_slate, status_published_for,
)


TERMINAL_POSTGAME_STATUSES = {
    "scored", "skipped_no_games", "no_saved_forecast"}
POSTGAME_FRESH_BY_ET_HOUR = 12


def _postgame_stale(postgame_index, target_date, now):
    """Yesterday not indexed terminal by noon ET; None if unchecked."""
    if postgame_index is None:
        return None
    try:
        yesterday = date.fromisoformat(str(target_date)) - timedelta(days=1)
    except ValueError:
        return None
    if now.astimezone(EASTERN).hour < POSTGAME_FRESH_BY_ET_HOUR:
        return False
    entries = {}
    if isinstance(postgame_index, list):
        for row in postgame_index:
            if isinstance(row, dict) and row.get("date"):
                entries[str(row["date"])] = row.get("status")
    return entries.get(yesterday.isoformat()) not in \
        TERMINAL_POSTGAME_STATUSES


def _late_games_alert_due(status, now):
    """First hourly audit after generation alerts; later ones dedupe.

    No parseable generated timestamp fails visible (alerts), matching
    the pre-dedupe behaviour for hand-built status files.
    """
    generated = _parse_first_puck(
        (status or {}).get("generated_at_et")
        or (status or {}).get("generated_at_utc"))
    if generated is None:
        return True
    return generated > now - timedelta(minutes=70)


def _with_postgame(result):
    """Overlay postgame freshness without masking a worse slate state."""
    if not result.get("postgame_stale"):
        return result
    note = "Yesterday's postgame scorecard is not indexed by noon ET."
    if result.get("alert") == "none" and result.get("state") in {
            "published", "no_games", "late_games"}:
        result.update(state="postgame_stale", alert="warning",
                      message=note)
    elif note not in result.get("message", ""):
        result["message"] = (result.get("message", "") + " " + note).strip()
        if result.get("alert") == "none":
            result["alert"] = "warning"
    return result


def audit_publication(status, schedule, now=None,
                      warning_lead_minutes=DEFAULT_WARNING_LEAD_MINUTES,
                      schedule_source_failed=False, fantasy_manifest=None,
                      postgame_index=None):
    now = now or datetime.now(EASTERN)
    schedule = schedule or {}
    target_date = schedule.get("date") or now.date().isoformat()
    first_puck = _parse_first_puck(schedule.get("first_puck_drop_et")
                                   or schedule.get("first_puck_drop_utc"))
    games = schedule.get("game_count")
    result = {
        "target_date": target_date,
        "checked_at_et": now.astimezone(EASTERN).isoformat(),
        "games": games,
        "first_puck_drop_et": first_puck.isoformat() if first_puck else None,
        "early_slate": is_early_slate(
            schedule.get("first_puck_drop_et"), now, warning_lead_minutes),
        "warning_lead_minutes": warning_lead_minutes,
        "minutes_to_first_puck": (
            round((first_puck - now).total_seconds() / 60)
            if first_puck else None),
        "status_target_date": (status or {}).get("target_date"),
        "stale_status": bool(status) and
        (status or {}).get("target_date") != target_date,
        "public_status": None, "fantasy_status": None,
        "pregame_games": None, "late_games": None,
        "fantasy_current": None,
        "postgame_stale": _postgame_stale(postgame_index, target_date,
                                          now),
    }
    if schedule_source_failed:
        result.update(state="source_failure", alert="warning",
                      message="Schedule source failed; publication health "
                              "unknown, not confirmed missing.")
        return _with_postgame(result)
    if schedule.get("empty") or games == 0:
        result.update(state="no_games", alert="none",
                      message="No games scheduled; public release not required.")
        if fantasy_manifest is not None:
            result["fantasy_current"] = fantasy_manifest.get("date") == target_date
            if not result["fantasy_current"] and now.astimezone(EASTERN).hour >= 12:
                result.update(state="no_games_fantasy_stale", alert="warning",
                              message="No games scheduled; fantasy roster/matchup report is stale.")
        return _with_postgame(result)

    surfaces = (status or {}).get("surfaces") or {}
    public = surfaces.get("public") or {}
    fantasy = surfaces.get("fantasy") or {}
    result["public_status"] = public.get("status")
    result["fantasy_status"] = fantasy.get("status")
    result["pregame_games"] = public.get("pregame_games")
    result["late_games"] = public.get("late_games")
    fantasy_included = fantasy.get("included", True)
    result["fantasy_current"] = bool(
        not fantasy_included or
        (fantasy.get("status") == "published" and
         fantasy.get("report_date") == target_date))

    if fantasy_manifest is not None:
        result["fantasy_current"] = fantasy_manifest.get("date") == target_date

    if status_published_for(status, target_date):
        if public.get("status") == "skipped_no_games":
            result.update(state="no_games", alert="none",
                          message="Empty slate recorded as skipped_no_games.")
        elif public.get("late_games"):
            due = _late_games_alert_due(status, now)
            result.update(
                state="late_games",
                alert="warning" if due else "none",
                message=f"Published with {len(public['late_games'])} "
                        f"late game(s); pregame "
                        f"{public.get('pregame_games')}/{games}."
                        + ("" if due else
                           " Already alerted on an earlier audit."))
        elif not result["fantasy_current"]:
            result.update(
                state="partial_public_fantasy_stale", alert="warning",
                message="Public slate published; fantasy surface "
                        "missing, failed, or stale. Do not re-issue "
                        "the frozen bundle for fantasy alone.")
        else:
            result.update(state="published", alert="none",
                          message="Public and fantasy surfaces current.")
        return _with_postgame(result)

    # Unpublished for the target date.
    if first_puck is not None and now >= first_puck:
        result.update(state="missing_late", alert="error",
                      message="First puck drop passed with no published "
                              "slate for the target date.")
    elif first_puck is not None and \
            now >= first_puck - timedelta(minutes=warning_lead_minutes):
        result.update(state="missing_warning", alert="warning",
                      message=f"Unpublished within {warning_lead_minutes} "
                              "minutes of first puck drop.")
    else:
        result.update(state="waiting", alert="none",
                      message="Unpublished, outside the warning window.")
    if result["stale_status"]:
        result["message"] += " status.json is stale (other date)."
    return _with_postgame(result)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--status-json", type=Path,
                        default=Path("docs/status.json"))
    parser.add_argument("--fantasy-manifest", type=Path,
                        help="Check actual fantasy artifact freshness, including no-game days")
    parser.add_argument("--postgame-index", type=Path,
                        help="Check yesterday's postgame scorecard is indexed by noon ET")
    parser.add_argument("--schedule-json", type=Path,
                        help="check-schedule output JSON")
    parser.add_argument("--date", help="Target date; fetches schedule "
                                       "when no --schedule-json is given")
    parser.add_argument("--warning-lead-minutes", type=int,
                        default=DEFAULT_WARNING_LEAD_MINUTES)
    parser.add_argument("--now-et", help="ISO timestamp override (tests)")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--fail-on-alert", action="store_true",
                        help="Exit 1 on warning/error alert (CI watchdog)")
    args = parser.parse_args(argv)

    status = None
    if args.status_json and args.status_json.is_file():
        status = json.loads(args.status_json.read_text())
    schedule, source_failed = None, False
    if args.schedule_json and args.schedule_json.is_file():
        schedule = json.loads(args.schedule_json.read_text())
    elif args.date:
        from full_slate import fetch_schedule
        try:
            schedule = fetch_schedule(args.date)
        except Exception:  # source failure != confirmed missing slate
            source_failed = True
            schedule = {"date": args.date}
    fantasy_manifest = None
    if args.fantasy_manifest:
        try:
            fantasy_manifest = json.loads(args.fantasy_manifest.read_text())
        except (OSError, ValueError):
            fantasy_manifest = {}
    postgame_index = None
    if args.postgame_index:
        try:
            postgame_index = json.loads(args.postgame_index.read_text())
        except (OSError, ValueError):
            postgame_index = []
    now = _parse_first_puck(args.now_et) if args.now_et else None
    result = audit_publication(
        status, schedule, now=now,
        warning_lead_minutes=args.warning_lead_minutes,
        schedule_source_failed=source_failed, fantasy_manifest=fantasy_manifest,
        postgame_index=postgame_index)
    text = json.dumps(result, indent=2)
    print(text)
    # GitHub Actions outputs / annotations when run in CI.
    for key in ("state", "alert", "early_slate", "minutes_to_first_puck"):
        print(f"{key}={result.get(key)}")
    if result["alert"] in {"warning", "error"}:
        level = "error" if result["alert"] == "error" else "warning"
        print(f"::{level}::Publication watchdog [{result['state']}]: "
              f"{result['message']}")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n")
    return 1 if args.fail_on_alert and result["alert"] != "none" else 0


if __name__ == "__main__":
    raise SystemExit(main())
