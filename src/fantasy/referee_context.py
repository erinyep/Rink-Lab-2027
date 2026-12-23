"""Shadow NHL officiating features: game-level crew, not individual call causality."""
from __future__ import annotations

from datetime import datetime, date, timezone
import math
import unicodedata
from dataclasses import dataclass
from zoneinfo import ZoneInfo
import numpy as np

def require(condition, message):
    if not condition:
        raise ValueError(message)

def utc(value):
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    require(parsed.tzinfo is not None, "Timezone required")
    return parsed.astimezone(timezone.utc)

def official_key(name):
    return " ".join(unicodedata.normalize("NFC", name).casefold().split())

def fixture(game):
    """Validate NHL schedule/season-series identity, regular season only."""
    game_id, season = int(game["id"]), int(game["season"])
    require(game["gameType"] == 2 and str(game_id)[4:6] == "02"
            and str(game_id)[:4] == str(season)[:4], "Wrong game population")
    require(season % 10000 == season // 10000 + 1, "Invalid season")
    day = date.fromisoformat(game["gameDate"]).isoformat()
    home, away = game["homeTeam"]["abbrev"], game["awayTeam"]["abbrev"]
    require(home != away and home and away, "Invalid teams")
    return dict(game_id=game_id, season=season, game_date=day,
                start_time_utc=utc(game["startTimeUTC"]).isoformat(),
                home=home, away=away, state=game["gameState"])

def rail_fixture(payload, expected):
    matches = [g for g in payload.get("seasonSeries", [])
               if int(g["id"]) == expected["game_id"]]
    require(len(matches) == 1, "Missing/ambiguous game identity in right-rail")
    actual = fixture(matches[0])
    keys = ("game_id", "season", "game_date", "start_time_utc", "home", "away")
    require(all(actual[k] == expected[k] for k in keys), "Fixture identity mismatch")
    return actual

def crew_from_rail(payload):
    refs = payload.get("gameInfo", {}).get("referees", [])
    require(len(refs) == 2, "Expected exactly two referees")
    values = sorted((official_key(r["fullName"]["default"]),
                     int(r["sweaterNumber"])) for r in refs)
    require(all(n and k > 0 for n, k in values)
            and len({n for n, _ in values}) == 2
            and len({k for _, k in values}) == 2, "Invalid crew identities")
    return [n for n, _ in values], [k for _, k in values]

def _pp(value):
    goals, chances = map(int, str(value).split("/"))
    require(0 <= goals <= chances, "Invalid power-play totals")
    return goals, chances

def _count(value):
    result = int(value)
    require(float(value) == result and result >= 0, "Invalid count")
    return result

def parse_final(payload, expected, observed_at):
    """Historical realized crew; never a pregame assignment."""
    actual = rail_fixture(payload, expected)
    require(actual["state"] in {"OFF", "FINAL"}, "Game not final")
    require(utc(observed_at) > utc(actual["start_time_utc"]), "Final before puck drop")
    refs, numbers = crew_from_rail(payload)
    rows = payload.get("teamGameStats", [])
    stats = {r["category"]: r for r in rows}
    require(len(stats) == len(rows), "Duplicate team-stat categories")
    out = dict(actual, refs=refs, ref_numbers=numbers,
               retrieved_at_utc=utc(observed_at).isoformat(),
               crew_status="realized_postgame")
    for side in ("away", "home"):
        goals, chances = _pp(stats["powerPlay"][side+"Value"])
        out[side+"_pp_goals"] = goals
        out[side+"_pp_opportunities"] = chances
        out[side+"_pim"] = _count(stats["pim"][side+"Value"])
    return out

def parse_assignment(payload, expected, observed_at):
    """Capture prospectively observed NHL-published crew only."""
    actual = rail_fixture(payload, expected)
    require(actual["state"] in {"FUT", "PRE"}, "Not a pregame game")
    require(utc(observed_at) < utc(actual["start_time_utc"]), "Late assignment capture")
    refs, numbers = crew_from_rail(payload)
    return dict(actual, refs=refs, ref_numbers=numbers,
                retrieved_at_utc=utc(observed_at).isoformat(),
                crew_status="pregame_observed", source="NHL right-rail")

def parse_puckapi_assignment(payload, expected, observed_at):
    """Optional metered fallback; only the provider's published pregame crew."""
    data = payload.get("data", payload)
    game = data["game"]
    require(int(game["game_id"]) == expected["game_id"] and
            int(game["season"]) == expected["season"] and game["date"] == expected["game_date"] and
            all(game[s] == expected[s] for s in ("home","away")), "PuckAPI fixture mismatch")
    require(game["state"] in {"PRE","FUT"} and
            utc(observed_at) < utc(expected["start_time_utc"]), "Late or nonpregame PuckAPI crew")
    refs = [r for r in data["officials"] if r["role"]=="referee"]
    values = sorted((official_key(r["name"]), int(r["sweater"])) for r in refs)
    require(len(values)==2 and len({n for n,_ in values})==2 and
            len({k for _,k in values})==2 and all(n and k>0 for n,k in values), "Invalid PuckAPI crew")
    return dict(expected, state=game["state"], refs=[n for n,_ in values],
                ref_numbers=[k for _,k in values], retrieved_at_utc=utc(observed_at).isoformat(),
                crew_status="pregame_observed", source="PuckAPI provider-reported")

def valid_assignment(row, expected, issue_at):
    """No retrospective assignment masquerading as a pregame signal."""
    if not row:
        return None
    try:
        keys = ("game_id", "season", "game_date", "start_time_utc", "home", "away")
        valid = (all(row[k] == expected[k] for k in keys)
                 and row["crew_status"] == "pregame_observed"
                 and row["state"] in {"FUT", "PRE"}
                 and utc(row["retrieved_at_utc"]) <= utc(issue_at)
                 < utc(expected["start_time_utc"])
                 and len(row["refs"]) == 2 and len(set(row["refs"])) == 2
                 and all(isinstance(r, str) and r for r in row["refs"]))
        return row if valid else None
    except (KeyError, ValueError, TypeError):
        return None

METRICS = ("pp_opportunities", "pim")

@dataclass
class RidgeMean:
    names: list
    coefficients: np.ndarray
    include_refs: bool

    def predict(self, game, side):
        features = feature_values(game, side, self.include_refs)
        return max(.05, float(sum(v*self.coefficients[i] for i, name in
                                  enumerate(self.names) if (v := features.get(name, 0)))))

def feature_values(game, side, include_refs):
    other = "away" if side == "home" else "home"
    values = {"intercept": 1., "home": float(side == "home"),
              f"season:{game['season']}": 1., f"team:{game[side]}": 1.,
              f"opponent:{game[other]}": 1.}
    if include_refs:
        # A game supplies one crew's joint effect; no attribution of a specific call.
        for ref in game["refs"]:
            values["ref:"+ref] = .5
    return values

def fit(rows, cutoff_date, metric, *, include_refs, minimum_games=20):
    """Ridge partial pooling; fit past dates only. No future outcomes or score state."""
    require(metric in METRICS, "Unknown metric")
    require(minimum_games >= 1, "Invalid minimum games")
    past = [r for r in rows if r["game_date"] < cutoff_date]
    require(len(past) >= minimum_games, "Insufficient historical games")
    require(len({r["game_id"] for r in past}) == len(past), "Duplicate history game")
    design = [feature_values(g, s, include_refs) for g in past for s in ("home","away")]
    names = sorted({k for x in design for k in x})
    x = np.array([[r.get(k, 0.) for k in names] for r in design])
    y = np.array([g[s+"_"+metric] for g in past for s in ("home","away")], dtype=float)
    require(np.isfinite(y).all() and (y >= 0).all(), "Invalid training outcome")
    # Predeclared moderate priors, rather than tuned on this evaluation cohort.
    penalty = np.array([0. if k == "intercept" else 6. if k == "home"
                        else 20. if k.startswith("ref:") else 10. for k in names])
    coef = np.linalg.solve(x.T @ x + np.diag(penalty), x.T @ y)
    return RidgeMean(names, coef, include_refs)

def team_context(rows, game, assignment, issue_at, minimum_games=20, *, realized_diagnostic=False):
    """Generate two team rows. Missing assignment/training gives neutral factors."""
    require(utc(issue_at) < utc(game["start_time_utc"]), "Issue after puck drop")
    source = assignment if realized_diagnostic else valid_assignment(assignment, game, issue_at)
    # Explicit diagnostic flag never allowed to masquerade as prospective.
    status = ("realized_crew_diagnostic_only" if realized_diagnostic else
              "pregame_crew_shadow" if source else "unavailable_neutral")
    cutoff = min(game["game_date"], utc(issue_at).astimezone(ZoneInfo("America/New_York")).date().isoformat())
    past = [r for r in rows if r["game_date"] < cutoff]
    known_refs = {ref for r in past for ref in r["refs"]}
    if source and not set(source["refs"]).issubset(known_refs):
        status = "unknown_ref_neutral"
        source = None
    if len(past) < minimum_games:
        status = "insufficient_history_neutral"
        source = None
    result = {s: dict(game_id=game["game_id"], team=game[s], side=s, status=status,
                      issue_at_utc=utc(issue_at).isoformat(), training_games=len(past),
                      training_before_date=cutoff,
                      ref_pp_factor=1., ref_pim_factor=1.) for s in ("home","away")}
    if not source:
        return list(result.values())
    crew_game = dict(game, refs=source["refs"])
    for metric in METRICS:
        # Same team/opponent/season sample for the two nested comparisons.
        base = fit(rows, cutoff, metric, include_refs=False,
                   minimum_games=minimum_games)
        full = fit(rows, cutoff, metric, include_refs=True,
                   minimum_games=minimum_games)
        for side, row in result.items():
            b, c = base.predict(game, side), full.predict(crew_game, side)
            row[metric+"_baseline"] = b
            row[metric+"_crew"] = c
            row["ref_"+("pp" if metric == "pp_opportunities" else "pim")+"_factor"] = min(1.3, max(.7, c/b))
    return list(result.values())

def player_context(player, context):
    """Shadow exposure-to-PPP and PIM, preserve selected rates/forecasts."""
    require(int(player["game_id"]) == context["game_id"]
            and player["team"] == context["team"], "Player/context mismatch")
    raw_pp = float(player["expected_pp_minutes"])
    toi = float(player["expected_toi_minutes_if_plays"])
    rate = float(player["pp_points_per_minute"])
    pim = float(player["expected_penalty_minutes_if_plays"])
    points = float(player["expected_goals_if_plays"])+float(player["expected_assists_if_plays"])
    require(all(math.isfinite(v) and v >= 0 for v in (raw_pp,toi,rate,pim,points))
            and raw_pp <= toi+1e-6, "Invalid player exposure row")
    pp = min(toi, raw_pp*context["ref_pp_factor"])
    return dict(game_id=int(player["game_id"]), player_id=int(player["player_id"]),
                team=player["team"], status=context["status"],
                baseline_pp_minutes=raw_pp,
                referee_pp_minutes=pp, baseline_pp_points=min(points,raw_pp*rate),
                referee_pp_points=min(points,pp*rate),
                baseline_penalty_minutes=pim, referee_penalty_minutes=pim*context["ref_pim_factor"],
                model_policy="shadow_only_no_selection_change")
