# Rink Lab — Next Steps

## December 23 — execution, uncertainty, officiating and fantasy research

- Reliability: PR #19 merged. Market comparisons now respect capture-manifest exclusion (Dec. 21 four late quotes remain reference-only); the December 22 manually scored official archive adds 11 clean pairs for **39/60**, direct Brier .23742 vs de-vigged market .25137 and 75/25 blend .24044. No promotion. Final scorecard hashes now include completed scorecard and market outputs. Independent watchdog workflow and off-day/fantasy-only refresh code added; unattended GitHub runs and authenticated ESPN remain to verify.
- December 22: existing immutable 11-game pregame bundle scored from all 11 official final boxscores and scoring summaries, using the existing postgame commands. Raw direct 5/11 correct, Brier .26388; 396 scored skater appearances, 18 selected nonparticipants. No historical forecasts reconstructed. Date-level archive and aggregate scoreboard regenerated, exact output blob hashes verified. Total direct cohort now 97 games, 58 favorites correct (.59794), Brier .23781.
- Game volatility: PR #18 merged. [Surprise dashboard](docs/surprise/index.html) distinguishes 39 observed underdog wins from 40.91 expected over 97 games. Dec. 22 six upsets vs 4.73 expected; Wild–Kings winner probability ~40%, but total goals 12 vs mean 5.84 and margin error -6.60. No claim about private causes. Date-blocked 60-game retrospective challenger did not improve winner shrinkage (weight zero); empirical 80% residual intervals improve coverage but widen. Freeze shadow intervals separately before puck drop and regenerate public surprise review after scorecards. Deterministic holiday context and strict public-event timestamp log implemented; schedule/travel/roster context capture and separate out-of-sample comparison still require sufficient data.
- Referees: PR #20 merged. 86/86 historical official crews acquired; 58 daily-forward held-out realized crews yielded tiny MAE changes (PP opportunities 1.26087→1.25417, PIM 4.97799→4.91942; 2,084 player-game PPP .16136→.16121, player PIM .77091→.77029). This is retrospective, not pregame evidence. Keep crew effects partially pooled, neutral if no assignment. No metered fallback enabled by default. PR #23 merged: independent scheduled referee shadow publishes separately versioned pre-puck artifacts with source hashes, bounded history cache and neutral missing-crew rows; no selected re-issue. Live CI and subsequent prospective evaluation pending.
- Fantasy: PR #21 merged. GAA/SV% pending with no valid denominator, ATOI direction and legal start/sit deltas, joint simulation with exposure-weighted rates and correlated game scenarios, private ESPN future-roster/denominator acquisition. Withhold weekly probabilities if whole-matchup inputs, eligibility or exposures are unverified. PR #24 adds a private scenario producer reconciling saved roster periods, NHL fixtures, verified exposures, frozen future per-game projections and explicit appearance/start assumptions. The workflow prepares this or sanitized input-missingness, without imputing future probabilities. Live authenticated acquisition and frozen future-game forecasts/appearance assumptions are still required before weekly probabilities can be used; no roster transactions or selected-policy changes.
- Acceptance for next game day (Dec. 26): verify fresh public/fantasy manifests and 100% eligible pre-puck archive coverage (including matinee), NHL lineup/PuckAPI fallback capture source status, confirmed skater and goalie coverage, referee shadow assignment timestamps and source completeness, and scoreboard/volatility update after final games. An off-day refresh should publish current fantasy totals without creating a slate. Continue sample-gated prospective calibration and evaluate category-win forecasts before promoting any challenger.


## December 21 — slate-aware publication watchdog (issue #13, PR for review)

- Early-slate guard: `resolve-mode` now accepts the official first puck drop (`--first-puck-drop-et`, configurable `--warning-lead-minutes`, default 90). When first puck is before noon ET, pre-10 scheduled crons at/after the 06:00 ET floor publish as `scheduled_early_slate` instead of skipping as wrong-season (Dec. 20 first puck was 08:00 ET; the fixed 10:15 primary could not cover it). Ordinary/afternoon slates keep 10:15 timing and fresher lineups; unknown schedule (source failure) preserves ordinary guard behaviour and never blocks the primary. Already-published no-op, catch-up, backup, and manual dispatch are unchanged; frozen bundles are never overwritten and missing lineups still degrade, not block.
- Watchdog audit: `scripts/publication_watchdog.py` read-only classification of `docs/status.json` vs the official schedule — `published`, `no_games`, `waiting`, `missing_warning` (inside the 90-minute lead), `missing_late`, `late_games`, `partial_public_fantasy_stale` (fantasy flagged separately, never a reason to re-issue a frozen bundle), `source_failure` (distinguished from confirmed missing), plus stale-status, early-slate, and minutes-to-first-puck fields. Emits GitHub warning/error annotations; `--fail-on-alert` for CI use.
- Workflow (requires web-editor application; GitHub App lacks Workflows permission): add early crons 11:15/12:15/13:15 UTC (06:15–08:15 EST), a degraded-safe pre-resolve schedule fetch passing first puck drop to `resolve-mode`, and the watchdog tests in the full-slate test step. Prepared file must be diff-verified before merge.
- Acceptance still open: two consecutive unattended game days including an early slate with all eligible games archived before puck drop. Selected model unchanged; challengers remain challenger-only.

## December 21 — paired prospective winner-model comparisons

- Implemented review question: do calibration, player-sum, goal-history, walk-forward refitting or fixed market blends improve on the selected raw direct-team model on identical future games?
- `src/fantasy/challenger_review.py` now runs from the existing postgame scoreboard command. `docs/history/postgame_scoreboard.json` gains `challenger_comparisons`: baseline/challenger Brier, log loss and pick accuracy, paired deltas, game IDs/date range, and deterministic 4,000-draw game-level bootstrap 95% intervals. Pick comparisons omit 50/50 ties on either side and expose the smaller denominator.
- Each current scored date contributes once; older releases, vintage subfolders, pending and actuals-only dates do not count. Missing challenger games are not imputed. Duplicate game/model keys, inconsistent market reference losses and changed archived loss-file hashes fail validation. Missing historical loss files are reported as coverage gaps.
- Historical results remain descriptive. The new non-market prospective window begins December 21, 2026. Preserve the pre-registered market trial's December 16 start and 60 paired-game blend gate, including its already accrued games. Other minimum sample thresholds require Erin's approval. Report the >=0.005 Brier improvement/no log-loss-regression criterion separately from sample sufficiency; no model is automatically promoted or refitted by this report.
- Intervals are exploratory, not sequentially valid or adjusted for multiple challenger comparisons; repeated weekly looks do not establish a promotion decision. Next validation: accumulate paired future games, inspect losses and intervals, and review sample adequacy before any selected-policy change. No historical forecasts or market prices are reconstructed.

## December 21 — prioritized follow-up investigations (requested)

1. **Publication reliability — highest impact, moderate effort.** December 17 lost eight completed games with no saved forecast; December 19's late release excluded two games. Investigate actual cron arrival versus intended time, source readiness and first-puck-drop coverage. Next validation: two consecutive unattended game days, including an early slate, with every eligible game archived before start; design a pre-puck-drop missing/stale-artifact alert and separately report public/fantasy surface failures. Keep the existing status-gated backups and audit their actual outcomes.
2. **Availability, lineup/goalie coverage and TOI fallback — high impact, moderate effort.** The December 20 release had projected lineup/goalie inputs for only 4/18 teams; public injury availability was disabled. The December 17 fallback estimates EV/PP/SH TOI splits from historical shares. Next validation: compare fallback splits against exact official splits when available; stratify player and starter errors by source freshness, degraded/covered lineup status, confirmed/projected goalie status and fallback use. Classify injured/inactive/healthy-scratch nonparticipants separately from conditional forecast errors. Treat line-combination effects as hypotheses until timestamped inputs support an out-of-sample test.

## December 19 — Walk-forward refit challenger for direct team model

- Why coefficients were frozen through 2026-10-26: training was a manual one-off (`scripts/train_team_goal_model.py`) producing a frozen release daily issuance loads; feature inputs update daily, coefficients never refit. No automation was ever wired to retrain.
- Change: issuance now also refits the same frozen specification (`goal_xg_home_rest`, no reselection) on expanding history through yesterday (`src/fantasy/walk_forward.py`), emitting `walkforward_*` challenger columns in `team_win_probabilities.csv`, degraded-safe (failure labelled, selected issuance untouched). Postgame scoring scores `walkforward_refit_challenger` paired on identical games with a training-leakage guard.
- Promotion: challenger only. Compare prospectively vs frozen direct; promote only on the pre-registered margin (Brier >=0.005 better, no log-loss regression) over a paired sample Erin approves. Selected raw direct unchanged until then.

## December 17 — NHL Stats API TOI outage fallback

- Diagnosis: `api.nhle.com/stats/rest/en/skater/timeonice` began returning HTTP 400 `Unsupported request (SEASON/GAME_TYPE/GAME_DATE)` for every query form, failing runs #85/#86/#89 in `acquire_game_toi.py` and blocking both surfaces.
- Fix: probe the Stats API first; if unavailable and a boxscore snapshot is supplied, build TOI from official boxscores — exact total TOI/shifts, EV/PP/SH splits estimated from each player's component shares in the most recent saved TOI snapshot (position-group shares otherwise), labelled `degraded_fallback`/`component_splits_estimated` in the manifest. Cutoff safety preserved (final games before target date only); population validation against boxscores still enforced.
- Follow-up: if the Stats API stays down, derive exact strength splits from shift charts + play-by-play situation codes, or re-probe the API periodically; estimated splits should not become the silent default.

## December 16 — Kalshi benchmark capture in CI + win-model selector + 60-game gate (implemented, not yet merged)

- `scripts/capture_kalshi_benchmark.py` runs after the public forecast freezes: KXNHLGAME-only snapshot via `scripts/snapshot_kalshi_hockey.py` (bounded timeout/retries), exact-fixture mapping shared with the strict manual mapper (`src/fantasy/kalshi_benchmark.py`), per-game quarantine for missing/ambiguous/live/rule-changed quotes, frozen public-safe artifacts under `docs/history/kalshi_benchmark_<date>/` (timestamped suffix on rerun, never overwrite), and capture status in `docs/status.json` (`surfaces.public.market_benchmark`). Degraded-safe: any Kalshi failure records a degraded status and exits 0; slate publication never blocks. Workflow step requires web-editor application (GitHub App lacks Workflows permission).
- Postgame paired scoring joins the frozen benchmark with final outcomes and player-sum probabilities on identical games only: market midpoint, de-vigged market, direct, calibrated, goal-history, player-sum, fixed 75/25 and 50/50 direct/de-vigged blends (Brier/log-loss/favorite accuracy, games always shown) in the scorecard, `market_paired_scores.csv`, and the cumulative scoreboard. A date with no benchmark contributes no market score; historical prices are never backfilled.
- Public games page gains a win-model selector (direct-team selected; calibrated, player-sum, and de-vigged market consensus challengers/benchmark) fed by `build_nhl_outlook.py --team-model-dir/--market-odds-csv/--market-benchmark-dir`; missing market data shows unavailable per game. Market odds capture moves before public staging in the workflow so the consensus is available to both surfaces without a second API call.
- Promotion gate lowered from ~100 to **60 paired games** (pre-registered margin unchanged: blend Brier better than direct by >=0.005 with no log-loss regression). No blend is fitted or promoted by this change.
- Verify after merge + workflow application: next dispatch's `docs/status.json` shows `market_benchmark` captured/partial/degraded with mapped/total counts, the benchmark artifact is in the same commit, the games page selector shows all four models (market unavailable if capture degraded), and the next postgame scorecard includes the paired market section.

## December 16 — afternoon backup crons + early catch-up floor (implemented, not yet merged)

- Diagnosis: GitHub delivered the Dec. 16 scheduled runs ~14 hours late; catch-ups at 02:22/02:41 ET failed in `finalize_daily_bundle.py` (prior-day boxscores incomplete) and, with only three crons, no daytime attempt remained. A manual rescue dispatch published 11:47 AM ET.
- Fix: seven hourly crons 14:15–20:15 UTC (EST: 09:15 wrong-season skip, 10:15 primary, 11:15 AM–3:15 PM status-gated backups; EDT: 10:15 primary, 11:15 AM–4:15 PM backups). Legitimate catch-up crons are now primary through primary+5 for the current offset. A legitimate catch-up arriving before 06:00 ET skips cleanly (`scheduled_skip_too_early_catchup`) instead of issuing into incomplete prior-day data; later crons remain attempts. Primary status gate, wrong-season skip, and manual dispatch unchanged.
- Verify after merge: Phase 2 acceptance remains two consecutive unattended scheduled game days; overnight arrivals before 06:00 ET should log the too-early skip, and the first arrival at/after 06:00 ET (or daytime backup) should publish.

## December 15 — team context in streamer ranking (implemented, not yet merged)

- Motivation: the Dec. 14 streamer pick (Ryan Nugent-Hopkins) was made from a watchlist sorted only by slot fit, expected PP points and assists. Team win likelihood/expected goals existed in the same issuance (direct-team MoneyPuck-xG release; player-sum team means in the frozen bundle) but were never joined onto streamer rows. Note EDM was still a slight direct-model favorite at MTL (51.5%), so context would not have vetoed that pick; the fix is visibility plus a bounded adjustment, not hindsight.
- `src/fantasy/team_context.py` joins `team_win_probability`, `team_expected_goals`, `opponent_expected_goals`, `team_context_source` onto streamer rows — direct-team release preferred (`--team-context-dir` or sibling `team_context_<bundle>/`), else frozen player-sum challenger labelled as such. Ranking uses bounded challenger columns (factor `1 + 0.6*(p-0.5)`, clipped 0.85–1.15) for goals/assists/PP points; selected forecasts unchanged. Missing context degrades to neutral, never blocks.
- Kalshi/DraftKings remain benchmarks, not inputs: Kalshi capture-in-CI was then plan-only with a paired-game promotion gate (since lowered to 60; see Dec. 16 entry below). The Odds API is now an optional degraded-safe capture (`scripts/snapshot_market_odds.py`): one daily h2h+totals call across us,eu regions (4 credits/day; free Starter 500/mo is ample), de-vigged median consensus plus Pinnacle/DraftKings display columns and total line via `src/fantasy/market_odds.py`, joined display-only with `--market-odds-csv`. Key only from `ODDS_API_KEY` env/local `.env`/CI secret; no key or fetch failure skips gracefully (exit 0). No signup/payment/scraping; wiring capture into CI still needs a workflow edit (web-editor) plus Erin adding the secret.
- Verify after merge: next dispatch's `streamer_watchlist.csv`/report shows team win %/xG columns and `team_context_source`; score challenger vs selected streamer columns prospectively before any promotion. Workflow unchanged — to prefer direct-team context in CI, a later workflow edit can pass the public issuance's team release via `--team-context-dir` (web-editor application required).

## December 14 — scheduled-guard catch-up (implemented, not yet merged)

- Diagnosis: GitHub delivered this repo's scheduled runs 14–17 hours late Dec. 9–13, so legitimate 10:15/11:15 ET primary/backup crons arrived after midnight ET the next day and the Phase 2 guard's pre-10 branch discarded them as wrong-season, losing Dec. 13 entirely. Workflows were enabled and crons correct; no GitHub incident explained the delay.
- Fix: the workflow passes the triggering cron (`github.event.schedule`) to `resolve-mode --schedule-cron`. A pre-10 ET arrival from a legitimate primary/backup cron for the current UTC offset (EST 15:15/16:15 UTC; EDT 14:15/15:15 UTC) now publishes Eastern today as `scheduled_catchup` when today is unpublished, and no-ops when today is already published. The wrong-season cron still skips pre-10, so normal days keep 10:15 timing and fresher lineups. Unknown/malformed cron context keeps the old skip.
- The 10 a.m. primary branch is now gated on `docs/status.json` too (`scheduled_primary_noop_already_published`), so an early manual/rescue publish is never duplicated by an on-time scheduled primary. Manual dispatch is unchanged; no schedule change; merging does not publish (push trigger remains removed).
- Verify after merge: Phase 2 acceptance is still two consecutive scheduled game days publishing unattended; a catch-up publish records `mode=full_slate_scheduled_catchup` in `docs/status.json`. Note an overnight catch-up issues with whatever lineup capture is available then — degraded-safe as before.

## December 8 — Phase 2 full-slate scheduling (implemented, not yet merged)

- Erin approved Phase 2 scheduling on Dec 8 after Phase 1 manual dispatches (Dec 7/8), projected-lineup capture, and Phase 3 postgame scoring verified. Merging this change is what turns the pregame schedule on; manual dispatch remains available.
- Daily schedule targets ~10:15 AM ET primary (late enough to capture morning fantasy moves, well before typical 7 PM puck drop) with an ~11:15 AM ET backup. GitHub cron is UTC-only, so the workflow registers 14:15/15:15/16:15 UTC and `scripts/full_slate.py resolve-mode` resolves by the Eastern clock: 10:15 ET = 15:15 UTC in EST / 14:15 UTC in EDT; 11:15 ET = 16:15 UTC in EST / 15:15 UTC in EDT. The wrong-season cron lands at 09:15 ET and is skipped, or 12:15 ET in summer where it falls into the backup branch. A primary delayed past 11:00 ET also lands in the backup branch and still publishes if nothing has.
- Backup guard: a backup-branch run proceeds only when `docs/status.json` does not already record today's date with the public surface `published` or `skipped_no_games`; otherwise it is a verified no-op. A partial failure that published the public slate suppresses the backup rather than issuing a second frozen bundle; the failed fantasy surface remains visible in status and that run exits non-zero.
- Scheduled runs now do the full slate plus fantasy (public `--without-espn` issuance with team context and projected-lineup capture, private ESPN fantasy report, two-issuance privacy boundary unchanged), replacing the old 11:17 UTC fantasy-only cron. The push trigger is removed so merging a workflow change never publishes; unsupported events fail closed in `resolve-mode`. Empty-slate days remain a successful `skipped_no_games` skip, frozen bundles are never overwritten, and `docs/status.json` `mode` now records the trigger (`full_slate_scheduled_primary`, `full_slate_scheduled_backup`, or `full_slate_manual_dispatch`).
- Dec 9 interaction: a manual dispatch was already planned for Dec 9 ~10:30 AM ET. If this merges before then, the scheduled primary publishes first and the manual check must skip when status already shows Dec 9; if the primary misses, the manual dispatch acts as the backup. Concurrency serialization plus the status guard make double-dispatch safe; an explicit manual rerun can still issue a new preserved frozen bundle by design.
- Verify after merge: first scheduled primary publishes before puck drop with `mode=full_slate_scheduled_primary` and populated `lineup_inputs`; the backup run the same day is a no-op; an empty-slate day records `skipped_no_games`. Acceptance per plan: two consecutive scheduled game days publish unattended, including one early slate.

## December 8 — Phase 3 postgame build fix (implemented, not yet merged)

