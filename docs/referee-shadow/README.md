# Prospective officiating shadow

Independent publisher; no selected model changes. The public frozen prediction
release must already exist for the current Eastern date, and its status,
manifest and player CSV hashes must match. Each late-pregame capture checks
official fixture and puck-drop time, filters currently upcoming games, captures
only NHL-published assignments (zero metered fallback), and emits only separate
shadow PP/PPP/PIM rows for selected player trials. Unknown assignments yield
neutral factors, visible coverage gaps. The independent workflow tries several
times throughout the day; GitHub scheduling and source publication remain
best-effort. No current release, no games, late/locked games and schedule
unavailability skip without touching the selected public or fantasy surfaces.

`history-cache.json` starts with the 86 validated realized-postgame fixtures
from Dec 7–21, with each NHL source URL and SHA-256 and deterministic aggregate
hash. It is an intentionally small derived, public-safe cache, not raw API
payloads. New completed games from scored archive folders are appended once per
Eastern day (at most 25 requests, failed acquisitions remain missing until next
day). Full source responses are verified against capture manifests in temporary
scratch; no requests to private ESPN sources or PuckAPI are made.

Version directories under `versions/<date>/<UTC issue stamp>/` are write-once.
The player and team JSON, assignment evidence and manifest have source and
output hashes. `latest.json` points to the latest shadow, with an explicit
separate shadow issuance time, model policy and available/missing coverage; no
new version if crew evidence and eligible forecast set have not changed. The
publisher never attaches assignments observed after puck drop, or backdates
their capture to the earlier model issue. The actual date guard rejects manual
retrospective issuance.

Tests: synthetic single game with two selected players, third unselected;
pregame identity and cutoff, missing-crew neutral fallback, duplicate-result
no-op, post-puck skip, corrupt bundle failure and no-current-slate skip.
Dec 26 no-current-slate smoke check performed on Dec 23. No live CI or actual
pregame crew coverage has yet been verified.
