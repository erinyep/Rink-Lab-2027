"""Walk-forward refit challenger for the direct team goal model.

Why the selected model is frozen through 2026-10-26: training was a manual
one-off (scripts/train_team_goal_model.py) producing a frozen release that
daily issuance loads; nothing refits coefficients. Feature inputs update
daily (lagged rates through yesterday), coefficients do not.

This module refits the SAME frozen specification on expanding history
through the issuance cutoff (yesterday), cutoff-safe, as a challenger only.
Specification selection is not repeated, avoiding selection leakage.
"""
from src.fantasy.team_goal_model import build_features, fit_poisson


def walk_forward_refit(history, config, selected_model, through):
    if selected_model not in config['feature_sets']:
        raise ValueError('Walk-forward refit needs a fitted specification')
    target = history[(history.season >= min(config['training_seasons'])) & (history.date <= through)]
    if target.empty:
        raise ValueError('No training history through cutoff')
    features = build_features(history, target, config['recent_games'], config['prior_games'])
    features = features.merge(target[['game_id', 'team', 'actual']],
                              on=['game_id', 'team'], validate='one_to_one')
    if not (features.latest_input_date < features.date).all():
        raise ValueError('Target-date leakage in walk-forward refit')
    model = fit_poisson(features, config['feature_sets'][selected_model], config['ridge_penalty'])
    model['walk_forward'] = True
    model['refit_through'] = through
    return model
