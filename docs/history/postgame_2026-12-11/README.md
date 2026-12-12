# Postgame scorecard — 2026-12-11

Scored frozen pregame issue `daily_2026-12-11_20261211T161613Z` (released 2026-12-11T16:16:27.414886+00:00) against official final boxscores. Player means are conditional on playing; raw direct-team probabilities are selected, calibration/goal-history/blend remain challengers.

## Team win probabilities

| Model | Games | Brier | Log loss | Favorite acc. | Goal MAE | Pred goals | Actual goals |
|---|---:|---:|---:|---:|---:|---:|---:|
| calibrated_team_trial | 4 | 0.187 | 0.556 | 0.500 | 1.313 | 24.3 | 25 |
| coin_flip | 4 | 0.250 | 0.693 | — | — | — | 25 |
| direct_team | 4 | 0.184 | 0.551 | 0.500 | 1.313 | 24.3 | 25 |
| goal_history_baseline | 4 | 0.233 | 0.659 | 0.750 | 1.418 | 24.3 | 25 |
| original_player_sum | 4 | 0.233 | 0.657 | 0.500 | 1.486 | 23.9 | 25 |

## Skaters (selected vs default)

| Category | Model | Rows | MAE | Bias | Pred total | Actual total |
|---|---|---:|---:|---:|---:|---:|
| shots | calibrated_opponent_sog_trial | 144 | 1.004 | -0.267 | 212.6 | 251.0 |
| assists | default | 144 | 0.428 | -0.042 | 39.9 | 46.0 |
| goals | default | 144 | 0.260 | -0.007 | 24.0 | 25.0 |
| hits | default | 144 | 0.868 | -0.096 | 176.2 | 190.0 |
| penalty_minutes | default | 144 | 0.865 | -0.112 | 67.8 | 84.0 |
| plus_minus | default | 144 | 0.925 | -0.035 | -7.0 | -2.0 |
| points | default | 144 | 0.586 | -0.049 | 63.9 | 71.0 |
| pp_points | default | 144 | 0.136 | 0.010 | 13.5 | 12.0 |
| shots | default | 144 | 0.996 | -0.162 | 227.6 | 251.0 |
| toi_minutes | default | 144 | 1.823 | 0.091 | 2399.0 | 2385.9 |
| toi_minutes | usage_toi_only_trial | 144 | 1.831 | 0.068 | 2395.8 | 2385.9 |

## Coverage

- Actual participants: 144; modeled: 144; unmodeled: 0
- Selected player-games: 144; selected who did not play: 11; played but not selected: 11

## Goalie starters

- Provisional-share Brier: 0.662 over 8 team-games
- Projected-goalie blend challenger: not in this frozen bundle

Machine-readable detail: `scorecard.json` plus the CSV files from the evaluation. `manifest.json` records hashes.
