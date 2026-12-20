# Postgame scorecard — 2026-12-19

Scored frozen pregame issue `daily_2026-12-19_20261219T182311Z` (released 2026-12-19T18:23:38.454154+00:00) against official final boxscores. Player means are conditional on playing; raw direct-team probabilities are selected, calibration/goal-history/blend remain challengers.

## Team win probabilities

| Model | Games | Brier | Log loss | Favorite acc. | Goal MAE | Pred goals | Actual goals |
|---|---:|---:|---:|---:|---:|---:|---:|
| calibrated_team_trial | 7 | 0.245 | 0.683 | 0.429 | 1.360 | 42.3 | 44 |
| coin_flip | 7 | 0.250 | 0.693 | — | — | — | 44 |
| direct_team | 7 | 0.248 | 0.688 | 0.571 | 1.360 | 42.3 | 44 |
| goal_history_baseline | 7 | 0.243 | 0.679 | 0.429 | 1.359 | 43.1 | 44 |
| original_player_sum | 7 | 0.267 | 0.728 | 0.286 | 1.349 | 45.3 | 44 |

Team-model status: recovered_from_git_history — direct/calibrated/goal-history rows may be absent.

## Market benchmark (paired, identical games only)

Kalshi benchmark `docs/history/kalshi_benchmark_2026-12-19`: 7 paired games. Blends are fixed direct-team / de-vigged-market weights; market prices are a benchmark, not a model input. Promotion gate: 60 paired games (blend Brier better than direct_team by >=0.005 with no log-loss regression).

| Series | Games | Brier | Log loss | Favorite acc. |
|---|---:|---:|---:|---:|
| market_midpoint | 7 | 0.273 | 0.740 | 0.429 |
| market_devigged | 7 | 0.272 | 0.738 | 0.429 |
| direct_team | 7 | 0.248 | 0.688 | 0.571 |
| calibrated | 7 | 0.245 | 0.683 | 0.429 |
| goal_history | 7 | 0.243 | 0.679 | 0.429 |
| player_sum | 7 | 0.267 | 0.728 | 0.286 |
| blend_75_25 | 7 | 0.253 | 0.700 | 0.429 |
| blend_50_50 | 7 | 0.259 | 0.712 | 0.429 |

## Skaters (selected vs default)

| Category | Model | Rows | MAE | Bias | Pred total | Actual total |
|---|---|---:|---:|---:|---:|---:|
| shots | calibrated_opponent_sog_trial | 252 | 0.985 | -0.167 | 367.9 | 410.0 |
| assists | default | 252 | 0.395 | 0.027 | 76.7 | 70.0 |
| goals | default | 252 | 0.276 | 0.003 | 44.9 | 44.0 |
| hits | default | 252 | 0.950 | -0.015 | 301.3 | 305.0 |
| penalty_minutes | default | 252 | 0.879 | -0.143 | 123.9 | 160.0 |
| plus_minus | default | 252 | 0.823 | 0.023 | 1.9 | -4.0 |
| points | default | 252 | 0.502 | 0.030 | 121.6 | 114.0 |
| pp_points | default | 252 | 0.164 | -0.007 | 27.1 | 29.0 |
| shots | default | 252 | 0.981 | -0.045 | 398.7 | 410.0 |
| toi_minutes | default | 252 | 2.209 | 0.263 | 4237.2 | 4170.8 |
| toi_minutes | usage_toi_only_trial | 252 | 2.091 | 0.204 | 4222.1 | 4170.8 |

## Coverage

- Actual participants: 252; modeled: 252; unmodeled: 0
- Selected player-games: 252; selected who did not play: 10; played but not selected: 10

## Goalie starters

- Provisional-share Brier: 0.386 over 14 team-games
- Projected-goalie blend challenger Brier: 0.081 over 4 team-games

Machine-readable detail: `scorecard.json` plus the CSV files from the evaluation. `manifest.json` records hashes.
