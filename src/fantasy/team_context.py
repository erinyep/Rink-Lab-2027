"""Team-context columns for streamer ranking (challenger, evidence-gated).

Root cause this addresses (2026-12-14): the streamer watchlist sorted only
by open-slot fit, expected PP points and expected assists. Team win
likelihood and expected team goals existed in the same issuance -- the
direct-team model (lagged MoneyPuck xG/xGA, home/rest) in the separate
team-context release, and player-sum team goal means inside the frozen
bundle -- but neither was joined onto streamer rows, so picks ignored
whether a player's team was expected to score or win.

Design constraints:
- Selected player forecasts are never modified. Team context only adds
  display columns plus clearly labelled challenger columns.
- The adjustment is transparent and bounded: factor = 1 + 0.6*(p - 0.5),
  clipped to [0.85, 1.15], applied to goals/assists/PP-points challenger
  columns only. Player means already carry some opponent context, so a
  larger factor would double-count; promotion beyond challenger ranking
  requires prospective scoring of the adjusted columns.
- Direct-team probabilities are preferred when a team-context release is
  available; otherwise win probability is derived from the frozen
  bundle's player-sum team goal means and labelled as that challenger.
  Kalshi/DraftKings market prices remain benchmarks, not inputs, until
  the paired-sample promotion gate in the Kalshi CI plan is met.
"""
import numpy as np
import pandas as pd

from src.fantasy.team_probability import scoring_win_probability

ADJUSTED_EVENTS = ('goals', 'assists', 'pp_points')
FACTOR_SLOPE = 0.6
FACTOR_MIN, FACTOR_MAX = 0.85, 1.15


def team_context_factor(win_probability):
    """Bounded multiplicative challenger factor from team win probability."""
    p = pd.to_numeric(win_probability, errors='coerce')
    return (1.0 + FACTOR_SLOPE * (p - 0.5)).clip(FACTOR_MIN, FACTOR_MAX)


def context_from_direct(direct):
    """Per (game_id, team) context from a direct-team release frame.

    Expects team_win_probabilities.csv columns: game_id, home, away,
    home_goal_mean, away_goal_mean, home_win_probability,
    away_win_probability (raw direct-team model; MoneyPuck-informed).
    """
    rows = []
    for r in direct.itertuples():
        rows.append(dict(game_id=int(r.game_id), team=r.home, opponent=r.away,
                         team_win_probability=float(r.home_win_probability),
                         team_expected_goals=float(r.home_goal_mean),
                         opponent_expected_goals=float(r.away_goal_mean),
                         team_context_source='direct_team_moneypuck_xg'))
        rows.append(dict(game_id=int(r.game_id), team=r.away, opponent=r.home,
                         team_win_probability=float(r.away_win_probability),
                         team_expected_goals=float(r.away_goal_mean),
                         opponent_expected_goals=float(r.home_goal_mean),
                         team_context_source='direct_team_moneypuck_xg'))
    return pd.DataFrame(rows)


def context_from_bundle(team_projections):
    """Per (game_id, team) context from frozen player-sum team means.

    Uses model='default' rows of the bundle's team_projections.csv.
    Win probability is the Poisson scoring probability of the two
    player-sum goal means -- the player-sum challenger, not the
    selected direct-team model -- and is labelled as such.
    """
    teams = team_projections[team_projections.model.eq('default')]
    if teams.duplicated(['game_id', 'team']).any():
        raise ValueError('Duplicate default team projection identity')
    means = {(int(r.game_id), r.team): float(r.expected_goals)
             for r in teams.itertuples()}
    rows = []
    for r in teams.itertuples():
        own = float(r.expected_goals)
        opp = means.get((int(r.game_id), r.opponent))
        if opp is None or not np.isfinite(own) or not np.isfinite(opp):
            continue
        rows.append(dict(game_id=int(r.game_id), team=r.team, opponent=r.opponent,
                         team_win_probability=scoring_win_probability(own, opp),
                         team_expected_goals=own,
                         opponent_expected_goals=opp,
                         team_context_source='player_sum_bundle_challenger'))
    return pd.DataFrame(rows)


def add_team_context(watch, context):
    """Join team context onto streamer rows; add bounded challenger columns.

    Rows without a context match keep NaN context and factor 1.0, so a
    missing team release degrades to the previous ranking, never blocks.
    Original expected_* columns are left untouched.
    """
    watch = watch.copy()
    if context is None or context.empty:
        for col in ('team_win_probability', 'team_expected_goals',
                    'opponent_expected_goals'):
            watch[col] = np.nan
        watch['team_context_source'] = 'unavailable'
    else:
        if context.duplicated(['game_id', 'team']).any():
            raise ValueError('Duplicate team context identity')
        watch = watch.merge(context, on=['game_id', 'team'], how='left',
                            suffixes=('', '_context'), validate='many_to_one')
        watch['team_context_source'] = watch['team_context_source'].fillna('unavailable')
    watch['team_context_factor'] = team_context_factor(
        watch['team_win_probability']).fillna(1.0)
    for event in ADJUSTED_EVENTS:
        base = f'expected_{event}_if_plays'
        if base in watch:
            watch[f'{base}_team_context_challenger'] = (
                watch[base] * watch['team_context_factor'])
    return watch
