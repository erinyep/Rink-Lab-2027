# Referee context: special-teams shadow challenger

## Question

Does knowing which crew is assigned before puck drop improve predictions of
team power-play opportunities and penalty minutes, and consequently conditional
player PP exposure, power-play points, and PIM? This is a predictive association,
not an assertion that a particular referee caused a call.

## Source and identity

NHL public GameCenter `/v1/gamecenter/{game_id}/right-rail` supplies the two
referees in `gameInfo.referees`, regular-season fixture identity from
`seasonSeries`, and team power-play goals/chances and PIM from
`teamGameStats`. For example the [Dec 21 CAR–VGK game](https://www.nhl.com/scores/htmlreports/20262027/GS020589.HTM)
shows two referees, 2/3 opportunities for CAR/VGK respectively and 6/4 PIM.
The final crew is retrospective data, never evidence that an assignment was
known at issuance. NHL official reports are primary; PuckAPI's
[officials endpoint](https://puckapi.com/docs/get-officials) is an optional
provider-reported fallback for pregame assignments only, explicitly enabled
by `--puckapi-max-calls` and a pre-existing `PUCKAPI_API_KEY`. The endpoint
costs 5 credits per call; defaults to zero calls and never creates accounts or
requests keys. Unknown or mismatched identities, duplicate crew, post-puck
timestamps, and source failures degrade to neutral. No credentials are saved.
The source may publish an assignment very late, or not at all before puck.

All historical acquisition saves a new raw directory (never overwrite)
with SHA-256 manifest, derived rows and missing-game diagnostics. Final
game population is regular season only, official fixture identity and scheduled
puck drop must match. PP goals must be no greater than opportunities; PIM
must be nonnegative integral counts. Team/season fields prevent cross-season
or cross-game joins. The same exact public game IDs are used for both models.

## Reproduce evidence

From the repo root, using the existing forecast requirements, run:

```sh
python scripts/referee_context.py backfill --archive docs/history \
  --out data/processed/forecasts/ref_officials_20261223
python scripts/referee_context.py score \
  --history data/processed/forecasts/ref_officials_20261223/history.json \
  --archive docs/history \
  --out data/processed/forecasts/ref_review_20261223
```

Without `--archive`, supply `--start YYYY-MM-DD --end YYYY-MM-DD` for an
inclusive date range using NHL schedule weeks. Archive mode uses only the
current scored pregame date folders and validates both team and player CSV
hashes; its `--end` is exclusive. Use date ranges for wider prior-season
training; fetching each game costs one NHL public API request. Keep artifacts
locally, not in public Git history.

To capture and issue for an upcoming slate (note actual UTC timestamp
must precede puck drop and issue time must follow capture):

```sh
python scripts/referee_context.py capture-assignments \
  --start YYYY-MM-DD --end YYYY-MM-DD --out data/processed/forecasts/ref_assignments_STAMP
python scripts/referee_context.py issue \
  --history data/processed/forecasts/ref_officials_20261223/history.json \
  --assignments data/processed/forecasts/ref_assignments_STAMP/assignments.json \
  --date YYYY-MM-DD --issue-at YYYY-MM-DDTHH:MM:SSZ \
  --players outputs/per_game_forecast/frozen/BUNDLE/player_projections.csv \
  --out data/processed/forecasts/ref_shadow_STAMP
```

No assignment = factor 1. A source observed before a game but after model
issue is not usable for that issue. Future scheduled game records with no
crew are retained as coverage gaps, not silently treated as neutral *known*
crews. Capture can be repeated in a new directory. The separate NHL
official assignment estimate and existing public forecast snapshot should
be archived together when a true prospective shadow trial begins.

## Method and actual evidence

Fit two regularized linear mean regressions on team-games: baseline includes
team, opponent, home indicator, season; full model adds the average of the two
referees' effects. Ridge penalty shrinks small-sample crew effects toward
zero; hyperparameters are predeclared, not optimized to this holdout. Individual
referees are estimated from pair-level information only, not from who called
specific penalties. Means are lower-bounded; crew/baseline ratio is bounded at
0.7–1.3. Team samples are identical, game date and issue-local date cutoffs are
strict, first 20 history games required, unknown referee levels return neutral.
This is a simple, interpretable partial-pooling baseline with no score or late
game-state features. It does not imply a causal difference and doesn't model
count distributions or PP-minute conversion by penalty type.

As an isolated **retrospective realized-crew diagnostic**, all 86 current scored
games through Dec. 21 were acquired successfully from the official NHL source.
After minimum history and known-crew filters, 58 held-out games (116 team-games)
were available for a daily forward-cutoff analysis. Values are paired mean
absolute errors; lower is better.

| Outcome | Baseline | Crew |
| --- | ---: | ---: |
| Team PP opportunities | 1.26087 | 1.25417 |
| Team PIM | 4.97799 | 4.91942 |
| Conditional skater PPP (2,084 appearances) | 0.16136 | 0.16121 |
| Conditional skater PIM (2,084 appearances) | 0.77091 | 0.77029 |

The skater diagnostic starts with the frozen existing PP opportunity model:
scale its PP minutes by the bounded crew opportunities ratio, hold total TOI
fixed, multiply by that player's frozen PP points per minute, cap PPP at
projected points; scale conditional PIM by bounded team PIM ratio. These rows
only evaluate players who actually played and have usable frozen forecasts;
they do not assess participation or lineup selection. Actual player PP
minutes are not in the postgame scored CSV, so exposure MAE itself is not
measured here. Shots/goals/assists/selected ATOI remain unchanged; converting
additional opportunity into those categories requires demonstrated strength
splits and prospective evaluation. The margins above are tiny and do not
establish improvement; the observed crew is not necessarily the pregame crew.
Do not promote based on this sample.

## Next validation

Capture assignments prospectively with timestamps on game days, track missing
coverage and crew changes, accumulate a paired future cohort with explicit
minimum sample gate agreed by Erin. Extend training to multiple seasons (and
early- and late-season calibration checks); quantify paired game-cluster
uncertainty. Evaluate PP opportunity, actual strength-specific minutes and PPP
count/at-least-one probability separately, including PP1 vs PP2 deployment.
Game-state adjustments belong in live modeling or simulated game-state paths,
not realized final-game inputs to a pregame model. Keep player/team forecast
selection unchanged throughout shadow testing.
