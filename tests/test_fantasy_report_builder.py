import unittest

import pandas as pd

from scripts.build_today_report import join_goalie_roster, match_streamer_candidates


class StreamerIdentityTests(unittest.TestCase):
    def test_omits_both_ambiguous_free_agents_and_keeps_unique_matches(self):
        available = pd.DataFrame({
            'espn_player_id': [1, 2, 3, 4, 5, 6],
            'availability_status': ['FREEAGENT'] * 5 + ['WAIVERS'],
            'injury_status': ['ACTIVE'] * 6,
        })
        crosswalk = pd.DataFrame({
            'espn_player_id': [1, 2, 3, 5, 6],
            'nhl_player_id': [10, 10, 20, 40, 50],
        })

        candidates, omitted = match_streamer_candidates(available, crosswalk, {'5'})

        self.assertEqual(candidates.espn_player_id.tolist(), [3])
        self.assertEqual(omitted, 1)

    def test_omits_free_agent_alias_of_a_rostered_player(self):
        available = pd.DataFrame({
            'espn_player_id': [1, 2],
            'availability_status': ['FREEAGENT', 'FREEAGENT'],
            'injury_status': ['ACTIVE', 'OUT'],
        })
        crosswalk = pd.DataFrame({
            'espn_player_id': [1, 2, 3],
            'nhl_player_id': [10, 20, 10],
        })

        candidates, omitted = match_streamer_candidates(available, crosswalk, {'3'})

        self.assertTrue(candidates.empty)
        self.assertEqual(omitted, 1)


class GoalieRosterJoinTests(unittest.TestCase):
    def test_unmatched_roster_goalies_do_not_break_matched_forecast_join(self):
        projections = pd.DataFrame([
            {'player_id': 10, 'model': 'goalie_history_baseline', 'injury_status': 'UNKNOWN'},
            {'player_id': 20, 'model': 'goalie_history_baseline', 'injury_status': 'UNKNOWN'},
        ])
        own = pd.DataFrame([
            {'is_goalie': True, 'nhl_player_id': 10, 'lineup_slot': 'G',
             'injury_status': 'ACTIVE', 'start_local': '7:00 PM'},
            {'is_goalie': True, 'nhl_player_id': None, 'lineup_slot': 'Bench',
             'injury_status': 'ACTIVE', 'start_local': ''},
            {'is_goalie': True, 'nhl_player_id': None, 'lineup_slot': 'Bench',
             'injury_status': 'ACTIVE', 'start_local': ''},
        ])

        result = join_goalie_roster(projections, own)

        self.assertEqual(result.player_id.tolist(), [10])
        self.assertEqual(result.lineup_slot.tolist(), ['G'])

    def test_duplicate_matched_roster_goalies_fail_with_clear_message(self):
        projections = pd.DataFrame([
            {'player_id': 10, 'model': 'goalie_history_baseline', 'injury_status': 'UNKNOWN'},
        ])
        own = pd.DataFrame([
            {'is_goalie': True, 'nhl_player_id': 10, 'lineup_slot': 'G',
             'injury_status': 'ACTIVE', 'start_local': '7:00 PM'},
            {'is_goalie': True, 'nhl_player_id': 10, 'lineup_slot': 'Bench',
             'injury_status': 'ACTIVE', 'start_local': ''},
        ])

        with self.assertRaisesRegex(ValueError, 'Duplicate matched goalie identity'):
            join_goalie_roster(projections, own)


if __name__ == '__main__':
    unittest.main()
