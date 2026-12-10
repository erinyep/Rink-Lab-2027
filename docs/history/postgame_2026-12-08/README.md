# Postgame scorecard — 2026-12-08

Scored frozen pregame issue `daily_2026-12-08_20261208T144343Z` (released 2026-12-08T14:44:29.899299+00:00) against official final boxscores. Player means are conditional on playing; raw direct-team probabilities are selected, calibration/goal-history/blend remain challengers.

## Team win probabilities

| Model | Games | Brier | Log loss | Favorite acc. | Goal MAE | Pred goals | Actual goals |
|---|---:|---:|---:|---:|---:|---:|---:|
| calibrated_team_trial | 10 | 0.231 | 0.653 | 0.600 | 1.636 | 62.1 | 79 |
| coin_flip | 10 | 0.250 | 0.693 | — | — | — | 79 |
| direct_team | 10 | 0.222 | 0.634 | 0.700 | 1.636 | 62.1 | 79 |
| goal_history_baseline | 10 | 0.258 | 0.709 | 0.500 | 1.715 | 62.7 | 79 |
| original_player_sum | 10 | 0.257 | 0.707 | 0.500 | 1.833 | 62.1 | 79 |

Team-model status: recovered_from_git_history — direct/calibrated/goal-history rows may be absent.

## Skaters (selected vs default)

| Category | Model | Rows | MAE | Bias | Pred total | Actual total |
|---|---|---:|---:|---:|---:|---:|
| shots | calibrated_opponent_sog_trial | 358 | 1.118 | -0.143 | 522.7 | 574.0 |
| assists | default | 358 | 0.452 | -0.058 | 106.1 | 127.0 |
| goals | default | 358 | 0.302 | -0.047 | 62.2 | 79.0 |
| hits | default | 358 | 0.960 | -0.017 | 438.9 | 445.0 |
| penalty_minutes | default | 358 | 0.845 | -0.041 | 175.4 | 190.0 |
| plus_minus | default | 358 | 1.072 | 0.008 | -3.0 | -6.0 |
| points | default | 358 | 0.573 | -0.105 | 168.3 | 206.0 |
| pp_points | default | 358 | 0.200 | -0.056 | 37.1 | 57.0 |
| shots | default | 358 | 1.131 | -0.031 | 563.0 | 574.0 |
| toi_minutes | default | 358 | 2.075 | 0.171 | 5948.0 | 5886.9 |
| toi_minutes | usage_toi_only_trial | 358 | 2.016 | 0.176 | 5950.0 | 5886.9 |

## Coverage

- Actual participants: 360; modeled: 358; unmodeled: 2
- Selected player-games: 360; selected who did not play: 18; played but not selected: 18

## Goalie starters

- Provisional-share Brier: 0.454 over 20 team-games
- Projected-goalie blend challenger Brier: 0.086 over 2 team-games

Machine-readable detail: `scorecard.json` plus the CSV files from the evaluation. `manifest.json` records hashes.
