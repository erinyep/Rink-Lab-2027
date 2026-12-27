#!/usr/bin/env python3
"""Save official projected lineups and resolve names against current NHL rosters."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import ssl
import traceback
import time
import unicodedata
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import pandas as pd
import truststore

# Explicit spelling corrections checked against the team's official NHL roster.
# Preserve the article's original spelling and record the identity method per row.
ROSTER_NAME_ALIASES = {
    ('BOS', 'Michael Eyssiont'): 'Michael Eyssimont',
    ('WSH', 'Alaiksei Protas'): 'Aliaksei Protas',
    ('CHI', 'Wyat Kaiser'): 'Wyatt Kaiser',
    ('NSH', 'Nicolas Hauge'): 'Nicolas Hague',
    ('NSH', 'Deamon Hunt'): 'Daemon Hunt',
}


class ArticleParagraphs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.article = False
        self.collect = False
        self.parts = []
        self.paragraphs = []

    def handle_starttag(self, tag, attrs):
        if tag == 'article':
            self.article = True
        if self.article and tag in {'p', 'h1', 'h2', 'h3'}:
            self.collect = True
            self.parts = []
        if self.collect and tag == 'br':
            self.parts.append(' ')

    def handle_data(self, data):
        if self.collect:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if self.collect and tag in {'p', 'h1', 'h2', 'h3'}:
            self.paragraphs.append(' '.join(''.join(self.parts).split()))
            self.collect = False
        if tag == 'article':
            self.article = False


def normalized_name(name):
    text = unicodedata.normalize('NFKD', name)
    return ''.join(c for c in text.lower() if c.isalnum() and not unicodedata.combining(c))


def parse_lineups(paragraphs, teams):
    rows = []
    current = None
    unit = 0
    goalies = 0
    for text in paragraphs:
        if text.lower().endswith(' projected lineup'):
            label = text[:-len(' projected lineup')].lower()
            matches = [team for team, name in teams.items() if name.lower().endswith(label)]
            # Per-team salvage: an unresolved section quarantines only that
            # section; the opponent's parsed lineup stays usable.
            current = matches[0] if len(matches) == 1 else None
            unit = goalies = 0
        elif text.lower() == 'status report':
            current = None
        elif current and text.startswith(('Scratched:', 'Injured:')):
            status, names = text.split(':', 1)
            for name in re.sub(r'\([^)]*\)', '', names).split(','):
                if name.strip() and name.strip().lower() not in {'none', 'none.'}:
                    rows.append(dict(team=current, player_name=name.strip(), projected_status=status.lower(), unit=None, role=None))
        elif current and text:
            names = re.split(r'\s*(?:--|–|—)\s*', text)
            if len(names) in {2, 3}:
                unit += 1
                role = 'F' if unit <= 4 else 'D'
                for name in names:
                    rows.append(dict(team=current, player_name=name, projected_status='projected_skater', unit=unit, role=role))
            elif len(names) == 1 and goalies < 2 and unit >= 6:
                goalies += 1
                rows.append(dict(team=current, player_name=text, projected_status='projected_goalie' if goalies == 1 else 'listed_backup', unit=goalies, role='G'))
    return rows


def partition_ambiguous_teams(rows):
    """Keep other teams usable without guessing which duplicate name/status wins.

    A repeated name may describe distinct players (Vancouver's Petterssons) or
    conflicting availability. Preserve the source HTML and quarantine that team's
    entire published scenario; downstream selection retains its usual fallback.
    """
    seen, ambiguous = set(), set()
    for row in rows:
        key = (row['team'], normalized_name(row['player_name']))
        if key in seen:
            ambiguous.add(row['team'])
        seen.add(key)
    return [row for row in rows if row['team'] not in ambiguous], ambiguous


class ArticleNotPublishedError(Exception):
    """NHL.com served its soft-404 page instead of the preview article.

    A missing preview does not return HTTP 404: NHL.com redirects to
    /errors/not-found with HTTP 200 and no <article> body (observed
    2026-12-27, when the DAL@MTL and OTT@NYI previews published after
    capture). Treating that page as a fetched article made the parser
    raise ValueError, so both teams were misreported parse_failed and
    the remaining slug variants were never tried.
    """


def classify_capture_error(error):
    """Map a capture failure to a safe, public status/detail pair.

    Only the HTTP status or exception class is surfaced (never messages,
    URLs with credentials, or response bodies), so docs/status.json can
    distinguish 'article not published yet' from a parser break.
    """
    if isinstance(error, HTTPError):
        if error.code == 404:
            return 'not_published_yet', 'HTTPError 404'
        return 'source_http_error', f'HTTPError {error.code}'
    if isinstance(error, (URLError, TimeoutError, ConnectionError)):
        return 'source_unavailable', type(error).__name__
    if isinstance(error, ArticleNotPublishedError):
        return 'not_published_yet', 'soft 404: no lineup sections'
    if isinstance(error, ValueError):
        return 'parse_failed', 'ValueError'
    return 'source_unavailable', type(error).__name__


def _slug(text):
    return re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')


def article_candidate_urls(teams, date):
    """Guessed NHL.com preview URLs, most likely first.

    NHL.com has typo'd the year in a slug before (december-21-2025 for a
    2026 game), and some previews use nickname-only slugs, so fall back
    through year +/-1 and nickname variants before giving up.
    teams: ordered {abbrev: (place, common)} or {abbrev: full_name}.
    """
    full, nick = [], []
    for value in teams.values():
        if isinstance(value, (tuple, list)):
            place, common = value
            full.append(f'{place} {common}')
            nick.append(common)
        else:
            full.append(value)
            nick.append(value.rsplit(' ', 1)[-1])
    day = pd.Timestamp(date)
    urls = []
    for names in (full, nick):
        slug = '-'.join(_slug(name) for name in names)
        for year in (day.year, day.year - 1, day.year + 1):
            date_slug = day.strftime(f'%B-%-d-{year}').lower()
            url = f'https://www.nhl.com/news/{slug}-game-preview-{date_slug}'
            if url not in urls:
                urls.append(url)
    return urls


def fetch_article(fetch, game_id, urls, sleep=time.sleep):
    """Fetch the first candidate that exists; one retry on transient errors.

    404 means that slug variant does not exist (usually: not published
    yet), so move to the next variant without retrying. Transient
    failures (5xx, network, timeout) get exactly one retry with backoff
    on the same URL. Returns (html, source, url); re-raises the last
    error when every candidate fails.
    """
    last_error = None
    for url in urls:
        for attempt in range(2):
            try:
                html, source = fetch(url, f'lineup_{game_id}.html')
                return html, source, url
            except HTTPError as error:
                last_error = error
                if error.code == 404:
                    break
                if attempt == 0 and error.code >= 500:
                    sleep(2)
                    continue
                break
            except (URLError, TimeoutError, ConnectionError) as error:
                last_error = error
                if attempt == 0:
                    sleep(2)
                    continue
                break
    raise last_error


def acquire_game(game, date, fetch, sleep=time.sleep):
    """Acquire one game's projected lineups, degraded-safe per team."""
    team_parts = {game[side]['abbrev']: (game[side]['placeName']['default'],
                                         game[side]['commonName']['default'])
                  for side in ['awayTeam', 'homeTeam']}
    names = {team: f'{place} {common}' for team, (place, common) in team_parts.items()}
    urls = article_candidate_urls(team_parts, date)
    url = urls[0]
    try:
        # A fetched candidate with no lineup rows is not the article:
        # NHL.com soft-404s unpublished previews (HTTP 200, no <article>),
        # so fall through the slug variants exactly as for a real 404.
        # A page that does carry a projected-lineup heading but parses to
        # nothing is a genuine parser break and stays parse_failed.
        parsed, article_source = [], None
        last_error, hard_error, saw_lineup_heading = None, None, False
        for candidate in urls:
            try:
                html, source, fetched_url = fetch_article(
                    fetch, game['id'], [candidate], sleep=sleep)
            except Exception as error:
                last_error = error
                # A transient/HTTP failure on any variant means publication
                # state is unknown; it outranks soft-404s on other variants.
                if hard_error is None and not (
                        isinstance(error, HTTPError) and error.code == 404):
                    hard_error = error
                continue
            article = ArticleParagraphs()
            article.feed(html.decode())
            rows = parse_lineups(article.paragraphs, names)
            if rows:
                parsed, article_source, url = rows, source, fetched_url
                break
            if any(text.lower().endswith(' projected lineup')
                   for text in article.paragraphs):
                saw_lineup_heading = True
                url = fetched_url
            last_error = ArticleNotPublishedError(candidate)
        if not parsed:
            if saw_lineup_heading:
                raise ValueError('No lineup sections parsed from article')
            raise hard_error or last_error
    except Exception as error:
        status, detail = classify_capture_error(error)
        return [], [dict(game_id=game['id'], team=team, status=status,
                         detail=detail, source_url=url) for team in names], []
    # Per-team salvage: keep teams whose section parsed; record the rest
    # as incomplete instead of discarding the whole game.
    parsed_teams = {row['team'] for row in parsed}
    missing = {team for team in names if team not in parsed_teams}
    parsed, ambiguous_teams = partition_ambiguous_teams(parsed)
    game_sources = [article_source]
    roster_failed = set()
    for team in names:
        if team in ambiguous_teams or team in missing:
            continue
        try:
            roster_data, roster_source = fetch(f'https://api-web.nhle.com/v1/roster/{team}/current', f'roster_{team}.json')
            roster = json.loads(roster_data)
            identities = {}
            for group in ['forwards', 'defensemen', 'goalies']:
                for player in roster[group]:
                    name = player['firstName']['default'] + ' ' + player['lastName']['default']
                    identities.setdefault(normalized_name(name), []).append(player['id'])
        except Exception:
            # Identity source unavailable or malformed (e.g. a missing
            # roster group): quarantine this team only, never the slate.
            roster_failed.add(team)
            parsed = [row for row in parsed if row['team'] != team]
            continue
        game_sources.append(roster_source)
        for row in parsed:
            if row['team'] != team:
                continue
            identity_name = ROSTER_NAME_ALIASES.get((team, row['player_name']), row['player_name'])
            matches = identities.get(normalized_name(identity_name), [])
            row.update(game_id=game['id'], date=date, player_id=matches[0] if len(matches) == 1 else None,
                       match_status='matched' if len(matches) == 1 else 'unresolved', source_url=url,
                       identity_name=identity_name, match_method='explicit_roster_spelling_alias' if identity_name != row['player_name'] else 'normalized_exact_name',
                       retrieved_at_utc=article_source['retrieved_at_utc'], source_status='projected_not_confirmed',
                       source='nhl_com_projected_lineup', source_as_of_date=date)
    coverage = []
    for team in names:
        if team in ambiguous_teams:
            status, detail = 'ambiguous_player_names_or_statuses', None
        elif team in roster_failed:
            status, detail = 'roster_identity_unavailable', None
        elif team in missing:
            status, detail = 'parse_failed', 'team section missing from article'
        else:
            status, detail = 'projected_lineup_available', None
        coverage.append(dict(game_id=game['id'], team=team, status=status,
                             detail=detail, source_url=url))
    return parsed, coverage, game_sources



