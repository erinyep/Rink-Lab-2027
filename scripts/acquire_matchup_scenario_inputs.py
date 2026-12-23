#!/usr/bin/env python3
"""Acquire private, sanitized ESPN scenario inputs for both sides.

No future forecasts are invented; no raw response, auth, or owner data is saved.
Daily historical applied lineups and source-0 per-scoring-period stats are
captured separately so exact exposure can be verified before modeling.
"""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import csv
import hashlib
import json
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.fantasy.espn_client import ESPNConfig, connect_espn
from src.fantasy.espn_snapshot import _roster_rows
from src.fantasy.matchup_challenger import finite, matchup_ratio
from espn_api.hockey.constant import PRO_TEAM_MAP

# Names/positions from the existing read-only integration, only these fields.
ROSTER_FIELDS=('fantasy_team_id','espn_player_id','player_name','primary_position',
               'eligible_slots','lineup_slot','nhl_team','injury_status','roster_entry_status')
# espn-api labels 8 and 26 as unconfirmed minutes/TOI. Preserve candidate
# evidence privately; do not convert units or assume exposure until verified.
STAT_IDS=('0','1','3','4','6','8','13','14','15','17','26','27','29','31','34','38')


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_matchup(snapshot,team_id):
    meta=json.loads((snapshot/'metadata.json').read_text())
    f=snapshot/'matchups.csv'
    expected=meta['files']['matchups.csv']
    if _sha(f)!=(expected['sha256'] if isinstance(expected,dict) else expected):
        raise ValueError('Matchup snapshot hash mismatch')
    with f.open() as h:
        matches=[r for r in csv.DictReader(h)
                 if str(team_id) in (r['home_team_id'],r['away_team_id'])]
    if len(matches)!=1 or not matches[0]['away_team_id']:
        raise ValueError('Exactly one two-sided matchup required')
    m=matches[0]
    ids={int(m['home_team_id']),int(m['away_team_id'])}
    return meta,m,ids


def extract_daily_rows(data,period,matchup,team_ids):
    """Read only a specific two-sided matchup's period roster, actual split.

    No use of generic season stats, matchup totals, projected splits, or a
    BoxPlayer's last stats split (order isn't an actuals guarantee).
    """
    pairs=[]
    for m in data.get('schedule',[]):
        if m.get('matchupPeriodId')!=int(matchup):
            continue
        sides=[m.get('home',{}),m.get('away',{})]
        if {s.get('teamId') for s in sides}!=team_ids:
            continue
        pairs.append(sides)
    if len(pairs)!=1:
        raise ValueError('Period matchup could not be identified')
    result=[]
    for side in pairs[0]:
        entries=side.get('rosterForCurrentScoringPeriod',{}).get('entries')
        if not isinstance(entries,list) or not entries:
            raise ValueError('Current scoring-period lineup unavailable')
        seen=set()
        for entry in entries:
            player=entry.get('playerPoolEntry',{}).get('player') or entry.get('player',{})
            pid=player.get('id',entry.get('playerId'))
            slot=entry.get('lineupSlotId')
            if pid is None or slot is None or pid in seen:
                raise ValueError('Missing or duplicate period player/slot')
            seen.add(pid)
            candidates=[s for s in player.get('stats',[])
                        if s.get('statSourceId')==0 and s.get('scoringPeriodId')==period
                        and isinstance(s.get('stats'),dict)]
            # A matching scoringPeriodId is necessary, but a source-0 split
            # can still be absent or ambiguous. Unknown stays unknown.
            actual=candidates[0]['stats'] if len(candidates)==1 else {}
            stat={k:finite(actual.get(k)) for k in STAT_IDS}
            result.append(dict(scoring_period=period,team_id=side['teamId'],
                player_id=pid,lineup_slot_id=slot,position_id=player.get('defaultPositionId'),
                actual_split_count=len(candidates),**{'stat_'+k:v for k,v in stat.items()}))
    return result


