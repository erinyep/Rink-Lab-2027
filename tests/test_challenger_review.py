import csv
import json
from pathlib import Path
import tempfile
import unittest

from src.fantasy.challenger_review import (
    _losses, _paired_summary, build_challenger_review,
)
from scripts.postgame_scoring import build_scoreboard


def write_rows(path, rows):
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def card(root, day, scores, status="scored"):
    folder = root / ("postgame_" + day)
    folder.mkdir()
    (folder / "scorecard.json").write_text(json.dumps(
        {"date": day, "status": status, "winner_metrics": {}}))
    write_rows(folder / "winner_scores.csv", scores)
    return folder


def score(gid, model, brier=.25, log_loss=.693, correct=1):
    return dict(game_id=str(gid), model=model, brier=brier,
                log_loss=log_loss, favorite_correct=correct)


class PairedReviewTest(unittest.TestCase):
    def test_paired_math_and_reproducibility(self):
        pairs = [("2026-12-21", str(i), (.3, .8, 0), (.2, .6, 1))
                 for i in range(3)]
        result = _paired_summary(pairs)
        self.assertEqual(result, _paired_summary(list(reversed(pairs))))
        self.assertAlmostEqual(result["metrics"]["brier"]["delta"], -.1)
        for bound in result["metrics"]["brier"]["delta_ci95"]:
            self.assertAlmostEqual(bound, -.1)

    def test_singleton_and_tied_pick_are_not_fake_precision(self):
        result = _paired_summary([("2026-12-21", "1", (.25, .693, None), (.16, .51, 1))])
        self.assertIsNone(result["metrics"]["brier"]["delta_ci95"])
        self.assertEqual(result["metrics"]["favorite_correct"]["games"], 0)

    def test_pair_intersection_window_and_integration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old = card(root, "2026-12-20", [score(1, "direct_team"),
                score(1, "calibrated_team_trial", .1)])
            # Superseded actuals must not count a second time.
            vintage = old / "vintages" / "old"
            vintage.mkdir(parents=True)
            (vintage / "scorecard.json").write_text((old / "scorecard.json").read_text())
            card(root, "2026-12-21", [score(2, "direct_team"),
                score(2, "calibrated_team_trial", .2), score(3, "direct_team")])
            card(root, "2026-12-22", [score(4, "direct_team")], "pending_games")
            _, board = build_scoreboard(root)
            review = board["challenger_comparisons"]
            c = review["comparisons"]["calibrated_team_trial"]
            self.assertEqual(review["direct_games_available"], 3)
            self.assertEqual(c["historical_descriptive"]["games"], 2)
            self.assertEqual(c["prospective"]["game_ids"], ["2"])
            self.assertFalse(c["sample_gate_met"])

    def test_duplicate_games_and_changed_scores_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            f = card(root, "2026-12-21", [score(1, "direct_team"), score(1, "direct_team")])
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                build_challenger_review(root)
            write_rows(f / "winner_scores.csv", [score(1, "direct_team")])
            (f / "manifest.json").write_text(json.dumps({"files": {"winner_scores.csv": "bad"}}))
            with self.assertRaisesRegex(ValueError, "Changed"):
                build_challenger_review(root)
            (f / "manifest.json").unlink()
            card(root, "2026-12-22", [score(1, "direct_team")])
            with self.assertRaisesRegex(ValueError, "repeated"):
                build_challenger_review(root)

    def test_market_pairing_preserves_existing_trial(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            loss = _losses(.6, 1)
            f = card(root, "2026-12-16", [score(1, "direct_team", *loss)])
            row = dict(game_id="1", home_win=1, direct_team=.6,
                       market_devigged=.8, blend_75_25=.65, blend_50_50=.7)
            write_rows(f / "market_paired_scores.csv", [row])
            c = build_challenger_review(root)["comparisons"]["blend_75_25"]
            self.assertEqual(c["prospective"]["games"], 1)
            self.assertEqual(c["minimum_paired_games"], 60)
            self.assertTrue(c["point_estimate_margin_met"])
            self.assertFalse(c["sample_gate_met"])
            self.assertIn("human_review", c["promotion_status"])
            row["direct_team"] = .7
            write_rows(f / "market_paired_scores.csv", [row])
            with self.assertRaisesRegex(ValueError, "differ"):
                build_challenger_review(root)

    def test_archived_late_market_provenance_excludes_only_market_series(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            day = "2026-12-21"
            loss = _losses(.6, 1)
            f = card(root, day, [score(1, "direct_team", *loss),
                score(1, "calibrated_team_trial", *loss)])
            capture = root / ("kalshi_benchmark_" + day + "_late")
            capture.mkdir()
            (capture / "manifest.json").write_text(json.dumps({"excluded_from_gate": True}))
            (f / "scorecard.json").write_text(json.dumps({
                "date": day, "status": "scored", "winner_metrics": {},
                "market_benchmark": {"benchmark_path": "docs/history/" + capture.name}}))
            write_rows(f / "market_paired_scores.csv", [dict(
                game_id="1", home_win=1, direct_team=.6,
                market_devigged=.8, blend_75_25=.65, blend_50_50=.7)])
            review = build_challenger_review(root)
            self.assertEqual(review["comparisons"]["blend_75_25"]["prospective"]["games"], 0)
            self.assertEqual(review["comparisons"]["calibrated_team_trial"]["prospective"]["games"], 1)
            self.assertIn(day, review["excluded_market_dates"])

    def test_missing_files_and_invalid_probabilities(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            f = card(root, "2026-12-21", [score(1, "direct_team")])
            (f / "winner_scores.csv").unlink()
            self.assertEqual(build_challenger_review(root)["missing_loss_file_dates"], ["2026-12-21"])
        for p in (float("nan"), -1, 2):
            with self.assertRaises(ValueError):
                _losses(p, 1)


if __name__ == "__main__":
    unittest.main()
