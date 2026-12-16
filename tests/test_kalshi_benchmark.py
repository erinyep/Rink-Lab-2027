import csv
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from scripts.capture_kalshi_benchmark import capture, choose_artifact_dir
from scripts.snapshot_kalshi_hockey import normalize_market
from src.fantasy.kalshi_benchmark import (
    PROMOTION_GATE_PAIRED_GAMES, benchmark_status, devig_pair,
    discover_benchmark, map_games, paired_probabilities,
    promotion_gate_progress, score_paired)
from src.fantasy.win_probabilities import assemble_win_probabilities

RULES = ("If the game is postponed but begins within 48 hours, the market "
         "will resolve based on the official final result.")


def game(game_id=1, home="LAK", away="NJD", date="2026-12-16",
         start="2026-12-17T00:30:00Z"):
    return {
        "game_id": game_id, "date": date, "start_time_utc": start,
        "home": home, "away": away,
        "home_win_probability": 0.60, "away_win_probability": 0.40,
        "calibrated_home_win_probability": 0.58,
        "calibrated_away_win_probability": 0.42,
        "baseline_home_win_probability": 0.55,
        "baseline_away_win_probability": 0.45,
        "issued_at_utc": "2026-12-16T15:15:00+00:00",
    }


def market(ticker, event, bid, ask, sampled="2026-12-16T15:20:00+00:00"):
    midpoint = (bid + ask) / 2
    return {
        "series": "KXNHLGAME", "ticker": ticker, "event_ticker": event,
        "title": ticker, "yes_bid": bid, "yes_ask": ask,
        "spread": ask - bid, "quoted_midpoint": midpoint,
        "two_sided_quote": True, "volume": 100.0, "open_interest": 50.0,
        "sampled_at_utc": sampled,
    }


def fixture_markets():
    # LAK->LA, NJD->NJ aliases; event in away-home order also accepted.
    return [
        market("KXNHLGAME-26DEC16NJLA-LA", "KXNHLGAME-26DEC16NJLA", 0.62, 0.64),
        market("KXNHLGAME-26DEC16NJLA-NJ", "KXNHLGAME-26DEC16NJLA", 0.36, 0.38),
    ]


def fixture_contracts(markets, rules=RULES):
    return {m["ticker"]: {"yes_sub_title": m["ticker"].rsplit("-", 1)[1],
                          "rules_primary": "primary",
                          "rules_secondary": rules,
                          "updated_time": "2026-12-16T15:00:00Z"}
            for m in markets}


