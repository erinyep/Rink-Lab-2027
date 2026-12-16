#!/usr/bin/env python3
"""Degraded-safe Kalshi winner benchmark capture for CI.

Runs after the public forecast is frozen, so quotes cannot influence it.
Reuses scripts/snapshot_kalshi_hockey.py (KXNHLGAME only, read-only public
API, no account) and the exact-fixture mapping in
src/fantasy/kalshi_benchmark.py. Any failure -- API outage, missing or
ambiguous markets, live quotes, settlement-rule changes -- quarantines
the affected games, records a degraded status, and exits 0 so slate
publication is never blocked. Mapped quotes are frozen under
docs/history/kalshi_benchmark_<date>/ (timestamped suffix on rerun; a
prior benchmark is never overwritten) with public market data and public
model probabilities only -- no ESPN/fantasy fields.
"""
import argparse
import csv
from datetime import datetime, timezone
from html import escape
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.fantasy.kalshi_benchmark import (  # noqa: E402
    PROMOTION_GATE_PAIRED_GAMES, benchmark_status, map_games)

BENCHMARK_COLUMNS = [
    "game_id", "date", "start_time_utc", "team", "is_home", "ticker",
    "contract_title", "yes_sub_title", "sampled_at_utc",
    "model_issued_at_utc", "model_probability", "calibrated_probability",
    "goal_history_probability", "yes_bid", "yes_ask", "quoted_midpoint",
    "devigged_probability", "spread", "volume", "open_interest",
    "two_sided_quote", "minutes_before_puck_drop", "market_minus_model_pp",
    "rules_primary", "rules_secondary", "market_updated_at",
    "last_trade_time", "orderbook_depth", "status",
]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_csv_rows(path):
    with Path(path).open(newline="") as handle:
        return list(csv.DictReader(handle))


def load_snapshot(snapshot_dir):
    """Normalized markets + raw contracts from a snapshot directory."""
    snapshot_dir = Path(snapshot_dir)
    manifest = json.loads((snapshot_dir / "manifest.json").read_text())
    markets = read_csv_rows(snapshot_dir / "markets.csv")
    contracts = {}
    raw = Path(manifest["raw_snapshot"])
    if not raw.is_absolute():
        raw = ROOT / raw
    for source in manifest.get("sources", []):
        payload_path = raw / source["file"]
        if digest(payload_path) != source["sha256"]:
            raise ValueError("Changed Kalshi contract source")
        for market in json.loads(payload_path.read_text())["markets"]:
            contracts[market["ticker"]] = market
    return markets, contracts, manifest


def run_snapshot(timeout=20, retries=2):
    """Capture KXNHLGAME quotes via the existing snapshot script."""
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts/snapshot_kalshi_hockey.py"),
         "--series", "KXNHLGAME", "--timeout", str(timeout),
         "--retries", str(retries)],
        cwd=ROOT, capture_output=True, text=True, timeout=180)
    if result.returncode != 0:
        raise RuntimeError(
            f"Kalshi snapshot failed (exit {result.returncode})")
    for line in result.stdout.splitlines():
        if line.startswith("Kalshi snapshot:"):
            return ROOT / line.split(":", 1)[1].strip()
    raise RuntimeError("Kalshi snapshot did not report an output directory")


def choose_artifact_dir(out_root, date_value, now=None):
    """kalshi_benchmark_<date>, timestamped suffix if it already exists."""
    out_root = Path(out_root)
    candidate = out_root / f"kalshi_benchmark_{date_value}"
    if not candidate.exists():
        return candidate
    stamp = (now or datetime.now(timezone.utc)).strftime("%H%M%S")
    candidate = out_root / f"kalshi_benchmark_{date_value}_{stamp}"
    suffix = 2
    while candidate.exists():
        candidate = out_root / f"kalshi_benchmark_{date_value}_{stamp}_{suffix}"
        suffix += 1
    return candidate


