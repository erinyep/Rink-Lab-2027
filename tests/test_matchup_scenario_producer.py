from pathlib import Path
from datetime import datetime, timezone
import csv
import hashlib
import json
import tempfile
import unittest

from scripts.prepare_matchup_scenario import prepare
from scripts.acquire_matchup_scenario_inputs import extract_period_games
from src.fantasy.matchup_challenger import simulate_matchup


def write_csv(path,rows):
    with path.open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def utc(v):
    return datetime.fromisoformat(v.replace('Z','+00:00'))


class ProducerTests(unittest.TestCase):
    def setUp(self):
        self.root=tempfile.TemporaryDirectory()
        self.addCleanup(self.root.cleanup)
        self.base=Path(self.root.name)
        self.cutoff=utc('2026-12-26T15:00:00Z')
        self.meta=dict(retrieval_completed_at_utc='2026-12-26T14:30:00Z',
                       current_matchup_period=2,current_scoring_period=7,league_id=1,season_id=2027)
        self.rules=dict(retrieved_at_utc='2026-12-26T14:20:00Z',league_id=1,season_id=2027,
            current_matchup_period=2,current_scoring_period=7,
            rosterSettings=dict(lineupLocktimeType='INDIVIDUAL_GAME',lineupSlotCounts={'3':1,'5':1}),
            scoringSettings=dict(scoringType='H2H_CATEGORY',statQualificationMinimum={'statId':0,'limitValue':1},
                 scoringItems=[dict(statId=i,isReverseItem=i==10) for i in [13,27,1,10,11]]))
        self.policy=dict(version='test-policy',baseline='default',effective_from='2026-11-14',category_models={'toi_minutes':'usage_toi_only_trial'})
        self.rosters=[]
        self.cw=[]
        for team_id,team in [(1,'Minnesota Wild'),(2,'Carolina Hurricanes')]:
            for position,slot,offset in [('Center','Forward',0),('Goalie','Goalie',1)]:
                eid=team_id*10+offset
                self.rosters.append(dict(fantasy_team_id=team_id,espn_player_id=str(eid),player_name=f'P{eid}',
                    primary_position=position,eligible_slots=slot,lineup_slot=slot,nhl_team=team,injury_status='ACTIVE'))
                self.cw.append(dict(espn_player_id=str(eid),nhl_player_id=str(100+eid),match_status='matched'))
        self.total=dict(G=3,A=0,SOG=0,PPP=0,HIT=0,PIM=0,**{'+/-':0},W=1,GS=1,
                        toi_minutes=60,skater_appearances=3,goalie_minutes=60,saves=28,shots_against=30,goals_against=2)
        self.acquire=dict(acquired_at_utc='2026-12-26T14:50:00Z',snapshot_sha256='hash',
            matchup_period=2,current_scoring_period=7,team_ids=dict(own=1,opponent=2),scoring_periods=[7,8],
            period_schedule_complete=[7,8],period_games=[
                dict(scoring_period=p,home_team='Minnesota Wild',away_team='Carolina Hurricanes',
                     start_utc=f'2026-12-{day}T19:00:00Z') for p,day in [(7,26),(8,27)]],
            future_rosters=[dict(r,scoring_period=8) for r in self.rosters],
            missing=[],reconciled_current={s:dict(status='reconciled_counts_ratios_only_where_verified',current=dict(self.total))
                                           for s in ('own','opponent')})
        self.bundles=[];assumptions=[]
        for day,gid in [(26,101),(27,102)]:
            date=f'2026-12-{day}';start=f'{date}T19:00:00Z';release='2026-12-26T14:00:00Z'
            d=self.base/date;d.mkdir();self.bundles.append(d)
            cov=[];sk=[];go=[]
            for team,opp,eid in [('MIN','CAR',10),('CAR','MIN',20)]:
                fields=dict(game_id=gid,team=team,opponent=opp,start_time_utc=start,issue_timing='pregame')
                cov.append(dict(**fields,date=date))
                sk.extend(dict(**fields,player_id=100+eid,model=model,released_at_utc=release,
                               **{'expected_'+k+'_if_plays':v for k,v in dict(
                               goals=.3,assists=.4,shots=2,pp_points=.2,plus_minus=0,hits=1,
                               penalty_minutes=1,toi_minutes=toi).items()})
                          for model,toi in [('default',19),('usage_toi_only_trial',21)])
                go.append(dict(**fields,player_id=101+eid,model='goalie_history_baseline',
                               released_at_utc=release,shots_against_if_full_start=30,
                               goals_against_if_full_start=3,conditional_minutes_assumption=60))
                for pid in [100+eid,101+eid]:
                    assumptions.append(dict(game_id=gid,player_id=pid,source_as_of_utc=release,
                        appearance_probability=1,home_win_probability=.5,source='explicit synthetic scenario'))
            files={k:write_csv(d/k,v) for k,v in [('game_team_coverage.csv',cov),('player_projections.csv',sk),('goalie_projections.csv',go)]}
            (d/'manifest.json').write_text(json.dumps(dict(date=date,released_at_utc=release,files=files)))
        self.assume=self.base/'assumptions';self.assume.mkdir()
        digest=write_csv(self.assume/'appearance_assumptions.csv',assumptions)
        (self.assume/'manifest.json').write_text(json.dumps(dict(scope='explicit_pregame_appearance_scenarios',
            released_at_utc='2026-12-26T14:10:00Z',files={'appearance_assumptions.csv':digest})))

    def build(self,**overrides):
        kw=dict(meta=self.meta,snapshot_sha='hash',acquired=self.acquire,rules=self.rules,
            current_rosters=self.rosters,crosswalk=self.cw,bundle_dirs=self.bundles,
            assumptions_dir=self.assume,policy=self.policy,cutoff=self.cutoff)
        kw.update(overrides)
        return prepare(**kw)

    def test_complete_producer_to_simulation(self):
        result=self.build()
        self.assertEqual(result['status'],'scenario_ready',result['missingness'])
        self.assertEqual(len(result['players']),8)
        self.assertEqual(result['matched_active_player_games'],result['expected_active_player_games'])
        self.assertEqual(result['snapshot_as_of_utc'],self.meta['retrieval_completed_at_utc'])
        self.assertEqual(result['players'][0]['means']['toi_minutes'],21)
        model=simulate_matchup(result,['G','ATOI','W','GAA','SV%'],{'Forward':1,'Goalie':1},draws=200)
        self.assertEqual(model['status'],'shadow_scenario')
        self.assertIsNotNone(model['hold']['categories']['ATOI']['win'])

    def test_private_finalized_bundle_manifest_is_supported(self):
        manifest=self.bundles[0]/'manifest.json'
        data=json.loads(manifest.read_text())
        data['finalized_at_utc']=data.pop('released_at_utc')
        manifest.write_text(json.dumps(data))
        result=self.build()
        self.assertEqual(result['status'],'scenario_ready',result['missingness'])

    def test_missing_future_issue_and_assumptions_not_estimated(self):
        result=self.build(bundle_dirs=self.bundles[:1],assumptions_dir=None)
        self.assertFalse(result['complete'])
        self.assertNotIn('players',result)
        self.assertIn('needed_fixture_frozen_projection_missing',[r['code'] for r in result['missingness']])
        self.assertIn('explicit_appearance_assumption_manifest_missing',[r['code'] for r in result['missingness']])

    def test_missing_ratio_does_not_invent_denominator(self):
        self.acquire['reconciled_current']['opponent']['current']['skater_appearances']=None
        result=self.build()
        self.assertTrue(result['complete'],result['missingness'])
        model=simulate_matchup(result,['G','ATOI'],{'Forward':1,'Goalie':1},draws=200)
        self.assertIsNone(model['hold']['categories']['ATOI']['win'])
        self.assertIsNotNone(model['hold']['categories']['G']['win'])

    def test_actual_slots_and_source_hash_checked(self):
        self.rosters[0]['eligible_slots']='Defense'
        result=self.build()
        self.assertFalse(result['complete'])
        self.assertIn('saved_active_slot_capacity_or_eligibility_invalid',[r['code'] for r in result['missingness']])

    def test_missing_opponent_future_makes_incomplete(self):
        self.acquire['future_rosters']=[r for r in self.acquire['future_rosters'] if r['fantasy_team_id']==1]
        result=self.build()
        self.assertFalse(result['complete'])
        self.assertIn('period_roster_missing',[r['code'] for r in result['missingness']])


if __name__=='__main__':unittest.main()
