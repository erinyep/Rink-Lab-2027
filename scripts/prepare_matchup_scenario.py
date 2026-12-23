#!/usr/bin/env python3
"""Produce private remaining-matchup shadow inputs, or explicit missingness.

Requires authenticated period-roster/schedule evidence AND hash-verified,
pregame per-date NHL forecast artifacts plus explicit appearance/start
assumptions. Never use today's means as predictions for later games.
"""
import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
import ast
import csv
import hashlib
import json
import sys
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import pandas as pd
from src.fantasy.availability import excluded_by_status
from src.fantasy.decisions import active_slots, category_rules, fit_lineup
from src.fantasy.forecast_policy import select_fantasy_projections
from src.fantasy.matchup_challenger import COUNT_EVENTS, finite, matchup_ratio, _validate
from src.fantasy.schedule import normalize_team

ET=ZoneInfo('America/New_York')
# ESPN SDK full names -> NHL abbreviations. Explicit legacy Utah mapping;
# Arizona retired, and an unmapped team is never interpreted as an off-day.
_NAMES={
 'Boston Bruins':'BOS','Buffalo Sabres':'BUF','Calgary Flames':'CGY',
 'Chicago Blackhawks':'CHI','Detroit Red Wings':'DET','Edmonton Oilers':'EDM',
 'Carolina Hurricanes':'CAR','Los Angeles Kings':'LAK','Dallas Stars':'DAL',
 'Montréal Canadiens':'MTL','New Jersey Devils':'NJD','New York Islanders':'NYI',
 'New York Rangers':'NYR','Ottawa Senators':'OTT','Philadelphia Flyers':'PHI',
 'Pittsburgh Penguins':'PIT','Colorado Avalanche':'COL','San Jose Sharks':'SJS',
 'St. Louis Blues':'STL','Tampa Bay Lightning':'TBL','Toronto Maple Leafs':'TOR',
 'Vancouver Canucks':'VAN','Washington Capitals':'WSH','Anaheim Ducks':'ANA',
 'Florida Panthers':'FLA','Nashville Predators':'NSH','Winnipeg Jets':'WPG',
 'Columbus Blue Jackets':'CBJ','Minnesota Wild':'MIN','Vegas Golden Knights':'VGK',
 'Seattle Kraken':'SEA','Utah Hockey Club':'UTA','Utah Mammoth':'UTA'}
ALIASES={normalize_team(k):v for k,v in _NAMES.items()}
ALIASES.update({normalize_team(v):v for v in _NAMES.values()})
RATE_FIELDS={'ATOI':('toi_minutes','skater_appearances'),
             'SV%':('saves','shots_against'),'GAA':('goals_against','goalie_minutes')}


def utc(value):
    if not isinstance(value,str):
        raise ValueError('Source timestamp missing')
    result=datetime.fromisoformat(value.replace('Z','+00:00'))
    if result.tzinfo is None:
        raise ValueError('Timezone-aware source timestamp required')
    return result.astimezone(timezone.utc)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checked(path,expected):
    if isinstance(expected,dict):
        expected=expected['sha256']
    if sha(path)!=expected:
        raise ValueError('Source hash mismatch')
    return path


