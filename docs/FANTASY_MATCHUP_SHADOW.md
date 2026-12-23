# Remaining-matchup decision challenger (December 23)

**Question:** what is the marginal value of a legal lineup change versus
holding, given both fantasy teams' remaining games and goalie qualification?
Selected skater/team policies are unchanged. Nothing makes ESPN transactions.

## What the existing report can now tell us

- GAA and SV% are **pending**, not an apparent advantage, without a recorded
  start on both teams. Qualification is provisional until the matchup ends.
- Legal open-slot starts and start/sit swaps now show conditional category deltas
  vs holding. ATOI direction compares candidate vs incumbent or the current
  average for an open slot; the numerical matchup-average change is withheld
  without an exact appearance denominator. Counts assume the player dresses.
- The watchlist remains **watch only** until same-period acquisition, remaining
  budget, legal active and roster slots, drop cost, and effective timing are all
  known. No current-period add is inferred from an unrestricted free agent.
- The standard saved ESPN snapshot has current category scores and current-day
  rosters, but no verified exact rate exposures or whole-matchup future
  forecast set. The frozen daily bundle covers today's games only. Therefore
  the standard report says weekly probabilities withheld. A gap in data is
  not a zero probability.

## Private source acquisition

After a normal authenticated snapshot (no credentials or raw data committed):

```sh
python scripts/acquire_matchup_scenario_inputs.py \
  --snapshot data/raw/espn/snapshots/<current-snapshot> \
  --team-id <your-team-id> \
  --out data/processed/espn/<snapshot>-matchup-inputs.json
```

The script uses the installed espn-api client's matchup/scoring-period map and
the existing roster endpoint for every remaining period. Past/current
scoring-period applied lineups use period-specific mMatchupScore/mScoreboard;
only a unique actual stat split (statSourceId 0, exact scoringPeriodId) is
recorded, never a last-selected player stat split or a projection. It saves
only both sides' sanitized period records. It checks cumulative count totals
against the captured ESPN category scores, and only accepts ATOI minutes and
goalie minutes when candidate units reconcile uniquely with the saved rates.
Count mismatch, missing active GP, partial in-progress actuals, or unknown units
must withhold relevant estimates. Stat IDs 8/26 are identified as uncertain
MIN/TTOI in espn-api, so values are not silently treated as minutes. No live
private ESPN verification was performed during implementation; synthetic source
fixtures test the selection/reconciliation path. Keep these files local. Verify
actual splitter and roster-period behavior on next authenticated refresh.

The resulting input artifact is **not** a complete forecast scenario. It
includes future saved rosters (not guaranteed player appearances) and
`reconciled_current` when supportable; future-game per-player/goalie means,
appearance and starter assumptions must still be acquired and frozen before
building the scenario below.

## Optional complete private scenario

Once real input coverage is established, supply
`scripts/build_today_report.py --matchup-scenario <private.json>` along with the
normal report arguments. Example contract (placeholders, not an actual matchup):

```json
{
  "schema_version": 1,
  "scope": "matchup_remaining",
  "complete": true,
  "date": "YYYY-MM-DD",
  "as_of_utc": "exact snapshot retrieval_completed_at_utc",
  "snapshot_sha256": "SHA-256 of snapshot metadata.json",
  "matchup_period": 12,
  "matchup_end_date": "YYYY-MM-DD",
  "team_ids": {"own": 1, "opponent": 2},
  "goalie_minimum": 3,
  "current": {
    "own": {"G": 8, "A": 10, "SOG": 55, "PPP": 4, "HIT": 18, "PIM": 4, "+/-": 2, "W": 1, "GS": 2,
            "toi_minutes": 240, "skater_appearances": 12, "goals_against": 6, "goalie_minutes": 120, "saves": 60, "shots_against": 66},
    "opponent": {"G": 7, "A": 9, "SOG": 53, "PPP": 2, "HIT": 21, "PIM": 6, "+/-": 3, "W": 1, "GS": 2,
                 "toi_minutes": null, "skater_appearances": null, "goals_against": null, "goalie_minutes": null, "saves": null, "shots_against": null}
  },
  "players": []
}
```

Supply every relevant remaining player-game (both fantasy teams, all remaining
days, including eligible bench alternatives and goalie tandems). Each row
needs unique `id`, NHL `player_id`, `espn_player_id` for current own/opponent
roster identity, `player_name`, `side` (own/opponent), NHL `game_side`
(home/away), `game_id`, `date`, pregame `start_utc` and
`source_as_of_utc`, explicit `active`, `is_goalie`, `eligible` slot names,
and `appearance_probability` (explicit provisional input, never a default).
Skaters need conditional `means` for goals, assists, shots, pp_points,
plus_minus, hits, penalty_minutes, toi_minutes. Goalies need full-start
`shots_against`, `goals_against`, `minutes`, and `home_win_probability`;
their appearance probability is a start share with unrostered residual.
All means and probabilities must be frozen as of the supplied cutoff.
No rows from underway games; no duplicate NHL player-games, incompatible slots
or oversubscribed goalie tandems.

