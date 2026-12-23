import copy
import unittest
from src.fantasy.decisions import category_comparison
from src.fantasy.matchup_challenger import matchup_ratio, conditional_action_delta, simulate_matchup
from scripts.acquire_matchup_scenario_inputs import extract_daily_rows, reconcile_current_totals


def skater(id,side='own',active=True,goal=0,shot=0,toi=20):
    return dict(id=id,player_id=id,side=side,game_side='home',game_id='001',date='2026-12-26',
        source_as_of_utc='2026-12-26T14:00:00Z',start_utc='2026-12-26T19:00:00Z',
        active=active,is_goalie=False,eligible=['Forward'],appearance_probability=1.,
        action_eligible=side=='own',player_name=id,
        means=dict(goals=goal,shots=shot,assists=0,pp_points=0,toi_minutes=toi,
                   plus_minus=0,hits=0,penalty_minutes=0))


def goalie(id,side,game_side='home',active=True,share=1):
    return dict(id=id,player_id=id,side=side,game_side=game_side,game_id='001',date='2026-12-26',
        source_as_of_utc='2026-12-26T14:00:00Z',start_utc='2026-12-26T19:00:00Z',
        active=active,is_goalie=True,eligible=['Goalie'],appearance_probability=share,
        action_eligible=False,player_name=id,shots_against=30.,goals_against=3.,
        minutes=60.,home_win_probability=.6)


def scenario(players):
    data=dict(G=0,A=0,SOG=0,PPP=0,HIT=0,PIM=0,GS=0,W=0,toi_minutes=60,
              skater_appearances=3,goalie_minutes=0,goals_against=0,saves=0,shots_against=0)
    return dict(schema_version=1,date='2026-12-26',as_of_utc='2026-12-26T14:00:00Z',
        matchup_end_date='2026-12-27',goalie_minimum=1,scope='matchup_remaining',
        complete=True,current={'own':dict(data),'opponent':dict(data)},players=players)


class MatchupTests(unittest.TestCase):
    def test_zero_goalie_starts_is_pending_not_leading(self):
        row=category_comparison('SV%',.875,0,own_goalie_starts=1,opponent_goalie_starts=0,
                                goalie_starts_known=True)
        self.assertEqual(row['status'],'pending')
        self.assertIsNone(row['opponent'])
        self.assertIsNone(row['advantage'])
        self.assertEqual(category_comparison('SV%',.875,0,own_goalie_starts=1,
            opponent_goalie_starts=1,goalie_starts_known=True)['status'],'ahead')

    def test_exact_weighted_ratio_and_conditional_delta(self):
        self.assertEqual(matchup_ratio('ATOI',{'toi_minutes':65,'skater_appearances':3}),65/3)
        self.assertEqual(matchup_ratio('GAA',{'goals_against':7,'goalie_minutes':115}),7*60/115)
        self.assertEqual(matchup_ratio('SV%',{'saves':51,'shots_against':57}),51/57)
        self.assertIsNone(matchup_ratio('SV%',{'saves':0,'shots_against':0}))
        a={'expected_toi_minutes_if_plays':15}
        result=conditional_action_delta(a,None,20)
        self.assertEqual(result['atoi_direction'],'down')
        self.assertIsNone(result['ATOI'])
        self.assertAlmostEqual(conditional_action_delta(a,None,20,3)['ATOI'],-1.25)

    def test_deterministic_paired_start_swap_and_missing_exposure(self):
        s=scenario([skater('hold'),skater('bench',active=False,shot=6),skater('opp',side='opponent')])
        del s['current']['own']['skater_appearances']
        result=simulate_matchup(s,['G','SOG','ATOI'],{'Forward':1},draws=500)
        self.assertEqual(result,simulate_matchup(s,['G','SOG','ATOI'],{'Forward':1},draws=500))
        self.assertIsNone(result['hold']['categories']['ATOI']['win'])
        self.assertEqual(result['hold']['categories']['SOG']['tie'],1)
        self.assertEqual(len(result['actions']),1)
        self.assertEqual(result['actions'][0]['bench'],'hold')
        self.assertGreater(result['actions'][0]['win_probability_delta']['SOG'],.9)

    def test_goalie_start_exclusion_and_minimum(self):
        s=scenario([goalie('g1','own',share=.5),goalie('g2','own',share=.5),
                    goalie('g3','opponent','away')])
        s['goalie_minimum']=2
        result=simulate_matchup(s,['W','SV%','GAA'],{'Goalie':2},draws=500)
        self.assertEqual(result['hold']['qualification_probability']['own'],0)
        self.assertIsNone(result['hold']['categories']['W']['win'])
        s['goalie_minimum']=1
        result=simulate_matchup(s,['W','SV%','GAA'],{'Goalie':2},draws=500)
        self.assertEqual(result['hold']['qualification_probability']['own'],1)
        self.assertAlmostEqual(result['hold']['categories']['W']['win'],.6,delta=.1)

    def test_reject_incomplete_or_late_or_oversubscribed(self):
        s=scenario([skater('a')])
        for key,value in [('complete',False),('scope','today')]:
            x=copy.deepcopy(s);x[key]=value
            with self.assertRaises(ValueError):simulate_matchup(x,['G'],{'Forward':1},draws=100)
        x=copy.deepcopy(s);x['players'][0]['source_as_of_utc']='2026-12-26T15:00:00Z'
        with self.assertRaises(ValueError):simulate_matchup(x,['G'],{'Forward':1},draws=100)
        x=scenario([goalie('a','own',share=.8),goalie('b','own',share=.8)])
        with self.assertRaises(ValueError):simulate_matchup(x,['W'],{'Goalie':2},draws=100)