PUCKAPI_GOALIES_URL = 'https://mcp.puckapi.com/v1/get_starting_goalies'
PUCKAPI_GOALIE_STATUSES = {'confirmed', 'expected', 'likely', 'unknown'}


def puckapi_goalie_rows(payload, games, date, retrieved_at_utc):
    """Rows for PuckAPI starting-goalie picks, NHL.com misses only (caller filters).

    The source's own status is preserved verbatim in source_status
    (puckapi_confirmed/expected/likely/unknown); it is never upgraded to a
    league confirmation. Rows without a player_id stay unresolved so
    downstream blending quarantines them.
    """
    data = payload.get('data', payload) if isinstance(payload, dict) else {}
    if not isinstance(data, dict):
        data = {}
    slate = {int(game['id']): game for game in games}
    rows = []
    for game in data.get('games') or []:
        try:
            game_id = int(game.get('game_id'))
        except (TypeError, ValueError):
            continue
        if game_id not in slate:
            continue
        for side in ('away', 'home'):
            entry = game.get(side) or {}
            goalie = entry.get('goalie')
            team = entry.get('team')
            if not goalie or not team:
                continue
            status = str(goalie.get('status') or 'unknown').lower()
            if status not in PUCKAPI_GOALIE_STATUSES:
                status = 'unknown'
            player_id = goalie.get('player_id')
            rows.append(dict(
                team=team, player_name=goalie.get('name'),
                projected_status='projected_goalie', unit=1, role='G',
                game_id=game_id, date=date,
                player_id=int(player_id) if player_id else None,
                match_status='matched' if player_id else 'unresolved',
                source_url=PUCKAPI_GOALIES_URL,
                identity_name=goalie.get('name'),
                match_method='puckapi_player_id' if player_id else 'unresolved',
                retrieved_at_utc=retrieved_at_utc,
                source_status=f'puckapi_{status}',
                source='puckapi_goalies', source_as_of_date=date))
    return rows


