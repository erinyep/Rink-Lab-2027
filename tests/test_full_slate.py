from datetime import date, datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest

from scripts.full_slate import (
    build_status,
    EASTERN,
    install_frozen_bundle,
    lineup_coverage_summary,
    parse_fantasy_coverage,
    parse_schedule,
    resolve_mode,
    refresh_fantasy_surface,
    safe_failure_summary,
    status_published_for,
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


def eastern(year, month, day, hour, minute=15):
    return datetime(year, month, day, hour, minute, tzinfo=EASTERN)


def published_status(day="2026-12-09", public="published"):
    return {"target_date": day,
            "surfaces": {"public": {"status": public},
                         "fantasy": {"status": "published"}}}


class ResolveModeTests(unittest.TestCase):
    def test_scheduled_primary_is_full_slate_at_1015_eastern_year_round(self):
        # 15:15 UTC in EST and 14:15 UTC in EDT both land at 10:15 ET.
        for now in (eastern(2026, 12, 9, 10), eastern(2027, 6, 9, 10)):
            mode = resolve_mode("schedule", now=now)
            self.assertEqual(mode["trigger"], "scheduled_primary")
            self.assertTrue(mode["proceed"])
            self.assertTrue(mode["full_slate"])
            self.assertTrue(mode["include_fantasy"])
            self.assertEqual(mode["date"], now.date().isoformat())

    def test_scheduled_wrong_season_cron_skips_before_10_eastern(self):
        mode = resolve_mode("schedule", now=eastern(2026, 12, 9, 9))
        self.assertFalse(mode["proceed"])
        self.assertEqual(mode["trigger"], "scheduled_skip_wrong_season_cron")

    def test_delayed_legitimate_cron_catches_up_before_10_eastern(self):
        # EST: primary 15:15 UTC and hourly backups through 20:15 UTC
        # delivered late (but at/after 06:00 ET) publish Eastern today.
        for cron in ("15 15 * * *", "15 16 * * *", "15 17 * * *",
                     "15 18 * * *", "15 19 * * *", "15 20 * * *"):
            mode = resolve_mode("schedule", now=eastern(2026, 12, 14, 7, 0),
                                status=published_status("2026-12-13"),
                                schedule_cron=cron)
            self.assertTrue(mode["proceed"], cron)
            self.assertEqual(mode["trigger"], "scheduled_catchup")
            self.assertEqual(mode["date"], "2026-12-14")
            self.assertTrue(mode["full_slate"])
            self.assertTrue(mode["include_fantasy"])

    def test_wrong_season_cron_still_skips_before_10_eastern(self):
        # EST 14:15 UTC is the wrong-season cron; arriving 09:15 ET it
        # must not publish early on a normal day.
        mode = resolve_mode("schedule", now=eastern(2026, 12, 14, 9),
                            status=published_status("2026-12-13"),
                            schedule_cron="15 14 * * *")
        self.assertFalse(mode["proceed"])
        self.assertEqual(mode["trigger"], "scheduled_skip_wrong_season_cron")

    def test_afternoon_slate_publishes_from_0915_eastern(self):
        # Dec. 28, 2026: 14:00 ET first puck, ordinary guard waited
        # for 10:15 and a delayed delivery published after puck drop.
        # Noon-16:00 first puck now publishes at 09:15 ET, in both
        # EST (14:15 UTC cron) and EDT (13:15 UTC cron).
        for now, cron, puck in (
                (eastern(2026, 12, 28, 9), "15 14 * * *",
                 "2026-12-28T14:00:00-05:00"),
                (eastern(2027, 6, 28, 9), "15 13 * * *",
                 "2027-06-28T14:00:00-04:00"),
                (eastern(2026, 12, 28, 9), "15 14 * * *",
                 "2026-12-28T12:00:00-05:00"),
                (eastern(2026, 12, 28, 9), "15 14 * * *",
                 "2026-12-28T15:59:00-05:00")):
            mode = resolve_mode("schedule", now=now,
                                status=published_status("2026-12-27"),
                                schedule_cron=cron,
                                first_puck_drop=puck)
            self.assertTrue(mode["proceed"], (now, puck))
            self.assertEqual(mode["trigger"], "scheduled_afternoon_slate")

    def test_afternoon_slate_waits_before_0915_and_evening_keeps_primary(self):
        # Before 09:15 the wrong-season cron still skips for an
        # afternoon slate; a 16:00+ first puck keeps 10:15 timing;
        # unknown schedule never moves publication earlier.
        for puck in ("2026-12-28T14:00:00-05:00",
                     "2026-12-28T16:00:00-05:00",
                     "2026-12-28T19:00:00-05:00", "", "garbage"):
            mode = resolve_mode("schedule",
                                now=eastern(2026, 12, 28, 8),
                                status=published_status("2026-12-27"),
                                schedule_cron="15 13 * * *",
                                first_puck_drop=puck)
            self.assertFalse(mode["proceed"], puck)
            self.assertEqual(mode["trigger"],
                             "scheduled_skip_wrong_season_cron")
        for puck in ("2026-12-28T16:00:00-05:00",
                     "2026-12-28T19:00:00-05:00", "", "garbage"):
            mode = resolve_mode("schedule",
                                now=eastern(2026, 12, 28, 9),
                                status=published_status("2026-12-27"),
                                schedule_cron="15 14 * * *",
                                first_puck_drop=puck)
            self.assertFalse(mode["proceed"], puck)
            self.assertEqual(mode["trigger"],
                             "scheduled_skip_wrong_season_cron")

    def test_delayed_backup_cron_catches_up_at_0915_eastern(self):
        mode = resolve_mode("schedule", now=eastern(2026, 12, 14, 9),
                            status=published_status("2026-12-13"),
                            schedule_cron="15 16 * * *")
        self.assertTrue(mode["proceed"])
        self.assertEqual(mode["trigger"], "scheduled_catchup")

    def test_catchup_noops_when_today_already_published(self):
        mode = resolve_mode("schedule", now=eastern(2026, 12, 14, 1, 0),
                            status=published_status("2026-12-14"),
                            schedule_cron="15 15 * * *")
        self.assertFalse(mode["proceed"])
        self.assertEqual(mode["trigger"],
                         "scheduled_catchup_noop_already_published")

    def test_catchup_requires_a_known_legitimate_cron(self):
        # No cron context (or a malformed one) keeps the old skip, so a
        # run we cannot attribute never publishes early.
        for cron in ("", "garbage", "17 11 * * *"):
            mode = resolve_mode("schedule", now=eastern(2026, 12, 14, 1, 0),
                                status=published_status("2026-12-13"),
                                schedule_cron=cron)
            self.assertFalse(mode["proceed"], cron)
            self.assertEqual(mode["trigger"],
                             "scheduled_skip_wrong_season_cron")

    def test_edt_legitimate_crons_catch_up_before_10_eastern(self):
        # EDT: primary 14:15 UTC and hourly backups through 19:15 UTC
        # are legitimate; 20:15 UTC is not a catch-up cron in summer
        # (on time it lands 16:15 ET in the backup branch instead).
        for cron in ("15 14 * * *", "15 15 * * *", "15 16 * * *",
                     "15 17 * * *", "15 18 * * *", "15 19 * * *"):
            mode = resolve_mode("schedule", now=eastern(2027, 6, 14, 7, 0),
                                status=published_status("2027-06-13"),
                                schedule_cron=cron)
            self.assertTrue(mode["proceed"], cron)
            self.assertEqual(mode["trigger"], "scheduled_catchup")
        mode = resolve_mode("schedule", now=eastern(2027, 6, 14, 7, 0),
                            status=published_status("2027-06-13"),
                            schedule_cron="15 20 * * *")
        self.assertFalse(mode["proceed"])
        self.assertEqual(mode["trigger"], "scheduled_skip_wrong_season_cron")

    def test_offset_45_crons_catch_up_est_and_edt(self):
        # Offset backups share the legitimate UTC hours: EST
        # 15:45-17:45 UTC, EDT 14:45-17:45 UTC in the registered set.
        for now, crons, prior in (
                (eastern(2026, 12, 14, 7, 0),
                 ("45 15 * * *", "45 16 * * *", "45 17 * * *"),
                 "2026-12-13"),
                (eastern(2027, 6, 14, 7, 0),
                 ("45 14 * * *", "45 15 * * *", "45 16 * * *",
                  "45 17 * * *"),
                 "2027-06-13")):
            for cron in crons:
                mode = resolve_mode("schedule", now=now,
                                    status=published_status(prior),
                                    schedule_cron=cron)
                self.assertTrue(mode["proceed"], cron)
                self.assertEqual(mode["trigger"], "scheduled_catchup")

    def test_offset_45_wrong_season_crons_skip(self):
        # EST 13:45/14:45 UTC and EDT 13:45 UTC are outside the
        # legitimate hours, so ordinary slates still skip pre-10.
        for now, cron, prior in (
                (eastern(2026, 12, 14, 8, 45), "45 13 * * *",
                 "2026-12-13"),
                (eastern(2026, 12, 14, 9, 45), "45 14 * * *",
                 "2026-12-13"),
                (eastern(2027, 6, 14, 9, 45), "45 13 * * *",
                 "2027-06-13")):
            mode = resolve_mode("schedule", now=now,
                                status=published_status(prior),
                                schedule_cron=cron)
            self.assertFalse(mode["proceed"], cron)
            self.assertEqual(mode["trigger"],
                             "scheduled_skip_wrong_season_cron")

    def test_afternoon_slate_publishes_at_0945_offset_cron(self):
        mode = resolve_mode(
            "schedule", now=eastern(2026, 12, 28, 9, 45),
            status=published_status("2026-12-27"),
            schedule_cron="45 14 * * *",
            first_puck_drop="2026-12-28T14:00:00-05:00")
        self.assertTrue(mode["proceed"])
        self.assertEqual(mode["trigger"], "scheduled_afternoon_slate")

    def test_offset_cron_noops_when_today_already_published(self):
        for now, cron in ((eastern(2026, 12, 14, 9, 45),
                           "45 15 * * *"),
                          (eastern(2026, 12, 14, 11, 45),
                           "45 16 * * *")):
            mode = resolve_mode(
                "schedule", now=now,
                status=published_status("2026-12-14"),
                schedule_cron=cron)
            self.assertFalse(mode["proceed"], cron)
            self.assertIn("noop_already_published", mode["trigger"])

    def test_catchup_before_6_eastern_skips_too_early(self):
        # Dec. 16: catch-ups at 02:22/02:41 ET failed on incomplete
        # prior-day boxscores. Before 06:00 ET a legitimate cron skips
        # cleanly so later crons remain attempts; at 06:00 it proceeds.
        for hour in (0, 2, 5):
            mode = resolve_mode("schedule",
                                now=eastern(2026, 12, 16, hour, 41),
                                status=published_status("2026-12-15"),
                                schedule_cron="15 17 * * *")
            self.assertFalse(mode["proceed"], hour)
            self.assertEqual(mode["trigger"],
                             "scheduled_skip_too_early_catchup")
        mode = resolve_mode("schedule", now=eastern(2026, 12, 16, 6, 0),
                            status=published_status("2026-12-15"),
                            schedule_cron="15 17 * * *")
        self.assertTrue(mode["proceed"])
        self.assertEqual(mode["trigger"], "scheduled_catchup")

    def test_afternoon_backups_are_status_gated(self):
        # EST afternoon backups land 12:15-15:15 ET; EDT 13:15-16:15 ET.
        # All fall in the backup branch: publish only if unpublished.
        for now in (eastern(2026, 12, 16, 12), eastern(2026, 12, 16, 15),
                    eastern(2027, 6, 16, 13), eastern(2027, 6, 16, 16)):
            mode = resolve_mode("schedule", now=now,
                                status=published_status("2020-01-01"))
            self.assertTrue(mode["proceed"], now)
            self.assertEqual(mode["trigger"], "scheduled_backup")
            mode = resolve_mode(
                "schedule", now=now,
                status=published_status(now.date().isoformat()))
            self.assertFalse(mode["proceed"], now)
            self.assertEqual(mode["trigger"],
                             "scheduled_backup_noop_already_published")

    def test_scheduled_primary_noops_when_today_already_published(self):
        # An early manual/rescue publish must not be duplicated by an
        # on-time scheduled primary.
        mode = resolve_mode("schedule", now=eastern(2026, 12, 14, 10),
                            status=published_status("2026-12-14"),
                            schedule_cron="15 15 * * *")
        self.assertFalse(mode["proceed"])
        self.assertEqual(mode["trigger"],
                         "scheduled_primary_noop_already_published")

    def test_scheduled_backup_noops_when_today_already_published(self):
        mode = resolve_mode("schedule", now=eastern(2026, 12, 9, 11),
                            status=published_status())
        self.assertFalse(mode["proceed"])
        self.assertEqual(mode["trigger"],
                         "scheduled_backup_noop_already_published")

    def test_scheduled_backup_publishes_when_primary_missed(self):
        for status in (None, published_status("2026-12-08"),
                       published_status(public="failed")):
            mode = resolve_mode("schedule", now=eastern(2026, 12, 9, 11),
                                status=status)
            self.assertTrue(mode["proceed"], status)
            self.assertEqual(mode["trigger"], "scheduled_backup")

    def test_scheduled_empty_slate_status_also_suppresses_backup(self):
        mode = resolve_mode(
            "schedule", now=eastern(2026, 12, 9, 12),
            status=published_status(public="skipped_no_games"))
        self.assertFalse(mode["proceed"])

    def test_stale_fantasy_only_guard_preserves_public_release(self):
        for public in ("published", "skipped_no_games"):
            status = published_status(public=public)
            mode = resolve_mode("schedule", now=eastern(2026, 12, 9, 12),
                                status=status, fantasy_report={"date": "2026-12-08"})
            self.assertTrue(mode["proceed"])
            self.assertFalse(mode["full_slate"])
            self.assertTrue(mode["include_fantasy"])
            fresh = resolve_mode("schedule", now=eastern(2026, 12, 9, 12),
                                 status=status, fantasy_report={"date": "2026-12-09"})
            self.assertFalse(fresh["proceed"])
            refreshed = refresh_fantasy_surface(status, {"date": "2026-12-09"},
                                                "2026-12-09")
            self.assertEqual(refreshed["surfaces"]["public"], status["surfaces"]["public"])
            self.assertEqual(refreshed["surfaces"]["fantasy"]["report_date"], "2026-12-09")
        self.assertIsNone(refresh_fantasy_surface(published_status(), {"date":"2026-12-10"}, "2026-12-10"))

    def test_status_published_for_requires_matching_date_and_surface(self):
        self.assertTrue(status_published_for(published_status(), "2026-12-09"))
        self.assertFalse(status_published_for(published_status(), "2026-12-10"))
        self.assertFalse(status_published_for(None, "2026-12-09"))
        self.assertFalse(status_published_for({}, "2026-12-09"))

    def test_manual_dispatch_can_enable_full_slate_and_skip_fantasy(self):
        mode = resolve_mode("workflow_dispatch", "2026-12-08", "true", "false",
                            today=date(2026, 12, 7))
        self.assertEqual(mode, {"date": "2026-12-08", "full_slate": True,
                                "include_fantasy": False, "proceed": True,
                                "trigger": "manual_dispatch"})

    def test_manual_dispatch_defaults_to_today_with_fantasy(self):
        mode = resolve_mode("workflow_dispatch", "", "", "",
                            today=date(2026, 12, 7))
        self.assertEqual(mode, {"date": "2026-12-07", "full_slate": False,
                                "include_fantasy": True, "proceed": True,
                                "trigger": "manual_dispatch"})

    def test_unsupported_event_fails_closed(self):
        mode = resolve_mode("push", today=date(2026, 12, 7))
        self.assertFalse(mode["proceed"])

    def test_workflow_registers_phase2_crons_and_no_push_trigger(self):
        workflow = (Path(__file__).resolve().parents[1] /
                    ".github/workflows/refresh-fantasy-report.yml").read_text()
        for cron in ("15 14 * * *", "15 15 * * *", "15 16 * * *",
                     "15 17 * * *", "15 18 * * *", "15 19 * * *",
                     "15 20 * * *"):
            self.assertIn(f"cron: '{cron}'", workflow)
        self.assertNotIn("17 11 * * *", workflow)
        self.assertNotIn("\n  push:", workflow)
        self.assertIn("--status-json docs/status.json", workflow)
        # Guard catch-up: the triggering cron must reach resolve-mode.
        self.assertIn("SCHEDULE_CRON: ${{ github.event.schedule }}",
                      workflow)
        self.assertIn('--schedule-cron "$SCHEDULE_CRON"', workflow)
        # Kalshi benchmark capture is degraded-safe and feeds status.json;
        # this contract fails until the workflow file is applied via the
        # GitHub web editor (App lacks Workflows permission).
        self.assertIn("capture_kalshi_benchmark.py", workflow)
        self.assertIn("--market-benchmark-json", workflow)
        self.assertIn("tests.test_kalshi_benchmark", workflow)
        self.assertIn("--team-model-dir", workflow)
        self.assertIn("--market-odds-csv", workflow)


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
        with self.assertRaises(ValueError):
            parse_schedule({"gameWeek": []}, "2026-12-07")


class PublicationGuardTests(unittest.TestCase):
    def test_allowlist_accepts_only_publication_surfaces(self):
        self.assertTrue(validate_allowlisted([
            "docs/status.json",
            "docs/games/index.html",
            "docs/team-model/manifest.json",
            "docs/report/report.json",
            "outputs/per_game_forecast/frozen/daily_2026-12-07_20261207T140000Z/manifest.json",
            "docs/history/kalshi_benchmark_2026-12-07/winner_benchmark.csv",
            "docs/history/kalshi_benchmark_2026-12-07_151500/manifest.json",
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

    def test_lineup_coverage_surfaces_safe_capture_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            snap = Path(tmp) / "projected_lineups_x"
            snap.mkdir()
            (snap / "manifest.json").write_text(json.dumps({
                "retrieved_at_utc": "2026-12-26T16:53:00+00:00",
                "capture_failure": {"exception_class": "KeyError",
                                    "location": "snapshot_nhl_lineups.py:493",
                                    "message": "must not surface"}}))
            (snap / "coverage.csv").write_text("game_id,team,status,detail,source_url\n")
            (snap / "projected_lineups.csv").write_text("team,projected_status,match_status\n")
            summary = lineup_coverage_summary(snap, schedule={"game_count": 11})
            self.assertEqual(summary["capture_failure"],
                             {"exception_class": "KeyError",
                              "location": "snapshot_nhl_lineups.py:493"})
            self.assertEqual(summary["capture_status"],
                             "capture_failed_or_unavailable")

    def test_status_records_lineup_inputs_schema_v2(self):
        lineup = lineup_coverage_summary(None, schedule={"game_count": 2})
        status = build_status("2026-12-08", public_status="published",
                              lineup_inputs=lineup)
        self.assertEqual(status["schema_version"], 2)
        self.assertEqual(status["mode"], "full_slate_manual_dispatch")
        scheduled = build_status("2026-12-09", public_status="published",
                                 mode="full_slate_scheduled_primary")
        self.assertEqual(scheduled["mode"], "full_slate_scheduled_primary")
        self.assertEqual(status["surfaces"]["public"]["lineup_inputs"]["teams_total"], 4)

    def test_status_records_market_benchmark_degraded(self):
        benchmark = {"status": "partial_degraded", "games_mapped": 3,
                     "games_total": 4,
                     "artifact_path":
                         "docs/history/kalshi_benchmark_2026-12-07",
                     "median_spread": 0.02,
                     "sampled_at_utc": "2026-12-07T15:20:00+00:00"}
        status = build_status("2026-12-07", public_status="published",
                              market_benchmark=benchmark)
        recorded = status["surfaces"]["public"]["market_benchmark"]
        self.assertEqual(recorded["status"], "partial_degraded")
        self.assertEqual(recorded["games_mapped"], 3)
        # Absent capture is explicit, never silent.
        missing = build_status("2026-12-07", public_status="published")
        self.assertEqual(
            missing["surfaces"]["public"]["market_benchmark"]["status"],
            "not_captured")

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


class SafeFailureSummaryTests(unittest.TestCase):
    def test_summary_names_stage_kind_location_without_leaking_log(self):
        log = (
            "Traceback (most recent call last):\n"
            '  File "/home/runner/work/Rink-Lab-2027/scripts/'
            'finalize_daily_bundle.py", line 88, in <module>\n'
            "ValueError: stale data espn_s2=SECRET123 "
            "https://example.invalid/private\n")
        summary = safe_failure_summary("public-issue", log, 1)
        self.assertEqual(
            summary,
            "::error::Full-slate public-issue failed "
            "(ValueError at finalize_daily_bundle.py:88; exit code 1); "
            "detailed log suppressed.")
        self.assertNotIn("SECRET123", summary)
        self.assertNotIn("/home/runner", summary)

    def test_subprocess_wrapper_unwraps_to_inner_exception(self):
        # run_daily_forecasts.py check=True shape (runs #44/#69): the
        # inner traceback precedes the CalledProcessError wrapper, whose
        # message embeds the full command line.
        log = (
            "Traceback (most recent call last):\n"
            '  File "/home/runner/work/scripts/finalize_daily_bundle.py",'
            " line 88, in main\n"
            "ValueError: freshness guard tripped\n"
            "Traceback (most recent call last):\n"
            '  File "/home/runner/work/scripts/run_daily_forecasts.py",'
            " line 20, in run\n"
            "subprocess.CalledProcessError: Command "
            "'[python, finalize, --token SECRET123]' returned non-zero "
            "exit status 1.\n")
        summary = safe_failure_summary("public-issue", log, 1)
        self.assertIn("ValueError at finalize_daily_bundle.py:88", summary)
        self.assertNotIn("CalledProcessError", summary)
        self.assertNotIn("SECRET123", summary)

    def test_forecast_subprocess_marker_names_script_and_kind(self):
        # issue_daily_forecasts.py captures child output; only its
        # marker plus the wrapper traceback reach the stage log.
        log = (
            "Forecast subprocess failed: acquire_game_toi.py "
            "(exit code 1; UnknownError)\n"
            "Traceback (most recent call last):\n"
            '  File "/home/runner/work/scripts/issue_daily_forecasts.py",'
            " line 27, in run\n"
            "subprocess.CalledProcessError: Command '[...]' returned "
            "non-zero exit status 1.\n")
        summary = safe_failure_summary("fantasy-issue", log, 1)
        self.assertIn("UnknownError in acquire_game_toi.py", summary)
        self.assertNotIn("issue_daily_forecasts.py:27", summary)

    def test_summary_without_traceback_still_diagnosable(self):
        summary = safe_failure_summary("public-stage", "boom SECRET123\n", 2)
        self.assertIn("public-stage", summary)
        self.assertIn("UnknownError at unknown source line", summary)
        self.assertIn("exit code 2", summary)
        self.assertNotIn("SECRET123", summary)

    def test_log_cannot_inject_a_second_annotation(self):
        log = ("::error::fake annotation SECRET123\n"
               "ValueError: x\n::warning::also fake\n")
        summary = safe_failure_summary("public-issue\n::error::spoof",
                                       log, 1)
        self.assertEqual(summary.count("\n"), 0)
        self.assertTrue(summary.startswith("::error::Full-slate "))
        self.assertNotIn("fake", summary)
        self.assertNotIn("SECRET123", summary)

    def test_fantasy_coverage_counts_are_preserved(self):
        log = ("Fantasy forecast coverage: skaters 12/13; goalies 3/4; "
               "NHL identity source present\n"
               "Traceback (most recent call last):\n"
               '  File "/private/build_today_report.py", line 10, in main\n'
               "KeyError: 'SECRET123'\n")
        summary = safe_failure_summary("fantasy-build", log, 1)
        self.assertTrue(summary.startswith(
            "Fantasy forecast coverage: skaters 12/13; goalies 3/4; "
            "NHL identity source present\n::error::"))
        self.assertIn("KeyError at build_today_report.py:10", summary)
        self.assertNotIn("SECRET123", summary)
        self.assertNotIn("/private", summary)

    def test_cli_missing_log_still_summarizes_and_exits_zero(self):
        import contextlib
        import io
        from scripts.full_slate import main
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            with contextlib.redirect_stdout(out):
                rc = main(["safe-failure-summary", "--stage", "espn-rules",
                           "--log", str(Path(tmp) / "missing.log"),
                           "--exit-code", "3"])
        self.assertEqual(rc, 0)
        self.assertIn("espn-rules", out.getvalue())
        self.assertIn("exit code 3", out.getvalue())


if __name__ == "__main__":
    unittest.main()
