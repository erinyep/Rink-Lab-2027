"""Render the public model scoreboard page from postgame scoreboard data.

Pure presentation: this module reads the already-scored aggregates in
``docs/history/postgame_scoreboard.json`` and renders one readable table.
It changes no model, scoring, or promotion logic, and it never promotes a
challenger -- the verdict line only reports whether the pre-registered
gates recorded in the scoreboard have been met, and promotion still
requires human review.
"""
from html import escape

# (scoreboard key, display name, role, metrics source)
# ``season`` rows read season_winner_metrics; ``market`` rows read the
# paired market_benchmark metrics (identical games, benchmark sample).
ROWS = [
    ("direct_team", "Direct-team", "Selected", "season"),
    ("calibrated_team_trial", "Calibrated", "Challenger", "season"),
    ("original_player_sum", "Player-sum", "Challenger", "season"),
    ("goal_history_baseline", "Goal-history", "Challenger / baseline",
     "season"),
    ("walkforward_refit_challenger", "Walk-forward refit", "Challenger",
     "season"),
    ("market_devigged", "Market (de-vigged)", "Benchmark only", "market"),
    ("blend_75_25", "Blend 75/25 (direct/market)",
     "Challenger, benchmark-gated", "market"),
    ("blend_50_50", "Blend 50/50 (direct/market)",
     "Challenger, benchmark-gated", "market"),
    ("coin_flip", "Coin flip", "Reference", "season"),
]

# Challenger-comparison keys keyed by display row key. Market rows share
# the market trial's earlier prospective start recorded in the scoreboard.
COMPARISON_KEYS = {
    "calibrated_team_trial": "calibrated_team_trial",
    "original_player_sum": "original_player_sum",
    "goal_history_baseline": "goal_history_baseline",
    "walkforward_refit_challenger": "walkforward_refit_challenger",
    "market_devigged": "market_devigged",
    "blend_75_25": "blend_75_25",
    "blend_50_50": "blend_50_50",
}


def _fmt(value, digits=4):
    if value is None:
        return "—"
    return f"{float(value):.{digits}f}"


def _games(value):
    if value is None:
        return "—"
    return str(int(value))


def _pct(value):
    if value is None:
        return "—"
    return f"{float(value) * 100:.1f}%"


def _prospective(scoreboard, key):
    """Prospective-window Brier/games for one row, or (None, None)."""
    comparisons = (scoreboard.get("challenger_comparisons") or {}).get(
        "comparisons") or {}
    if key == "direct_team":
        # The baseline side of any non-market comparison is direct-team on
        # the identical prospective games.
        for comp_key in ("calibrated_team_trial", "original_player_sum",
                         "goal_history_baseline",
                         "walkforward_refit_challenger"):
            comp = comparisons.get(comp_key) or {}
            metrics = ((comp.get("prospective") or {}).get("metrics") or {})
            brier = metrics.get("brier") or {}
            if brier.get("baseline") is not None:
                return brier["baseline"], brier.get("games")
        return None, None
    if key == "coin_flip":
        games = None
        for comp in comparisons.values():
            games = (comp.get("prospective") or {}).get("games")
            if games:
                break
        return (0.25, games) if games else (None, None)
    comp = comparisons.get(COMPARISON_KEYS.get(key, "")) or {}
    metrics = ((comp.get("prospective") or {}).get("metrics") or {})
    brier = metrics.get("brier") or {}
    return brier.get("challenger"), brier.get("games")


def _gate_verdict(scoreboard, key):
    comparisons = (scoreboard.get("challenger_comparisons") or {}).get(
        "comparisons") or {}
    market = scoreboard.get("market_benchmark") or {}
    paired = market.get("paired_games")
    gate = market.get("promotion_gate_paired_games") or 60
    if key == "direct_team":
        return "Selected — keep"
    if key == "coin_flip":
        return "Reference only"
    if key == "market_devigged":
        return (f"Benchmark only — paired {paired}/{gate}, "
                f"gate {'met' if market.get('gate_met') else 'not met'}")
    comp = comparisons.get(COMPARISON_KEYS.get(key, "")) or {}
    if key in ("blend_75_25", "blend_50_50"):
        margin = ("margin met" if comp.get("point_estimate_margin_met")
                  else "margin not met")
        return f"Paired {paired}/{gate} — gate not met, {margin}" \
            if not market.get("gate_met") else \
            f"Paired {paired}/{gate} — gate met, {margin}; human review"
    if key == "walkforward_refit_challenger":
        met = comp.get("point_estimate_margin_met")
        return ("≥0.005 Brier + no log-loss regression: "
                + ("met — human review required" if met else "not met"))
    if comp.get("point_estimate_margin_met") and comp.get("sample_gate_met"):
        return "Gate met — human review required"
    return "Challenger only — no promotion"


def scoreboard_rows(scoreboard):
    """One display row per model, in ROWS order. Missing data stays blank."""
    season = scoreboard.get("season_winner_metrics") or {}
    market_metrics = (scoreboard.get("market_benchmark") or {}).get(
        "metrics") or {}
    rows = []
    for key, name, role, source in ROWS:
        metrics = (market_metrics if source == "market" else season).get(
            key) or {}
        prospective_brier, prospective_games = _prospective(scoreboard, key)
        favorites = metrics.get("favorite_accuracy")
        if key == "coin_flip":
            favorites = None  # no favorite is ever named
        rows.append({
            "key": key,
            "model": name,
            "role": role,
            "games": metrics.get("games"),
            "brier": metrics.get("brier"),
            "log_loss": metrics.get("log_loss"),
            "favorite_accuracy": favorites,
            "prospective_brier": prospective_brier,
            "prospective_games": prospective_games,
            "gate_verdict": _gate_verdict(scoreboard, key),
        })
    return rows


