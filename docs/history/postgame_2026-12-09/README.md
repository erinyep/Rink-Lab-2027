# Postgame scorecard — 2026-12-09

Scored frozen pregame issue `daily_2026-12-09_20261209T152943Z` (released 2026-12-09T15:29:55.222783+00:00) against official final boxscores. Player means are conditional on playing; raw direct-team probabilities are selected, calibration/goal-history/blend remain challengers.

## Team win probabilities

| Model | Games | Brier | Log loss | Favorite acc. | Goal MAE | Pred goals | Actual goals |
|---|---:|---:|---:|---:|---:|---:|---:|
| calibrated_team_trial | 3 | 0.146 | 0.481 | 1.000 | 1.920 | 18.2 | 20 |
| coin_flip | 3 | 0.250 | 0.693 | — | — | — | 20 |
| direct_team | 3 | 0.140 | 0.467 | 1.000 | 1.920 | 18.2 | 20 |
| goal_history_baseline | 3 | 0.178 | 0.549 | 1.000 | 1.925 | 18.7 | 20 |
| original_player_sum | 3 | 0.216 | 0.624 | 0.667 | 1.997 | 19.0 | 20 |

## Skaters (selected vs default)

| Category | Model | Rows | MAE | Bias | Pred total | Actual total |
|---|---|---:|---:|---:|---:|---:|
| shots | calibrated_opponent_sog_trial | 106 | 0.898 | 0.049 | 164.2 | 159.0 |
| assists | default | 106 | 0.390 | 0.004 | 31.4 | 31.0 |
| goals | default | 106 | 0.301 | -0.010 | 18.9 | 20.0 |
| hits | default | 106 | 0.911 | -0.009 | 125.0 | 126.0 |
| penalty_minutes | default | 106 | 1.340 | -0.607 | 49.7 | 114.0 |
| plus_minus | default | 106 | 1.020 | -0.023 | -3.5 | -1.0 |
| points | default | 106 | 0.546 | -0.006 | 50.3 | 51.0 |
| pp_points | default | 106 | 0.222 | -0.057 | 11.9 | 18.0 |
| shots | default | 106 | 0.923 | 0.163 | 176.3 | 159.0 |
| toi_minutes | default | 106 | 1.885 | 0.480 | 1792.1 | 1741.3 |
| toi_minutes | usage_toi_only_trial | 106 | 1.852 | 0.392 | 1782.8 | 1741.3 |

## Coverage

- Actual participants: 108; modeled: 106; unmodeled: 2
- Selected player-games: 108; selected who did not play: 7; played but not selected: 7

## Goalie starters

- Provisional-share Brier: 0.378 over 6 team-games
- Projected-goalie blend challenger: not in this frozen bundle

Machine-readable detail: `scorecard.json` plus the CSV files from the evaluation. `manifest.json` records hashes.