def _toi_seconds(value):
    try:
        minutes, seconds = str(value).split(':')
        return int(minutes) * 60 + int(seconds)
    except (ValueError, AttributeError):
        return 0


def carry_forward_rows(boxscore, team, game_id, date, last_game_date, retrieved_at_utc):
    """Last-game skaters by TOI, labelled stale -- never a projection.

    projected_status is carry_forward_skater (not projected_skater), so
    downstream selection keeps its heuristic and cannot present these as
    today's projected lineup. A same-day demotion/scratch is invisible
    here by construction.
    """
    stats = (boxscore.get('playerByGameStats') or {})
    side = None
    for key in ('awayTeam', 'homeTeam'):
        if (boxscore.get(key) or {}).get('abbrev') == team:
            side = key
    if side is None:
        return []
    rows = []
    for group, role, slots in (('forwards', 'F', 12), ('defense', 'D', 6)):
        players = sorted(stats.get(side, {}).get(group) or [],
                         key=lambda p: _toi_seconds(p.get('toi')), reverse=True)
        for player in players[:slots]:
            name = (player.get('name') or {}).get('default')
            player_id = player.get('playerId')
            if not name or not player_id:
                continue
            rows.append(dict(
                team=team, player_name=name,
                projected_status='carry_forward_skater', unit=None, role=role,
                game_id=game_id, date=date, player_id=int(player_id),
                match_status='matched',
                source_url='https://api-web.nhle.com/v1/gamecenter/boxscore',
                identity_name=name, match_method='nhl_boxscore_player_id',
                retrieved_at_utc=retrieved_at_utc,
                source_status='stale_last_game_not_projected',
                source='carry_forward_last_game',
                source_as_of_date=last_game_date))
    return rows


