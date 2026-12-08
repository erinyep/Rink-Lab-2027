import csv
import json
from datetime import date
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.postgame_scoring import (
    acquire_actuals, actuals_only_scorecard, blend_starter_brier,
    build_scoreboard, discover_bundles, parse_schedule_games,
    preserve_previous_vintage, render_summary_markdown, resolve_target_date,
    summarize_scorecard, team_model_for_date, validate_allowlisted,
)


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


class ResolveDateTest(unittest.TestCase):
    def test_schedule_and_blank_dispatch_mean_yesterday_eastern(self):
        today = date(2026, 12, 8)
        self.assertEqual(resolve_target_date("schedule", "", today), "2026-12-07")
        self.assertEqual(
            resolve_target_date("workflow_dispatch", "", today), "2026-12-07")
        self.assertEqual(
            resolve_target_date("workflow_dispatch", "2026-12-01", today),
            "2026-12-01")

    def test_future_or_today_rejected(self):
        with self.assertRaises(ValueError):
            resolve_target_date("workflow_dispatch", "2026-12-08",
                                date(2026, 12, 8))


class DiscoveryTest(unittest.TestCase):
    def test_latest_issue_and_manifest_date_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for stamp, released in [("20261207T140000Z", "2026-12-07T14:00:00Z"),
                                    ("20261207T170000Z", "2026-12-07T17:00:00Z")]:
                bundle = root / f"daily_2026-12-07_{stamp}"
                bundle.mkdir()
                (bundle / "manifest.json").write_text(json.dumps(
                    {"date": "2026-12-07", "released_at_utc": released,
                     "games": 4, "pregame_games": 4}))
            wrong = root / "daily_2026-12-07_20261207T180000Z"
            wrong.mkdir()
            (wrong / "manifest.json").write_text(json.dumps(
                {"date": "2026-12-06", "released_at_utc": "2026-12-07T18:00:00Z"}))
            found = discover_bundles(root, "2026-12-07")
            self.assertEqual([b["name"] for b in found],
                             ["daily_2026-12-07_20261207T140000Z",
                              "daily_2026-12-07_20261207T170000Z"])
            self.assertEqual(discover_bundles(root, "2026-12-08"), [])

    def test_team_model_date_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            team = Path(tmp)
            (team / "manifest.json").write_text(json.dumps({"date": "2026-12-07"}))
            (team / "team_win_probabilities.csv").write_text("game_id\n1\n")
            self.assertEqual(team_model_for_date(team, "2026-12-07"), str(team))
            self.assertIsNone(team_model_for_date(team, "2026-12-08"))


class AcquireTest(unittest.TestCase):
    def test_finals_and_pending_split(self):
        schedule = {"gameWeek": [{"date": "2026-12-07", "games": [
            {"id": 1, "season": 20262027, "gameType": 2, "gameState": "OFF",
             "startTimeUTC": "2026-12-08T00:00:00Z",
             "awayTeam": {"abbrev": "COL"}, "homeTeam": {"abbrev": "NYI"}},
            {"id": 2, "season": 20262027, "gameType": 2, "gameState": "FUT",
             "startTimeUTC": "2026-12-08T03:00:00Z",
             "awayTeam": {"abbrev": "WSH"}, "homeTeam": {"abbrev": "VAN"}},
        ]}]}
        box = {"id": 1, "season": 20262027, "gameType": 2,
               "gameState": "OFF", "gameDate": "2026-12-07"}

        def fetcher(url):
            return json.dumps(schedule if "schedule" in url else box).encode()

        with tempfile.TemporaryDirectory() as tmp:
            meta = acquire_actuals("2026-12-07", Path(tmp), fetcher=fetcher)
            self.assertEqual(meta["final_games"], 1)
            self.assertEqual(len(meta["pending_games"]), 1)
            self.assertTrue((Path(tmp) / "boxscore_1.json").is_file())
            self.assertTrue(meta["actuals_sha256"])

    def test_parse_schedule_ignores_other_dates_and_types(self):
        payload = {"gameWeek": [{"date": "2026-12-06", "games": [
            {"id": 9, "season": 20262027, "gameType": 2}]}]}
        self.assertEqual(parse_schedule_games(payload, "2026-12-07"), [])


