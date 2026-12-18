#!/usr/bin/env python3
"""Acquire cutoff-safe NHL per-game even-strength, PP and PK player exposure."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path

import pandas as pd
import requests
import truststore

ROOT = Path(__file__).resolve().parents[1]
URL = "https://api.nhle.com/stats/rest/en/skater/timeonice"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _toi_seconds(value):
    parts=str(value).split(':'); return int(parts[0])*60+int(parts[1]) if len(parts)==2 else 0

def fallback_frame(boxscore_snapshot, season, cutoff):
    """Degraded-safe TOI when Stats API is unavailable.

    Total TOI and shifts are exact from official boxscores. EV/PP/SH splits
    are estimated from each player's component shares in the most recent
    saved TOI snapshot before the cutoff (position-group shares if the
    player is absent), and labelled as estimated in the manifest. No
    target-day outcomes are used: only final games before the cutoff.
    """
    saved=sorted((ROOT/'data/processed/nhl').glob('game_toi_*/player_game_toi.csv'))
    shares={}
    group_shares={}
    source=None
    for path in reversed(saved):
        frame=pd.read_csv(path)
        frame=frame[(frame.season_id==season)&(frame.game_date<cutoff)]
        if frame.empty: continue
        source=str(path.relative_to(ROOT))
        totals=frame.groupby('player_id')[['toi_seconds','ev_toi_seconds','pp_toi_seconds','sh_toi_seconds']].sum()
        for pid,row in totals.iterrows():
            if row.toi_seconds>0:
                shares[int(pid)]=(row.ev_toi_seconds/row.toi_seconds,row.pp_toi_seconds/row.toi_seconds,row.sh_toi_seconds/row.toi_seconds)
        frame['group']=frame.position.eq('D').map({True:'D',False:'F'})
        gt=frame.groupby('group')[['toi_seconds','ev_toi_seconds','pp_toi_seconds','sh_toi_seconds']].sum()
        for group,row in gt.iterrows():
            group_shares[group]=(row.ev_toi_seconds/row.toi_seconds,row.pp_toi_seconds/row.toi_seconds,row.sh_toi_seconds/row.toi_seconds)
        break
    rows=[]
    for path in sorted(boxscore_snapshot.glob('boxscore_*.json')):
        box=json.loads(path.read_text())
        if (box.get('season')!=season or box.get('gameType')!=2
                or box.get('gameDate',cutoff)>=cutoff
                or box.get('gameState') not in {'OFF','FINAL'}):
            continue
        for side,other in [('homeTeam','awayTeam'),('awayTeam','homeTeam')]:
            team=box[side]['abbrev']; opp=box[other]['abbrev']
            players=box.get('playerByGameStats',{}).get(side,{})
            for group in ('forwards','defense'):
                for player in players.get(group,[]):
                    total=_toi_seconds(player.get('toi','00:00'))
                    if total<=0: continue
                    ev,pp,sh=shares.get(player['playerId'],group_shares.get('D' if group=='defense' else 'F',(1.0,0.0,0.0)))
                    # Estimated splits must not round PP exposure to zero:
                    # a player can record a PP point in a game after a
                    # saved snapshot in which they had no PP share, and
                    # downstream validation rightly rejects PP points
                    # without PP exposure. One estimated second is the
                    # minimum consistent with the labelled estimate.
                    pp_s=max(1,round(total*pp)) if total>1 else 0
                    sh_s=min(round(total*sh),total-pp_s); ev_s=total-pp_s-sh_s
                    rows.append(dict(player_id=player['playerId'],game_id=box['id'],
                        game_date=box['gameDate'],player_name=player['name']['default'],
                        team=team,opponent=opp,home_road='H' if side=='homeTeam' else 'R',
                        position=player.get('position',''),toi_seconds=total,
                        ev_toi_seconds=ev_s,pp_toi_seconds=pp_s,sh_toi_seconds=sh_s,
                        ot_toi_seconds=0,shifts=player.get('shifts',0),season_id=season))
    if not rows: raise ValueError('No final boxscores available for TOI fallback')
    frame=pd.DataFrame(rows).drop_duplicates(['game_id','player_id'])
    metadata={'source_url':'official NHL boxscores (api-web) + saved TOI snapshot shares',
        'season_id':season,'game_type':2,'before_game_date':cutoff,
        'degraded_fallback':True,'component_splits_estimated':True,
        'component_share_source':source,
        'method':'Stats API unavailable; exact total TOI/shifts from boxscores, EV/PP/SH estimated from saved snapshot shares'}
    return frame,metadata


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", required=True, type=date.fromisoformat,
                        help="Exclusive NHL game-date cutoff")
    parser.add_argument("--season", type=int, default=20262027)
    parser.add_argument("--raw-snapshot", type=Path, help="Reprocess saved source without network")
    parser.add_argument("--boxscore-snapshot", type=Path,
                        help="Cross-check positive-TOI player/game keys against saved NHL boxscores")
    args = parser.parse_args()
    cutoff = args.before.isoformat()
    frame = None
    if args.raw_snapshot:
        raw = args.raw_snapshot.resolve()
        metadata = json.loads((raw / "metadata.json").read_text())
        if metadata["season_id"] != args.season or metadata["before_game_date"] != cutoff:
            raise ValueError("Saved source season/cutoff mismatch")
        pages = []
        for name, expected in metadata["source_sha256"].items():
            path = raw / name
            if digest(path) != expected:
                raise ValueError(f"Source hash mismatch: {name}")
            pages.append(json.loads(path.read_text()))
    else:
        truststore.inject_into_ssl()
        probe_ok = True
        try:
            probe = requests.get(URL, params={"isAggregate": "false", "isGame": "true", "limit": 1},
                                 timeout=30, headers={"User-Agent": "Rink-Lab/0.1 research"})
            probe.raise_for_status()
            if not isinstance(probe.json().get("data"), list):
                raise ValueError("Invalid NHL time-on-ice response")
        except Exception:
            probe_ok = False
        if not probe_ok and args.boxscore_snapshot:
            frame, metadata = fallback_frame(args.boxscore_snapshot, args.season, cutoff)
            label = f"game_toi_{args.season}_fallback_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
            raw = ROOT / "data/raw/nhl/snapshots" / label
            raw.mkdir(parents=True, exist_ok=True)
            (raw / "metadata.json").write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n")
            pages = []
        else:
            started = datetime.now(timezone.utc)
            params = {
                "isAggregate": "false", "isGame": "true", "limit": 100,
                "sort": json.dumps([{"property": "gameId", "direction": "ASC"},
                                    {"property": "playerId", "direction": "ASC"}]),
            }

            # The Stats API caps an unbounded season query at 10,000 rows. It still
            # reports that capped total as if pagination were complete. Partition
            # by calendar month, recursively splitting any saturated range, so a
            # successful response cannot silently omit the newest player-games.
            range_pages = []
            partitions = []

            def acquire_range(start_date: date, end_date: date) -> None:
                expression = (f'seasonId={args.season} and gameTypeId=2 and '
                              f'gameDate>="{start_date}" and gameDate<"{end_date}"')
                range_params = {**params, "cayenneExp": expression}

                def fetch_range(offset: int) -> dict:
                    response = requests.get(URL, params={**range_params, "start": offset}, timeout=60,
                                            headers={"User-Agent": "Rink-Lab/0.1 research"})
                    response.raise_for_status()
                    payload = response.json()
                    if not isinstance(payload.get("data"), list) or "total" not in payload:
                        raise ValueError("Invalid NHL time-on-ice response")
                    return payload

                first = fetch_range(0)
                if first["total"] >= 10000:
                    days = (end_date - start_date).days
                    if days <= 1:
                        raise ValueError(f"NHL TOI query reached API row cap for {start_date}")
                    midpoint = start_date + timedelta(days=days // 2)
                    acquire_range(start_date, midpoint)
                    acquire_range(midpoint, end_date)
                    return
                offsets = list(range(0, first["total"], 100))

                with ThreadPoolExecutor(max_workers=4) as pool:
                    pages_for_range = [first, *pool.map(fetch_range, offsets[1:])]
                if any(page["total"] != first["total"] for page in pages_for_range):
                    raise ValueError("NHL pagination total changed during acquisition")
                range_pages.extend(pages_for_range)
                partitions.append({"start_date": start_date.isoformat(),
                                   "end_date_exclusive": end_date.isoformat(),
                                   "api_total": first["total"], "pages": len(pages_for_range),
                                   "request_parameters": range_params})

            season_start = date(int(str(args.season)[:4]), 7, 1)
            cursor = season_start
            while cursor < args.before:
                next_month = (cursor.replace(day=28) + timedelta(days=4)).replace(day=1)
                end_date = min(next_month, args.before)
                acquire_range(cursor, end_date)
                cursor = end_date
            pages = range_pages
            completed = datetime.now(timezone.utc)
            label = f"game_toi_{args.season}_{completed.strftime('%Y%m%dT%H%M%SZ')}"
            raw = ROOT / "data/raw/nhl/snapshots" / label
            raw.mkdir(parents=True, exist_ok=False)
            hashes = {}
            for index, page in enumerate(pages):
                path = raw / f"page_{index:06d}.json"
                path.write_text(json.dumps(page, indent=2, sort_keys=True) + "\n")
                hashes[path.name] = digest(path)
            metadata = {
                "source_url": URL, "request_parameters": params,
                "season_id": args.season, "game_type": 2, "before_game_date": cutoff,
                "retrieval_started_at_utc": started.isoformat(),
                "retrieval_completed_at_utc": completed.isoformat(),
                "api_total": sum(part["api_total"] for part in partitions),
                "pages": len(pages), "partitions": partitions, "source_sha256": hashes,
                "method": "NHL Stats API JSON, date-partitioned queries with stable gameId/playerId ordering, pages of 100",
            }
            (raw / "metadata.json").write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n")
    if frame is None:
        rows = [row for page in pages for row in page["data"]]
        source = pd.DataFrame(rows)
        if len(source) != metadata["api_total"] or source.empty:
            raise ValueError("Incomplete or empty NHL pagination")
        rename = {
            "playerId": "player_id", "gameId": "game_id", "gameDate": "game_date",
            "skaterFullName": "player_name", "teamAbbrev": "team",
            "opponentTeamAbbrev": "opponent", "homeRoad": "home_road",
            "positionCode": "position", "timeOnIce": "toi_seconds",
            "evTimeOnIce": "ev_toi_seconds", "ppTimeOnIce": "pp_toi_seconds",
            "shTimeOnIce": "sh_toi_seconds", "otTimeOnIce": "ot_toi_seconds", "shifts": "shifts",
        }
        frame = source[list(rename)].rename(columns=rename)
        frame["season_id"] = args.season
    if frame[["game_id", "player_id", "game_date"]].isna().any().any():
        raise ValueError("Missing player/game/date key")
    if frame.duplicated(["game_id", "player_id"]).any():
        raise ValueError("Duplicate player/game exposure rows")
    if (frame.game_date >= cutoff).any() or not frame.game_id.astype(str).str.startswith(str(args.season)[:4] + "02").all():
        raise ValueError("Game dates or IDs violate season/type/cutoff")
    time_cols = [column for column in frame if column.endswith("_seconds")]
    if frame[time_cols].isna().any().any() or frame[time_cols].lt(0).any().any():
        raise ValueError("Missing or negative player exposure")
    frame["toi_components_agree"] = frame.toi_seconds.eq(
        frame.ev_toi_seconds + frame.pp_toi_seconds + frame.sh_toi_seconds
    )
    validation = {
        "rows": len(frame), "games": int(frame.game_id.nunique()),
        "players": int(frame.player_id.nunique()), "first_game_date": frame.game_date.min(),
        "last_game_date": frame.game_date.max(),
        "toi_component_disagreements": int((~frame.toi_components_agree).sum()),
        "max_toi_minutes": float(frame.toi_seconds.max() / 60),
        "zero_toi_rows": int(frame.toi_seconds.eq(0).sum()),
        "boxscore_comparison": "not_requested",
    }
    if args.boxscore_snapshot:
        observed = set()
        for path in args.boxscore_snapshot.glob("boxscore_*.json"):
            box = json.loads(path.read_text())
            if (box.get("season") != args.season or box.get("gameType") != 2
                    or box.get("gameDate", cutoff) >= cutoff
                    or box.get("gameState") not in {"OFF", "FINAL"}):
                continue
            for side in ("awayTeam", "homeTeam"):
                players = box.get("playerByGameStats", {}).get(side, {})
                for group in ("forwards", "defense"):
                    for player in players.get(group, []):
                        if player.get("toi", "00:00") not in {"00:00", "0:00"}:
                            observed.add((box["id"], player["playerId"]))
        keys = set(frame.loc[frame.toi_seconds.gt(0), ["game_id", "player_id"]].itertuples(index=False, name=None))
        validation["boxscore_comparison"] = {
            "observed_keys": len(observed), "toi_keys": len(keys),
            "missing_from_toi": sorted(observed - keys),
            "absent_from_boxscores": sorted(keys - observed),
        }
        if keys != observed:
            raise ValueError(f"Player/game exposure coverage differs from boxscores: {validation['boxscore_comparison']}")
    out = ROOT / "data/processed/nhl" / raw.name
    out.mkdir(parents=True, exist_ok=True)
    path = out / "player_game_toi.csv"
    frame.sort_values(["game_id", "player_id"]).to_csv(path, index=False)
    report = {**metadata, "raw_snapshot": str(raw.relative_to(ROOT)),
              "processed_csv": str(path.relative_to(ROOT)), "output_sha256": digest(path),
              "validation": validation,
              "units": "All time columns are seconds. OT overlaps EV/PP/SH; do not add OT to components."}
    (out / "manifest.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"output": str(path.relative_to(ROOT)), "validation": validation}, indent=2))


if __name__ == "__main__":
    main()
