#!/usr/bin/env python3
"""Capture pregame NHL game odds and player lines from The Odds API."""

import argparse
from collections import Counter
import csv
from datetime import date, datetime, time, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import ssl
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
import truststore


ROOT = Path(__file__).resolve().parents[1]
RAW_ROOT = ROOT / 'data/raw/odds/snapshots'
PROCESSED_ROOT = ROOT / 'data/processed/forecasts'
BASE = 'https://api.the-odds-api.com/v4/sports/icehockey_nhl'
EASTERN = ZoneInfo('America/New_York')
BOOKMAKERS = ('draftkings', 'prizepicks')
MARKETS = (
    'h2h', 'spreads', 'totals', 'player_shots_on_goal', 'player_points',
    'player_goals', 'player_assists', 'player_total_saves',
)
FIELDS = (
    'event_id', 'home_team', 'away_team', 'provider_start_time_utc',
    'sampled_at_utc', 'bookmaker', 'market', 'market_updated_at_utc',
    'outcome', 'player_name', 'line', 'decimal_odds', 'dfs_multiplier',
)


def fetch(path, api_key, **params):
    request = Request(
        BASE + path + '?' + urlencode(dict(params, apiKey=api_key)),
        headers={'User-Agent': 'Rink-Lab/0.1 research', 'Accept': 'application/json'},
    )
    try:
        with urlopen(request, timeout=60,
                     context=truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)) as response:
            return response.read(), response.headers.get('x-requests-remaining')
    except HTTPError as error:
        raise SystemExit(f'The Odds API request failed (HTTP {error.code}).') from None
    except (URLError, TimeoutError):
        raise SystemExit('Could not reach The Odds API.') from None


def timestamp(value):
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError('The Odds API returned a timestamp without a time zone')
    return stamp


def capture(api_key, day, bookmakers, markets):
    started = datetime.now(timezone.utc)
    day_start = datetime.combine(day, time.min, tzinfo=EASTERN).astimezone(timezone.utc)
    day_end = datetime.combine(day + timedelta(days=1), time.min, tzinfo=EASTERN).astimezone(timezone.utc)
    if day < started.astimezone(EASTERN).date():
        raise SystemExit('Choose today or a future Eastern date for a pregame snapshot.')
    payload, remaining = fetch(
        '/events', api_key, commenceTimeFrom=max(started, day_start).isoformat(),
        commenceTimeTo=day_end.isoformat(),
    )
    responses = {'events.json': payload}
    event_ids = set()
    sampled_ids = []
    rows = []
    for event in json.loads(payload):
        start = timestamp(event['commence_time'])
        if not day_start <= start < day_end or start <= datetime.now(timezone.utc):
            continue
        event_id = event['id']
        if event_id in event_ids:
            raise ValueError('The Odds API returned a duplicate event')
        event_ids.add(event_id)
        payload, remaining = fetch(
            f'/events/{quote(event_id, safe="")}/odds', api_key,
            bookmakers=','.join(bookmakers), markets=','.join(markets),
            oddsFormat='decimal', includeMultipliers='true',
        )
        sampled = datetime.now(timezone.utc)
        result = json.loads(payload)
        if result['id'] != event_id:
            raise ValueError('The Odds API returned the wrong event')
        responses[f'event_{len(responses):03d}.json'] = payload
        start = timestamp(result['commence_time'])
        if not day_start <= start < day_end or sampled >= start:
            continue
        sampled_ids.append(event_id)
        for book in result['bookmakers']:
            if book['key'] not in bookmakers:
                continue
            for market in book['markets']:
                if market['key'] not in markets:
                    continue
                for outcome in market['outcomes']:
                    rows.append(dict(
                        event_id=event_id, home_team=result['home_team'], away_team=result['away_team'],
                        provider_start_time_utc=start.astimezone(timezone.utc).isoformat(),
                        sampled_at_utc=sampled.isoformat(), bookmaker=book['key'], market=market['key'],
                        market_updated_at_utc=market.get('last_update'), outcome=outcome['name'],
                        player_name=outcome.get('description'), line=outcome.get('point'),
                        decimal_odds=outcome.get('price') if book['key'] == 'draftkings' else None,
                        dfs_multiplier=outcome.get('multiplier') if book['key'] == 'prizepicks' else None,
                    ))
    stamp = started.strftime('%Y%m%dT%H%M%S%fZ')
    name = f'nhl_odds_{day}_{stamp}'
    raw, out = RAW_ROOT / name, PROCESSED_ROOT / name
    raw.mkdir(parents=True)
    out.mkdir(parents=True)
    for filename, response in responses.items():
        (raw / filename).write_bytes(response)
    with (out / 'lines.csv').open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    manifest = dict(
        source='The Odds API', endpoint=BASE, date_eastern=str(day),
        started_at_utc=started.isoformat(), completed_at_utc=datetime.now(timezone.utc).isoformat(),
        bookmakers=list(bookmakers), markets=list(markets), provider_events_requested=sorted(event_ids),
        provider_events_sampled_pregame=sampled_ids, rows_by_bookmaker=dict(Counter(r['bookmaker'] for r in rows)),
        credits_remaining=remaining, status='provider_event_ids_unmapped_benchmark_only',
        raw_snapshot=str(raw.relative_to(ROOT)),
        sources={name: hashlib.sha256(response).hexdigest() for name, response in responses.items()},
        files={'lines.csv': hashlib.sha256((out / 'lines.csv').read_bytes()).hexdigest()},
    )
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    return out, manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--date', type=date.fromisoformat, default=datetime.now(EASTERN).date())
    parser.add_argument('--bookmakers', nargs='+', choices=BOOKMAKERS, default=BOOKMAKERS)
    parser.add_argument('--markets', nargs='+', choices=MARKETS, default=MARKETS)
    args = parser.parse_args()
    load_dotenv(ROOT / '.env', override=False)
    api_key = os.getenv('ODDS_API_KEY', '').strip()
    if not api_key:
        parser.error('Set ODDS_API_KEY in the environment or the repo’s local .env file.')
    out, manifest = capture(api_key, args.date, args.bookmakers, args.markets)
    print('NHL odds snapshot:', out.relative_to(ROOT))
    print('Quote rows by bookmaker:', manifest['rows_by_bookmaker'])
    print('API credits remaining:', manifest['credits_remaining'])


if __name__ == '__main__':
    main()
