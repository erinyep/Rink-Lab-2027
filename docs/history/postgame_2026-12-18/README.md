# Postgame scorecard — 2026-12-18

Scored frozen pregame issue `daily_2026-12-18_20261218T145514Z` (released 2026-12-18T14:55:40.988525+00:00) against official final boxscores. Player means are conditional on playing; raw direct-team probabilities are selected, calibration/goal-history/blend remain challengers.

## Team win probabilities

| Model | Games | Brier | Log loss | Favorite acc. | Goal MAE | Pred goals | Actual goals |
|---|---:|---:|---:|---:|---:|---:|---:|
| calibrated_team_trial | 8 | 0.257 | 0.708 | 0.625 | 1.215 | 48.7 | 52 |
| coin_flip | 8 | 0.250 | 0.693 | — | — | — | 52 |
| direct_team | 8 | 0.258 | 0.712 | 0.625 | 1.215 | 48.7 | 52 |
| goal_history_baseline | 8 | 0.247 | 0.688 | 0.750 | 1.168 | 49.2 | 52 |
| original_player_sum | 8 | 0.246 | 0.685 | 0.500 | 1.165 | 50.1 | 52 |

## Market benchmark (paired, identical games only)

Kalshi benchmark `docs/history/kalshi_benchmark_2026-12-18`: 8 paired games. Blends are fixed direct-team / de-vigged-market weights; market prices are a benchmark, not a model input. Promotion gate: 60 paired games (blend Brier better than direct_team by >=0.005 with no log-loss regression).

| Series | Games | Brier | Log loss | Favorite acc. |
|---|---:|---:|---:|---:|
| market_midpoint | 8 | 0.267 | 0.736 | 0.625 |
| market_devigged | 8 | 0.266 | 0.735 | 0.625 |
| direct_team | 8 | 0.258 | 0.712 | 0.625 |
| calibrated | 8 | 0.257 | 0.708 | 0.625 |
| goal_history | 8 | 0.247 | 0.688 | 0.750 |
| player_sum | 8 | 0.246 | 0.685 | 0.500 |
| blend_75_25 | 8 | 0.260 | 0.716 | 0.625 |
| blend_50_50 | 8 | 0.262 | 0.721 | 0.500 |

## Skaters (selected vs default)

| Category | Model | Rows | MAE | Bias | Pred total | Actual total |
|---|---|---:|---:|---:|---:|---:|
| shots | calibrated_opponent_sog_trial | 286 | 1.127 | -0.150 | 417.1 | 460.0 |
| assists | default | 286 | 0.414 | -0.017 | 84.3 | 89.0 |
| goals | default | 286 | 0.277 | -0.008 | 49.7 | 52.0 |
| hits | default | 286 | 0.825 | -0.098 | 336.1 | 364.0 |
| penalty_minutes | default | 286 | 0.718 | -0.003 | 129.2 | 130.0 |
| plus_minus | default | 286 | 0.848 | 0.010 | 0.8 | -2.0 |
| points | default | 286 | 0.558 | -0.025 | 134.0 | 141.0 |
| pp_points | default | 286 | 0.176 | -0.023 | 28.5 | 35.0 |
| shots | default | 286 | 1.139 | -0.029 | 451.8 | 460.0 |
| toi_minutes | default | 286 | 2.226 | 0.007 | 4759.2 | 4757.3 |
| toi_minutes | usage_toi_only_trial | 286 | 2.055 | 0.010 | 4760.2 | 4757.3 |

## Coverage

- Actual participants: 288; modeled: 286; unmodeled: 2
- Selected player-games: 288; selected who did not play: 12; played but not selected: 12

## Goalie starters

- Provisional-share Brier: 0.611 over 16 team-games
- Projected-goalie blend challenger: not in this frozen bundle

Machine-readable detail: `scorecard.json` plus the CSV files from the evaluation. `manifest.json` records hashes.
