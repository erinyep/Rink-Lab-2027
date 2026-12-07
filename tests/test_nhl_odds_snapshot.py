import csv
from datetime import date, datetime
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from scripts import snapshot_nhl_odds as odds


class SnapshotTime(datetime):
    @classmethod
    def now(cls, tz):
        return cls.fromisoformat('2026-12-07T14:00:00+00:00').astimezone(tz)


class NhlOddsSnapshotTests(unittest.TestCase):
    def test_captures_draftkings_odds_and_prizepicks_lines_before_start(self):
        event = dict(id='game', home_team='Boston Bruins', away_team='Buffalo Sabres',
                     commence_time='2026-12-08T03:00:00Z')
        starting = dict(event, id='starting')
        next_day = dict(event, id='next_day', commence_time='2026-12-08T05:00:00Z')
        outcome = dict(name='Over', point=2.5, description='Skater', price=1.91)
        odds_result = dict(event, bookmakers=[
            dict(key='draftkings', markets=[dict(key='player_shots_on_goal', outcomes=[outcome])]),
            dict(key='prizepicks', markets=[
                dict(key='player_shots_on_goal', outcomes=[dict(outcome, multiplier=1.2)]),
            ]),
        ])
        responses = [
            (json.dumps(data).encode(), '50')
            for data in (
                [event, starting, next_day],
                odds_result,
                dict(odds_result, id='starting', commence_time='2026-12-07T14:00:00Z'),
            )
        ]
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            with (
                patch.object(odds, 'ROOT', root),
                patch.object(odds, 'RAW_ROOT', root / 'raw'),
                patch.object(odds, 'PROCESSED_ROOT', root / 'processed'),
                patch.object(odds, 'datetime', SnapshotTime),
                patch.object(odds, 'fetch', side_effect=responses) as fetch,
            ):
                out, manifest = odds.capture('fake-key', date(2026, 12, 7), odds.BOOKMAKERS,
                                             ['player_shots_on_goal'])
            with (out / 'lines.csv').open() as handle:
                rows = list(csv.DictReader(handle))
            self.assertNotIn('fake-key', (out / 'manifest.json').read_text())
            self.assertTrue((root / manifest['raw_snapshot'] / 'events.json').is_file())

        self.assertEqual([call.args[0] for call in fetch.call_args_list],
                         ['/events', '/events/game/odds', '/events/starting/odds'])
        self.assertEqual(manifest['provider_events_sampled_pregame'], ['game'])
        self.assertEqual(manifest['rows_by_bookmaker'], {'draftkings': 1, 'prizepicks': 1})
        self.assertEqual([row['line'] for row in rows], ['2.5', '2.5'])
        self.assertEqual([row['decimal_odds'] for row in rows], ['1.91', ''])
        self.assertEqual([row['dfs_multiplier'] for row in rows], ['', '1.2'])

    def test_http_error_does_not_expose_request_url_or_key(self):
        error = HTTPError(odds.BASE + '/events?apiKey=fake-key', 401, 'Unauthorized', None, None)
        with patch.object(odds, 'urlopen', side_effect=error):
            with self.assertRaisesRegex(SystemExit, r'^The Odds API request failed \(HTTP 401\)\.$'):
                odds.fetch('/events', 'fake-key')
