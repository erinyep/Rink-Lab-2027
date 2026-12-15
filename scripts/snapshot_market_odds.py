#!/usr/bin/env python3
"""Optional degraded-safe The Odds API consensus capture (benchmark only).

One call: GET /v4/sports/icehockey_nhl/odds with markets=h2h,totals and
regions=us,eu (Pinnacle is an EU-region book) = 4 credits/day at the
documented 1 credit per market per region; the free Starter tier
(500 credits/mo) is ample for a daily capture. Key comes only from the
ODDS_API_KEY environment variable or local .env -- never committed,
never printed. No key (or, unless --strict, any fetch failure) prints a
skip status and exits 0 so publication is never blocked. Kalshi capture
remains scripts/snapshot_kalshi_hockey.py (free public API, no auth).
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import ssl
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.fantasy.market_odds import consensus_from_payload

BASE = 'https://api.the-odds-api.com/v4/sports/icehockey_nhl/odds'
EASTERN = ZoneInfo('America/New_York')


def fetch(api_key):
    params = dict(apiKey=api_key, regions='us,eu', markets='h2h,totals',
                  bookmakers='draftkings,fanduel,pinnacle',
                  oddsFormat='decimal')
    request = Request(BASE + '?' + urlencode(params),
                      headers={'User-Agent': 'Rink-Lab/0.1 research',
                               'Accept': 'application/json'})
    try:
        import truststore
        context = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except ImportError:
        context = None
    with urlopen(request, timeout=60, context=context) as response:
        return response.read(), response.headers.get('x-requests-remaining')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--date', help='Eastern date YYYY-MM-DD; default today')
    parser.add_argument('--strict', action='store_true',
                        help='Fail instead of degraded-safe skip')
    args = parser.parse_args()
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / '.env', override=False)
    except ImportError:
        pass
    api_key = os.environ.get('ODDS_API_KEY')
    if not api_key:
        print(json.dumps(dict(status='skipped_no_odds_api_key',
                              source='the_odds_api')))
        return 0
    now = datetime.now(timezone.utc)
    day = args.date or now.astimezone(EASTERN).date().isoformat()
    try:
        payload, remaining = fetch(api_key)
        events = [e for e in json.loads(payload)
                  if datetime.fromisoformat(e['commence_time'].replace('Z', '+00:00'))
                  .astimezone(EASTERN).date().isoformat() == day
                  and datetime.fromisoformat(e['commence_time'].replace('Z', '+00:00')) > now]
    except (HTTPError, URLError, TimeoutError, ValueError, KeyError) as exc:
        if args.strict:
            raise SystemExit(f'The Odds API capture failed ({type(exc).__name__}).')
        print(json.dumps(dict(status='skipped_fetch_failed',
                              error=type(exc).__name__, source='the_odds_api')))
        return 0
    consensus = consensus_from_payload(events, sampled_at_utc=now.isoformat())
    stamp = now.strftime('%Y%m%dT%H%M%S%fZ')
    name = f'market_odds_{day}_{stamp}'
    raw = ROOT / 'data/raw/odds/snapshots' / name
    out = ROOT / 'data/processed/forecasts' / name
    raw.mkdir(parents=True)
    out.mkdir(parents=True)
    (raw / 'odds.json').write_bytes(payload)
    consensus.to_csv(out / 'market_consensus.csv', index=False)
    manifest = dict(
        source='The Odds API', endpoint=BASE, date_eastern=day,
        sampled_at_utc=now.isoformat(), credits_remaining=remaining,
        events=len(consensus), status='benchmark_only_not_model_input',
        raw_snapshot=str(raw.relative_to(ROOT)),
        sources={'odds.json': hashlib.sha256(payload).hexdigest()},
        files={'market_consensus.csv': hashlib.sha256(
            (out / 'market_consensus.csv').read_bytes()).hexdigest()})
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print('Market odds snapshot:', out.relative_to(ROOT))
    print(json.dumps(dict(status='captured', events=len(consensus),
                          credits_remaining=remaining)))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