def apply_fallbacks(rows, coverage, games, date, retrieved_at_utc,
                    puckapi_payload=None, carry_fetch=None):
    """Fill NHL.com misses only; every failure degrades, never blocks.

    Goalies: PuckAPI rows for teams with no matched NHL.com projected
    goalie. Lines: carry-forward rows for teams whose NHL.com section was
    not captured. Coverage rows gain goalie_source / lineup_source /
    source_as_of_date annotations; the NHL.com status is preserved.
    """
    rows = list(rows)
    have_goalie = {(row['game_id'], row['team']) for row in rows
                   if row.get('projected_status') == 'projected_goalie'
                   and row.get('match_status') == 'matched'}
    have_lineup = {(row['game_id'], row['team']) for row in coverage
                   if row.get('status') == 'projected_lineup_available'}
    annotations = {}
    if puckapi_payload is not None:
        for row in puckapi_goalie_rows(puckapi_payload, games, date, retrieved_at_utc):
            key = (row['game_id'], row['team'])
            if key in have_goalie:
                continue
            rows.append(row)
            have_goalie.add(key)
            annotations.setdefault(key, {})['goalie_source'] = row['source_status']
    if carry_fetch is not None:
        for entry in coverage:
            key = (entry['game_id'], entry['team'])
            if key in have_lineup:
                continue
            try:
                boxscore, last_game_date = carry_fetch(entry['team'])
                carried = carry_forward_rows(boxscore, entry['team'], entry['game_id'],
                                             date, last_game_date, retrieved_at_utc)
            except Exception:
                carried = []
            if carried:
                rows.extend(carried)
                note = annotations.setdefault(key, {})
                note['lineup_source'] = 'carry_forward_last_game'
                note['source_as_of_date'] = last_game_date
    for entry in coverage:
        note = annotations.get((entry['game_id'], entry['team']), {})
        entry.setdefault('goalie_source', note.get('goalie_source'))
        entry.setdefault('lineup_source', note.get('lineup_source'))
        entry.setdefault('source_as_of_date', note.get('source_as_of_date'))
    return rows, coverage


