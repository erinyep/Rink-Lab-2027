"""Publish official recent results and explicit saved-forecast coverage."""
import argparse
from datetime import datetime, timezone
import hashlib
from html import escape
import json
from pathlib import Path
import sys

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.evaluate_daily_forecasts import verify_manifest_files, digest


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ['boxscores', 'actuals', 'review', 'out']:
        ap.add_argument('--' + name, type=Path, required=True)
    ap.add_argument('--from-date', required=True)
    args = ap.parse_args()
    actual_manifest = verify_manifest_files(args.actuals, [])
    review_manifest = verify_manifest_files(args.review, [])
    if review_manifest['actuals_manifest_sha256'] != digest(args.actuals / 'manifest.json'):
        raise ValueError('Review and actuals vintages differ')
    meta = json.loads((args.boxscores / 'metadata.json').read_text())
    if meta['unfinished_games']:
        raise ValueError('Requested history contains unfinished games')
    saved = set(pd.read_csv(args.review / 'team_games.csv').game_id)
    frozen_dates = set(json.loads((args.review / 'summary.json').read_text())['forecast_dates'])
    rows = []
    for source in meta['sources']:
        path = args.boxscores / source['file']
        if digest(path) != source['sha256']:
            raise ValueError('Official source hash mismatch')
        if not path.name.startswith('boxscore_'):
            continue
        box = json.loads(path.read_text())
        if box['gameDate'] < args.from_date:
            continue
        rows.append(dict(date=box['gameDate'], game_id=box['id'],
                         away=box['awayTeam']['abbrev'], home=box['homeTeam']['abbrev'],
                         away_score=box['awayTeam']['score'], home_score=box['homeTeam']['score'],
                         ending=box['periodDescriptor']['periodType'],
                         saved_player_forecast=box['gameDate'] in frozen_dates,
                         scored_team_probability=box['id'] in saved))
    games = pd.DataFrame(rows).sort_values(['date', 'game_id'])
    if games.game_id.duplicated().any():
        raise ValueError('Duplicate games')
    args.out.mkdir(parents=True, exist_ok=False)
    games.to_csv(args.out / 'game_results.csv', index=False)
    for filename in ['skater_game_stats.csv', 'goalie_game_stats.csv']:
        frame = pd.read_csv(args.actuals / filename)
        frame[frame.game_id.isin(games.game_id)].to_csv(args.out / filename, index=False)
    through = meta['through_eastern_date']
    counts = games.groupby('date').agg(games=('game_id', 'size'),
        saved_player_forecasts=('saved_player_forecast', 'sum'),
        scored_team_probabilities=('scored_team_probability', 'sum')).reset_index()
    note = ('Official NHL finals, including overtime and shootout winners. Player scoring excludes '
            'shootout deciding goals. Dates without preserved pregame forecasts are actual results '
            'only, not reconstructed prediction tests. November 26 had no games. No coefficients changed.')
    title = f'Recent results through {through}'
    body = f'<h1>{title}</h1><p>{len(games)} finals; season history: {meta["final_games"]} finals.</p>'
    body += f'<p>{escape(note)}</p>' + counts.to_html(index=False) + games.to_html(index=False)
    body += '<p><a href="game_results.csv">Final scores CSV</a> · <a href="skater_game_stats.csv">Skater actuals</a> · <a href="goalie_game_stats.csv">Goalie actuals</a></p>'
    (args.out / 'index.html').write_text('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>' + title + '</title><style>body{font:16px system-ui;max-width:1100px;margin:30px auto;padding:20px;line-height:1.5}table{border-collapse:collapse}td,th{padding:7px;border-bottom:1px solid #ddd}</style>' + body + '</html>')
    (args.out / 'README.md').write_text(f'# {title}\n\n{len(games)} finals. {note}\n\n[Final scores](game_results.csv) · [Skater actuals](skater_game_stats.csv) · [Goalie actuals](goalie_game_stats.csv)\n')
    manifest = dict(created_at_utc=datetime.now(timezone.utc).isoformat(), through=through,
                    from_date=args.from_date, games=len(games), actuals=str(args.actuals),
                    actuals_manifest_sha256=digest(args.actuals / 'manifest.json'),
                    boxscores_metadata_sha256=digest(args.boxscores / 'metadata.json'),
                    review=str(args.review), review_manifest_sha256=digest(args.review / 'manifest.json'),
                    files={p.name: digest(p) for p in args.out.iterdir() if p.is_file()})
    (args.out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(counts.to_string(index=False))


if __name__ == '__main__':
    main()
