# Postgame scorecard — 2026-12-27

Scored frozen pregame issue `daily_2026-12-27_20261227T191119Z` (released 2026-12-27T19:11:33.105439+00:00) against official final boxscores. Player means are conditional on playing; raw direct-team probabilities are selected, calibration/goal-history/blend remain challengers.

## Team win probabilities

| Model | Games | Brier | Log loss | Favorite acc. | Goal MAE | Pred goals | Actual goals |
|---|---:|---:|---:|---:|---:|---:|---:|
| calibrated_team_trial | 7 | 0.346 | 0.892 | 0.143 | 1.122 | 42.6 | 37 |
| coin_flip | 7 | 0.250 | 0.693 | — | — | — | 37 |
| direct_team | 7 | 0.333 | 0.862 | 0.143 | 1.122 | 42.6 | 37 |
| goal_history_baseline | 7 | 0.303 | 0.800 | 0.143 | 1.064 | 43.3 | 37 |
| original_player_sum | 7 | 0.263 | 0.720 | 0.429 | 1.101 | 45.4 | 37 |
| walkforward_refit_challenger | 7 | 0.337 | 0.872 | 0.143 | 1.131 | 42.6 | 37 |

Team-model status: recovered_from_git_history — direct/calibrated/goal-history rows may be absent.

## Market benchmark (paired, identical games only)

Kalshi benchmark `docs/history/kalshi_benchmark_2026-12-27`: 7 paired games. Blends are fixed direct-team / de-vigged-market weights; market prices are a benchmark, not a model input. Promotion gate: 60 paired games (blend Brier better than direct_team by >=0.005 with no log-loss regression).

| Series | Games | Brier | Log loss | Favorite acc. |
|---|---:|---:|---:|---:|
| market_midpoint | 7 | 0.325 | 0.847 | 0.143 |
| market_devigged | 7 | 0.323 | 0.843 | 0.143 |
| direct_team | 7 | 0.333 | 0.862 | 0.143 |
| calibrated | 7 | 0.346 | 0.892 | 0.143 |
| goal_history | 7 | 0.303 | 0.800 | 0.143 |
| player_sum | 7 | 0.263 | 0.720 | 0.429 |
| blend_75_25 | 7 | 0.330 | 0.857 | 0.143 |
| blend_50_50 | 7 | 0.328 | 0.852 | 0.143 |

## Skaters (selected vs default)

| Category | Model | Rows | MAE | Bias | Pred total | Actual total |
|---|---|---:|---:|---:|---:|---:|
| shots | calibrated_opponent_sog_trial | 251 | 0.897 | -0.074 | 357.4 | 376.0 |
| assists | default | 251 | 0.393 | 0.046 | 75.7 | 64.0 |
| goals | default | 251 | 0.255 | 0.026 | 43.6 | 37.0 |
| hits | default | 251 | 0.812 | 0.148 | 288.3 | 251.0 |
| penalty_minutes | default | 251 | 0.770 | -0.057 | 113.8 | 128.0 |
| plus_minus | default | 251 | 0.853 | 0.015 | 2.9 | -1.0 |
| points | default | 251 | 0.517 | 0.073 | 119.2 | 101.0 |
| pp_points | default | 251 | 0.123 | 0.054 | 25.5 | 12.0 |
| shots | default | 251 | 0.905 | 0.050 | 388.4 | 376.0 |
| toi_minutes | default | 251 | 2.134 | 0.061 | 4187.7 | 4172.4 |
| toi_minutes | usage_toi_only_trial | 251 | 1.998 | 0.043 | 4183.1 | 4172.4 |

## Coverage

- Actual participants: 252; modeled: 251; unmodeled: 1
- Selected player-games: 252; selected who did not play: 10; played but not selected: 10

## Goalie starters

- Provisional-share Brier: 0.489 over 14 team-games
- Projected-goalie blend challenger Brier: 0.338 over 14 team-games

Earlier same-date issues preserved and not scored here: daily_2026-12-27_20261227T172641Z

Machine-readable detail: `scorecard.json` plus the CSV files from the evaluation. `manifest.json` records hashes.
