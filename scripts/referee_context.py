#!/usr/bin/env python3
"""Capture/fit/score NHL referee-crew context in isolated, timestamped shadow artifacts."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import csv, hashlib, json, os
from urllib.request import Request, urlopen
from pathlib import Path
import subprocess, sys, threading

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.fantasy.referee_context import (fixture, parse_final, parse_assignment,
    team_context, player_context, require, utc, parse_puckapi_assignment)

BASE = "https://api-web.nhle.com/v1"
PUCKAPI = "https://mcp.puckapi.com/v1/get_officials"

def now():
    return datetime.now(timezone.utc).isoformat()

def load(path):
    return json.loads(Path(path).read_text())

def dump(path, content):
    Path(path).write_text(json.dumps(content, indent=2, allow_nan=False)+"\n")

def fetch(url):
    # curl observes the system trust store/proxy and exits non-zero on HTTP errors.
    raw = subprocess.check_output(["curl", "-fsSL", "--connect-timeout", "12",
        "--max-time", "30", "--retry", "1", "--retry-delay", "1", "-H",
        "User-Agent: Rink-Lab/0.1", url], stderr=subprocess.PIPE)
    return raw, json.loads(raw)

def read_archive(history, starts_after=None, ends_before=None):
    """Only current scored scorecards, final pregame cohort, never vintage copies."""
    games = []
    for f in sorted(Path(history).glob("postgame_*/scorecard.json")):
        c = load(f)
        day = c["date"]
        if f.parent.name != "postgame_"+day or c.get("status") != "scored":
            continue
        if (starts_after and day < starts_after) or (ends_before and day >= ends_before):
            continue
        tf, pf = f.parent/"team_games.csv", f.parent/"player_projections_scored.csv"
        manifest=load(f.parent/"manifest.json")
        for p in (tf,pf):
            require(hashlib.sha256(p.read_bytes()).hexdigest()==manifest["files"][p.name],
                    "Unverified archive: "+str(p))
        starts = {}
        with pf.open() as stream:
            for row in csv.DictReader(stream):
                if row["issue_timing"] != "pregame":
                    continue
                gid = int(row["game_id"])
                start = utc(row["start_time_utc"]).isoformat()
                require(starts.setdefault(gid,start) == start,"Inconsistent puck drop")
        with tf.open() as stream:
            for r in csv.DictReader(stream):
                gid=int(r["game_id"])
                if gid not in starts:
                    continue
                year=int(str(gid)[:4])
                games.append(dict(game_id=gid, season=year*10000+year+1,
                    game_date=day,start_time_utc=starts[gid],home=r["home"],away=r["away"],
                    state="FINAL"))
    require(len({r["game_id"] for r in games}) == len(games),"Duplicate archive game")
    return games

def schedule(date_start, date_end):
    """Official schedule week API. Walk all distinct requested dates, validate IDs."""
    from datetime import date, timedelta
    start, end = date.fromisoformat(date_start),date.fromisoformat(date_end)
    require(start<=end,"Invalid dates")
    cursor = start
    weeks, games = {}, {}
    while cursor <= end:
        raw,payload=fetch(f"{BASE}/schedule/{cursor.isoformat()}")
        weeks[cursor.isoformat()] = raw
        days=payload["gameWeek"]
        dates={date.fromisoformat(day["date"]) for day in days}
        require(cursor in dates,"Requested date missing from schedule")
        for day in days:
            d=date.fromisoformat(day["date"])
            if not start<=d<=end:
                continue
            for g in day["games"]:
                if g["gameType"] != 2:
                    continue
                x=fixture(dict(g,gameDate=g.get("gameDate",day["date"])))
                require(x["game_date"]==d.isoformat(),"Schedule date mismatch")
                require(games.setdefault(x["game_id"],x)==x,"Conflicting schedule fixture")
        cursor=max(dates)+timedelta(days=1)
    return sorted(games.values(),key=lambda x:(x["game_date"],x["game_id"])),weeks

def read_capture(path, mode):
    """Verify immutable input snapshot, all raw hashes and derived rows."""
    path=Path(path)
    manifest=load(path.parent/"manifest.json")
    require(manifest["mode"]==mode, "Wrong snapshot type")
    rows=load(path)
    require(len(rows)==manifest["valid_games"] and
            len({r["game_id"] for r in rows})==len(rows), "Invalid snapshot population")
    require([r["game_id"] for r in rows]==manifest["row_ids"],"Snapshot IDs differ")
    require(hashlib.sha256(path.read_bytes()).hexdigest()==manifest["derived_sha256"],
            "Derived snapshot hash mismatch")
    for name,sha in manifest["raw_sha256"].items():
        require(Path(name).name==name,"Invalid raw filename")
        require(hashlib.sha256((path.parent/"raw"/name).read_bytes()).hexdigest()==sha,
                "Raw snapshot changed: "+name)
    return rows

def fetch_puckapi(g):
    key=os.environ.get("PUCKAPI_API_KEY")
    require(bool(key), "PUCKAPI_API_KEY not available")
    req=Request(PUCKAPI,data=json.dumps({"game_id":str(g["game_id"])}).encode(),
                headers={"Content-Type":"application/json","x-api-key":key})
    with urlopen(req,timeout=20) as response:
        raw=response.read()
    return raw,json.loads(raw)

def capture(games, out, workers, pregame=False, weeks=None, puckapi_limit=0):
    require(not out.exists(), "Output exists: choose a fresh timestamped directory")
    out.mkdir(parents=True)
    raw_dir=out/"raw";raw_dir.mkdir()
    for day,b in (weeks or {}).items():
        (raw_dir/f"schedule_{day}.json").write_bytes(b)
    fallback_slots = threading.BoundedSemaphore(puckapi_limit) if puckapi_limit>0 else None
    def one(g):
        gid=g["game_id"]
        url=f"{BASE}/gamecenter/{gid}/right-rail"
        try:
            b,payload=fetch(url); observed=now()
            path=raw_dir/f"right_rail_{gid}.json"; path.write_bytes(b)
            row=(parse_assignment if pregame else parse_final)(payload,g,observed)
            return dict(row,source_url=url,source_sha256=hashlib.sha256(b).hexdigest()),None
        except Exception as e:
            if pregame and fallback_slots and fallback_slots.acquire(blocking=False):
                # Explicit capped opt-in. Never retry a charged third-party request.
                try:
                    b,payload=fetch_puckapi(g); observed=now()
                    path=raw_dir/f"puckapi_{gid}.json"; path.write_bytes(b)
                    row=parse_puckapi_assignment(payload,g,observed)
                    return dict(row,source_url=PUCKAPI,source_sha256=hashlib.sha256(b).hexdigest()),None
                except Exception as fallback:
                    return None,dict(game_id=gid,game_date=g["game_date"],error=type(fallback).__name__,
                        detail="NHL and optional PuckAPI unavailable")
            # Capture failures are coverage gaps, never silently imputed.
            return None,dict(game_id=gid,game_date=g["game_date"],error=type(e).__name__,
                             detail=str(e)[:200])
    with ThreadPoolExecutor(max_workers=workers) as pool:
        result=list(pool.map(one,games))
    rows=[r for r,e in result if r]
    errors=[e for r,e in result if e]
    derived=out/("assignments.json" if pregame else "history.json")
    dump(derived,rows)
    dump(out/"manifest.json",dict(retrieved_at_utc=now(),mode="pregame" if pregame else "historical",
        requested_games=len(games),valid_games=len(rows),missing_games=errors,
        seasons=sorted({g["season"] for g in games}),source=BASE,
        row_ids=[r["game_id"] for r in rows],derived_sha256=hashlib.sha256(derived.read_bytes()).hexdigest(),
        raw_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest()
        for p in raw_dir.iterdir()}))
    print(f"{len(rows)}/{len(games)} validated {'assignments' if pregame else 'final games'}: {out}")

def score(history, out, minimum_games, archive=None):
    require(not out.exists(),"Output exists")
    out.mkdir(parents=True)
    rows=[]
    contexts={}
    for game in sorted(history,key=lambda x:(x["game_date"],x["game_id"])):
        # Archived realized crew, deliberately separate from timestamped assignment.
        issue=utc(game["start_time_utc"]).replace(microsecond=0)
        from datetime import timedelta
        issue=issue-timedelta(seconds=1)
        for x in team_context(history,game,game,issue,minimum_games,realized_diagnostic=True):
            if x["status"]!="realized_crew_diagnostic_only":
                continue
            contexts[(x["game_id"],x["team"])]=x
            for metric in ("pp_opportunities","pim"):
                actual=game[x["side"]+"_"+metric]
                rows.append(dict(game_id=game["game_id"],game_date=game["game_date"],team=x["team"],
                    metric=metric,actual=actual,baseline=x[metric+"_baseline"],crew=x[metric+"_crew"]))
    metrics={}
    for metric in ("pp_opportunities","pim"):
        r=[x for x in rows if x["metric"]==metric]
        metrics[metric]={"team_games":len(r),"games":len({x["game_id"] for x in r}),
            **({f"{k}_mae":sum(abs(x[k]-x["actual"]) for x in r)/len(r)
                for k in ("baseline","crew")} if r else {})}
    player_rows=[]
    if archive:
        for f in sorted(Path(archive).glob("postgame_*/scorecard.json")):
            c=load(f)
            if c.get("status")!="scored" or f.parent.name!="postgame_"+c["date"]:
                continue
            path=f.parent/"player_projections_scored.csv"
            require(hashlib.sha256(path.read_bytes()).hexdigest()==load(f.parent/"manifest.json")["files"][path.name],
                    "Unverified archive player file")
            with path.open() as stream:
                for r in csv.DictReader(stream):
                    key=(int(r["game_id"]),r["team"])
                    if (r["model"]!="pp_opportunity_trial" or r["issue_timing"]!="pregame" or
                            key not in contexts or not r["actual_toi_minutes"] or float(r["actual_toi_minutes"])<=0):
                        continue
                    try:
                        p=player_context(r,contexts[key])
                        for metric,actual,base,chall in [("pp_points",r["actual_pp_points"],p["baseline_pp_points"],p["referee_pp_points"]),
                            ("penalty_minutes",r["actual_penalty_minutes"],p["baseline_penalty_minutes"],p["referee_penalty_minutes"])]:
                            player_rows.append(dict(game_id=p["game_id"],player_id=p["player_id"],
                                metric=metric,actual=float(actual),baseline=base,crew=chall))
                    except (KeyError,ValueError):
                        continue
    player_metrics={}
    for metric in ("pp_points","penalty_minutes"):
        r=[x for x in player_rows if x["metric"]==metric]
        require(len({(x["game_id"],x["player_id"]) for x in r})==len(r),"Duplicate player score")
        player_metrics[metric]={"player_games":len(r),"games":len({x["game_id"] for x in r}),
            **({f"{k}_mae":sum(abs(x[k]-x["actual"]) for x in r)/len(r)
                for k in ("baseline","crew")} if r else {})}
    dump(out/"player_paired_scores.json",player_rows)
    dump(out/"score.json",dict(mode="realized_crew_historical_diagnostic_not_prospective",
        historical_games=len(history),minimum_training_games=minimum_games,metrics=metrics,player_metrics=player_metrics,
        excluded_games=sorted({g["game_id"] for g in history}-{x["game_id"] for x in rows})))
    dump(out/"paired_scores.json",rows)
    print(json.dumps(dict(team=metrics,player=player_metrics),indent=2))

def issue(history, assignments, games, issue_at, players, out, minimum_games):
    require(not out.exists(),"Output exists")
    out.mkdir(parents=True)
    require(len({r["game_id"] for r in assignments}) == len(assignments),"Duplicate assignment")
    lookup={r["game_id"]:r for r in assignments}
    contexts=[x for g in games if utc(issue_at)<utc(g["start_time_utc"])
        for x in team_context(history,g,lookup.get(g["game_id"]),issue_at,minimum_games)]
    dump(out/"team_context.json",contexts)
    by_team={(r["game_id"],r["team"]):r for r in contexts}
    result=[]; gaps=[]
    if players:
        with open(players) as f:
            for player in csv.DictReader(f):
                if player["model"]!="pp_opportunity_trial":
                    continue
                ctx=by_team.get((int(player["game_id"]),player["team"]))
                if ctx:
                    try:
                        result.append(player_context(player,ctx))
                    except (ValueError,KeyError) as e:
                        gaps.append(dict(game_id=player["game_id"],player_id=player["player_id"],reason=str(e)))
    dump(out/"player_context.json",result)
    dump(out/"manifest.json",dict(issue_at_utc=utc(issue_at).isoformat(),
        training_date_cutoff="strictly prior to targeted game date",player_rows=len(result),
        player_coverage_gaps=gaps,team_rows=len(contexts),model_policy="shadow_only",
        available_team_rows=sum(r["status"]=="pregame_crew_shadow" for r in contexts)))
    print(f"{len(contexts)} team rows, {len(result)} player shadows: {out}")

def main():
    p=ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="cmd",required=True)
    for name in ("backfill","capture-assignments"):
        q=sub.add_parser(name);q.add_argument("--out",type=Path,required=True)
        q.add_argument("--start");q.add_argument("--end");q.add_argument("--workers",type=int,default=4,choices=range(1,9))
        if name=="capture-assignments":
            q.add_argument("--puckapi-max-calls",type=int,default=0,choices=range(0,11),
                           help="Optional metered fallback: max 5 credits per call, default off")
        if name=="backfill":
            q.add_argument("--archive",type=Path,help="Current scored postgame archive cohort instead of schedule")
    q=sub.add_parser("score");q.add_argument("--history",required=True);q.add_argument("--archive",type=Path)
    q.add_argument("--out",type=Path,required=True);q.add_argument("--minimum-games",type=int,default=20)
    q=sub.add_parser("issue");q.add_argument("--history",required=True);q.add_argument("--assignments",required=True)
    q.add_argument("--date",required=True);q.add_argument("--players",help="Frozen player_projections.csv")
    q.add_argument("--issue-at",required=True);q.add_argument("--out",type=Path,required=True)
    q.add_argument("--minimum-games",type=int,default=20)
    args=p.parse_args()
    if args.cmd=="score":
        score(read_capture(args.history,"historical"),args.out,args.minimum_games,args.archive)
    elif args.cmd=="issue":
        games,_=schedule(args.date,args.date)
        # Filter before invoking predictor to preserve already locked games.
        games=[g for g in games if utc(args.issue_at)<utc(g["start_time_utc"])]
        issue(read_capture(args.history,"historical"),read_capture(args.assignments,"pregame"),games,args.issue_at,args.players,args.out,args.minimum_games)
    else:
        if args.cmd=="backfill" and args.archive:
            games=read_archive(args.archive,args.start,args.end)
            weeks={}
        else:
            require(args.start and args.end,"Provide --start and --end")
            games,weeks=schedule(args.start,args.end)
        if args.cmd=="capture-assignments":
            games=[g for g in games if g["state"] in {"FUT","PRE"} and utc(now())<utc(g["start_time_utc"])]
        else:
            games=[g for g in games if g["state"] in {"FINAL","OFF"}]
        capture(games,args.out,args.workers,args.cmd=="capture-assignments",weeks,getattr(args,"puckapi_max_calls",0))
if __name__=="__main__":
    main()
