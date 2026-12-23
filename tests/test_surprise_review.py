import csv
from datetime import date, timedelta
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from src.fantasy.surprise_review import (
    _loss, build_surprise_review, context_for, load_frozen_games,
    poisson_binomial_tail, pregame_shadow, read_context, walk_forward_diagnostics, context_strata,
)


def make_day(root, day="2026-12-21", gid="2026020001", p=.6, outcome=0, ending="REG"):
    root = Path(root)
    folder = root / ("postgame_" + day)
    folder.mkdir()
    home, away = (3, 2) if outcome else (2, 3)
    ah, aa = (2, 2) if ending == "SO" else (home, away)
    names = ["team_games.csv", "winner_scores.csv", "excluded_late_games.csv"]
    brier, loss = _loss(p, outcome)
    game = dict(game_id=gid, home="MIN", away="LAK", home_score=home,
                away_score=away, ending=ending, direct_home_probability=p,
                direct_home_goals=3.1, direct_away_goals=2.5,
                actual_home_goals=ah, actual_away_goals=aa)
    for name, fields, rows in (
        (names[0], list(game), [game]),
        (names[1], ["game_id", "model", "brier", "log_loss"],
         [dict(game_id=gid, model="direct_team", brier=brier, log_loss=loss)]),
        (names[2], ["game_id", "team"], []),
    ):
        with (folder / name).open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)
    (folder / "manifest.json").write_text(json.dumps({
        "date": day, "files": {n: hashlib.sha256((folder / n).read_bytes()).hexdigest()
                               for n in names}}))
    (folder / "scorecard.json").write_text(json.dumps({
        "date": day, "status": "scored", "bundle": {"released_at_utc": day+"T15:00:00Z"},
        "actuals": {"final_games": 1}, "winner_metrics": {"direct_team": {"games": 1}}}))
    return folder


class SurpriseReviewTests(unittest.TestCase):
    def test_upsets_and_so_goals(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_day(tmp, ending="SO")
            r = build_surprise_review(tmp)
            self.assertEqual(r["summary"]["observed_upsets"], 1)
            self.assertAlmostEqual(r["summary"]["expected_upsets"], .4)
            self.assertAlmostEqual(r["slates"][0]["p_at_least_observed_under_independence"], .4)
            self.assertEqual(r["games"][0]["actual_total"], 4)
            self.assertEqual(r["games"][0]["actual_home_margin"], 0)
            self.assertGreater(r["games"][0]["surprise_nats"], .9)

    def test_tie_and_missing_calendar_gap(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_day(tmp, p=.5)
            make_day(tmp, "2026-12-23", "2026020002", p=.75, outcome=1)
            r = build_surprise_review(tmp)
            self.assertEqual(r["summary"]["ties_50_50"], 1)
            self.assertEqual(r["summary"]["games"], 1)
            self.assertEqual(r["coverage_gaps"][0]["status"], "no_scorecard_schedule_unknown")

    def test_corrupted_hash_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = make_day(tmp)
            with (d / "team_games.csv").open("a") as f:
                f.write("\n")
            with self.assertRaisesRegex(ValueError, "Changed archived file"):
                load_frozen_games(tmp)

    def test_duplicate_game_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_day(tmp)
            make_day(tmp, "2026-12-22")
            with self.assertRaisesRegex(ValueError, "Duplicate or late"):
                load_frozen_games(tmp)

    def test_late_exclusion_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = make_day(tmp)
            late = d / "excluded_late_games.csv"
            late.write_text("game_id,team\n2026020001,MIN\n")
            manifest = json.loads((d / "manifest.json").read_text())
            manifest["files"][late.name] = hashlib.sha256(late.read_bytes()).hexdigest()
            (d / "manifest.json").write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, "Duplicate or late"):
                load_frozen_games(tmp)

    def test_context_cutoff_and_no_private_notes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"context.jsonl"
            early = dict(game_id="2026020001", team="MIN", event_type="rest_days",
                         status="confirmed", value=2, known_at_utc="2026-12-21T08:00:00Z",
                         retrieved_at_utc="2026-12-21T09:00:00Z",
                         source_url="https://example.org/schedule")
            late = {**early, "event_type": "confirmed_scratch",
                    "value": True, "retrieved_at_utc": "2026-12-21T16:00:00Z"}
            path.write_text(json.dumps(early)+"\n"+json.dumps(late)+"\n")
            c = context_for("2026020001", ("MIN", "LAK"), "2026-12-21",
                            "2026-12-21T15:00:00Z", read_context(path))
            self.assertEqual(c["events"], [early])
            self.assertEqual(c["rejected_after_cutoff"], 1)
            path.write_text(json.dumps({**early, "private_note": "not allowed"}))
            with self.assertRaises(ValueError):
                read_context(path)

    def test_pregame_ignores_late_and_keeps_policy(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"pregame.csv"
            rows = [
                dict(game_id="2026020001", date="2026-12-21", home="MIN", away="LAK",
                     issued_at_utc="2026-12-21T15:00:00Z", start_time_utc="2026-12-22T00:00:00Z",
                     home_win_probability=.6, home_goal_mean=3.1, away_goal_mean=2.5),
            ]
            rows += [{**rows[0], "game_id": "2026020002", "issued_at_utc": "2026-12-22T01:00:00Z"}]
            with path.open("w") as f:
                w = csv.DictWriter(f, fieldnames=rows[0])
                w.writeheader()
                w.writerows(rows)
            review = pregame_shadow(path, tmp)
            self.assertEqual(len(review["games"]), 1)
            self.assertEqual(review["games"][0]["home_probability_selected"], .6)
            self.assertIsNone(review["games"][0]["shadow_home_probability"])

    def test_date_blocked_interval_no_previous_day_leakage(self):
        rows = []
        start = date(2026, 12, 1)
        for offset in range(8):
            d = (start + timedelta(days=offset)).isoformat()
            for n in range(10):
                rows.append(dict(date=d, game_id=f"{offset}-{n}", home_probability=.7,
                                 home_win=n < 5, goal_total_error=2., goal_margin_error=-2.,
                                 predicted_total=6., actual_total=8.,
                                 predicted_home_margin=1., actual_home_margin=-1.))
        r = walk_forward_diagnostics(rows)
        self.assertGreater(r["games"], 0)
        self.assertTrue(all(date.fromisoformat(x["date"])-date.fromisoformat(x["train_through"])
                            >= timedelta(days=2) for x in r["rows"]))
        self.assertLessEqual(r["metrics"]["shadow_log_loss"], r["metrics"]["base_log_loss"])

    def test_unknown_context_never_means_no_event(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_day(tmp)
            rows, _ = load_frozen_games(tmp)
            groups = {x["feature"]: x["groups"] for x in context_strata(rows)}
            self.assertEqual(groups["rest_days_le_1"]["unknown"]["games"], 1)
            self.assertEqual(groups["rest_days_le_1"]["not_exposed"]["games"], 0)

    def test_cli_html_complete(self):
        from scripts.publish_surprise_review import render_html
        with tempfile.TemporaryDirectory() as tmp:
            make_day(tmp)
            html = render_html(build_surprise_review(tmp))
            self.assertIn("Human context", html)
            self.assertTrue(html.endswith("</body></html>"))

    def test_poisson_binomial_exact(self):
        self.assertAlmostEqual(poisson_binomial_tail([.2, .3], 1), .44)
        self.assertAlmostEqual(poisson_binomial_tail([.2, .3], 2), .06)
        self.assertAlmostEqual(poisson_binomial_tail([.2, .3], 0), 1)


if __name__ == "__main__":
    unittest.main()