def quarantine_duplicate_teams(rows):
    """Drop only teams with a true duplicate player; keep the rest.

    Identity is player_id where present, so abbreviated carry-forward
    names shared by distinct players (two "E. Pettersson"s) are not
    duplicates. Unresolved rows fall back to normalized name. A team
    with a repeated identity is quarantined whole (ambiguous which row
    wins), but no other team is discarded.
    """
    seen, quarantined = set(), set()
    for row in rows:
        player_id = row.get('player_id')
        identity = ('id', player_id) if player_id else ('name', normalized_name(row.get('player_name') or ''))
        key = (row.get('game_id'), row.get('team'), identity)
        if key in seen:
            quarantined.add((row.get('game_id'), row.get('team')))
        seen.add(key)
    kept = [row for row in rows if (row.get('game_id'), row.get('team')) not in quarantined]
    return kept, quarantined


def safe_failure_summary(error):
    """Exception class + deepest file:line only; never the message.

    Messages can carry URLs, credentials, or private payloads, so the
    public status records just enough to locate the break.
    """
    frames = traceback.extract_tb(error.__traceback__)
    location = None
    if frames:
        # Prefer the deepest frame in this script: it locates our break
        # without naming caller/test files.
        own = [f for f in frames if Path(f.filename).name == 'snapshot_nhl_lineups.py']
        frame = own[-1] if own else frames[-1]
        location = f'{Path(frame.filename).name}:{frame.lineno}'
    return dict(exception_class=type(error).__name__, location=location)


LINEUP_COLUMNS = ['team', 'player_name', 'projected_status', 'unit', 'role',
                  'game_id', 'date', 'player_id', 'match_status', 'source_url',
                  'identity_name', 'match_method', 'retrieved_at_utc', 'source_status',
                  'source', 'source_as_of_date']
COVERAGE_COLUMNS = ['game_id', 'team', 'status', 'detail', 'source_url',
                    'goalie_source', 'lineup_source', 'source_as_of_date']