class SummarizeTest(unittest.TestCase):
    def _evaluate_dir(self, root):
        write_csv(root / "winner_metrics.csv", [
            {"model": "direct_team", "games": 4, "brier": 0.222,
             "log_loss": 0.637, "favorite_accuracy": 0.75, "goal_mae": 1.8,
             "predicted_goals": 25.2, "actual_goals": 23},
            {"model": "goal_history_baseline", "games": 4, "brier": 0.200,
             "log_loss": 0.590, "favorite_accuracy": 0.75, "goal_mae": 1.7,
             "predicted_goals": 24.5, "actual_goals": 23},
        ])
        write_csv(root / "player_metrics.csv", [
            {"model": "calibrated_opponent_sog_trial", "category": "shots",
             "rows": 132, "mae": 0.958, "bias": -0.129,
             "predicted_total": 194, "actual_total": 211},
            {"model": "default", "category": "shots", "rows": 132,
             "mae": 0.963, "bias": -0.03, "predicted_total": 207,
             "actual_total": 211},
        ])
        write_csv(root / "coverage.csv", [
            {"games": 4, "actual_participants": 144,
             "modeled_participants": 132, "unmodeled_participants": 12,
             "selected_player_games": 144, "selected_nonparticipants": 12}])
        write_csv(root / "goalie_starter_scores.csv", [
            {"model": "goalie_history_baseline", "scoring_status": "scored",
             "brier_score": 0.515}])
        write_csv(root / "player_projections_scored.csv", [
            {"game_id": 1, "player_id": 10, "selected_for_trial": True,
             "actual_toi_minutes": 15.0},
            {"game_id": 1, "player_id": 11, "selected_for_trial": True,
             "actual_toi_minutes": ""},
        ])
        return root

    def test_summary_and_markdown(self):
        with tempfile.TemporaryDirectory() as tmp:
            evaluate = self._evaluate_dir(Path(tmp))
            card = summarize_scorecard(
                "2026-12-07", {"name": "daily_2026-12-07_x"}, evaluate,
                {"final_games": 4, "pending_games": [],
                 "actuals_sha256": "abc"}, "scored")
            self.assertAlmostEqual(
                card["winner_metrics"]["direct_team"]["brier"], 0.222)
            self.assertEqual(card["coverage"]["selected_played"], 1)
            self.assertEqual(card["coverage"]["played_not_selected"], 143)
            self.assertAlmostEqual(
                card["goalie_starters"]["provisional_brier"], 0.515)
            markdown = render_summary_markdown(card)
            self.assertIn("direct_team", markdown)
            self.assertIn("calibrated_opponent_sog_trial", markdown)

    def test_actuals_only_never_reconstructs(self):
        card = actuals_only_scorecard(
            "2026-11-28", {"final_games": 9, "pending_games": [],
                           "actuals_sha256": "x"},
            "no_saved_forecast", "No saved forecast — actuals only.")
        self.assertEqual(card["status"], "no_saved_forecast")
        self.assertEqual(card["winner_metrics"], {})
        self.assertIn("No forecast was reconstructed",
                      render_summary_markdown(card))


class BlendTest(unittest.TestCase):
    def test_blend_brier_and_omitted_starter(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle, actuals = Path(tmp) / "bundle", Path(tmp) / "actuals"
            write_csv(bundle / "goalie_projections.csv", [
                {"game_id": 1, "team": "COL", "player_id": 10,
                 "issue_timing": "pregame",
                 "start_share_projected_blend_trial": 0.75},
                {"game_id": 1, "team": "COL", "player_id": 11,
                 "issue_timing": "pregame",
                 "start_share_projected_blend_trial": 0.25},
                {"game_id": 1, "team": "NYI", "player_id": 20,
                 "issue_timing": "pregame",
                 "start_share_projected_blend_trial": 0.9},
                {"game_id": 1, "team": "NYI", "player_id": 21,
                 "issue_timing": "pregame",
                 "start_share_projected_blend_trial": 0.1},
            ])
            write_csv(actuals / "goalie_game_stats.csv", [
                {"game_id": 1, "team": "COL", "player_id": 10, "starter": True},
                {"game_id": 1, "team": "NYI", "player_id": 99, "starter": True},
            ])
            result = blend_starter_brier(bundle, actuals)
            # COL: .25^2+.25^2=.125; NYI omitted starter: .9^2+.1^2+1=1.82
            self.assertAlmostEqual(result["brier"], (0.125 + 1.82) / 2)
            self.assertEqual(result["actual_starter_in_candidates"], 1)

    def test_missing_blend_column_returns_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp)
            write_csv(bundle / "goalie_projections.csv",
                      [{"game_id": 1, "team": "COL", "player_id": 10}])
            self.assertIsNone(blend_starter_brier(bundle, bundle))


class PublishTest(unittest.TestCase):
    def test_allowlist(self):
        self.assertTrue(validate_allowlisted([
            "docs/history/postgame_2026-12-07/scorecard.json",
            "docs/history/postgame_index.json",
            "docs/history/postgame_scoreboard.json"]))
        with self.assertRaises(ValueError):
            validate_allowlisted(["docs/report/index.html"])
        with self.assertRaises(ValueError):
            validate_allowlisted([".env"])

    def test_scoreboard_weighted_and_rolling(self):
        with tempfile.TemporaryDirectory() as tmp:
            history = Path(tmp)
            for day, brier in [("2026-11-29", 0.30), ("2026-12-07", 0.20)]:
                folder = history / f"postgame_{day}"
                folder.mkdir()
                (folder / "scorecard.json").write_text(json.dumps({
                    "date": day, "status": "scored",
                    "winner_metrics": {"direct_team": {
                        "games": 4, "brier": brier, "log_loss": 0.6,
                        "favorite_accuracy": 0.5}}}))
            index, board = build_scoreboard(history)
            self.assertEqual(len(index), 2)
            self.assertAlmostEqual(
                board["season_winner_metrics"]["direct_team"]["brier"], 0.25)
            self.assertAlmostEqual(
                board["rolling_7_day_winner_metrics"]["direct_team"]["brier"],
                0.20)

    def test_vintage_preserved_on_corrected_actuals(self):
        with tempfile.TemporaryDirectory() as tmp:
            existing, staging = Path(tmp) / "old", Path(tmp) / "new"
            for folder, digest in [(existing, "a" * 64), (staging, "b" * 64)]:
                folder.mkdir()
                (folder / "scorecard.json").write_text(json.dumps(
                    {"date": "2026-12-07",
                     "actuals": {"actuals_sha256": digest}}))
                (folder / "README.md").write_text("old\n")
            preserved = preserve_previous_vintage(existing, staging)
            self.assertIsNotNone(preserved)
            self.assertTrue(
                (staging / "vintages" / ("a" * 12) / "scorecard.json").is_file())
            # Same vintage rerun is a no-op (idempotent).
            (existing / "scorecard.json").write_text(json.dumps(
                {"date": "2026-12-07", "actuals": {"actuals_sha256": "b" * 64}}))
            self.assertIsNone(preserve_previous_vintage(existing, staging))


if __name__ == "__main__":
    unittest.main()