class MappingTests(unittest.TestCase):
    def test_exact_alias_date_mapping_and_devig(self):
        markets = fixture_markets()
        mapped, quarantined = map_games(
            [game()], markets, fixture_contracts(markets))
        self.assertEqual(quarantined, [])
        self.assertEqual(len(mapped), 2)
        home = next(r for r in mapped if r["is_home"])
        self.assertAlmostEqual(home["quoted_midpoint"], 0.63)
        self.assertAlmostEqual(home["devigged_probability"], 0.63)
        self.assertAlmostEqual(
            sum(r["devigged_probability"] for r in mapped), 1.0)
        self.assertGreater(home["minutes_before_puck_drop"], 0)
        self.assertEqual(home["calibrated_probability"], 0.58)
        self.assertEqual(home["goal_history_probability"], 0.55)

    def test_wrong_date_is_missing_not_fuzzy_matched(self):
        markets = fixture_markets()
        mapped, quarantined = map_games(
            [game(date="2026-12-17")], markets, fixture_contracts(markets))
        self.assertEqual(mapped, [])
        self.assertEqual(quarantined[0]["reason"], "missing_market")

    def test_ambiguous_candidate_quarantined(self):
        markets = fixture_markets() + [fixture_markets()[0]]
        mapped, quarantined = map_games(
            [game()], markets, fixture_contracts(markets))
        self.assertEqual(mapped, [])
        self.assertEqual(quarantined[0]["reason"],
                         "ambiguous_or_missing_market")

    def test_live_quote_rejected(self):
        markets = [dict(m, sampled_at_utc="2026-12-17T00:30:00+00:00")
                   for m in fixture_markets()]
        mapped, quarantined = map_games(
            [game()], markets, fixture_contracts(markets))
        self.assertEqual(mapped, [])
        self.assertEqual(quarantined[0]["reason"],
                         "live_or_untimestamped_quote")

    def test_settlement_rule_change_rejected(self):
        markets = fixture_markets()
        mapped, quarantined = map_games(
            [game()], markets,
            fixture_contracts(markets, rules="Resolves on first goal."))
        self.assertEqual(mapped, [])
        self.assertEqual(quarantined[0]["reason"],
                         "settlement_rules_require_review")

    def test_one_sided_quote_quarantined(self):
        markets = fixture_markets()
        markets[0] = dict(markets[0], two_sided_quote=False)
        mapped, quarantined = map_games(
            [game()], markets, fixture_contracts(markets))
        self.assertEqual(mapped, [])
        self.assertEqual(quarantined[0]["reason"],
                         "one_sided_or_invalid_quote")

    def test_partial_slate_maps_rest_and_counts_quarantine(self):
        markets = fixture_markets()
        other = game(game_id=2, home="COL", away="NYI")
        mapped, quarantined = map_games(
            [game(), other], markets, fixture_contracts(markets))
        self.assertEqual(len(mapped), 2)
        self.assertEqual(len(quarantined), 1)
        status = benchmark_status(mapped, quarantined, 2,
                                  artifact_path="docs/history/x")
        self.assertEqual(status["status"], "partial_degraded")
        self.assertEqual(status["games_mapped"], 1)
        self.assertEqual(status["games_total"], 2)
        self.assertEqual(status["promotion_gate_paired_games"], 60)