def write_artifact(out_dir, mapped, quarantined, status, snapshot_dir,
                   snapshot_manifest, probabilities_dir):
    out_dir.mkdir(parents=True)
    with (out_dir / "winner_benchmark.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=BENCHMARK_COLUMNS,
                                extrasaction="ignore")
        writer.writeheader()
        writer.writerows(mapped)
    date_value = mapped[0]["date"]
    games = status["games_mapped"]
    delay = None
    issued = [r["model_issued_at_utc"] for r in mapped
              if r.get("model_issued_at_utc")]
    if issued and status["sampled_at_utc"]:
        sampled = datetime.fromisoformat(
            status["sampled_at_utc"].replace("Z", "+00:00"))
        first_issue = min(datetime.fromisoformat(
            value.replace("Z", "+00:00")) for value in issued)
        delay = (sampled - first_issue).total_seconds() / 60.0
    earliest = min(r["minutes_before_puck_drop"] for r in mapped)
    (out_dir / "README.md").write_text(f"""# Kalshi winner benchmark — {date_value}

Mapped {len(mapped)} contracts to {games} of {status['games_total']} official
NHL games using exact dates, explicit team aliases and two-team fixture
identities. {status['games_quarantined']} game(s) were quarantined unmapped
(missing/ambiguous/live/rule-changed quotes are never guessed; see
manifest.json). Quotes were sampled before official game starts, after the
direct-team forecast was frozen, so they were not available to the model and
are a separate pregame benchmark. Median quoted spread is
{status['median_spread']:.3f}; quotes were sampled at least {earliest:.1f}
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
before {PROMOTION_GATE_PAIRED_GAMES} paired games and the pre-registered
margin. Attribution: Kalshi public market data.
""")
    display = ["date", "team", "ticker", "sampled_at_utc",
               "model_probability", "yes_bid", "yes_ask", "quoted_midpoint",
               "devigged_probability", "market_minus_model_pp", "spread",
               "volume", "open_interest"]
    headings = "".join(
        f"<th>{escape(col.replace('_', ' ').title())}</th>" for col in display)
    body = []
    for row in mapped:
        cells = []
        for col in display:
            value = row.get(col)
            shown = "—" if value is None else (
                f"{value:.3f}" if isinstance(value, float) else str(value))
            cells.append(f"<td>{escape(shown)}</td>")
        body.append("<tr>" + "".join(cells) + "</tr>")
    (out_dir / "index.html").write_text(
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        "<title>Kalshi pregame quote benchmark</title><style>"
        "body{font:15px system-ui;color:#172c38;max-width:1280px;margin:28px "
        "auto;padding:20px;line-height:1.5}a{color:#08777c}h1{color:#087e83}"
        "main{overflow:auto}table{border-collapse:collapse;font-size:12px}"
        "th,td{padding:8px;border-bottom:1px solid #d5e1e6;text-align:right;"
        "white-space:nowrap}th{background:#f1f6f7}</style></head><body><main>"
        '<p><a href="../../games/">Today’s NHL outlook</a> · '
        '<a href="../../team-model/">Today’s NHL team model</a></p>'
        f"<h1>Kalshi winner quotes — {escape(str(date_value))}</h1>"
        f"<p>{games} of {status['games_total']} games mapped, "
        f"{len(mapped)} two-sided team contracts, median spread "
        f"{status['median_spread']:.3f}. Exact fixture IDs, settlement rules "
        "and timestamps are retained; these quotes were sampled after the "
        "forecast froze and were not model inputs. De-vigged probabilities "
        "normalize the two quoted midpoints; no blend or trading claim.</p>"
        '<p><a href="winner_benchmark.csv">Full mapped quotes and model '
        'probabilities</a> · <a href="README.md">Methods and limitations</a></p>'
        f"<table><thead><tr>{headings}</tr></thead>"
        f"<tbody>{''.join(body)}</tbody></table>"
        "</main></body></html>")
    manifest = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "date": date_value,
        "snapshot": str(Path(snapshot_dir).relative_to(ROOT))
        if Path(snapshot_dir).is_relative_to(ROOT) else str(snapshot_dir),
        "snapshot_sha256": digest(Path(snapshot_dir) / "manifest.json"),
        "raw_snapshot_sha256": {
            source["file"]: source["sha256"]
            for source in snapshot_manifest.get("sources", [])},
        "probabilities": str(Path(probabilities_dir).relative_to(ROOT))
        if Path(probabilities_dir).is_relative_to(ROOT)
        else str(probabilities_dir),
        "probabilities_sha256":
            digest(Path(probabilities_dir) / "manifest.json")
            if (Path(probabilities_dir) / "manifest.json").is_file() else None,
        "market_status": "read_only_benchmark_not_model_input",
        "games_mapped": games,
        "games_total": status["games_total"],
        "quarantined": quarantined,
        "median_minutes_after_model_issue": delay,
        "minimum_minutes_before_game": earliest,
        "median_spread": status["median_spread"],
        "promotion_gate_paired_games": PROMOTION_GATE_PAIRED_GAMES,
        "code_sha256": {
            name: digest(ROOT / name) for name in [
                "scripts/capture_kalshi_benchmark.py",
                "scripts/snapshot_kalshi_hockey.py",
                "src/fantasy/kalshi_benchmark.py"]},
        "files": {p.name: digest(p) for p in sorted(out_dir.iterdir())
                  if p.is_file()},
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n")
    return manifest