def verdict_line(scoreboard):
    """Plain verdict from recorded gates; never an automatic promotion."""
    comparisons = (scoreboard.get("challenger_comparisons") or {}).get(
        "comparisons") or {}
    ready = [key for key, comp in comparisons.items()
             if comp.get("point_estimate_margin_met")
             and comp.get("sample_gate_met")]
    if ready:
        return ("Keep direct-team selected for now — "
                + ", ".join(sorted(ready))
                + " met its recorded gate and margin; promotion still "
                  "requires human review.")
    return ("Keep direct-team — no challenger meets its promotion rule "
            "on the scored sample.")


def render_model_scoreboard_html(scoreboard):
    dates = scoreboard.get("dates_scored") or []
    last_scored = max(dates) if dates else "not yet scored"
    market = scoreboard.get("market_benchmark") or {}
    paired = market.get("paired_games") or 0
    gate = market.get("promotion_gate_paired_games") or 60
    progress = min(100.0, 100.0 * paired / gate) if gate else 0.0
    comparisons = scoreboard.get("challenger_comparisons") or {}
    prospective_from = comparisons.get("prospective_from") or "—"
    market_from = ((comparisons.get("comparisons") or {})
                   .get("market_devigged") or {}).get("prospective_from")

    body_rows = []
    for row in scoreboard_rows(scoreboard):
        prospective = _fmt(row["prospective_brier"])
        if row["prospective_games"]:
            prospective += f" ({_games(row['prospective_games'])}g)"
        body_rows.append(
            "<tr>"
            f"<th scope=\"row\">{escape(row['model'])}</th>"
            f"<td>{escape(row['role'])}</td>"
            f"<td>{_games(row['games'])}</td>"
            f"<td>{_fmt(row['brier'])}</td>"
            f"<td>{_fmt(row['log_loss'])}</td>"
            f"<td>{_pct(row['favorite_accuracy'])}</td>"
            f"<td>{prospective}</td>"
            f"<td>{escape(row['gate_verdict'])}</td>"
            "</tr>")

    market_note = ""
    if market_from and market_from != prospective_from:
        market_note = (
            f" Market and blend prospective windows start {escape(market_from)}"
            " (the market trial's preserved start), so their prospective"
            " Brier is not on identical games with the other challengers.")

    return f"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Rink Lab — model scoreboard</title>
<style>
body{{font:16px system-ui;max-width:960px;margin:32px auto;padding:20px;line-height:1.55;color:#16344b}}
a{{color:#08777c}}
table{{border-collapse:collapse;width:100%;font-size:15px}}
th,td{{border-bottom:1px solid #d5e1e5;padding:8px;text-align:left;vertical-align:top}}
thead th{{background:#f7fafb}}
.verdict{{border:1px solid #d5e1e5;border-radius:8px;padding:12px;background:#f7fafb}}
.progress{{height:10px;background:#e3edf0;border-radius:5px;overflow:hidden;max-width:420px}}
.progress div{{height:100%;background:#08777c;width:{progress:.1f}%}}
.tablewrap{{overflow-x:auto}}
</style>
<nav><a href="../">Rink Lab home</a> · <a href="../games/">All NHL game predictions</a> · <a href="../report/">Fantasy report</a> · <strong>Model scoreboard</strong></nav>
<h1>Model scoreboard</h1>
<p>Win-probability models scored only on saved pregame issues. Last scored date: <strong>{escape(str(last_scored))}</strong>. Lower Brier and log loss are better; favorites is how often the model's favored team won.</p>
<p class="verdict"><strong>{escape(verdict_line(scoreboard))}</strong></p>
<div class="tablewrap">
<table>
<thead><tr><th>Model</th><th>Role</th><th>Games</th><th>Brier</th><th>Log loss</th><th>Favorites</th><th>Prospective Brier</th><th>Gate / verdict</th></tr></thead>
<tbody>
{chr(10).join(body_rows)}
</tbody>
</table>
</div>
<h2>How to read this</h2>
<ul>
<li><strong>Games / Brier / log loss / favorites</strong> are the full scored sample for team models. Market and blend rows use the paired market sample (identical games where a market capture exists), so their game counts differ.</li>
<li><strong>Prospective Brier</strong> is the challenger-tracking window from {escape(str(prospective_from))}; historical results before that are descriptive only.{market_note}</li>
<li><strong>Kalshi/market paired progress:</strong> {paired} of {gate} paired games toward the promotion gate. Market odds are benchmark-only and are not model inputs.</li>
</ul>
<div class="progress" role="img" aria-label="Kalshi paired games {paired} of {gate}"><div></div></div>
<p>{paired}/{gate} paired games — gate {'met' if market.get('gate_met') else 'not met'}. Blend promotion also requires Brier better than direct-team by at least 0.005 with no log-loss regression. Walk-forward promotion requires the same margin on a paired sample the owner approves. No promotion is automatic; every challenger stays challenger-only until human review.</p>
<p>Source: <a href="../history/postgame_scoreboard.json">postgame_scoreboard.json</a>, regenerated by postgame scoring. This page is presentation only — it changes no model or scoring logic.</p>
</html>
"""