class PrivateSourceTests(unittest.TestCase):
    def test_exposure_reconciliation_and_mismatch(self):
        skater=dict(team_id=1,lineup_slot_id=3,actual_split_count=1,
                    stat_34=1,stat_26=1200,stat_13=1,stat_14=2,
                    stat_15=1,stat_17=0,stat_29=4,stat_31=2,stat_38=1)
        goalie=dict(team_id=1,lineup_slot_id=5,actual_split_count=1,
                    stat_34=1,stat_0=1,stat_1=1,stat_8=3600,stat_3=30,stat_6=28,stat_4=2)
        saved={'own':{'team_id':1,'scores':{'G':1,'A':2,'+/-':1,'PIM':0,'SOG':4,'HIT':2,
                'PPP':1,'W':1,'GS':1,'ATOI':1200,'GAA':2,'SV%':28/30}}}
        result=reconcile_current_totals([skater,goalie],saved)['own']['current']
        self.assertEqual(result['toi_minutes'],20)
        self.assertEqual(result['goalie_minutes'],60)
        self.assertEqual(result['shots_against'],30)
        saved['own']['scores']['ATOI']=1300
        self.assertIsNone(reconcile_current_totals([skater,goalie],saved)['own']['current']['toi_minutes'])
        saved['own']['scores']['G']=4
        self.assertIsNone(reconcile_current_totals([skater,goalie],saved)['own']['current'])

    def test_exact_source_and_period_only(self):
        def side(i):
            return dict(teamId=i,rosterForCurrentScoringPeriod={'entries':[
                {'lineupSlotId':3,'playerPoolEntry':{'player':{'id':i,'defaultPositionId':1,
                    'stats':[{'statSourceId':1,'scoringPeriodId':5,'stats':{'34':2}},
                             {'statSourceId':0,'scoringPeriodId':4,'stats':{'34':9}},
                             {'statSourceId':0,'scoringPeriodId':5,'stats':{'34':1,'26':123}}]}}}]})
        rows=extract_daily_rows({'schedule':[dict(matchupPeriodId=3,home=side(1),away=side(2))]},
                                5,3,{1,2})
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0]['stat_26'],123)
        self.assertEqual(rows[0]['stat_34'],1)
        self.assertIsNone(rows[0]['stat_8'])


if __name__=='__main__':unittest.main()