def write_snapshot(rows, coverage, raw, out, date, sources, capture_failure=None):
    """Write rows/coverage/manifest, quarantining duplicate teams.

    Always writes manifest.json + coverage.csv + projected_lineups.csv
    (possibly empty) so a degraded capture is recorded, not silent.
    Returns (frame, quarantined_teams).
    """
    rows, quarantined = quarantine_duplicate_teams(rows)
    coverage = [dict(entry) for entry in coverage]
    for entry in coverage:
        if (entry.get('game_id'), entry.get('team')) in quarantined:
            if entry.get('status') == 'projected_lineup_available':
                entry['status'] = 'duplicate_player_quarantined'
            entry['detail'] = 'duplicate player rows quarantined for this team'
            # Fallback annotations must not claim rows that were dropped.
            if not any(r.get('team') == entry.get('team')
                       and r.get('source') == 'carry_forward_last_game' for r in rows):
                entry['lineup_source'] = None
                entry['source_as_of_date'] = None
            if not any(r.get('team') == entry.get('team')
                       and r.get('source') == 'puckapi_goalies' for r in rows):
                entry['goalie_source'] = None
    raw.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    frame = pd.DataFrame(rows, columns=LINEUP_COLUMNS)
    frame.to_csv(out / 'projected_lineups.csv', index=False)
    pd.DataFrame(coverage, columns=COVERAGE_COLUMNS).to_csv(out / 'coverage.csv', index=False)
    metadata = dict(date=date, retrieved_at_utc=datetime.now(timezone.utc).isoformat(), raw_snapshot=str(raw), sources=sources,
                    capture_failure=capture_failure,
                    quarantined_teams=sorted(team for _, team in quarantined if team),
                    interpretation='NHL.com projected lineups are primary. Fallback rows are labelled by source: puckapi_goalies (source_status preserves the source claim, e.g. puckapi_confirmed; not a league confirmation) and carry_forward_last_game skaters (stale last-game TOI order, source_as_of_date is that game; never a projection).',
                    files={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in out.glob('*.csv')})
    (raw / 'metadata.json').write_text(json.dumps(metadata, indent=2) + '\n')
    (out / 'manifest.json').write_text(json.dumps(metadata, indent=2) + '\n')
    return frame, quarantined


