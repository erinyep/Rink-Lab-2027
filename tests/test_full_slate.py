from datetime import date, datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest

from scripts.full_slate import (
    build_status,
    install_frozen_bundle,
    lineup_coverage_summary,
    parse_fantasy_coverage,
    parse_schedule,
    resolve_mode,
    scan_public_paths,
    sync_directory,
    validate_allowlisted,
)


def schedule_payload(games, day="2026-12-07"):
    return {"gameWeek": [{"date": day, "games": games}]}


def game(game_id=1, start="2026-12-07T18:00:00Z", season=20262027, game_type=2):
    return {
        "id": game_id,
        "season": season,
        "gameType": game_type,
        "startTimeUTC": start,
        "awayTeam": {"abbrev": "COL"},
        "homeTeam": {"abbrev": "NYI"},
    }


class ResolveModeTests(unittest.TestCase):
    def test_scheduled_run_preserves_fantasy_only_behaviour(self):
        mode = resolve_mode("schedule", "2026-01-01", "true", "false",
                            today=date(2026, 12, 7))
        self.assertEqual(mode, {"date": "2026-12-07", "full_slate": False,
                                "include_fantasy": True})

    def test_manual_dispatch_can_enable_full_slate_and_skip_fantasy(self):
        mode = resolve_mode("workflow_dispatch", "2026-12-08", "true", "false",
                            today=date(2026, 12, 7))
        self.assertEqual(mode, {"date": "2026-12-08", "full_slate": True,
                                "include_fantasy": False})

    def test_manual_dispatch_defaults_to_today_with_fantasy(self):
        mode = resolve_mode("workflow_dispatch", "", "", "",
                            today=date(2026, 12, 7))
        self.assertEqual(mode, {"date": "2026-12-07", "full_slate": False,
                                "include_fantasy": True})


class ScheduleTests(unittest.TestCase):
    def test_empty_slate_is_a_successful_skip_signal(self):
        result = parse_schedule(schedule_payload([]), "2026-12-07")
        self.assertTrue(result["empty"])
        self.assertEqual(result["game_count"], 0)
        self.assertIsNone(result["first_puck_drop_utc"])

    def test_games_are_filtered_sorted_and_first_puck_drop_is_eastern(self):
        payload = schedule_payload([
            game(2, "2026-12-08T00:00:00Z"),
            game(1, "2026-12-07T18:00:00Z"),
            game(3, "2026-12-07T19:00:00Z", game_type=1),
            game(4, "2026-12-07T20:00:00Z", season=20252026),
        ])
        result = parse_schedule(payload, "2026-12-07")
        self.assertEqual([g["game_id"] for g in result["games"]], [1, 2])
        self.assertEqual(result["first_puck_drop_et"], "2026-12-07T13:00:00-05:00")

    def test_malformed_schedule_fails_closed(self):
        with self.assertRaises(ValueError):
            parse_schedule({}, "2026-12-07")


class PublicationGuardTests(unittest.TestCase):
    def test_allowlist_accepts_only_publication_surfaces(self):
        self.assertTrue(validate_allowlisted([
            "docs/status.json",
            "docs/games/index.html",
            "docs/team-model/manifest.json",
            "docs/report/report.json",
            "outputs/per_game_forecast/frozen/daily_2026-12-07_20261207T140000Z/manifest.json",
        ]))
        for path in [".env", "data/raw/espn/snapshots/x.json",
                     "reports/today/x/report.json", "scripts/full_slate.py",
                     "outputs/per_game_forecast/team_context_daily_x/manifest.json"]:
            with self.assertRaises(ValueError, msg=path):
                validate_allowlisted([path])

    def test_public_scan_rejects_private_tokens_and_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "ok.csv").write_text("player_id,expected_goals\n1,0.5\n")
            self.assertTrue(scan_public_paths([root]))
            (root / "bad.csv").write_text("player_id,espn_player_id\n1,2\n")
            with self.assertRaises(ValueError):
                scan_public_paths([root])
            (root / "bad.csv").unlink()
            (root / "leak.json").write_text('{"league_id": 123}')
            with self.assertRaises(ValueError):
                scan_public_paths([root])

    def test_sync_directory_removes_stale_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, dest = Path(tmp) / "staging", Path(tmp) / "docs"
            source.mkdir(); dest.mkdir()
            (source / "index.html").write_text("new")
            (dest / "index.html").write_text("old")
            (dest / "stale.csv").write_text("stale")
            sync_directory(source, dest)
            self.assertEqual((dest / "index.html").read_text(), "new")
            self.assertFalse((dest / "stale.csv").exists())

    def test_install_frozen_never_overwrites_a_different_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "daily_2026-12-07_20261207T140000Z"
            source.mkdir()
            (source / "manifest.json").write_text("{}")
            dest_root = Path(tmp) / "frozen"
            installed = install_frozen_bundle(source, dest_root)
            self.assertEqual(install_frozen_bundle(source, dest_root), installed)
            (source / "manifest.json").write_text('{"changed": true}')
            with self.assertRaises(ValueError):
                install_frozen_bundle(source, dest_root)


