# View the interactive report on GitHub Pages

The published snapshot contains the displayed report fields and CSV downloads.
Credentials, raw ESPN snapshots and local data directories remain excluded.

Pages is now enabled. Reports:

- [All NHL games](https://erinyep.github.io/Rink-Lab-2027/games/)
- [Quinn’s fantasy team](https://erinyep.github.io/Rink-Lab-2027/report/)

For a new repository, enable hosting once at:
https://github.com/erinyep/Rink-Lab-2027/settings/pages

1. Under **Build and deployment**, select **Deploy from a branch**.
2. Select **main**, folder **/docs**, then **Save**.
3. Wait for the Pages deployment, then open:
   https://erinyep.github.io/Rink-Lab-2027/report/

Until Pages is enabled, GitHub shows HTML source. The repository README includes
a static chart preview that GitHub can display directly.

[GitHub Pages publishing documentation](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)

## Publish a new issue

Run the [daily forecast command](LOCAL_SETUP.md#daily-forecasts) with
`--without-espn` for the public NHL slate. Set `public_bundle` to the printed
`Completed daily bundle` path and `team_release` to the printed
`Updated team forecast` path.

```sh
rink-lab.venv/bin/python scripts/export_public_daily_bundle.py --bundle "$public_bundle"
rink-lab.venv/bin/python scripts/build_nhl_outlook.py --bundle "$public_bundle" --out docs/games
cp -R "$team_release/." docs/team-model/
```

For the fantasy page, use the authenticated daily run and set
`fantasy_report` to the directory containing the printed `Today report` HTML.

```sh
rink-lab.venv/bin/python scripts/prepare_github_report.py --report "$fantasy_report"
```

Review `docs/games/`, `docs/team-model/`, `docs/report/`, and the new frozen
export under `outputs/per_game_forecast/frozen/` before committing. GitHub Pages
deploys the reviewed files in `docs/` when they reach `main`.

The [October 17 matchup archive](archive/2026-10-17/games/index.html) and [fantasy report archive](archive/2026-10-17/report/index.html) preserve the earlier snapshot.
