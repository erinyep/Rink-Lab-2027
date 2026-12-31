# Postgame scorecard — 2026-12-30

Scored frozen pregame issue `daily_2026-12-30_20261230T183204Z` (released 2026-12-30T18:32:34.325934+00:00) against official final boxscores. Player means are conditional on playing; raw direct-team probabilities are selected, calibration/goal-history/blend remain challengers.

## Team win probabilities

| Model | Games | Brier | Log loss | Favorite acc. | Goal MAE | Pred goals | Actual goals |
|---|---:|---:|---:|---:|---:|---:|---:|
| calibrated_team_trial | 5 | 0.204 | 0.599 | 0.800 | 0.802 | 31.2 | 26 |
| coin_flip | 5 | 0.250 | 0.693 | — | — | — | 26 |
| direct_team | 5 | 0.204 | 0.599 | 1.000 | 0.802 | 31.2 | 26 |
| goal_history_baseline | 5 | 0.244 | 0.682 | 0.600 | 0.832 | 31.2 | 26 |
| original_player_sum | 5 | 0.233 | 0.657 | 0.600 | 0.939 | 31.9 | 26 |
| walkforward_refit_challenger | 5 | 0.200 | 0.591 | 1.000 | 0.793 | 31.3 | 26 |

## Market benchmark (paired, identical games only)

Kalshi benchmark `docs/history/kalshi_benchmark_2026-12-30`: 5 paired games. Blends are fixed direct-team / de-vigged-market weights; market prices are a benchmark, not a model input. Promotion gate: 60 paired games (blend Brier better than direct_team by >=0.005 with no log-loss regression).

| Series | Games | Brier | Log loss | Favorite acc. |
|---|---:|---:|---:|---:|
| market_midpoint | 5 | 0.187 | 0.566 | 1.000 |
| market_devigged | 5 | 0.186 | 0.563 | 1.000 |
| direct_team | 5 | 0.204 | 0.599 | 1.000 |
| calibrated | 5 | 0.204 | 0.599 | 0.800 |
| goal_history | 5 | 0.244 | 0.682 | 0.600 |
| player_sum | 5 | 0.233 | 0.657 | 0.600 |
| blend_75_25 | 5 | 0.199 | 0.589 | 1.000 |
| blend_50_50 | 5 | 0.194 | 0.580 | 1.000 |

## Skaters (selected vs default)

| Category | Model | Rows | MAE | Bias | Pred total | Actual total |
|---|---|---:|---:|---:|---:|---:|
| shots | calibrated_opponent_sog_trial | 179 | 1.059 | -0.158 | 262.8 | 291.0 |
| assists | default | 179 | 0.361 | 0.056 | 53.0 | 43.0 |
| goals | default | 179 | 0.262 | 0.033 | 32.0 | 26.0 |
| hits | default | 179 | 0.924 | 0.139 | 226.9 | 202.0 |
| penalty_minutes | default | 179 | 0.730 | 0.057 | 88.2 | 78.0 |
| plus_minus | default | 179 | 0.652 | -0.001 | -0.1 | 0.0 |
| points | default | 179 | 0.491 | 0.089 | 85.0 | 69.0 |
| pp_points | default | 179 | 0.138 | 0.039 | 19.0 | 12.0 |
| shots | default | 179 | 1.050 | -0.044 | 283.1 | 291.0 |
| toi_minutes | default | 179 | 2.412 | -0.052 | 2960.1 | 2969.3 |
| toi_minutes | usage_toi_only_trial | 179 | 2.231 | -0.083 | 2954.4 | 2969.3 |

## Coverage

- Actual participants: 180; modeled: 179; unmodeled: 1
- Selected player-games: 180; selected who did not play: 3; played but not selected: 3

## Goalie starters

- Provisional-share Brier: 0.426 over 10 team-games
- Projected-goalie blend challenger Brier: 0.106 over 10 team-games

Machine-readable detail: `scorecard.json` plus the CSV files from the evaluation. `manifest.json` records hashes.
