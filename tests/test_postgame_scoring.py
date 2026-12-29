import csv
import json
import os
import subprocess
from datetime import date
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.postgame_scoring import (
    acquire_actuals, actuals_only_scorecard, blend_starter_brier,
    build_scoreboard, discover_bundles, parse_schedule_games,
    preserve_previous_vintage, render_summary_markdown, resolve_target,
    resolve_target_date,
    market_paired_scoring, safe_failure_summary, summarize_scorecard, finalize_scorecard_manifest,
    team_model_for_date,
    validate_allowlisted,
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

    def test_schedule_catches_up_oldest_missing_after_latest_indexed(self):
        # Dec. 27, 2026 was skipped when the single cron was delayed
        # past midnight: index ended Dec. 26, yesterday was Dec. 28.
        index = [{"date": "2026-12-26", "status": "scored"}]
        got = resolve_target("schedule", "", date(2026, 12, 29), index)
        self.assertEqual(got, {"date": "2026-12-27", "proceed": True,
                               "reason": "catchup_oldest_missing"})
        # Next run catches up the following day, not the same one.
        index.append({"date": "2026-12-27", "status": "scored"})
        got = resolve_target("schedule", "", date(2026, 12, 29), index)
        self.assertEqual(got["date"], "2026-12-28")

    def test_backup_noops_when_yesterday_already_indexed(self):
        index = [{"date": "2026-12-27", "status": "scored"}]
        got = resolve_target("schedule", "", date(2026, 12, 28), index)
        self.assertEqual(got, {"date": "2026-12-27", "proceed": False,
                               "reason": "already_indexed"})
        for status in ("skipped_no_games", "no_saved_forecast"):
            got = resolve_target(
                "schedule", "", date(2026, 12, 28),
                [{"date": "2026-12-27", "status": status}])
            self.assertFalse(got["proceed"], status)

    def test_pending_yesterday_retried_and_manual_date_exact(self):
        index = [{"date": "2026-12-27", "status": "pending_games"}]
        got = resolve_target("schedule", "", date(2026, 12, 28), index)
        self.assertTrue(got["proceed"])
        self.assertEqual(got["date"], "2026-12-27")
        got = resolve_target("workflow_dispatch", "2026-12-20",
                             date(2026, 12, 28), index)
        self.assertEqual(got, {"date": "2026-12-20", "proceed": True,
                               "reason": "manual_date"})

    def test_missing_index_falls_back_to_yesterday(self):
        for index in (None, [], "garbage", [{"date": "bad"}]):
            got = resolve_target("schedule", "", date(2026, 12, 28),
                                 index)
            self.assertEqual(got["date"], "2026-12-27")
            self.assertTrue(got["proceed"])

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

    def test_final_manifest_hashes_summary_and_market_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "manifest.json").write_text(json.dumps({
                "inputs": {"bundle": "original"}, "files": {"README.md": "obsolete"}}))
            for name in ("README.md", "scorecard.json", "market_paired_scores.csv"):
                (folder / name).write_text("final " + name)
            result = finalize_scorecard_manifest(folder)
            self.assertEqual(result["inputs"]["bundle"], "original")
            self.assertEqual(set(result["files"]), {"README.md", "scorecard.json", "market_paired_scores.csv"})
            self.assertNotEqual(result["files"]["README.md"], "obsolete")
            for name, digest in result["files"].items():
                import hashlib
                self.assertEqual(hashlib.sha256((folder/name).read_bytes()).hexdigest(), digest)

    def test_actuals_only_never_reconstructs(self):
        card = actuals_only_scorecard(
            "2026-11-28", {"final_games": 9, "pending_games": [],
                           "actuals_sha256": "x"},
            "no_saved_forecast", "No saved forecast — actuals only.")
        self.assertEqual(card["status"], "no_saved_forecast")
        self.assertEqual(card["winner_metrics"], {})
        self.assertIn("No forecast was reconstructed",
                      render_summary_markdown(card))


