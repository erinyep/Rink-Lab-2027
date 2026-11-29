import json
import tempfile
import unittest
from pathlib import Path

from scripts.review_november_daily_models import team_releases_for_date


class TeamReleaseDiscoveryTests(unittest.TestCase):
    def test_manual_names_and_timestamp_order(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, day, stamp in [
                ('team_context_daily_2026-11-27_old', '2026-11-27', '2026-11-27T16:00:00Z'),
                ('team_context_2026-11-27_1731', '2026-11-27', '2026-11-27T17:31:00Z'),
                ('team_context_other', '2026-11-28', '2026-11-28T16:00:00Z'),
            ]:
                folder = root / name
                folder.mkdir()
                (folder / 'manifest.json').write_text(json.dumps(dict(date=day, created_at_utc=stamp)))
                (folder / 'team_win_probabilities.csv').write_text('game_id\n')
            (root / 'team_context_incomplete').mkdir()
            found = team_releases_for_date(root, '2026-11-27')
            self.assertEqual([p.name for p in found], [
                'team_context_daily_2026-11-27_old', 'team_context_2026-11-27_1731'])
            self.assertEqual(team_releases_for_date(root, '2026-11-29'), [])
