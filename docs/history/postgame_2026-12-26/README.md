# Postgame scorecard — 2026-12-26

Scored frozen pregame issue `daily_2026-12-26_20261226T165455Z` (released 2026-12-26T16:55:44.838011+00:00) against official final boxscores. Player means are conditional on playing; raw direct-team probabilities are selected, calibration/goal-history/blend remain challengers.

## Team win probabilities

| Model | Games | Brier | Log loss | Favorite acc. | Goal MAE | Pred goals | Actual goals |
|---|---:|---:|---:|---:|---:|---:|---:|
| calibrated_team_trial | 11 | 0.242 | 0.678 | 0.455 | 1.406 | 68.5 | 65 |
| coin_flip | 11 | 0.250 | 0.693 | — | — | — | 65 |
| direct_team | 11 | 0.228 | 0.649 | 0.727 | 1.406 | 68.5 | 65 |
| goal_history_baseline | 11 | 0.243 | 0.679 | 0.455 | 1.429 | 68.2 | 65 |
| original_player_sum | 11 | 0.233 | 0.659 | 0.636 | 1.391 | 70.5 | 65 |
| walkforward_refit_challenger | 11 | 0.233 | 0.658 | 0.636 | 1.419 | 68.6 | 65 |

Team-model status: recovered_from_git_history — direct/calibrated/goal-history rows may be absent.

## Market benchmark (paired, identical games only)

Kalshi benchmark `docs/history/kalshi_benchmark_2026-12-26`: 11 paired games. Blends are fixed direct-team / de-vigged-market weights; market prices are a benchmark, not a model input. Promotion gate: 60 paired games (blend Brier better than direct_team by >=0.005 with no log-loss regression).

| Series | Games | Brier | Log loss | Favorite acc. |
|---|---:|---:|---:|---:|
| market_midpoint | 11 | 0.235 | 0.660 | 0.636 |
| market_devigged | 11 | 0.234 | 0.660 | 0.636 |
| direct_team | 11 | 0.228 | 0.649 | 0.727 |
| calibrated | 11 | 0.242 | 0.678 | 0.455 |
| goal_history | 11 | 0.243 | 0.679 | 0.455 |
| player_sum | 11 | 0.233 | 0.659 | 0.636 |
| blend_75_25 | 11 | 0.229 | 0.651 | 0.545 |
| blend_50_50 | 11 | 0.231 | 0.653 | 0.636 |

## Skaters (selected vs default)

| Category | Model | Rows | MAE | Bias | Pred total | Actual total |
|---|---|---:|---:|---:|---:|---:|
| shots | calibrated_opponent_sog_trial | 396 | 1.053 | -0.037 | 592.2 | 607.0 |
| assists | default | 396 | 0.381 | 0.025 | 118.0 | 108.0 |
| goals | default | 396 | 0.269 | 0.011 | 69.4 | 65.0 |
| hits | default | 396 | 0.847 | 0.090 | 476.5 | 441.0 |
| penalty_minutes | default | 396 | 0.980 | -0.262 | 191.1 | 295.0 |
| plus_minus | default | 396 | 0.889 | 0.009 | 0.5 | -3.0 |
| points | default | 396 | 0.491 | 0.037 | 187.5 | 173.0 |
| pp_points | default | 396 | 0.159 | 0.006 | 41.5 | 39.0 |
| shots | default | 396 | 1.060 | 0.070 | 634.7 | 607.0 |
| toi_minutes | default | 396 | 2.093 | 0.179 | 6596.0 | 6525.0 |
| toi_minutes | usage_toi_only_trial | 396 | 1.972 | 0.159 | 6588.1 | 6525.0 |

## Coverage

- Actual participants: 396; modeled: 396; unmodeled: 0
- Selected player-games: 396; selected who did not play: 18; played but not selected: 18

## Goalie starters

- Provisional-share Brier: 0.470 over 22 team-games
- Projected-goalie blend challenger: not in this frozen bundle

Machine-readable detail: `scorecard.json` plus the CSV files from the evaluation. `manifest.json` records hashes.