def capture(probabilities_dir, out_root, snapshot_dir=None, timeout=20,
            retries=2, now=None):
    """Capture + map; returns the status dict. Never raises for market
    failures -- the caller publishes the slate regardless."""
    probabilities_dir = Path(probabilities_dir)
    games_total = 0
    try:
        probabilities = read_csv_rows(
            probabilities_dir / "team_win_probabilities.csv")
        games_total = len(probabilities)
        if snapshot_dir is None:
            snapshot_dir = run_snapshot(timeout=timeout, retries=retries)
        markets, contracts, snapshot_manifest = load_snapshot(snapshot_dir)
        mapped, quarantined = map_games(probabilities, markets, contracts)
        status = benchmark_status(mapped, quarantined, games_total)
        if mapped:
            date_value = probabilities[0]["date"]
            out_dir = choose_artifact_dir(out_root, date_value, now=now)
            write_artifact(out_dir, mapped, quarantined, status,
                           snapshot_dir, snapshot_manifest,
                           probabilities_dir)
            try:
                artifact_path = str(out_dir.relative_to(ROOT))
            except ValueError:
                artifact_path = str(out_dir)
            status["artifact_path"] = artifact_path
        return status
    except Exception as error:  # degraded-safe by design
        return benchmark_status(
            [], [], games_total,
            error=f"{type(error).__name__}: capture unavailable")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probabilities", required=True, type=Path,
                        help="Team-model release dir with "
                             "team_win_probabilities.csv")
    parser.add_argument("--out-root", type=Path,
                        default=ROOT / "docs/history")
    parser.add_argument("--status-out", type=Path,
                        help="Write capture status JSON here")
    parser.add_argument("--snapshot-dir", type=Path,
                        help="Pre-captured snapshot dir (fixtures/tests); "
                             "default captures KXNHLGAME live")
    parser.add_argument("--timeout", type=int, default=20)
    parser.add_argument("--retries", type=int, default=2)
    args = parser.parse_args(argv)
    status = capture(args.probabilities, args.out_root,
                     snapshot_dir=args.snapshot_dir,
                     timeout=args.timeout, retries=args.retries)
    if args.status_out:
        args.status_out.parent.mkdir(parents=True, exist_ok=True)
        args.status_out.write_text(json.dumps(status, indent=2) + "\n")
    print("Kalshi benchmark status:", status["status"],
          f"mapped {status['games_mapped']}/{status['games_total']}",
          "artifact:", status["artifact_path"] or "none")
    if status["status"] != "captured":
        print("::warning::Kalshi benchmark degraded "
              f"({status['status']}); slate publication continues.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
