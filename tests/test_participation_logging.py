import unittest

import numpy as np
import pandas as pd

from src.fantasy.participation_logging import (
    LEGACY_NOT_LOGGED, add_participation_context,
    summarize_selected_nonparticipants, validate_participation_context)


def lineup_frame():
    return pd.DataFrame([
        # Published projected lineup overrides the heuristic distinction.
        dict(game_id=1, player_id=11, selected_for_trial=True,
             selection_reason="published_projected_lineup_not_confirmed",
             played_last_team_game=False, published_lineup_applied=True),
        dict(game_id=1, player_id=12, selected_for_trial=True,
             selection_reason="last_game_appearance_in_trial",
             played_last_team_game=True, published_lineup_applied=False),
        dict(game_id=1, player_id=13, selected_for_trial=True,
             selection_reason="replacement_by_predicted_toi",
             played_last_team_game=False, published_lineup_applied=False),
        dict(game_id=1, player_id=14, selected_for_trial=False,
             selection_reason="excluded_by_saved_injury_label",
             played_last_team_game=True, published_lineup_applied=False),
        dict(game_id=1, player_id=15, selected_for_trial=False,
             selection_reason="outside_published_projected_lineup",
             played_last_team_game=True, published_lineup_applied=True),
        dict(game_id=1, player_id=16, selected_for_trial=False,
             selection_reason="missing_model_history",
             played_last_team_game=False, published_lineup_applied=False),
        dict(game_id=1, player_id=17, selected_for_trial=False,
             selection_reason="outside_trial_lineup",
             played_last_team_game=False, published_lineup_applied=False),
    ])


class ParticipationLoggingTests(unittest.TestCase):
    def test_every_context_branch_is_labelled(self):
        labelled = add_participation_context(lineup_frame())
        self.assertEqual(list(labelled.participation_context_reason), [
            "selected_published_projected_lineup_unconfirmed",
            "selected_heuristic_last_game_appearance",
            "selected_heuristic_replacement_no_last_game",
            "not_selected_excluded_by_saved_injury_label",
            "not_selected_outside_published_projected_lineup",
            "not_selected_missing_model_history",
            "not_selected_outside_trial_lineup",
        ])
        self.assertTrue(validate_participation_context(labelled))

    def test_csv_string_booleans_and_missing_audit_fields(self):
        frame = pd.DataFrame([
            dict(game_id=1, player_id=11, selected_for_trial="True",
                 selection_reason="last_game_appearance_in_trial",
                 played_last_team_game="True"),
            dict(game_id=1, player_id=12, selected_for_trial="False",
                 selection_reason="outside_trial_lineup",
                 played_last_team_game="False"),
        ])
        labelled = add_participation_context(frame)
        self.assertEqual(
            labelled.participation_context_reason.iloc[0],
            "selected_heuristic_last_game_appearance")
        self.assertTrue(validate_participation_context(labelled))

    def test_validation_rejects_unknown_and_inconsistent_labels(self):
        labelled = add_participation_context(lineup_frame())
        bad = labelled.copy()
        bad.loc[0, "participation_context_reason"] = "healthy_scratch"
        with self.assertRaisesRegex(ValueError, "Unknown participation"):
            validate_participation_context(bad)
        bad = labelled.copy()
        bad.loc[0, "selected_for_trial"] = False
        with self.assertRaisesRegex(ValueError, "disagrees"):
            validate_participation_context(bad)
        # Same player-game, different model rows must not disagree.
        doubled = pd.concat([labelled, labelled.assign(model="default")],
                            ignore_index=True)
        doubled.loc[len(labelled), "participation_context_reason"] = \
            "selected_heuristic_last_game_appearance"
        with self.assertRaisesRegex(ValueError, "differs across models"):
            validate_participation_context(doubled)

    def test_legacy_bundle_without_label_still_validates(self):
        self.assertFalse(validate_participation_context(lineup_frame()))

    def test_selected_nonparticipant_breakdown(self):
        scored = add_participation_context(lineup_frame())
        scored["injury_status"] = "UNKNOWN"
        scored["roster_source"] = "current_official_roster"
        scored["actual_toi_minutes"] = [np.nan, 18.0, np.nan, np.nan,
                                        np.nan, np.nan, np.nan]
        summary = summarize_selected_nonparticipants(scored)
        # Only the two selected absentees count; unselected absentees and
        # the selected participant do not.
        self.assertEqual(
            int(summary.selected_nonparticipants.sum()), 2)
        self.assertEqual(set(summary.participation_context_reason), {
            "selected_published_projected_lineup_unconfirmed",
            "selected_heuristic_replacement_no_last_game",
        })

    def test_legacy_nonparticipants_are_not_reconstructed(self):
        scored = lineup_frame()
        scored["actual_toi_minutes"] = np.nan
        summary = summarize_selected_nonparticipants(scored)
        self.assertEqual(list(summary.participation_context_reason),
                         [LEGACY_NOT_LOGGED])
        self.assertEqual(
            int(summary.selected_nonparticipants.iloc[0]), 3)


if __name__ == "__main__":
    unittest.main()
