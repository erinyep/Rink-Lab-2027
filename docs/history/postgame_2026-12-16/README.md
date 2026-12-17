# Postgame scorecard — 2026-12-16

Scored frozen pregame issue `daily_2026-12-16_20261216T181606Z` (released 2026-12-16T18:16:27.383300+00:00) against official final boxscores. Player means are conditional on playing; raw direct-team probabilities are selected, calibration/goal-history/blend remain challengers.

## Team win probabilities

| Model | Games | Brier | Log loss | Favorite acc. | Goal MAE | Pred goals | Actual goals |
|---|---:|---:|---:|---:|---:|---:|---:|
| calibrated_team_trial | 4 | 0.182 | 0.551 | 0.750 | 0.611 | 24.9 | 26 |
| coin_flip | 4 | 0.250 | 0.693 | — | — | — | 26 |
| direct_team | 4 | 0.182 | 0.551 | 0.750 | 0.611 | 24.9 | 26 |
| goal_history_baseline | 4 | 0.219 | 0.630 | 0.750 | 0.729 | 25.1 | 26 |
| original_player_sum | 4 | 0.207 | 0.605 | 0.750 | 0.582 | 24.9 | 26 |

## Market benchmark (paired, identical games only)

Kalshi benchmark `docs/history/kalshi_benchmark_2026-12-16`: 4 paired games. Blends are fixed direct-team / de-vigged-market weights; market prices are a benchmark, not a model input. Promotion gate: 60 paired games (blend Brier better than direct_team by >=0.005 with no log-loss regression).

| Series | Games | Brier | Log loss | Favorite acc. |
|---|---:|---:|---:|---:|
| market_midpoint | 4 | 0.200 | 0.589 | 0.750 |
| market_devigged | 4 | 0.201 | 0.592 | 0.750 |
| direct_team | 4 | 0.182 | 0.551 | 0.750 |
| calibrated | 4 | 0.182 | 0.551 | 0.750 |
| goal_history | 4 | 0.219 | 0.630 | 0.750 |
| player_sum | 4 | 0.207 | 0.605 | 0.750 |
| blend_75_25 | 4 | 0.187 | 0.560 | 0.750 |
| blend_50_50 | 4 | 0.191 | 0.570 | 0.750 |

## Skaters (selected vs default)

| Category | Model | Rows | MAE | Bias | Pred total | Actual total |
|---|---|---:|---:|---:|---:|---:|
| shots | calibrated_opponent_sog_trial | 144 | 1.078 | -0.160 | 209.0 | 232.0 |
| assists | default | 144 | 0.407 | -0.012 | 42.3 | 44.0 |
| goals | default | 144 | 0.284 | -0.009 | 24.6 | 26.0 |
| hits | default | 144 | 0.846 | 0.187 | 183.0 | 156.0 |
| penalty_minutes | default | 144 | 0.952 | -0.222 | 66.0 | 98.0 |
| plus_minus | default | 144 | 0.708 | -0.022 | -5.2 | -2.0 |
| points | default | 144 | 0.516 | -0.021 | 66.9 | 70.0 |
| pp_points | default | 144 | 0.213 | -0.080 | 14.4 | 26.0 |
| shots | default | 144 | 1.088 | -0.049 | 224.9 | 232.0 |
| toi_minutes | default | 144 | 2.579 | 0.047 | 2387.8 | 2381.1 |
| toi_minutes | usage_toi_only_trial | 144 | 2.501 | 0.010 | 2382.5 | 2381.1 |

## Coverage

- Actual participants: 144; modeled: 144; unmodeled: 0
- Selected player-games: 144; selected who did not play: 10; played but not selected: 10

## Goalie starters

- Provisional-share Brier: 0.591 over 8 team-games
- Projected-goalie blend challenger Brier: 0.090 over 2 team-games

Earlier same-date issues preserved and not scored here: daily_2026-12-16_20261216T164405Z, daily_2026-12-16_20261216T172705Z

Machine-readable detail: `scorecard.json` plus the CSV files from the evaluation. `manifest.json` records hashes.
