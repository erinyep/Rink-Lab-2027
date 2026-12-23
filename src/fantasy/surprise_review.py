"""Frozen-forecast diagnostics; shadow challengers only, never selected policy."""
import csv
import hashlib
import json
import math
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

MODEL = "direct_team"
BINS = ((.50, .60), (.60, .70), (.70, .80), (.80, 1.00001))
MIN_TRAIN_GAMES = 30
MIN_TRAIN_DATES = 5
SHRINK_GRID = (0., .05, .10, .20, .30, .40, .50)
INTERVAL_LEVEL = .80
Z80 = 1.2815515655446004
CONTEXT_TYPES = {
    "rest_days", "travel_km", "time_zones_crossed", "injury_return",
    "confirmed_scratch", "coach_change", "trade", "line_change",
    "team_announcement", "unknown_context",
}
NUMERIC_TYPES = {"rest_days", "travel_km", "time_zones_crossed"}
CONTEXT_FIELDS = {"game_id", "team", "event_type", "status", "value",
                  "known_at_utc", "retrieved_at_utc", "source_url"}


def _timestamp(value):
    t = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if t.tzinfo is None:
        raise ValueError("Context and issuance timestamps must have offsets")
    return t.astimezone(timezone.utc)


def _number(value):
    n = float(value)
    if not math.isfinite(n):
        raise ValueError("Non-finite archive datum")
    return n


def _prob(value):
    p = _number(value)
    if not 0 <= p <= 1:
        raise ValueError("Invalid forecast probability")
    return p


def _loss(p, outcome):
    q = min(max(p if outcome else 1-p, 1e-15), 1-1e-15)
    return (p - outcome)**2, -math.log(q)


def _checked_csv(folder, manifest, name):
    p = folder / name
    if not p.is_file():
        raise FileNotFoundError(p)
    expected = manifest.get("files", {}).get(name)
    if expected is None:
        raise ValueError(f"Missing archived hash: {p}")
    if hashlib.sha256(p.read_bytes()).hexdigest() != expected:
        raise ValueError(f"Changed archived file: {p}")
    with p.open(newline="") as f:
        return list(csv.DictReader(f))


def read_context(path):
    """Strict structured public-event log. No biographies, rumors or free text.

    Retrieval timestamp must also precede the relevant issuance/puck drop;
    a retrospectively found public article is not prospective evidence.
    Unknown is an explicit status, not a zero or fabricated event.
    """
    if path is None:
        return []
    events = []
    seen = set()
    for i, line in enumerate(Path(path).read_text().splitlines(), 1):
        if not line.strip():
            continue
        x = json.loads(line)
        if (not isinstance(x, dict) or set(x) != CONTEXT_FIELDS
                or x["event_type"] not in CONTEXT_TYPES
                or x["status"] not in {"confirmed", "projected", "unknown"}):
            raise ValueError(f"Invalid context schema at line {i}")
        if not (isinstance(x["game_id"], str) and len(x["game_id"]) == 10
                and x["game_id"].isdigit() and isinstance(x["team"], str)
                and (x["team"] == "BOTH" or len(x["team"]) == 3 and x["team"].isupper())):
            raise ValueError(f"Invalid game/team at context line {i}")
        known = _timestamp(x["known_at_utc"])
        grabbed = _timestamp(x["retrieved_at_utc"])
        if known > grabbed:
            raise ValueError(f"Context timestamp order at line {i}")
        url = urlsplit(x["source_url"]) if isinstance(x["source_url"], str) else None
        if (url is None or url.scheme != "https" or not url.hostname or url.username
                or url.password or url.query or url.fragment):
            raise ValueError(f"Public canonical HTTPS evidence (no query/fragment) required at line {i}")
        if x["event_type"] == "unknown_context" and x["status"] != "unknown":
            raise ValueError("Unknown context must use unknown status")
        if x["status"] == "unknown":
            if x["value"] is not None:
                raise ValueError("Unknown context must have null value")
        elif x["event_type"] in NUMERIC_TYPES:
            if type(x["value"]) not in (int, float) or _number(x["value"]) < 0:
                raise ValueError("Context numeric value must be nonnegative")
        elif type(x["value"]) is not bool:
            raise ValueError("Context event value must be boolean")
        key = (x["game_id"], x["team"], x["event_type"], x["known_at_utc"], x["retrieved_at_utc"])
        if key in seen:
            raise ValueError("Duplicate context observation")
        seen.add(key)
        events.append(x)
    return events


