import unittest
import numpy as np, pandas as pd
from src.fantasy.walk_forward import walk_forward_refit
CFG={'training_seasons':[2023,2024],'recent_games':5,'prior_games':5,'ridge_penalty':20,
 'feature_sets':{'goal_xg_home_rest':['log_own_goal_rate','log_opponent_goals_against','is_home','own_back_to_back','opponent_back_to_back','rest_advantage','log_own_xg_rate','log_opponent_xg_against']}}
def history():
    rows=[]
    for season in [2022,2023,2024,2025,2026]:
        for i in range(30):
            date=f"{season}-10-{i+1:02d}" if i<28 else f"{season}-11-{i-27:02d}"
            for team,opp,home in [('AAA','BBB',1),('BBB','AAA',0)]:
                rows.append(dict(game_id=season*1000+i,date=date,season=season,team=team,opponent=opp,is_home=home,
                    goalsFor=3.,goalsAgainst=2.,xGoalsFor=3.,xGoalsAgainst=2.,actual=3.))
    return pd.DataFrame(rows)
class WalkForwardTest(unittest.TestCase):
    def test_refit_through_cutoff(self):
        m=walk_forward_refit(history(),CFG,'goal_xg_home_rest','2026-11-02')
        self.assertTrue(m['walk_forward']);self.assertEqual(m['refit_through'],'2026-11-02')
        self.assertLessEqual(m['training_through'],'2026-11-02')
    def test_unknown_spec_rejected(self):
        with self.assertRaises(ValueError): walk_forward_refit(history(),CFG,'nope','2026-11-02')
if __name__=='__main__': unittest.main()