def reconcile_current_totals(rows,saved):
    """Only admit exact exposure candidates that reconcile saved league scores.

    Unknown stat units, split gaps and in-progress snapshots must not silently
    produce ratio denominators. The raw 8/26 field candidates are tested for
    seconds vs minutes using the saved rate, never by guessing magnitude.
    """
    out={}
    event_ids={'G':'13','A':'14','+/-':'15','PIM':'17','SOG':'29','HIT':'31','PPP':'38',
               'W':'1','GS':'0'}
    for side,summary in saved.items():
        active=[r for r in rows if r['team_id']==summary['team_id'] and
                r['lineup_slot_id'] in range(7)]
        totals={}
        # Zero game participants must be explicit, not inferred from missing fields.
        if not active or any(r['actual_split_count']!=1 or r['stat_34'] not in (0,1) for r in active):
            out[side]={'status':'unavailable_active_actual_split_or_gp_missing','current':None}
            continue
        skaters=[r for r in active if r['lineup_slot_id']!=5 and r['stat_34']==1]
        goalies=[r for r in active if r['lineup_slot_id']==5 and r['stat_34']==1]
        def sumstat(pop,key):
            values=[finite(r.get('stat_'+key)) for r in pop]
            return sum(values) if all(v is not None for v in values) else None
        for cat,key in event_ids.items():
            value=sumstat(goalies if cat in ('W','GS') else skaters,key)
            if value is None or summary['scores'].get(cat)!=value:
                totals[cat]=None
            else:
                totals[cat]=value
        if any(v is None for v in totals.values()):
            out[side]={'status':'unavailable_count_totals_do_not_reconcile','current':None}
            continue
        totals['skater_appearances']=len(skaters)
        totals['saves']=sumstat(goalies,'6')
        totals['shots_against']=sumstat(goalies,'3')
        totals['goals_against']=sumstat(goalies,'4')
        for category,raw,denominator,numerator in (
                ('ATOI',sumstat(skaters,'26'),'skater_appearances','toi_minutes'),
                ('GAA',sumstat(goalies,'8'),'goalie_minutes','goals_against')):
            expected=summary['scores'].get(category)
            if category=='ATOI' and expected is not None:
                expected/=60
            choices=[]
            if raw is not None:
                for factor in (1.,1./60):
                    candidate=dict(totals)
                    candidate['toi_minutes' if category=='ATOI' else 'goalie_minutes']=raw*factor
                    observed=matchup_ratio(category,candidate)
                    if observed is not None and expected is not None and abs(observed-expected)<=.001:
                        choices.append(raw*factor)
                    elif raw==0 and not (skaters if category=='ATOI' else goalies):
                        choices.append(0.)
            totals['toi_minutes' if category=='ATOI' else 'goalie_minutes']=(choices[0] if choices and
                        len(set(choices))==1 else None)
        if totals['shots_against'] not in (None,0):
            sv=matchup_ratio('SV%',totals)
            expected=summary['scores'].get('SV%')
            if sv is None or expected is None or abs(sv-expected)>.001:
                totals['saves']=totals['shots_against']=None
        out[side]={'status':'reconciled_counts_ratios_only_where_verified','current':totals}
    return out


def extract_period_games(data, periods):
    """Exact ESPN period -> pro-team fixtures, corroborated by both teams.

    A period with zero entries is an off-day only if every current NHL team's
    schedule is present and responds with mutually consistent game records.
    """
    teams=data['settings']['proTeams']
    expected=set(PRO_TEAM_MAP)-{24}  # retired Arizona ID; active Utah is distinct
    indexed={t['id']:t for t in teams if t.get('id') in expected}
    if set(indexed)!=expected or any(not isinstance(t.get('proGamesByScoringPeriod'),dict) for t in indexed.values()):
        raise ValueError('ESPN pro-team schedule coverage incomplete')
    games=[];complete=[]
    for period in periods:
        observed={}
        for tid,t in indexed.items():
            for g in t['proGamesByScoringPeriod'].get(str(period),[]):
                home,away=g['homeProTeamId'],g['awayProTeamId']
                if tid not in (home,away) or home==away or not {home,away}<=expected:
                    raise ValueError('ESPN schedule fixture sides invalid')
                key=(home,away,int(g['date']))
                observed.setdefault(key,set()).add(tid)
        for (home,away,stamp),sides in observed.items():
            if sides!={home,away}:
                raise ValueError('ESPN pro-game fixture lacks two-side corroboration')
            games.append(dict(scoring_period=period,home_team=PRO_TEAM_MAP[home],away_team=PRO_TEAM_MAP[away],
                              start_utc=datetime.fromtimestamp(stamp/1000,timezone.utc).isoformat()))
        complete.append(period)
    return games,complete


