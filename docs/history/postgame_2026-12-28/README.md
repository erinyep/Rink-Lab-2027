# Postgame scorecard — 2026-12-28

Scored frozen pregame issue `daily_2026-12-28_20261228T213451Z` (released 2026-12-28T21:35:06.228969+00:00) against official final boxscores. Player means are conditional on playing; raw direct-team probabilities are selected, calibration/goal-history/blend remain challengers.

## Team win probabilities

| Model | Games | Brier | Log loss | Favorite acc. | Goal MAE | Pred goals | Actual goals |
|---|---:|---:|---:|---:|---:|---:|---:|
| calibrated_team_trial | 6 | 0.215 | 0.622 | 0.667 | 1.388 | 37.2 | 37 |
| coin_flip | 6 | 0.250 | 0.693 | — | — | — | 37 |
| direct_team | 6 | 0.219 | 0.629 | 0.667 | 1.388 | 37.2 | 37 |
| goal_history_baseline | 6 | 0.235 | 0.663 | 0.500 | 1.454 | 37.2 | 37 |
| original_player_sum | 6 | 0.195 | 0.581 | 0.833 | 1.395 | 38.8 | 37 |
| walkforward_refit_challenger | 6 | 0.217 | 0.625 | 0.667 | 1.384 | 37.2 | 37 |

Team-model status: recovered_from_git_history — direct/calibrated/goal-history rows may be absent.

## Market benchmark (paired, identical games only)

Kalshi benchmark `docs/history/kalshi_benchmark_2026-12-28`: 6 paired games. Blends are fixed direct-team / de-vigged-market weights; market prices are a benchmark, not a model input. Promotion gate: 60 paired games (blend Brier better than direct_team by >=0.005 with no log-loss regression).

| Series | Games | Brier | Log loss | Favorite acc. |
|---|---:|---:|---:|---:|
| market_midpoint | 6 | 0.186 | 0.561 | 0.667 |
| market_devigged | 6 | 0.186 | 0.559 | 0.667 |
| direct_team | 6 | 0.219 | 0.629 | 0.667 |
| calibrated | 6 | 0.215 | 0.622 | 0.667 |
| goal_history | 6 | 0.235 | 0.663 | 0.500 |
| player_sum | 6 | 0.195 | 0.581 | 0.833 |
| blend_75_25 | 6 | 0.210 | 0.611 | 0.667 |
| blend_50_50 | 6 | 0.201 | 0.593 | 0.667 |

## Skaters (selected vs default)

| Category | Model | Rows | MAE | Bias | Pred total | Actual total |
|---|---|---:|---:|---:|---:|---:|
| shots | calibrated_opponent_sog_trial | 215 | 0.954 | -0.014 | 320.9 | 324.0 |
| assists | default | 215 | 0.383 | 0.009 | 64.0 | 62.0 |
| goals | default | 215 | 0.267 | 0.004 | 37.8 | 37.0 |
| hits | default | 215 | 0.889 | 0.265 | 275.0 | 218.0 |
| penalty_minutes | default | 215 | 0.916 | -0.162 | 110.2 | 145.0 |
| plus_minus | default | 215 | 0.976 | 0.033 | 2.1 | -5.0 |
| points | default | 215 | 0.467 | 0.013 | 101.8 | 99.0 |
| pp_points | default | 215 | 0.140 | 0.009 | 22.9 | 21.0 |
| shots | default | 215 | 0.972 | 0.100 | 345.4 | 324.0 |
| toi_minutes | default | 215 | 2.437 | 0.188 | 3576.2 | 3535.8 |
| toi_minutes | usage_toi_only_trial | 215 | 2.329 | 0.160 | 3570.3 | 3535.8 |

## Coverage

- Actual participants: 216; modeled: 215; unmodeled: 1
- Selected player-games: 216; selected who did not play: 8; played but not selected: 8

## Goalie starters

- Provisional-share Brier: 0.626 over 12 team-games
- Projected-goalie blend challenger Brier: 0.260 over 12 team-games

Machine-readable detail: `scorecard.json` plus the CSV files from the evaluation. `manifest.json` records hashes.