class ScoringTests(unittest.TestCase):
    def benchmark_rows(self):
        markets = fixture_markets()
        mapped, _ = map_games([game()], markets, fixture_contracts(markets))
        return mapped

    def test_devig_arithmetic(self):
        fair_a, fair_b = devig_pair(0.63, 0.37)
        self.assertAlmostEqual(fair_a + fair_b, 1.0)
        self.assertEqual(devig_pair(0, 0.5), (None, None))
        self.assertEqual(devig_pair(None, 0.5), (None, None))

    def test_paired_series_and_blend_weights(self):
        outcomes = {"1": {"home": "LAK", "home_win": 1,
                          "player_sum_home_probability": 0.57}}
        paired = paired_probabilities(self.benchmark_rows(), outcomes)
        self.assertEqual(len(paired), 1)
        row = paired[0]
        self.assertAlmostEqual(row["market_midpoint"], 0.63)
        self.assertAlmostEqual(row["direct_team"], 0.60)
        self.assertAlmostEqual(row["blend_75_25"], 0.75 * 0.60 + 0.25 * 0.63)
        self.assertAlmostEqual(row["blend_50_50"], 0.50 * 0.60 + 0.50 * 0.63)
        metrics = score_paired(paired)
        self.assertEqual(metrics["direct_team"]["games"], 1)
        self.assertAlmostEqual(metrics["direct_team"]["brier"], 0.16)
        self.assertEqual(metrics["market_devigged"]["favorite_accuracy"], 1.0)

    def test_identical_games_only_missing_series_excludes_game(self):
        rows = self.benchmark_rows()
        for row in rows:
            row["calibrated_probability"] = None
        outcomes = {"1": {"home": "LAK", "home_win": 1,
                          "player_sum_home_probability": 0.57}}
        self.assertEqual(paired_probabilities(rows, outcomes), [])
        # Missing outcome (unsettled/void) also contributes nothing.
        self.assertEqual(paired_probabilities(self.benchmark_rows(), {}), [])

    def test_gate_is_60_paired_games(self):
        self.assertEqual(PROMOTION_GATE_PAIRED_GAMES, 60)
        self.assertFalse(promotion_gate_progress(59)["gate_met"])
        self.assertTrue(promotion_gate_progress(60)["gate_met"])

    def test_discover_benchmark_prefers_exact_then_latest_suffix(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertIsNone(discover_benchmark(root, "2026-12-16"))
            for name in ("kalshi_benchmark_2026-12-16_101500",
                         "kalshi_benchmark_2026-12-16_151500"):
                folder = root / name
                folder.mkdir()
                (folder / "winner_benchmark.csv").write_text("game_id\n")
            self.assertEqual(
                discover_benchmark(root, "2026-12-16").name,
                "kalshi_benchmark_2026-12-16_151500")
            exact = root / "kalshi_benchmark_2026-12-16"
            exact.mkdir()
            (exact / "winner_benchmark.csv").write_text("game_id\n")
            self.assertEqual(discover_benchmark(root, "2026-12-16"), exact)


class CaptureTests(unittest.TestCase):
    def write_fixture(self, root):
        probabilities = root / "team_release"
        probabilities.mkdir()
        row = game()
        with (probabilities / "team_win_probabilities.csv").open(
                "w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(row))
            writer.writeheader()
            writer.writerow(row)
        (probabilities / "manifest.json").write_text(
            json.dumps({"date": "2026-12-16"}))
        raw = root / "raw"
        raw.mkdir()
        markets = fixture_markets()
        payload = {"markets": [
            {"ticker": m["ticker"], **fixture_contracts([m])[m["ticker"]]}
            for m in markets]}
        (raw / "KXNHLGAME_0.json").write_text(json.dumps(payload))
        snapshot = root / "snapshot"
        snapshot.mkdir()
        with (snapshot / "markets.csv").open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(markets[0]))
            writer.writeheader()
            writer.writerows(markets)
        (snapshot / "manifest.json").write_text(json.dumps({
            "raw_snapshot": str(raw),
            "sources": [{"file": "KXNHLGAME_0.json",
                         "sha256": hashlib.sha256(
                             (raw / "KXNHLGAME_0.json").read_bytes()
                         ).hexdigest()}],
        }))
        return probabilities, snapshot

    def test_capture_writes_frozen_public_safe_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            probabilities, snapshot = self.write_fixture(root)
            status = capture(probabilities, root / "history",
                             snapshot_dir=snapshot)
            self.assertEqual(status["status"], "captured")
            self.assertEqual(status["games_mapped"], 1)
            artifact = root / "history" / "kalshi_benchmark_2026-12-16"
            for name in ("winner_benchmark.csv", "README.md", "index.html",
                         "manifest.json"):
                self.assertTrue((artifact / name).is_file(), name)
            manifest = json.loads((artifact / "manifest.json").read_text())
            self.assertEqual(manifest["market_status"],
                             "read_only_benchmark_not_model_input")
            self.assertIn("KXNHLGAME_0.json", manifest["raw_snapshot_sha256"])
            text = (artifact / "winner_benchmark.csv").read_text()
            self.assertNotIn("espn", text.lower())
            self.assertIn("devigged_probability", text)

    def test_capture_never_overwrites_prior_benchmark(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            probabilities, snapshot = self.write_fixture(root)
            capture(probabilities, root / "history", snapshot_dir=snapshot)
            status = capture(probabilities, root / "history",
                             snapshot_dir=snapshot)
            self.assertEqual(status["status"], "captured")
            folders = sorted(p.name for p in (root / "history").iterdir())
            self.assertEqual(len(folders), 2)
            self.assertIn("kalshi_benchmark_2026-12-16", folders)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "kalshi_benchmark_2026-12-16").mkdir()
            chosen = choose_artifact_dir(root, "2026-12-16")
            self.assertNotEqual(chosen.name, "kalshi_benchmark_2026-12-16")

    def test_capture_failure_is_degraded_not_raised(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            probabilities, _ = self.write_fixture(root)
            status = capture(probabilities, root / "history",
                             snapshot_dir=root / "missing")
            self.assertEqual(status["status"], "degraded_capture_failed")
            self.assertEqual(status["games_mapped"], 0)
            self.assertIsNone(status["artifact_path"])


class SnapshotFixtureTests(unittest.TestCase):
    def test_normalize_recorded_payload_no_network(self):
        row = normalize_market("KXNHLGAME", {
            "ticker": "KXNHLGAME-26DEC16NJLA-LA",
            "event_ticker": "KXNHLGAME-26DEC16NJLA",
            "title": "Los Angeles wins",
            "yes_bid_dollars": "0.62", "yes_ask_dollars": "0.64",
            "volume_fp": "100", "open_interest_fp": "50",
            "close_time": "2026-12-17T03:30:00Z", "status": "open",
        }, "2026-12-16T15:20:00+00:00")
        self.assertTrue(row["two_sided_quote"])
        self.assertAlmostEqual(row["quoted_midpoint"], 0.63)
        self.assertEqual(row["mapping_status"],
                         "unmapped_do_not_use_in_forecast")
        one_sided = normalize_market("KXNHLGAME", {
            "ticker": "X", "event_ticker": "E", "title": "t",
            "yes_bid_dollars": "0", "yes_ask_dollars": "0.64",
            "close_time": "2026-12-17T03:30:00Z", "status": "open",
        }, "2026-12-16T15:20:00+00:00")
        self.assertFalse(one_sided["two_sided_quote"])
        self.assertIsNone(one_sided["quoted_midpoint"])


class WinSelectorTests(unittest.TestCase):
    def test_assemble_all_models_and_market_fallbacks(self):
        games = [{"id": 1, "home": "LAK", "away": "NJD",
                  "home_name": "Los Angeles Kings",
                  "away_name": "New Jersey Devils"},
                 {"id": 2, "home": "COL", "away": "NYI",
                  "home_name": "Colorado Avalanche",
                  "away_name": "New York Islanders"}]
        team_rows = [
            {"game_id": 1, "team": "LAK", "expected_goals": 3.4},
            {"game_id": 1, "team": "NJD", "expected_goals": 2.6},
            {"game_id": 2, "team": "COL", "expected_goals": 3.0},
            {"game_id": 2, "team": "NYI", "expected_goals": 3.0},
        ]
        direct = [game(), dict(game(game_id=2, home="COL", away="NYI"),
                               home_win_probability=0.52,
                               calibrated_home_win_probability=None)]
        consensus = [{"home_team": "Los Angeles Kings",
                      "away_team": "New Jersey Devils",
                      "market_home_win_probability_devigged": 0.61}]
        assembled = assemble_win_probabilities(
            games, team_rows=team_rows, direct_rows=direct,
            consensus_rows=consensus)
        self.assertEqual(assembled[1]["direct_team"], 0.60)
        self.assertEqual(assembled[1]["calibrated"], 0.58)
        self.assertGreater(assembled[1]["player_sum"], 0.5)
        self.assertEqual(assembled[1]["market_consensus"], 0.61)
        self.assertEqual(assembled[1]["market_source"],
                         "the_odds_api_devigged_consensus")
        # Missing market/calibrated degrade to unavailable, never guessed.
        self.assertIsNone(assembled[2]["market_consensus"])
        self.assertIsNone(assembled[2]["calibrated"])
        self.assertAlmostEqual(assembled[2]["player_sum"], 0.5, places=6)

    def test_kalshi_fallback_when_no_consensus(self):
        games = [{"id": 1, "home": "LAK", "away": "NJD",
                  "home_name": "Los Angeles Kings",
                  "away_name": "New Jersey Devils"}]
        markets = fixture_markets()
        mapped, _ = map_games([game()], markets, fixture_contracts(markets))
        assembled = assemble_win_probabilities(
            games, benchmark_rows=mapped)
        self.assertAlmostEqual(assembled[1]["market_consensus"], 0.63)
        self.assertEqual(assembled[1]["market_source"],
                         "kalshi_devigged_midpoint")
        self.assertIsNone(assembled[1]["direct_team"])


if __name__ == "__main__":
    unittest.main()
