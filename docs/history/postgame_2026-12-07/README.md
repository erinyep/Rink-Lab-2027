# Postgame scorecard — 2026-12-07

Scored frozen pregame issue `daily_2026-12-07_20261207T144936Z` (released 2026-12-07T14:49:46.154996+00:00) against official final boxscores. Player means are conditional on playing; raw direct-team probabilities are selected, calibration/goal-history/blend remain challengers.

## Team win probabilities

| Model | Games | Brier | Log loss | Favorite acc. | Goal MAE | Pred goals | Actual goals |
|---|---:|---:|---:|---:|---:|---:|---:|
| calibrated_team_trial | 4 | 0.202 | 0.596 | 0.750 | 1.796 | 25.2 | 23 |
| coin_flip | 4 | 0.250 | 0.693 | — | — | — | 23 |
| direct_team | 4 | 0.222 | 0.637 | 0.750 | 1.796 | 25.2 | 23 |
| goal_history_baseline | 4 | 0.200 | 0.590 | 0.750 | 1.742 | 25.0 | 23 |
| original_player_sum | 4 | 0.158 | 0.501 | 1.000 | 1.617 | 24.0 | 23 |

Team-model status: recovered_from_git_history — direct/calibrated/goal-history rows may be absent.

## Skaters (selected vs default)

| Category | Model | Rows | MAE | Bias | Pred total | Actual total |
|---|---|---:|---:|---:|---:|---:|
| shots | calibrated_opponent_sog_trial | 141 | 0.945 | -0.116 | 205.6 | 222.0 |
| assists | default | 141 | 0.411 | 0.007 | 40.9 | 40.0 |
| goals | default | 141 | 0.272 | 0.006 | 23.8 | 23.0 |
| hits | default | 141 | 0.953 | 0.001 | 168.1 | 168.0 |
| penalty_minutes | default | 141 | 0.677 | 0.157 | 68.1 | 46.0 |
| plus_minus | default | 141 | 0.975 | -0.004 | 1.4 | 2.0 |
| points | default | 141 | 0.561 | 0.012 | 64.7 | 63.0 |
| pp_points | default | 141 | 0.138 | 0.009 | 13.2 | 12.0 |
| shots | default | 141 | 0.951 | -0.015 | 219.9 | 222.0 |
| toi_minutes | default | 141 | 2.379 | -0.513 | 2322.4 | 2394.8 |
| toi_minutes | usage_toi_only_trial | 141 | 2.256 | -0.473 | 2328.1 | 2394.8 |

## Coverage

- Actual participants: 144; modeled: 141; unmodeled: 3
- Selected player-games: 144; selected who did not play: 12; played but not selected: 12

## Goalie starters

- Provisional-share Brier: 0.515 over 8 team-games
- Projected-goalie blend challenger: not in this frozen bundle

Machine-readable detail: `scorecard.json` plus the CSV files from the evaluation. `manifest.json` records hashes.
