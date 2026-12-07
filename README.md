# PuckSignal

## Refresh the daily predictions

Use the [full-slate refresh command](docs/LOCAL_SETUP.md#daily-forecasts) for NHL
skaters, goalie scenarios, team win probabilities, and the ESPN fantasy report.
The scheduled [Refresh fantasy report workflow](https://github.com/erinyep/Rink-Lab-2027/actions/workflows/refresh-fantasy-report.yml)
publishes the fantasy report at `docs/report/`.

## November 29 — results through November 28 and today’s forecasts

Updated 42 recent finals (Nov. 25, 27, 28) and official history to 427 games. Published both Nov. 29 games pregame, with 637 player-model rows and 20 goalie scenarios. ESPN report publication succeeded with 4/4 skaters and 2/2 goalies matched. All 111 tests pass. Model coefficients and selections are unchanged.

[Today’s outlook](docs/games/) · [Recent results and actuals](docs/history/results_through_2026-11-28/) · [November accuracy review](docs/history/november_model_review_2026-11-29/) · [Release details](docs/history/pregame-2026-11-29/).

November 28 has no preserved full-slate release; record actuals only, without reconstructing forecasts. The team-release review now includes manually named releases by manifest date. Next: extend scheduled publication to preserve full-slate forecasts and refresh game/results pages; it currently publishes only the fantasy report. The older standalone `evaluate_public_daily.py` requires policy effective-date fields omitted by legacy public exports; this update uses the hash-verified November reviewer instead.


Finding the signal in hockey performance.

A hockey analytics research project using R and Python to explore player talent,
repeatability, predictive value, NHL performance, and NCAA-to-NHL translation.

## November 27 pregame update

[All-game outlook](docs/games/) · [Team win probabilities](docs/team-model/) · [Fantasy report](docs/report/) · [Frozen forecasts](outputs/per_game_forecast/frozen/daily_2026-11-27_20261127T173735Z/) · [Release details](docs/history/pregame-2026-11-27/) · [Kalshi comparison](docs/history/kalshi_benchmark_2026-11-27_1732/).

All **15 games** issued pregame at **12:39 p.m. Eastern**, using 399 official finals and MoneyPuck history through November 25 (no games November 26). Complete matched projected lineups were applied to 16 teams; other teams use provisional scenarios. The public bundle has unknown ESPN injury labels; the separate authenticated fantasy report refreshed at 12:26 p.m. with 16/16 eligible skaters and 3/3 goalies covered. Goalies remain unconfirmed. Existing model selections and coefficients are unchanged.

## November 25 pregame update

[All-game player and goalie outlook](docs/games/) · [Team win probabilities](docs/team-model/) · [Frozen forecasts](outputs/per_game_forecast/frozen/daily_2026-11-25_20261125T161021Z/) · [Fantasy report](docs/report/index.html) · [Season-to-date review](outputs/per_game_forecast/season_through_2026-11-24/) · [Kalshi winner benchmark](docs/history/kalshi_benchmark_2026-11-25_1618/).

All 14 games were issued pregame at 11:10 a.m. Eastern using official NHL and MoneyPuck history through November 24 (**385 completed games**). The public release has **4,501 player-model rows, 196 team-model rows and 124 goalie scenarios**. The NHL time-on-ice data reconcile across **13,859 positive-TOI rows with zero boxscore discrepancies**. MoneyPuck team data and shot context also cover through November 24. Projected lineup articles were unavailable for today; lineup and goalie start labels remain provisional. ESPN roster/status and the league report were refreshed at 11:09 a.m. Eastern; the public forecast bundle excludes private ESPN identifiers and fantasy ownership.

The refreshed season review covers official results through November 24 and scores 142 saved pregame games across 5,094 matched positive-TOI player-games. Calibrated-opponent SOG MAE is 1.021 versus 1.038 for default; its paired game-cluster 95% interval for error change is −0.021 to −0.014, with lower error in 108/142 games. The SOG selection remains supported. The previously reviewed usage-only conditional ATOI selection also remains active; no coefficients or model policy were changed. No forecasts were reconstructed for dates without a saved pregame issue.

## Earlier projections — November 16

[Evening game outlook](docs/games/index.html) · [Direct team goals and win probabilities](docs/team-model/README.md) · [Frozen player, team and goalie projections](outputs/per_game_forecast/frozen/daily_2026-11-16_20261116T142904Z/README.md) · [Fantasy roster and category report](docs/report/index.html).

Two games have pregame projections: MTL at NYR (7:30 p.m. ET) and VAN at UTA (9:30 p.m. ET). The player release was issued at 9:29 a.m. ET with official NHL history through November 15; the direct team model uses the same slate. Lineups, injuries and goalie starts are unconfirmed. The public fantasy snapshot shows only selected report fields; raw ESPN data and the full waiver analysis remain local.

## Models updated — October 27

[Updated team goals/win probabilities](https://erinyep.github.io/Rink-Lab-2027/team-model/) · [Fantasy report with updated ATOI](https://erinyep.github.io/Rink-Lab-2027/report/) · [Model changes and validation](docs/history/model-update-2026-10-27.md).

Fantasy TOI error improves 6.9% on 347 saved fantasy appearances; the new category policy changes ATOI only. A fitted team model now includes team strength, home/rest and lagged xG, trained/validated on full seasons and tested on all 187 current-season games through yesterday. Recent Brier improves 0.2425→0.2350 against a simple goal-history baseline, but not the old model on their smaller shared cohort; it remains an enabled challenger with baselines preserved. Both changes are applied to fresh October 27 forecasts.

## Earlier results through October 25

[October 24–25 results](https://erinyep.github.io/Rink-Lab-2027/results/) · [Model history](https://erinyep.github.io/Rink-Lab-2027/history/) · [Full local results](outputs/per_game_forecast/results_through_2026-10-25/README.md) · [Probability vs Kalshi](outputs/per_game_forecast/probability_results_2026-10-24/README.md).

184 official finals validated; all 17 October 24–25 games acquired. Main model comparisons now cover 48 saved games. October 25 has no saved daily forecast, so its five games update season data without adding retrospective predictions. Fantasy default retained; no defense/xG promotion. First prospective probability slate: model Brier 0.2496 vs Kalshi midpoint 0.2255 across 12 games. Too little evidence for promotion.

October 24 forecasts below are historical snapshots. [Refreshed broader xG, defense and injury review](outputs/per_game_forecast/broader_model_review_through_2026-10-25/README.md) · [Rolling scoreboard](outputs/per_game_forecast/scoreboard_through_2026-10-25/README.md).

## Model review — October 24

[Model decisions](docs/history/model-priorities-2026-10-24.md) · [Broader goal/xG, defense and injury review](outputs/per_game_forecast/broader_model_review_2026-10-24/README.md) · [Season review](outputs/per_game_forecast/season_through_2026-10-23/README.md) · [Rolling scoreboard](outputs/per_game_forecast/scoreboard_2026-10-24/README.md).

167 official finals audited. Full saved comparisons cover 36 games across October 10, 12, 20 and 22, with 1,295 positive-TOI appearances and 262 fantasy appearances. Default retained for fantasy: the small opponent-only advantage has uncertainty crossing zero. All-player calibrated SOG improves MAE 1.0435→1.0263; do not transfer that gain to every category or subgroup.

The broader chronological development screen covers all 1,312 games in 2025–26 plus 155 reconciled current-season games. Simple goal/xG blends did not establish a reliable improvement. Both prospective defense-feature slates now total 23 games; no feature promotion. Corrected historical sources are separate from saved pregame forecasts.

[Experimental team probabilities](outputs/per_game_forecast/team_probability_2026-10-24/README.md) · [Kalshi benchmark: 24 contracts, 12 games](outputs/per_game_forecast/kalshi_benchmark_2026-10-24/README.md). These are separate pregame research releases, not fantasy-model changes.

## Research Goals

- Explore NHL player performance through descriptive statistics
- Identify which player metrics represent repeatable skills
- Determine which metrics have predictive value
- Explore player archetypes and similarities
- Study NCAA-to-NHL player translation
- Develop better measures of player contribution beyond traditional box scores

## Local setup

[Second-machine setup and daily forecast command](docs/LOCAL_SETUP.md).

## November 12 NHL predictions (historical)

[November 12 NHL matchups](outputs/per_game_forecast/frozen/daily_2026-11-12_20261112T184820Z/README.md) —
projected goals, shots, scoring leans and goalie scenarios for the ten remaining pregame games.
[Reading guide](docs/games/README.md).

## What is driving the forecasts?

[November prospective model evidence through November 18](docs/history/november_model_review_2026-11-19/) · [Frozen October feature experiment](https://erinyep.github.io/Rink-Lab-2027/evidence/). The November review confirms the selected NHL-wide SOG and conditional ATOI models; the October experiment remains a separate team-volume feature trial.

## Fantasy roster report — refreshed November 19, 9:26 a.m. ET

[Latest roster alerts and category report](https://erinyep.github.io/Rink-Lab-2027/report/). The public copy contains only displayed report fields; raw ESPN snapshots and credentials stay local.

## Current forecast work

November 19: [12-game pregame release](outputs/per_game_forecast/2026-11-19_20261119T183339Z_pregame_readout.md), official results and MoneyPuck history through November 18, [frozen player/team/goalie bundle](outputs/per_game_forecast/frozen/daily_2026-11-19_20261119T183339Z/), [game outlook](docs/games/index.html), [direct team model](docs/team-model/) and [updated prospective evidence](docs/history/november_model_review_2026-11-19/). No new coefficients or model selection changes were justified.

November 18: [three-game pregame release](outputs/per_game_forecast/2026-11-18_20261118T155931Z_pregame_readout.md), official results and MoneyPuck history through November 17, [frozen player/team/goalie bundle](outputs/per_game_forecast/frozen/daily_2026-11-18_20261118T155931Z/), [game outlook](docs/games/index.html) and [team model](docs/team-model/).

November 16: [two-game pregame release](outputs/per_game_forecast/2026-11-16_20261116T142904Z_pregame_readout.md), [release and coverage details](outputs/per_game_forecast/2026-11-16_20261116T142904Z_pregame_readout.md), updated [game outlook](docs/games/index.html), [direct team goals and probabilities](docs/team-model/README.md) and [fantasy roster/category report](docs/report/index.html). The public projection bundle omits ESPN IDs and fantasy ownership; lineup and goalie scenarios remain provisional.

November 12: [Ten-game pregame release](outputs/per_game_forecast/2026-11-12_20261112T184820Z_pregame_readout.md), [official history through November 11](docs/history/pregame-2026-11-12.md), updated [game outlook](docs/games/index.html), [team model](docs/team-model/README.md) and [Quinn fantasy report](docs/report/index.html). Seattle–Carolina is late-issued and excluded from prospective scoring.

November 11: [Six-game release](outputs/per_game_forecast/2026-11-11_20261111T192535Z_pregame_readout.md) and [scored model results](outputs/per_game_forecast/results_2026-11-11/README.md). The small slate did not support a refit or policy change.

October 24: [12-game frozen release](outputs/per_game_forecast/2026-10-24_20261024T110008Z_pregame_readout.md), fresh inputs through October 23, [continued feature trials](outputs/per_game_forecast/feature_evidence_2026-10-24_v2/README.md), and updated game/fantasy reports. The broader review prioritizes participation/EV-PP opportunity, goalie start/duration and calibrated uncertainty.

October 22: [All 12 games issued pregame](outputs/per_game_forecast/2026-10-22_20261022T204633Z_pregame_readout.md), with fresh ESPN roster/category data and history through October 21. [Frozen feature trials](outputs/per_game_forecast/feature_evidence_2026-10-22/README.md) continue without refitting. The append-only local archive now preserves predictions and actuals versions; the derived scoreboard reports season and rolling 7/30-day errors. All starters remain provisional.

October 20: [Season-to-date model review](outputs/per_game_forecast/season_through_2026-10-19/README.md)
covers 140 final games with explicit saved-forecast gaps. New official PBP,
MoneyPuck shot-quality and public Kalshi source audits support the
[data-source strategy](docs/DATA_SOURCE_STRATEGY.md). A complete
[October 20 pregame slate](outputs/per_game_forecast/2026-10-20_20261020T125723Z_pregame_readout.md)
was issued through the new validated skater/goalie runner. No D-context
coefficient or market blend is promoted.

October 16: [Weekly model performance, player/team inputs and visuals](outputs/per_game_forecast/week_2026-10-12/README.md).
Review covers 32 final October 12–15 games with explicit forecast coverage,
all-category metrics, player/team SOG contribution tables and defense opportunity
proxies. A single command now acquires actuals, re-evaluates issued models and
publishes the review. See [next steps](NEXT_STEPS.md) for pregame automation and
prospective feature-validation priorities.

October 14: [October 13 results and model recommendations](outputs/per_game_forecast/2026-10-13_results_readout.md).
All 16 games checked against October 9-issued default forecasts; 558/575 skater
appearances covered. No October 13 challenger/goalie slate was issued. The
readout separates this evaluation from the pooled October 10/12 five-model
comparison and prioritizes daily issuance, roster coverage and role/usage tests.

October 13: [October 12 night results](outputs/per_game_forecast/2026-10-12_results_readout.md).
Candidate led the two-game shot comparison; default still edges it over the
combined fantasy-rostered sample. Frozen sources and evaluated reading views
are linked in the report, including separately issued goalie forecasts.

October 12: [latest model results and adjustments](outputs/per_game_forecast/recent_results_2026-10-12.md).
The 11-game prospective comparison favors candidate overall, while default
performs better on fantasy-rostered players. All recent completed games and
forecast timing limitations are documented.

October 10: [today's projections and reading guide](outputs/per_game_forecast/README.md).
Five skater models and two goalie scenarios cover all 14 games, with 11 issued
before puck drop and three explicitly labeled late. Stats are cut off before
October 10; availability is timestamped at retrieval.

For October 9, start with the [consolidated results guide](data/processed/forecasts/october_9_review/README.md)
or [forecast status](outputs/per_game_forecast/README.md). The derived reading
folder groups players, team totals and goalies while preserving frozen source runs.

The conditional per-game skater baseline, frozen game comparisons, and seeded
integer simulations are implemented. The live default remains recency-weighted
history; the pooled shot/assist calibration remains experimental. All 65 completed
current-season games through October 8 are archived and reconciled with season
reports. See the
[forecast guide](docs/PER_GAME_FORECAST.md),
[current status and readouts](outputs/per_game_forecast/README.md), and
[next tasks](NEXT_STEPS.md). Separate provisional goalie rates/start shares and
an opponent-shot-volume trial now exist; confirmed starters, chronological goalie
validation, participation and fantasy lineup optimization remain later milestones.
Simulation ranges are provisional, not
calibrated predictive intervals; the October 9 readout records every covered game.