- First postgame dispatch (run #1, scoring Dec 7) failed instantly at Build scorecard: `complete_fantasy_game_stats.py` imported `truststore` unconditionally, but it was declared only in `requirements-espn.txt` while the postgame workflow installs only `requirements-forecast.txt` (the refresh workflow installs both, masking it). Plan and boxscore acquisition had passed; nothing published.
- Fix: `truststore` is now declared in `requirements-forecast.txt` (forecast/postgame scripts import it), and `complete_fantasy_game_stats.py` falls back to the default SSL context when truststore is absent, mirroring `postgame_scoring.py`/`full_slate.py`.
- Build scorecard sub-commands (complete-actuals, evaluate) now emit a safe `::error::` summary on failure — stage, exit code, exception class, source basename:line — instead of failing silently behind a suppressed log, following the refresh workflow pattern. Raw logs remain suppressed.
- Regression tests cover the dependency contract, the exact complete-actuals invocation/output-line contract with truststore forced absent, safe-summary redaction, and the workflow wrapping.
- Verify after merge: redispatch `date=2026-12-07`; expect the Dec 7 scorecard near Brier direct 0.222 / calibrated 0.202 / goal-history 0.200, SOG MAE 0.958, TOI MAE 2.261, coverage 132/144, starter Brier 0.515.

## December 8 — Phase 3 postgame scoring automation (implemented, not yet merged)

- New separate workflow `.github/workflows/postgame-scoring.yml`: manual dispatch with a `date` input (blank = yesterday Eastern) plus a morning-after schedule at 13:17 UTC (08:17 EST / 09:17 EDT; GitHub cron is UTC-only, so the Eastern clock shifts across DST while the target date stays yesterday Eastern). Main-branch guard, contents-write only, serialized concurrency. The pregame Phase 2 schedule is unchanged and still unapproved.
- `scripts/postgame_scoring.py` discovers the latest saved pregame frozen bundle for the target date (earlier same-date issues are preserved and listed, not scored), acquires only that date's official final boxscores, enriches actuals with `complete_fantasy_game_stats.py`, and scores with `evaluate_public_daily.py`: team Brier/log-loss (raw direct selected; calibrated and goal-history challengers), skater MAE/bias by category and model, coverage (selected nonparticipants, played-not-selected), and goalie starter Brier (provisional shares plus the projected-blend challenger when the bundle carries blend columns).
- No saved bundle records `no_saved_forecast` (actuals only, never reconstructed); an empty slate records `skipped_no_games`; unfinished/postponed games record `pending_games` and are not scored as finals. Source failure fails the run without publishing a partial scorecard.
- `docs/team-model/` is overwritten by the next issue, so the planner recovers the target date's team release from git history when the working copy has moved on; if unrecoverable, skater/goalie/player-sum scoring still publishes and `team_model_status` records the gap.
- Publishes `docs/history/postgame_<date>/` (`scorecard.json`, `README.md` summary, evaluation CSVs/HTML) plus `docs/history/postgame_index.json` and a game-weighted season/rolling-7/30-day `postgame_scoreboard.json`, in one allowlisted commit with rebase-before-push. Reruns are idempotent; a corrected actuals vintage preserves the superseded scorecard under `vintages/<hash>/`. Public NHL data only; no ESPN/fantasy detail.
- Bridges the `evaluate_public_daily.py` policy effective-date gap for legacy public exports and records the effective-date fields in new exports. Also fixes `full_slate.py build-status` dropping `lineup_inputs` from `docs/status.json`.
- Verify after merge: manual dispatch with `date=2026-12-07` should publish the Dec 7 scorecard (favorites 3/4; Brier direct ~0.222, calibrated ~0.202, goal-history ~0.200; SOG MAE ~0.958; TOI MAE ~2.261; coverage 132/144; starter Brier ~0.515 — official-pipeline numbers may differ slightly from the ad hoc boxscore scoring; investigate material differences). Then confirm the next scheduled morning run scores the prior date unattended.

## December 8 — projected lineup/goalie inputs for automated issue (implemented, not yet merged)

- Motivation: the December 7 hosted full-slate issue ran without projected-lineup or projected-goalie inputs (skater coverage 132/144, every team `unconfirmed_12F_6D_trial`, all goalie starters `not_confirmed`, starter Brier 0.515), unlike the manual December 1 issue (15/18 teams covered).
- In manual full-slate mode only, the workflow now captures NHL.com projected lineups first (`snapshot_nhl_lineups.py --allow-empty`) and passes the same verified snapshot to both the public `--without-espn` issuance and the private fantasy issuance for consistency; sanitization and the two-issuance privacy boundary are unchanged. Scheduled/push runs keep fantasy-only behaviour and do not capture lineups; no schedule change.
- Capture is degraded-safe: source-unavailable, ambiguous-name, and roster-identity failures quarantine only the affected team, and total capture failure still publishes with trial lineups. `docs/status.json` (schema v2) records capture status, teams with projected lineup/goalie out of teams total, degraded teams, source and capture time under `surfaces.public.lineup_inputs`. Goalies remain projected, not confirmed.
- Goalie outputs add starter-blend challenger columns (`start_share_projected_blend_trial` plus wins/saves scenario columns and `starter_blend_trial_status`): a unique eligible NHL-projected goalie receives 0.5 plus half the historical-share mass, others keep half their historical share, following the December 7 exploratory trial design. Ambiguous or ineligible projections are quarantined (blend columns null). `start_share_provisional` remains the selected scenario; the blend is prospective-test only until scored.
- Verify after merge: manual dispatch on a game day, check `lineup_inputs` coverage in `docs/status.json`, `published_projected_not_confirmed` lineup status in the frozen bundle, and blend coverage in the goalie manifest. Prospective validation: lineup/goalie coverage %, starter multiclass Brier (blend vs provisional), and SOG/TOI MAE on matched skaters, scored only from saved pregame issues.


## December 7 — Phase 1 full-slate automation (implemented, not yet merged)

- Extended the existing fantasy-refresh workflow behind manual dispatch inputs (`date`, `full_slate`, `include_fantasy`). Scheduled runs keep the existing fantasy-only behaviour and schedule; no schedule change is included in this phase.
- A manual full-slate run checks the NHL schedule first (an empty slate records a dated `docs/status.json` and succeeds as a skip), issues the public slate separately with `--without-espn` and team context, stages and scans `docs/games/`, `docs/team-model/` and the frozen public bundle, and runs the existing private ESPN fantasy path with its coverage and sanitization guards.
- Public and fantasy failures are separated: successful surfaces and `docs/status.json` are published in one allowlisted commit, then the run fails visibly if a requested surface failed. Frozen bundles are never overwritten.
- Next after merge: manually dispatch on a game day from `main`, verify all three surfaces plus status, dispatch an empty-slate date, and compare the hosted public issue with a local `--without-espn` run before considering any schedule change (Phase 2).

## December 7 — source refresh and starter forecast review

- Refreshed local MoneyPuck team and unblocked-shot snapshots through December 6 and acquired 481 official NHL finals. The shot download contains 40,104 unblocked events. Existing SOG reconciliation quarantines 190 games for shot-quality aggregates. Credit MoneyPuck.com for the downloaded data.
- Captured Kalshi open markets at 8:08 a.m. Eastern. The December 7 event tickers included eight two-sided winner contracts across four events. The local quote snapshot awaits fixture mapping. The latest published mapped benchmark is [November 29](docs/history/kalshi_benchmark_2026-11-29_1616/).
- Added an optional pregame collector for DraftKings odds and PrizePicks lines through The Odds API. Fixture tests cover pregame filtering, provider fields and secret-free errors. Live quotes require a configured key. [NHL odds setup](docs/DATA_SOURCE_STRATEGY.md#draftkings-and-prizepicks-nhl-snapshots).
- Re-scored the saved December 1 public issue on nine games and 323 matched skater appearances. Calibrated-opponent SOG scored 0.983 MAE versus 1.007 for default. Usage-only TOI scored 2.132 minutes MAE versus 2.337. The November team-winner review remains the larger comparison, with goal-history Brier 0.244 versus 0.247 for the direct model on the same 116 games. [November review](docs/history/november_model_review_2026-12-01/).
- In an exploratory starter trial, give the single NHL-projected goalie half the probability mass and distribute the other half using the existing historical shares. Among 56 November team-games with a unique eligible projected goalie and a known starter, that goalie started 45 times and the blend reduced multiclass Brier from 0.484 to 0.310. On December 1 it reduced Brier from 0.394 to 0.169 across 15 eligible team-games. Test the fixed rule on future slates, report coverage, and audit the goalie minutes assumption separately using official time on ice.

## December 1 — full refresh, model review, and tonight’s slate

- Refreshed official NHL summary, TOI, schedule, game history, play-by-play, MoneyPuck shots, roster identities, and projected-lineup inputs. Official history now covers **435 final games through Nov. 30**; all **15,659 positive-TOI skater rows** reconcile to boxscores with no join discrepancies. Five source goalie rows still fail `SA = SV + GA` and remain flagged rather than repaired. MoneyPuck provides 36,272 unblocked shots; 177 games remain quarantined under the existing source-quality checks. Six play-by-play team-game SOG disagreements remain visible in their audit.
- Built and validated the Dec. 1 NHL and team forecasts for all **9 scheduled games**, with **2,863 player-model rows, 126 team-model rows, and 88 goalie scenarios**. All games were issued pregame. Projected lineups cover **15 of 18 teams**; Vancouver names remain ambiguous and Minnesota–Anaheim coverage is incomplete, so affected names were not guessed. The public NHL outlook uses a separate public-only issue with unknown ESPN injuries and no fantasy ownership.
- Refreshed the read-only ESPN snapshot and current category report locally: 6 teams, 135 rostered players, 1,593 available players, and 3 matchups. The current report is stored under `reports/today/2026-12-01_team_5_daily_2026-12-01_20261201T200400Z/`; it has 11/11 skaters and 2/2 goalie projections matched. It records no unlocked benched skater with a game today, unconfirmed goalie starts, and Quinn Hughes in an active Defense slot while marked `INJURY_RESERVE`. The updated league-derived report has not been republished.
- Scored saved November forecasts against the official results vintage through Nov. 30: **127 prospective games and 4,556 matched positive-TOI player-games** across Nov. 4–29. Calibrated-opponent SOG scored **1.000 MAE vs. 1.017** for default (paired game-cluster 95% interval for the difference: -0.020 to -0.013). Usage-only TOI scored **2.093 vs. 2.229 minutes MAE** (interval: -0.164 to -0.123). Direct-team win probabilities scored Brier **0.247** vs. **0.244** for goal history; calibration scored 0.255 on its 98-game subset. Keep current SOG/TOI selections; retain direct-team and goalie variants as challengers. No new fit or model-policy promotion is supported tonight.
- Refreshed the public game outlook, team-model page, landing page, and public-only November review under `docs/`. Full review outputs and private fantasy comparisons remain in `data/processed/forecasts/november_model_review_20261201/`.

Next: verify late lineup and goalie confirmations before puck drop; after games are final, score only the saved pregame issue against official results. Revisit goalie starter/duration calibration and the direct-team probability baseline when a larger prospective sample is available.

## November 29 — results through November 28 and today’s forecasts

Updated 42 recent finals (Nov. 25, 27, 28) and official history to 427 games. Published both Nov. 29 games pregame, with 637 player-model rows and 20 goalie scenarios. ESPN report publication succeeded with 4/4 skaters and 2/2 goalies matched. All 111 tests pass. Model coefficients and selections are unchanged.

[Today’s outlook](docs/games/) · [Recent results and actuals](docs/history/results_through_2026-11-28/) · [November accuracy review](docs/history/november_model_review_2026-11-29/) · [Release details](docs/history/pregame-2026-11-29/).

November 28 has no preserved full-slate release; record actuals only, without reconstructing forecasts. The team-release review now includes manually named releases by manifest date. Next: extend scheduled publication to preserve full-slate forecasts and refresh game/results pages; it currently publishes only the fantasy report. The older standalone `evaluate_public_daily.py` requires policy effective-date fields omitted by legacy public exports; this update uses the hash-verified November reviewer instead.


## November 27 — complete pregame refresh

- Published all 15 games before puck drop: 4,837 player-model rows, 210 team-model rows and 136 goalie scenarios. Official history covers 399 finals, with 14,363 positive-TOI rows reconciled without discrepancies. [Release details](docs/history/pregame-2026-11-27/README.md).
- Refreshed direct team probabilities and 30 exact-fixture Kalshi winner quotes. Retained existing coefficients and model policies.
- Applied complete matched projected lineups to 16 teams. Fixed the importer so duplicate player names or conflicting source statuses quarantine the affected team, preserving other usable lineups. All 110 tests pass.
- Hosted ESPN refresh and Pages deployment succeeded, with 16/16 eligible roster skaters and 3/3 goalies matched. Public NHL projections are a separate public-only issue with unknown ESPN injury labels.
- Next: treat empty NHL slates as successful skips; November 26's scheduled failure was caused by the no-game holiday. Scheduled publication still covers the fantasy report only; broader game/team pages were updated separately today.

## November 25 — hosted ESPN identity-source repair

- The daily workflow now acquires the NHL schedule and official current rosters for every team playing that date before creating the ESPN snapshot. The resulting ID/name/team/position table is passed explicitly into the crosswalk builder, with raw responses and SHA-256 provenance retained. This removes the hosted workflow's dependency on ignored local `data/processed/fantasy/` files.
- The existing coverage guard remains fail-closed. Confirm that the next hosted run matches eligible roster skaters and goalies before treating the repair as complete.

## November 25 — daily refresh completed

- Refreshed the current NHL summary/TOI snapshot, official eight-day schedule, and player-season forecast inputs. Acquired official boxscores, scoring summaries, time-on-ice, play-by-play and MoneyPuck inputs through November 24: **385 final games**, **13,859 positive-TOI rows with zero TOI/boxscore join discrepancies**, **43,929 play-by-play events**, and MoneyPuck's latest source game date November 24. Six PBP team-game SOG discrepancies and 160 MoneyPuck shot games are retained/quarantined by source audits; no source values were repaired.
- The current-season summary snapshot returned 789 skaters and 79 goalies. Five goalie rows fail the source identity `shots against = saves + goals against`; they remain preserved and flagged ineligible for valuation, with no manual correction.
- Issued the November 25 slate before puck drop: **14/14 games pregame**, 4,501 player-model rows, 196 team-model rows and 124 goalie scenarios. The public frozen release, game outlook, direct team page and fantasy report were regenerated. ESPN refreshed 134 rostered players and 3 current matchups; forecast coverage is **17/17 rostered skaters and 3/3 rostered goalies**. NHL.com projected lineup articles were unavailable, so no projected lineups were applied. Goalie starts remain provisional.
- Captured and exact-fixture-mapped Kalshi winner quotes for all 14 games: **28 two-sided contracts**, median spread **$0.01**, sampled a median of 7.3 minutes after team-model issue and at least 461.7 minutes before puck drop. Quotes remain a read-only benchmark and were not model inputs.
- Generated a season-to-date actuals review through November 24. Saved forecasts remain limited to their original issue dates; no forecasts are reconstructed for dates without a frozen release. No model coefficients or selections changed.
- Next: after today's games are final, refresh official actuals and score only the preserved November 25 pregame release. Revisit NHL.com projected-lineup retrieval and the ESPN identity crosswalk; the refreshed ESPN snapshot still reports 363 unmatched and two ambiguous identities overall, though today's rostered forecast coverage passed.

## November 24 — daily automation repair plan

## November 24 — daily automation repair plan

The November 23 scheduled fantasy workflow completed and refreshed ESPN status, but its published report had no skater projections for the 10 rostered skaters with games and no goalie projections. The hosted ESPN-to-NHL crosswalk searches ignored local processed identity files that are absent from a clean checkout; this is a likely cause, not a confirmed reconstruction of that run. The workflow publishes only the fantasy page, skips the direct-team model, and does not preserve its generated forecast bundle. The public game outlook is dated November 21. Consequently, no saved full-slate November 23 forecast is available for prospective scoring.

Estimated effort for one developer familiar with the project, including a manual hosted run but excluding external outages and credential renewal:

- [x] **Fantasy coverage guard — implemented November 24:** a missing NHL identity source or zero matched eligible skater or goalie forecasts now stops the report before publication. The workflow exposes aggregate coverage counts, excluding players without games and those blocked by injury status. The identity-source repair remains necessary to restore hosted projections; the guard does not establish the November 23 root cause. A real hosted run and edge-case verification remain outstanding.
- [x] **Reproducible identity matching — implemented November 25:** the daily pipeline now acquires a hash-checked official NHL roster source on hosted runners and records its provenance in the ESPN snapshot. A successful hosted run is still required to confirm roster and goalie coverage.
- [ ] **Daily game publishing and forecast archive — 2–4 hours:** issue the direct-team model and NHL bundle, enforce pregame and source-freshness checks, export a dated sanitized immutable bundle, and publish the game and team pages. Preserve separate versions if forecasts are revised.
- [ ] **Postgame evaluation and reporting — 2–4 hours:** schedule final-result acquisition and score the saved pregame releases, with coverage, baselines, model policy, and a dated scorecard; handle unfinished or postponed games without inventing forecasts.
- [ ] **Scheduling, diagnostics, and alerts — 1–2 hours:** add a backup or more dependable trigger, surface safe failure reasons, monitor stale reports and credential failures, and prevent concurrent publication conflicts. The configured 11:17 UTC job began at 22:42 UTC on November 23, so timing needs monitoring rather than an assumption that cron starts on time.

Original estimate: roughly **6–12 hours** for implementation and a verified hosted run. The coverage guard and identity-source repair are in place; a successful clean-run match remains the validation gate.

## November 21 — public pregame release and policy enforcement

- Refreshed official schedule and boxscores through November 20; the latest completed games are November 19. Validated **358 completed games**, **12,887 positive-TOI skater-game rows**, and zero TOI/boxscore join discrepancies. MoneyPuck team and shot inputs also cover through November 19. Issued all **14 games pregame** at 11:38 a.m. Eastern: 4,452 player-model rows, 196 team-model rows, and 130 goalie scenarios. The report is public-only, with availability unknown and no ESPN ownership. [Game outlook and model evidence](docs/games/) · [Team goals and raw win probabilities](docs/team-model/) · [November review through Nov. 19](docs/history/november_model_review_2026-11-20/).
- The release enforces the reviewed selections: calibrated-opponent SOG for NHL-wide shots, isolated usage-only TOI for conditional ice time, default fantasy shots, and raw direct-team probabilities. Team calibration, goalie opponent context, and PP opportunity remain challengers. The November evidence supports retaining the SOG and TOI selections; no model refit was made. Issuance, finalization, bundle validation, and postgame scoring now check policy consistency.
- Added a standalone HTML/README postgame scorecard generator with final scores, direct home probabilities, player/team/goalie metrics, coverage, selected-versus-challenger status, and output hashes. It will be populated after today's games are final. The outlook links the latest prior-outcome model review. The daily readout now names the active selections instead of describing every model as an unselected trial.
- Added a [Kalshi winner-market benchmark](docs/history/kalshi_benchmark_2026-11-21_1655/) to the game outlook and public history. It maps 28 two-sided team quotes to all 14 games, with a median $0.01 spread. Quotes were sampled at 11:55 a.m. Eastern, 17.1 minutes after model issue and at least 64.5 minutes before puck drop. They are quoted YES midpoints compared with the frozen raw direct-team probabilities; no de-vigging, blending, or model update was applied. Score only after settlement, using the exact mapped games and preserved release.

## November 20 — November 19 results and model review

- Refreshed official NHL schedule, boxscores and scoring summaries through November 19: **358 completed games, no unfinished games**. The final lineup-informed frozen release covered all **12 games**. Actuals include **432 positive-TOI skater appearances**, with **430 forecasted** and two missing forecasts; 19 selected lineup skaters did not appear and remain unscored for conditional projections. [November 19 results and full review](docs/history/november_model_review_2026-11-20/) · [Official actuals](data/processed/forecasts/fantasy_game_details_20261120T144532Z/) · [Boxscore snapshot](data/raw/nhl/snapshots/current_game_history_20262027_20261120T144522Z/).
- On Nov. 19, calibrated-opponent SOG MAE was **0.957 vs. 0.976** default across 430 appearances and usage-only TOI MAE was **2.034 vs. 2.171 minutes**. Forecast shots totaled 630 vs. 633 actual for calibrated-opponent, compared with 682 forecast by default. Keep both existing selections. Direct-team favorites went **7/12**, but its Brier was **0.261** versus **0.239** for goal history and **0.250** for a coin flip; the calibrated trial scored 0.254. Keep probability baselines side by side; do not promote calibration.
- Re-scored the latest saved pregame release for each November date on one official actuals vintage: **96 games / 3,443 matched positive-TOI player-games** across 14 forecast dates (Nov. 1–3 have no saved release). Calibrated-opponent SOG remains supported (**1.003 vs. 1.020 MAE**, paired game-cluster 95% interval **−0.020 to −0.012**, lower error in 77/96 games). Isolated usage-only ATOI remains supported (**2.054 vs. 2.200 minutes** on 67 games, interval **−0.168 to −0.122**, lower error in 64/67). It is already the current TOI selection. [Full November review](docs/history/november_model_review_2026-11-20/).
- Added goalie scores across those same November releases: opponent context and history baseline were nearly tied for starter saves (**4.70 vs. 4.77 MAE on 192 starters**); starter-probability multiclass Brier was equal at **0.523**. Keep context as a challenger. Keep fantasy SOG on default because these sanitized NHL releases do not carry fantasy ownership for a paired roster-specific comparison. The PP-opportunity trial also remains experimental. **No refit or policy changes are justified by Nov. 19 alone.** The review script now selects only the latest frozen release on dates with revisions and includes goalie scoring.

## November 19 — GitHub fantasy refresh diagnosis

- Eight manual GitHub dispatches on November 18 failed in sequence as each report-builder edge case surfaced: optional forecast fields, duplicate/null identities, duplicate ESPN candidates, empty streamer results, and the goalie join. The goalie join was restricted to rostered goalies and pushed in `3d79b11`.
- The November 19 run (`44538647318`) then failed before the ESPN refresh because no frozen NHL forecast existed for that date. The earlier workflow only consumed a forecast already frozen in the repository; it did not issue a new one. That run published nothing; a later retry succeeded after forecast issuance was added.
- The workflow now calls the existing daily forecast issuer before building the report. A compact, hash-verified, public-only model template is stored at `outputs/per_game_forecast/daily_model_template_2026-11-18/`. The Action then validates the new forecast, refreshes private ESPN rules and next-period roster, builds the report, and publishes only sanitized files under `docs/report/`. The supplemental team-context model is skipped for this fantasy-only job.
- The first end-to-end run (`44540813332`) reached forecast issuance but failed in a child acquisition after 2½ minutes. The wrapper now records the child script and exception class in the private log, while GitHub exposes only those safe fields. The second run (`44541597463`) isolated a `KeyError` in goalie issuance: the compact template omitted the `source_snapshots` manifest and the three processed historical goalie tables referenced by it. Those inputs are now bundled and hash-checked.
- The third run (`44542516536`) issued and validated the NHL forecast and refreshed ESPN rules and the next-period roster, then failed at the fantasy report's goalie join. The join now excludes unmatched null NHL IDs before its one-to-one validation and reports duplicate matched IDs explicitly. The fourth run (`44543341907`) completed in 2m28s and published the November 19 report; report commit `525c515` and GitHub Pages deployment `44543802788` both succeeded. Nine focused template, runner, report-join, and goalie tests pass, along with Python syntax and workflow YAML checks. The full local test run passed 82 tests; five modules could not import because the host Python 3.9 environment lacks `scipy`, `truststore`, and `espn-api`.
- The manual workflow and publication are verified; the scheduled event has not appeared in run history yet. The cron was moved off the top of the hour to 11:17 UTC (6:17 a.m. Eastern) to reduce GitHub schedule congestion. Confirm the next scheduled run.
- Manually completed the public NHL refresh for November 19 at 1:34 p.m. Eastern after this Actions work: official history and MoneyPuck inputs through November 18, **346 completed games**, validated **12,455 positive-TOI player-game rows with zero TOI/boxscore discrepancies**, and all **12 games issued pregame**. Preserved the 1:32 p.m. initial forecast and the 1:34 p.m. lineup-informed revision as separate frozen releases. NHL.com projected lineups were applied to **9 of 24 team lineups** with complete, matched 12F/6D coverage; incomplete lineups use the saved prior-game selection. The lineup update changed four of 24 team-side projections: total default expected goals moved 77.213→76.888 and shots 690.406→688.986. The public frozen bundle contains **3,836 player rows, 168 team rows and 112 goalie scenarios**. [Initial issue](outputs/per_game_forecast/frozen/daily_2026-11-19_20261119T183128Z/) · [Lineup-informed release](outputs/per_game_forecast/frozen/daily_2026-11-19_20261119T183339Z/) · [Game outlook](docs/games/) · [Direct team model](docs/team-model/).
- Re-scored all saved November releases through November 18 on one official actuals vintage: **84 prospective games / 3,013 matched positive-TOI player-games**. Calibrated-opponent SOG remains supported (1.010 vs. 1.026 default MAE; paired game-cluster 95% interval −0.020 to −0.011). Usage-only conditional ATOI remains supported (2.058 vs. 2.204 minutes on 55 games; interval −0.171 to −0.122). Fantasy SOG stays on default, direct-team probabilities stay alongside baselines, and no coefficients were refit. No additional change was justified for tonight. [Updated review](outputs/per_game_forecast/november_model_review_2026-11-19/README.md) · [Published review copy](docs/history/november_model_review_2026-11-19/).

## November 18 — public pregame release; ESPN refresh pending

- Issued all **3 November 18 games pregame** at 10:59 a.m. Eastern using official NHL history and MoneyPuck team data through November 17 (**343 completed games**). Validated 12,347 player-game TOI rows with no boxscore join discrepancies. Published **966 player-model rows, 42 team-model rows and 26 goalie scenarios**. [Frozen public bundle](outputs/per_game_forecast/frozen/daily_2026-11-18_20261118T155931Z/) · [Pregame readout](outputs/per_game_forecast/2026-11-18_20261118T155931Z_pregame_readout.md) · [Game outlook](docs/games/) · [Team model](docs/team-model/).
- The issue uses the existing calibrated-opponent SOG and isolated usage-only ATOI selections. No coefficient refit, confirmed lineup, injury, or goalie-start claim was added. The schedule is BOS–DET and MTL–NJD at 7:30 p.m. Eastern, and COL–UTA at 10 p.m.
- The fantasy report remains a **November 16** snapshot. An early GitHub Actions dispatch was rejected before the user explicitly authorized hosted processing; after approval, eight manual runs reached report generation but failed before publication. The public page continues to label its saved roster and link to the separate NHL outlook.
- The Mac self-hosted runner LaunchAgent has been removed. `.github/workflows/refresh-fantasy-report.yml` targets GitHub-hosted Ubuntu, supports manual runs and a daily 11:17 UTC schedule (6:17 a.m. Eastern), reads ESPN credentials from Actions secrets, and publishes only sanitized files under `docs/report/`; it does not upload an artifact. The November 19 workflow successfully issued a fresh forecast, refreshed the ESPN roster/rules, and published the fantasy report.
- Next: confirm the next scheduled run and review its roster, matchup and availability timestamps.

## November 17 — pregame implementation and release

- Issued and validated all 11 games before puck drop using 332 official finals and MoneyPuck history through November 16. Published 3,479 player-model rows, 154 team-model rows and 100 goalie scenarios. [Release and lineup changes](docs/history/pregame-2026-11-17/README.md) · [Frozen projections](outputs/per_game_forecast/frozen/daily_2026-11-17_20261117T201012Z/README.md).
- Added `scripts/snapshot_nhl_lineups.py` and optional `--projected-lineups` to the daily builder and runner. Complete, matched 12F/6D published lineups supersede the prior-game selection heuristic. Preserve the heuristic selection alongside the published selection for comparison. Applied to 18 teams, changing 36 selections. Anaheim, Ottawa, Dallas and Vegas retain the heuristic because of incomplete publication or unresolved roster identities. Original source spellings and explicit roster aliases are retained.
- Goalie exports and the game page now display published projected status. Historical start shares remain provisional; published injury and backup labels are visible independently. Team probabilities have no fitted lineup or confirmed-goalie coefficient yet.
- Refreshed Kalshi and mapped 22 contracts to all 11 games, with median spread $0.01. Quotes remain a benchmark with source times and contract rules. Retained supported calibrated-opponent NHL SOG and usage-only TOI selections. November 16’s two-game Brier was 0.3619 for direct-team versus 0.3172 for the goal-history baseline; no refit was supported.
- Added tonight’s public NHL context for the saved November 16 fantasy roster and a freshness notice on the fantasy page. ESPN access returned HTTP 401 and credentials are absent in this workspace. Current fantasy roster/slots and matchup totals remain pending authenticated refresh. No ESPN lineup transactions were executed.
- Validation: 103 tests passed, full daily release checks passed, all 11 games are prospective, and goalie shots-against equals saves plus goals-against. Season inputs were rebuilt from NHL APIs because the prior local runtime template was unavailable; the same recency-weighted baseline was selected.

## November 17 — pregame modelling priorities

Research question: does using the lineup and goalie information available before puck drop improve team winner probabilities and player forecasts?

- [ ] Preserve an early forecast and a later pregame forecast for the same games. Record source retrieval times, projected versus confirmed status, and the exact availability changes between releases. Compare both versions on the same completed games.
- [ ] Connect player availability to team goal forecasts. Estimate replacement minutes at even strength, on the power play and on the penalty kill. Apply the change relative to the lineup already represented in recent team rates to avoid counting a returning player twice. Start with top-pair defenseman returns and high-usage forward absences.
- [ ] Publish starter-specific goalie scenarios and the resulting team win probabilities. Use empirically supported start probabilities when mixing scenarios, then preserve a new version after starter confirmation. Test starter changes and back-to-back starts as explicit error-analysis groups.
- [ ] Test lagged linemate continuity using shared five-on-five minutes from prior games. Evaluate individual shots first, then incremental line-level chance creation beyond individual player rates. Shrink sparse shared-minute estimates and retain newly assembled lines.
- [ ] Add one or two measurable matchup expectations per game, such as five-on-five chance share, special-teams opportunity or shot-location overlap. Record the forecast quantity and its postgame measurement together. Spatial matchup features need chronological validation before affecting forecasts.
- [ ] Add a postgame check for each forecasted edge alongside the final result. Score winner probabilities with Brier score and calibration, player counts with category-specific errors, and compare performance for lineup changes, uncertain starters and top-pair returns.
- [ ] Separate performance from finishing and save-percentage variation when interpreting recent form. Test new information against the existing lagged goals/xG baseline before adding coefficients.
- [ ] Align Kalshi snapshots with forecast issue times, map contracts to exact fixtures and retain bid, ask, spread and settlement rules. Compare market and model scores on identical games before fitting any market blend.
- [ ] Make the game page explain the original probability, updated probability, availability change and a measurable matchup expectation. Display an unestimated impact when no fitted effect exists.

For the November 17 refresh, acquire official history through November 16, current MoneyPuck team data, timestamped Kalshi winner quotes and source-labelled projected lineups. Retain the already-supported calibrated-opponent NHL shots and isolated usage-only TOI selections. Any additional model promotion requires a paired chronological comparison. ESPN roster and fantasy slot freshness must be verified independently of public NHL lineup news.

## November 13 — November models reviewed through November 12

- Scored all saved pregame daily releases from Nov. 4–12: **56 games / 2,007 matched positive-TOI player-games**. Nov. 1–3 have no frozen releases and are not reconstructed. Official NHL boxscores and scoring summaries were refreshed through Nov. 12. [Full November model comparison](outputs/per_game_forecast/november_model_review_2026-11-13/README.md) · [Nov. 12 daily evaluation](data/processed/forecasts/daily_evaluation_2026-11-12_20261113T145204691553Z/README.md).
- Nov. 12 had **10 eligible pregame games**; 356 of 360 participating skaters had forecast rows. SEA–CAR was already in progress at issue time and remains excluded. Calibrated-opponent SOG MAE was **0.993 vs. 1.007** for default; candidate was 0.991. The selected model projected 540 shots vs. 550 actual, while default projected 581.
- Across the month, calibrated-opponent SOG remained better for NHL-wide shots (**1.018 vs. 1.032 MAE**, 44/56 games lower; paired whole-game 95% interval for the difference **−0.020 to −0.009**). Keep it selected; do not refit. Keep fantasy shots on default pending a paired multi-date fantasy subset review.
- The isolated `usage_toi_only_trial` now has **27 prospective games**: ATOI MAE **2.112 vs. 2.232 min** for default, lower error in 26/27 games, paired game-cluster 95% interval **−0.181 to −0.121 min**. Across the 27 fantasy-rostered games with saved evaluations (192 appearances), usage-only ATOI MAE was **2.074 vs. 2.254** for default (paired 95% interval **−0.247 to −0.119**). **Implemented for future forecasts effective Nov. 14:** isolated usage-only ATOI is the NHL-wide conditional TOI selection and the fantasy TOI category source. Its TOI values match the previous usage-aware source; selection now points to the isolated challenger.
- Keep PP opportunity experimental: on the same 27 games its PPP MAE was **0.172 vs. 0.167** for default. Keep direct-team win probabilities without calibration: across 45 matched team games its Brier was **0.222 vs. 0.227** for both player-sum and goal-history, while player-sum picked more winners (**75.6% vs. 62.2%**). The 27-game calibration trial scored Brier **0.242**. Yesterday's direct-team model picked 4/10 favorites; the original player-sum picked 6/10. No conclusion from one slate.
- MoneyPuck remains useful in existing lagged team-goal/xG and SOG-context work, but the saved shot-quality screens do not establish incremental forecast value. The Nov. 10 Kalshi snapshot gives a matched, seven-game benchmark: market home-midpoint Brier **0.2503** vs direct-team **0.2592** and **0.2500** for 50/50; favorite accuracy was 4/7 vs. 3/7. Quotes were sampled four minutes after model issue. Treat this as a small-sample read-only benchmark; keep markets out of model inputs until larger, cutoff-matched comparisons.
- Goalie opponent-context lowered Nov. 12 starter count MAE slightly (shots against **2.77 vs. 3.16**, saves **3.28 vs. 3.59**, goals against **1.20 vs. 1.22**) across 20 starts; retain it as a challenger. Assist differences remain small. No refit; historical forecasts remain frozen and no tests were run.

## November 13 — GitHub Actions daily publishing feasibility

- No `.github/workflows` exists yet. `scripts/run_daily_forecasts.py` already runs source refresh, forecast build, finalization, release validation, and optional fantasy reporting; `--without-espn` supports a public NHL-only run.
- A clean hosted runner will not have the local template because `data/processed/` is ignored. The template is 9.5 MB, while the daily builder consumes its `validated_player_seasons.csv` (about 1 MB) plus the manifest's config and selected parameters. Package a minimal, hash-verified runtime template as a versioned durable artifact; do not rely on expiring Actions cache/artifacts for the sole copy. The much larger local working tree is not required for this daily build.
- Recommended rollout: first add a manually dispatchable, public-only workflow; derive the target date in `America/New_York`, run tests and the existing pregame/freshness/coverage gates, export the allow-listed NHL outlook, then publish only after every step succeeds. After a successful manual run, add a UTC schedule with enough lead time for the earliest game, serialized per target date, plus failure notifications and a manual retry path.
- Keep postgame scoring as a second workflow: today's runner issues/publishes forecasts, while evaluation still needs a date-aware job to find the frozen pregame release, wait until games are final, score it, and persist the results. The current weekly evaluator is not yet a complete unattended daily evaluator.
- GitHub Pages currently deploys `main` `/docs`. Keep that source and have the job update only reviewed public `docs/` files, or switch Pages to GitHub Actions artifact deployment. Preserve only dated, sanitized releases if a public history is desired; ephemeral runners do not retain the local append-only scoreboard.
- Treat the fantasy page as a separate opt-in: it is public, uses private ESPN league state, and depends on expiring ESPN cookies. If included, provide credentials through Actions secrets (or a trusted persistent self-hosted runner) and publish only through `scripts/prepare_github_report.py`'s allow-list. Never publish full local report bundles or raw snapshots.
- Remaining decision before workflow implementation: whether automation should update the public NHL outlook only, or also the public Quinn fantasy page. No schedule or publishing workflow has been enabled.

## November 12 — forecast issued after SEA–CAR began

- Refreshed ESPN at **1:45 p.m. Eastern** and issued the 11-game slate at **1:48 p.m.** using official NHL history through November 11 (**298 finals; 10,727 positive-TOI skater-games**) and MoneyPuck coverage through November 11. [Frozen projections](outputs/per_game_forecast/frozen/daily_2026-11-12_20261112T184820Z/README.md) · [NHL outlook](docs/games/index.html) · [team goals and win probabilities](docs/team-model/README.md) · [Quinn fantasy report](docs/report/index.html).
- **10 games are pregame; Seattle–Carolina had already started.** Its rows are marked late and excluded from prospective scoring and the direct-team probability release. The game outlook hides late rows by default. No roster transactions were made; lineup and goalie labels remain unconfirmed.
- Nov. 11's six-game evaluation slightly favored calibrated-opponent shots over default for both all players (MAE **1.033 vs. 1.045**) and fantasy-rostered appearances (**1.496 vs. 1.517**), while the goal-history baseline led winner Brier (**0.206** vs. direct-team **0.222**). The usage-only TOI challenger improved all-player error (**2.189 vs. 2.393 min**) but did not improve the fantasy-rostered subset. These six games do not justify a refit or model-policy change. [Scored results](outputs/per_game_forecast/results_2026-11-11/README.md).
- Existing model and fantasy policies remain in effect: calibrated-opponent SOG for NHL-wide shots, default for fantasy shots, usage-aware ATOI as a challenger, and raw direct-team probabilities selected with calibration saved separately. Coefficients remain frozen; the current release used refreshed inputs, not a refit.

## November 11 — six-game slate issued and Quinn report refreshed

- Issued all **6 November 11 games pregame** at 2:25 p.m. Eastern using official NHL history through November 10 (**292 finals**). The validated public release contains **1,932 player rows, 84 team rows and 56 goalie rows**. [Public frozen projections](outputs/per_game_forecast/frozen/daily_2026-11-11_20261111T192535Z/README.md) · [NHL matchup outlook](docs/games/index.html) · [direct team goals and win probabilities](docs/team-model/README.md) · [Quinn fantasy report](docs/report/index.html).
- Refreshed ESPN league, roster, status and projection inputs around 2:23 p.m. Eastern; refreshed rules and next-period roster. Labels do not confirm who will dress or start. The fantasy report was built from this snapshot while retaining the frozen forecast means; no roster transactions were made.
- Refreshed official boxscores and scoring through November 10. Positive-TOI rows reconcile exactly: **10,511 skater-games across 292 finals**. Current MoneyPuck team context covers through November 10. Source snapshots and hashes are preserved locally; the public release omits ESPN player IDs and fantasy-team ownership from player projection files.
- Kept model coefficients and fantasy selection policies unchanged. Calibrated-opponent shots remains selected for NHL-wide shots; fantasy shots retain their default; usage-aware ATOI remains a challenger. Raw direct-team probabilities remain selected, with the calibration challenger saved separately. No tests or refit were run.
- Scored the six pregame games against official Nov. 11 results. See [Nov. 11 model results](outputs/per_game_forecast/results_2026-11-11/README.md); late rows and nonparticipants were excluded.

## November 10 — afternoon availability and data-freshness check

- Refreshed ESPN roster, injury labels, projections and league state at **1:03 p.m. Eastern** (`2026-11-10T18:03:43Z`); refreshed rules and next-period roster at **1:04 p.m.** The six-team league snapshot contains 135 rostered players and 1,583 available players. Status labels do not confirm who will dress or start. Rebuilt the [fantasy roster report](docs/report/index.html) from this snapshot while preserving the 8:12 a.m. frozen forecast means.
- Re-fetched MoneyPuck at **1:03 p.m. Eastern**. It still covers **285 NHL games through November 9**. Its source SHA-256 (`0b5e38a20f27e40b1cf50510e33b49e761edb25ced9b0cd1899a12f2edef5c43`) exactly matches the committed November 9 team delta; no new game rows were available to append.
- Refreshed public Kalshi markets at **1:03 p.m. Eastern**. The current snapshot includes 94 two-sided NHL winner markets and maps 14 team contracts across all 7 games today (median spread **$0.01** on today's subset). Published the full normalized open-market file and a matched quote table in the [latest benchmark report](docs/history/kalshi_benchmark_2026-11-10_1803/README.md). Market quotes are read-only and are not model inputs; the 1:03 p.m. quotes are 4 hours 51 minutes later than the model issue.
- Updated the root README and sanitized fantasy page to show the current dates and source timestamps. The game, team and goalie forecasts remain the 8:12 a.m. issue; refresh statuses and market quotes are separate later observations. After tonight's games, acquire results and score only the frozen pregame forecasts.

## November 10 — seven-game slate issued; November evidence reviewed

- Issued all **7 November 10 games pregame** at 8:12 a.m. Eastern from official NHL history through November 9 (**285 finals**). The validated public release contains **2,198 player-model rows, 98 team rows and 64 goalie rows**. [Today’s game outlook](docs/games/index.html) · [direct team model](docs/team-model/index.html) · [sanitized fantasy report](docs/report/index.html) · [full public frozen forecast](outputs/per_game_forecast/frozen/daily_2026-11-10_20261110T131201Z/README.md).
- Fresh inputs: ESPN roster/status and projections retrieved around 8:10 a.m. Eastern; labels do not confirm lineups or goalie starts. MoneyPuck team-game data cover through November 9. Official NHL time-on-ice rows reconciled exactly: **10,259 positive-TOI player-games across 285 finals**. PBP/SOG comparison quarantines source disagreements; no missing data were filled with postgame assumptions.
- Reviewed all available prospective November releases from Nov. 4–9: **33 games / 1,185 matched player-games**. Calibrated-opponent SOG MAE is **1.008 vs. 1.023** for default (1.5% lower); the paired game-cluster 95% interval is **−0.022 to −0.009**, with lower error in 28/33 games. Retain the already-selected all-player shots policy. November 1–3 have no frozen daily release and are not reconstructed. [Full November review](outputs/per_game_forecast/november_model_review_2026-11-10/README.md).
- Usage-aware conditional TOI MAE is **2.098 vs. 2.246 minutes** across the same six dates, with lower error each date and a game-cluster interval below zero. Show ATOI as a **challenger** on today's game page; keep default ATOI in the production policy until the isolated usage-only trial has a larger prospective sample (currently 4 games). The combined trial does not justify changing its separate shot or fantasy policies. Assist MAE improved only slightly (**0.399 vs. 0.403**) while projecting 330 assists against 368 actual; do not promote it.
- On the **22 games** with a frozen direct-team release, direct-team probabilities scored Brier **0.191** vs. original player-sum **0.215** and goal-history **0.211**. The direct model picked 16/22 favorites vs. 18/22 for player-sum; calibrated-team probability trial has only four November games. Keep direct-team and probability calibration results as separate evidence, not a reason to replace other forecasts.
- Added an exact-fixture Kalshi quote benchmark for today's 7 games: **14 team contracts**, median spread **$0.01**. Quotes are timestamped, read-only, and not model inputs. Published the non-overlapping MoneyPuck Nov. 9 team-context delta (**30 rows**) plus the refreshed unblocked-shot archive (**23,823 events**) without overwriting earlier source vintages.
- Updated the public game, direct-team and fantasy report pages and linked the model review and Kalshi benchmark. Keep selection policies unchanged beyond displaying the ATOI challenger comparison. No refit. No tests run.

## November 10 — November 9 slate evaluated

- Scored all three pregame games against official NHL results: NYR 1–3 EDM, PHI 3–1 VAN, and NYI 2–3 SJS in a shootout. All 108 actual skaters had forecast rows; five selected players did not appear. [Results and model comparison](outputs/per_game_forecast/results_2026-11-09/README.md).
- Original player-sum winner probabilities went 3/3 favorites with Brier 0.198; direct-team probabilities went 1/3 with Brier 0.232. Direct-team goal MAE was slightly lower (1.115 versus 1.151 per team). Across the three games, the selected calibrated-opponent shots model had MAE 1.105 versus 1.121 default; the usage shot-context trial was 1.079, and the usage TOI challenger improved MAE 2.698 to 2.483 minutes. These small single-slate differences do not justify changing policy.
- Goalie opponent-context counts were modestly closer across six starters, with identical starter probabilities between goalie models. PP-opportunity did not improve PP-point MAE. Keep all current selections and challenger labels; do not refit or promote based on this sample.

## November 9 — three-game slate issued before puck drop

- Issued Rangers–Oilers, Flyers–Canucks and Islanders–Sharks at 7:05 p.m. ET, with all three forecasts ahead of their 8:00, 9:30 and 10:00 p.m. starts. Official history ends November 8 (**282 finals**). The frozen public release contains **966 player rows, 42 team rows and 30 goalie rows**; all three games are prospective. [Public projections](outputs/per_game_forecast/frozen/daily_2026-11-09_20261110T000527Z/README.md) · [Game outlook](docs/games/index.html) · [Pregame model/data handoff](docs/history/pregame-2026-11-09.md).
- Model lineage: the daily builder used the validated season-rate selection artifact `data/processed/forecasts/per_game_20262027_20261106T213320Z` for its historical validation selections and prior-season player panel. Current-season rows from that template are excluded; current production rates are recomputed from cutoff-safe NHL games through November 8. The November 8 `daily_usage_context_v2_opportunity_challengers` policy is active: calibrated-opponent SOG is primary for the all-player shots view; fantasy shots retain their default policy. The new usage-TOI and PP-opportunity variants remain challengers. No coefficients or selection policies were changed.
- Direct team forecasts use the active `team_goal_context_v2` fit through October 26 and lagged inputs through November 8. The November 8 probability calibrator is saved as a separate challenger; raw probabilities remain selected. MoneyPuck team-game coverage is current through November 8. ESPN roster/status was refreshed at 7:04 p.m. ET; it labels availability but does not confirm lineups or goalie starts.
- Fixed NHL Stats API TOI pagination: its unpartitioned query capped at 10,000 rows while reporting that result as complete. Date-partitioned retrieval now produced **10,151 player-game rows**, exactly reconciled with all positive-TOI rows in the 282 official boxscores. The acquisition manifest preserves page hashes and partition boundaries.

## November 8 — one pregame matchup published

- Issued the six-game slate at 7:35 p.m. Eastern using official NHL history through November 7 (**276 final games**). Pittsburgh at Anaheim was issued 25 minutes before puck drop; the other five games were already final or underway and are marked late-issued, not prospective. [Public projections](outputs/per_game_forecast/frozen/daily_2026-11-08_20261109T003435Z/README.md) · [Game outlook](docs/games/index.html) · [Pregame handoff](docs/history/pregame-2026-11-08.md).
- The direct team model covers Pittsburgh–Anaheim only. ESPN roster/status and the fantasy report were refreshed at 7:33 p.m. Eastern. [Team model](outputs/per_game_forecast/team_context_daily_2026-11-08_20261109T003435Z/README.md) · [Fantasy report](docs/report/index.html).
- The newest complete MoneyPuck team snapshot was retrieved November 6 and covers through November 5. Its 51-hour retrieval age and two-day coverage lag were explicitly accepted for this issue; manifests preserve the source vintage. Forecast coefficients and selection policies were not changed.

## November 8 — isolated workload, PP and probability challengers added

- Added `usage_toi_only_trial` (existing usage TOI with calibrated SOG unchanged) and `pp_opportunity_trial` (also predicts PPP from expected PP minutes × a shrunk event rate). Existing five-model means and fantasy policies are preserved; the PP model is not promoted. [Implementation guide](docs/MODEL_CHALLENGERS.md) · [Validation and artifacts](outputs/per_game_forecast/model_challengers_2026-11-08/README.md).
- Refreshed and reconciled all **276 finals / 9,935 positive-TOI skater-games** against official EV/PP/PK exposure. On **1,041 appearances / 29 games across Nov. 4–7**, usage TOI MAE is **2.062 versus 2.203 minutes**; PP minute MAE **0.865 versus prior 0.952**. PPP Brier slightly improves **0.07837 → 0.07744**, but count MAE worsens **0.18337 → 0.18802**. These reconstructed challengers remain retrospective. November 7 PP minutes were overpredicted while PP points were underpredicted, so increasing PP volume alone is not the explanation.
- Added regularized, earlier-date-only team probability calibration. Eleven eligible held-out games score Brier **0.18427 versus raw 0.18710**; this is insufficient for promotion. A separate future challenger artifact uses 43 prior issued games through Nov. 7. Both daily runners save calibrated probabilities alongside raw values; raw remains selected. Public evaluation now supports the separate calibrated columns.
- Added cutoff, missing-exposure, prior/fallback, count-isolation and probability tests. All **99 tests pass**. Local six-game player and team builds exercised the new models; that analysis commit did not include a daily forecast page. A separate November 8 issue is now published above. Fixed an existing lead-time test fixture to move the issuance timestamp as well as the validation time.

Next: collect prospective outcomes for the new challengers, investigate PP deployment/rate stability, and then add automatic roster/status refresh as a separate task. Do not promote PP or calibrated probabilities based on this short sample.

## November 8 — November 6–7 forecasts evaluated

- Scored the published frozen forecasts against official NHL boxscores and scoring summaries acquired November 8. November 7 covers **11 pregame games / 395 modeled positive-TOI skater appearances**; Florida–Washington remains excluded as late-issued. One actual skater was omitted, and 21 assumed-lineup selections did not appear. [Detailed model review](outputs/per_game_forecast/results_2026-11-07/README.md) · [November 6 evaluation](outputs/per_game_forecast/results_2026-11-06/README.md).
- November 7 original player-sum winner picks were **10/11**, direct team **8/11**; direct probabilities had lower Brier (**0.1871 versus 0.1987**). Across six saved comparison dates / 43 games, direct Brier is **0.2215 versus 0.2381**, but the paired game-bootstrap difference interval includes zero. Retain experimental status; original probabilities use the existing transform of frozen scoring means.
- Calibrated all-player SOG MAE was **0.9841 versus default 1.0063**. Extending the existing through-November-5 evaluation with November 6–7 yields **3,662 player-games / 102 games**, calibrated **1.0157 versus 1.0321** (1.59% lower). This combines saved actuals vintages; it is not a complete re-score of historical actuals. Keep fantasy category decisions separate.
- Usage-trial conditional TOI MAE improved **2.055 to 1.935 minutes** on November 7. Starter-share multiclass Brier was **0.585 versus uniform 0.564**; full-start count accuracy does not establish starter selection. PP points were underpredicted (42 versus 66) on this slate. Investigate deployment and opportunity before adjusting rates; sparse-category MAE alone does not establish useful prediction.
- Added a hash/timing-validated evaluator for sanitized public releases, avoiding dependence on missing private issuance bundles. Both new slates passed end-to-end scoring, and nine existing evaluation/probability tests passed. No model refit or policy promotion.

Next: improve timestamped participation/starter inputs, validate usage TOI separately from shot rates, audit PP opportunity, collect more prospective probability results, and re-score historical forecasts on one official actuals vintage before policy changes.

## November 7 — full slate refreshed; one matchup issued late

- Refreshed official NHL results and player stats through November 6: **264 final games** and **9,503 positive-TOI skater game rows**. The Nov. 7 slate has 12 scheduled games. The player/team/goalie release contains **2,720 player rows, 120 team rows and 116 goalie rows**: 11 games were pregame; Florida at Washington had started and is labeled late-issued, not prospectively scoreable. [Public projections](outputs/per_game_forecast/frozen/daily_2026-11-07_20261107T174425Z/README.md) · [Interactive outlook](docs/games/index.html) · [Pregame handoff](docs/history/pregame-2026-11-07.md).
- The fitted team-goal model issued **11 of 12** scheduled games with the required ten-minute lead; Florida at Washington was excluded. It remains the existing challenger with coefficients frozen through October 26. [Team-model release](outputs/per_game_forecast/team_context_daily_2026-11-07_20261107T174829Z/README.md).
- The fresh November 7 MoneyPuck download timed out. The complete November 6 snapshot was used instead; its NHL 2026-27 game coverage ends November 5, one day behind the official history cutoff. This lag was accepted explicitly and included in the release manifests. The repository now includes its compact 2022-2026 team-game context and the byte-identical 2026-27 shot archive with provenance and hashes; the full 128 MB team CSV remains local. No model was refit and no selection policy changed.
- Refreshed the ESPN league/status snapshot at 12:28 p.m. Eastern and generated today's fantasy report. Status and goalie-start labels remain provisional. [Fantasy report](docs/report/index.html).
- NHL play-by-play now covers all 264 final games; four team-game SOG disagreements remain flagged. Do not score Florida–Washington as a prospective forecast.

Next: after the November 7 games are final, refresh actuals and score only the 11 pregame games against matched outcomes. Retry the MoneyPuck refresh, retain the saved xG vintage, and do not infer performance from the late-issued matchup.

## November 6 — full projections published; November 5 scored

- Refreshed the official NHL schedule/results and player stats through November 5: **261 final games** and **9,395 positive-TOI player/game rows**. Today’s three-game slate was issued at **4:35 p.m. Eastern**, before puck drop. The public export contains **690 player-model rows, 30 team-model rows and 30 goalie-model rows**, with fantasy ownership omitted. [All saved projections](outputs/per_game_forecast/frozen/daily_2026-11-06_20261106T213538Z/README.md) · [Pregame handoff](docs/history/pregame-2026-11-06.md) · [Interactive NHL outlook](docs/games/index.html).
- November 5’s 11-game release scored 395 participating player rows: calibrated-opponent shots MAE **1.011**, default **1.022**, usage trial **1.018**; usage-trial conditional TOI MAE **2.177 min** versus **2.334** for the other player forecasts. Across November 4–5, calibrated-opponent SOG MAE was **1.007** versus **1.018** for default. This short recent sample does not justify a new promotion or refit; retain the established all-player calibrated-opponent SOG selection and fantasy category policies. [November 5 results](outputs/per_game_forecast/results_2026-11-05/README.md) · [Results scorecard](docs/history/results-2026-11-05.md).
- Re-scored the full saved five-model prospective cohort through November 5 on one refreshed official actuals vintage. Across **3,159 positive-TOI player-games in 88 of 261 completed games**, calibrated-opponent SOG MAE was **1.0205** versus **1.0362** for default (−0.0157 shots, 1.5% lower; paired whole-game bootstrap 95% interval −0.0201 to −0.0113). It had lower date-level error on **10/10 forecast dates** and lower error in **67/88 games**. This supports retaining the existing NHL-wide SOG selection; it does not establish a change to fantasy SOG, other categories, or lineup selection. [Full all-date review and scored SOG rows](outputs/per_game_forecast/season_through_2026-11-05/README.md).
- To cover dates without saved release files, added a separate **past-only replay** across all **261 games / 9,395 positive-TOI player-games**. The default replay SOG MAE is **1.0230** across the full span. After the October 6–7 calibration window, the matched replay covers **206 games / 7,415 player-games**: calibrated-opponent MAE **1.0122** versus **1.0295** for default (1.7% lower; paired whole-game bootstrap 95% interval −0.0203 to −0.0143; lower error in 159/206 games). On the 88 games with saved full forecasts, replay means match the saved default and calibrated-opponent forecasts to within 0.00004 shots MAE per player. These are reconstructed conditional means using date-cutoff inputs, not recovered historical releases; lineup and availability performance are not evaluated. Keep this backtest separate from the prospective score. [Past-only replay and all scored rows](outputs/per_game_forecast/rolling_replay_through_2026-11-05/README.md).
- Direct team model issue: BUF **59.96%**, MIN **68.26%**, CGY **53.51%** win probabilities; coefficients remain frozen through October 26. MoneyPuck supplies lagged xG only to the separate team-goal model. Kalshi remains an independent read-only benchmark, not a forecast input. [Team model release](outputs/per_game_forecast/team_context_daily_2026-11-06_20261106T213538Z/README.md).
- Refreshed the ESPN league snapshot at 4:34 p.m. Eastern and fantasy report. No unlocked benched skater had a game; the three-start goalie minimum was met, and no transactions were recommended. Status and goalie labels remain provisional, not confirmed lineup information. [Fantasy report](reports/today/README.md).
- Quality flags remain visible: four NHL PBP team-game SOG disagreements, 103 MoneyPuck shot games quarantined, and three goalie source rows failing `SA = SV + GA`. They were not silently repaired.

Next: after the November 6 games are final, acquire official results and complete fantasy stats; score only these frozen releases against matched actuals and quotes, validate coverage, and register the new vintage. Do not infer market returns or expand model promotions without category-specific evidence.

## November 5 — full projections saved and November 4 scored (archived)

- Issued the November 5 eleven-game slate at 3:49 p.m. Eastern: 2,425 player-model rows, 110 team-model rows and 106 goalie rows. All games were pregame against official history through November 4 (250 finals). [Interactive slate](docs/games/README.md) · [pregame handoff](docs/history/pregame-2026-11-05.md) · [complete player/team/goalie CSVs](outputs/per_game_forecast/frozen/daily_2026-11-05_20261105T204849Z/README.md).
- Preserved the full November 4 release separately and scored it against official results. The newer team model picked 4/4 versus 2/4 for the original model; Brier scores were 0.178 vs 0.261 and per-team goal MAE 1.56 vs 1.63. This four-game result is not enough to establish calibration or lasting superiority. [Results report and scored rows](outputs/per_game_forecast/results_2026-11-04/README.md) · [November 4 projections](outputs/per_game_forecast/frozen/daily_2026-11-04_20261104T153917Z/README.md).
- Across 143 forecasted participants, the November 4 usage-shot-context trial had 0.988 shots MAE vs 1.008 for baseline; the point estimate favored defensemen and slightly favored baseline for forwards. Retain the existing policy after one slate. The saved roster lacks game/player IDs, so no fantasy-roster score is claimed.
- The November 5 public-only release has unknown injuries and no fantasy ownership; assumed lineups and goalie start shares remain provisional. Kalshi remains a read-only benchmark, not a forecast input; MoneyPuck's lagged xG/xGA feed the separate direct team-goal model when that model is issued.

Next: after the November 5 slate is final, extend the same official history, score only saved pregame releases against matched actuals/quotes, validate coverage, and register the new vintage. Continue to preserve forecasts and quote snapshots; do not infer market returns or expand model promotions without category-specific evidence.

## November 4 — results refreshed and slate issued (archived)

- Acquired and validated the complete official regular-season schedule/results through November 3: **246 final games**, **8,855 positive-TOI skater appearances**, no unfinished games. Completed fantasy stats include skaters and goalies. Refreshed PBP covers all 246 games; nine team-game SOG disagreements remain flagged/quarantined for PBP analyses.
- Re-scored every saved canonical daily forecast slate on one official actuals vintage: 73 pregame games across October 10, 12, 20, 22, 24, 27, 29 and 30. Season-rate baseline coverage is 2,422 appearances over 69 games; games without saved forecasts remain coverage gaps. No missing prediction or conditional player outcome was reconstructed as zero.
- Scored the October 29 and 30 five-model player/team/goalie releases, direct team forecasts, original probability releases, matched Kalshi benchmarks and four feature variants per date. Those date-specific analyses remain exploratory; no model was refit from those slates. Probability comparisons are NHL winner scores, not trading returns.
- Issued the four-game slate at 10:39 a.m. Eastern: 940 player rows, 40 team rows and 38 goalie rows. All games were pregame against history through November 3; status and goalie-start labels remain provisional. [All-game view](docs/archive/2026-11-04/games/README.md) · [November 4 handoff](docs/history/pregame-2026-11-04.md).
- **Promoted calibrated-opponent SOG as the primary selection for all-player NHL shots only.** Across 73 saved games / 2,621 player appearances, MAE is 1.024 vs 1.041 for default; paired game-bootstrap change −0.0169 (95% interval −0.0220 to −0.0119), with lower error in 54/73 games and a favorable point estimate on each of eight dates. Fantasy SOG remains default: 518 roster appearances, MAE 1.270 vs 1.284, paired interval −0.030 to +0.002. Today's frozen five-model bundle is unchanged; the published all-game view now opens on the calibrated shot model. No refit.
- Kalshi remains a read-only, matched winner benchmark and is not a forecast input. MoneyPuck lagged xG/xGA feeds the separate direct team-goal model; prior-season SOG and 5v5 xOnGoal remain in experimental shot-context inputs. The calibrated-opponent SOG trial itself mainly uses calibrated player means and a current NHL SOG factor.
- [Full season review](outputs/per_game_forecast/season_through_2026-11-03/README.md) · [Versioned scoreboard](outputs/per_game_forecast/scoreboard_through_2026-11-03/README.md) · [October 29 results](outputs/per_game_forecast/results_2026-10-29/README.md) · [October 30 results](outputs/per_game_forecast/results_2026-10-30/README.md).
- Matched market score reports: [October 29 direct model](outputs/per_game_forecast/probability_results_2026-10-29_direct/README.md) · [October 29 original model](outputs/per_game_forecast/probability_results_2026-10-29_original/README.md) · [October 30 direct model](outputs/per_game_forecast/probability_results_2026-10-30_direct/README.md) · [October 30 original model](outputs/per_game_forecast/probability_results_2026-10-30_original/README.md). Frozen feature metrics: [October 29](outputs/per_game_forecast/feature_results_2026-10-29/metrics.csv) · [October 30](outputs/per_game_forecast/feature_results_2026-10-30/metrics.csv).

Next: after today's slate is final, extend the same official history, score only saved pregame releases against matched actuals/quotes, validate coverage, and register the new vintage. Continue to preserve forecasts and quote snapshots; do not infer market returns or expand this promotion beyond all-player SOG without category-specific evidence.

## October 30 — pregame release, fantasy refresh and matched market benchmark

- Issued three games at 12:13 p.m. Eastern: 665 player rows across five models, 30 team rows and 32 goalie rows. All passed strict pregame timing, source-hash, coverage and count checks. Official history and TOI cover all 213 finals and 7,667 positive-TOI appearances through October 29.
- MoneyPuck shot input contains 17,780 unblocked events across 213 games; 80 are quarantined and 133 usable. Four PBP team-game SOG disagreements remain flagged. Direct team xG reconciliation quarantines 13 games overall; none are among the 11 October 29 target-slate games, all of which reconcile. Source-specific exclusions are not interchangeable.
- Refreshed ESPN roster/status/ownership/rules and the local Quinn fantasy report. Retained the existing fantasy TOI policy and defaults elsewhere. No unlocked benched skater has a game; matchup goalie-start minimum is already met. No roster transactions. No participation/model promotion.
- Froze direct-team and original-probability releases, four separate October 20 feature variants, and two version-matched Kalshi winner benchmarks against the same six quotes. All three fixtures mapped; spread $0.01. Depth/trade follow-up failed on DNS/network access and is not represented as collected. No market blend or trading.
- Four selected skaters need status review: Brennan Othmann (DAY_TO_DAY), Jake Middleton (UNKNOWN), Frederick Gaudreau (UNKNOWN), Josh Mahura (UNKNOWN). All goalies remain provisional/unconfirmed. No confirmed-lineup claim.

[Daily forecast readout](outputs/per_game_forecast/2026-10-30_20261030T161300Z_pregame_readout.md) · [Data-use and scoring handoff](docs/history/pregame-2026-10-30.md) · [Local Quinn report](reports/today/2026-10-30_quinn/README.md).

Next: after finals, acquire official results and complete fantasy stats; validate completeness; score the frozen main/TOI/goalie, direct-team, original probability/market and four feature variants on matched games. Keep the two probability benchmarks paired with their own model releases. Exclude void/cancelled/fair-price market resolutions; do not infer trading returns. Preserve original quotes and forecasts. Before puck drop, any new lineup/starter/quote observation must be separately timestamped; a refreshed forecast requires a new release.

## October 29 — pregame release, MoneyPuck inputs and matched Kalshi benchmark

- Issued all 11 games at 10:06 a.m. Eastern: 498 candidate skaters across five models, 51 goalie candidates across two, and 22 teams. All strict pregame/freshness/coverage/hash/count checks passed without a context-lag exception. Official history and TOI cover all 202 finals and 7,271 positive-TOI appearances through October 28. Forecasts and source vintages are preserved.
- MoneyPuck team data covers all 202 games. Direct team xG uses 191 reconciled games; 11 are quarantined for xG while official goals/schedule remain. The main shot-context audit excludes nine distinct games involving today's teams. Shot-level data contains 16,880 unblocked events across 202 games; 77 games are quarantined, leaving 125 usable. PBP has four team-game SOG disagreements. These are different source checks, not interchangeable coverage counts.
- Frozen October 26 team-model coefficients use new past-only features through October 28. Continued the four separate October 20 feature variants without refitting. Fantasy retains the adopted TOI policy and default other categories; neither MoneyPuck xG nor Kalshi changes fantasy goal/shot means. No participation-rule promotion.
- Captured all nine requested Kalshi series at 10:04 a.m. Eastern. Mapped 22 winner contracts to all 11 games, median spread $0.01, with rules/timestamps. Both original and direct-team probabilities have separate version-matched benchmark manifests using identical quotes. Added public orderbook/trade collector; all 22 depth observations available and trade pages complete at approximately 1:53 p.m. Eastern. The later depth/trade observations are explicitly distinct from morning quotes. No goalie-save contracts; player prop median volumes are zero. No market blend or trading.
- Preserved every lineup candidate and status: 395 identified selected skaters, with 13 selected non-ACTIVE labels (four DAY_TO_DAY, nine UNKNOWN) for review; one unidentified replacement fills the remaining lineup slot. No confirmed-lineup claim. ESPN roster/rules/next-period refresh completed. Quinn has four of three required goalie starts; Wallstedt/Kochetkov active, Saros benched with a game, all unconfirmed. No unlocked benched skater has a game. No transactions.
- Refreshed local game/fantasy/team/feature views and added a data-use report; archived October 27 views. 90 tests pass, including new orderbook complement/quantity, empty/crossed book and invalid-level tests. No remote publication performed.

[Today's complete data-use report](outputs/per_game_forecast/pregame_data_use_2026-10-29/README.md) · [Reproduction and scoring handoff](docs/history/pregame-2026-10-29.md) · [Pregame release](outputs/per_game_forecast/2026-10-29_20261029T140615Z_pregame_readout.md).

Next: obtain a separately timestamped near-puck-drop lineup/starter and quote observation; any refreshed forecast must be a new release. After finals, score the frozen main/TOI/goalie, direct-team, original probability/market and four feature variants on matched games. Keep the morning quote benchmark fixed and later observations separately labeled. Actual results and final lineup confirmations are not yet available.

## October 28 — expanded shots comparison and participation test

- Re-scored all six canonical daily slates against one actuals vintage: 59 games, 2,121 covered appearances, 423 saved fantasy appearances. Calibrated shots MAE 1.040→1.023 all-player; fantasy 1.292→1.277, paired interval [-0.033,+0.004]. Favorable point estimate survives every date omission, but fantasy game/date intervals both cross zero. Retain fantasy default and the current TOI policy; calibrated shots stays a challenger.
- Tested two fixed past-only selection rules on frozen candidate/injury/history inputs. Five-game frequency worsened selected nonparticipants 114→144; last-game priority plus frequency tiebreaker 114→116. Neither clearly improved team error. Reject both production replacements; preserve reusable screen and candidate audits.
- Original team goal bias +0.156 per team pooled, versus +0.641 yesterday; negative on three earlier dates. No blanket scoring correction. Saved injury labels include 11 candidate-game appearances marked IR/OUT that played: investigate timestamped returns/lineup confirmations rather than relaxing exclusions based on outcomes.
- [Decision and reproduction](docs/history/shots-participation-decision-2026-10-28.md) · [Full evidence](outputs/per_game_forecast/shots_participation_through_2026-10-27/README.md). Local research update; existing production models and frozen forecasts preserved.

Next: collect additional pregame status/lineup snapshots and prospective shots evidence. Any fitted participation probabilities need chronological training/validation and a separately frozen future trial.

## October 28 — first prospective check of October 27 updates

- Acquired official finals through October 27: 198 games; scored all 11 October 27 games against the canonical frozen releases without refitting. All 396 actual skater appearances covered, 21 selected lineup nonparticipants, 22 starting goalies with no count-identity exceptions.
- New team model goal MAE 1.523 vs original 1.617 per team; Brier 0.261 vs 0.268, both worse than 0.250 coin flip. New favorites 3/11 vs original 4/11. New-minus-original Brier bootstrap interval [-0.0484,+0.0338]: retain challenger status. Forecast goals 67.37 vs 55 actual (shootout bonus excluded).
- Fantasy TOI update improved MAE 2.232→2.064 minutes across 76 rostered appearances; Quinn's 15 observed skaters improved 2.167→2.045. Calibrated shots improved all-player MAE 1.030→1.010 and fantasy 1.176→1.131. Goalie context trial slightly worse than baseline (save MAE 5.219 vs 5.169). No model selection or coefficient changes based on one night.
- [Full local results and source provenance](outputs/per_game_forecast/results_2026-10-27/README.md). Reproducible comparison: `scripts/review_frozen_model_results.py`; main evaluation: `data/processed/forecasts/daily_evaluation_2026-10-27_20261028T214857181958Z`. No October 27 Kalshi benchmark scored. Results not yet published to Pages.

Next: accumulate more frozen prospective slates, examine scoring overprediction and lineup participation across dates, and preserve a matched pregame market benchmark before assessing market comparisons.

## October 27 — two implemented model changes, including October 26 results

- Acquired yesterday's three games: 187 finals through October 26. Refreshed the season review and versioned main-model history. The new training study uses 2,624 games (2023–24/2024–25), a separate 1,312-game validation season, and all 187 current games as the recent test. Prior-season rates are whole-season priors; every current-game feature excludes its entire date.
- **Implemented fantasy ATOI policy v2:** select usage-trial TOI only, preserving default other categories. Fantasy TOI MAE 2.1644→2.0145 minutes, delta -0.1499 [-0.2127,-0.0826], 37/48 games improved, advantage survives each date omission. Effective October 27; older reports retain old policies. Saved default TOI and source-model lineage preserved. Config `config/fantasy_category_policy.json`; reusable selection `src/fantasy/forecast_policy.py`.
- **Implemented fitted team goal/win model v2:** regularized Poisson offense/opponent goal rates, home, back-to-back/rest, and xG/xGA. Selected xG variant on prior-season goal likelihood only; refit historical data before recent test, then refit through October 26 for future production. Current 187-game goal MAE 1.4175→1.4048, Brier 0.2425→0.2350 vs simple goal-history baseline. Brier delta interval [-0.01485,+0.00011]; no established superiority. On shared old 48-game cohort new Brier 0.2421 vs old 0.2409: preserve old forecasts. Enabled as a challenger, not a proven replacement. Upstream corrected xG training overlap explicitly documented.
- Frozen production parameters and historical pre-test parameters saved in `outputs/per_game_forecast/team_model_update_through_2026-10-26/`. `config/team_goal_model_active.json` enables team-context issuance automatically in `issue_daily_forecasts.py`; target-date training leakage and code/source hashes fail closed. Updated probability evaluator accepts the new provenance format. No manual/home/rest bonuses fitted to one slate.
- Issued October 27 all 11 games using fresh official/ESPN/MoneyPuck inputs through yesterday. Canonical team context is latest complete pregame `team_context_daily_2026-10-27_20261027T132258Z`; earlier standalone release preserved, never double-count. Training snapshot lacked yesterday's xG; latest issuance snapshot covers all 187 games. Invalid xG quarantined while official goals/schedule retained. Main player forecasts and goalie baselines preserved; direct team forecasts are separate.
- Updated fantasy report applies new ATOI policy. One of three matchup goalie starts recorded; Wallstedt/Saros active, no unlocked benched skater with a game. No roster transactions. Published review must distinguish the 187 reconstructed team-model tests from 48 saved daily-model tests. 85 tests pass, including same-day feature exclusion, missing xG handling, fitted-effect serialization and category-only selection.

[Model decision](docs/history/model-update-2026-10-27.md) · [Training/test report](outputs/per_game_forecast/team_model_update_through_2026-10-26/README.md) · [New team forecasts](outputs/per_game_forecast/team_context_daily_2026-10-27_20261027T132258Z/README.md).

Next: score the canonical October 27 releases (ATOI policy and team-context version separately), acquire new pregame Kalshi quotes for a matching model-only/market-only comparison, and fit participation/goalie duration only after preserving temporal validation. No calibrated category-win or confirmed-lineup claim.

## Results refreshed through October 25

- Acquired all 184 finals through October 25, including all 12 October 24 games and five October 25 games. Validated 6,623 positive-TOI appearances and complete TOI joins. No October 25 daily forecasts exist; those five games are observed data/coverage gaps, never reconstructed predictions.
- Scored the original October 24 main, feature and separate probability releases without refitting. The complete daily comparison now covers 48 games across five dates, 1,725 forecast-covered appearances and 347 saved fantasy appearances. October 24: 430/432 actual skaters forecast-covered; T. Mitchell (ANA, 8484262) and A. Hayes (PIT, 8482993) lacked forecasts. Twenty-five selected identified skaters did not appear.
- All-player calibrated SOG MAE 1.0257 vs default 1.0425. Fantasy calibrated 1.3090 vs default 1.3172; paired change -0.0081, exploratory 95% [-0.0284,+0.0128]. Default remains fantasy baseline. Goalie October 24 counts use 22 eligible starts; Jarry and Vejmelka fail official SA=SV+GA identity and remain visible but unscored for counts.
- First prospective probability test: 12 games, one home outcome per game. Model Brier 0.2496, saved Kalshi midpoint 0.2255, 50/50 0.2500. Model favorite accuracy 6/12, market 8/12. These are NHL-outcome scores, not exchange settlement/P&L verification. No market blend or calibration promotion from one slate.
- Re-scored all three frozen feature slates on the same actuals vintage: 35 games. Control SOG MAE 5.3387; D-only 5.4101, quality 5.3409, combined 5.3784. All paired intervals cross zero. Updated broader goal/xG screen: 1,312 prior-season games and 167 reconciled current-season games; no reliable benefit. Seventeen team-file games and 69 shot-file games quarantined; shot-level comparison covers 115 games. D goals 104 vs xG 100.8 on the same usable games.
- Updated versioned history, results, rolling scoreboard, fantasy/role uncertainty, injury/lineup audits, defense/xG review and site navigation. October 24 pregame pages archived and current forecast pages labeled historical with links to results. Saved fantasy skater projections/actuals retain original active/bench labels, not inferred final ESPN decisions. No new pregame slate issued in this results-only update.

[Results](outputs/per_game_forecast/results_through_2026-10-25/README.md) · [Season](outputs/per_game_forecast/season_through_2026-10-25/README.md) · [Probability/Kalshi](outputs/per_game_forecast/probability_results_2026-10-24/README.md) · [Broader review](outputs/per_game_forecast/broader_model_review_through_2026-10-25/README.md).

Next: resolve official goalie count discrepancies via future source vintages, improve participation/EV-PP opportunity and goalie duration, keep separate prospective probability/market samples, and issue a fresh pregame slate before the next forecast test. 82 tests pass, including probability timing, paired population, invalid-probability and rescheduling checks.

## October 24 broader validation, market benchmark and pregame release

- Acquired/validated all 167 official finals through October 23: 6,011 positive-TOI appearances, complete TOI joins. Scored October 22's exact frozen main and feature releases, re-evaluated all four saved dates, and appended content-addressed prediction/actual/evaluation history. [Review](outputs/per_game_forecast/season_through_2026-10-23/README.md), [scoreboard](outputs/per_game_forecast/scoreboard_2026-10-24/README.md).
- Full daily comparison now 36 games/1,295 appearances/262 saved fantasy appearances/72 goalie starts. Added all-category fantasy/role paired uncertainty, leave-one-date-out sensitivity, goalie interval coverage and starter scores. Calibrated all-player SOG MAE 1.0263 vs default 1.0435; fantasy opponent-only 1.3226 vs default 1.3259, interval crosses zero. Default retained for fantasy.
- [Broader screen](outputs/per_game_forecast/broader_model_review_2026-10-24/README.md): 1,312 prior-season games plus 155 reconciled current-season games, strict whole-date lag, fixed prior/recent window and blend. Goal/xG replacement or blend has no reliable incremental benefit. Historical corrected xG is retrospective development evidence, including upstream model-training overlap. Twelve current team-file games and 62 shot-file games remain quarantined in their respective analyses.
- Defense scoring description covers all 167 games; same-game goals/xG covers 105 usable games, preserving every player. D goals 95 vs xG 90.0 is not proven finishing skill. Combined 23-game prospective D trial delta -0.088 SOG MAE, interval [-0.436,+0.261]; no promotion. Saved lineups contain 68 selected identified nonparticipants across four dates. ACTIVE is not confirmed participation; injury label discrepancies retained.
- New independent-Poisson/tie-split probability baseline is a separate experiment: retrospective 36-game Brier 0.238 vs 0.250, interval crosses zero. Frozen prospectively for all 12 October 24 games. Mapped 24 Kalshi winner contracts, median spread $0.01, with contract rules and pregame timestamps; no market blend. Prop liquidity and missing depth/last-trade time limit usage. KXNHLSAVE also empty; KXNHLGOAL has 127 contracts, median volume zero.
- Issued today's 12-game bundle (552 skaters across five models, 57 goalie candidates across two), continued exact October 20 feature coefficients, and refreshed local game/fantasy/history/results pages. Four matchup goalie starts already meet the three-start minimum; active Wallstedt/Cooley, benched Saros, all unconfirmed. Daily acquisition usage unresolved. October 22 pages archived. No remote push or transactions performed. 79 tests passed before the broader analysis; final checks recorded in task response.

[Model decisions and next tests](docs/history/model-priorities-2026-10-24.md). Next priorities: saved participation and replacement EV/PP opportunity; goalie rest/start/duration; validated special-teams and score/venue-adjusted xG; shift-based D pairing and PP-unit exposure. Backfill Kalshi candles strictly before fixed NHL pregame cutoffs, inspect depth/staleness, and compare market-only/model-only before fitting a blend. Score October 24 main, feature and probability releases after finals without refitting. Preserve the first probability issuance; historical screens do not expand its prospective sample. Unattended scheduling remains disabled.

## October 22 matchup clarification and model priorities

Refreshed ESPN roster/categories at 5:04 p.m. Eastern without changing frozen predictions. The fantasy report now separates 2 active goalie slots from the cumulative 3-start matchup minimum, shows conditional 2/3/4-start outcomes, names active versus benched goalies, and displays goalie game times. Saved matchup comparison is 6 categories ahead, 4 behind, 1 tied, subject to qualification. Explicit roster-snapshot overrides preserve both source timestamps.

[Performance-based priorities](docs/history/model-priorities-2026-10-22.md): prioritize goalie start/duration and interval calibration; retain calibrated opponent as the all-player SOG challenger, default for fantasy, and separate frozen defense trials. Do not turn small-subgroup point estimates or one-night diagnostics into arbitrary model corrections. 77 tests pass, including cumulative-start/active-slot, bench exclusion, injury/lock and same-team scenario checks.

## October 22 pregame release and permanent history

- Issued all 12 October 22 games before puck drop: 544 skaters across five models, 58 goalie candidates across two models, 24 teams. Strict freshness/coverage/hash checks passed without a context-lag exception. [Readout](outputs/per_game_forecast/2026-10-22_20261022T204633Z_pregame_readout.md).
- Refreshed official history through October 21: 153 finals and 5,507 positive-TOI appearances, complete TOI joins. ESPN refreshed at 4:45 p.m. Eastern; rules/next-period roster also refreshed. Quinn has two saved goalie starts against a three-start minimum; no pending next-period roster changes. Daily acquisition usage remains unresolved.
- Updated matchup, fantasy, feature-trial and history pages; preserved October 20 under `docs/archive/2026-10-20/`. October 20 completed results remain dated; October 21 adds no saved daily-model games.
- Continued four feature variants on October 22 using the exact frozen October 20 coefficients with fresh past-only inputs, no refit or promotion. [Trial](outputs/per_game_forecast/feature_evidence_2026-10-22/README.md). PBP has two team-game SOG disagreements; 55 MoneyPuck shot-quality games remain quarantined. Main team-volume source covers all 153 games.
- Implemented content-addressed append-only prediction/actual/evaluation snapshots and a canonical-vintage season/7-day/30-day scoreboard. [History](outputs/per_game_forecast/scoreboard_2026-10-22/README.md). Full daily bundles only; older/export-only cohorts remain separate. Mutation detection, idempotent registration and corrected-actual version preservation tested.
- Fixed issuance preflight to reject a missing template before network acquisition. The October 17 setup template is absent on this machine; used the available October 9 template with matching selected parameters and freshly rebuilt current-season inputs.

Next: acquire October 22 finals, evaluate the exact frozen main and feature releases, and append the new results vintage. Extend the scoreboard with interval/probability calibration and role subgroups; retain paired uncertainty in detailed reviews. Confirm near-game lineups/starters, resolve usable starts and daily transaction limits before recommendation optimization. Unattended scheduling remains disabled.


## Expanded multi-date performance review — October 21, 2026

[Research report](outputs/per_game_forecast/season_through_2026-10-20/multi_date.md) · [Published history](https://erinyep.github.io/Rink-Lab-2027/history/).

- Re-evaluated every locally available complete daily-model cohort against the same official actuals through October 20: 24 pregame games (October 10, 12, 20), 864 player appearances, 179 saved fantasy appearances and 48 goalie starts. Canonical saved version per date selected by creation time, never by error. Late forecasts excluded.
- Audited all 151 finals/5,435 positive-TOI appearances; saved season-rate policy covers 69 games/2,422 appearances. The remaining baseline gaps are not filled with postgame reconstructions. Baseline and daily cohorts overlap; counts must not be summed.
- Full daily models: calibrated opponent player SOG MAE 1.042 vs default 1.058; paired delta -0.0167 (game-bootstrap exploratory 95% [-0.0241,-0.0093]), lower errors in 20/24 games. Candidate nearly ties at 1.043. Only three dates, so within-date dependence and changing inputs limit claims.
- Fantasy subset: opponent-only 1.348/default 1.350 vs calibrated 1.361/candidate 1.364. Full-daily team SOG candidate leads (4.227 vs default 4.448). Goalies: opponent saves 4.959 vs baseline 5.221, GA 1.093 vs 1.085. Do not promote one winner across populations/categories.
- Added conservative October 17 publication-safe exports for 12 disjoint team/goalie games. Combined 36-game team SOG MAE calibrated 4.215, candidate 4.218, default 4.429. Mixed evidence tiers remain labeled; no missing player forecasts invented. Transfer the original October 17 bundle to extend full-player/fantasy evaluation.
- Older October 9 issued simulations/independent opponent and goalie runs (4 games) remain separate. New defense/quality experiment has only 11 prospective games; its 51-game retrospective screen does not increase prospective sample size.
- New outputs include every date/category, paired fantasy/all-player uncertainty, leave-one-date-out sensitivity, coverage by date and source registry. Producer: `scripts/publish_multi_date_review.py`, following `scripts/review_season_to_date.py` and the archived October 17 export audit. PBP context source still ends October 19 and is labeled; this task does not infer newer PBP data.


## First prospective feature evaluation — October 21, 2026

[October 20 results](outputs/per_game_forecast/results_2026-10-20/README.md) · [Published results](https://erinyep.github.io/Rink-Lab-2027/results/).

- Acquired official final boxscores/scoring summaries through October 20 (151 season finals); all 11 October 20 games complete. Main and new feature release hashes verified against unchanged pregame artifacts; no refit or best-run selection.
- Main models: individual SOG calibrated-opponent MAE 1.037 vs default 1.051 on 396 appearances; paired difference -0.014, exploratory 95% interval [-0.025,-0.005]. Opponent-only leads team SOG (4.775 vs default 4.898) and fantasy SOG (1.388 vs 1.395 on 83 appearances), but those paired intervals include zero.
- New team feature trials: bias control 5.792, D-only 5.344, shot quality 5.574, both 5.342. D-only paired change -0.449, 95% interval [-0.949,+0.056]; all feature intervals cross zero. This reverses the retrospective point estimate but is not stable evidence or an improvement over the main team model. Keep cohorts separate.
- Goalie opponent context improves saves 6.440→6.152 and GA 0.913→0.890 across 22 starts; paired intervals cross zero. Save intervals cover only 59.1%. Starter Brier 0.429 vs uniform 0.553; shared provisional probability model, not two independent improvements.
- All 396 actual skaters have forecasts, but selected lineup overlap is only 369/395: 26 selected identified players absent; 27 actual players outside the selected identified lineup. One Colorado replacement was unidentified. Retain all 102 modeled nonparticipants as missing conditional outcomes, not zeros.
- Saved-input component diagnostics: TOI -0.0048 MAE, recent rate +0.0120, calibration -0.0107, matchup -0.0096. Ordered/interacting SOG accounting, not causal importance or stable player attribution. D/F/fantasy splits and per-player outcomes published.
- No models promoted. Repeat the frozen experiment on unseen slates; prioritize near-game lineup/starter confirmation and interval calibration. Report all fantasy categories and goalie duration separately. Producer: `scripts/publish_daily_protocol_review.py` (October 20 first-test readout); generic frozen-trial scoring remains `scripts/evaluate_feature_evidence.py`.


## Feature evidence completed before October 20 games

[Report and per-player/team contribution tables](outputs/per_game_forecast/feature_evidence_2026-10-20/README.md) · [Published searchable evidence](https://erinyep.github.io/Rink-Lab-2027/evidence/).

- Existing usage-trial SOG accounting reconciles 498 candidate players, 395 selected players and 22 team means (one unidentified Colorado replacement). TOI/rate/calibration/matchup contributions are ordered forecast movements, not causal or independent importance.
- Saved October 10/12 cohort: 468 appearances across 13 games. Calibration contributes the clearest overall SOG improvement (-0.018 MAE); fantasy subgroup instead worsens +0.022 at this ordered stage. Recent rate and matchup changes do not show a reliable aggregate gain. No per-player predictive importance established.
- Fixed-design retrospective screen: train October 5–12 (50 games), hold out October 13–19 (51 games). Team SOG MAE: bias control 4.621, PBP D 4.634, shot quality 4.823, both 4.813. All incremental benefit intervals cross zero. Quarantines preserved; missing features use training-only imputation. Corrected current downloads are not historical as-of vintages.
- Four experimental team-volume variants refitted through October 19 and frozen before puck drop for all 11 October 20 games, with coefficient/sample-size/contribution tables. No replacement of main models. Config: `config/pregame_feature_audit.json`; producer: `scripts/publish_feature_evidence.py`.
- After acquiring final actuals, score without refitting: `scripts/evaluate_feature_evidence.py --evidence outputs/per_game_forecast/feature_evidence_2026-10-20 --actuals <refreshed-actuals> --out <new-evaluation-directory>`. It rejects late trials and scores identical completed games for every variant; missing finals stay unscored.
- Next: accumulate prospective performance, archive daily source vintages, inspect fantasy/role subgroups, and acquire shift-based deployment before D-pair/PP claims. These tests address SOG, not all categories or goalie performance.


October 20 publication refresh: GitHub Pages matchup and fantasy views now use today's 11-game frozen bundle. Root links/date labels and category SVG were refreshed; October 17 pages are archived under `docs/archive/2026-10-17/`. Fantasy report handles nonfinite ESPN goalie rates as unavailable; no transactions performed.

Latest completed milestone: [October 20 season audit and issuance](#season-to-date-audit-pregame-release-and-defense-events--2026-10-20). All 140 finals acquired; 11-game pregame bundle issued. The October 17 reports below are preserved historical context.

## Active plan — 2026-10-17

Make the next phase answer: **Which start/sit, add/drop or streaming decision
improves our actual fantasy matchup?** Keep the hockey research foundation;
connect forecasts to league scoring, usable starts and concise recommendations.
This checklist supersedes the priorities in the historical notes below.

### Working local baseline — October 17

Python 3.12 environment and six NHL season snapshots rebuilt on this machine.
[Today's public-data forecasts](outputs/per_game_forecast/2026-10-17_daily_2026-10-17_20261017T171641Z_pregame_readout.md)
cover 13 games pregame and one late game; all 120 final games through October 16
and 4,319 positive-TOI appearances validated. Five skater models and two goalie
scenarios are finalized. The one-command runner passed an end-to-end public-mode
run; 49 unit tests pass. Issued bundles are retained separately.

Completed: standalone MoneyPuck acquisition, date-aware finalizer, explicit
public-only mode, ESPN freshness gate, and refresh/build/finalize orchestration.
Fixed positive-TOI coverage validation without discarding zero-minute source rows.

**ESPN connected — October 17, 1:30 p.m. Eastern:** local credentials verified;
read-only refresh returned six teams, 134 rostered and 1,572 available players.
[New league-aware bundle](outputs/per_game_forecast/2026-10-17_daily_2026-10-17_20261017T173051Z_pregame_readout.md)
issued for 13 pregame games and one late game. The full refresh/build/finalize/
validation runner passed with fresh ownership, injuries and an ESPN benchmark.
Earlier public-only bundles remain frozen. Lineups/starters remain provisional;
optimized start/sit and transaction recommendations are still pending.
Transfer historical `data/raw/` and `data/processed/` from the other machine to
retain older prospective evaluations. See [local setup](docs/LOCAL_SETUP.md).
Remaining priorities: release validation/freshness automation, permanent
scoreboard, exact scoring and usable-start value. No unattended schedule enabled.

### Daily category report working — October 17

[Quinn’s report and interactive charts](reports/today/README.md) now combine the
frozen default forecasts with verified H2H category scoring, roster eligibility,
individual-game lineup locks and a next-period roster audit. Charts show saved
category gaps, selectable conditional skater means, and the roster schedule;
streamers sort by category with one-start active-slot feasibility. SVG export,
CSV downloads and source hashes are included. 54 unit tests pass; Chrome checks
passed for charts, controls, mobile overflow and SVG downloads.

User-reported Byram → Pionk move is reflected accurately: ESPN retains Byram as
FUTURE_DROP today and includes Pionk in scoring period 20. Today's saved roster
has no unlocked benched skater with a game. Do not assume Pionk can start today.
The calendar uses the next-period roster for later dates as a static scenario.

There is no fantasy-points objective in this category league. Compare category
tradeoffs, keeping ATOI, GAA and SV% exposure-weighted. The daily runner now
builds the report for team 5 via `config/fantasy_report.json`; public-only mode
skips it. Reports are timestamped local artifacts, not live dashboards.
Remaining work: verify effective transaction dates and daily acquisition usage,
extend slot feasibility to future days and attainable replacement/drop choices,
then log prospective decisions and outcomes in the permanent scoreboard. No
category-win probabilities or automatic transaction recommendations are issued.

### GitHub report packaging — October 17

A reviewed static report is packaged under `docs/report/` with a README SVG
preview. Enable Pages once from `main` → `/docs`; see
[GitHub Pages setup](docs/GITHUB_PAGES.md). Credentials, raw source snapshots
and local generated datasets remain ignored. Today’s acquisition lock now
sets new-add usable starts to zero after the first scheduled game.

### All-NHL matchup reading view — October 17

[All 14 NHL game predictions](docs/games/README.md) now pair the existing frozen
team forecasts against official away/home identities. Each card compares goal
means, provisional goal/shot ranges, scoring edge, assumed shot leaders and
separate full-start goalie scenarios. All five skater models and both goalie
variants remain selectable. Thirteen pregame games show by default; late-issued
NJD–WSH is separately labeled. No model refit or new win-probability claim.

The live report is at `https://erinyep.github.io/Rink-Lab-2027/games/`; GitHub
Pages is enabled. The daily runner also generates an NHL view inside each local
bundle. Regenerate the reviewed Pages copy explicitly with
`scripts/build_nhl_outlook.py --bundle <issued-bundle>` before committing it.
59 unit tests and Chrome model/filter/chart/goalie/mobile checks pass.
Goal models still need fitted opponent/goalie adjustments and prospective
calibration; current scoring leans are comparisons of conditional means.

### 1. Make daily forecasts reliable

- [x] Finish standalone MoneyPuck acquisition and the date-aware daily finalizer.
- [ ] Generalize date-specific postgame evaluation/readout text.
- [x] Run refresh → skater/goalie forecasts → finalization → coverage checks in
  one command with an explicit target date. Record source cutoffs, freshness,
  hashes, game IDs and issuance times; label late games separately.
- [ ] Address missing players using official rosters and recent participants.
  Keep probability of playing separate from production conditional on playing;
  keep goalie starts, relief and expected duration distinct.
- [ ] Add scheduled execution, retries and alerts after the credential-free
  runner and freshness gates are reliable.

### 2. Build one permanent prospective scoreboard

- [ ] Create an append-only prediction/result history and derived
  `model_scoreboard.csv` (Parquet if useful). Preserve issued predictions and
  version actuals/source corrections rather than rewriting history.
- [ ] Key records by model/version, issuance, game and player/team; retain input
  cutoffs, forecast timing, ownership snapshot and coverage/missingness flags.
- [ ] Report MAE, RMSE, bias, coverage and probability calibration for the season
  and rolling 7/30-day windows. Compare matched pregame samples with paired
  game-cluster uncertainty.
- [ ] Break out forwards, defensemen, goalies, fantasy-rostered players, waiver
  candidates and shot-volume groups. Keep aged baseline and late forecasts
  distinct from fresh prospective comparisons.

Evidence to carry forward: in the October 10/12 trial (13 games, 468 matched
skater appearances), candidate/default SOG MAE was 1.0445/1.0646 and team MAE
3.4791/4.0672. Default retained a small, uncertain fantasy-subgroup edge
(1.3108/1.3253). Keep default as baseline and candidate as challenger; these
results do not justify promotion or blanket corrections.

### 3. Define fantasy value and ship a concise daily view

- [x] Validate exact category scoring, roster slots/eligibility and saved
  roster/waiver/schedule inputs; do not invent a points total for H2H categories.
- [ ] Resolve daily acquisition usage and effective transaction dates; evaluate
  category-aware decision gains in the scoreboard.
- [ ] Estimate replacement value by eligible slot and **usable** starts under
  lineup constraints. Rank start/sit and streamer choices by incremental matchup
  points, accounting for the displaced player and transaction limits.
- [x] Create `reports/today/` with roster/availability actions, category charts,
  streamer slot fit and downloads. Label conditional forecasts and source times.
- [ ] Add validated incremental category value and concise start/sit tradeoffs
  when feasible alternatives exist; keep transaction gates explicit.
- [ ] Keep detailed diagnostics in `reports/model_health/`, reviewed weekly.
  Log recommendations and alternatives as issued, then evaluate realized
  decision gains against the saved baseline choice.

### 4. Improve opportunity and role before adding model complexity

- [ ] Model EV/PP/SH minutes, PP role and participation explicitly, using
  past-only rolling usage and shrunk player-rate estimates.
- [ ] Acquire and validate NHL play-by-play: attempts, strength-state exposure,
  shot locations and defensible rush/rebound or sequence features. Use ixG only
  from a documented source/model; do not treat current D production proxies as
  measured chance creation.
- [ ] Test position × role interactions and fitted team/opponent, rest and
  home/away effects. Check player totals against expected team opportunity.
  Saved context fields are not evidence of fitted predictive value.
- [ ] Freeze TOI-only, rate-only and context-only ablations on unseen games;
  assess fantasy and position subgroups before adopting changes.

### 5. Add challengers, distributions and matchup simulation

- [ ] After the feature pipeline is validated, compare one boosted-tree
  challenger with the interpretable baseline using chronological holdouts and
  prospective issuance. Test count models such as Poisson/negative binomial.
- [ ] Calibrate count probabilities and predictive ranges; evaluate goalie
  shot-volume and goals-allowed effects separately. Existing simulation ranges
  remain provisional until validated.
- [ ] Once joint forecasts and roster constraints are credible, simulate the
  remaining matchup and compare legal transactions by expected points or win
  probability under the league's actual scoring format. Account for shared
  game/team uncertainty rather than assuming independent player outcomes.

### Defer

More manual calibration constants, elaborate defense proxies, bespoke long
postmortems, conclusions from tiny model shootouts, and marginal all-NHL MAE
optimization without fantasy benefit. NCAA translation, player similarity and
exotic tracking features remain longer-term research tracks.

## Historical milestones and reference plans

Retained for provenance and commands. Dates and unfinished checklists below are
historical; use the active plan above to choose new work.

## Project Goal

Build a reproducible hockey analytics research environment using R and Python
to investigate player talent, repeatability, predictive value, and
NCAA-to-NHL translation.

The central research question is:

> Which measurable player actions represent repeatable talent, which contribute
> meaningful value, and which predict future NHL performance?

---

## Season-to-date audit, pregame release and defense events — 2026-10-20

Read [season results through October 19](outputs/per_game_forecast/season_through_2026-10-19/README.md)
and [source quality/shot-quality chart](outputs/per_game_forecast/season_through_2026-10-19/source_quality.md).
All 140 final regular-season games acquired and validated: 5,039 positive-TOI
skater appearances. Saved season-rate baselines cover 2,422 appearances in 69
games; 71 games lack a saved baseline. The prospective five-model daily sample
remains 13 October 10/12 games, not 140. Older October 9 issued simulations,
opponent SOG and goalie trials are re-evaluated separately; postgame reconstructions
remain excluded. Baseline SOG MAE over covered appearances is 1.043, bias +0.092.
This selects the latest saved pregame snapshot per whole game and represents a
changing issuance policy, not a fixed-version full-season backtest.

Daily trial candidate/default player SOG MAE remains 1.044/1.065 and team MAE
3.479/4.067. Default retains the saved fantasy-player edge, 1.311/1.325.
Opponent goalie saves improve 4.188→3.949 but GA worsens 1.231→1.264.
Additional October 17 published exports provide 12 publication-safe team/goalie games: team SOG MAE candidate/default 4.200/4.392; goalie saves trial/baseline 4.298/4.249 (earlier advantage reverses), GA 1.334/1.366. Full player forecasts remain unavailable locally; transfer the original bundle for complete evaluation. Continue comparison without promotion or new blanket calibration.

Completed now:

- Acquired official NHL PBP for 140 games: 16,025 attempts, no missing shooter
  positions/coordinates. Two team-game SOG disagreements quarantine both games.
  New all-strength/5v5 inputs include D attempts, unblocked attempts, SOG,
  near-net attempts, D scoring involvement and 10-second teammate followups.
  Followups are temporal associations, not passes, possession chains or causal
  creation. No D-pair or on-ice rate claim without shifts.
- Standalone MoneyPuck team refresh covers all 140 games. Acquired published
  shot data: 11,613 unblocked events, 124 original fields. Forty-nine games have
  an official SOG disagreement and are quarantined for shot-quality summaries.
  Derived missing-position fallback uses same-game NHL boxscores (164 missing
  raw positions, zero unresolved). Credit MoneyPuck.com; raw files unchanged.
- Future daily builds save lagged PBP and optional D xG/expected-rebound context,
  with explicit cutoff/quarantine/sample sizes. No coefficients fitted.
- Public read-only Kalshi snapshot across seven requested NHL series assesses
  coverage/spreads/volume. Quotes remain unmapped and unused by forecasts; this
  cannot reconstruct historical pregame markets. No orders/account access.
- Fixed issuance's zero-TOI population mismatch, replaced hard-coded October 10
  finalization text, added full-release timing/freshness/coverage/category/count
  checks, preserved immutable goalie parent provenance, and enabled repeated
  dated releases without overwriting prior bundles.

Latest [October 20 pregame release](outputs/per_game_forecast/2026-10-20_20261020T125723Z_pregame_readout.md):
11 games, 22 teams, 2,490 player/model rows, 110 team/model rows and 102
goalie/model rows, released 12:57:39.690935 UTC (8:57 AM EDT; consult manifest for exact
completion). All five skater/two goalie models are present. Colorado has one
unidentified lineup replacement; other lineups and all starter shares remain
provisional. Original forecasts/actual fields preserved. Earlier October 20
release checks are retained as separate artifacts; use this latest bundle:
`data/processed/forecasts/daily_2026-10-20_20261020T125723Z/`.

The integrated `scripts/run_daily_forecasts.py` also supports the PBP/shot-quality inputs and publishes matchup/category views. The projection-only command below is useful when those personal report views are unnecessary.

Single-command future issuance (set target date explicitly):

```sh
rink-lab.venv/bin/python scripts/issue_daily_forecasts.py \
  --date 2026-10-21 \
  --template-forecast data/processed/forecasts/per_game_20262027_20261009T195052Z
```

This refreshes official finals, scoring, TOI, ESPN, MoneyPuck teams/shots and
PBP, builds skaters and goalies, then finalizes only if every scheduled game is
still at least ten minutes away, retrievals/injuries are at most six hours old,
and preceding-day history is complete. MoneyPuck lag requires an explicit
`--allow-context-lag` exception and remains visible. `--prepared-inputs <JSON>`
reuses freshly acquired input paths; that build/finalize path was exercised end
to end, with the refresh subcommands also run individually. No scheduler enabled.
Morning issuance does not verify evening lineups; run again nearer puck drop.

Next experiments, in order:

1. Resolve MoneyPuck/NHL shot revisions before depending on broader xG features;
   retain quarantines and test coverage bias from missing games/teams.
2. Acquire/validate NHL shifts for D-pair minutes, linemates and PP deployment.
   No event-level passing/entry claim from standard PBP alone.
3. Freeze TOI-only, rate-only, matchup-only and D-context-only variants on unseen
   games. Use paired game uncertainty, role/fantasy subgroups and calibration;
   test shot quality/rebound inputs only after source and exposure checks.
4. Map Kalshi contracts/rules to NHL IDs, collect actual pregame quote histories,
   depth and last-trade times, and evaluate market-only versus model-only before
   blending. Do not equate winner probability with expected SOG.
5. Schedule the runner on an available host with retries, idempotence, secret
   handling and failure alerts. Keep personal ESPN credentials/snapshots local.

Full source recommendations and official links: [data-source strategy](docs/DATA_SOURCE_STRATEGY.md).

## Weekly review and defense opportunity inputs — 2026-10-16

Read [October 12–15 weekly review](outputs/per_game_forecast/week_2026-10-12/README.md).
All 32 final games and 1,151 positive-TOI appearances reviewed; 1,119 have older
October 9 baseline forecasts and 32 are missing. Only two games this week have
issued five-model and goalie trials. All nine skater/team categories and three
goalie count categories are exported; missing challenger forecasts are never
reconstructed. Official boxscores and scoring summaries refreshed through
October 15: 118 season games. All frozen daily trials re-evaluated using those
actuals, preserving prior evaluations and predictions.

Source corrections since October 14: October 13 shots changed for Zach Benson
1→0, Dylan Cozens 1→2, Brady Skjei 2→3. Covered actual SOG becomes 863 instead
of 862; baseline MAE becomes 1.015. Earlier readouts remain archived snapshots.

Published two charts, all-team defense proxies and player/team SOG contribution
tables. Biggest mean absolute forecast movement in the scored October 10/12
usage trial comes from calibration (0.120 SOG), recent shot rate (0.111), matchup
(0.068), then TOI (0.036). These are sequential accounting effects, not causal
importance or independently validated feature gains. Signed realized player
error changes are included. Rest, PP/EV context and ESPN benchmarks currently
have no fitted forecast effect. Candidate remains the leading overall SOG
challenger; preserve default and the fantasy subgroup comparison.

`src/fantasy/diagnostics.py` now computes date-exclusive D shots/game, team shot
share, assist credits/game and shots/60 summed D-player minutes. Future daily
builds save `defense_opportunity_context.csv`; no D coefficient is fitted or
applied yet. This is direct defensemen production, not measured chance creation
or pair effects. Next, acquire NHL play-by-play for D attempts, strength-specific
exposure and D-involved sequences leading to shots/chances. Define distinct
opportunities explicitly before modeling them; use past-only shrinkage and
future-game D-only ablations alongside TOI-only/rate-only/context-only trials.

Postgame automation: `scripts/update_weekly_review.py` runs official acquisition,
scoring validation, re-evaluation of specified frozen bundles, tables and charts
in one command. It stops on errors and requires a new output directory. Example:

```sh
rink-lab.venv/bin/python scripts/update_weekly_review.py \
  --start 2026-10-12 --end 2026-10-15 \
  --baseline data/processed/forecasts/per_game_20262027_20261009T195052Z \
  --evaluations \
    data/processed/forecasts/daily_evaluation_2026-10-10_20261016T172526291855Z \
    data/processed/forecasts/daily_evaluation_2026-10-12_20261016T172526055112Z \
  --out outputs/per_game_forecast/week_2026-10-12_next_refresh
```

Priorities: (1) finish fresh, complete pregame issuance and date-aware finalizer;
(2) define/acquire stronger D opportunity measures; (3) freeze component ablations
on unseen games with game-cluster uncertainty and role/fantasy checks; (4) add
scheduled execution, retries, freshness gates and alerts once the runner is
credential-free and reliable. No unattended schedule is enabled in this update.

## October 13 review completed — 2026-10-14

Read [October 13 results and recommendations](outputs/per_game_forecast/2026-10-13_results_readout.md).
All 16 final games, scoring summaries and goalie actuals are acquired. The
October 13 daily run was never issued in this workspace: only the default
forecasts saved October 9 cover this date. No challenger, goalie or team
simulation was recreated after results. Keep these aged baseline results
separate from the October 10/12 five-model prospective comparison.

Coverage: 575 positive-TOI skater appearances, 558 covered, 17 missing and one
additional zero-TOI boxscore row. All nine conditional means are present for
covered appearances. Default SOG MAE 1.0135; predicted 896.51 versus 862 actual.
Goals 99.46/109, assists 166.07/192, PPP 58.26/59. Defensemen account for 31.26
of the 34.51 excess predicted shots; forwards are close in aggregate. Treat
position/role differences as a new hypothesis, not fitted correction factors.
Saved fantasy cohort: 105 appearances, SOG MAE 1.2575; Quinn's 17 players total
39.36 predicted/33 actual. Saved ownership and injuries are from October 9.

Earlier prospective trial evidence is now pooled: 13 October 10/12 games,
468 matched skater appearances, 26 team observations and 96 fantasy appearances.
Candidate/default shot MAE 1.0445/1.0646; team MAE 3.4791/4.0672. Candidate
improves 11/13 games; paired game-bootstrap delta -0.0201, exploratory 95%
interval [-0.0314, -0.0086]. Default retains a small fantasy MAE edge
(1.3108/1.3253); that difference is uncertain. Usage improves TOI MAE from
2.2681 to 2.1078. Opponent-only adds no clear benefit. Across 26 goalie starts,
opponent saves MAE 3.949 versus baseline 4.188, but GA MAE worsens 1.231 to
1.264. October 13 has 32 starter/34 active goalie actuals but no forecasts.

Next session, in order:

1. Finish the standalone MoneyPuck acquisition and date-aware finalizer, then
   orchestrate refresh, skaters, goalies, finalization and coverage checks in one
   command. Require/record injury freshness, actual source cutoff and all game
   IDs. Set the next target date explicitly; the October 13 commands below are
   archived templates and must not be reused as a purported pregame issuance.
2. Use official rosters plus recent participants and flagged position priors to
   address the missing-player audit. Keep participation separate from conditional
   rates; do not sum every ESPN-pool player as a playing lineup.
3. Keep default as the baseline and candidate as the leading all-player/team
   challenger. No new blanket shot cut or stronger opponent factor. Isolate
   TOI-only, shot-rate-only and context-only variants on future unseen games;
   test EV/PP exposure and position/role calibration with shrinkage.
4. Improve goalie starter and duration modeling. Keep full-start forecasts,
   actual starts, relief and empty-net time distinct. Validate shot-volume and
   GA effects separately rather than promoting the entire goalie trial.
5. Continue paired chronological evaluations with MAE, RMSE, bias, game-cluster
   uncertainty and discrete probability calibration. Player shot intervals
   currently cover 92–93%; discreteness prevents interpreting this alone as
   proof of excessive dispersion. October 13 exact-count accuracy is unavailable
   because no saved integer guesses were issued.

Readout generator: `scripts/write_october_13_review.py`; artifact bundle:
`data/processed/forecasts/october_13_review_20261014T135613Z/`.
NHL actuals: `data/processed/forecasts/fantasy_game_details_20261014T135057Z/`.
Team sums in this review condition on actual participants and are diagnostics,
not frozen pregame team forecasts. Forecast data/settings were preserved.

## Archived plan: October 13 Frozen Frenzy projections (not executed)

**Paused before issuance at the owner's request. No October 13 projections or
input refreshes were run as part of this handoff.** Confirm the official NHL
October 13 schedule and earliest start when resuming; do not assume a game count
or that every game starts in the evening. Use NHL game dates across midnight UTC.

### Findings to carry forward

- Read [October 12 results](outputs/per_game_forecast/2026-10-12_results_readout.md)
  and [October 10/11 review](outputs/per_game_forecast/recent_results_2026-10-12.md).
  October 12's prospective sample is only two games: candidate SOG MAE 1.006
  versus default 1.055 per player, and 3.611 versus 5.805 per team. All models
  missed the exact team SOG count in all four team observations.
- Keep **default as baseline**, candidate as the leading all-player/team SOG
  challenger, and all five existing skater models for comparison. On 96 combined
  October 10/12 fantasy-player appearances, default still leads candidate
  (SOG MAE 1.311 versus 1.325). Do not apply another blanket shot reduction or
  increase opponent-factor strength based on these outcomes.
- Usage improved October 12 TOI MAE from 2.278 to 2.066 minutes, but its shot
  forecasts did not beat candidate. Later isolate TOI-only, rate-only and
  context-only changes, plus position/PP-role calibration, on future holdouts.
  Fantasy ownership is an evaluation subgroup, not a hockey skill feature.
- Keep both goalie models. Opponent context improved saves MAE from 5.076 to
  4.041 on four starters, but worsened GA error. Start shares are provisional;
  full-60-minute forecasts do not model pulls/empty-net time. Evaluate goalie
  outcomes separately from team totals.
- The immediate problem is input freshness and lineup assumptions: October 12
  injuries were about 50 hours old and MoneyPuck lacked recent games. All 72
  evening skater appearances had forecasts, but assumed named lineups matched
  only 70. Refresh inputs before drawing conclusions about stronger adjustments.
  NHL fitting history ended October 11; no October 12 outcomes entered fitting.

### Ordered checklist for the next session

1. **Finish small release prerequisites first.** Extract the existing MoneyPuck
   download logic in `scripts/evaluate_october_9.py` into a standalone acquisition
   command; do not run the old evaluation merely to download data. Save a new
   immutable snapshot with URL, retrieval timestamp and hash. Generalize
   `scripts/finalize_daily_bundle.py`: its date, game counts, history counts and
   Montreal/Philadelphia replacement text still describe October 10. Derive
   them from the new manifest/coverage tables. Run the relevant tests after fixes.
2. **Refresh availability and statistical inputs.** Run the commands below in
   order, recording each printed output path. Refresh ESPN injuries/ownership
   close to issuance and check lineup/starter information. Acquire every final
   game through October 12, complete fantasy/goalie scoring details, and refresh
   EV/PP/SH TOI and the ESPN projection benchmark. The history script supports
   `--reuse`, but a full fetch also picks up source corrections. Never edit raw
   snapshots manually or substitute current season totals containing target-day
   results for cutoff-safe game history.
3. **Refresh and validate MoneyPuck separately.** The official source already
   used is `https://moneypuck.com/moneypuck/playerData/careers/gameByGame/all_teams.csv`.
   Inspect each team's latest eligible game, paired rows, missingness and NHL
   shot-count disagreements; retain the existing quarantine/neutral-fallback
   flags. A new download timestamp alone does not establish current coverage.
   If publication lags, document the actual cutoff and affected teams. Do not
   silently reuse `team_games_20261010T201108Z` as a fresh input.
4. **Build and finalize together, before puck drop.** Use the existing frozen
   model settings in `config/daily_forecast_trial.json` and the commands below.
   Build all five skater models and both goalie models, then finalize the three
   reader tables. Do not refit or promote a model while issuing this comparison.
5. **Check the release.** Match every official scheduled game ID and both teams;
   inspect missing players, fallback/replacement labels, injury exclusions and
   provisional starter shares. Check duplicate IDs, missing means, all model
   populations, goalie SA = saves + GA, and team SF = opponent SA. Confirm
   statistical inputs are strictly before October 13, injury timestamps are
   current, and every claimed pregame forecast was actually issued before that
   game's start. Keep already-started games explicitly late. Record source
   hashes, leave outcomes blank, and preserve the final issued bundle unchanged.
6. **Publish the local handoff.** Link `player_projections.csv`,
   `team_projections.csv`, `goalie_projections.csv` and the dated readout from
   `outputs/per_game_forecast/README.md`; document any source lag. Keep generated
   datasets local under the existing ignore rules. Update this checklist with
   actual issuance time, paths and coverage once the run is complete.

Commands for later, from repository root. Set the uppercase path variables to
the outputs of the preceding steps; these are templates, not an unattended
runner. `MONEYPUCK_SNAPSHOT` requires the standalone refresh step above.

```sh
rink-lab.venv/bin/python scripts/refresh_forecast_inputs.py --seasons 20262027
rink-lab.venv/bin/python scripts/acquire_current_game_history.py --through 2026-10-12
# Set BOXSCORE_HISTORY to the newly printed raw history directory.
rink-lab.venv/bin/python scripts/complete_fantasy_game_stats.py \
  --boxscore-snapshots "${BOXSCORE_HISTORY:?set refreshed raw history path}"
# Set GAME_HISTORY to the newly printed enriched fantasy history directory.
rink-lab.venv/bin/python scripts/acquire_game_toi.py --before 2026-10-13 \
  --season 20262027 --boxscore-snapshot "$BOXSCORE_HISTORY"
# Set GAME_TOI to the new player_game_toi.csv; ESPN_SNAPSHOT to fresh ESPN raw data.
rink-lab.venv/bin/python scripts/export_espn_projection_benchmark.py \
  --espn-snapshot "${ESPN_SNAPSHOT:?set refreshed ESPN path}" \
  --out "${ESPN_BENCHMARK:?set a new processed benchmark CSV path}"

rink-lab.venv/bin/python scripts/build_daily_forecasts.py --date 2026-10-13 \
  --template-forecast data/processed/forecasts/per_game_20262027_20261009T195052Z \
  --game-history "${GAME_HISTORY:?set enriched history path}" \
  --boxscore-history "$BOXSCORE_HISTORY" \
  --moneypuck-snapshot "${MONEYPUCK_SNAPSHOT:?set refreshed MoneyPuck path}" \
  --game-toi "${GAME_TOI:?set refreshed TOI CSV path}" \
  --espn-benchmark "$ESPN_BENCHMARK"
# Set DAILY_BUNDLE to the newly printed daily_2026-10-13_* directory.
rink-lab.venv/bin/python scripts/build_goalie_game_forecasts.py \
  --simulation "${DAILY_BUNDLE:?set new daily bundle path}" \
  --injury-context "$DAILY_BUNDLE/inputs/pregame_injury_context.csv" \
  --game-history "$GAME_HISTORY" --boxscore-history "$BOXSCORE_HISTORY" \
  --output-root "$DAILY_BUNDLE/inputs"
# Set GOALIE_BUNDLE to that command's output; fix finalizer wording before use.
rink-lab.venv/bin/python scripts/finalize_daily_bundle.py \
  --bundle "$DAILY_BUNDLE" --goalies "${GOALIE_BUNDLE:?set new goalie bundle path}"
```

After games finish, acquire final boxscores/fantasy details and use
`scripts/evaluate_daily_forecasts.py --bundle <issued-bundle> --actuals
<enriched-actuals> --boxscores <raw-boxscores>` to create a separate evaluation.
The evaluator now supports missing wide views and an explicit `--goalie-source`
for separately issued goalies, without rewriting frozen forecasts. Generalize
the October 12-specific narrative in `scripts/write_daily_evaluation_readout.py`
before reusing it for a later date. Compare common positive-TOI appearances,
fantasy subsets and goalie starters separately; report pregame-only headline
errors, bias, count accuracy and interval coverage with game-level uncertainty.

Resume prompt: **“Run the October 13 Frozen Frenzy checklist in NEXT_STEPS;
refresh inputs, freeze all games before their starts, finalize all five skater
and both goalie models, and link the player/team/goalie projections.”**

## October 12 night evaluation — 2026-10-13

Read `outputs/per_game_forecast/2026-10-12_results_readout.md`. Discovered and
verified the subsequently issued skater run `daily_2026-10-12_20261012T225309Z`
and separate goalie run `goalies_2026-10-12_20261012T225455Z`. Both preceded the
two evening games. Florida–Buffalo was already final and remains a late-only
diagnostic. This supersedes the earlier review's statement that no new October
12 run had yet been issued.

Primary sample: 72/72 skater appearances, four teams, four goalies. SOG MAE:
default 1.0554, candidate 1.0061, opponent 1.0643, combined 1.0128, usage 1.0281.
Team SOG MAE: 5.8045, 3.6113, 6.2190, 4.0605, 4.3153 respectively. Candidate
also wins the 18 fantasy-rostered appearances (0.9547 vs default 1.0273), but
default remains slightly better over the combined 96 October 10/12 fantasy
appearances (1.3108 vs 1.3253). Continue comparison; no promotion from two games.
Usage TOI MAE improves 2.278 to 2.066 minutes. Goalies: opponent saves MAE
4.041 vs baseline 5.076, but GA error slightly worse. Four starts are too few
to validate an across-the-board goalie change.

Evaluation output: `data/processed/forecasts/daily_evaluation_2026-10-12_20261013T125524789050Z/`.
Wide tables derived from frozen long tables because the original bundle was
not finalized. Evaluator now accepts explicit `--goalie-source` and supports
missing wide views or absent goalie forecasts without inventing projections.
All recorded source hashes verified. Original forecasts remain immutable.

Input problem: injuries were from October 10 (~50 hours old); MoneyPuck also
lacked the more recent updates. Before another daily issuance, refresh these
sources and enforce/document freshness, confirm available lineup/starter info,
and finalize the skater/goalie bundle together. Statistical inputs themselves
ended October 11 and contained no target-day outcomes. Named lineup overlap
was 70/72. Readout generator: `scripts/write_daily_evaluation_readout.py`.

## Recent-results review before October 12 evening games — 2026-10-12

Read `outputs/per_game_forecast/recent_results_2026-10-12.md`. Retrieved all
86 completed regular-season games through October 11 plus the final October 12
Florida–Buffalo game in a separate recent-game snapshot. All 18 newly completed
games October 10–12 have an older saved default forecast; October 11 lacks a
newly issued multi-model/goalie run. Evaluate that baseline with its October 9
issue date, not as reconstructed new-model performance.

Primary five-model comparison: October 10's eleven pregame games, 396/396 skater
appearances, 22 teams and 22 starters. SOG MAE: default 1.0662, candidate 1.0514,
opponent 1.0664, combined 1.0516, usage 1.0543. Team SOG MAE: 3.751, 3.455,
3.763, 3.531 and 3.523 respectively. Candidate improves 9/11 games; usage 5/11.
Game-cluster bootstrap accompanies the readout; separate late-game metrics.

Important subgroup reversal: on 78 saved fantasy-rostered appearances, default
shot MAE is 1.376 versus candidate 1.411; default predicted 199.11/216 actual
shots, candidate 184.35/216. Do not strengthen blanket SOG calibration or
promote candidate for fantasy decisions based on pooled league performance.
Test pregame shot-rate, TOI/PP-role and position calibration strata using future
holdouts, not fantasy ownership as a hockey mechanism. Usage TOI MAE improves
2.266 to 2.115 minutes; isolate TOI/rate/context effects in future experiments.
Goalie opponent trial has mixed results: starter saves MAE 3.932 versus 4.027,
but slightly worse SA and GA. No broad goalie-model promotion.

Reusable `scripts/evaluate_daily_forecasts.py` writes separate evaluated
artifacts and preserves frozen forecasts. `scripts/write_recent_model_readout.py`
reproduces the readout. Older evaluator supports `--completed-only` and records
unfinished game IDs. A display-only rookie fallback-label bug was corrected for
future daily runs; the frozen underlying rates already used position shrinkage.

Before the next release: refresh availability/starter information, retain default
and candidate comparison, and improve lineup assumptions. Only 377/395 named
skaters in the pregame lineup scenarios appeared, although player forecasting
coverage was complete. October 12 predictions have not been newly issued by
this evaluation task; first remaining game starts 7 PM Eastern.

## October 10 daily release — 2026-10-10

Primary readout: `outputs/per_game_forecast/2026-10-10_pregame_readout.md`.
Reader bundle: `data/processed/forecasts/daily_2026-10-10_20261010T203436Z/`.
Use the wide `player_projections.csv`, `team_projections.csv`, and
`goalie_projections.csv`; detailed simulations/audits remain in the same folder.

Refreshed NHL season reports, schedule, rosters, ESPN league availability,
69-game history through October 9, complete fantasy scoring/goalie details,
2,484 game-level strength-specific TOI rows, and ESPN season projection benchmark.
Current season reports include October 10 activity, so model current rates are
rebuilt from games strictly before October 10. Fourteen games are retained;
three already-started games are explicitly late, eleven are pregame.

Five skater models issued: default, candidate, opponent_form_sog_trial,
calibrated_opponent_sog_trial, and usage_shot_context_trial. The fifth uses
last-five-game TOI/rate with fixed completed-history priors and team context
combining prior-season SOG and lagged 5v5 xOnGoal. No settings were optimized on
October 9. Nine NHL/MoneyPuck shot-disputed games are quarantined from current
chance updates. Original opponent/hybrid formulas remain separate comparisons.

Roster candidates now include prior-game players absent from the current roster,
with explicit review labels; missing player history receives completed-season
position priors. Montreal and Philadelphia team scenarios each require one
unidentified defense replacement; production is included transparently without
an invented NHL ID. Player and team coverage remains visible. Sparse count
constraints PPP<=G+A and goals<=shots are applied with before/after audit fields.

Goalie pipeline now uses supplied cutoff-safe game history for current rates,
separate completed-season priors, injury exclusions, and per-game issue timing.
Full-60 projections remain conditional; starts/duration/pulls are not calibrated.

Next: score the eleven prospective games on matching populations; test PP/EV
deployment and rest features, which are currently contextual columns. Validate
calibration, usage, raw opponent and xOnGoal effects separately over later games.
Current EDGE aggregates are excluded because a prior-date cutoff is unavailable.
Confirmed lineups/starters, calibrated participation and goalie-duration models
remain research tasks. No baseline promotion. Thirty-eight Python tests pass.

## Combined calibration/opponent trial — 2026-10-10

Added `calibrated_opponent_sog_trial` to the consolidated player/team tables
with `scripts/build_hybrid_trial.py`. Candidate shot and assist calibration is
retained; SOG also receives the frozen opponent/form factor. Goals and other
means remain candidate values. This fourth model was created after observing
October 9: retrospective exploratory results, never an issued pregame forecast.
Shot MAE on 143 common appearances: candidate 1.048, hybrid 1.050, default
1.058, opponent 1.059. Team MAE on identical refreshed lineup scenarios:
hybrid 7.816, candidate 7.823, opponent 8.862, default 8.870. No promotion.

Missing context receives a flagged neutral factor; a missing player SOG mean
requires a documented pregame prior. Jake O’Brien now has a SOG-only prior from
the frozen process model's past-position prior. Other categories/participation
remain unknown. Actual CBJ skater Damon Severson was absent from the saved
official roster context; repair roster acquisition/coverage prospectively,
without inserting postgame participants into a claimed pregame lineup.
Valid zero-rate estimates are preserved; sparse-history shrinkage remains a
separate validation question. Source shot-count disagreements remain flags.

Feature/source priorities: `docs/SHOT_FORECAST_FEATURES.md`. Next validation
should isolate calibration, opponent context, TOI/participation and strength
state features through chronological ablations with game-cluster uncertainty.

## October 9 evaluation and expected-shot acquisition — 2026-10-10

Completed all four final games with NHL boxscores and scoring summaries. Filled
the four consolidated tables; preserved frozen forecasts and a pre-evaluation
archive. Read `outputs/per_game_forecast/october_9_results_readout.md`.
143/144 positive-TOI skaters have simulation forecasts. Candidate shot MAE was
1.048 versus default 1.058; opponent trial 1.059. Keep default until a larger
chronological comparison supports promotion. Team lineup overlap is 139/144;
address lineups, TOI and rookie fallback before increasing opponent strength.

Acquired MoneyPuck's published team game history and October 9 xOnGoalFor,
xOnGoalAgainst, xGoalsFor and xGoalsAgainst. These describe observed chances,
not pregame predictions. Source shot counts differ from NHL for CBJ (45/47)
and WPG (16/17); discrepancies are retained and official NHL team SOG is scored.
Player shot outcomes use individual skater stats, which need not sum to the
official team totals. New script: `scripts/evaluate_october_9.py`.

Next: build cutoff-safe lagged MoneyPuck features by strength state with
prior-season shrinkage. Compare raw SOG, unblocked attempts, xOnGoal and xGoals
in chronological held-out windows. Reconcile source gaps before interpreting
chance rates. Improve goalie starter probabilities, duration/pull assumptions
and team/goalie shot reconciliation; evaluate starter and relief roles separately.
Do not feed October 9 postgame chance measures into October 9 predictions.

## Consolidated October 9 reading view — 2026-10-09

Primary reader-facing folder: `data/processed/forecasts/october_9_review/`.
Four tables: `simulation_summary.csv`, `team_projected_vs_actual.csv`,
`goalie_projected_vs_actual.csv`, and `game_team_coverage.csv`, with README and
provenance manifest. All models share one player table; goalie simulations and
rate projections share one goalie table. Latest injury labels are explicit,
without overwriting original issue labels or frozen source runs.

Team rows distinguish original and refreshed-injury lineup scenarios. Added
refreshed-lineup aggregates derive from frozen pregame means and lineup rules;
their consolidation time is not a new pregame issue time. Compare models within
the same lineup version. Actual fields remain blank until evaluation. Regenerate
with `scripts/consolidate_october_9.py`; it blocks overwriting populated actuals.
Use this consolidated view for the next postgame comparison rather than editing
the many frozen source folders. All prior research gates remain outstanding.

## Late October 9 pregame opponent SOG trial and injury correction — 2026-10-09

Frozen around 6:55 PM EDT before first puck drop. Refreshed ESPN status completed
at 22:53:52 UTC. Added a separate SOG trial for all four games, 178 modeled official
roster skaters, and a refreshed 18-skater team scenario for every team:
`data/processed/forecasts/opponent_sog_trial_2026-10-09_20261009T225456Z/`.
Formula: baseline SOG × sqrt(shrunken own SF/league SF × shrunken opponent
SA/league SF), with 20 league-average pseudo-games for each team rate. Adjustment
range: −1.75% to +1.86%. Fixed unvalidated assumptions, no prior-season team
priors or schedule-strength correction. Own-team form can double-count historical
player context; test incremental value. Other player means remain unchanged.

Injury audit: individual conditional-if-plays means correctly retain unavailable
players, but they are not unconditional forecasts. Team scenarios block saved
OUT/IR/SUSPENSION statuses. Previously goalie start shares did not block these
labels; fixed with a shared normalized status rule and renormalization. Fresh
IR labels set Hellebuyck and Korpisalo start shares to zero. If every candidate
is blocked, shares remain unknown rather than inventing a starter. DTD/UNKNOWN
and ACTIVE are not confirmed dressed lineups; roster-membership and participation
models remain incomplete. Original frozen artifacts are preserved.

Revised goalie artifact:
`data/processed/forecasts/goalies_2026-10-09_20261009T225533Z/`.
Twenty-one Python tests pass, including injury exclusion and all-blocked unknowns.
For evaluation use the explicitly versioned late trials alongside the original
models; do not silently substitute a new lineup while attributing all error changes
to the rate adjustment. Next: confirmed starter/lineup vintages, sparse-history
shrinkage, prior-season attack/defense priors and schedule-adjusted chronological
validation. No calibrated participation probabilities or injury recovery model.

## Added October 9 pregame goalie baseline — 2026-10-09

See the [goalie readout](outputs/per_game_forecast/october_9_goalie_readout.md).
New artifact: `data/processed/forecasts/goalies_2026-10-09_20261009T224516Z/`.
All four games/eight teams/18 official-roster goalies have separate historical
and opponent-context full-60-minute forecasts, SA/SV/GA simulations, provisional
start shares and team-win support proxies. All ESPN-rostered goalie rates are
exported even for teams not scheduled tonight. Fixed initial priors: 200 shots,
600 goalie minutes, ten team-context games and one start pseudo-count per goalie.

Excluded inconsistent player-season goalie rows from event-rate fitting, retained
all source values in an audit, and used valid completed-season league priors for
missing history. This is an explicit provisional alternative to source repair,
not resolution of the goalie data exceptions. Starts are used as separate role
observations. Twenty Python tests pass, including save-count identities and
exception exclusion. Original skater and team-scenario artifacts remain frozen.

Next: evaluate goalie SA/SV/GA conditional errors and start-share Brier scores
after tonight's final games; separate relief/partial starts from the full-60
scenario. Acquire confirmed starter vintages and prior-season role coverage,
validate prior strength and team/opponent effects chronologically, resolve count
exceptions and implement goalie decision/OT/pull logic. Start shares and win
proxies are uncalibrated. Historical save percentage is not opponent-adjusted
shot-quality talent. Add skater opponent effects as a separate future candidate.

## Current resume point: October 9 pregame simulations — 2026-10-09

Completed the [October 9 simulation/status readout](outputs/per_game_forecast/october_9_simulation_readout.md),
which also explains default October 8 performance, the candidate and improvement
priorities. All four games (SEA–DET, NYR–WSH, PIT–CBJ, ANA–WPG) and all eight
official roster lists are verified. Simulated 178 of 179 roster skater/game
entries; one lacks history and is explicitly retained. Official roster inclusion
does not establish that a player dresses. No GP or TOI threshold was applied.

- Refreshed NHL season reports and schedule around 3:45 PM EDT; refreshed ESPN
  completed before final forecast/simulation creation around 3:51 PM EDT. Exact
  UTC retrieval/build times are in manifests and the readout. Data remain 642
  observed skaters and 60 appeared goalies; 134 fantasy roster entries and 1,570
  available entries. Cumulative game/season reconciliation passed again.
- Default and frozen candidate receive 10,000 seeded conditional simulations
  per player/game. SOG/assists/hits are Poisson; goals are binomial conditional
  on shots, points=G+A, PPP is binomial conditional on points. Preserved
  conditional means, injury labels, count identities and missing model coverage.
- Stored summary quantiles/probabilities and 100 whole-number example draws per
  player/model. These are provisional, not calibrated predictive intervals.
  PIM, +/−, TOI, participation and goalie outcomes are not simulated.
- Scored fixed Poisson assumptions on all 351 October 8 appearances. One each
  of assists/SOG/HIT had positive actuals with zero forecast means, yielding
  infinite full NLL. Failures are reported, not excluded. Positive-mean residual
  diagnostics suggest checking extra variance but cannot select dispersion here.
- Latest frozen run:
  `data/processed/forecasts/simulation_2026-10-09_20261009T195119Z/`.
  Forecast inputs: `data/processed/forecasts/per_game_20262027_20261009T195052Z/`.
  Raw roster/schedule context:
  `data/raw/nhl/snapshots/simulation_context_20261009T194825Z/`.
- Seventeen Python tests and existing R pagination/population tests passed;
  simulation count identities, expected means, reproducibility and impossible
  outcome diagnostics are tested. Source/output hashes are recorded.

### Active next tasks (older dated entries below are historical)

October 9 team-total trial added before puck drop:
`data/processed/forecasts/team_trial_2026-10-09_20261009T201330Z/`.
All eight teams/four games have default and candidate totals for G/A/SOG/HIT/
points/PPP, decimal means, an analytical modal whole-number guess, simulated
exact-total probabilities and provisional ranges. Actual/error/exact-match fields
remain blank until final games. The scenario assumes 12F/6D: eligible last-game
appearances first, then predicted baseline TOI; saved OUT/IR/SUSPENSION labels
excluded, DTD/UNKNOWN retained. Every roster player and selection reason is
retained in a lineup audit. This is an unconfirmed lineup scenario, not a valid
unconditional team forecast. It does not replace the frozen individual run.

Implementation: `scripts/build_team_total_trial.py`; 18 Python tests pass.
Team goals exclude shootout deciding goals and goalie scoring contributions.
No cross-player dependence or team goal/assist accounting constraint is fitted.

Full team implementation remains a separate next step: acquire timestamped
announced/projected lineups and scratches; model correlated participation, allow
11F/7D as well as 12F/6D, cover no-history players, incorporate role/opponent
context and team/player scoring dependence. Validate means, exact-count
probabilities and intervals chronologically. Compare non-shootout team goals
and official player-summed hits, with lineup error separated from rate error.

1. [ ] Evaluate the frozen October 9 run only after all four games are final,
   comparing identical appearances, probabilities, log scores and interval
   coverage. Preserve unavailable/absent rows and game/date clustering.
2. [ ] Add and chronologically validate position-prior shrinkage for sparse and
   zero-count histories as a separate candidate; the current multiplicative
   correction cannot fix zero-mean support failures. Do not refit on October 8
   and still call it untouched.
3. [ ] Acquire prior-season game logs and historical roster eligibility. Current
   season logs are complete, but participation and rolling TOI are not fitted.
   Establish non-overlapping game train/validation/test windows before tuning
   current-season updates, TOI response and rookie priors.
4. [ ] Fit a negative-binomial alternative using training/validation only, then
   assess held-out probabilities/interval coverage. Add joint category/team
   dependence only after marginal distributions pass checks.
5. [ ] Resolve goalie count exceptions and minimum-start rules, chronologically
   validate the new provisional goalie start/rate and opponent-context baselines,
   then feasible replacement and lineup decisions.

These are unresolved research gates, not completed merely by producing draws.

## October 8 evaluation and full current-season game archive — 2026-10-09

Completed the [October 8 readout](outputs/per_game_forecast/october_8_readout.md)
without refitting the October 6–7 calibration candidate. Ten games, 351 matched
appearances and 68 scoring-roster appearances. Baseline/candidate SOG MAE:
1.1092/1.0908; assists MAE: 0.4185/0.4141. Candidate totals undershot both
categories and assist bias worsened. Keep weighted history as the live default;
one-night gains do not establish stable superiority.

- Refreshed NHL season reports, schedule and ESPN around 3:25 PM EDT. Current
  observations: 642 skaters, 60 appeared goalies (one source-count exception),
  134 scoring-roster entries, 1,570 available entries; 116 skaters forecasted,
  18 goalies remain unmodeled.
- Acquired all 65 final current-season regular-season boxscores through October
  8 (four October 9 games still pending). Stored 2,340 skater/game rows and 260
  goalie/game rows, including unused backups. Official scoring summaries fill
  PP assists and PPP; skater G/A and PP goals reconcile with boxscores.
- All 642 cumulative skater IDs match latest season reports across GP, G, A,
  points, SOG, HIT, PIM, +/−, PPP and TOI. Preserved one game-level goalie
  SA=SV+GA exception and undefined zero-TOI backup ratios.
- All 18 ESPN snapshot ratio checks passed: ATOI=TTOI seconds/GP,
  GAA=GA×3600/goalie TOI seconds, SV%=SV/SA. This settles the observed snapshot
  arithmetic, not historical eligibility or unknown minimum goalie starts.
- Detected duplicate ESPN identities for Legault and Agozzino. Retained alias
  rows in audits, checked forecast agreement, and counted each NHL player/game
  once during evaluation. No October 8 skater team-shot exceptions.

Next: acquire prior-season game and roster-eligibility history, define chronological
train/validation/test windows, evaluate rolling TOI and participation, and assess
calibration over more dates. October 8 is now observed evaluation data; do not
retune using it and still label it untouched. Frozen factors remain unchanged.

## October 6–7 model diagnosis and experimental calibration — 2026-10-09

Completed the [diagnosis and recommendations](outputs/per_game_forecast/october_6_7_model_recommendations.md)
before reading October 8 outcomes. Shot overprediction decomposed into 10.45
shots associated with TOI error and 30.45 remaining rate residual. Fantasy
roster TOI was slightly low, so a blanket ice-time reduction is unsupported.

Added a separate, unvalidated pooled SOG/assist calibration candidate with
200 pseudo expected events anchored at ratio 1: SOG ×0.92588, assists ×0.96229.
Goals remain unchanged; points are recomputed. Preserved baseline columns,
unknown participation, and injury review flags. Settings and calibration dates
are frozen in `config/game_calibration_candidate.json`. October 8 candidate
forecasts are a retrospective reconstruction from saved pregame features,
not a forecast issued before the games. Live baseline remains unchanged.

Next: evaluate unchanged baseline and frozen candidate on identical October 8
appearances before further tuning. Extend chronological evaluation and eligibility
coverage before promotion; do not interpret six games as 213 independent trials.

## October 6–7 game review and refreshed forecasts — 2026-10-08

Completed the first frozen game-level diagnostic; see the
[readout](outputs/per_game_forecast/october_6_7_readout.md). Acquired all 12
regular-season final boxscores (432 skater/game rows). Only six games had saved
pregame scheduled forecasts: the October 6 artifact was created after six games
had started. Never reconstruct those earlier predictions with refreshed totals.

- Evaluated 213 appearances: predicted/actual G 38.84/37, A 66.03/56,
  SOG 351.91/311. This is a small conditional-production diagnostic, not tuning
  evidence or proof of game-level calibration. Retained absent and unresolved rows.
- Flagged Florida's October 6 sum of skater SOG (29) versus team SOG (30);
  preserved source counts and reported the exception. Cause remains unresolved.
- Refreshed current-season NHL summary/TOI/realtime and separate goalie reports,
  schedule and ESPN at approximately 4:30 PM EDT. Skater validation passed:
  630 skaters; 56 goalies with one count exception. ESPN: 134 scoring-roster
  entries, 116 forecasted skaters and 18 unmodeled goalies; 1,568 available entries.
- Rebuilt unchanged baseline and exported October 8 forecasts for ten games,
  with conditional means and preserved injury labels. Exact snapshots, coverage,
  and rerun commands are in the readout. Generated data remain Git-ignored.
- Existing 11 Python tests and R pagination/population checks passed; the
  review also ran successfully offline from preserved boxscores.

Next: extend frozen chronological game-level comparisons; investigate predicted
versus observed TOI and SOG/minute before adjusting shot rates. The participation,
rolling-TOI and chronological update-validation tasks below remain outstanding.

## Per-game forecast baseline — 2026-10-06

Implemented the first ELWAY-inspired rate comparison; see
[methodology and commands](docs/PER_GAME_FORECAST.md) and
[results](outputs/per_game_forecast/README.md). This supersedes older statements
below that no historical forecast or ESPN snapshot exists. It does not mark the
full opportunity/goalie/replacement pipeline complete.

- Refreshed official NHL summary, TOI, realtime and separate goalie reports for
  2021–22 through 2026–27. The current season contains 617 reported skaters and
  53 goalies; one current goalie source-count identity exception remains flagged.
- Validated all six skater seasons, retaining every player. Frozen split:
  development 2023–24, selection 2024–25, held-out evaluation 2025–26.
- Compared last-completed-season rates, recency-weighted history, and a visible
  minutes × event-rate model with shooting-conversion shrinkage. Validation
  narrowly selected the weighted baseline; preserve the process model as a
  candidate rather than choosing it after inspecting test results.
- Held-out evaluation includes 820 returning skaters. The selected model's
  goals/assists MAE is approximately 5% lower than the last-season baseline;
  shots MAE is effectively unchanged. These are season-average per-game errors,
  not evidence of individual-game accuracy, calibrated intervals, or causal skill.
- Refreshed ESPN: six teams, 134 scoring-roster entries, 1,566 available entries.
  All 117 rostered skaters receive conditional forecasts; 17 goalies remain
  unmodeled. Preserve the documented pending-drop roster/waiver overlap.
- Added current-season updates and rookie shrinkage fallbacks, both provisional
  until evaluated at game cutoffs. Exported upcoming skater/game conditional means
  and the seven-day schedule-only reference. Participation probabilities and
  unconditional game expectations remain unknown.

### Next implementation tasks, in order

1. [ ] Acquire game-level skater events/TOI and historical roster eligibility with
   source coverage checks. Distinguish missed appearances from missing coverage;
   today's ESPN roster cannot reconstruct historical eligibility.
2. [ ] Implement and evaluate the existing
   [participation and rolling-TOI specification](docs/EXPECTED_OPPORTUNITY.md),
   using non-overlapping chronological train/validation/test game windows.
3. [ ] Evaluate the current-season updating rule and no-history fallback at those
   cutoffs, then multiply calibrated appearance probability by conditional event
   means. Add opponent/role effects only against this baseline.
4. [ ] Resolve goalie count exceptions and verify ESPN ATOI/category aggregation,
   then fit separate goalie-start and goalie-rate baselines.
5. [ ] Add uncertainty, feasible replacement and matchup decisions only after the
   preceding gates; retain all roster/identity/data limitations in exports.

---

## ESPN Fantasy connection milestone — 2026-10-03

A read-only connection to the private ESPN Micro League is now working through
`espn-api`, with credentials kept only in the local `.env`. The connector uses
the macOS system trust store via `truststore` so Homebrew Python can validate
ESPN's HTTPS certificate chain without disabling SSL verification.

The first timestamped league snapshot completed successfully:

- Raw snapshot: `data/raw/espn/snapshots/espn_2027_20261003T160748Z`
- Processed crosswalk: `data/processed/espn/espn_2027_20261003T160748Z`
- Teams: 6
- Rostered players: 132
- Available players: 1,560
- Current matchups: 3
- Matchup/category rows: 108
- ESPN→NHL crosswalk: 1,017 matched, 674 unmatched, 1 ambiguous

Current ESPN tooling:

- `src/fantasy/espn_client.py`: authenticated read-only league connection
- `src/fantasy/espn_snapshot.py`: normalized timestamped snapshot pipeline
- `scripts/test_espn_connection.py`: connection smoke test
- `scripts/refresh_espn_snapshot.py`: live league refresh command
- `docs/ESPN_CONNECTION.md`: credentials, setup, and snapshot documentation
- `requirements-espn.txt`: isolated connector dependencies

### Resume here when ESPN/fantasy work restarts

1. [ ] Build a latest-snapshot report that automatically selects the newest ESPN
   snapshot and prints all six team rosters plus ESPN position eligibility.
2. [ ] Measure ESPN→NHL crosswalk coverage specifically for the 132 rostered
   players, list every unmatched or ambiguous rostered player, and fix high-value
   crosswalk gaps before broad free-agent cleanup. Never force an ambiguous match.
3. [ ] Identify the user's fantasy team in the snapshot and produce a concise
   current-roster view with lineup slot, eligibility, NHL team, injury status,
   and NHL player ID where matched.
4. [ ] Validate current H2H category extraction, including category names,
   directionality, ratio handling, and ESPN's ATOI aggregation behavior.
5. [ ] Filter the available-player pool to NHL-matched, fantasy-relevant players
   and build the first waiver/add-drop candidate report. Keep performance
   projection separate from current ESPN totals and ownership context.
6. [ ] Add league-aware replacement value/FVAR only after the projection baseline
   is validated; then use matchup state, remaining schedule, roster eligibility,
   and the seven-acquisition limit for weekly streaming decisions.

This is intentionally paused after establishing reliable live data acquisition.
The next ESPN milestone is analysis of the latest snapshot, not more connection
or authentication work.

---

## Minnesota defense-pair ad hoc analysis — 2026-09-29

Completed a descriptive 2025–26 regular-season study: how often did each Wild
defense pair appear together, and what share of team goals occurred with them?
See [full pair/scorer report](outputs/min_defense_pairs_2025_26/README.md) and
`src/analysis/min_defense_pairs.py` for reproducible acquisition and analysis.
All 82 games, 247 source files, 14 defensemen and 67 observed combinations are
included without usage thresholds. The denominator is 268 non-shootout goals;
205 had two defensemen, 59 had one, two had three, and two had none. Three-D
goals credit every co-present pair, so pair shares are not a partition.
Showings mean continuous shared shift intervals; games and minutes are also
reported. Official HTML on-ice lists determine goal attribution independently
of shift boundaries. All game scores reconciled with API goal events and HTML
reports; shift totals and source hashes passed validation. Three exact duplicate
defense shift intervals were deduplicated for usage, preserving raw sources.

Local source snapshot: `data/raw/nhl/snapshots/min_pairs_20252026_20260929T192759Z`.
Five processed CSVs and coverage metadata are in
`data/processed/min_defense_pairs_2025_26/`. These generated datasets are ignored
by Git. The report and script are retained. Goal shares reflect exposure and
all-strength context; they do not establish pair skill. A follow-up question
is whether differences persist after separating five-on-five usage from special
teams and accounting for shared minutes and teammate/opponent context.

## Fantasy strategy review — 2026-09-28

Reviewed the [draft strategy](docs/FANTASY_DRAFT_STRATEGY.md),
[variable dictionary](docs/FANTASY_VARIABLE_DICTIONARY.md), and
[league template](config/fantasy_league.example.yml). These are design documents;
no fantasy forecasts, backtests, or rankings have been implemented. The existing
processed dataset is a single 2025–26 skater season, not a historical evaluation
panel. The broader research roadmap below remains applicable.

Research question for the first fantasy milestone:

> Do multi-season, exposure-weighted skater rates improve held-out season event
> forecasts over last-season totals and a simple rate × projected-GP baseline?

### Review findings to resolve

- Preserve the separation of opportunity, event forecasts, league scoring,
  replacement, and market price. The proposed full board is a long-term output,
  not the acceptance criterion for the first baseline.
- Historical facts retrieved today are not historical as-of snapshots. Record
  retrieval time separately from event time; document retrospective corrections
  and unavailable roster/injury/eligibility history. Do not claim a strict as-of
  backtest when the necessary vintages are absent.
- The template uses null for unknown settings. Before a validator is implemented,
  distinguish unknown, explicitly unlimited, and not applicable; zero slots or
  an explicitly empty keeper list must remain valid when confirmed.
- The pick-urgency expression is illustrative. Its cliff and opportunity-cost
  terms need the same utility units, and can overlap with replacement value.
  Test a candidate-now/alternative-next comparison before adopting this score.
  Auction drafts require budget and nomination rules, not next-pick survival.
- Define allowed positions for UTIL/FLEX and the scope of limits (per player,
  roster, week, or season). Slot names and numeric caps alone are insufficient
  to verify a feasible lineup.

### Next implementation steps

1. [ ] Capture actual league settings and draft deadline in a working config.
   Confirm scoring, slots, eligibility, lineup locks, limits, keeper rules and
   draft type. Keep the example unconfigured; do not infer platform defaults.
2. [ ] Build a source/coverage inventory for the scored events, opportunity,
   goalie outcomes, platform eligibility and ADP. Identify which historical
   cutoffs are reconstructible. League-independent historical work can proceed
   while settings are pending; league valuation cannot.
3. [ ] Acquire and validate a small multi-season regular-season panel with
   explicit provenance. Choose training, tuning and held-out target seasons
   before modeling; every target season needs earlier feature history. Preserve
   players without next-season appearances and distinguish verified zero GP
   from missing coverage. Report rookies and sparse-history fallbacks separately.
4. [ ] Implement `R/analysis/05_fantasy_projection_baseline.R` for a limited
   skater event forecast comparison. Start with G, A and SOG, deriving P=G+A;
   add actual scored categories as their inputs pass validation. An aggregate
   baseline is a research deliverable, not fulfillment of the final board gates.
   Use all-strength rates until matching strength-level counts and TOI exist.
5. [ ] Save held-out GP/event MAE and bias, population/missingness reports and
   baseline comparisons by position and history. Fit shrinkage and choose
   history weights using training/validation data only. Do not report predictive
   quantiles until their construction and coverage have been evaluated.
6. [ ] Add separate goalie baselines if the league includes goalies, then test
   exact league scoring and feasible replacement using hand-worked examples.
   Keep ADP survival, joint scenarios and draft updates as subsequent milestones.

### League settings received — 2026-09-28

The user supplied the ESPN Micro League settings PDF. Transcribed settings are
in [config/fantasy_league.micro.yml](config/fantasy_league.micro.yml), marked
partial because unprinted rules remain unknown. Six teams; H2H each category;
snake draft September 28 at 8:30 PM EDT, order randomized at 7:30 PM EDT.
Active slots: 9 F, 5 D, 1 UTIL, 2 G; five bench spots, one IR, maximum four
rostered goalies. Daily individual game-time locks; seven acquisitions per
seven-day matchup; no skater/goalie games-played maximum.

Skater categories: G, A, +/-, PIM, PPP, ATOI, SOG, HIT.
Goalie categories: W, GAA, SV%. No keepers for 2027 or 2028.

Before the fantasy refresh, the saved processed CSV was inspected: 940 rows and unique player IDs for
20252026. Seven of eight skater category inputs are present with no missing
values; hits are absent. This is a coverage check, not a new full validation.
Goalie forecasts and platform eligibility are not provided by this skater table.
ATOI is an average and needs verified ESPN aggregation, not summed player rates.

Tonight's next deliverable is a clearly labeled historical category worksheet,
with hits/goalie coverage resolved or flagged before any complete draft board.
Draft position can be added when available. Confirm goalie minimum starts,
ATOI aggregation and UTIL eligibility; the PDF does not settle those details.

### Fantasy acquisition completed — 2026-09-28

Extended the existing pagination pipeline to support separate goalie reports.
Run `Rscript R/analysis/00_refresh_fantasy_snapshots.R 20252026` to reproduce
summary, TOI, realtime (hits), and goalie acquisitions. The live snapshot is
`data/raw/nhl/snapshots/fantasy_20252026_20260928T145951Z`;
historical worksheets are in the matching `data/processed/fantasy/` directory.
All three skater reports contain 940 matching IDs and GP; the existing full
skater build validation passed. All eight skater category inputs are now present.
The goalie report contains 98 unique IDs, but 22 rows fail SA=SV+GA. Preserve
these source values and block affected rows from valuation pending investigation;
see `goalie_validation_exceptions.csv`. SV% and GAA denominator checks passed.
Pagination tests (including goalie-specific coverage) passed; source file hashes
were independently verified. Existing raw snapshots were preserved.
Compared with the September 17 summary snapshot, four player rows changed;
no player IDs were added or removed. The reason for those source changes has
not been established.

Saved work and handoff:
- `config/fantasy_league.micro.yml`: transcribed league rules and unresolved inputs.
- `R/functions/get_nhl_skaters.R`: shared skater/goalie retrieval with compatible skater calls.
- `R/analysis/00_refresh_fantasy_snapshots.R`: reproducible four-report refresh and exports.
- `R/tests/test_nhl_pagination.R`: existing pagination cases plus goalie population checks.
- `docs/NHL_ACQUISITION.md`: commands, validation behavior and goalie exceptions.
- `data/processed/fantasy/fantasy_20252026_20260928T145951Z/`: local
  `historical_skaters.csv`, `historical_goalies.csv`, and
  `goalie_validation_exceptions.csv`. These and the raw timestamped snapshot
  are intentionally Git-ignored generated data, saved locally but not committed.
  Re-running acquisition can reflect later source corrections; preserve the
  local snapshot separately if the exact retrieved version is needed elsewhere.

Next: investigate the goalie count discrepancy, verify ESPN ATOI aggregation,
and build the historical category worksheet. Current injuries, ESPN eligibility,
and draft-market information remain separate inputs. Additional historical
seasons are still needed for a backtested projection model; this acquisition
does not establish a forecast.

## Latest validated snapshot — 2026-09-17

The current saved summary and TOI files each contain **940 unique skaters**,
with no unmatched IDs. Earlier 935/927 counts below are historical findings,
not the current population. No raw files were changed during this review.

Completed in this milestone:
- [x] Build and save the player-season dataset with season-aware one-to-one joins
- [x] Stop the build on invalid IDs, seasons, GP, scoring identities or TOI totals
- [x] Verify GP and TOI/game agreement between reports
- [x] Derive per-game and all-strength per-60 rates, retaining all summary players
- [x] Describe GP, TOI, scoring and rate distributions by position
- [x] Compare GP and TOI thresholds without choosing a universal eligibility rule
- [x] Save distribution plots, missingness, extreme-rate and exposure tables

Run from the repository root:
```sh
Rscript R/analysis/03_build_player_dataset.R
Rscript R/analysis/04_descriptive_player_season.R
```

Results and interpretation: `outputs/descriptive_2025_26/README.md`.

### Immediate next steps, in order

**First priority: review all guides and Markdown documents generated or updated
on 2026-09-17 before starting more analysis or ingestion work.**

1. [ ] Review the [descriptive results and interpretation](outputs/descriptive_2025_26/README.md):
   validation findings, position summaries, GP/TOI threshold sensitivity, and
   limitations of observed scoring rates.
2. [ ] Review the [NHL acquisition guide](docs/NHL_ACQUISITION.md):
   refresh commands, pagination checks, metadata, snapshot locations, and how
   to build from an accepted snapshot.
3. [ ] Review the [expected-opportunity specification](docs/EXPECTED_OPPORTUNITY.md):
   proposed seven-day games-played and TOI targets, required historical inputs,
   baseline assumptions, and evaluation design. Confirm the intended meaning
   of “expected plays” before implementing the model.
4. [ ] Review this updated [research roadmap](NEXT_STEPS.md), including the latest
   milestone and the distinction between current findings and historical notes.
   Record questions or corrections from the document review before continuing.
5. [ ] Compare totals, per-game and per-60 results within position, including
   threshold sensitivity. Choose eligibility based on the research question,
   not a cutoff that happens to produce attractive results.
6. [ ] After reviewing the opportunity specification, acquire game-level history
   and as-of roster data for a held-out baseline. Season aggregates alone cannot
   validate availability or future opportunity predictions.
7. [ ] Add timestamped injury/lineup data only after selecting a documented source.
   Schedule, availability, and player impact are distinct quantities; neither
   schedule counts nor descriptive scoring rates establish player impact.

### Acquisition milestone completed — 2026-09-17

Direct requests now preserve API total and errors; pagination checks reject
duplicates, truncated pages and changing totals. Script
`00_refresh_nhl_snapshots.R` saves paired timestamped snapshots with JSON metadata
and CSV hashes. Older flat CSVs still lack provenance; new snapshots do not
overwrite them. Live verification passed: 940 unique skaters and 10 pages per
report, with matching API totals, passing build validation and verified saved
file hashes.

The sections below retain the original research roadmap and historical notes;
the milestone above supersedes their older population counts and open build tasks.

---

## Current Status

### Project Setup

- [x] Create Rink Lab GitHub repository
- [x] Configure VS Code
- [x] Configure Python virtual environment
- [x] Configure R
- [x] Confirm existing R package library is available
- [x] Install / confirm tidyverse
- [x] Upgrade fastRhockey to 1.0.0
- [x] Connect successfully to NHL Stats API
- [x] Create `AGENTS.md`
- [x] Create `NEXT_STEPS.md`
- [ ] Document Python dependencies
- [ ] Document R dependencies
- [ ] Review `.gitignore`

### NHL Data Acquisition

- [x] Identify NHL season format (`20252026`)
- [x] Retrieve NHL skater summary statistics
- [x] Identify NHL Stats API pagination behavior
- [x] Create reusable `get_all_nhl_skaters()` function
- [x] Improve pagination to stop automatically
- [x] Retrieve complete 2025-26 skater population
- [x] Retrieve 935 unique skaters
- [x] Save raw NHL skater dataset as:
      `data/raw/nhl/nhl_skaters_2025_26.csv`
- [ ] Add retrieval metadata / source documentation

---

# Phase 1 — NHL Player Landscape

## 1. Initial Data Quality

Completed checks:

- [x] Confirm dataset dimensions: 935 rows × 26 columns
- [x] Confirm 935 unique player IDs
- [x] Confirm no duplicate player IDs
- [x] Confirm no missing player IDs
- [x] Profile missing values across variables
- [x] Inspect position distribution
- [x] Inspect games-played distribution
- [x] Inspect low-GP players
- [x] Investigate missing shooting percentage
- [x] Investigate missing faceoff percentage
- [x] Compare player counts across common GP thresholds

Known population:

- Centers: 296
- Defensemen: 324
- Left wings: 163
- Right wings: 152
- Total skaters: 935

Games played:

- Minimum: 1
- 25th percentile: 23
- Median: 61
- Mean: 50.33
- 75th percentile: 77
- Maximum: 83

GP threshold populations:

- 1+ GP: 935
- 10+ GP: 776
- 20+ GP: 713
- 40+ GP: 610
- 60+ GP: 486

Remaining data-quality questions:

- [x] Check impossible or suspicious values
- [x] Investigate players with 83 games played
- [x] Inspect team abbreviation values
- [x] Identify players associated with multiple teams
- [x] Understand how NHL summary data represents traded players
- [ ] Confirm position coding against NHL source data
- [ ] Create concise data-quality summary

---

## 2. Define Analytical Populations

Do not remove low-GP players from raw data.

Eligibility rules should be applied only to analysis datasets.

Already evaluated:

- [x] All players with at least 1 GP
- [x] 10+ GP
- [x] 20+ GP
- [x] 40+ GP
- [x] 60+ GP
- [x] Compare population size across GP thresholds

Next:

- [x] Acquire total time-on-ice data
- [ ] Examine total TOI distribution
- [ ] Evaluate TOI-based eligibility thresholds
- [ ] Compare GP-based vs. TOI-based eligibility
- [ ] Determine appropriate eligibility rules by research question

Research question:

> How does the definition of an "NHL player" change our statistical conclusions?

---

## 3. Expand Time-on-Ice Data

Use the NHL Stats `timeonice` report.

Completed:

- [x] Retrieve complete 2025-26 `timeonice` report
- [x] Inspect available TOI variables
- [x] Validate player IDs and report coverage
- [x] Compare player coverage with summary dataset
- [x] Identify total TOI
- [x] Identify even-strength TOI
- [x] Identify power-play TOI
- [x] Identify shorthanded / penalty-kill TOI
- [x] Confirm TOI values are stored in seconds
- [x] Validate that `time_on_ice = ev_time_on_ice + pp_time_on_ice + sh_time_on_ice`
- [x] Confirm `ot_time_on_ice` is not an additional mutually exclusive TOI bucket
- [x] Document that NHL Stats report populations are not identical

Coverage findings:

- Summary report: 935 unique skaters
- Time-on-ice report: 927 unique skaters
- Summary-only: 13 skaters
- Time-on-ice-only: 5 skaters
- Do not assume separate NHL Stats reports contain identical player populations.
- Preserve the 935-player summary population when building the initial processed dataset.
- Do not use an `inner_join()` that silently removes summary players without TOI matches.

Next:

- [ ] Save raw TOI report as `data/raw/nhl/nhl_skaters_toi_2025_26.csv`
- [ ] Examine total TOI distribution
- [ ] Select useful TOI variables for the player-season dataset
- [ ] Join useful TOI variables to summary data by `player_id`
- [ ] Convert seconds to clearly named minute-based analysis variables
- [ ] Validate joined dataset and missing TOI values
- [ ] Save processed player-season dataset

---

## 4. Descriptive Statistics

Explore the distribution of NHL player performance.

Variables:

- [ ] Games played
- [ ] Goals
- [ ] Assists
- [ ] Points
- [ ] Shots
- [ ] Shooting percentage
- [ ] Plus/minus
- [ ] Penalty minutes
- [ ] Power-play production
- [ ] Shorthanded production
- [ ] Time on ice

For useful variables calculate:

- [ ] Mean
- [ ] Median
- [ ] Standard deviation
- [ ] Quartiles
- [ ] Percentiles
- [ ] Distribution shape
- [ ] Outliers

Visualize important distributions rather than relying only on summary tables.

---

## 5. Rate Statistics

Create:

- [ ] Goals/game
- [ ] Assists/game
- [ ] Points/game
- [ ] Shots/game
- [ ] Goals/60
- [ ] Assists/60
- [ ] Points/60
- [ ] Shots/60

Compare:

- [ ] Raw totals
- [ ] Per-game rates
- [ ] Per-60 rates

Research question:

> How different are player evaluations based on totals, per-game rates,
> and playing-time-adjusted rates?

Investigate players whose apparent performance changes substantially depending
on the denominator used.

---

## 6. Position Differences

Compare:

- [ ] Centers
- [ ] Left wings
- [ ] Right wings
- [ ] Defensemen
- [ ] All forwards
- [ ] Forwards vs. defensemen

Research questions:

> How much of the distribution of common hockey statistics is driven by position?

> Should player percentiles and comparisons be position-specific?

---

# Phase 2 — Expand the Player Feature Set

The NHL Stats API exposes multiple skater reports beyond `summary`.

Potential reports include:

- [ ] `scoringRates`
- [x] `timeonice`
- [ ] `percentages`
- [ ] `shottype`
- [ ] `puckPossessions`
- [ ] `realtime`
- [ ] `powerplay`
- [ ] `penaltykill`
- [ ] `summaryshooting`
- [ ] `goalsForAgainst`

For each new report:

1. Retrieve complete population
2. Inspect variables
3. Validate player coverage
4. Identify useful features
5. Join using `player_id`
6. Document definitions
7. Avoid retaining variables simply because they are available

Goal:

> Build a richer player-season table describing how players create value,
> rather than simply how many points they accumulated.

---

# Phase 3 — NHL EDGE

Explore tracking-derived player measures.

Potential features:

- [ ] Skating speed
- [ ] Speed bursts
- [ ] Skating distance
- [ ] Shot speed
- [ ] Shot location
- [ ] Offensive-zone time
- [ ] Other available EDGE measures

Research questions:

> Which physical or tracking characteristics distinguish elite players?

> Do EDGE metrics contain information that traditional statistics miss?

> Do EDGE metrics improve prediction of future performance?

---

# Phase 4 — Talent vs. Outcomes

Begin separating repeatable player characteristics from noisy outcomes.

## Repeatability

Possible approaches:

- First-half vs. second-half
- Season-to-season
- Rolling windows

Test stability of:

- [ ] Shooting percentage
- [ ] Goals/60
- [ ] Assists/60
- [ ] Points/60
- [ ] Shots/60
- [ ] Expected goals
- [ ] Shot characteristics
- [ ] Puck possession measures
- [ ] EDGE metrics

Research question:

> Which NHL statistics behave like repeatable player characteristics?

---

## Regression to the Mean

- [ ] Identify high-variance statistics
- [ ] Measure regression toward league average
- [ ] Compare goals with shot generation
- [ ] Compare shooting percentage with underlying shot quality
- [ ] Examine whether extreme performances persist

Research question:

> Which impressive-looking results are likely to persist, and which are
> largely driven by variance?

---

# Phase 5 — Predictive Value

Start with interpretable baselines.

Example progression:

1. Future goals ~ previous goals
2. Future goals ~ previous shots
3. Future goals ~ previous xG
4. Future goals ~ shots + xG + shooting percentage
5. Add TOI and contextual variables
6. Add EDGE features

Potential outcomes:

- Future goals
- Future assists
- Future points
- Future shots
- Future xG
- Future TOI
- Probability of remaining an NHL regular

Evaluation:

- [ ] Define train/test periods correctly
- [ ] Avoid temporal leakage
- [ ] Establish naive baselines
- [ ] Evaluate out-of-sample performance
- [ ] Compare incremental predictive value of feature groups

Potential models:

- [ ] Linear regression
- [ ] Regularized regression
- [ ] Random forest
- [ ] Gradient boosting

Do not introduce complex models until they outperform meaningful baselines.

Primary question:

> What information actually helps us predict what a player will do next?

---

# Phase 6 — Player Styles and Archetypes

Explore player similarity without initially imposing labels.

- [ ] Select appropriate features
- [ ] Standardize metrics
- [ ] Correlation analysis
- [ ] PCA
- [ ] Clustering
- [ ] Player similarity scores
- [ ] Interpret discovered clusters
- [ ] Compare archetypes by position

Potential concepts to investigate:

- Shooters
- Playmakers
- Transition players
- Offensive defensemen
- Defensive defensemen
- High-volume / low-efficiency scorers
- Low-volume / high-efficiency scorers

Labels should follow statistical results rather than being imposed beforehand.

Research question:

> Can players with very different point totals possess similar underlying
> skill profiles?

---

# Phase 7 — Play-by-Play and Shift Analysis

Move below the player-season level.

Potential data:

- [ ] Game-level player boxscores
- [ ] Play-by-play
- [ ] Shift data
- [ ] Shot events
- [ ] Scoring events
- [ ] Penalties
- [ ] Game states

Research questions:

> What happens before valuable offensive events?

> Which players consistently improve the state of play while they are on the ice?

> Which actions have predictive value beyond goals and assists?

---

# Phase 8 — NCAA Men's Hockey

Build a 2025-26 NCAA men's player dataset.

- [ ] Identify reliable NCAA data sources
- [ ] Acquire complete NCAA player population
- [ ] Standardize player names and identifiers
- [ ] Collect age
- [ ] Position
- [ ] Team
- [ ] Conference
- [ ] GP
- [ ] Goals
- [ ] Assists
- [ ] Points
- [ ] Shots
- [ ] Special-teams production
- [ ] Other available talent measures

Preserve the raw NCAA population before identifying NHL-bound players.

---

# Phase 9 — NCAA → NHL Translation

Identify NCAA players entering the NHL/pro pipeline for 2026-27.

Build historical NCAA → NHL transitions to provide training data.

Potential features:

- Age
- Position
- Conference
- NCAA scoring rate
- Shot generation
- Share of team offense
- Power-play production
- Age-adjusted production

Potential NHL outcomes:

- NHL games played
- NHL P/60
- NHL G/60
- NHL xG/60
- NHL TOI
- Probability of becoming an NHL regular

Primary question:

> Which NCAA statistics and player characteristics actually translate to
> NHL success?

---

# Phase 10 — 2026-27 NHL Rookie Research

Apply NCAA-to-NHL findings to players entering the NHL.

- [ ] Define rookie-eligible population
- [ ] Identify NCAA players entering NHL organizations
- [ ] Build rookie player profiles
- [ ] Compare prospects to historical NCAA players
- [ ] Estimate expected NHL opportunity
- [ ] Estimate expected NHL performance
- [ ] Track actual 2026-27 results
- [ ] Evaluate predictions

Goal:

> Use the upcoming rookie class as a real-world test of the research framework.

---

# Long-Term Research Questions

- What valuable hockey actions are poorly captured by points?
- What happens immediately before high-danger chances?
- What is the value of maintaining offensive-zone possession?
- What is the value of a successful zone entry?
- What is the value of recovering a loose puck?
- Can we measure pre-assist creation?
- How valuable are turnovers and takeaways?
- Which players consistently improve the quality of the next event?
- Can possession sequences be assigned expected value?
- Can we measure how players affect teammates?
- Can we separate individual contribution from team/context effects?
- Can we construct an interpretable all-around player-value metric?
- Which metrics contain genuinely new information versus repackaging
  existing statistics?

---

# Research Rules

1. Start with the hockey question before selecting the statistical method.
2. Never manually modify raw source data.
3. Preserve all players in raw datasets.
4. Apply eligibility thresholds only at the analysis stage.
5. Validate API results before trusting them.
6. Keep player identifiers wherever possible.
7. Document definitions of unfamiliar metrics.
8. Distinguish descriptive relationships from predictive relationships.
9. Distinguish repeatability from value.
10. Distinguish player talent from opportunity and team context.
11. Avoid treating correlation as evidence of causation.
12. Establish simple statistical baselines before using machine learning.
13. Test predictive models on future or held-out data.
14. Prefer interpretable results when predictive performance is comparable.
15. Document surprising results, failed hypotheses, and methodological decisions.
16. Do not add complexity simply because additional data or modeling methods
    are available.
