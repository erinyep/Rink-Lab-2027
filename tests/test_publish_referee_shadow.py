from datetime import datetime,timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import csv,json,unittest
from scripts.publish_referee_shadow import publish, dump,digest, canonical, SEED,SHADOW,load
from tests.test_referee_context import source

class ShadowPublisherTests(unittest.TestCase):
    def test_skip_missing_slate(self):
        with TemporaryDirectory() as temp:
            repo=Path(temp)
            dump(repo/"docs/status.json",{"target_date":"2026-12-23"})
            self.assertEqual(publish(repo,"2026-12-26")["status"],"no_current_published_slate")
            self.assertFalse((repo/SHADOW).exists())
    def seed(self,repo):
        rows=[]
        from src.fantasy.referee_context import parse_final
        for idx in range(1,21):
            g,p=source(gid=2026020000+idx,day=f"2026-10-{idx:02}")
            r=parse_final(p,g,"2026-10-22T00:00:00Z")
            r.update(source_url=f"https://api-web.nhle.com/v1/gamecenter/{r['game_id']}/right-rail",
                     source_sha256="a"*64)
            rows.append(r)
        dump(repo/SEED,dict(schema=1,rows=rows,rows_sha256=canonical(rows),
                            last_attempt_et="2026-10-23",missing_games=[]))
    def bundle(self,repo):
        day="2026-10-23";g,p=source(gid=2026020023,day=day,state="PRE")
        folder=repo/"outputs/per_game_forecast/frozen/daily_example"
        folder.mkdir(parents=True)
        records=[]
        for i,(team,opp,selected) in enumerate([("TOR","MIN","True"),("MIN","TOR","True"),("MIN","TOR","False")]):
            records.append(dict(game_id=g["game_id"],player_id=8470000+i,team=team,opponent=opp,
                model="pp_opportunity_trial",selected_for_trial=selected,issue_timing="pregame",
                start_time_utc=g["start_time_utc"],released_at_utc=day+"T17:00:00Z",
                expected_pp_minutes=1.5,pp_points_per_minute=.1,expected_toi_minutes_if_plays=10,
                expected_penalty_minutes_if_plays=.2,expected_goals_if_plays=.1,expected_assists_if_plays=.1))
        with (folder/"player_projections.csv").open("w") as stream:
            writer=csv.DictWriter(stream,fieldnames=records[0].keys());writer.writeheader();writer.writerows(records)
        dump(folder/"manifest.json",dict(date=day,released_at_utc=day+"T17:00:00Z",
             files={"player_projections.csv":digest(folder/"player_projections.csv")},
             rows={"player_projections.csv":len(records)}))
        dump(repo/"docs/status.json",dict(target_date=day,slate={"games":1},
             surfaces={"public":dict(status="published",bundle_path=str(folder.relative_to(repo)),
             bundle_manifest_sha256=digest(folder/"manifest.json"))}))
        return g,p
    def test_prospective_selected_and_immutable(self):
        with TemporaryDirectory() as temp:
            repo=Path(temp);self.seed(repo);g,p=self.bundle(repo)
            from src.fantasy.referee_context import parse_assignment
            at="2026-10-23T20:00:00Z"
            a=parse_assignment(p,g,at)
            def captures(games,pregame):
                self.assertTrue(pregame);return [a],[]
            r=publish(repo,"2026-10-23",clock=lambda:at,
                      schedule_fn=lambda *args:([g],{}),rows_capture=captures)
            self.assertEqual(r["available_team_rows"],2)
            self.assertEqual(r["player_rows"],2)
            latest=load(repo/SHADOW/"latest.json");version=repo/latest["version_path"]
            self.assertEqual(latest["manifest_sha256"],digest(version/"manifest.json"))
            self.assertEqual(r["files"]["player_context.json"],digest(version/"player_context.json"))
            self.assertEqual(len(load(version/"player_context.json")),2)
            r2=publish(repo,"2026-10-23",clock=lambda:"2026-10-23T20:01:00Z",
                      schedule_fn=lambda *args:([g],{}),rows_capture=captures)
            self.assertEqual(r2["status"],"unchanged")
            self.assertEqual(latest,load(repo/SHADOW/"latest.json"))
            self.assertEqual(publish(repo,"2026-10-23",clock=lambda:"2026-10-23T23:00:00Z")["status"],"all_games_locked")
    def test_missing_crew_neutral(self):
        with TemporaryDirectory() as temp:
            repo=Path(temp);self.seed(repo);g,p=self.bundle(repo)
            r=publish(repo,"2026-10-23",clock=lambda:"2026-10-23T20:00:00Z",
                      schedule_fn=lambda *args:([g],{}),rows_capture=lambda *args:([],[]))
            self.assertEqual(r["available_team_rows"],0)
            self.assertEqual(r["team_rows"],2)
            version=repo/load(repo/SHADOW/"latest.json")["version_path"]
            self.assertTrue(all(x["ref_pp_factor"]==1 for x in load(version/"team_context.json")))
    def test_corrupt_bundle_fails(self):
        with TemporaryDirectory() as temp:
            repo=Path(temp);self.seed(repo);self.bundle(repo)
            file=repo/"outputs/per_game_forecast/frozen/daily_example/player_projections.csv"
            file.write_text("corrupt")
            with self.assertRaises(ValueError):publish(repo,"2026-10-23")
if __name__=="__main__":unittest.main()