class MarketPairedTest(unittest.TestCase):
    def _benchmark(self, history, day="2026-12-07"):
        folder = history / f"kalshi_benchmark_{day}"
        write_csv(folder / "winner_benchmark.csv", [
            {"game_id": 1, "team": "COL", "quoted_midpoint": 0.63,
             "devigged_probability": 0.63, "model_probability": 0.60,
             "calibrated_probability": 0.58,
             "goal_history_probability": 0.55},
            {"game_id": 1, "team": "NYI", "quoted_midpoint": 0.37,
             "devigged_probability": 0.37, "model_probability": 0.40,
             "calibrated_probability": 0.42,
             "goal_history_probability": 0.45},
        ])
        (folder / "manifest.json").write_text(json.dumps({"date": day}))
        return folder

    def test_paired_scoring_identical_games_and_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            history, evaluate = root / "history", root / "evaluate"
            self._benchmark(history)
            write_csv(evaluate / "team_games.csv", [
                {"game_id": 1, "home": "COL", "away": "NYI",
                 "home_score": 4, "away_score": 2,
                 "original_home_probability": 0.57}])
            summary, paired = market_paired_scoring(
                "2026-12-07", evaluate, history_dir=history)
            self.assertEqual(summary["status"], "scored")
            self.assertEqual(summary["paired_games"], 1)
            self.assertEqual(summary["gate_eligible_paired_games"], 1)
            self.assertFalse(summary["excluded_from_gate"])
            self.assertEqual(summary["promotion_gate_paired_games"], 60)
            self.assertFalse(summary["gate_met"])
            for series in ("market_midpoint", "market_devigged",
                           "direct_team", "calibrated", "goal_history",
                           "player_sum", "blend_75_25", "blend_50_50"):
                self.assertEqual(summary["metrics"][series]["games"], 1)
            self.assertAlmostEqual(
                summary["metrics"]["blend_50_50"]["brier"],
                (0.5 * 0.60 + 0.5 * 0.63 - 1) ** 2)
            self.assertEqual(len(paired), 1)

    def test_excluded_reference_capture_remains_descriptive_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            history, evaluate = root / "history", root / "evaluate"
            benchmark = self._benchmark(history)
            (benchmark / "manifest.json").write_text(json.dumps({
                "excluded_from_gate": True, "capture_label": "late_partial"}))
            write_csv(evaluate / "team_games.csv", [
                {"game_id": 1, "home": "COL", "away": "NYI",
                 "home_score": 4, "away_score": 2,
                 "original_home_probability": 0.57}])
            summary, paired = market_paired_scoring(
                "2026-12-07", evaluate, history_dir=history)
            self.assertEqual(len(paired), 1)
            self.assertEqual(summary["paired_games"], 1)
            self.assertTrue(summary["excluded_from_gate"])
            self.assertEqual(summary["gate_eligible_paired_games"], 0)
            self.assertFalse(summary["gate_met"])
            # Emulate a historical card that did not yet carry the new flag.
            summary.pop("excluded_from_gate")
            summary.pop("gate_exclusion_reason")
            card = history / "postgame_2026-12-07"
            card.mkdir()
            (card / "scorecard.json").write_text(json.dumps({
                "date": "2026-12-07", "status": "scored",
                "winner_metrics": {}, "market_benchmark": summary}))
            _, board = build_scoreboard(history)
            market = board["market_benchmark"]
            self.assertEqual(market["paired_games"], 0)
            self.assertEqual(market["excluded_reference_captures"][0]["paired_games"], 1)

    def test_missing_benchmark_contributes_no_market_score(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            evaluate = root / "evaluate"
            write_csv(evaluate / "team_games.csv", [
                {"game_id": 1, "home": "COL", "away": "NYI",
                 "home_score": 4, "away_score": 2,
                 "original_home_probability": 0.57}])
            summary, paired = market_paired_scoring(
                "2026-12-07", evaluate, history_dir=root / "history")
            self.assertEqual(summary["status"], "no_benchmark")
            self.assertEqual(summary["paired_games"], 0)
            self.assertEqual(paired, [])

    def test_scoreboard_aggregates_paired_market_metrics(self):
        with tempfile.TemporaryDirectory() as tmp:
            history = Path(tmp)
            folder = history / "postgame_2026-12-07"
            folder.mkdir()
            (folder / "scorecard.json").write_text(json.dumps({
                "date": "2026-12-07", "status": "scored",
                "winner_metrics": {},
                "market_benchmark": {
                    "paired_games": 4,
                    "metrics": {"direct_team": {
                        "games": 4, "brier": 0.24, "log_loss": 0.68,
                        "favorite_accuracy": 0.5}}}}))
            _index, board = build_scoreboard(history)
            market = board["market_benchmark"]
            self.assertEqual(market["paired_games"], 4)
            self.assertEqual(market["promotion_gate_paired_games"], 60)
            self.assertAlmostEqual(
                market["metrics"]["direct_team"]["brier"], 0.24)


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


class SafeFailureSummaryTest(unittest.TestCase):
    def test_summary_names_stage_kind_location_without_leaking_log(self):
        log = (
            "Traceback (most recent call last):\n"
            '  File "/home/runner/work/Rink-Lab-2027/scripts/'
            'complete_fantasy_game_stats.py", line 17, in <module>\n'
            "    import truststore\n"
            "ModuleNotFoundError: No module named 'truststore' "
            "token=SECRET123 path=/private/thing\n")
        summary = safe_failure_summary("complete-actuals", log, 1)
        self.assertIn("complete-actuals", summary)
        self.assertIn("ModuleNotFoundError", summary)
        self.assertIn("complete_fantasy_game_stats.py:17", summary)
        self.assertIn("exit code 1", summary)
        self.assertNotIn("SECRET123", summary)
        self.assertNotIn("/private/thing", summary)
        self.assertNotIn("/home/runner", summary)

    def test_summary_without_traceback_still_diagnosable(self):
        summary = safe_failure_summary("evaluate", "boom\n", 2)
        self.assertIn("evaluate", summary)
        self.assertIn("exit code 2", summary)


class BuildScorecardContractTest(unittest.TestCase):
    """Regression for run #1: Build scorecard died instantly because
    complete_fantasy_game_stats.py imported truststore, which only
    requirements-espn.txt declared, while the postgame workflow installs
    only requirements-forecast.txt."""

    ROOT = Path(__file__).resolve().parents[1]

    def test_forecast_requirements_declare_truststore(self):
        requirements = (self.ROOT / "requirements-forecast.txt").read_text()
        self.assertRegex(requirements, r"(?m)^truststore>=")

    def test_workflow_wraps_subcommands_with_safe_summary(self):
        workflow = (self.ROOT / ".github/workflows/postgame-scoring.yml"
                    ).read_text()
        self.assertIn("pip install -r requirements-forecast.txt", workflow)
        self.assertNotIn("requirements-espn.txt", workflow)
        self.assertIn("--stage complete-actuals", workflow)
        self.assertIn("--stage evaluate", workflow)
        self.assertIn("safe-failure-summary", workflow)

    def test_complete_actuals_runs_without_truststore_installed(self):
        # Force truststore absence even where it is installed, pre-seed the
        # landing snapshot so no network is needed, and exercise the exact
        # invocation + output-line contract the workflow parses.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            blocker = root / "blocker"
            blocker.mkdir()
            (blocker / "truststore.py").write_text(
                "raise ImportError('blocked for test')\n")
            boxes, landings = root / "boxscores", root / "landings"
            boxes.mkdir()
            landings.mkdir()
            skater = {
                "playerId": 11, "name": {"default": "Home Skater"},
                "position": "C", "goals": 1, "assists": 1, "points": 2,
                "sog": 3, "hits": 2, "pim": 0, "plusMinus": 1,
                "powerPlayGoals": 1, "toi": "20:00"}
            away_skater = dict(skater, playerId=22,
                               name={"default": "Away Skater"}, goals=0,
                               assists=0, points=0, powerPlayGoals=0)
            goalie = {
                "playerId": 33, "name": {"default": "Home Goalie"},
                "starter": True, "decision": "W", "toi": "60:00",
                "shotsAgainst": 30, "saves": 28, "goalsAgainst": 2}
            away_goalie = dict(goalie, playerId=44,
                               name={"default": "Away Goalie"},
                               decision="L", shotsAgainst=31, saves=28,
                               goalsAgainst=3)
            box = {
                "id": 2026020482, "gameState": "OFF", "season": 20262027,
                "gameType": 2, "gameDate": "2026-12-07",
                "homeTeam": {"abbrev": "NYI"}, "awayTeam": {"abbrev": "COL"},
                "playerByGameStats": {
                    "homeTeam": {"forwards": [skater], "defense": [],
                                 "goalies": [goalie]},
                    "awayTeam": {"forwards": [away_skater], "defense": [],
                                 "goalies": [away_goalie]}}}
            (boxes / "boxscore_2026020482.json").write_text(json.dumps(box))
            landing = {
                "id": 2026020482, "gameState": "OFF",
                "summary": {"scoring": [{
                    "periodDescriptor": {"periodType": "REG"},
                    "goals": [{
                        "playerId": 11, "strength": "pp",
                        "assists": [{"playerId": 11}]}]}]}}
            # Home skater: 1 PP goal + 1 PP assist = 2 PPP = points.
            (landings / "landing_2026020482.json").write_text(
                json.dumps(landing))
            env = dict(os.environ, PYTHONPATH=str(blocker))
            result = subprocess.run(
                [sys.executable,
                 str(self.ROOT / "scripts/complete_fantasy_game_stats.py"),
                 "--boxscore-snapshots", str(boxes),
                 "--landing-snapshot", str(landings)],
                cwd=root, env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            output_lines = [line.split("Fantasy game output: ", 1)[1].strip()
                            for line in result.stdout.splitlines()
                            if line.startswith("Fantasy game output: ")]
            self.assertEqual(len(output_lines), 1)
            actuals = root / output_lines[0]
            self.assertTrue((actuals / "manifest.json").is_file())
            manifest = json.loads((actuals / "manifest.json").read_text())
            self.assertEqual(manifest["games"], 1)
            self.assertEqual(manifest["skater_rows"], 2)
            self.assertEqual(manifest["goalie_rows"], 2)


if __name__ == "__main__":
    unittest.main()
