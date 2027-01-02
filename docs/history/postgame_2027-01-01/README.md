# Postgame scorecard — 2027-01-01

Scored frozen pregame issue `daily_2027-01-01_20270101T180624Z` (released 2027-01-01T18:06:39.727111+00:00) against official final boxscores. Player means are conditional on playing; raw direct-team probabilities are selected, calibration/goal-history/blend remain challengers.

## Team win probabilities

| Model | Games | Brier | Log loss | Favorite acc. | Goal MAE | Pred goals | Actual goals |
|---|---:|---:|---:|---:|---:|---:|---:|
| calibrated_team_trial | 5 | 0.221 | 0.634 | 0.600 | 0.921 | 31.0 | 25 |
| coin_flip | 5 | 0.250 | 0.693 | — | — | — | 25 |
| direct_team | 5 | 0.218 | 0.629 | 0.800 | 0.921 | 31.0 | 25 |
| goal_history_baseline | 5 | 0.251 | 0.696 | 0.400 | 1.017 | 32.0 | 25 |
| original_player_sum | 5 | 0.285 | 0.764 | 0.200 | 1.075 | 32.1 | 25 |
| walkforward_refit_challenger | 5 | 0.217 | 0.627 | 0.800 | 0.914 | 31.0 | 25 |

Team-model status: recovered_from_git_history — direct/calibrated/goal-history rows may be absent.

## Market benchmark (paired, identical games only)

Kalshi benchmark `docs/history/kalshi_benchmark_2027-01-01`: 5 paired games. Blends are fixed direct-team / de-vigged-market weights; market prices are a benchmark, not a model input. Promotion gate: 60 paired games (blend Brier better than direct_team by >=0.005 with no log-loss regression).

| Series | Games | Brier | Log loss | Favorite acc. |
|---|---:|---:|---:|---:|
| market_midpoint | 5 | 0.267 | 0.724 | 0.200 |
| market_devigged | 5 | 0.266 | 0.722 | 0.200 |
| direct_team | 5 | 0.218 | 0.629 | 0.800 |
| calibrated | 5 | 0.221 | 0.634 | 0.600 |
| goal_history | 5 | 0.251 | 0.696 | 0.400 |
| player_sum | 5 | 0.285 | 0.764 | 0.200 |
| blend_75_25 | 5 | 0.229 | 0.650 | 0.600 |
| blend_50_50 | 5 | 0.240 | 0.672 | 0.400 |

## Skaters (selected vs default)

| Category | Model | Rows | MAE | Bias | Pred total | Actual total |
|---|---|---:|---:|---:|---:|---:|
| shots | calibrated_opponent_sog_trial | 180 | 1.032 | -0.077 | 268.1 | 282.0 |
| assists | default | 180 | 0.378 | 0.070 | 53.6 | 41.0 |
| goals | default | 180 | 0.265 | 0.040 | 32.2 | 25.0 |
| hits | default | 180 | 0.767 | 0.257 | 206.3 | 160.0 |
| penalty_minutes | default | 180 | 0.552 | 0.270 | 86.6 | 38.0 |
| plus_minus | default | 180 | 0.875 | -0.025 | -6.6 | -2.0 |
| points | default | 180 | 0.518 | 0.110 | 85.8 | 66.0 |
| pp_points | default | 180 | 0.116 | 0.091 | 19.4 | 3.0 |
| shots | default | 180 | 1.058 | 0.038 | 288.9 | 282.0 |
| toi_minutes | default | 180 | 2.164 | -0.018 | 3000.1 | 3003.3 |
| toi_minutes | usage_toi_only_trial | 180 | 2.073 | -0.012 | 3001.1 | 3003.3 |

## Coverage

- Actual participants: 180; modeled: 180; unmodeled: 0
- Selected player-games: 180; selected who did not play: 7; played but not selected: 7

## Goalie starters

- Provisional-share Brier: 0.643 over 10 team-games
- Projected-goalie blend challenger Brier: 0.481 over 10 team-games

Machine-readable detail: `scorecard.json` plus the CSV files from the evaluation. `manifest.json` records hashes.
