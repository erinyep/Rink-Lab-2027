import copy
import unittest
from unittest.mock import patch
from src.fantasy.referee_context import (
    fixture, parse_final, parse_assignment, parse_puckapi_assignment,
    valid_assignment, team_context, player_context, fit
)

def source(gid=2026020001, day="2026-10-01", state="FINAL"):
    g={"id":gid,"season":20262027,"gameType":2,"gameDate":day,
       "startTimeUTC":day+"T23:00:00Z","gameState":state,
       "homeTeam":{"abbrev":"TOR"},"awayTeam":{"abbrev":"MIN"}}
    rail={"seasonSeries":[g],"gameInfo":{"referees":[
        {"fullName":{"default":"Official A"},"sweaterNumber":1},
        {"fullName":{"default":"Official B"},"sweaterNumber":2}]},
        "teamGameStats":[{"category":"powerPlay","homeValue":"1/5","awayValue":"0/2"},
                         {"category":"pim","homeValue":4,"awayValue":10}]}
    return fixture(g),rail

class RefereeContext(unittest.TestCase):
    def test_final_and_preface(self):
        g,p=source()
        result=parse_final(p,g,"2026-10-02T04:00:00Z")
        self.assertEqual(result["home_pp_opportunities"],5)
        self.assertEqual(result["away_pim"],10)
        self.assertEqual(result["refs"],["official a","official b"])
        self.assertEqual(result["crew_status"],"realized_postgame")
        self.assertIsNone(valid_assignment(result,g,"2026-10-01T20:00:00Z"))
        with self.assertRaises(ValueError):
            parse_assignment(p,g,"2026-10-01T20:00:00Z")
    def test_wrong_fixture_missing_duplicate_crew(self):
        g,p=source()
        for change in ("identity","crew","pp"):
            q=copy.deepcopy(p)
            if change=="identity": q["seasonSeries"][0]["awayTeam"]["abbrev"]="BUF"
            elif change=="crew": q["gameInfo"]["referees"][1]=q["gameInfo"]["referees"][0]
            else: q["teamGameStats"][0]["homeValue"]="6/4"
            with self.assertRaises(ValueError):
                parse_final(q,g,"2026-10-02T04:00:00Z")
    def test_pregame_capture_and_cutoff(self):
        g,p=source(state="PRE")
        a=parse_assignment(p,g,"2026-10-01T20:00:00Z")
        self.assertEqual(valid_assignment(a,g,"2026-10-01T21:00:00Z"),a)
        self.assertIsNone(valid_assignment(a,g,"2026-10-01T19:59:59Z"))
        with self.assertRaises(ValueError):
            parse_assignment(p,g,"2026-10-01T23:00:00Z")
    def test_puckapi_fallback(self):
        g,_=source(state="PRE")
        p={"data":{"game":{"game_id":str(g["game_id"]),"season":"20262027",
            "date":g["game_date"],"home":"TOR","away":"MIN","state":"PRE"},
            "officials":[{"role":"referee","name":"Official A","sweater":1},
                         {"role":"referee","name":"Official B","sweater":2},
                         {"role":"linesman","name":"Line A","sweater":3}]}}
        a=parse_puckapi_assignment(p,g,"2026-10-01T20:00:00Z")
        self.assertEqual(a["refs"],["official a","official b"])
        p["data"]["game"]["state"]="OFF"
        with self.assertRaises(ValueError):
            parse_puckapi_assignment(p,g,"2026-10-01T20:00:00Z")
    def historical(self):
        rows=[]
        for idx in range(1,21):
            g,p=source(gid=2026020000+idx,day=f"2026-10-{idx:02}")
            if idx%2:
                p["gameInfo"]["referees"][0]={"fullName":{"default":"Official C"},"sweaterNumber":3}
                p["teamGameStats"][0].update(homeValue="0/1",awayValue="0/1")
                p["teamGameStats"][1].update(homeValue=2,awayValue=2)
            rows.append(parse_final(p,g,"2026-10-22T00:00:00Z"))
        return rows
    def test_same_fixture_model_and_neutral(self):
        history=self.historical()
        g,p=source(gid=2026020021,day="2026-10-21",state="PRE")
        a=parse_assignment(p,g,"2026-10-21T20:00:00Z")
        t=team_context(history,g,a,"2026-10-21T20:00:00Z",minimum_games=10)
        self.assertTrue(all(x["status"]=="pregame_crew_shadow" for x in t))
        self.assertTrue(all(x["ref_pp_factor"]>1 for x in t))
        self.assertTrue(all(.7<=x["ref_pim_factor"]<=1.3 for x in t))
        neutral=team_context(history,g,None,"2026-10-21T20:00:00Z",minimum_games=10)
        self.assertTrue(all(x["ref_pp_factor"]==1 for x in neutral))
        self.assertTrue(all(x["status"]=="unavailable_neutral" for x in neutral))
        # Prospective assembly before game's date excludes even prior-day future outcomes.
        prior=team_context(history,g,None,"2026-10-12T20:00:00Z",minimum_games=20)
        self.assertEqual(prior[0]["training_games"],11)
    def test_player_translation_bounds(self):
        g,p=source(gid=2026020021,day="2026-10-21",state="PRE")
        a=parse_assignment(p,g,"2026-10-21T20:00:00Z")
        t=team_context(self.historical(),g,a,"2026-10-21T20:00:00Z",minimum_games=10)[0]
        player=dict(game_id=g["game_id"],team=t["team"],player_id=8470000,
            expected_pp_minutes=2.,expected_toi_minutes_if_plays=2.1,pp_points_per_minute=.5,
            expected_penalty_minutes_if_plays=1.,expected_goals_if_plays=.5,
            expected_assists_if_plays=.3)
        out=player_context(player,t)
        self.assertLessEqual(out["referee_pp_minutes"],2.1)
        self.assertLessEqual(out["referee_pp_points"],.8)
        self.assertEqual(out["model_policy"],"shadow_only_no_selection_change")
    def test_schedule_nested_date(self):
        # NHL schedule nests game dates under gameWeek/day rather than game.
        from scripts.referee_context import schedule
        _,p=source(state="FUT")
        game=p["seasonSeries"][0]
        game.pop("gameDate")
        with patch("scripts.referee_context.fetch",return_value=(b'{}',{"gameWeek":[
            {"date":"2026-10-01","games":[game]}]})):
            rows,_=schedule("2026-10-01","2026-10-01")
        self.assertEqual(rows[0]["game_date"],"2026-10-01")
    def test_no_future_outcome_leak(self):
        history=self.historical()
        model=fit(history,"2026-10-15","pim",include_refs=True,minimum_games=5)
        altered=copy.deepcopy(history)
        altered[-1]["home_pim"]=10000
        model2=fit(altered,"2026-10-15","pim",include_refs=True,minimum_games=5)
        self.assertEqual(list(model.coefficients),list(model2.coefficients))
if __name__=="__main__":
    unittest.main()