def acquire(league,snapshot,team_id):
    meta,m,ids=read_matchup(snapshot,team_id)
    matchup=int(m['matchup_period'])
    if int(league.currentMatchupPeriod)!=matchup or int(league.current_week)!=int(meta['current_scoring_period']):
        raise ValueError('Snapshot is not current; refresh the ESPN snapshot first')
    periods=league.matchup_ids.get(matchup) or league.matchup_ids.get(str(matchup))
    if not periods:
        raise ValueError('ESPN matchup scoring-period schedule unavailable')
    periods=sorted({int(p) for p in periods})
    current=int(league.current_week)
    if current not in periods:
        raise ValueError('Current period is not within ESPN matchup schedule')
    historical=[];future=[];missing=[]
    try:
        period_games,period_schedule_complete=extract_period_games(league.espn_request.get_pro_schedule(),periods)
    except (ValueError,KeyError,TypeError,OverflowError):
        period_games,period_schedule_complete=[],[]
        missing.append(dict(kind='period_pro_schedule_unavailable'))
    filters={'schedule':{'filterMatchupPeriodIds':{'value':[matchup]}}}
    for period in periods:
        if period>current:
            try:
                league.current_week=period
                rows=[r for r in _roster_rows(league) if r['fantasy_team_id'] in ids]
                if {r['fantasy_team_id'] for r in rows}!=ids:
                    raise ValueError('A future opponent roster is missing')
                future.extend(dict(scoring_period=period,**{k:r.get(k) for k in ROSTER_FIELDS}) for r in rows)
            except (ValueError,KeyError,TypeError):
                missing.append(dict(scoring_period=period,kind='future_roster_unavailable'))
            finally:
                league.current_week=current
        else:
            try:
                raw=league.espn_request.league_get(params={'view':['mMatchupScore','mScoreboard'],
                    'scoringPeriodId':period},headers={'x-fantasy-filter':json.dumps(filters)})
                historical.extend(extract_daily_rows(raw,period,matchup,ids))
            except (ValueError,KeyError,TypeError):
                missing.append(dict(scoring_period=period,kind='actual_lineup_unavailable'))
    # Current category scores are the binding reconciliation target. Missing
    # actual period sources invalidate the cumulative exposure calculation.
    cat_path=snapshot/'matchup_categories.csv'
    expected=meta['files']['matchup_categories.csv']
    if _sha(cat_path)!=(expected['sha256'] if isinstance(expected,dict) else expected):
        raise ValueError('Category snapshot hash mismatch')
    opponent_id=next(x for x in ids if x!=team_id)
    saved={side:{'team_id':tid,'scores':{}} for side,tid in [('own',team_id),('opponent',opponent_id)]}
    with cat_path.open() as f:
        for row in csv.DictReader(f):
            if int(row['matchup_period'])!=matchup:
                continue
            for side in saved.values():
                if int(row['team_id'])==side['team_id']:
                    side['scores'][row['category']]=finite(row['score'])
    reconciled=(None if any(r['kind']=='actual_lineup_unavailable' for r in missing)
                else reconcile_current_totals(historical,saved))
    return dict(schema_version=1,source='ESPN period-scoped mMatchupScore/mScoreboard, mRoster/mTeam',
                acquired_at_utc=datetime.now(timezone.utc).isoformat(),
                snapshot_sha256=_sha(snapshot/'metadata.json'),matchup_period=matchup,
                team_ids={'own':team_id,'opponent':next(x for x in ids if x!=team_id)},
                scoring_periods=periods,current_scoring_period=current,
                period_games=period_games,period_schedule_complete=period_schedule_complete,
                historical_player_periods=historical,future_rosters=future,missing=missing,reconciled_current=reconciled,
                status='requires_exposure_reconciliation_and_future_forecasts',
                notes=['Future lineups are saved assumptions, not verified future participation.',
                       'Stat IDs 8/26 are admitted only on unique unit reconciliation against the saved ratio; otherwise withheld.',
                       "Today's partial actuals and previous periods must reconcile against the saved ESPN matchup before use.",
                       'This private artifact is not published or accepted as a completed simulation input.'])


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--snapshot',type=Path,required=True)
    ap.add_argument('--team-id',type=int,required=True)
    ap.add_argument('--out',type=Path,required=True,help='New private JSON file under data/processed/espn/')
    args=ap.parse_args()
    private=(ROOT/'data/processed/espn').resolve()
    if not args.out.resolve().is_relative_to(private):
        raise ValueError('Scenario inputs must stay in the private ESPN directory')
    config=ESPNConfig.from_env()
    result=acquire(connect_espn(config),args.snapshot,args.team_id)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False)
    print('Private scenario input counts: historical',len(result['historical_player_periods']),
          'future',len(result['future_rosters']),'missing period sources',len(result['missing']))
    print('Weekly probability status:',result['status'])


if __name__=='__main__':
    main()
