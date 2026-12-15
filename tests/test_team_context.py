import unittest

import numpy as np
import pandas as pd

from src.fantasy.team_context import (
    add_team_context, context_from_bundle, context_from_direct,
    team_context_factor)


def watch_frame():
    return pd.DataFrame([
        dict(player_name='Fav', game_id=1, team='EDM', opponent='MTL',
             expected_goals_if_plays=0.30, expected_assists_if_plays=0.50,
             expected_pp_points_if_plays=0.35),
        dict(player_name='Dog', game_id=1, team='MTL', opponent='EDM',
             expected_goals_if_plays=0.30, expected_assists_if_plays=0.50,
             expected_pp_points_if_plays=0.35),
        dict(player_name='NoContext', game_id=99, team='XXX', opponent='YYY',
             expected_goals_if_plays=0.30, expected_assists_if_plays=0.50,
             expected_pp_points_if_plays=0.35),
    ])


class TeamContextFactorTests(unittest.TestCase):
    def test_factor_is_bounded_and_neutral_at_even(self):
        factors = team_context_factor(pd.Series([0.0, 0.5, 0.65, 1.0]))
        self.assertAlmostEqual(factors.iloc[1], 1.0)
        self.assertAlmostEqual(factors.iloc[2], 1.09)
        self.assertGreaterEqual(factors.min(), 0.85)
        self.assertLessEqual(factors.max(), 1.15)


class ContextSourceTests(unittest.TestCase):
    def test_direct_context_both_sides(self):
        direct = pd.DataFrame([dict(
            game_id=1, home='MTL', away='EDM', home_goal_mean=2.8,
            away_goal_mean=3.2, home_win_probability=0.42,
            away_win_probability=0.58)])
        ctx = context_from_direct(direct).set_index('team')
        self.assertAlmostEqual(ctx.loc['EDM', 'team_win_probability'], 0.58)
        self.assertAlmostEqual(ctx.loc['EDM', 'team_expected_goals'], 3.2)
        self.assertEqual(ctx.loc['EDM', 'team_context_source'],
                         'direct_team_moneypuck_xg')

    def test_bundle_context_is_labelled_player_sum_challenger(self):
        teams = pd.DataFrame([
            dict(game_id=1, team='EDM', opponent='MTL', model='default',
                 expected_goals=3.2),
            dict(game_id=1, team='MTL', opponent='EDM', model='default',
                 expected_goals=2.8),
            dict(game_id=1, team='EDM', opponent='MTL', model='candidate',
                 expected_goals=9.9),
        ])
        ctx = context_from_bundle(teams).set_index('team')
        self.assertGreater(ctx.loc['EDM', 'team_win_probability'], 0.5)
        self.assertAlmostEqual(
            ctx.loc['EDM', 'team_win_probability']
            + ctx.loc['MTL', 'team_win_probability'], 1.0, places=9)
        self.assertEqual(ctx.loc['EDM', 'team_context_source'],
                         'player_sum_bundle_challenger')


class AddTeamContextTests(unittest.TestCase):
    def test_challenger_columns_adjust_without_touching_selected(self):
        direct = pd.DataFrame([dict(
            game_id=1, home='MTL', away='EDM', home_goal_mean=2.8,
            away_goal_mean=3.2, home_win_probability=0.42,
            away_win_probability=0.58)])
        out = add_team_context(watch_frame(), context_from_direct(direct))
        fav, dog, none = out.iloc[0], out.iloc[1], out.iloc[2]
        # Selected forecasts unchanged.
        self.assertEqual(out.expected_pp_points_if_plays.tolist(),
                         [0.35, 0.35, 0.35])
        # Favorite boosted, underdog discounted, missing context neutral.
        self.assertGreater(
            fav.expected_pp_points_if_plays_team_context_challenger, 0.35)
        self.assertLess(
            dog.expected_pp_points_if_plays_team_context_challenger, 0.35)
        self.assertEqual(none.team_context_factor, 1.0)
        self.assertEqual(none.team_context_source, 'unavailable')
        self.assertTrue(np.isnan(none.team_win_probability))

    def test_empty_context_degrades_to_neutral(self):
        out = add_team_context(watch_frame(), pd.DataFrame())
        self.assertTrue((out.team_context_factor == 1.0).all())
        self.assertTrue((out.team_context_source == 'unavailable').all())

    def test_duplicate_context_identity_rejected(self):
        ctx = pd.DataFrame([
            dict(game_id=1, team='EDM', opponent='MTL',
                 team_win_probability=0.5, team_expected_goals=3.0,
                 opponent_expected_goals=3.0, team_context_source='x'),
            dict(game_id=1, team='EDM', opponent='MTL',
                 team_win_probability=0.6, team_expected_goals=3.1,
                 opponent_expected_goals=2.9, team_context_source='x'),
        ])
        with self.assertRaisesRegex(ValueError, 'Duplicate team context'):
            add_team_context(watch_frame(), ctx)


if __name__ == '__main__':
    unittest.main()
