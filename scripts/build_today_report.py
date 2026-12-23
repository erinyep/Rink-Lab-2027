#!/usr/bin/env python3
"""Build a local, category-aware decision report from immutable input snapshots."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import pandas as pd
from src.fantasy.decisions import active_slots, category_rules, fit_lineup, dominates, acquisition_window_open, category_comparison, goalie_qualification
from src.fantasy.availability import excluded_by_status
from src.fantasy.forecast_policy import select_fantasy_projections
from src.fantasy.schedule import normalize_team, LEGACY_TEAM_ALIASES
from src.fantasy.team_context import add_team_context, context_from_bundle, context_from_direct
from src.fantasy.market_odds import add_market_display
from src.fantasy.matchup_challenger import conditional_action_delta, simulate_matchup, finite, matchup_ratio
from scripts.validate_daily_bundle import validate


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def records(frame):
    return json.loads(frame.to_json(orient='records'))


def read_verified(snapshot, filename):
    metadata=json.loads((snapshot/'metadata.json').read_text())
    expected=metadata['files'][filename]
    if isinstance(expected,dict):expected=expected['sha256']
    if sha(snapshot/filename)!=expected:raise ValueError(f'Input hash mismatch: {filename}')
    return pd.read_csv(snapshot/filename)


def normalize_espn_id(value):
    """Normalize numeric IDs serialized as ints, floats or strings in CSVs."""
    if pd.isna(value):
        return ''
    try:
        return str(int(value))
    except (TypeError, ValueError, OverflowError):
        return str(value).strip()


def match_streamer_candidates(available, crosswalk, rostered_ids):
    """Select free agents with a unique NHL identity across the ESPN pool."""
    watch = available.merge(crosswalk, on='espn_player_id', how='left', validate='one_to_one')
    watch = watch.loc[
        watch.availability_status.eq('FREEAGENT')
        & watch.injury_status.eq('ACTIVE')
        & ~watch.espn_player_id.map(normalize_espn_id).isin(rostered_ids)
        & watch.nhl_player_id.notna()
    ]
    # An alternate ESPN ID can point to a player already on a league roster.
    ambiguous_ids = crosswalk.loc[crosswalk.nhl_player_id.duplicated(keep=False), 'nhl_player_id']
    ambiguous = watch.nhl_player_id.isin(ambiguous_ids)
    return watch.loc[~ambiguous], watch.loc[ambiguous, 'nhl_player_id'].nunique()


def fits_open_slot(baseline, candidate, capacities):
    """Return false for a duplicate ESPN record instead of failing the report."""
    try:
        lineup = baseline + [dict(id=candidate['id'], eligible=candidate['eligible'])]
        return fit_lineup(lineup, capacities) is not None
    except ValueError as exc:
        if str(exc) == 'Duplicate player in lineup':
            return False
        raise


def join_goalie_roster(goalie_projections, own):
    """Join only matched, unique goalie identities; keep unmatched ESPN rows on the roster."""
    goalie_roster=own.loc[own.is_goalie & own.nhl_player_id.notna(),
                          ['nhl_player_id','lineup_slot','injury_status','start_local']]
    if goalie_roster.nhl_player_id.duplicated().any():
        raise ValueError('Duplicate matched goalie identity on fantasy roster')
    goalie=goalie_projections[
        goalie_projections.model.eq('goalie_history_baseline')
        & goalie_projections.player_id.isin(goalie_roster.nhl_player_id)
    ]
    if goalie.player_id.duplicated().any():
        raise ValueError('Duplicate baseline goalie projection identity')
    goalie=goalie.drop(columns=['injury_status'],errors='ignore').merge(
        goalie_roster,left_on='player_id',right_on='nhl_player_id',validate='one_to_one')
    return goalie


def require_fantasy_forecast_coverage(own, goalie_projections, identity_sources):
    eligible=own.has_game & ~own.blocked
    skaters=own.loc[eligible & ~own.is_goalie]
    goalies=own.loc[eligible & own.is_goalie]
    baseline_goalies=goalie_projections[goalie_projections.model.eq('goalie_history_baseline')]
    goalie_pairs=set(zip(baseline_goalies.game_id,baseline_goalies.player_id))
    skaters_matched=int((skaters.player_id.notna() & skaters.game_id.eq(skaters.forecast_game_id)).sum())
    goalies_matched=sum((row.game_id, row.nhl_player_id) in goalie_pairs
                        for row in goalies.itertuples())
    source_state='present' if identity_sources else 'missing'
    summary=(f'Fantasy forecast coverage: skaters {skaters_matched}/{len(skaters)}; '
             f'goalies {goalies_matched}/{len(goalies)}; NHL identity source {source_state}')
    print(summary, flush=True)
    if not identity_sources:
        raise ValueError(summary + '; NHL identity source missing. Refresh the ESPN-to-NHL crosswalk before publishing.')
    if (len(skaters) and not skaters_matched) or (len(goalies) and not goalies_matched):
        raise ValueError(summary + '; no eligible roster forecasts matched. Check the ESPN-to-NHL crosswalk and forecast coverage before publishing.')
    return summary


def validate_matchup_scenario(scenario,metadata_path,target_date,team_id,ownmatch,other,caps,own,opponent,gaps,minimum,fixtures):
    meta=json.loads(metadata_path.read_text())
    if (scenario['snapshot_sha256']!=sha(metadata_path)
        or scenario.get('snapshot_as_of_utc',scenario['as_of_utc'])!=meta['retrieval_completed_at_utc']
        or scenario['date']!=target_date
        or int(scenario['matchup_period'])!=int(ownmatch.matchup_period.iloc[0])
        or int(scenario['team_ids']['own'])!=int(team_id)
        or other.team_id.nunique()!=1
        or int(scenario['team_ids']['opponent'])!=int(other.team_id.iloc[0])
        or scenario.get('goalie_minimum')!=minimum):
        raise ValueError('Scenario snapshot binding mismatch')
    for side,match in [('own',ownmatch),('opponent',other)]:
        current=scenario['current'][side]
        for gap in gaps:
            c=gap['category']
            saved=gap[side]
            if c in ('ATOI','GAA','SV%'):
                v=matchup_ratio(c,current)
                # Require exact additive totals if a ratio is supplied; rounded
                # displayed scores may differ slightly due to ESPN serialization.
                if v is not None and (saved is None or abs(v-saved) > (0.017 if c=='ATOI' else .001)):
                    raise ValueError('Scenario ratio differs from snapshot')
            elif finite(saved) is None or finite(current.get(c))!=saved:
                raise ValueError('Scenario current count differs from snapshot')
        gs=match[match.category.eq('GS')]
        if len(gs)!=1 or finite(current.get('GS'))!=finite(gs.score.iloc[0]):
            raise ValueError('Scenario start count differs from snapshot')
    cutoff=datetime.fromisoformat(scenario['as_of_utc'])
    saved_asof=datetime.fromisoformat(meta['retrieval_completed_at_utc'])
    if cutoff.tzinfo is None or not saved_asof<=cutoff<=datetime.now(timezone.utc):
        raise ValueError('Scenario issuance cutoff is invalid')
    frames={'own':own,'opponent':opponent}
    by_side={side:{normalize_espn_id(r['espn_player_id']):r for r in frame.to_dict('records')}
             for side,frame in frames.items()}
    seen={'own':set(),'opponent':set()}
    for r in scenario['players']:
        if r['date']!=target_date:
            # Future rows are assumptions, never today's actionable moves.
            r['action_eligible']=False
            continue
        mapping=by_side[r['side']]
        pid=normalize_espn_id(r.get('espn_player_id'))
        saved=mapping.get(pid)
        if saved is None or not saved['has_game'] or saved['locked'] or saved['blocked']:
            raise ValueError("Today's scenario includes unavailable player")
        if (normalize_espn_id(r['player_id'])!=normalize_espn_id(saved['nhl_player_id'])
            or set(r['eligible'])!=set(saved['eligible'])
            or str(r['game_id'])!=str(fixtures[saved['schedule_team']]['id'])
            or bool(r['active'])!=bool(saved['is_current_active'])
            or bool(r['is_goalie'])!=bool(saved['is_goalie'])):
            raise ValueError("Today's scenario roster/slot mismatch")
        seen[r['side']].add(pid)
        r['player_name']=saved['player_name'] if r['side']=='own' else 'Opponent'
        r['action_eligible']=r['side']=='own' and saved['lineup_slot'] in ('Bench',*caps)
    for side,frame in frames.items():
        # Cannot combine in-progress partial boxscores with full-game draws.
        if (frame.has_game & frame.is_current_active & frame.locked).any():
            raise ValueError('Scenario requires no already locked active game')
        required={normalize_espn_id(r['espn_player_id']) for r in frame.to_dict('records')
                  if r['has_game'] and r['is_current_active'] and not r['blocked']}
        if not required.issubset(seen[side]):
            raise ValueError("Today's active scenario coverage incomplete")



def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle',required=True,type=Path)
    parser.add_argument('--rules',required=True,type=Path)
    parser.add_argument('--future-roster',type=Path)
    parser.add_argument('--espn-snapshot',type=Path,help='Refresh roster/categories while preserving frozen forecast means')
    parser.add_argument('--team-context-dir',type=Path,help='Direct-team release dir with team_win_probabilities.csv; default: sibling team_context_<bundle> if present, else frozen player-sum challenger')
    parser.add_argument('--market-odds-csv',type=Path,help='Optional The Odds API market_consensus.csv for de-vigged display columns (benchmark only)')
    parser.add_argument('--matchup-scenario',type=Path,help='Optional private complete remaining-matchup shadow inputs bound to current snapshot hash')
    parser.add_argument('--team-id',type=int,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    validate(args.bundle)
    m=json.loads((args.bundle/'manifest.json').read_text())
    fm=json.loads((args.bundle/'inputs/manifest.json').read_text())
    if fm['espn'].get('status')=='disabled_public_data_only':raise ValueError('League-aware inputs required')
    snapshot=args.espn_snapshot or Path(fm['espn']['snapshot'])
    snapshot_meta=json.loads((snapshot/'metadata.json').read_text())
    ownership_as_of=snapshot_meta['retrieval_completed_at_utc']
    rules_path=args.rules/'rules.json'
    rm=json.loads((args.rules/'metadata.json').read_text())
    if sha(rules_path)!=rm['files']['rules.json']:raise ValueError('Rules hash mismatch')
    rules=json.loads(rules_path.read_text());cats=category_rules(rules);caps=active_slots(rules)
    if rules['rosterSettings']['lineupLocktimeType']!='INDIVIDUAL_GAME':raise ValueError('Unsupported lineup lock rule')
    if rules['league_id']!=json.loads((snapshot/'metadata.json').read_text())['league_id']:raise ValueError('League mismatch')
    now=datetime.now(timezone.utc)
    if now.astimezone(ZoneInfo('America/New_York')).date().isoformat()!=m['date']:
        raise ValueError('Today report requires a bundle for the current Eastern date')
    age=(now-datetime.fromisoformat(ownership_as_of)).total_seconds()/3600
    if not 0<=age<=6:raise ValueError('Refresh ownership/injuries before building today report')
    roster=read_verified(snapshot,'rosters.csv');available=read_verified(snapshot,'available_players.csv')
    matches=read_verified(snapshot,'matchup_categories.csv');teams=read_verified(snapshot,'teams.csv')
    team=teams[teams.team_id.eq(args.team_id)]
    if len(team)!=1:raise ValueError('Unknown team')
    name=team.team_name.iloc[0]
    crosswalk_path=Path('data/processed/espn')/snapshot.name/'espn_nhl_crosswalk.csv'
    meta=json.loads((snapshot/'metadata.json').read_text());key=str(crosswalk_path)
    if sha(crosswalk_path)!=meta['files'][key]['sha256']:raise ValueError('Crosswalk hash mismatch')
    cw=pd.read_csv(crosswalk_path)
    cw=cw[cw.match_status.eq('matched')][['espn_player_id','nhl_player_id']]
    if cw.espn_player_id.duplicated().any():raise ValueError('Duplicate crosswalk')
    policy_path=Path('config/fantasy_category_policy.json')
    policy=json.loads(policy_path.read_text())
    projections=select_fantasy_projections(pd.read_csv(args.bundle/'player_projections.csv'),m['date'],policy)
    policy_name=projections.model.iloc[0]
    policy_note=('ATOI uses the validated recent-usage TOI model; other skater categories retain default.'
                 if 'toi_minutes_source_model' in projections else 'Default skater category means.')
    projections=projections.drop(columns=['player_name','fantasy_team_name','injury_status'],errors='ignore')
    history_path=args.bundle/'inputs/current_per_game_forecast.csv'
    if sha(history_path)!=fm['files']['current_per_game_forecast.csv']:raise ValueError('Player history hash mismatch')
    exposure=pd.read_csv(history_path)[['player_id','historical_gp']]
    historical_gp_available=bool(exposure['historical_gp'].notna().any())
    projections=projections.merge(exposure,on='player_id',how='left',validate='one_to_one')
    own=roster[roster.fantasy_team_id.eq(args.team_id)].merge(cw,on='espn_player_id',how='left',validate='one_to_one')
    # Unmatched crosswalk rows share a null NHL ID, so validate uniqueness on
    # the forecast side while preserving every roster entry on the left.
    own=own.merge(projections,left_on='nhl_player_id',right_on='player_id',how='left',validate='many_to_one')
    raw_schedule=Path(m['raw_context'])/'schedule.json'
    schedule_source=next(s for s in m['sources'] if s['file']=='schedule.json')
    if sha(raw_schedule)!=schedule_source['sha256']:raise ValueError('Schedule hash mismatch')
    week=json.loads(raw_schedule.read_text())['gameWeek']
    aliases={};fixtures={};calendar=[]
    for day in week:
        for g in day['games']:
            if g['season']!=20262027 or g['gameType']!=2:continue
            for side,other in [('homeTeam','awayTeam'),('awayTeam','homeTeam')]:
                t=g[side];abbr=t['abbrev'];long=t.get('placeName',{}).get('default','')+' '+t.get('commonName',{}).get('default','')
                aliases[normalize_team(long)]=abbr;aliases[normalize_team(abbr)]=abbr
                calendar.append(dict(date=day['date'],team=abbr,opponent=g[other]['abbrev']))
                if day['date']==m['date']:fixtures[abbr]=g
    aliases.update({k:v for k,v in LEGACY_TEAM_ALIASES.items() if v in aliases.values()})
    own['schedule_team']=own.nhl_team.map(lambda x:aliases.get(normalize_team(x)))
    own['eligible']=own.eligible_slots.fillna('').str.split('|')
    own['is_goalie']=own.primary_position.eq('Goalie')
    own['blocked']=own.injury_status.map(excluded_by_status)
    own['has_game']=own.schedule_team.isin(fixtures)
    own['is_current_active']=own.lineup_slot.isin(caps)
    own['locked']=own.schedule_team.map(lambda t: t in fixtures and (pd.Timestamp(fixtures[t]['startTimeUTC'])<=now or fixtures[t]['gameState'] not in ['FUT','PRE']))
    own['decision_state']='no game today'
    own.loc[own.schedule_team.isna(),'decision_state']='unresolved team mapping'
    own.loc[own.has_game,'decision_state']='upcoming'
    own.loc[own.has_game & own.blocked,'decision_state']='injury exclusion'
    own.loc[own.has_game & own.is_goalie & ~own.blocked,'decision_state']='starter unconfirmed'
    own.loc[own.locked,'decision_state']='game locked'
    own.loc[own.has_game & ~own.is_goalie & own.player_id.isna(),'decision_state']='forecast missing'
    own['start_local']=own.schedule_team.map(lambda t:pd.Timestamp(fixtures[t]['startTimeUTC']).tz_convert('America/New_York').strftime('%-I:%M %p') if t in fixtures else '')
    goalie_projections=pd.read_csv(args.bundle/'goalie_projections.csv')
    goalie_coverage=own.copy()
    goalie_coverage['forecast_game_id']=goalie_coverage.game_id
    goalie_coverage['game_id']=goalie_coverage.schedule_team.map(
        lambda team: fixtures[team]['id'] if team in fixtures else None)
    require_fantasy_forecast_coverage(goalie_coverage,goalie_projections,meta.get('crosswalk_nhl_sources',[]))
    # Locked active players consume their actual saved slot. Off-day or blocked,
    # unlocked players can be benched; this is a lineup scenario, not a transaction.
    baseline=[]
    for row in own.to_dict('records'):
        if row['is_goalie'] or not row['is_current_active'] or not row['has_game']:continue
        if row['blocked'] and not row['locked']:continue
        baseline.append(dict(id=row['espn_player_id'],eligible=row['eligible'],
                             fixed_slot=row['lineup_slot'] if row['locked'] else None))
    skater_caps={k:v for k,v in caps.items() if k!='Goalie'}
    if fit_lineup(baseline,skater_caps) is None:raise ValueError('Saved active scenario does not fit league slots')
    actions=[];comparisons=[];conditional_actions=[]
    bench=own[~own.is_goalie & own.lineup_slot.eq('Bench') & own.has_game & ~own.blocked & ~own.locked & own.player_id.notna()]
    for candidate in bench.to_dict('records'):
        item=dict(id=candidate['espn_player_id'],eligible=candidate['eligible'])
        assignment=fit_lineup(baseline+[item],skater_caps)
        if assignment:
            conditional_actions.append((candidate,None))
            actions.append(f"START {candidate['player_name']} in {assignment[item['id']]}: an active slot is usable after benching off-day/injury-excluded players. Confirm dressing in ESPN.")
        else:
            for incumbent in own[~own.is_goalie & own.is_current_active & own.has_game & ~own.blocked & ~own.locked & own.player_id.notna()].to_dict('records'):
                test=[p for p in baseline if p['id']!=incumbent['espn_player_id']]+[item]
                if fit_lineup(test,skater_caps) is not None:
                    conditional_actions.append((candidate,incumbent))
                    comparisons.append(dict(bench_player=candidate['player_name'],active_player=incumbent['player_name'],
                        category_dominant=dominates(candidate,incumbent,cats),
                        **{c['name']:candidate['expected_'+c['model_event']+'_if_plays']-incumbent['expected_'+c['model_event']+'_if_plays'] for c in cats if c['model_event']}))
    if bench.empty:actions.append('No unlocked benched skater has a game today in the saved roster; no additional rostered start is available.')
    for row in own[own.has_game & own.blocked & own.is_current_active].itertuples():
        actions.append(f"CHECK {row.player_name}: {row.injury_status} in an active {row.lineup_slot} slot; {row.roster_entry_status}. An OUT row is not expected to play.")
    ownmatch=matches[matches.team_id.eq(args.team_id)]
    if ownmatch.matchup_number.nunique()!=1:raise ValueError('Ambiguous current matchup')
    other=matches[(matches.matchup_number.eq(ownmatch.matchup_number.iloc[0])) & ~matches.team_id.eq(args.team_id)]
    gs=ownmatch[ownmatch.category.eq('GS')]
    other_gs=other[other.category.eq('GS')]
    own_gs=finite(gs.score.iloc[0]) if len(gs)==1 else None
    opp_gs=finite(other_gs.score.iloc[0]) if len(other_gs)==1 else None
    gaps=[]
    for c in cats:
        a=ownmatch[ownmatch.category.eq(c['name'])];b=other[other.category.eq(c['name'])]
        if len(a)!=1 or len(b)!=1:raise ValueError('Missing scored matchup category')
        gaps.append(category_comparison(c['name'], a.score.iloc[0], b.score.iloc[0], c['lower_is_better'],
                                        own_goalie_starts=own_gs,opponent_goalie_starts=opp_gs,goalie_starts_known=True))
    qualification_rule=rules['scoringSettings'].get('statQualificationMinimum',{})
    minimum=qualification_rule.get('limitValue') if qualification_rule.get('statId')==0 else None
    qualification=goalie_qualification(own_gs,minimum,caps.get('Goalie',0),own.to_dict('records'))
    goalie_note=qualification['summary']
    if qualification['active_names']:
        goalie_note+=' Upcoming active goalies: '+', '.join(qualification['active_names'])+'. Starts remain unconfirmed.'
    if qualification['bench_names']:
        goalie_note+=' Benched with a game: '+', '.join(qualification['bench_names'])+'; bench starts do not count toward your matchup.'
    actions.append(goalie_note)
    future_rows=[];future_note='Next-period transaction roster was not supplied.'
    if args.future_roster:
        future=read_verified(args.future_roster,'rosters.csv');future=future[future.fantasy_team_id.eq(args.team_id)]
        new=future[~future.espn_player_id.isin(own.espn_player_id)]
        removed=own[~own.espn_player_id.isin(future.espn_player_id)]
        fmeta=json.loads((args.future_roster/'metadata.json').read_text())
        future_note=(f"Next scoring period {fmeta['requested_scoring_period']}: added "+(', '.join(new.player_name) or 'none')+
                     '; removed '+(', '.join(removed.player_name) or 'none')+'. Today retains the current-period roster until ESPN makes the change effective.')
        future_rows=records(future[['player_name','lineup_slot','roster_entry_status']])
        actions.insert(0,future_note)
    rostered_ids={normalize_espn_id(value) for value in roster.espn_player_id}
    if args.future_roster:
        rostered_ids.update(future.espn_player_id.map(normalize_espn_id))
    watch, ambiguous_streamers = match_streamer_candidates(available, cw, rostered_ids)
    watch=watch.merge(projections,left_on='nhl_player_id',right_on='player_id',how='inner',validate='one_to_one')
    watch=watch[watch.issue_timing.eq('pregame') & watch.selected_for_trial.eq(True) & pd.to_datetime(watch.start_time_utc,utc=True).gt(now)]
    watch['start_local']=pd.to_datetime(watch.start_time_utc,utc=True).dt.tz_convert('America/New_York').dt.strftime('%-I:%M %p')
    watch['eligible']=watch.eligible_slots.fillna('').str.split('|')
    watch['open_slot_fit']=False
    if not watch.empty:
        watch['open_slot_fit']=watch.apply(
            lambda r:fits_open_slot(baseline,dict(id=r.espn_player_id,eligible=r.eligible),skater_caps),axis=1)
    add_window=acquisition_window_open([pd.Timestamp(g['startTimeUTC']) for g in fixtures.values()],now)
    watch['usable_starts_today']=watch.open_slot_fit.astype(int) if add_window else 0
    watch['action_status']='watchlist_only_transaction_timing_and_remaining_daily_allowance_unverified'
    # Team context: prefer the direct-team (MoneyPuck xG) release when one
    # accompanies this issuance; otherwise derive win probability from the
    # frozen bundle's player-sum team goal means. Challenger columns only;
    # selected player forecasts are unchanged. See src/fantasy/team_context.py.
    team_context_dir=args.team_context_dir or (args.bundle.parent/('team_context_'+args.bundle.name))
    direct_path=team_context_dir/'team_win_probabilities.csv'
    if direct_path.is_file():
        team_context=context_from_direct(pd.read_csv(direct_path))
    else:
        team_context=context_from_bundle(pd.read_csv(args.bundle/'team_projections.csv'))
    watch=add_team_context(watch,team_context)
    market_consensus=pd.read_csv(args.market_odds_csv) if args.market_odds_csv and args.market_odds_csv.is_file() else None
    watch=add_market_display(watch,market_consensus,aliases)
    watch=watch.sort_values(['open_slot_fit','expected_pp_points_if_plays_team_context_challenger','expected_assists_if_plays_team_context_challenger'],ascending=False)
    goalie=join_goalie_roster(goalie_projections,own)
    acq=rules['acquisitionSettings']
    transaction_note=('This is a category league: there is no single fantasy-points total. '
        'Lineup changes lock at each NHL game. Check the next-period roster above before treating an acquisition as available today. '
        'The captured acquisition limit is one per scoring period, but the available counters cover whole matchups; '
        'remaining daily allowance is unverified. Streamers are a watchlist, not an ADD instruction.')
    if not add_window:
        transaction_note="Today's add/drop window closed at the first scheduled NHL game. New acquisitions cannot contribute today; streamer rows are future planning only. Individual lineup swaps remain possible until each player's game."
    calendar_frame=pd.DataFrame(calendar).drop_duplicates()
    own_calendar=own[['espn_player_id','player_name','schedule_team','lineup_slot','injury_status']].merge(calendar_frame,left_on='schedule_team',right_on='team',how='left')
    if args.future_roster:
        current_calendar=own_calendar[own_calendar.date.eq(m['date'])]
        future_calendar=future[['espn_player_id','player_name','nhl_team','lineup_slot','injury_status']].copy()
        future_calendar['schedule_team']=future_calendar.nhl_team.map(lambda x:aliases.get(normalize_team(x)))
        future_calendar=future_calendar.drop(columns='nhl_team').merge(calendar_frame[calendar_frame.date.gt(m['date'])],left_on='schedule_team',right_on='team',how='left')
        own_calendar=pd.concat([current_calendar,future_calendar],ignore_index=True)
    payload=dict(team=name,date=m['date'],future_roster_supplied=bool(args.future_roster),created_at=now.astimezone(ZoneInfo('America/New_York')).strftime('%b %-d, %-I:%M %p ET'),
        acquisition_open_today=add_window,injuries_as_of=ownership_as_of,forecast_injuries_as_of=m['injuries_as_of_utc'],opponent=other.team_name.iloc[0],categories=cats,slots=caps,
        actions=actions,roster=records(own.drop(columns='eligible')),matchup=gaps,streamers=records(watch.drop(columns='eligible')),
        goalies=records(goalie),goalie_qualification=qualification,comparisons=comparisons,transaction_note=transaction_note,future_note=future_note,
        schedule=records(own_calendar),future_roster=future_rows,model_policy=policy_name,
        limitations=[policy_note,'Conditional means assume the player dresses; ACTIVE and lineup selection do not confirm participation.',
                     'Matchup scores are the saved ESPN snapshot, not live scores or final projected results.',
                     'ATOI is average ice time; adding a player below the team average can reduce it. GAA and SV% require exposure-weighted aggregation.',
                     'No calibrated category win probabilities. Optional remaining-matchup shadow scenarios require full input coverage and exact rate exposures; future calendar games alone are only opportunities.',
                     'Streamer team_win_probability/team_expected_goals show team context (direct-team MoneyPuck-xG model when its release accompanies the bundle, otherwise the frozen player-sum challenger; see team_context_source). Ranking uses bounded team-context challenger columns (factor 0.85-1.15) for goals/assists/PP points; selected player forecasts are unchanged and market prices (Kalshi/DraftKings) remain benchmarks, not inputs.'])
    current_atoi=next((r['own'] for r in gaps if r['category']=='ATOI'),None)
    # Daily roster comparisons are useful now even though exact cumulative
    # exposures and future-day forecasts are absent in the normal ESPN export.
    # Do not silently replace missing exposures by the number of roster rows.
    shadow=dict(status='inputs_incomplete',note=(
        'Weekly probabilities withheld: the saved ESPN export lacks exact ratio exposures and '
        'the daily frozen bundle lacks future-game forecasts and future opponent lineups. '
        'Conditional today deltas are versus holding; full matchup impact is unknown.'),
        conditional_actions=[dict(start=a['player_name'],bench=b['player_name'] if b else None,
                                  **conditional_action_delta(a,b,current_atoi))
                             for a,b in conditional_actions],
        opponent_goalie_starts=opp_gs, own_goalie_starts=own_gs)
    if args.matchup_scenario:
        # Optional scenarios contain sensitive full roster and exposure data;
        # only aggregates are added to the private/public report, not inputs.
        try:
            scenario=json.loads(args.matchup_scenario.read_text())
            if scenario.get('status')=='inputs_incomplete' and scenario.get('complete') is False:
                # A producer's missingness is intended to be actionable, but
                # only known safe code/count fields need enter public output.
                shadow['missingness']=[dict(code=r['code'],count=r['count'])
                    for r in scenario.get('missingness',[])
                    if isinstance(r.get('code'),str) and r['code'].replace('_','').isalnum()
                    and isinstance(r.get('count'),int) and r['count']>=0]
                raise ValueError('Scenario producer reports incomplete inputs')
            opponent=roster[roster.fantasy_team_id.eq(other.team_id.iloc[0])].merge(cw,on='espn_player_id',how='left',validate='one_to_one')
            opponent['schedule_team']=opponent.nhl_team.map(lambda x:aliases.get(normalize_team(x)))
            opponent['eligible']=opponent.eligible_slots.fillna('').str.split('|')
            opponent['is_goalie']=opponent.primary_position.eq('Goalie')
            opponent['blocked']=opponent.injury_status.map(excluded_by_status)
            opponent['has_game']=opponent.schedule_team.isin(fixtures)
            opponent['is_current_active']=opponent.lineup_slot.isin(caps)
            opponent['locked']=opponent.schedule_team.map(lambda t: t in fixtures and (pd.Timestamp(fixtures[t]['startTimeUTC'])<=now or fixtures[t]['gameState'] not in ['FUT','PRE']))
            validate_matchup_scenario(scenario, snapshot/'metadata.json', m['date'],
                                      args.team_id, ownmatch, other, caps, own, opponent,gaps,minimum,fixtures)
            shadow.update(simulate_matchup(scenario,[c['name'] for c in cats],caps))
        except (ValueError,KeyError,TypeError,OverflowError,OSError):
            # This optional input must never block selected forecast publication
            # or leak private source paths/records in Pages diagnostics.
            shadow['status']='inputs_incomplete' if shadow.get('missingness') else 'inputs_rejected'
            shadow['note']=('Private scenario inputs are incomplete; no weekly probabilities published.'
                            if shadow.get('missingness') else
                            'Private scenario failed cutoff, snapshot, exposure or lineup validation. No weekly probabilities published.')
    payload['matchup_challenger']=shadow
    if not historical_gp_available:
        payload['limitations'].append('Prior NHL game counts are unavailable in the sanitized forecast export; streamer GP is shown as unavailable.')
    if ambiguous_streamers:
        payload['limitations'].append(
            f'The watchlist excludes players with multiple ESPN entries sharing an NHL ID '
            f'({ambiguous_streamers} affected NHL players).')
    args.out.mkdir(parents=True,exist_ok=False)
    own.drop(columns='eligible').to_csv(args.out/'roster.csv',index=False)
    watch.drop(columns='eligible').to_csv(args.out/'streamer_watchlist.csv',index=False)
    pd.DataFrame(gaps).to_csv(args.out/'category_gaps.csv',index=False)
    pd.DataFrame(comparisons).to_csv(args.out/'start_sit_comparisons.csv',index=False)
    goalie.to_csv(args.out/'goalies.csv',index=False)
    own_calendar.to_csv(args.out/'roster_schedule.csv',index=False)
    (args.out/'report.json').write_text(json.dumps(payload,indent=2,allow_nan=False)+'\n')
    template=(ROOT/'templates/fantasy_today.html').read_text()
    (args.out/'index.html').write_text(template.replace('__REPORT_DATA__',json.dumps(payload,allow_nan=False).replace('</','<\\/')))
    lines=[f"# {name} — {m['date']}",'', '[Interactive report and charts](index.html)','']
    lines += ['- '+a for a in actions]
    lines += ['',transaction_note,'','Charts: category gaps, sortable roster/streamer projections, and roster schedule calendar.','',
              'Model: '+policy_note+' Goalie history baseline; all goalie starts provisional.','']
    (args.out/'README.md').write_text('\n'.join(lines))
    sources=[args.bundle/'manifest.json',rules_path,snapshot/'metadata.json',crosswalk_path,raw_schedule,history_path,policy_path]
    if args.future_roster:sources.append(args.future_roster/'metadata.json')
    if args.matchup_scenario and args.matchup_scenario.is_file():sources.append(args.matchup_scenario)
    manifest=dict(created_at_utc=now.isoformat(),date=m['date'],team_id=args.team_id,team_name=name,
        model=policy_name,bundle=str(args.bundle),espn_snapshot=str(snapshot),rules_snapshot=str(args.rules),
        sources={str(p):sha(p) for p in sources},code_sha256={str(p):sha(p) for p in [Path(__file__),ROOT/'src/fantasy/decisions.py',ROOT/'src/fantasy/matchup_challenger.py',ROOT/'src/fantasy/forecast_policy.py',ROOT/'src/fantasy/team_context.py',ROOT/'templates/fantasy_today.html']},
        files={p.name:sha(p) for p in args.out.iterdir() if p.is_file()})
    (args.out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print('Today report:',args.out/'index.html')
    print('\n'.join(actions));print('Streamer watchlist rows:',len(watch))


if __name__=='__main__':main()
