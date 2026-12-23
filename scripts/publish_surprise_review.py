#!/usr/bin/env python3
"""Build a human-readable, public-only surprise report from frozen archives."""
import argparse
import html
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.fantasy.surprise_review import build_surprise_review, pregame_shadow


def _fmt(v):
    if v is None:
        return "Unavailable"
    if isinstance(v, float):
        return f"{v:.3f}".rstrip("0").rstrip(".")
    return str(v)


def _table(headers, rows):
    def cells(tag, values):
        return "".join(f"<{tag}>{html.escape(_fmt(v))}</{tag}>" for v in values)
    return ("<div class='table'><table><thead><tr>" + cells("th", headers)
            + "</tr></thead><tbody>" + "".join("<tr>" + cells("td", r) + "</tr>" for r in rows)
            + "</tbody></table></div>")


def render_html(report):
    summary, shadow = report["summary"], report["shadow"]
    headline = (f'{summary["observed_upsets"]} observed upsets versus '
                f'{summary["expected_upsets"]:.1f} expected in {summary["games"]} non-tied forecasts')
    bin_rows = [
        [f'{b["favorite_min"]:.0%}–{b["favorite_max"]:.0%}', b["games"], b["observed_upsets"],
         b["expected_upsets"], b["observed_rate"], b["expected_rate"]]
        for b in report["favorite_bins"]]
    slate_rows = [
        [s["date"], s["games"], s["observed_upsets"], s["expected_upsets"],
         s["p_at_least_observed_under_independence"]]
        for s in reversed(report["slates"])]
    worst = [[r["date"], r["away"]+" @ "+r["home"], r["actual_winner_probability"],
              r["surprise_nats"], r["goal_total_error"], r["goal_margin_error"]]
             for r in report["games"][:15]]
    gap_rows = [[x["date"], x["status"], x.get("final_games"), x.get("late_games")]
                for x in report["coverage_gaps"]]
    metric_rows = [[k, v] for k, v in shadow["metrics"].items()]
    return ("""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Rink Lab — Surprise review</title>
<style>
body{font:16px system-ui,sans-serif;max-width:1000px;margin:0 auto;padding:1rem;color:#162b3b;background:#f7fafc}
h1,h2{color:#15344e}.hero,section{background:white;border:1px solid #dbe4ed;border-radius:10px;padding:1rem;margin-bottom:1rem}
.table{overflow-x:auto}table{border-collapse:collapse;text-align:left;width:100%}th,td{padding:.55rem;border-bottom:1px solid #e3e9ef}
th{background:#e8f0f7}a{color:#155680}p{line-height:1.5}
</style></head><body><p><a href="../">Rink Lab</a> · <a href="review.json">Machine-readable review</a></p>
<h1>Game volatility and surprise</h1><div class="hero"><h2>""" + html.escape(headline) + """</h2>
<p>Current scored pregame direct-team forecasts only: no reconstructed predictions, no policy changes.
A loss by the favorite is not itself evidence that a model failed. Tied 50/50 forecasts do not enter upset counts.</p></div>
<section><h2>Favorite calibration</h2><p>Bins are lower-inclusive; upper-exclusive except 100%.</p>""" + _table(
        ["Favorite chance", "Games", "Upsets", "Expected", "Actual rate", "Expected rate"], bin_rows
    ) + """</section><section><h2>Slate-level surprise</h2>
<p>Tail probability uses a Poisson-binomial calculation assuming independent games. This is descriptive, not a multiple-testing-adjusted anomaly alert.</p>""" + _table(
        ["Date", "Games", "Upsets", "Expected", "P(at least actual)"], slate_rows
    ) + """</section><section><h2>Most surprising winners</h2>
<p>Surprise is negative log probability of the actual winner; higher is less likely. Signed total/margin errors use non-shootout goal totals. Goals, goalie performance, usage and officiating require separate evidence before explaining a miss.</p>""" + _table(
        ["Date", "Matchup", "Winner chance", "Surprise (nats)", "Goal total error", "Home margin error"], worst
    ) + """</section><section><h2>Coverage gaps</h2><p>Missing scorecards do not establish that games occurred.</p>""" + _table(
        ["Date", "Status", "Final games", "Late exclusions"], gap_rows
    ) + """</section><section><h2>Exploratory shadow comparisons</h2><p>Earlier dates only, full-day buffer; """
    + str(shadow["games"]) + """ paired games. 80% intervals and winner shrinkage are experimental, not calibrated promises. No promotion.</p>""" + _table(
        ["Metric", "Value"], metric_rows
    ) + """</section><section><h2>Human context</h2><p>The JSON records deterministic holiday offsets and only structured, timestamp-eligible public evidence where supplied. Unmeasured factors stay unknown; calendar proximity alone does not establish actual rest, travel, family circumstances or locker-room dynamics.</p></section></body></html>""")


def write_review(history_dir, out_dir, context_path=None, pregame_csv=None):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    review = build_surprise_review(history_dir, context_path)
    (out / "review.json").write_text(json.dumps(review, indent=2, allow_nan=False) + "\n")
    (out / "index.html").write_text(render_html(review) + "\n")
    if pregame_csv is not None:
        shadow = pregame_shadow(pregame_csv, history_dir, context_path)
        (out / "pregame.json").write_text(json.dumps(shadow, indent=2, allow_nan=False) + "\n")
    return review


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--history-dir", type=Path, default=ROOT / "docs" / "history")
    p.add_argument("--out-dir", type=Path, default=ROOT / "docs" / "surprise")
    p.add_argument("--context-log", type=Path, help="Optional public structured JSONL, no private details")
    p.add_argument("--pregame-csv", type=Path, help="Existing fresh team_win_probabilities.csv")
    a = p.parse_args()
    review = write_review(a.history_dir, a.out_dir, a.context_log, a.pregame_csv)
    print("Scored", review["summary"]["games"], "non-tied archived games;", a.out_dir)


if __name__ == "__main__":
    main()

