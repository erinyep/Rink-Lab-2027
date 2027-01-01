# Postgame scorecard — 2026-12-31

Scored frozen pregame issue `daily_2026-12-31_20261231T203615Z` (released 2026-12-31T20:36:36.046677+00:00) against official final boxscores. Player means are conditional on playing; raw direct-team probabilities are selected, calibration/goal-history/blend remain challengers.

## Team win probabilities

| Model | Games | Brier | Log loss | Favorite acc. | Goal MAE | Pred goals | Actual goals |
|---|---:|---:|---:|---:|---:|---:|---:|
| calibrated_team_trial | 3 | 0.344 | 0.882 | 0.000 | 1.557 | 18.3 | 19 |
| coin_flip | 3 | 0.250 | 0.693 | — | — | — | 19 |
| direct_team | 3 | 0.329 | 0.852 | 0.000 | 1.557 | 18.3 | 19 |
| goal_history_baseline | 3 | 0.325 | 0.844 | 0.000 | 1.562 | 18.0 | 19 |
| original_player_sum | 3 | 0.288 | 0.770 | 0.333 | 1.802 | 19.5 | 19 |
| walkforward_refit_challenger | 3 | 0.332 | 0.859 | 0.000 | 1.565 | 18.4 | 19 |

Team-model status: recovered_from_git_history — direct/calibrated/goal-history rows may be absent.

## Market benchmark (paired, identical games only)

Kalshi benchmark `docs/history/kalshi_benchmark_2026-12-31`: 3 paired games. Blends are fixed direct-team / de-vigged-market weights; market prices are a benchmark, not a model input. Promotion gate: 60 paired games (blend Brier better than direct_team by >=0.005 with no log-loss regression).

| Series | Games | Brier | Log loss | Favorite acc. |
|---|---:|---:|---:|---:|
| market_midpoint | 3 | 0.304 | 0.802 | 0.000 |
| market_devigged | 3 | 0.304 | 0.801 | 0.000 |
| direct_team | 3 | 0.329 | 0.852 | 0.000 |
| calibrated | 3 | 0.344 | 0.882 | 0.000 |
| goal_history | 3 | 0.325 | 0.844 | 0.000 |
| player_sum | 3 | 0.288 | 0.770 | 0.333 |
| blend_75_25 | 3 | 0.322 | 0.839 | 0.000 |
| blend_50_50 | 3 | 0.316 | 0.826 | 0.000 |

## Skaters (selected vs default)

| Category | Model | Rows | MAE | Bias | Pred total | Actual total |
|---|---|---:|---:|---:|---:|---:|
| shots | calibrated_opponent_sog_trial | 108 | 1.030 | -0.067 | 162.8 | 170.0 |
| assists | default | 108 | 0.391 | 0.004 | 32.4 | 32.0 |
| goals | default | 108 | 0.290 | 0.000 | 19.0 | 19.0 |
| hits | default | 108 | 1.009 | -0.218 | 127.5 | 151.0 |
| penalty_minutes | default | 108 | 0.676 | 0.063 | 50.8 | 44.0 |
| plus_minus | default | 108 | 0.880 | 0.014 | 0.5 | -1.0 |
| points | default | 108 | 0.537 | 0.004 | 51.5 | 51.0 |
| pp_points | default | 108 | 0.203 | -0.061 | 11.4 | 18.0 |
| shots | default | 108 | 1.038 | 0.046 | 175.0 | 170.0 |
| toi_minutes | default | 108 | 2.167 | 0.474 | 1836.7 | 1785.5 |
| toi_minutes | usage_toi_only_trial | 108 | 2.031 | 0.420 | 1830.9 | 1785.5 |

## Coverage

- Actual participants: 108; modeled: 108; unmodeled: 0
- Selected player-games: 108; selected who did not play: 3; played but not selected: 3

## Goalie starters

- Provisional-share Brier: 0.543 over 6 team-games
- Projected-goalie blend challenger Brier: 0.107 over 5 team-games

Machine-readable detail: `scorecard.json` plus the CSV files from the evaluation. `manifest.json` records hashes.
