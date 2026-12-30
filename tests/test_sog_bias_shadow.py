import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from src.fantasy.model_policy import validate_current_model_policy
from src.fantasy.sog_bias_shadow import (
    BASE_MODEL, SHADOW_FACTOR, SHADOW_FIELD, add_sog_bias_shadow,
    build_sog_bias_shadow_review, paired_game_rows, shadow_config,
    summarize_paired, validate_shadow_config)


def projections():
    return pd.DataFrame([
        dict(game_id=1, player_id=11, model=BASE_MODEL,
             expected_shots_if_plays=2.0),
        dict(game_id=1, player_id=12, model=BASE_MODEL,
             expected_shots_if_plays=1.0),
        dict(game_id=1, player_id=11, model="default",
             expected_shots_if_plays=2.2),
        dict(game_id=2, player_id=21, model=BASE_MODEL,
             expected_shots_if_plays=3.0),
    ])


class SogBiasShadowTests(unittest.TestCase):
    def test_shadow_only_on_calibrated_rows_and_base_untouched(self):
        frame = projections()
        shadowed = add_sog_bias_shadow(frame)
        calibrated = shadowed[shadowed.model.eq(BASE_MODEL)]
        self.assertTrue(np.allclose(
            calibrated[SHADOW_FIELD],
            calibrated.expected_shots_if_plays * SHADOW_FACTOR))
        self.assertTrue(
            shadowed.loc[shadowed.model.eq("default"), SHADOW_FIELD]
            .isna().all())
        pd.testing.assert_series_equal(
            shadowed.expected_shots_if_plays,
            frame.expected_shots_if_plays)

    def test_config_drift_fails_closed(self):
        config = shadow_config()
        config["factor"] = 1.10
        with self.assertRaisesRegex(ValueError, "pre-registered"):
            validate_shadow_config(config)
        with self.assertRaisesRegex(ValueError, "pre-registered"):
            add_sog_bias_shadow(projections(), config)

    def test_current_policy_keeps_selected_sog_and_shadow_spec(self):
        policy = validate_current_model_policy("2026-12-30")
        self.assertEqual(policy["primary_sog_model"], BASE_MODEL)
        self.assertEqual(policy["fantasy_shots_model"], "default")
        self.assertEqual(policy["sog_bias_shadow_factor"], SHADOW_FACTOR)
        self.assertEqual(policy["sog_bias_shadow_status"],
                         "shadow_only_not_selected_not_fantasy")
        on_disk = json.loads(
            Path("config/daily_forecast_trial.json").read_text())
        self.assertEqual(on_disk["sog_bias_shadow"], shadow_config())
        self.assertNotIn("sog_bias_shadow", on_disk["models"])

    def test_paired_rows_identical_player_games(self):
        scored = add_sog_bias_shadow(projections())
        scored["actual_shots"] = [3.0, 1.0, 3.0, np.nan]
        paired = paired_game_rows(scored)
        # Game 2's only calibrated row did not play; the default row in
        # game 1 never enters. Two paired player-games in one game.
        self.assertEqual(len(paired), 1)
        row = paired.iloc[0]
        self.assertEqual(row.player_games, 2)
        self.assertAlmostEqual(row.base_predicted_total, 3.0)
        self.assertAlmostEqual(row.shadow_predicted_total, 3.12)
        self.assertAlmostEqual(row.actual_total, 4.0)
        self.assertAlmostEqual(row.base_bias, -0.5)
        self.assertAlmostEqual(row.shadow_bias, -0.44)
        summary = summarize_paired(paired)
        self.assertEqual(summary["paired_games"], 1)
        self.assertLess(summary["poisson_nll_delta"], 0)

    def test_legacy_bundle_contributes_no_paired_games(self):
        scored = projections()
        scored["actual_shots"] = 2.0
        self.assertTrue(paired_game_rows(scored).empty)
        self.assertEqual(summarize_paired(paired_game_rows(scored)),
                         {"paired_games": 0, "player_games": 0})

    def test_wrong_frozen_factor_is_refused(self):
        scored = add_sog_bias_shadow(projections())
        scored["actual_shots"] = 2.0
        scored.loc[0, SHADOW_FIELD] *= 1.5
        with self.assertRaisesRegex(ValueError, "pre-registered factor"):
            paired_game_rows(scored)

    def test_gate_review_counts_only_scored_shadow_dates(self):
        with tempfile.TemporaryDirectory() as tmp:
            history = Path(tmp)
            scored = add_sog_bias_shadow(projections())
            scored["actual_shots"] = [3.0, 1.0, 3.0, 4.0]
            paired = paired_game_rows(scored)
            folder = history / "postgame_2026-12-31"
            folder.mkdir()
            paired.to_csv(folder / "sog_bias_shadow_paired.csv",
                          index=False)
            (folder / "scorecard.json").write_text(json.dumps(
                {"date": "2026-12-31", "status": "scored"}))
            # A legacy scored date without the shadow file adds nothing.
            legacy = history / "postgame_2026-12-30"
            legacy.mkdir()
            (legacy / "scorecard.json").write_text(json.dumps(
                {"date": "2026-12-30", "status": "scored"}))
            review = build_sog_bias_shadow_review(history)
            self.assertEqual(review["paired_games"], 2)
            self.assertEqual(review["dates_scored"], ["2026-12-31"])
            self.assertFalse(review["gate"]["sample_gate_met"])
            self.assertEqual(review["gate"]["promotion_status"],
                             "shadow_only_gate_not_met")
            self.assertIsNotNone(
                review["poisson_nll_delta_ci95_game_cluster"])

    def test_gate_review_rejects_repeated_games(self):
        with tempfile.TemporaryDirectory() as tmp:
            history = Path(tmp)
            scored = add_sog_bias_shadow(projections())
            scored["actual_shots"] = 2.0
            paired = paired_game_rows(scored)
            for date in ("2026-12-31", "2027-01-01"):
                folder = history / f"postgame_{date}"
                folder.mkdir()
                paired.to_csv(folder / "sog_bias_shadow_paired.csv",
                              index=False)
                (folder / "scorecard.json").write_text(json.dumps(
                    {"date": date, "status": "scored"}))
            with self.assertRaisesRegex(ValueError, "repeated"):
                build_sog_bias_shadow_review(history)


if __name__ == "__main__":
    unittest.main()