def context_for(game_id, teams, target_date, issued, events, start=None):
    """As-of snapshot with deterministic calendar flags, never private inference."""
    day = date.fromisoformat(target_date)
    cutoff = _timestamp(issued)
    if start is not None:
        cutoff = min(cutoff, _timestamp(start))
    matching = [x for x in events if x["game_id"] == game_id
                and x["team"] in {*teams, "BOTH"}]
    eligible = [x for x in matching
                if _timestamp(x["known_at_utc"]) < cutoff
                and _timestamp(x["retrieved_at_utc"]) < cutoff]
    current = {}
    for x in sorted(eligible, key=lambda e: (_timestamp(e["known_at_utc"]),
                                             _timestamp(e["retrieved_at_utc"]))):
        current[(x["team"], x["event_type"])] = x
    def nth_weekday(month, weekday, n):
        first = date(day.year, month, 1)
        return first + timedelta(days=(weekday-first.weekday()) % 7 + 7*(n-1))
    christmas = date(day.year, 12, 25)
    holidays = {"christmas": christmas,
                "canadian_thanksgiving": nth_weekday(10, 0, 2),
                "us_thanksgiving": nth_weekday(11, 3, 4)}
    # Include New Year's Eve games relative to the next New Year's Day.
    holidays["new_years_day"] = min((date(day.year, 1, 1), date(day.year+1, 1, 1)),
                                   key=lambda d: abs((day-d).days))
    return {"days_from_christmas": (day - christmas).days,
            "near_christmas": abs((day - christmas).days) <= 3,
            "holiday_offsets_days": {name: (day-holiday).days for name, holiday in holidays.items()},
            "calendar_only_not_verified_break": True,
            "events": list(current.values()),
            "rejected_after_cutoff": len(matching) - len(eligible),
            "missing_or_unknown": not any(x["status"] != "unknown" for x in current.values()),
            "causal_attribution": "unknown"}