Current own and opponent identities, saved active slots/locks, game IDs,
matchup/goalie minimum, snapshot file digest, additive category scores and
supplied rate totals are checked against the saved report inputs. The
report only publishes a simulation if this contract passes. The producer
must establish complete **future** schedule coverage and eligible lineup plans;
the report cannot prove future participation from a saved snapshot.
A null additive numerator or denominator stays unavailable, not imputed.

## Simulation assumptions & evaluation

6,000 reproducible draws, common random numbers for hold and each action,
one shared Gamma game shock (mean 1, shape 25), Poisson counts, binomial
goal conversion and PPP within total points, simple clipped-normal ice time
(scale 2 minutes), and discrete mutually exclusive goalie starter draws
with shared game winner. These dispersion/correlation assumptions are
**unvalidated shadow research** and are not new selected means. Use prospectively
frozen scenario artifacts to measure calibration and sensitivity before
selecting this challenger. No made-up precision.

Category ratios use summed TOI / skater appearances, GA×60 / goalie minutes,
and saves / shots. Goalie categories are conditional on both drawing the
league minimum; report qualification probabilities and comparable draw
fractions instead of treating unqualified/zero-denominator scenarios as wins.
Joint win/tie/loss probabilities are not calibrated; paired changes are only
shown where both actions have full comparable draw coverage. Bench/add
transactions and projected goalie relief effects remain out of scope until
verified. A roster-only legal action can be compared to holding under identical
random draws, with no external actions. Raw opponent rows and ESPN identifiers
never leave the private scenario/forecast directory; public serialization
only retains category-level aggregates and existing own-player names.

## Automated scenario producer bridge

A user does not have to construct the example JSON manually. The private
source capture now includes ESPN pro-game schedules by scoring period, requiring
all 32 active teams and corroborated home/away records. For a no-game period,
absence of fixtures is usable only with complete team schedule coverage.

Supply already frozen per-date NHL exports with their own hash-verified
`manifest.json`, `player_projections.csv`, `goalie_projections.csv` and
`game_team_coverage.csv`. The producer applies the **existing selected
fantasy category policy** and retains the selected goalie history baseline.
It maps the actual NHL teams and start times within each period; today's means
are **not** repeated into future games.

A separate explicit pregame assumption artifact is also required; it can be
generated by a future availability model or other independently captured
scenario source. It is a manifest and CSV, not hand-entered per-roster scenario
JSON. Its manifest must contain `scope: explicit_pregame_appearance_scenarios`,
`released_at_utc` and SHA-256 for `appearance_assumptions.csv`. The CSV columns:

```csv
game_id,player_id,appearance_probability,source_as_of_utc,source,home_win_probability
```

Appearance is explicit for all players; for goalies it means start share, and
the home-win probability is required, consistent across all goalies in the
same game. No direct NHL or market proxy is silently substituted. The source
as-of must precede the assumption release and game, and the release must be
before the scenario cutoff. Source snapshots, assumptions and manifests remain
private when derived from authenticated data.

```sh
python scripts/prepare_matchup_scenario.py \
  --snapshot data/raw/espn/snapshots/<current-snapshot> \
  --acquired data/processed/espn/<snapshot>-matchup-inputs.json \
  --rules data/raw/espn/snapshots/<rules> \
  --crosswalk data/processed/espn/<current-snapshot>/espn_nhl_crosswalk.csv \
  --bundle <frozen-bundle-for-today> \
  --bundle <frozen-bundle-for-later-game-date> \
  --assumptions <frozen-appearance-assumption-dir> \
  --out data/processed/espn/<snapshot>-prepared-scenario.json
```

Repeat the bundle flag for each needed date. A producer can be invoked even
without future bundles or assumptions, in which case its JSON contains
`status: inputs_incomplete`, coverage counts and machine-readable
`missingness` (no estimates, no complete players array). A `scenario_ready`
file contains the validated scenario contract for `build_today_report.py
--matchup-scenario`. Its separate snapshot timestamp binds current scores to
the ESPN capture, while the scenario cutoff also covers subsequently acquired
rosters, explicit assumptions and frozen projections. Any current active
already-underway game blocks simulation, avoiding double counting live partial
actuals. Future lineup slots are the saved roster assumptions checked against
actual per-period positions and capacities, never optimized silently. Missing
optional bench candidates don't invalidate the hold scenario but are counted
in `optional_missingness`. A ratio exposure that failed reconciliation is
withheld independently; valid counting categories can still be modeled if
the rest of the scenario is complete.

Current live automation does not yet issue future-date player/goalie forecasts
or a calibrated appearance model. The bridge's complete and partial scenarios
are tested with synthetic immutable export files, not invented live values.
An authenticated next run should capture inputs and publish the missingness
rather than report probability estimates until true coverage is available.
