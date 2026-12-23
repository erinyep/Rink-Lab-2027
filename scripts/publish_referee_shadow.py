#!/usr/bin/env python3
"""Incremental public, separate prospective referee shadows; never reissue the selected bundle."""
from argparse import ArgumentParser
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo
import csv, hashlib, json, sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.referee_context import capture, read_capture, read_archive, schedule, now
from src.fantasy.referee_context import team_context, player_context, require, utc

EASTERN=ZoneInfo("America/New_York")
SHADOW="docs/referee-shadow"
SEED=SHADOW+"/history-cache.json"

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def canonical(rows):
    return hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()

def load(path):
    return json.loads(path.read_text())

def dump(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")

def validate_cache(cache):
    rows=cache["rows"]
    require(cache["schema"]==1 and cache["rows_sha256"]==canonical(rows),"Invalid history cache hash")
    require(len({r["game_id"] for r in rows})==len(rows),"Duplicate cached games")
    for r in rows:
        require(r["crew_status"]=="realized_postgame" and r["state"] in {"OFF","FINAL"}
                and len(set(r["refs"]))==2 and len(r["refs"])==2 and
                utc(r["retrieved_at_utc"])>utc(r["start_time_utc"]) and
                r["source_url"]==f"https://api-web.nhle.com/v1/gamecenter/{r['game_id']}/right-rail"
                and len(r["source_sha256"])==64,"Unverified historical cache row")
    return rows

def capture_rows(games,pregame):
    """New source capture with raw SHA validation in scratch only, no metered API."""
    if not games: return [],[]
    with TemporaryDirectory() as tmp:
        dest=Path(tmp)/"capture"
        capture(games,dest,4,pregame,{},0)
        rows=read_capture(dest/("assignments.json" if pregame else "history.json"),
                          "pregame" if pregame else "historical")
        return rows,load(dest/"manifest.json")["missing_games"]

def refresh_history(repo, day, rows_capture=capture_rows):
    path=repo/SEED
    cache=load(path)
    rows=validate_cache(cache)
    if cache.get("last_attempt_et")==day: return rows,cache.get("missing_games",[])
    fixtures=read_archive(repo/"docs/history",ends_before=day)
    known={r["game_id"] for r in rows}
    pending=[g for g in fixtures if g["game_id"] not in known]
    # Small finite daily budget; repeated scheduled runs do not refetch history.
    pending=sorted(pending,key=lambda g:(g["game_date"],g["game_id"]))[:25]
    new,missing=rows_capture(pending,False)
    require(not ({r["game_id"] for r in new}&known),"History cache would overwrite a game")
    require({r["game_id"] for r in new}<= {g["game_id"] for g in pending},"Unexpected history capture")
    rows=sorted(rows+new,key=lambda r:(r["game_date"],r["game_id"]))
    cache=dict(schema=1,rows=rows,rows_sha256=canonical(rows),last_attempt_et=day,
               newly_captured_games=len(new),missing_games=missing,
               provenance="Official NHL right-rail, realized postgame crew and team counts; per-row source hashes preserved")
    validate_cache(cache)
    dump(path,cache)
    return rows,missing

def verified_bundle(repo,day):
    path=repo/"docs/status.json"
    if not path.exists(): return None,"missing_status"
    status=load(path);public=status.get("surfaces",{}).get("public",{})
    if status.get("target_date")!=day or public.get("status")!="published":
        return None,"no_current_published_slate"
    if not status.get("slate",{}).get("games"): return None,"no_games"
    path=(repo/public["bundle_path"]).resolve()
    frozen=(repo/"outputs/per_game_forecast/frozen").resolve()
    require(path.parent==frozen and path.name.startswith("daily_"),"Unexpected bundle path")
    manifest=path/"manifest.json"
    require(digest(manifest)==public["bundle_manifest_sha256"],"Frozen bundle manifest hash mismatch")
    meta=load(manifest)
    require(meta["date"]==day,"Bundle date mismatch")
    players=path/"player_projections.csv"
    require(digest(players)==meta["files"]["player_projections.csv"],"Frozen player forecast hash mismatch")
    with players.open() as stream:
        records=list(csv.DictReader(stream))
    require(len(records)==meta["rows"]["player_projections.csv"],"Frozen forecast row count mismatch")
    require(all(r["released_at_utc"]==meta["released_at_utc"] for r in records),"Mixed player issue times")
    return (path,meta,records),None

def publish(repo, day, *, clock=now,schedule_fn=schedule,rows_capture=capture_rows):
    repo=Path(repo).resolve()
    bundle,reason=verified_bundle(repo,day)
    if not bundle: return {"status":reason}
    path,meta,players=bundle
    observed=utc(clock())
    public_issue=utc(meta["released_at_utc"])
    require(public_issue<=observed,"Frozen bundle issued in future")
    # Eligibility from frozen pregame projections, cross-checked against current schedule.
    starts={}; teams={}
    for p in players:
        if p["issue_timing"]!="pregame":continue
        gid=int(p["game_id"]); start=utc(p["start_time_utc"])
        require(starts.setdefault(gid,start)==start,"Conflicting public puck drop")
        teams.setdefault(gid,set()).add(p["team"])
    upcoming={gid for gid,start in starts.items() if observed<start}
    if not upcoming:return {"status":"all_games_locked"}
    try:
        games,_=schedule_fn(day,day)
    except Exception as e:
        return {"status":"schedule_unavailable","error":type(e).__name__}
    mapped={}
    for g in games:
        gid=g["game_id"]
        if (gid in upcoming and g["state"] in {"PRE","FUT"}
                and utc(g["start_time_utc"])==starts[gid] and
                teams[gid]=={g["home"],g["away"]}):
            mapped[gid]=g
    if not mapped:return {"status":"no_verified_upcoming_games"}
    # Refresh historical cache, then recalculate before NHL requests (clock advances).
    history,history_gaps=refresh_history(repo,day,rows_capture)
    eligible=[g for g in mapped.values() if utc(clock())<starts[g["game_id"]]]
    if not eligible:return {"status":"all_games_locked"}
    assignments,capture_gaps=rows_capture(eligible,True)
    stamp=utc(clock())
    assignment_by_id={r["game_id"]:r for r in assignments}
    require(len(assignment_by_id)==len(assignments),"Duplicate captured assignments")
    contexts=[]
    for g in eligible:
        if stamp>=starts[g["game_id"]]:continue
        contexts.extend(team_context(history,g,assignment_by_id.get(g["game_id"]),stamp))
    if not contexts:return {"status":"all_games_locked"}
    lookup={(x["game_id"],x["team"]):x for x in contexts}
    rows=[];player_gaps=[]
    for p in players:
        if (p["model"]!="pp_opportunity_trial" or
                p["selected_for_trial"].lower()!="true" or p["issue_timing"]!="pregame"):continue
        key=(int(p["game_id"]),p["team"])
        if key in lookup:
            try:rows.append(player_context(p,lookup[key]))
            except (KeyError,ValueError):
                player_gaps.append({"game_id":key[0],"player_id":int(p["player_id"]),"reason":"invalid_exposure"})
    require(len({(r["game_id"],r["player_id"]) for r in rows})==len(rows),"Duplicate selected shadow player")
    # No repeated publications when neither crew nor model/context coverage changed.
    signature=canonical({"bundle":digest(path/"manifest.json"),
        "history":canonical(history), "context":[{k:v for k,v in x.items() if k!="issue_at_utc"}
        for x in contexts], "assignments":[(r["game_id"],r["refs"]) for r in assignments
        if (r["game_id"],r["home"]) in lookup]})
    latest=repo/SHADOW/"latest.json"
    if latest.exists() and load(latest).get("signature")==signature:
        return {"status":"unchanged","coverage":len(contexts)}
    dest=repo/SHADOW/"versions"/day/stamp.strftime("%Y%m%dT%H%M%S%fZ")
    dest.mkdir(parents=True,exist_ok=False)
    # Only public NHL fields from bounded validated rows; never stage raw payloads or ESPN snapshots.
    dump(dest/"team_context.json",contexts)
    dump(dest/"player_context.json",rows)
    dump(dest/"assignments.json",[a for a in assignments if (a["game_id"],a["home"]) in lookup])
    meta_out=dict(status="published_shadow",date=day,issue_at_utc=stamp.isoformat(),
        public_bundle=str(path.relative_to(repo)),public_bundle_manifest_sha256=digest(path/"manifest.json"),
        public_bundle_issue_utc=public_issue.isoformat(),history_rows=len(history),
        history_rows_sha256=canonical(history),game_count=len({x["game_id"] for x in contexts}),
        available_team_rows=sum(x["status"]=="pregame_crew_shadow" for x in contexts),
        team_rows=len(contexts),player_rows=len(rows),missing_fixture_ids=sorted(upcoming-set(mapped)),
        capture_gaps=capture_gaps,history_gaps=history_gaps,player_gaps=player_gaps,
        model_policy="shadow_only_no_selected_policy_change",signature=signature,
        files={p.name:digest(p) for p in dest.iterdir()})
    dump(dest/"manifest.json",meta_out)
    dump(latest,dict(meta_out,version_path=str(dest.relative_to(repo)),
                     manifest_sha256=digest(dest/"manifest.json")))
    return meta_out

def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument("--repo",type=Path,default=ROOT);p.add_argument("--date")
    args=p.parse_args(); actual=datetime.now(EASTERN).date().isoformat()
    date=args.date or actual
    if date!=actual:
        print(json.dumps({"status":"not_current_et_date","target_date":date,"today_et":actual}));return
    print(json.dumps(publish(args.repo,date),indent=2))
if __name__=="__main__":main()