class StatusTests(unittest.TestCase):
    def test_coverage_parsing(self):
        coverage = parse_fantasy_coverage(
            "Fantasy forecast coverage: skaters 11/11; goalies 2/2; "
            "NHL identity source present")
        self.assertEqual(coverage["skaters_matched"], 11)
        self.assertEqual(coverage["goalies_eligible"], 2)
        self.assertIsNone(parse_fantasy_coverage("no coverage here"))

    def test_status_reports_each_surface_independently(self):
        with tempfile.TemporaryDirectory() as tmp:
            frozen = Path(tmp) / "manifest.json"
            frozen.write_text(json.dumps({
                "released_at_utc": "2026-12-07T14:00:00+00:00",
                "games": 4, "pregame_games": 4, "late_games": [],
                "rows": {"player_projections.csv": 100},
                "availability": "disabled_public_data_only",
                "statistical_history_last_game_date": "2026-12-06",
                "moneypuck_latest_game_date": "2026-12-06",
            }))
            status = build_status(
                "2026-12-07",
                schedule={"game_count": 4, "empty": False,
                          "first_puck_drop_utc": "2026-12-07T18:00:00Z",
                          "first_puck_drop_et": "2026-12-07T13:00:00-05:00"},
                public_status="published", fantasy_status="failed",
                frozen_manifest_path=frozen,
                frozen_bundle_path="outputs/per_game_forecast/frozen/daily_x",
                generated_at=datetime(2026, 12, 7, 14, 5, tzinfo=timezone.utc),
            )
            self.assertEqual(status["surfaces"]["public"]["status"], "published")
            self.assertEqual(status["surfaces"]["public"]["issued_at_et"],
                             "2026-12-07T09:00:00-05:00")
            self.assertEqual(status["surfaces"]["fantasy"]["status"], "failed")
            self.assertEqual(status["slate"]["games"], 4)

    def test_lineup_coverage_partial_and_degraded(self):
        with tempfile.TemporaryDirectory() as tmp:
            snap = Path(tmp) / "projected_lineups_x"
            snap.mkdir()
            (snap / "manifest.json").write_text(json.dumps(
                {"retrieved_at_utc": "2026-12-08T14:40:00+00:00"}))
            (snap / "coverage.csv").write_text(
                "game_id,team,status,source_url\n"
                "1,COL,projected_lineup_available,u\n"
                "1,NYI,ambiguous_player_names_or_statuses,u\n")
            (snap / "projected_lineups.csv").write_text(
                "team,projected_status,match_status\n"
                "COL,projected_goalie,matched\n"
                "COL,listed_backup,matched\n")
            summary = lineup_coverage_summary(snap, schedule={"game_count": 1})
            self.assertEqual(summary["capture_status"], "partial_degraded")
            self.assertEqual(summary["teams_total"], 2)
            self.assertEqual(summary["teams_with_projected_lineup"], 1)
            self.assertEqual(summary["teams_with_projected_goalie"], 1)
            self.assertEqual(summary["degraded_teams"],
                             {"NYI": "ambiguous_player_names_or_statuses"})
            self.assertEqual(summary["goalie_status"], "projected_not_confirmed")
        missing = lineup_coverage_summary(None, schedule={"game_count": 4})
        self.assertEqual(missing["capture_status"], "capture_failed_or_unavailable")
        self.assertEqual(missing["teams_total"], 8)
        self.assertEqual(missing["teams_with_projected_lineup"], 0)

    def test_status_records_lineup_inputs_schema_v2(self):
        lineup = lineup_coverage_summary(None, schedule={"game_count": 2})
        status = build_status("2026-12-08", public_status="published",
                              lineup_inputs=lineup)
        self.assertEqual(status["schema_version"], 2)
        self.assertEqual(status["surfaces"]["public"]["lineup_inputs"]["teams_total"], 4)

    def test_empty_slate_status(self):
        status = build_status(
            "2026-11-26",
            schedule={"game_count": 0, "empty": True,
                      "first_puck_drop_utc": None, "first_puck_drop_et": None},
            public_status="skipped_no_games",
            fantasy_status="skipped_no_games",
            generated_at=datetime(2026, 11, 26, 14, 0, tzinfo=timezone.utc),
        )
        self.assertTrue(status["slate"]["empty"])
        self.assertEqual(status["surfaces"]["public"]["status"], "skipped_no_games")


if __name__ == "__main__":
    unittest.main()
