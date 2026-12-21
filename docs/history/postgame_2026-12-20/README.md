# Postgame scorecard — 2026-12-20

Scored frozen pregame issue `daily_2026-12-20_20261220T121418Z` (released 2026-12-20T12:14:35.734807+00:00) against official final boxscores. Player means are conditional on playing; raw direct-team probabilities are selected, calibration/goal-history/blend remain challengers.

## Team win probabilities

| Model | Games | Brier | Log loss | Favorite acc. | Goal MAE | Pred goals | Actual goals |
|---|---:|---:|---:|---:|---:|---:|---:|
| calibrated_team_trial | 9 | 0.202 | 0.594 | 0.667 | 1.028 | 54.3 | 58 |
| coin_flip | 9 | 0.250 | 0.693 | — | — | — | 58 |
| direct_team | 9 | 0.203 | 0.597 | 0.889 | 1.028 | 54.3 | 58 |
| goal_history_baseline | 9 | 0.226 | 0.645 | 0.778 | 1.129 | 55.3 | 58 |
| original_player_sum | 9 | 0.250 | 0.694 | 0.556 | 1.194 | 57.3 | 58 |
| walkforward_refit_challenger | 9 | 0.201 | 0.593 | 0.889 | 1.018 | 54.2 | 58 |

Team-model status: recovered_from_git_history — direct/calibrated/goal-history rows may be absent.

## Market benchmark (paired, identical games only)

Kalshi benchmark `docs/history/kalshi_benchmark_2026-12-20`: 9 paired games. Blends are fixed direct-team / de-vigged-market weights; market prices are a benchmark, not a model input. Promotion gate: 60 paired games (blend Brier better than direct_team by >=0.005 with no log-loss regression).

| Series | Games | Brier | Log loss | Favorite acc. |
|---|---:|---:|---:|---:|
| market_midpoint | 9 | 0.199 | 0.585 | 0.778 |
| market_devigged | 9 | 0.198 | 0.584 | 0.778 |
| direct_team | 9 | 0.203 | 0.597 | 0.889 |
| calibrated | 9 | 0.202 | 0.594 | 0.667 |
| goal_history | 9 | 0.226 | 0.645 | 0.778 |
| player_sum | 9 | 0.250 | 0.694 | 0.556 |
| blend_75_25 | 9 | 0.201 | 0.593 | 0.778 |
| blend_50_50 | 9 | 0.200 | 0.589 | 0.778 |

## Skaters (selected vs default)

| Category | Model | Rows | MAE | Bias | Pred total | Actual total |
|---|---|---:|---:|---:|---:|---:|
| shots | calibrated_opponent_sog_trial | 323 | 0.961 | -0.144 | 469.6 | 516.0 |
| assists | default | 323 | 0.399 | 0.006 | 96.9 | 95.0 |
| goals | default | 323 | 0.283 | -0.004 | 56.8 | 58.0 |
| hits | default | 323 | 0.893 | -0.054 | 374.5 | 392.0 |
| penalty_minutes | default | 323 | 0.756 | -0.014 | 147.5 | 152.0 |
| plus_minus | default | 323 | 0.869 | 0.018 | 2.8 | -3.0 |
| points | default | 323 | 0.517 | 0.002 | 153.7 | 153.0 |
| pp_points | default | 323 | 0.146 | 0.029 | 33.4 | 24.0 |
| shots | default | 323 | 0.963 | -0.022 | 508.8 | 516.0 |
| toi_minutes | default | 323 | 2.270 | 0.160 | 5390.8 | 5339.2 |
| toi_minutes | usage_toi_only_trial | 323 | 2.128 | 0.178 | 5396.8 | 5339.2 |

## Coverage

- Actual participants: 324; modeled: 323; unmodeled: 1
- Selected player-games: 324; selected who did not play: 16; played but not selected: 16

## Goalie starters

- Provisional-share Brier: 0.740 over 18 team-games
- Projected-goalie blend challenger Brier: 0.516 over 4 team-games

Machine-readable detail: `scorecard.json` plus the CSV files from the evaluation. `manifest.json` records hashes.