def csv_rows(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def eligible_slots(value):
    if isinstance(value,list):
        return value
    if not isinstance(value,str):
        return []
    if value.startswith('['):
        result=ast.literal_eval(value)
        if not isinstance(result,list):
            raise ValueError('Invalid roster eligibility')
        return result
    return value.split('|') if value else []


def normalize_id(value):
    return str(int(value)) if value is not None and str(value).strip() else ''


def missing_summary(rows):
    return [dict(code=k,count=v) for k,v in sorted(Counter(r['code'] for r in rows).items())]


def prepare(*,meta,snapshot_sha,acquired,rules,current_rosters,crosswalk,
            bundle_dirs,assumptions_dir,policy,cutoff):
    """Read only in-memory private input and immutable artifacts; handles gaps."""
    missing=[];optional=[]
    provenance={}
    def absent(code,**details):
        missing.append(dict(code=code,**details))
    snapshot_time=utc(meta['retrieval_completed_at_utc'])
    target=snapshot_time.astimezone(ET).date()
    if (cutoff<snapshot_time or cutoff.astimezone(ET).date()!=target or
        cutoff-snapshot_time>timedelta(hours=6)):
        absent('stale_snapshot')
    try:
        acquired_time=utc(acquired['acquired_at_utc'])
        if acquired_time>cutoff or acquired_time<snapshot_time:
            absent('acquisition_cutoff_mismatch')
    except (KeyError,TypeError,ValueError):
        absent('acquisition_timestamp_missing')
        acquired_time=cutoff
    if (acquired.get('snapshot_sha256')!=snapshot_sha or
        acquired.get('matchup_period')!=meta.get('current_matchup_period') or
        acquired.get('current_scoring_period')!=meta.get('current_scoring_period') or
        rules.get('current_matchup_period')!=meta.get('current_matchup_period') or
        rules.get('current_scoring_period')!=meta.get('current_scoring_period') or
        rules.get('league_id')!=meta.get('league_id') or
        rules.get('season_id')!=meta.get('season_id')):
        absent('snapshot_or_rules_binding_mismatch')
    if utc(rules['retrieved_at_utc'])>cutoff or rules['rosterSettings']['lineupLocktimeType']!='INDIVIDUAL_GAME':
        absent('rules_cutoff_or_lineup_lock_unsupported')
    team_ids=acquired.get('team_ids',{})
    if set(team_ids)!={'own','opponent'} or len(set(team_ids.values()))!=2:
        absent('both_matchup_teams_required')
    ids={v:k for k,v in team_ids.items()}
    periods=acquired.get('scoring_periods',[])
    current=meta.get('current_scoring_period')
    remaining=sorted(p for p in periods if current is not None and p>=current)
    if not remaining or remaining[0]!=current or remaining!=list(range(remaining[0],remaining[-1]+1)):
        absent('remaining_scoring_periods_missing_or_nonconsecutive')
    if not set(remaining)<=set(acquired.get('period_schedule_complete',[])):
        absent('period_schedule_coverage_missing')
    if any(r.get('kind')=='future_roster_unavailable' and r.get('scoring_period') in remaining
           for r in acquired.get('missing',[])):
        absent('future_roster_source_missing')
    categories=[x['name'] for x in category_rules(rules)]
    caps=active_slots(rules)
    q=rules['scoringSettings'].get('statQualificationMinimum',{})
    minimum=q.get('limitValue') if q.get('statId')==0 else None
    if any(c in ('W','GAA','SV%') for c in categories) and minimum is None:
        absent('goalie_qualification_rule_missing')
    totals={}
    for side in ('own','opponent'):
        reconciled=(acquired.get('reconciled_current') or {}).get(side,{})
        row=reconciled.get('current')
        if reconciled.get('status')!='reconciled_counts_ratios_only_where_verified' or not isinstance(row,dict):
            absent('current_totals_not_reconciled',side=side)
            continue
        if any(finite(row.get(c)) is None for c in [*COUNT_EVENTS,'W','GS'] if c in categories or c=='GS'):
            absent('current_additive_category_missing',side=side)
        totals[side]=dict(row)
        for c,keys in RATE_FIELDS.items():
            if c in categories and any(finite(row.get(k)) is None for k in keys):
                optional.append(dict(code='rate_exposure_unverified',side=side,category=c))
                for k in keys:
                    if finite(row.get(k)) is None:
                        totals[side][k]=None
    # Complete ESPN schedule anchor: verify each scoring period's nonempty
    # fixture date against its current date + day offset; offdays have an
    # explicitly complete no-games period, not a missing schedule.
    fixtures={}
    for g in acquired.get('period_games',[]):
        p=g.get('scoring_period')
        if p not in remaining:
            continue
        try:
            start=utc(g['start_utc'])
            day=target+timedelta(days=p-current)
            if start.astimezone(ET).date()!=day:
                raise ValueError('Period date differs')
            home=ALIASES[normalize_team(g['home_team'])]
            away=ALIASES[normalize_team(g['away_team'])]
            if home==away:
                raise ValueError('Identical game teams')
            for team,opp,side in [(home,away,'home'),(away,home,'away')]:
                key=(p,team)
                if key in fixtures:
                    raise ValueError('Multiple team games in period')
                fixtures[key]=(day.isoformat(),team,opp,side,start)
        except (ValueError,TypeError,KeyError):
            absent('period_fixture_mapping_invalid',period=p)

    # Match every relevant player directly by ESPN-to-NHL identity. Reused
    # crosswalk IDs and future missing identities cause a gap, not a zero.
    cw={}
    for row in crosswalk:
        if row.get('match_status')!='matched' or not row.get('nhl_player_id'):
            continue
        eid=normalize_id(row['espn_player_id'])
        if eid in cw:
            absent('duplicate_crosswalk_id')
        cw[eid]=normalize_id(row['nhl_player_id'])
    rosters=[dict(r,scoring_period=current) for r in current_rosters if int(r['fantasy_team_id']) in ids]
    rosters.extend(r for r in acquired.get('future_rosters',[]) if r.get('scoring_period') in remaining and r.get('fantasy_team_id') in ids)
    grouped={}
    for r in rosters:
        grouped.setdefault((r['scoring_period'],int(r['fantasy_team_id'])),[]).append(r)
    for p in remaining:
        for team_id in ids:
            if not grouped.get((p,team_id)):
                absent('period_roster_missing',period=p,side=ids[team_id])
    expected=[]
    for (p,team_id),rows in grouped.items():
        seen=set();fixed=[]
        for r in rows:
            eid=normalize_id(r.get('espn_player_id'))
            if not eid or eid in seen:
                absent('duplicate_period_roster_identity',period=p,side=ids[team_id])
            seen.add(eid)
            slot=r['lineup_slot']
            active=slot in caps
            eligible=eligible_slots(r.get('eligible_slots'))
            if active:
                fixed.append(dict(id=eid,eligible=eligible,fixed_slot=slot))
            if not active and not (p==current and ids[team_id]=='own' and slot=='Bench'):
                continue
            required=active
            side=ids[team_id]
            try:
                team=ALIASES[normalize_team(r['nhl_team'])]
            except KeyError:
                (absent if required else lambda code,**kw:optional.append(dict(code=code,**kw)))(
                    'roster_team_mapping_missing',period=p,side=side)
                continue
            fixture=fixtures.get((p,team))
            if fixture is None:
                continue
            if p==current and fixture[-1]<=cutoff:
                if active:
                    absent('current_active_game_already_started',side=side)
                continue
            if p==current and excluded_by_status(r.get('injury_status')):
                # Current explicit operational exclusion; future recoveries
                # require their own frozen appearance assumption.
                continue
            expected.append((r,fixture,active,eligible,cw.get(eid),side))
        try:
            valid_lineup=fit_lineup(fixed,caps) is not None
        except ValueError:
            valid_lineup=False
        if not valid_lineup:
            absent('saved_active_slot_capacity_or_eligibility_invalid',period=p,side=ids[team_id])
    # Verify frozen bundle files and select unchanged reviewed fantasy means.
    forecasts={};goalies={};coverage={}
    for direct in bundle_dirs:
        try:
            manifest_path=direct/'manifest.json'
            manifest=json.loads(manifest_path.read_text())
            release=utc(manifest.get('released_at_utc') or manifest['finalized_at_utc'])
            day=manifest['date']
            if release>cutoff:
                raise ValueError('Bundle issued after cutoff')
            if day not in {(target+timedelta(days=p-current)).isoformat() for p in remaining}:
                raise ValueError('Bundle outside remaining window')
            provenance['bundle:'+day]=sha(manifest_path)
            if day in coverage:
                raise ValueError('Multiple frozen bundles for same day')
            paths={k:checked(direct/k,manifest['files'][k]) for k in
                   ['player_projections.csv','goalie_projections.csv','game_team_coverage.csv']}
            cov={}
            for r in csv_rows(paths['game_team_coverage.csv']):
                start=utc(r['start_time_utc'])
                if r['issue_timing']!='pregame' or release>=start or r['date']!=day:
                    continue
                key=(r['team'],r['opponent'],start)
                if key in cov:
                    raise ValueError('Duplicate fixture coverage')
                cov[key]=normalize_id(r['game_id'])
            coverage[day]=cov
            raw=pd.read_csv(paths['player_projections.csv'])
            selected=select_fantasy_projections(raw,day,policy) if not raw.empty else raw
            for r in selected.to_dict('records'):
                key=(normalize_id(r['game_id']),normalize_id(r['player_id']))
                if key in forecasts:
                    raise ValueError('Duplicate selected skater projection')
                if (r['issue_timing']=='pregame' and utc(r['released_at_utc'])==release
                    and utc(r['start_time_utc'])>release):
                    forecasts[key]=(r,release)
            for r in csv_rows(paths['goalie_projections.csv']):
                if r['model']!='goalie_history_baseline':
                    continue
                key=(normalize_id(r['game_id']),normalize_id(r['player_id']))
                if key in goalies:
                    raise ValueError('Duplicate goalie baseline')
                if (r['issue_timing']=='pregame' and utc(r['released_at_utc'])==release
                    and utc(r['start_time_utc'])>release):
                    goalies[key]=(r,release)
        except (KeyError,ValueError,TypeError,OSError,OverflowError):
            absent('frozen_bundle_missing_or_invalid')
    assumptions={}
    if assumptions_dir:
        try:
            mpath=assumptions_dir/'manifest.json'
            am=json.loads(mpath.read_text())
            issue=utc(am['released_at_utc'])
            if issue>cutoff or am.get('scope')!='explicit_pregame_appearance_scenarios':
                raise ValueError('Invalid assumption manifest cutoff/scope')
            provenance['appearance_assumptions']=sha(mpath)
            for a in csv_rows(checked(assumptions_dir/'appearance_assumptions.csv',am['files']['appearance_assumptions.csv'])):
                key=(normalize_id(a['game_id']),normalize_id(a['player_id']))
                stamp=utc(a['source_as_of_utc'])
                p=finite(a['appearance_probability'])
                if key in assumptions or stamp>issue or p is None or not 0<=p<=1 or not a.get('source'):
                    raise ValueError('Unverified/duplicate appearance assumption')
                assumptions[key]=(a,issue)
        except (KeyError,ValueError,TypeError,OSError,OverflowError):
            absent('appearance_assumptions_missing_or_invalid')
    else:
        absent('explicit_appearance_assumption_manifest_missing')
    players=[]
    for r,fixture,active,eligible,nhl_id,side in expected:
        day,team,opp,game_side,start=fixture
        def problem(code):
            target_errors=missing if active else optional
            target_errors.append(dict(code=code,side=side,date=day))
        gid=coverage.get(day,{}).get((team,opp,start))
        if not gid:
            problem('needed_fixture_frozen_projection_missing')
            continue
        if not nhl_id:
            problem('player_crosswalk_missing')
            continue
        key=(gid,nhl_id)
        go=r['primary_position']=='Goalie'
        if go!=(r['lineup_slot']=='Goalie') and active:
            problem('goalie_slot_position_mismatch')
            continue
        record=(goalies if go else forecasts).get(key)
        if record is None or record[0]['team']!=team or record[0]['opponent']!=opp or utc(record[0]['start_time_utc'])!=start:
            problem('needed_player_game_projection_missing')
            continue
        assume=assumptions.get(key)
        if assume is None or assume[1]>=start or float(assume[0]['appearance_probability'])<0:
            problem('needed_player_appearance_assumption_missing')
            continue
        pred,rel=record
        a,issued=assume
        p=float(a['appearance_probability'])
        row=dict(id=f'{gid}:{nhl_id}',game_id=gid,player_id=nhl_id,
                 espn_player_id=normalize_id(r['espn_player_id']),player_name=r['player_name'],
                 date=day,side=side,game_side=game_side,start_utc=start.isoformat(),
                 source_as_of_utc=max(rel,issued,acquired_time).isoformat(),
                 active=active,is_goalie=go,eligible=eligible,appearance_probability=p,
                 action_eligible=day==target.isoformat() and side=='own')
        if go:
            row.update(shots_against=finite(pred.get('shots_against_if_full_start')),
                       goals_against=finite(pred.get('goals_against_if_full_start')),
                       minutes=finite(pred.get('conditional_minutes_assumption')),
                       home_win_probability=finite(a.get('home_win_probability')))
            if any(row[k] is None for k in ('shots_against','goals_against','minutes','home_win_probability')):
                problem('goalie_projection_or_shared_win_assumption_missing')
                continue
        else:
            row['means']={e:finite(pred.get('expected_'+e+'_if_plays')) for e in
                          {*COUNT_EVENTS.values(),'toi_minutes'}}
            if any(v is None for v in row['means'].values()):
                problem('skater_category_projection_missing')
                continue
        players.append(row)

    report=dict(schema_version=1,status='inputs_incomplete',scope='matchup_remaining',
        complete=False,date=target.isoformat(),snapshot_as_of_utc=meta['retrieval_completed_at_utc'],
        as_of_utc=cutoff.isoformat(),snapshot_sha256=snapshot_sha,
        matchup_period=meta.get('current_matchup_period'),team_ids=team_ids,
        missing=missing,missingness=missing_summary(missing),optional_missingness=missing_summary(optional),
        expected_active_player_games=sum(x[2] for x in expected),matched_active_player_games=sum(x['active'] for x in players),
        provenance=provenance)
    if missing:
        return report
    report.update(status='scenario_ready',complete=True,goalie_minimum=minimum,
        matchup_end_date=(target+timedelta(days=remaining[-1]-current)).isoformat(),
        current=totals,players=players)
    try:
        for gid in {r['game_id'] for r in players if r['is_goalie']}:
            goalies_in_game=[r for r in players if r['is_goalie'] and r['game_id']==gid]
            if len({r['home_win_probability'] for r in goalies_in_game})!=1:
                raise ValueError('Inconsistent goalie game winner assumption')
            for game_side in ('home','away'):
                if sum(r['appearance_probability'] for r in goalies_in_game if r['game_side']==game_side)>1+1e-9:
                    raise ValueError('Goalie starter assumptions exceed one for team/game')
        _validate(report,categories,caps)
    except (ValueError,TypeError,KeyError):
        absent('complete_scenario_validation_failed')
        report.update(status='inputs_incomplete',complete=False,missingness=missing_summary(missing))
        report.pop('players',None)
        report.pop('current',None)
    return report


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--snapshot',required=True,type=Path)
    ap.add_argument('--acquired',required=True,type=Path)
    ap.add_argument('--rules',required=True,type=Path)
    ap.add_argument('--crosswalk',required=True,type=Path)
    ap.add_argument('--bundle',type=Path,action='append',default=[])
    ap.add_argument('--assumptions',type=Path)
    ap.add_argument('--out',required=True,type=Path)
    args=ap.parse_args()
    if not args.out.resolve().is_relative_to((ROOT/'data/processed/espn').resolve()):
        raise ValueError('Output must stay in private ESPN directory')
    meta_path=args.snapshot/'metadata.json'
    meta=json.loads(meta_path.read_text())
    roster=csv_rows(checked(args.snapshot/'rosters.csv',meta['files']['rosters.csv']))
    cw_rel=str(args.crosswalk.resolve().relative_to(ROOT))
    cw=csv_rows(checked(args.crosswalk,meta['files'][cw_rel]))
    rules=checked(args.rules/'rules.json',json.loads((args.rules/'metadata.json').read_text())['files']['rules.json'])
    acquired=json.loads(args.acquired.read_text())
    pairs=csv_rows(checked(args.snapshot/'matchups.csv',meta['files']['matchups.csv']))
    pair=acquired.get('team_ids',{})
    if not any({int(p['home_team_id']),int(p['away_team_id'])}==set(pair.values())
               for p in pairs if p.get('home_team_id') and p.get('away_team_id')):
        raise ValueError('Acquired sides do not match snapshot matchup')
    report=prepare(meta=meta,snapshot_sha=sha(meta_path),acquired=acquired,
        rules=json.loads(rules.read_text()),current_rosters=roster,crosswalk=cw,
        bundle_dirs=args.bundle,assumptions_dir=args.assumptions,
        policy=json.loads((ROOT/'config/fantasy_category_policy.json').read_text()),
        cutoff=datetime.now(timezone.utc))
    report['provenance'].update(acquired_sha256=sha(args.acquired),rules_sha256=sha(rules),crosswalk_sha256=sha(args.crosswalk))
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as f:
        json.dump(report,f,indent=2,allow_nan=False)
    print('Private scenario readiness:',report['status'],json.dumps(report['missingness']))
    print('Active player-games:',report['matched_active_player_games'],'/',report['expected_active_player_games'])


if __name__=='__main__':
    main()
