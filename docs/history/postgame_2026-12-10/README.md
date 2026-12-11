# Postgame scorecard — 2026-12-10

Scored frozen pregame issue `daily_2026-12-10_20261211T003907Z` (released 2026-12-11T00:39:58.577341+00:00) against official final boxscores. Player means are conditional on playing; raw direct-team probabilities are selected, calibration/goal-history/blend remain challengers.

## Team win probabilities

| Model | Games | Brier | Log loss | Favorite acc. | Goal MAE | Pred goals | Actual goals |
|---|---:|---:|---:|---:|---:|---:|---:|
| calibrated_team_trial | 3 | 0.172 | 0.535 | 1.000 | 1.381 | 18.9 | 19 |
| coin_flip | 3 | 0.250 | 0.693 | — | — | — | 19 |
| direct_team | 3 | 0.182 | 0.557 | 1.000 | 1.381 | 18.9 | 19 |
| goal_history_baseline | 3 | 0.205 | 0.602 | 0.667 | 1.350 | 19.2 | 19 |
| original_player_sum | 3 | 0.135 | 0.456 | 1.000 | 1.280 | 18.1 | 19 |

## Skaters (selected vs default)

| Category | Model | Rows | MAE | Bias | Pred total | Actual total |
|---|---|---:|---:|---:|---:|---:|
| shots | calibrated_opponent_sog_trial | 108 | 1.029 | -0.053 | 147.3 | 153.0 |
| assists | default | 108 | 0.438 | -0.049 | 29.7 | 35.0 |
| goals | default | 108 | 0.280 | -0.008 | 18.1 | 19.0 |
| hits | default | 108 | 0.838 | 0.216 | 133.3 | 110.0 |
| penalty_minutes | default | 108 | 0.745 | 0.002 | 48.2 | 48.0 |
| plus_minus | default | 108 | 0.918 | -0.018 | -2.9 | -1.0 |
| points | default | 108 | 0.563 | -0.057 | 47.8 | 54.0 |
| pp_points | default | 108 | 0.150 | -0.009 | 10.0 | 11.0 |
| shots | default | 108 | 1.051 | 0.047 | 158.0 | 153.0 |
| toi_minutes | default | 108 | 2.372 | -0.081 | 1767.1 | 1775.9 |
| toi_minutes | usage_toi_only_trial | 108 | 2.396 | -0.042 | 1771.3 | 1775.9 |

## Coverage

- Actual participants: 108; modeled: 108; unmodeled: 0
- Selected player-games: 108; selected who did not play: 4; played but not selected: 4

## Goalie starters

- Provisional-share Brier: 0.244 over 6 team-games
- Projected-goalie blend challenger Brier: 0.062 over 5 team-games

Machine-readable detail: `scorecard.json` plus the CSV files from the evaluation. `manifest.json` records hashes.
