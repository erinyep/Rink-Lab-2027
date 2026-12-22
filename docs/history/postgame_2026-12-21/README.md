# Postgame scorecard — 2026-12-21

Scored frozen pregame issue `daily_2026-12-21_20261221T150610Z` (released 2026-12-21T15:06:22.543216+00:00) against official final boxscores. Player means are conditional on playing; raw direct-team probabilities are selected, calibration/goal-history/blend remain challengers.

## Team win probabilities

| Model | Games | Brier | Log loss | Favorite acc. | Goal MAE | Pred goals | Actual goals |
|---|---:|---:|---:|---:|---:|---:|---:|
| calibrated_team_trial | 5 | 0.293 | 0.781 | 0.200 | 1.834 | 30.7 | 33 |
| coin_flip | 5 | 0.250 | 0.693 | — | — | — | 33 |
| direct_team | 5 | 0.291 | 0.777 | 0.200 | 1.834 | 30.7 | 33 |
| goal_history_baseline | 5 | 0.297 | 0.788 | 0.200 | 1.884 | 31.1 | 33 |
| original_player_sum | 5 | 0.338 | 0.875 | 0.200 | 1.938 | 32.4 | 33 |
| walkforward_refit_challenger | 5 | 0.292 | 0.777 | 0.200 | 1.846 | 30.8 | 33 |

Team-model status: recovered_from_git_history — direct/calibrated/goal-history rows may be absent.

## Market benchmark (paired, identical games only)

Kalshi benchmark `docs/history/kalshi_benchmark_2026-12-21_late`: 4 paired games. Blends are fixed direct-team / de-vigged-market weights; market prices are a benchmark, not a model input. Promotion gate: 60 paired games (blend Brier better than direct_team by >=0.005 with no log-loss regression).

| Series | Games | Brier | Log loss | Favorite acc. |
|---|---:|---:|---:|---:|
| market_midpoint | 4 | 0.393 | 0.995 | 0.250 |
| market_devigged | 4 | 0.393 | 0.996 | 0.250 |
| direct_team | 4 | 0.317 | 0.829 | 0.000 |
| calibrated | 4 | 0.324 | 0.845 | 0.000 |
| goal_history | 4 | 0.328 | 0.851 | 0.000 |
| player_sum | 4 | 0.364 | 0.928 | 0.000 |
| blend_75_25 | 4 | 0.334 | 0.865 | 0.000 |
| blend_50_50 | 4 | 0.353 | 0.904 | 0.000 |

## Skaters (selected vs default)

| Category | Model | Rows | MAE | Bias | Pred total | Actual total |
|---|---|---:|---:|---:|---:|---:|
| shots | calibrated_opponent_sog_trial | 180 | 1.033 | -0.093 | 271.3 | 288.0 |
| assists | default | 180 | 0.428 | -0.002 | 55.6 | 56.0 |
| goals | default | 180 | 0.275 | -0.002 | 32.7 | 33.0 |
| hits | default | 180 | 0.890 | 0.009 | 215.6 | 214.0 |
| penalty_minutes | default | 180 | 0.723 | 0.010 | 81.8 | 80.0 |
| plus_minus | default | 180 | 1.010 | 0.011 | 0.1 | -2.0 |
| points | default | 180 | 0.528 | -0.004 | 88.3 | 89.0 |
| pp_points | default | 180 | 0.200 | -0.035 | 19.8 | 26.0 |
| shots | default | 180 | 1.048 | 0.024 | 292.4 | 288.0 |
| toi_minutes | default | 180 | 2.096 | 0.471 | 3056.5 | 2971.7 |
| toi_minutes | usage_toi_only_trial | 180 | 1.959 | 0.369 | 3038.1 | 2971.7 |

## Coverage

- Actual participants: 180; modeled: 180; unmodeled: 0
- Selected player-games: 180; selected who did not play: 6; played but not selected: 6

## Goalie starters

- Provisional-share Brier: 0.452 over 10 team-games
- Projected-goalie blend challenger Brier: 0.583 over 2 team-games

Machine-readable detail: `scorecard.json` plus the CSV files from the evaluation. `manifest.json` records hashes.
