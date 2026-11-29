# November 29 refresh

Both games issued pregame at **11:18 a.m. Eastern**: Minnesota at Chicago (2 p.m.) and Vancouver at Boston (5 p.m.). Frozen projections contain **637 player-model rows, 28 team-model rows and 20 goalie scenarios**. Direct team probabilities were issued separately at 11:16 a.m.; Kalshi has four matched two-sided winner quotes.

[Game outlook](../../games/) · [Team probabilities](../../team-model/) · [Fantasy report](../../report/) · [Recent results](../results_through_2026-11-28/) · [November accuracy review](../november_model_review_2026-11-29/) · [Kalshi comparison](../kalshi_benchmark_2026-11-29_1616/)

- Official history includes **427 finals through November 28**, none unfinished. All **15,371 positive-TOI skater-game records** reconcile to boxscores with zero missing keys or TOI component disagreements. Previously acquired finals through November 25 were reused; the new November 27–28 boxscores and all scoring summaries were acquired today.
- Recent results contain **42 games**: 14 on November 25, 15 on November 27, and 13 on November 28. November 26 had no games. Full-slate forecasts exist for November 25 and 27, but not November 28; the latter are actuals only and are not reconstructed accuracy tests.
- MoneyPuck team and shot history cover November 28. PBP audit retains seven team-game SOG discrepancies; shot-quality processing quarantines 165 source games. Source values were not repaired.
- Matched NHL.com projected lineups apply to **MIN and BOS**. CHI has an unresolved projected skater and VAN lacks a usable complete article; both retain fallback scenarios. Goalies remain projected, not confirmed. Public NHL projections do not include private ESPN injury/ownership labels.
- Hosted ESPN refresh and report publication succeeded, with **4/4 eligible roster skaters and 2/2 goalies** matched. The initial retry built successfully but failed to push from an older commit. The workflow now checks out current main and rebases before publishing; workflow-file changes also trigger a refresh.
- November review scores **125 prospective games / 4,484 matched player-games**. Selected SOG MAE is **0.999 vs. 1.016** default. Usage-only TOI MAE is **2.087 vs. 2.223 minutes** over its 96-game subset. No coefficients or model policies changed.
- Fixed team-release discovery to use manifest dates and issue timestamps, including manually named November 17 and 27 releases, with hash verification. Fixed public export compatibility with the current MoneyPuck metadata format. All **111 tests pass**; both game bundles pass release validation.