def load_frozen_games(history_dir, events=()):
    """Use current scored snapshots once, not vintage copies, late or missing issues."""
    rows, gap, seen, date_seen = [], [], set(), set()
    for card_path in sorted(Path(history_dir).glob("postgame_*/scorecard.json")):
        card = json.loads(card_path.read_text())
        day = card["date"]
        parsed = date.fromisoformat(day)
        if card_path.parent.name != "postgame_" + day or day in date_seen:
            raise ValueError("Duplicate or misdated scorecard")
        date_seen.add(day)
        nfinal = card.get("actuals", {}).get("final_games")
        if card["status"] != "scored":
            gap.append({"date": day, "status": card["status"], "final_games": nfinal})
            continue
        folder = card_path.parent
        if not (folder / "manifest.json").is_file():
            gap.append({"date": day, "status": "missing_manifest", "final_games": nfinal})
            continue
        manifest = json.loads((folder / "manifest.json").read_text())
        if manifest.get("date") != day:
            raise ValueError("Manifest date mismatch")
        try:
            games = _checked_csv(folder, manifest, "team_games.csv")
            scores = _checked_csv(folder, manifest, "winner_scores.csv")
            late = {x["game_id"] for x in _checked_csv(folder, manifest, "excluded_late_games.csv")}
        except FileNotFoundError as e:
            gap.append({"date": day, "status": "missing_archive_file",
                        "file": Path(e.filename or e.args[0]).name, "final_games": nfinal})
            continue
        direct = {}
        for x in scores:
            if x["model"] != MODEL:
                continue
            if x["game_id"] in direct:
                raise ValueError("Duplicate direct score")
            direct[x["game_id"]] = x
        game_ids = {x["game_id"] for x in games}
        if len(game_ids) != len(games) or game_ids & late or game_ids & seen:
            raise ValueError("Duplicate or late game in scored team archive")
        if set(direct) - game_ids:
            raise ValueError("Direct score without archived team game")
        scored_count = card.get("winner_metrics", {}).get(MODEL, {}).get("games", 0)
        if scored_count != len(direct):
            raise ValueError("Direct score count disagrees with scorecard")
        if len(direct) != len(games) or late:
            gap.append({"date": day, "status": "partial_coverage",
                        "games_without_direct_score": len(games) - len(direct),
                        "late_games": len(late), "final_games": nfinal})
        seen.update(game_ids)
        issued = card["bundle"]["released_at_utc"]
        _timestamp(issued)
        for x in games:
            gid = x["game_id"]
            expected_season = parsed.year if parsed.month >= 7 else parsed.year-1
            if len(gid) != 10 or not gid.isdigit() or gid[:6] != f"{expected_season}02":
                raise ValueError("Unexpected season or game type")
            if gid not in direct:
                continue
            p = _prob(x["direct_home_probability"])
            home, away = _number(x["home_score"]), _number(x["away_score"])
            if home == away or min(home, away) < 0 or home % 1 or away % 1:
                raise ValueError("Invalid final score")
            outcome = int(home > away)
            brier, logloss = _loss(p, outcome)
            if (abs(brier - _number(direct[gid]["brier"])) > 1e-8
                    or abs(logloss - _number(direct[gid]["log_loss"])) > 1e-8):
                raise ValueError("Archived probability does not match saved loss")
            mu_h, mu_a = _number(x["direct_home_goals"]), _number(x["direct_away_goals"])
            ah, aa = _number(x["actual_home_goals"]), _number(x["actual_away_goals"])
            if min(mu_h, mu_a, ah, aa) < 0 or ah % 1 or aa % 1:
                raise ValueError("Invalid scoring values")
            rows.append({"date": day, "game_id": gid, "home": x["home"], "away": x["away"],
                         "issued_at_utc": issued, "home_probability": p,
                         "home_win": outcome, "actual_winner_probability": p if outcome else 1-p,
                         "favorite_probability": max(p, 1-p),
                         "upset_probability": None if p == .5 else min(p, 1-p),
                         "upset": None if p == .5 else int(outcome != (p > .5)),
                         "surprise_nats": logloss,
                         "predicted_total": mu_h + mu_a, "actual_total": ah + aa,
                         "predicted_home_margin": mu_h - mu_a, "actual_home_margin": ah - aa,
                         "goal_total_error": ah + aa - mu_h - mu_a,
                         "goal_margin_error": ah - aa - mu_h + mu_a,
                         "ending": x["ending"],
                         "context": context_for(gid, (x["home"], x["away"]), day, issued, events)})
    if date_seen:
        start, end = date.fromisoformat(min(date_seen)), date.fromisoformat(max(date_seen))
        while start <= end:
            d = start.isoformat()
            if d not in date_seen:
                gap.append({"date": d, "status": "no_scorecard_schedule_unknown",
                            "final_games": None})
            start += timedelta(days=1)
    return sorted(rows, key=lambda r: (r["date"], r["game_id"])), sorted(gap, key=lambda x: x["date"])


def poisson_binomial_tail(probs, observed):
    pmf = [1.]
    for p in probs:
        nxt = [0.] * (len(pmf) + 1)
        for i, mass in enumerate(pmf):
            nxt[i] += mass * (1-p)
            nxt[i+1] += mass * p
        pmf = nxt
    return min(1., sum(pmf[observed:]))


def summarize_upsets(rows):
    eligible = [r for r in rows if r["upset"] is not None]
    n = len(eligible)
    observed = sum(r["upset"] for r in eligible)
    expected = sum(r["upset_probability"] for r in eligible)
    return {"games": n, "ties_50_50": len(rows)-n, "observed_upsets": observed,
            "expected_upsets": expected,
            "observed_rate": observed/n if n else None,
            "expected_rate": expected/n if n else None}


def _interval(center, radius, kind):
    return [max(0., center-radius) if kind == "total" else center-radius, center+radius]


