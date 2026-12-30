# Postgame scorecard — 2026-12-29

Scored frozen pregame issue `daily_2026-12-29_20261229T185556Z` (released 2026-12-29T18:56:16.796248+00:00) against official final boxscores. Player means are conditional on playing; raw direct-team probabilities are selected, calibration/goal-history/blend remain challengers.

## Team win probabilities

| Model | Games | Brier | Log loss | Favorite acc. | Goal MAE | Pred goals | Actual goals |
|---|---:|---:|---:|---:|---:|---:|---:|
| calibrated_team_trial | 11 | 0.238 | 0.668 | 0.545 | 1.408 | 66.8 | 81 |
| coin_flip | 11 | 0.250 | 0.693 | — | — | — | 81 |
| direct_team | 11 | 0.238 | 0.668 | 0.636 | 1.408 | 66.8 | 81 |
| goal_history_baseline | 11 | 0.244 | 0.681 | 0.455 | 1.407 | 68.2 | 81 |
| original_player_sum | 11 | 0.225 | 0.642 | 0.727 | 1.348 | 68.7 | 81 |
| walkforward_refit_challenger | 11 | 0.239 | 0.670 | 0.636 | 1.414 | 66.7 | 81 |

Team-model status: recovered_from_git_history — direct/calibrated/goal-history rows may be absent.

## Market benchmark (paired, identical games only)

Kalshi benchmark `docs/history/kalshi_benchmark_2026-12-29`: 11 paired games. Blends are fixed direct-team / de-vigged-market weights; market prices are a benchmark, not a model input. Promotion gate: 60 paired games (blend Brier better than direct_team by >=0.005 with no log-loss regression).

| Series | Games | Brier | Log loss | Favorite acc. |
|---|---:|---:|---:|---:|
| market_midpoint | 11 | 0.209 | 0.610 | 0.636 |
| market_devigged | 11 | 0.208 | 0.606 | 0.636 |
| direct_team | 11 | 0.238 | 0.668 | 0.636 |
| calibrated | 11 | 0.238 | 0.668 | 0.545 |
| goal_history | 11 | 0.244 | 0.681 | 0.455 |
| player_sum | 11 | 0.225 | 0.642 | 0.727 |
| blend_75_25 | 11 | 0.230 | 0.652 | 0.636 |
| blend_50_50 | 11 | 0.222 | 0.636 | 0.636 |

## Skaters (selected vs default)

| Category | Model | Rows | MAE | Bias | Pred total | Actual total |
|---|---|---:|---:|---:|---:|---:|
| shots | calibrated_opponent_sog_trial | 395 | 1.005 | -0.081 | 581.8 | 614.0 |
| assists | default | 395 | 0.429 | -0.040 | 117.2 | 133.0 |
| goals | default | 395 | 0.293 | -0.031 | 68.7 | 81.0 |
| hits | default | 395 | 0.925 | -0.079 | 451.8 | 483.0 |
| penalty_minutes | default | 395 | 0.725 | 0.062 | 185.5 | 161.0 |
| plus_minus | default | 395 | 1.079 | 0.012 | -2.4 | -7.0 |
| points | default | 395 | 0.540 | -0.071 | 185.9 | 214.0 |
| pp_points | default | 395 | 0.141 | 0.033 | 40.2 | 27.0 |
| shots | default | 395 | 1.010 | 0.033 | 627.0 | 614.0 |
| toi_minutes | default | 395 | 2.090 | 0.206 | 6599.0 | 6517.4 |
| toi_minutes | usage_toi_only_trial | 395 | 2.010 | 0.183 | 6589.9 | 6517.4 |

## Coverage

- Actual participants: 396; modeled: 395; unmodeled: 1
- Selected player-games: 396; selected who did not play: 16; played but not selected: 16

## Goalie starters

- Provisional-share Brier: 0.511 over 22 team-games
- Projected-goalie blend challenger Brier: 0.132 over 21 team-games

Machine-readable detail: `scorecard.json` plus the CSV files from the evaluation. `manifest.json` records hashes.
