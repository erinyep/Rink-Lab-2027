#!/usr/bin/env python3
"""Refresh the fantasy standings/roster on an officially confirmed no-game day.

No forecast is issued, loaded, or synthesized. Only new ESPN snapshots and
the official NHL calendar are used; future listed games are opportunities,
not projections. Private snapshot identifiers stay local before the standard
Pages exporter applies its public-safe field allowlist.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.full_slate import EASTERN, SEASON_ID, parse_schedule
from scripts.build_today_report import read_verified, records, sha
from src.fantasy.availability import excluded_by_status
from src.fantasy.decisions import active_slots, category_rules, category_comparison, goalie_qualification
from src.fantasy.schedule import normalize_team, LEGACY_TEAM_ALIASES


def make_payload(target_date, week, rules, roster, matches, team_id, ownership_as_of,
                 now, future=None, requested_period=None):
    slate = parse_schedule(week, target_date)
    if not slate["empty"]:
        raise ValueError("Off-day report requires official confirmation of no games")
    if now.astimezone(EASTERN).date().isoformat() != target_date:
        raise ValueError("Off-day report requires current Eastern date")
    age = (now - datetime.fromisoformat(ownership_as_of)).total_seconds() / 3600
    if not 0 <= age <= 6:
        raise ValueError("Refresh ESPN ownership and matchup before publishing")
    cats, caps = category_rules(rules), active_slots(rules)
    own = roster[roster.fantasy_team_id.eq(team_id)].copy()
    if own.empty or own.fantasy_team_name.nunique() != 1:
        raise ValueError("Unknown or ambiguous fantasy roster")
    ownmatch = matches[matches.team_id.eq(team_id)]
    if ownmatch.matchup_number.nunique() != 1:
        raise ValueError("Ambiguous current matchup")
    other = matches[(matches.matchup_number.eq(ownmatch.matchup_number.iloc[0])) &
                    ~matches.team_id.eq(team_id)]
    if other.team_id.nunique() != 1:
        raise ValueError("Ambiguous current opponent")
    def score(frame, cat):
        rows = frame[frame.category.eq(cat)]
        return rows.score.iloc[0] if len(rows) == 1 else float("nan")
    own_starts, other_starts = score(ownmatch, "GS"), score(other, "GS")
    gaps = []
    for cat in cats:
        label = cat["name"]
        a, b = score(ownmatch, label), score(other, label)
        if label in {"GAA", "SV%"}:
            # A zero-start rate is not a real zero; missing qualification
            # denominators also prevent claiming an advantage.
            if not own_starts > 0:
                a = float("nan")
            if not other_starts > 0:
                b = float("nan")
        gap = category_comparison(label, a, b, cat["lower_is_better"])
        if label in {"GAA", "SV%"} and not (own_starts > 0 and other_starts > 0):
            gap["status"] = "pending"
        gaps.append(gap)
    own["has_game"] = False
    own["locked"] = False
    own["blocked"] = own.injury_status.map(excluded_by_status)
    own["is_goalie"] = own.primary_position.eq("Goalie")
    own["decision_state"] = "no game today"
    own["start_local"] = ""
    minimum_rule = rules["scoringSettings"].get("statQualificationMinimum", {})
    minimum = minimum_rule.get("limitValue") if minimum_rule.get("statId") == 0 else None
    qualification = goalie_qualification(float(own_starts), minimum, caps.get("Goalie", 0), records(own))
    actions = ["No NHL games today. Hold lineup moves; review the next scoring period and schedule.", qualification["summary"]]
    future_note = "Next-period transaction roster was not supplied."
    future_rows = []
    planning = own
    if future is not None:
        planning = future[future.fantasy_team_id.eq(team_id)]
        new = planning[~planning.espn_player_id.isin(own.espn_player_id)]
        removed = own[~own.espn_player_id.isin(planning.espn_player_id)]
        future_note = (f"Next scoring period {requested_period}: added " +
                       (", ".join(new.player_name) or "none") + "; removed " +
                       (", ".join(removed.player_name) or "none") +
                       ". Today retains the current roster until ESPN makes the change effective.")
        future_rows = records(planning[["player_name"]])
        actions.insert(0, future_note)
    aliases, calendar = {}, []
    for day in week["gameWeek"]:
        for game in day.get("games", []):
            if game.get("season") != SEASON_ID or game.get("gameType") != 2:
                continue
            for side, other_side in (("homeTeam", "awayTeam"), ("awayTeam", "homeTeam")):
                team = game[side]
                abbr = team["abbrev"]
                long = team.get("placeName", {}).get("default", "") + " " + team.get("commonName", {}).get("default", "")
                aliases[normalize_team(abbr)] = abbr
                aliases[normalize_team(long)] = abbr
                if day["date"] > target_date:
                    calendar.append((day["date"], abbr, game[other_side]["abbrev"]))
    aliases.update({key: value for key, value in LEGACY_TEAM_ALIASES.items() if value in aliases.values()})
    schedule = []
    for player in planning.itertuples():
        abbr = aliases.get(normalize_team(player.nhl_team))
        schedule.extend({"player_name": player.player_name, "date": d, "opponent": opp}
                        for d, club, opp in calendar if abbr == club)
    return dict(team=own.fantasy_team_name.iloc[0], date=target_date,
                future_roster_supplied=future is not None,
                created_at=now.astimezone(EASTERN).strftime("%b %-d, %-I:%M %p ET"),
                acquisition_open_today=False, injuries_as_of=ownership_as_of,
                forecast_injuries_as_of=None, opponent=other.team_name.iloc[0],
                categories=cats, slots=caps, actions=actions, roster=records(own),
                matchup=gaps, streamers=[], goalies=[], goalie_qualification=qualification,
                comparisons=[], transaction_note=("No current-day NHL starts are available; "
                    "transaction eligibility and remaining daily allowance are unverified."),
                future_note=future_note, schedule=schedule, future_roster=future_rows,
                model_policy="no_games_no_forecasts",
                limitations=["Officially confirmed no NHL games today; projections and streamer rankings are intentionally unavailable.",
                    "Roster and matchup totals are freshly saved ESPN data, not live scores.",
                    "Future scheduled games are opportunities, not guaranteed appearances."])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", required=True)
    parser.add_argument("--rules", type=Path, required=True)
    parser.add_argument("--espn-snapshot", type=Path, required=True)
    parser.add_argument("--future-roster", type=Path)
    parser.add_argument("--team-id", type=int, required=True)
    parser.add_argument("--week-file", type=Path, help="Saved official schedule for reproducible testing")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    from datetime import date
    date.fromisoformat(args.date)
    rules_path = args.rules / "rules.json"
    rm = json.loads((args.rules / "metadata.json").read_text())
    if sha(rules_path) != rm["files"]["rules.json"]:
        raise ValueError("Rules hash mismatch")
    rules = json.loads(rules_path.read_text())
    meta = json.loads((args.espn_snapshot / "metadata.json").read_text())
    if rules["league_id"] != meta["league_id"]:
        raise ValueError("League mismatch")
    if rules["rosterSettings"]["lineupLocktimeType"] != "INDIVIDUAL_GAME":
        raise ValueError("Unsupported lock rule")
    if args.week_file:
        week_bytes = args.week_file.read_bytes()
    else:
        req = Request(f"https://api-web.nhle.com/v1/schedule/{args.date}",
                      headers={"User-Agent":"Rink-Lab/0.1", "Accept":"application/json"})
        with urlopen(req, timeout=60) as response:
            week_bytes = response.read()
    future = None
    period = None
    if args.future_roster:
        fm = json.loads((args.future_roster / "metadata.json").read_text())
        if fm["league_id"] != meta["league_id"]:
            raise ValueError("Future roster league mismatch")
        future = read_verified(args.future_roster, "rosters.csv")
        period = fm["requested_scoring_period"]
    payload = make_payload(args.date, json.loads(week_bytes), rules,
        read_verified(args.espn_snapshot, "rosters.csv"),
        read_verified(args.espn_snapshot, "matchup_categories.csv"),
        args.team_id, meta["retrieval_completed_at_utc"], datetime.now(timezone.utc),
        future, period)
    args.out.mkdir(parents=True, exist_ok=False)
    report = args.out / "report.json"
    report.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n")
    (args.out / "manifest.json").write_text(json.dumps({
        "date": args.date, "mode": "offday_no_forecasts",
        "schedule_sha256": hashlib.sha256(week_bytes).hexdigest(),
        "files": {"report.json": sha(report)}}, indent=2) + "\n")
    print("Fantasy forecast coverage: skaters 0/0; goalies 0/0; NHL identity source missing")
    print("Off-day fantasy report built (projections omitted).")

if __name__ == "__main__":
    main()
