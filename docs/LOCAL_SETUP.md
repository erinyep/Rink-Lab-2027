# Set up a second machine

Use Python 3.12 or newer. The system Python on this Mac is too old for the
project's HTTPS trust-store support. The local `rink-lab.venv` has now been
created and populated; R and the required acquisition packages are available.
Run commands from the repository root.

ESPN read-only access to Micro League (six teams) was refreshed on November 25.
Keep the local `.env` file out of chat and Git when moving between machines.

## What to transfer privately

Copy `.env` from the working machine to this repository's root. It contains
ESPN league settings and session cookies; keep it out of chat and Git. Use
`.env.example` as the field reference if recreating it. Then check the connection:

```sh
rink-lab.venv/bin/python scripts/test_espn_connection.py
```

Optionally transfer `data/raw/` and `data/processed/` from the other machine to
retain frozen forecasts, past evaluations and source snapshots. Git intentionally
does not carry these. Preserve existing timestamped directories; avoid replacing
this machine's newly acquired snapshots. The new machine can rebuild public data,
but cannot recreate old pregame issuances after the games.

## Daily forecasts

Run from the repo root on the morning of the slate, after the previous day's
games are final. With `.env` in place, this command refreshes the NHL, MoneyPuck
and ESPN inputs, validates the slate, and issues skater and goalie projections,
direct team goal and win probabilities, and the ESPN fantasy report. The checked-in
template includes the historical goalie inputs.

```sh
rink-lab.venv/bin/python scripts/run_daily_forecasts.py \
  --date "$(TZ=America/New_York date +%F)" \
  --template-forecast outputs/per_game_forecast/daily_model_template_2026-11-18
```

The final `Completed daily bundle` path contains the skater, team and goalie
CSVs and `nhl_outlook/index.html`. Open the `Updated team forecast` directory
for direct team probabilities and the `Today report` path for the fantasy
report. Each run creates a timestamped issue. Run before the first puck drop
with enough time to finish the full-slate release more than ten minutes before
the first game.

For a rerun, you can supply existing snapshots with `--boxscore-history`,
`--game-history`, `--game-toi`, and `--moneypuck-snapshot` when their cutoffs and
coverage fit the slate. Use `--projected-lineups` with a fresh verified lineup
snapshot when one is available.

Add `--without-espn` for the public NHL issue, which uses unknown injury labels.
To publish that issue and the reviewed fantasy report, follow the
[GitHub Pages steps](GITHUB_PAGES.md#publish-a-new-issue). Use a saved pregame
issue for historical scoring.

The [scheduled GitHub workflow](https://github.com/erinyep/Rink-Lab-2027/actions/workflows/refresh-fantasy-report.yml)
updates the fantasy page. You can also open that workflow and select
**Run workflow** on `main` to refresh the fantasy page on demand.

Phase 1 full-slate publication is manual only: run the same workflow on
`main` with `full_slate=true` (optionally set `date`, and
`include_fantasy=false` for a public-only run). It issues the public slate
separately from the private ESPN report, publishes `docs/games/`,
`docs/team-model/`, the frozen public bundle, the sanitized fantasy report
and `docs/status.json`, and records an empty slate as a successful skip.
The schedule still publishes the fantasy report only until a later phase
is verified and approved. A manual full-slate run first captures NHL.com
projected lineups (including projected goalies, labelled not confirmed)
and passes that snapshot to both issuances; if capture fails or is
partial, the run still publishes with trial lineups and records the
degraded coverage in `docs/status.json` under
`surfaces.public.lineup_inputs`.

Phase 3 postgame scoring (implemented, not yet merged) is a separate
workflow, `.github/workflows/postgame-scoring.yml`: it runs each morning
at 13:17 UTC (08:17 EST / 09:17 EDT) for yesterday Eastern, or manually
via **Run workflow** with an optional `date`. It scores the latest saved
pregame frozen bundle for that date against official final boxscores and
publishes `docs/history/postgame_<date>/` plus the postgame index and
scoreboard. Dates without a saved bundle record actuals only; forecasts
are never reconstructed. Locally, the pieces are
`scripts/postgame_scoring.py` (plan/acquire/summarize/scoreboard),
`scripts/complete_fantasy_game_stats.py`, and
`scripts/evaluate_public_daily.py`.

## Rebuild from a fresh checkout

With `uv` installed:

```sh
uv venv --python 3.12 rink-lab.venv
uv pip install --python rink-lab.venv/bin/python \
  -r requirements-forecast.txt -r requirements-espn.txt
```

Run `Rscript R/analysis/00_refresh_fantasy_snapshots.R <season>` for each season
in `config/per_game_forecast.json` (20212022 through 20262027), then:

```sh
rink-lab.venv/bin/python scripts/build_per_game_forecast.py
rink-lab.venv/bin/python -m unittest discover -s tests
```

Use the newly printed template path when invoking the daily runner. Rebuilding
uses current source corrections; it does not restore the other machine's issued
forecast history. See [ESPN connection](ESPN_CONNECTION.md) and
[NHL acquisition](NHL_ACQUISITION.md) for source and validation details.

Both issuance runners now register finalized predictions in the append-only local
`data/processed/prediction_history/` archive. After evaluating a new actuals vintage,
run `scripts/update_prediction_history.py --review <season-review> --bundle <latest-issued-bundle> --out <new-scoreboard-directory>`.
This preserves previous result vintages and produces season/7-day/30-day count-error metrics.
