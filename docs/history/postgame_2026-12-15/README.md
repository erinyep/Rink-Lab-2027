# Postgame scorecard — 2026-12-15

Scored frozen pregame issue `daily_2026-12-15_20261215T162704Z` (released 2026-12-15T16:27:37.610903+00:00) against official final boxscores. Player means are conditional on playing; raw direct-team probabilities are selected, calibration/goal-history/blend remain challengers.

## Team win probabilities

| Model | Games | Brier | Log loss | Favorite acc. | Goal MAE | Pred goals | Actual goals |
|---|---:|---:|---:|---:|---:|---:|---:|
| calibrated_team_trial | 11 | 0.248 | 0.688 | 0.545 | 1.420 | 67.8 | 66 |
| coin_flip | 11 | 0.250 | 0.693 | — | — | — | 66 |
| direct_team | 11 | 0.250 | 0.693 | 0.455 | 1.420 | 67.8 | 66 |
| goal_history_baseline | 11 | 0.247 | 0.687 | 0.364 | 1.447 | 67.9 | 66 |
| original_player_sum | 11 | 0.276 | 0.747 | 0.455 | 1.564 | 69.5 | 66 |

Team-model status: recovered_from_git_history — direct/calibrated/goal-history rows may be absent.

## Market benchmark (paired, identical games only)

No paired market score for this date (status: no_benchmark); historical prices are never backfilled.

## Skaters (selected vs default)

| Category | Model | Rows | MAE | Bias | Pred total | Actual total |
|---|---|---:|---:|---:|---:|---:|
| shots | calibrated_opponent_sog_trial | 396 | 0.979 | -0.091 | 588.9 | 625.0 |
| assists | default | 396 | 0.411 | 0.019 | 117.3 | 110.0 |
| goals | default | 396 | 0.269 | 0.011 | 70.2 | 66.0 |
| hits | default | 396 | 0.861 | 0.010 | 472.1 | 468.0 |
| penalty_minutes | default | 396 | 0.657 | 0.151 | 192.0 | 132.0 |
| plus_minus | default | 396 | 1.017 | 0.008 | 4.1 | 1.0 |
| points | default | 396 | 0.531 | 0.029 | 187.5 | 176.0 |
| pp_points | default | 396 | 0.121 | 0.056 | 40.3 | 18.0 |
| shots | default | 396 | 0.992 | 0.019 | 632.5 | 625.0 |
| toi_minutes | default | 396 | 2.071 | -0.018 | 6622.8 | 6630.0 |
| toi_minutes | usage_toi_only_trial | 396 | 1.980 | -0.039 | 6614.4 | 6630.0 |

## Coverage

- Actual participants: 396; modeled: 396; unmodeled: 0
- Selected player-games: 396; selected who did not play: 23; played but not selected: 23

## Goalie starters

- Provisional-share Brier: 0.384 over 22 team-games
- Projected-goalie blend challenger: not in this frozen bundle

Earlier same-date issues preserved and not scored here: daily_2026-12-15_20261215T155703Z

Machine-readable detail: `scorecard.json` plus the CSV files from the evaluation. `manifest.json` records hashes.
