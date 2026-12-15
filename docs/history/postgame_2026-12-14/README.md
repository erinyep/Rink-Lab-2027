# Postgame scorecard — 2026-12-14

Scored frozen pregame issue `daily_2026-12-14_20261214T155420Z` (released 2026-12-14T15:54:32.940058+00:00) against official final boxscores. Player means are conditional on playing; raw direct-team probabilities are selected, calibration/goal-history/blend remain challengers.

## Team win probabilities

| Model | Games | Brier | Log loss | Favorite acc. | Goal MAE | Pred goals | Actual goals |
|---|---:|---:|---:|---:|---:|---:|---:|
| calibrated_team_trial | 5 | 0.280 | 0.754 | 0.400 | 0.918 | 31.0 | 30 |
| coin_flip | 5 | 0.250 | 0.693 | — | — | — | 30 |
| direct_team | 5 | 0.275 | 0.745 | 0.400 | 0.918 | 31.0 | 30 |
| goal_history_baseline | 5 | 0.280 | 0.753 | 0.200 | 0.890 | 31.4 | 30 |
| original_player_sum | 5 | 0.233 | 0.658 | 0.600 | 0.875 | 31.8 | 30 |

## Skaters (selected vs default)

| Category | Model | Rows | MAE | Bias | Pred total | Actual total |
|---|---|---:|---:|---:|---:|---:|
| shots | calibrated_opponent_sog_trial | 180 | 0.978 | 0.215 | 264.7 | 226.0 |
| assists | default | 180 | 0.358 | 0.052 | 53.3 | 44.0 |
| goals | default | 180 | 0.268 | 0.009 | 31.7 | 30.0 |
| hits | default | 180 | 0.974 | 0.016 | 229.8 | 227.0 |
| penalty_minutes | default | 180 | 0.752 | -0.002 | 89.7 | 90.0 |
| plus_minus | default | 180 | 0.775 | -0.000 | -2.1 | -2.0 |
| points | default | 180 | 0.473 | 0.061 | 85.0 | 74.0 |
| pp_points | default | 180 | 0.161 | 0.001 | 19.1 | 19.0 |
| shots | default | 180 | 1.012 | 0.338 | 286.8 | 226.0 |
| toi_minutes | default | 180 | 1.898 | 0.147 | 3006.8 | 2980.4 |
| toi_minutes | usage_toi_only_trial | 180 | 1.815 | 0.101 | 2998.5 | 2980.4 |

## Coverage

- Actual participants: 180; modeled: 180; unmodeled: 0
- Selected player-games: 180; selected who did not play: 7; played but not selected: 7

## Goalie starters

- Provisional-share Brier: 0.610 over 10 team-games
- Projected-goalie blend challenger Brier: 0.209 over 2 team-games

Earlier same-date issues preserved and not scored here: daily_2026-12-14_20261214T154722Z

Machine-readable detail: `scorecard.json` plus the CSV files from the evaluation. `manifest.json` records hashes.
