from datetime import datetime
import unittest

from scripts.full_slate import EASTERN, is_early_slate, resolve_mode
from scripts.publication_watchdog import audit_publication


def eastern(y, m, d, h, minute=15):
    return datetime(y, m, d, h, minute, tzinfo=EASTERN)


def schedule(first="2026-12-20T08:00:00-05:00", games=9, day="2026-12-20"):
    return {"date": day, "game_count": games, "empty": games == 0,
            "first_puck_drop_et": first}


def status(day="2026-12-20", public="published", fantasy="published",
           report_date=None, late=None, pregame=9):
    return {"target_date": day, "surfaces": {
        "public": {"status": public, "pregame_games": pregame,
                   "late_games": late or []},
        "fantasy": {"status": fantasy, "included": True,
                    "report_date": report_date or day}}}


class EarlySlateGuardTests(unittest.TestCase):
    def test_early_slate_publishes_pre10_from_any_cron(self):
        # Dec. 20: 08:00 ET first puck; 06:15/07:15 ET crons publish
        # even though they are not legitimate primary/backup crons.
        for hour in (6, 7, 9):
            mode = resolve_mode(
                "schedule", now=eastern(2026, 12, 20, hour),
                status=status("2026-12-19"),
                schedule_cron="15 11 * * *",
                first_puck_drop="2026-12-20T08:00:00-05:00")
            self.assertTrue(mode["proceed"], hour)
            self.assertEqual(mode["trigger"], "scheduled_early_slate")

    def test_early_slate_still_respects_6am_floor(self):
        mode = resolve_mode(
            "schedule", now=eastern(2026, 12, 20, 5, 15),
            status=status("2026-12-19"), schedule_cron="15 10 * * *",
            first_puck_drop="2026-12-20T08:00:00-05:00")
        self.assertFalse(mode["proceed"])
        self.assertEqual(mode["trigger"], "scheduled_skip_too_early_catchup")

    def test_ordinary_evening_slate_keeps_wrong_season_skip(self):
        mode = resolve_mode(
            "schedule", now=eastern(2026, 12, 21, 9),
            status=status("2026-12-20"), schedule_cron="15 14 * * *",
            first_puck_drop="2026-12-21T19:00:00-05:00")
        self.assertFalse(mode["proceed"])
        self.assertEqual(mode["trigger"], "scheduled_skip_wrong_season_cron")

    def test_afternoon_first_puck_is_not_early(self):
        # Dec. 21 14:00 ET first puck: 10:15 primary is 225 min ahead.
        self.assertFalse(is_early_slate("2026-12-21T14:00:00-05:00"))
        self.assertTrue(is_early_slate("2026-12-20T08:00:00-05:00"))
        self.assertFalse(is_early_slate(""))
        self.assertFalse(is_early_slate("garbage"))

    def test_early_slate_noops_when_already_published(self):
        mode = resolve_mode(
            "schedule", now=eastern(2026, 12, 20, 7),
            status=status("2026-12-20"), schedule_cron="15 12 * * *",
            first_puck_drop="2026-12-20T08:00:00-05:00")
        self.assertFalse(mode["proceed"])
        self.assertEqual(mode["trigger"],
                         "scheduled_catchup_noop_already_published")

    def test_delayed_cron_still_catches_up_ordinary_slate(self):
        mode = resolve_mode(
            "schedule", now=eastern(2026, 12, 21, 7, 0),
            status=status("2026-12-20"), schedule_cron="15 17 * * *",
            first_puck_drop="2026-12-21T19:00:00-05:00")
        self.assertTrue(mode["proceed"])
        self.assertEqual(mode["trigger"], "scheduled_catchup")


class WatchdogAuditTests(unittest.TestCase):
    def test_published_both_surfaces(self):
        r = audit_publication(status(), schedule(),
                              now=eastern(2026, 12, 20, 7, 30))
        self.assertEqual(r["state"], "published")
        self.assertEqual(r["alert"], "none")

    def test_no_games(self):
        r = audit_publication(status(public="skipped_no_games"),
                              schedule(games=0),
                              now=eastern(2026, 12, 20, 7, 30))
        self.assertEqual(r["state"], "no_games")

    def test_missing_warning_inside_90_minutes(self):
        r = audit_publication(status("2026-12-19"), schedule(),
                              now=eastern(2026, 12, 20, 6, 45))
        self.assertEqual(r["state"], "missing_warning")
        self.assertTrue(r["stale_status"])
        self.assertEqual(r["minutes_to_first_puck"], 75)

    def test_missing_late_after_first_puck(self):
        r = audit_publication(None, schedule(),
                              now=eastern(2026, 12, 20, 8, 30))
        self.assertEqual(r["state"], "missing_late")
        self.assertEqual(r["alert"], "error")

    def test_waiting_outside_warning_window(self):
        r = audit_publication(
            status("2026-12-20"),
            schedule("2026-12-21T19:00:00-05:00", 5, "2026-12-21"),
            now=eastern(2026, 12, 21, 9, 0))
        self.assertEqual(r["state"], "waiting")

    def test_partial_public_fantasy_stale_flagged_separately(self):
        r = audit_publication(
            status(fantasy="published", report_date="2026-12-19"),
            schedule(), now=eastern(2026, 12, 20, 7, 30))
        self.assertEqual(r["state"], "partial_public_fantasy_stale")
        self.assertFalse(r["fantasy_current"])

    def test_late_games_reported(self):
        r = audit_publication(status(late=[{"game_id": 1}], pregame=8),
                              schedule(), now=eastern(2026, 12, 20, 13, 0))
        self.assertEqual(r["state"], "late_games")

    def test_late_games_alerts_once_then_dedupes(self):
        st = status(late=[{"game_id": 1}], pregame=8)
        st["generated_at_et"] = "2026-12-20T16:37:00-05:00"
        first = audit_publication(st, schedule(),
                                  now=eastern(2026, 12, 20, 17, 37))
        self.assertEqual(first["state"], "late_games")
        self.assertEqual(first["alert"], "warning")
        later = audit_publication(st, schedule(),
                                  now=eastern(2026, 12, 20, 18, 37))
        self.assertEqual(later["state"], "late_games")
        self.assertEqual(later["alert"], "none")

    def test_postgame_stale_after_noon_when_yesterday_unindexed(self):
        index = [{"date": "2026-12-18", "status": "scored"}]
        r = audit_publication(status(), schedule(),
                              now=eastern(2026, 12, 20, 13, 0),
                              postgame_index=index)
        self.assertTrue(r["postgame_stale"])
        self.assertEqual(r["state"], "postgame_stale")
        self.assertEqual(r["alert"], "warning")
        # Before noon, and when yesterday is indexed, no alert.
        early = audit_publication(status(), schedule(),
                                  now=eastern(2026, 12, 20, 11, 0),
                                  postgame_index=index)
        self.assertFalse(early["postgame_stale"])
        done = audit_publication(
            status(), schedule(), now=eastern(2026, 12, 20, 13, 0),
            postgame_index=index + [{"date": "2026-12-19",
                                     "status": "scored"}])
        self.assertFalse(done["postgame_stale"])
        self.assertEqual(done["state"], "published")

    def test_source_failure_distinguished_from_missing(self):
        r = audit_publication(None, {"date": "2026-12-20"},
                              now=eastern(2026, 12, 20, 8, 30),
                              schedule_source_failed=True)
        self.assertEqual(r["state"], "source_failure")


if __name__ == "__main__":
    unittest.main()