def _prior_parameters(prior):
    if len(prior) < MIN_TRAIN_GAMES or len({r["date"] for r in prior}) < MIN_TRAIN_DATES:
        return None
    alpha = min(SHRINK_GRID, key=lambda a: sum(
        _loss((1-a)*r["home_probability"] + a*.5, r["home_win"])[1] for r in prior))
    rank = math.ceil((len(prior)+1)*INTERVAL_LEVEL)
    if rank > len(prior):
        return None
    return {"train_games": len(prior), "train_through": max(r["date"] for r in prior),
            "alpha": alpha,
            "total_radius": sorted(abs(r["goal_total_error"]) for r in prior)[rank-1],
            "margin_radius": sorted(abs(r["goal_margin_error"]) for r in prior)[rank-1]}


def walk_forward_diagnostics(rows):
    """Exploratory, blocked by date; hyperparameters selected only on prior dates.

    A full calendar-day buffer avoids treating late West Coast finals from
    yesterday as available at unknown morning issuance times. This exercise
    never reconstructs the frozen base model or claims historical issuance.
    """
    comparison = []
    for day in sorted({r["date"] for r in rows}):
        cutoff = (date.fromisoformat(day)-timedelta(days=1)).isoformat()
        params = _prior_parameters([r for r in rows if r["date"] < cutoff])
        if params is None:
            continue
        for r in rows:
            if r["date"] != day:
                continue
            p = r["home_probability"]
            shadow = (1-params["alpha"])*p + params["alpha"]*.5
            out = r["home_win"]
            base_loss, base_log = _loss(p, out)
            trial_loss, trial_log = _loss(shadow, out)
            entry = {"date": day, "game_id": r["game_id"], **params,
                     "base_brier": base_loss, "shadow_brier": trial_loss,
                     "base_log_loss": base_log, "shadow_log_loss": trial_log}
            for kind, center, actual, radius in (
                ("total", r["predicted_total"], r["actual_total"], params["total_radius"]),
                ("margin", r["predicted_home_margin"], r["actual_home_margin"], params["margin_radius"]),
            ):
                for model, width in (("poisson_approx", Z80*math.sqrt(r["predicted_total"])),
                                     ("residual_shadow", radius)):
                    lo, hi = _interval(center, width, kind)
                    entry[f"{kind}_{model}_covered"] = int(lo <= actual <= hi)
                    entry[f"{kind}_{model}_width"] = hi-lo
            comparison.append(entry)
    n = len(comparison)
    metrics = {}
    if n:
        for key in comparison[0]:
            if key.endswith(("_brier", "_log_loss", "_covered", "_width")):
                metrics[key] = sum(r[key] for r in comparison)/n
    return {"label": "retrospective_date_blocked_shadow_not_prospective_validation",
            "games": n, "min_train_games": MIN_TRAIN_GAMES, "min_train_dates": MIN_TRAIN_DATES,
            "interval_level": INTERVAL_LEVEL, "metrics": metrics, "rows": comparison,
            "no_policy_promotion": True}


def context_strata(rows):
    """Descriptive association screen, not an explanation or a fitted feature.

    Unknown is not false. Unless an event is observed for either team, require
    explicit evidence for both teams before classifying a game as unexposed.
    """
    def feature(r, kind, predicate):
        latest = {x["team"]: x["value"] for x in r["context"]["events"]
                  if x["event_type"] == kind and x["status"] == "confirmed"}
        if any(predicate(v) for v in latest.values()):
            return True
        if "BOTH" in latest or {r["home"], r["away"]}.issubset(latest):
            return False
        return None

    fns = {"near_christmas": lambda r: r["context"]["near_christmas"],
           "rest_days_le_1": lambda r: feature(r, "rest_days", lambda v: v <= 1),
           "travel_km_ge_1000": lambda r: feature(r, "travel_km", lambda v: v >= 1000),
           "time_zones_crossed_ge_2": lambda r: feature(r, "time_zones_crossed", lambda v: v >= 2)}
    for kind in sorted(CONTEXT_TYPES - NUMERIC_TYPES - {"unknown_context"}):
        fns[kind] = lambda r, kind=kind: feature(r, kind, bool)
    results = []
    for name, fn in fns.items():
        groups = defaultdict(list)
        for r in rows:
            v = fn(r)
            groups["unknown" if v is None else "exposed" if v else "not_exposed"].append(r)
        metrics = {}
        for label in ("exposed", "not_exposed", "unknown"):
            games = groups[label]
            n = len(games)
            metrics[label] = {"games": n,
                              "mean_surprise_nats": sum(r["surprise_nats"] for r in games)/n if n else None,
                              "total_goal_mae": sum(abs(r["goal_total_error"]) for r in games)/n if n else None,
                              "home_margin_mae": sum(abs(r["goal_margin_error"]) for r in games)/n if n else None}
        results.append({"feature": name, "groups": metrics, "interpretation": "descriptive_only"})
    return results


