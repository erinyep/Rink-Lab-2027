# Kalshi winner benchmark — 2026-12-26

Mapped 22 contracts to 11 of 11 official
NHL games using exact dates, explicit team aliases and two-team fixture
identities. 0 game(s) were quarantined unmapped
(missing/ambiguous/live/rule-changed quotes are never guessed; see
manifest.json). Quotes were sampled before official game starts, after the
direct-team forecast was frozen, so they were not available to the model and
are a separate pregame benchmark. Median quoted spread is
0.010; quotes were sampled at least 363.9
minutes before puck drop. Each row records its own sample time and
minutes-before-puck-drop.

Columns include the raw direct-team probability (selected), calibrated and
goal-history challenger probabilities, the quoted midpoint, and the
de-vigged market probability (the two midpoints normalized to sum to one).
Midpoints are quoted prices, not calibrated probabilities or executable
prices. Contracts settle on official final winners, with
postponement/cancellation provisions retained per row; void/fair-price
resolutions must be excluded from ordinary win/loss scoring. No blended
forecast, betting recommendation or historical pregame claim. Postgame
paired scoring compares market midpoint, de-vigged market, direct,
calibrated, goal-history, player-sum and fixed 75/25 and 50/50
direct/de-vigged blends on identical games only; no model-policy change
before 60 paired games and the pre-registered
margin. Attribution: Kalshi public market data.
