"""An empty NHL slate still needs fresh ESPN facts, but not forecasts."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import pandas as pd
from scripts.build_offday_report import make_payload
from scripts.full_slate import EASTERN
from scripts.publication_watchdog import audit_publication


class OffdayReportTests(unittest.TestCase):
    def test_no_game_payload_uses_saved_matchup_and_no_forecasts(self):
        day = "2026-12-23"
        week = {"gameWeek": [
            {"date": day, "games": []},
            {"date": "2026-12-26", "games": [
                {"season": 20262027, "gameType": 2,
                 "homeTeam": {"abbrev": "CAR"}, "awayTeam": {"abbrev":"PIT"}}
            ]}]}
        rules = {"scoringSettings": {"scoringType":"H2H_CATEGORY",
                    "scoringItems":[{"statId":11, "isReverseItem":False},
                                    {"statId":29, "isReverseItem":False}],
                    "statQualificationMinimum":{"statId":0, "limitValue":3}},
                 "rosterSettings":{"lineupSlotCounts":{"5":2,"3":9}}}
        roster = pd.DataFrame([{"fantasy_team_id": 1, "fantasy_team_name":"My team",
                  "player_name":"Goalie", "espn_player_id":100, "nhl_team":"CAR",
                  "primary_position":"Goalie", "injury_status":"ACTIVE",
                  "lineup_slot":"Goalie"}])
        matches = pd.DataFrame([{"team_id": i, "team_name": name, "matchup_number":1,
                      "category": cat, "score": score}
                      for i, name, rows in [(1,"My team",[("GS",2),("SOG",25),("SV%",.9)]),
                                           (2,"Opponent",[("GS",0),("SOG",11),("SV%",0)])]
                      for cat,score in rows])
        now = datetime(2026,12,23,17,tzinfo=timezone.utc)
        out = make_payload(day, week, rules, roster, matches, 1,
                           "2026-12-23T16:00:00+00:00", now)
        self.assertEqual(out["goalie_qualification"]["recorded"], 2)
        self.assertEqual(out["matchup"][0]["status"], "pending")
        self.assertEqual(out["matchup"][1]["status"], "ahead")
        # Both teams have a recorded rate, but ESPN calls the unqualified
        # ratio category a tie. The off-day builder must preserve the verdict.
        matches.loc[(matches.team_id==2)&matches.category.eq("GS"),"score"]=1
        matches.loc[(matches.team_id==2)&matches.category.eq("SV%"),"score"]=.96
        matches["result"]=["", "WIN", "TIE", "", "LOSS", "TIE"]
        result = make_payload(day, week, rules, roster, matches, 1,
                              "2026-12-23T16:00:00+00:00", now)
        self.assertEqual(result["matchup"][0]["status"], "tied")
        self.assertEqual(result["matchup"][0]["status_source"], "espn_result")
        self.assertLess(result["matchup"][0]["advantage"], 0)
        self.assertEqual(out["streamers"], [])
        self.assertEqual(out["goalies"], [])
        self.assertEqual(out["model_policy"], "no_games_no_forecasts")
        self.assertFalse(out["roster"][0]["has_game"])
        self.assertEqual(out["schedule"][0]["opponent"], "PIT")
        json.dumps(out, allow_nan=False)
        with self.assertRaises(ValueError):
            make_payload(day, week, rules, roster, matches, 1,
                         "2026-12-22T12:00:00+00:00", now)

    def test_no_game_watchdog_calls_out_stale_fantasy_separately(self):
        today = "2026-12-23"
        now = datetime(2026, 12, 23, 12, 37, tzinfo=EASTERN)
        schedule = {"date":today,"empty":True,"game_count":0}
        result = audit_publication(None,schedule,now,
                                   fantasy_manifest={"date":"2026-12-22"})
        self.assertEqual(result["state"],"no_games_fantasy_stale")
        self.assertEqual(result["alert"],"warning")
        result = audit_publication(None,schedule,now,fantasy_manifest={"date":today})
        self.assertEqual(result["state"],"no_games")
        self.assertEqual(result["alert"],"none")


if __name__ == "__main__":
    unittest.main()