def build_surprise_review(history_dir, context_path=None):
    rows, gaps = load_frozen_games(history_dir, read_context(context_path))
    dates = defaultdict(list)
    for r in rows:
        dates[r["date"]].append(r)
    slates = []
    for d, group in dates.items():
        summary = summarize_upsets(group)
        probs = [r["upset_probability"] for r in group if r["upset"] is not None]
        slates.append({"date": d, **summary,
                       "p_at_least_observed_under_independence": poisson_binomial_tail(
                           probs, summary["observed_upsets"]) if probs else None,
                       "mean_surprise_nats": sum(r["surprise_nats"] for r in group)/len(group)})
    bins = [{"favorite_min": lo, "favorite_max": min(hi, 1.), "max_inclusive": hi > 1.,
             **summarize_upsets([r for r in rows if lo <= r["favorite_probability"] < hi])}
            for lo, hi in BINS]
    return {"schema_version": 1, "selected_policy_unchanged": True,
            "cohort": "current scored direct-team pregame archives only",
            "summary": summarize_upsets(rows), "favorite_bins": bins,
            "slates": slates, "coverage_gaps": gaps,
            "context_strata": context_strata(rows),
            "games": sorted(rows, key=lambda r: (-r["surprise_nats"], r["game_id"])),
            "shadow": walk_forward_diagnostics(rows),
            "interpretation": "Upsets are not necessarily model errors. Slate tail assumes independence. "
                              "Score errors use official non-shootout goal totals; causes are unknown "
                              "without separately validated explanatory data."}


def pregame_shadow(csv_path, history_dir, context_path=None):
    """Read an existing issued team forecast and display shadow intervals/context.

    Uses only earlier archived dates and rejects a row issued after puck drop.
    Intended for a fresh public forecast file, not for retrospective reissuance.
    """
    events = read_context(context_path)
    rows, _ = load_frozen_games(history_dir)
    result, seen = [], set()
    with Path(csv_path).open(newline="") as f:
        for x in csv.DictReader(f):
            gid = x["game_id"]
            if gid in seen:
                raise ValueError("Duplicate prospective game")
            seen.add(gid)
            if _timestamp(x["issued_at_utc"]) >= _timestamp(x["start_time_utc"]):
                continue
            p = _prob(x["home_win_probability"])
            h, a = _number(x["home_goal_mean"]), _number(x["away_goal_mean"])
            if min(h, a) < 0:
                raise ValueError("Invalid team goal mean")
            cutoff = (date.fromisoformat(x["date"])-timedelta(days=1)).isoformat()
            params = _prior_parameters([r for r in rows if r["date"] < cutoff])
            result.append({"game_id": gid, "date": x["date"], "home": x["home"], "away": x["away"],
                           "issued_at_utc": x["issued_at_utc"], "home_probability_selected": p,
                           "upset_probability_selected": min(p, 1-p) if p != .5 else None,
                           "shadow_home_probability": ((1-params["alpha"])*p + .5*params["alpha"]
                                                       if params else None),
                           "shadow_total_interval": (_interval(h+a, params["total_radius"], "total")
                                                     if params else None),
                           "shadow_margin_interval": (_interval(h-a, params["margin_radius"], "margin")
                                                      if params else None),
                           "shadow_parameters": params,
                           "context": context_for(gid, (x["home"], x["away"]), x["date"],
                                                  x["issued_at_utc"], events, x["start_time_utc"])})
    return {"label": "shadow_only_unvalidated_no_selected_policy_change", "games": result}

