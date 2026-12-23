# Rink Lab game surprise and human-context research

Research question: do the frozen winner probabilities describe observed surprise frequency, are goal-total/differential residuals well calibrated, and can publicly observable contextual variables improve out-of-sample uncertainty estimates?

## Reproduce

```bash
python scripts/publish_surprise_review.py
python scripts/publish_surprise_review.py --context-log path/to/public_context.jsonl \
  --out-dir docs/surprise
python scripts/publish_surprise_review.py --pregame-csv docs/team-model/team_win_probabilities.csv \
  --context-log path/to/public_context.jsonl --out-dir docs/surprise
```

The first command reads only current date-level scored postgame archives under `docs/history`, verifies the hashes of the team, winner-score and late-game tables, and writes `docs/surprise/index.html` and `review.json`. No archived report is modified. The optional pregame command also writes `pregame.json` using already-issued team probabilities, not an independently reconstructed forecast. Do not use it to backfill historical pregame snapshots. Freeze that output with its associated issue before puck drop when collecting prospective evidence. The current offseason/holiday snapshot is postgame-only by design. No credentials or ESPN data flow through this path.

Game winner surprise = negative natural log of the probability given to the actual winner. Upsets exclude exact 50/50 forecasts, use favorite probability intervals [50%,60%), [60%,70%), [70%,80%), and [80%,100%]. Slate-level tail probability uses an exact Poisson-binomial calculation, under conditional independence (an approximation: common schedule/environment factors may create dependence). A 12% tail is neither impossibility nor evidence of bias. Total and home-margin errors use official scoring goals, not the administrative deciding shootout goal. The win outcome uses the official final score. Report missing dates without imputing their schedule, and report late and no-forecast games separately. The tracker does not attribute any result to personal, psychological or social causes.

## Public context event log (optional JSON Lines)

Each row is a structured observation for one target game; exact fields:

| Field | Definition |
|---|---|
| game_id | ten-digit NHL regular-season game ID, as string |
| team | team abbreviation, or BOTH |
| event_type | rest_days, travel_km, time_zones_crossed, injury_return, confirmed_scratch, coach_change, trade, line_change, team_announcement, unknown_context |
| status | confirmed, projected, unknown (never a rumor) |
| value | nonnegative number for rest/travel/time zone counts; boolean for event occurrence; null only for unknown |
| known_at_utc | timestamp public evidence became available, with UTC offset |
| retrieved_at_utc | timestamp actually captured by the pipeline, with UTC offset |
| source_url | canonical HTTPS public evidence URL without credentials/query/fragment |

Only capture observations from official schedule/team releases or credible direct public reporting. For schedule-derived rest, label days between dates minus one as off days, and record that calculation in the evidence methodology. For travel/time zones, use venue coordinates and time zones as published and known before issuance; a straight-line distance is an approximation, not a claim about actual itinerary. Leave values unknown if data are missing. Do not turn unverified absence into false. Confirmed roster/coach changes or team announcements are structured boolean observations, not free-text reasons or personal details. Do not record private family or locker-room speculation. The twice-timestamped evidence must predate both issue and puck drop where available; a date on an article does not prove it was ingested at forecast time. Latest eligible observation per event/team wins. The optional log is intentionally not prefilled with retrospective events or artificial examples.

Calendar offsets for Christmas, U.S. and Canadian Thanksgiving and New Year's Day are deterministic, not a claim about the schedule, travel, religious observance, private circumstances or an individual player's motivation. The diagnostic strata compare observed and unobserved context separately, with missingness and group sample sizes. Do not interpret exposed vs unexposed comparisons causally: team strength, travel, injuries and schedule confound them. Collect across multiple seasons and pre-register the comparison before treating a difference as predictive.

## Exploratory volatility challengers

A shrinkage challenger tests a fixed grid of weights towards 50/50, choosing the weight by earlier-date log loss only. A second challenger constructs 80% score-total and home-margin intervals by the finite-sample upper quantile of earlier absolute residuals. Compare with an approximate independent-Poisson normal radius; it is a reference, not a claim that goals are normally distributed. Clip total lower bound to zero. At least 30 earlier games and five earlier dates are required with a full calendar-day buffer. Evaluate on identical later-date rows, report Brier/log loss and empirical coverage plus mean width; never treat a wider interval as better solely because coverage increases.

The current 13-date review (through Dec 21) is descriptive: 33 upsets in 86 non-tied forecasts versus 36.17 expected. Dec 21 saw 4 upsets in 5 games; its probability of at least 4 under the fixed forecast independence approximation was 11.8%. The date-blocked shadow cohort was 49 games. Shrinkage selected zero, so Brier/log loss were unchanged; the total and margin residual intervals increased both coverage and width. These exploratory computations are **not prospective validation** and the sample is too small to isolate holiday effects. Do not promote a challenger based on this exercise. Begin shadow forecasts prospectively, freeze them, compare same-game performance on a predeclared holdout, report uncertainty and evaluate calibration by context stratum once adequate data exist.

A future postgame workflow can call `write_review(history_dir, out_dir)` after saving scorecards; public pregame workflow can call `pregame_shadow(...)` only for a fresh frozen release. If the report is generated outside an automated workflow, its date is the last saved scorecard, not today's date.


## December 22 scorecard update

97 scored games, 39 observed upsets vs 40.91 expected. Shadow historical cohort now 60 games; winner shrinkage still selects zero. The dashboard is rebuilt after the postgame scorer; selected team probabilities are unchanged.