def run_snapshot(date, allow_empty, raw, out, fetch, puckapi_payload=None,
                 puckapi_source=None):
    """Acquire + fallbacks + write; degraded-safe when allow_empty.

    On an unexpected failure with allow_empty, still writes an empty
    snapshot whose manifest records a safe capture_failure summary, so
    publication proceeds with trial lineups and status shows why.
    """
    sources = []
    try:
        data, source = fetch('https://api-web.nhle.com/v1/schedule/' + date, 'schedule.json')
        sources.append(source)
        games = [g for day in json.loads(data)['gameWeek'] if day['date'] == date for g in day['games'] if g['gameType'] == 2]
        if not games:
            raise ValueError('No official games for requested date')
        rows, coverage = [], []

        def acquire(game):
            try:
                return acquire_game(game, date, fetch)
            except Exception as error:
                # One game's unexpected break quarantines that game only.
                teams = [game[side]['abbrev'] for side in ('awayTeam', 'homeTeam')]
                return [], [dict(game_id=game['id'], team=team,
                                 status='source_unavailable',
                                 detail=type(error).__name__, source_url=None)
                            for team in teams], []

        with ThreadPoolExecutor(max_workers=6) as pool:
            for game_rows, game_coverage, game_sources in pool.map(acquire, games):
                rows.extend(game_rows)
                coverage.extend(game_coverage)
                sources.extend(game_sources)

        retrieved = datetime.now(timezone.utc).isoformat()
        if puckapi_source:
            sources.append(puckapi_source)

        def carry_fetch(team):
            day = pd.Timestamp(date)
            season = f'{day.year if day.month >= 7 else day.year - 1}{day.year + 1 if day.month >= 7 else day.year}'
            schedule_data, schedule_source = fetch(
                f'https://api-web.nhle.com/v1/club-schedule-season/{team}/{season}',
                f'club_schedule_{team}.json')
            sources.append(schedule_source)
            prior = [g for g in json.loads(schedule_data).get('games', [])
                     if g.get('gameType') == 2 and str(g.get('gameDate', '')) < date
                     and g.get('gameState') in {'OFF', 'FINAL'}]
            if not prior:
                raise ValueError('No prior completed game')
            last = max(prior, key=lambda g: g['gameDate'])
            boxscore_data, boxscore_source = fetch(
                f"https://api-web.nhle.com/v1/gamecenter/{last['id']}/boxscore",
                f'boxscore_{team}_{last["id"]}.json')
            sources.append(boxscore_source)
            return json.loads(boxscore_data), last['gameDate']

        try:
            rows, coverage = apply_fallbacks(rows, coverage, games, date, retrieved,
                                             puckapi_payload=puckapi_payload,
                                             carry_fetch=carry_fetch)
        except Exception:
            # Fallbacks are optional; NHL.com rows/coverage stand as-is.
            pass
        frame, _ = write_snapshot(rows, coverage, raw, out, date, sources)
        if frame.empty and not allow_empty:
            raise ValueError('No projected lineups acquired')
        return frame
    except Exception as error:
        if not allow_empty:
            raise
        frame, _ = write_snapshot([], [], raw, out, date, sources,
                                  capture_failure=safe_failure_summary(error))
        return frame



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--date', required=True)
    parser.add_argument('--allow-empty', action='store_true',
                        help='Write a degraded snapshot (coverage + manifest, no rows) instead of failing when no projected lineups are acquired; for automation that must still publish with trial lineups')
    args = parser.parse_args()
    now = datetime.now(timezone.utc)
    raw = Path('data/raw/nhl/snapshots') / now.strftime('projected_lineups_%Y%m%dT%H%M%SZ')
    raw.mkdir(parents=True)
    out = Path('data/processed/forecasts') / raw.name

    def fetch(url, filename):
        with urlopen(Request(url, headers={'User-Agent': 'Rink-Lab/0.1 research'}), context=truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT), timeout=60) as response:
            data = response.read()
        (raw / filename).write_bytes(data)
        return data, dict(file=filename, url=url, retrieved_at_utc=datetime.now(timezone.utc).isoformat(), sha256=hashlib.sha256(data).hexdigest())

    # Fallbacks fill NHL.com misses only and degrade silently: a missing
    # PUCKAPI_API_KEY (free tier, GitHub secret) or any fetch failure just
    # leaves the NHL.com result as-is.
    puckapi_payload, puckapi_source = None, None
    puckapi_key = os.environ.get('PUCKAPI_API_KEY')
    if puckapi_key:
        try:
            request = Request(PUCKAPI_GOALIES_URL,
                              data=json.dumps({'date': args.date}).encode(),
                              headers={'Content-Type': 'application/json',
                                       'x-api-key': puckapi_key,
                                       'User-Agent': 'Rink-Lab/0.1 research'})
            with urlopen(request, context=truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT), timeout=30) as response:
                puckapi_bytes = response.read()
            (raw / 'puckapi_goalies.json').write_bytes(puckapi_bytes)
            puckapi_payload = json.loads(puckapi_bytes)
            puckapi_source = dict(file='puckapi_goalies.json', url=PUCKAPI_GOALIES_URL,
                                  retrieved_at_utc=datetime.now(timezone.utc).isoformat(),
                                  sha256=hashlib.sha256(puckapi_bytes).hexdigest())
        except Exception:
            puckapi_payload, puckapi_source = None, None

    frame = run_snapshot(args.date, args.allow_empty, raw, out, fetch,
                         puckapi_payload=puckapi_payload,
                         puckapi_source=puckapi_source)
    print('Projected lineups:', out)
    if frame.empty:
        print('Degraded snapshot: no projected lineups acquired; coverage records the failure per team.')
    else:
        print(frame.groupby(['team', 'projected_status']).size().to_string())
        print('Unresolved names:', frame.loc[frame.match_status.ne('matched'), ['team', 'player_name', 'projected_status']].to_dict('records'))


if __name__ == '__main__':
    main()
