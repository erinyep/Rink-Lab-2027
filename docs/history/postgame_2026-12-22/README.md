# Postgame scorecard — 2026-12-22

Scored frozen pregame issue `daily_2026-12-22_20261222T143930Z` (released 2026-12-22T14:40:03.496079+00:00) against official final boxscores. Player means are conditional on playing; raw direct-team probabilities are selected, calibration/goal-history/blend remain challengers.

## Team win probabilities

| Model | Games | Brier | Log loss | Favorite acc. | Goal MAE | Pred goals | Actual goals |
|---|---:|---:|---:|---:|---:|---:|---:|
| calibrated_team_trial | 11 | 0.266 | 0.725 | 0.455 | 1.371 | 67.8 | 71 |
| coin_flip | 11 | 0.250 | 0.693 | — | — | — | 71 |
| direct_team | 11 | 0.264 | 0.721 | 0.455 | 1.371 | 67.8 | 71 |
| goal_history_baseline | 11 | 0.260 | 0.714 | 0.364 | 1.382 | 68.1 | 71 |
| original_player_sum | 11 | 0.276 | 0.745 | 0.364 | 1.496 | 69.9 | 71 |
| walkforward_refit_challenger | 11 | 0.264 | 0.722 | 0.455 | 1.369 | 67.8 | 71 |

## Market benchmark (paired, identical games only)

Kalshi benchmark `docs/history/kalshi_benchmark_2026-12-22`: 11 paired games. Blends are fixed direct-team / de-vigged-market weights; market prices are a benchmark, not a model input. Promotion gate: 60 paired games (blend Brier better than direct_team by >=0.005 with no log-loss regression).

| Series | Games | Brier | Log loss | Favorite acc. |
|---|---:|---:|---:|---:|
| market_midpoint | 11 | 0.289 | 0.773 | 0.364 |
| market_devigged | 11 | 0.289 | 0.774 | 0.364 |
| direct_team | 11 | 0.264 | 0.721 | 0.455 |
| calibrated | 11 | 0.266 | 0.725 | 0.455 |
| goal_history | 11 | 0.260 | 0.714 | 0.364 |
| player_sum | 11 | 0.276 | 0.745 | 0.364 |
| blend_75_25 | 11 | 0.270 | 0.733 | 0.455 |
| blend_50_50 | 11 | 0.276 | 0.746 | 0.455 |

## Skaters (selected vs default)

| Category | Model | Rows | MAE | Bias | Pred total | Actual total |
|---|---|---:|---:|---:|---:|---:|
| shots | calibrated_opponent_sog_trial | 396 | 0.984 | -0.054 | 577.5 | 599.0 |
| assists | default | 396 | 0.400 | 0.001 | 116.3 | 116.0 |
| goals | default | 396 | 0.270 | -0.006 | 68.7 | 71.0 |
| hits | default | 396 | 0.854 | 0.071 | 460.9 | 433.0 |
| penalty_minutes | default | 396 | 0.677 | 0.064 | 183.5 | 158.0 |
| plus_minus | default | 396 | 0.867 | 0.002 | -1.0 | -2.0 |
| points | default | 396 | 0.536 | -0.005 | 185.0 | 187.0 |
| pp_points | default | 396 | 0.172 | -0.009 | 39.4 | 43.0 |
| shots | default | 396 | 0.994 | 0.055 | 620.8 | 599.0 |
| toi_minutes | default | 396 | 2.213 | -0.058 | 6561.2 | 6583.9 |
| toi_minutes | usage_toi_only_trial | 396 | 2.126 | -0.080 | 6552.2 | 6583.9 |

## Coverage

- Actual participants: 396; modeled: 396; unmodeled: 0
- Selected player-games: 396; selected who did not play: 18; played but not selected: 18

## Goalie starters

- Provisional-share Brier: 0.489 over 22 team-games
- Projected-goalie blend challenger: not in this frozen bundle

Machine-readable detail: `scorecard.json` plus the CSV files from the evaluation. `manifest.json` records hashes.
