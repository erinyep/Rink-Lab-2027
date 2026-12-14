# Postgame scorecard — 2026-12-12

Scored frozen pregame issue `daily_2026-12-12_20261212T123801Z` (released 2026-12-12T12:38:27.272289+00:00) against official final boxscores. Player means are conditional on playing; raw direct-team probabilities are selected, calibration/goal-history/blend remain challengers.

## Team win probabilities

| Model | Games | Brier | Log loss | Favorite acc. | Goal MAE | Pred goals | Actual goals |
|---|---:|---:|---:|---:|---:|---:|---:|
| calibrated_team_trial | 13 | 0.256 | 0.705 | 0.538 | 1.554 | 80.9 | 74 |
| coin_flip | 13 | 0.250 | 0.693 | — | — | — | 74 |
| direct_team | 13 | 0.263 | 0.720 | 0.538 | 1.554 | 80.9 | 74 |
| goal_history_baseline | 13 | 0.256 | 0.705 | 0.538 | 1.581 | 81.9 | 74 |
| original_player_sum | 13 | 0.219 | 0.632 | 0.769 | 1.510 | 82.5 | 74 |

## Skaters (selected vs default)

| Category | Model | Rows | MAE | Bias | Pred total | Actual total |
|---|---|---:|---:|---:|---:|---:|
| shots | calibrated_opponent_sog_trial | 467 | 0.986 | -0.025 | 676.3 | 688.0 |
| assists | default | 467 | 0.394 | 0.021 | 138.7 | 129.0 |
| goals | default | 467 | 0.259 | 0.016 | 81.6 | 74.0 |
| hits | default | 467 | 0.852 | 0.094 | 558.8 | 515.0 |
| penalty_minutes | default | 467 | 0.742 | 0.019 | 223.0 | 214.0 |
| plus_minus | default | 467 | 0.789 | 0.014 | 0.5 | -6.0 |
| points | default | 467 | 0.514 | 0.037 | 220.4 | 203.0 |
| pp_points | default | 467 | 0.144 | 0.026 | 48.3 | 36.0 |
| shots | default | 467 | 1.008 | 0.093 | 731.4 | 688.0 |
| toi_minutes | default | 467 | 2.134 | -0.005 | 7762.1 | 7764.3 |
| toi_minutes | usage_toi_only_trial | 467 | 2.031 | -0.015 | 7757.1 | 7764.3 |

## Coverage

- Actual participants: 468; modeled: 467; unmodeled: 1
- Selected player-games: 468; selected who did not play: 29; played but not selected: 29

## Goalie starters

- Provisional-share Brier: 0.466 over 26 team-games
- Projected-goalie blend challenger Brier: 0.067 over 2 team-games

Machine-readable detail: `scorecard.json` plus the CSV files from the evaluation. `manifest.json` records hashes.
