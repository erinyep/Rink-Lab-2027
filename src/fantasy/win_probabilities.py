"""Win-probability views for the public games page (display only).

Assembles, per game, the home-win probability under each saved model:
direct-team (selected), calibrated challenger, player-sum (derived from
the frozen bundle's default-model team goal means), and market consensus
(de-vigged The Odds API consensus when captured, else de-vigged Kalshi
midpoints from the frozen benchmark). Market prices are a benchmark,
never a model input, until the 60 paired-game promotion gate is met.
Missing sources yield None per game -- the page shows "unavailable"
rather than guessing. Public data only; no ESPN/fantasy fields.
"""
import math

from src.fantasy.kalshi_benchmark import devig_pair
from src.fantasy.schedule import normalize_team
from src.fantasy.team_probability import scoring_win_probability

WIN_MODELS = ("direct_team", "calibrated", "player_sum", "market_consensus")


def _float(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) and 0 <= number <= 1 else None


def player_sum_probabilities(team_rows):
    """game_id -> home player-sum win probability from goal means.

    team_rows: frozen-bundle team projections for the default model with
    game_id, team, opponent, expected_goals. Home identity comes from the
    caller-supplied schedule mapping instead: rows carry is_home when
    available; otherwise both orientations are returned keyed by
    (game_id, team) via team_win_probabilities().
    """
    by_game = {}
    for row in team_rows:
        by_game.setdefault(row["game_id"], {})[row["team"]] = row
    result = {}
    for game_id, teams in by_game.items():
        if len(teams) != 2:
            continue
        (team_a, row_a), (team_b, row_b) = sorted(teams.items())
        try:
            p_a = scoring_win_probability(row_a["expected_goals"],
                                          row_b["expected_goals"])
        except (TypeError, ValueError):
            continue
        result[(game_id, team_a)] = p_a
        result[(game_id, team_b)] = 1.0 - p_a
    return result


def market_consensus_by_game(consensus_rows, games):
    """game_id -> de-vigged market home-win probability (Odds API).

    Exact matching only: both full team names must normalize to the
    scheduled home/away pair for that game. Unmapped events are dropped.
    games: schedule dicts with id, home, away, home_name, away_name.
    """
    by_pair = {}
    for game in games:
        by_pair[(normalize_team(game["home_name"]),
                 normalize_team(game["away_name"]))] = game["id"]
    result = {}
    for row in consensus_rows or []:
        game_id = by_pair.get((normalize_team(row.get("home_team", "")),
                               normalize_team(row.get("away_team", ""))))
        probability = _float(row.get("market_home_win_probability_devigged"))
        if game_id is not None and probability is not None:
            result[game_id] = probability
    return result


def kalshi_market_by_game(benchmark_rows, games):
    """game_id -> de-vigged Kalshi home-win probability (fallback)."""
    home_by_game = {game["id"]: game["home"] for game in games}
    by_game = {}
    for row in benchmark_rows or []:
        by_game.setdefault(row.get("game_id"), []).append(row)
    result = {}
    for game_id, rows in by_game.items():
        home = home_by_game.get(game_id) or home_by_game.get(
            _int_or_none(game_id))
        if home is None or len(rows) != 2:
            continue
        home_rows = [r for r in rows if r.get("team") == home]
        if len(home_rows) != 1:
            continue
        home_row = home_rows[0]
        away_row = next(r for r in rows if r is not home_row)
        probability = _float(home_row.get("devigged_probability"))
        if probability is None:
            probability, _ = devig_pair(home_row.get("quoted_midpoint"),
                                        away_row.get("quoted_midpoint"))
        if probability is not None:
            result[game_id if game_id in home_by_game
                   else _int_or_none(game_id)] = probability
    return result


def _int_or_none(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def assemble_win_probabilities(games, team_rows=(), direct_rows=(),
                               consensus_rows=(), benchmark_rows=()):
    """Per-game home-win probabilities for every selector model.

    games: schedule dicts (id, home, away, home_name, away_name).
    direct_rows: team_win_probabilities rows (direct + calibrated).
    Market consensus prefers The Odds API capture and falls back to the
    Kalshi benchmark; the source is recorded per game.
    """
    player_sum = player_sum_probabilities(team_rows)
    direct = {row.get("game_id"): row for row in direct_rows or []}
    direct.update({_int_or_none(row.get("game_id")): row
                   for row in direct_rows or []})
    odds_market = market_consensus_by_game(consensus_rows, games)
    kalshi_market = kalshi_market_by_game(benchmark_rows, games)
    assembled = {}
    for game in games:
        game_id, home = game["id"], game["home"]
        row = direct.get(game_id) or {}
        if game_id in odds_market:
            market, market_source = odds_market[game_id], "the_odds_api_devigged_consensus"
        elif game_id in kalshi_market:
            market, market_source = kalshi_market[game_id], "kalshi_devigged_midpoint"
        else:
            market, market_source = None, None
        assembled[game_id] = {
            "game_id": game_id,
            "home": home,
            "away": game["away"],
            "direct_team": _float(row.get("home_win_probability")),
            "calibrated": _float(row.get("calibrated_home_win_probability")),
            "player_sum": _float(player_sum.get((game_id, home))),
            "market_consensus": market,
            "market_source": market_source,
        }
    return assembled
