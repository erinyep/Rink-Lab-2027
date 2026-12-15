import unittest

import pandas as pd

from src.fantasy.market_odds import (
    add_market_display, consensus_from_payload, devig_two_way)
from src.fantasy.schedule import normalize_team

EVENT = dict(
    id='evt1', home_team='Montreal Canadiens', away_team='Edmonton Oilers',
    commence_time='2026-12-15T00:30:00Z',
    bookmakers=[
        dict(key='pinnacle', markets=[
            dict(key='h2h', outcomes=[
                dict(name='Montreal Canadiens', price=2.10),
                dict(name='Edmonton Oilers', price=1.80)]),
            dict(key='totals', outcomes=[
                dict(name='Over', point=6.5, price=1.91),
                dict(name='Under', point=6.5, price=1.91)]),
        ]),
        dict(key='draftkings', markets=[
            dict(key='h2h', outcomes=[
                dict(name='Montreal Canadiens', price=2.00),
                dict(name='Edmonton Oilers', price=1.83)]),
        ]),
        dict(key='broken', markets=[
            dict(key='h2h', outcomes=[dict(name='Montreal Canadiens', price=2.0)]),
        ]),
    ])


class DevigTests(unittest.TestCase):
    def test_devig_sums_to_one_and_favorite_above_half(self):
        home, away = devig_two_way(2.10, 1.80)
        self.assertAlmostEqual(home + away, 1.0)
        self.assertLess(home, 0.5)
        self.assertEqual(devig_two_way(None, 1.8), (None, None))
        self.assertEqual(devig_two_way(1.0, 2.0), (None, None))


class ConsensusTests(unittest.TestCase):
    def test_consensus_median_and_display_books(self):
        frame = consensus_from_payload([EVENT], sampled_at_utc='t')
        self.assertEqual(len(frame), 1)
        row = frame.iloc[0]
        self.assertEqual(row.market_books_used, 2)
        self.assertAlmostEqual(row.market_total_line, 6.5)
        self.assertIsNotNone(row.pinnacle_home_win_probability_devigged)
        self.assertIsNotNone(row.draftkings_home_win_probability_devigged)
        self.assertIn('benchmark_only', row.market_source)

    def test_display_join_flips_for_away_and_quarantines_unmapped(self):
        consensus = consensus_from_payload([EVENT])
        aliases = {normalize_team('Montreal Canadiens'): 'MTL',
                   normalize_team('Edmonton Oilers'): 'EDM'}
        watch = pd.DataFrame([dict(team='EDM'), dict(team='XXX')])
        out = add_market_display(watch, consensus, aliases)
        self.assertGreater(out.iloc[0].market_team_win_probability_devigged, 0.5)
        self.assertTrue(pd.isna(out.iloc[1].market_team_win_probability_devigged))

    def test_no_consensus_is_neutral_display(self):
        out = add_market_display(pd.DataFrame([dict(team='EDM')]), None, {})
        self.assertTrue(pd.isna(out.iloc[0].market_team_win_probability_devigged))


if __name__ == '__main__':
    unittest.main()
