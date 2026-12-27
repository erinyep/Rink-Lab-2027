import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.fantasy.model_scoreboard import (
    render_model_scoreboard_html, scoreboard_rows, verdict_line)
from scripts.postgame_scoring import validate_allowlisted

ROOT = Path(__file__).resolve().parents[1]


def sample():
    return {
        "dates_scored": ["2026-12-20", "2026-12-26"],
        "season_winner_metrics": {
            "direct_team": {"games": 108, "brier": 0.2369,
                            "log_loss": 0.6659, "favorite_accuracy": 0.611},
            "calibrated_team_trial": {"games": 108, "brier": 0.2374,
                                      "log_loss": 0.6668,
                                      "favorite_accuracy": 0.556},
            "coin_flip": {"games": 108, "brier": 0.25, "log_loss": 0.6931,
                          "favorite_accuracy": 0.0},
        },
        "market_benchmark": {
            "paired_games": 50, "promotion_gate_paired_games": 60,
            "gate_met": False,
            "metrics": {
                "market_devigged": {"games": 50, "brier": 0.2477,
                                    "log_loss": 0.6888,
                                    "favorite_accuracy": 0.58},
                "blend_75_25": {"games": 50, "brier": 0.2380,
                                "log_loss": 0.6685,
                                "favorite_accuracy": 0.58},
            },
        },
        "challenger_comparisons": {
            "prospective_from": "2026-12-21",
            "comparisons": {
                "calibrated_team_trial": {
                    "prospective_from": "2026-12-21",
                    "prospective": {"games": 27, "metrics": {"brier": {
                        "games": 27, "baseline": 0.2545,
                        "challenger": 0.2613}}},
                    "sample_gate_met": False,
                    "point_estimate_margin_met": False,
                },
                "market_devigged": {
                    "prospective_from": "2026-12-16",
                    "prospective": {"games": 50, "metrics": {"brier": {
                        "games": 50, "baseline": 0.2354,
                        "challenger": 0.2477}}},
                    "sample_gate_met": False,
                    "point_estimate_margin_met": False,
                },
                "blend_75_25": {
                    "prospective_from": "2026-12-16",
                    "prospective": {"games": 50, "metrics": {"brier": {
                        "games": 50, "baseline": 0.2354,
                        "challenger": 0.2380}}},
                    "sample_gate_met": False,
                    "point_estimate_margin_met": False,
                },
            },
        },
    }


class ModelScoreboardTest(unittest.TestCase):
    def test_rows_cover_all_models_with_roles(self):
        rows = scoreboard_rows(sample())
        self.assertEqual(
            [r["model"] for r in rows],
            ["Direct-team", "Calibrated", "Player-sum", "Goal-history",
             "Walk-forward refit", "Market (de-vigged)",
             "Blend 75/25 (direct/market)", "Blend 50/50 (direct/market)",
             "Coin flip"])
        self.assertEqual(rows[0]["role"], "Selected")
        self.assertEqual(rows[0]["prospective_brier"], 0.2545)
        self.assertEqual(rows[5]["games"], 50)  # paired market sample
        self.assertIsNone(rows[-1]["favorite_accuracy"])

    def test_render_shows_verdict_gate_and_last_scored(self):
        html = render_model_scoreboard_html(sample())
        self.assertIn("Keep direct-team", html)
        self.assertIn("2026-12-26", html)
        self.assertIn("50/60", html)
        self.assertIn("Benchmark only", html)
        self.assertIn("Prospective Brier", html)
        self.assertIn("../history/postgame_scoreboard.json", html)

    def test_verdict_requires_human_review_when_gate_met(self):
        board = sample()
        comp = board["challenger_comparisons"]["comparisons"][
            "calibrated_team_trial"]
        comp["sample_gate_met"] = True
        comp["point_estimate_margin_met"] = True
        self.assertIn("human review", verdict_line(board))
        self.assertIn("Keep direct-team selected for now",
                      verdict_line(board))

    def test_missing_data_renders_blank_not_crash(self):
        html = render_model_scoreboard_html({})
        self.assertIn("not yet scored", html)
        self.assertIn("Coin flip", html)

    def test_panel_in_postgame_allowlist(self):
        self.assertTrue(validate_allowlisted(
            ["docs/model-scoreboard/index.html"]))

    def test_committed_panel_matches_current_scoreboard(self):
        scoreboard = json.loads(
            (ROOT / "docs/history/postgame_scoreboard.json").read_text())
        panel = (ROOT / "docs/model-scoreboard/index.html").read_text()
        self.assertEqual(panel, render_model_scoreboard_html(scoreboard))

    def test_surfaces_link_to_panel(self):
        for path in ("docs/index.html", "templates/nhl_outlook.html",
                     "scripts/prepare_github_report.py"):
            self.assertIn("model-scoreboard/", (ROOT / path).read_text(),
                          path)


if __name__ == "__main__":
    unittest.main()
