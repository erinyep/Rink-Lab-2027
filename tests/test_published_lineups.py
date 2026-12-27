import unittest
import pandas as pd
from scripts.build_team_total_trial import select_lineup
from scripts.snapshot_nhl_lineups import ArticleParagraphs, parse_lineups, partition_ambiguous_teams


class PublishedLineupTests(unittest.TestCase):
    def setUp(self):
        self.players = pd.DataFrame(dict(player_id=range(20), injury_status='UNKNOWN',
            has_forecast=True, position_group=['F']*14+['D']*6,
            played_last_team_game=True, toi_minutes_per_game=20))
        self.published = pd.DataFrame(dict(player_id=list(range(2,14))+list(range(14,20)),
            role=['F']*12+['D']*6, projected_status='projected_skater'))

    def test_complete_source_replaces_heuristic_and_keeps_other_players(self):
        result = select_lineup(self.players, published_lineup=self.published)
        self.assertEqual(set(result.loc[result.selected_for_trial, 'player_id']), set(range(2,20)))
        self.assertEqual(len(result),20)
        self.assertTrue(result.published_lineup_applied.all())

    def test_incomplete_unresolved_or_duplicate_source_preserves_heuristic(self):
        expected = select_lineup(self.players).selected_for_trial.tolist()
        for source in [self.published.iloc[:-1], self.published.assign(player_id=None),
                       pd.concat([self.published.iloc[:-1], self.published.iloc[[0]]])]:
            result = select_lineup(self.players, published_lineup=source)
            self.assertEqual(result.selected_for_trial.tolist(),expected)
            self.assertFalse(result.published_lineup_applied.any())

    def test_article_inline_markup_and_line_separator(self):
        parser=ArticleParagraphs()
        parser.feed('<article><p>Wild projected lineup</p><p>A -- B -- C</p>'
                    '<p>D – E</p><p><strong>Injured:</strong> F (upper body)</p></article>')
        rows=parse_lineups(parser.paragraphs, {'MIN':'Minnesota Wild'})
        self.assertEqual([r['player_name'] for r in rows],list('ABCDEF'))
        self.assertEqual(rows[-1]['projected_status'],'injured')

    def test_ambiguous_team_does_not_discard_opponent_lineup(self):
        rows = [dict(team='ANA', player_name='Beckett Sennecke', projected_status=status)
                for status in ['projected_skater', 'injured']]
        rows += [dict(team='ANA', player_name='Other Player', projected_status='projected_skater'),
                 dict(team='LAK', player_name='Other Player', projected_status='projected_skater')]
        valid, ambiguous = partition_ambiguous_teams(rows)
        self.assertEqual(ambiguous, {'ANA'})
        self.assertEqual(valid, [rows[-1]])

    def test_projected_goalie_rows_parse_first_listed_only(self):
        paragraphs=['Wild projected lineup']+[f'F{i} -- F{i+1} -- F{i+2}' for i in range(0,12,3)]
        paragraphs+=['D1 -- D2','D3 -- D4','Goalie One','Goalie Two','Status report']
        rows=parse_lineups(paragraphs, {'MIN':'Minnesota Wild'})
        goalies=[r for r in rows if r['role']=='G']
        self.assertEqual([(r['player_name'],r['projected_status']) for r in goalies],
                         [('Goalie One','projected_goalie'),('Goalie Two','listed_backup')])

    def test_empty_published_lineup_preserves_heuristic(self):
        empty=pd.DataFrame(columns=['player_id','role','projected_status'])
        result=select_lineup(self.players, published_lineup=empty)
        self.assertFalse(result.published_lineup_applied.any())
        self.assertEqual(int(result.selected_for_trial.sum()),18)

    def test_same_name_on_different_teams_is_not_ambiguous(self):
        rows = [dict(team=team, player_name='Same Name') for team in ['ANA', 'LAK']]
        self.assertEqual(partition_ambiguous_teams(rows), (rows, set()))


if __name__ == '__main__':
    unittest.main()


class CaptureHardeningTests(unittest.TestCase):
    """Dec 22 hardening: error classification, slug variants, salvage."""

    def _game(self):
        return {'id': 2026020001,
                'awayTeam': {'abbrev': 'STL', 'placeName': {'default': 'St. Louis'},
                             'commonName': {'default': 'Blues'}},
                'homeTeam': {'abbrev': 'FLA', 'placeName': {'default': 'Florida'},
                             'commonName': {'default': 'Panthers'}}}

    def _article(self, teams=('Blues', 'Panthers')):
        parts = ['<article>']
        for team in teams:
            parts.append(f'<p>{team} projected lineup</p>')
            parts += [f'<p>F{i} -- F{i+1} -- F{i+2}</p>' for i in range(0, 12, 3)]
            parts += ['<p>D1 -- D2</p>', '<p>D3 -- D4</p>',
                      '<p>Goalie One</p>', '<p>Goalie Two</p>']
        parts.append('<p>Status report</p></article>')
        return ''.join(parts).encode()

    def _roster(self):
        names = [f'F{i}' for i in range(12)] + ['D1', 'D2', 'D3', 'D4',
                                                'Goalie One', 'Goalie Two']
        players = [{'id': 100 + i,
                    'firstName': {'default': n.rsplit(' ', 1)[0] if ' ' in n else n},
                    'lastName': {'default': n.rsplit(' ', 1)[-1] if ' ' in n else ''}}
                   for i, n in enumerate(names)]
        import json as _json
        return _json.dumps({'forwards': players, 'defensemen': [],
                            'goalies': []}).encode()

    def test_classify_404_vs_parse_vs_http(self):
        from urllib.error import HTTPError, URLError
        from scripts.snapshot_nhl_lineups import classify_capture_error
        self.assertEqual(classify_capture_error(HTTPError('u', 404, 'x', {}, None)),
                         ('not_published_yet', 'HTTPError 404'))
        self.assertEqual(classify_capture_error(HTTPError('u', 503, 'x', {}, None)),
                         ('source_http_error', 'HTTPError 503'))
        self.assertEqual(classify_capture_error(ValueError('secret detail')),
                         ('parse_failed', 'ValueError'))
        self.assertEqual(classify_capture_error(URLError('secret'))[0],
                         'source_unavailable')

    def test_slug_variants_include_year_typo_and_nickname(self):
        from scripts.snapshot_nhl_lineups import article_candidate_urls
        urls = article_candidate_urls(
            {'STL': ('St. Louis', 'Blues'), 'FLA': ('Florida', 'Panthers')},
            '2026-12-21')
        self.assertIn('st-louis-blues-florida-panthers-game-preview-december-21-2026', urls[0])
        self.assertTrue(any('december-21-2025' in u for u in urls))
        self.assertTrue(any('/blues-panthers-game-preview-' in u for u in urls))

    def test_404_on_primary_falls_through_to_year_variant(self):
        from urllib.error import HTTPError
        from scripts.snapshot_nhl_lineups import acquire_game
        calls = []
        def fetch(url, filename):
            calls.append(url)
            if 'roster' in url:
                return self._roster(), {'retrieved_at_utc': 't'}
            if 'december-21-2026' in url:
                raise HTTPError(url, 404, 'not found', {}, None)
            return self._article(), {'retrieved_at_utc': 't'}
        rows, coverage, _ = acquire_game(self._game(), '2026-12-21', fetch,
                                         sleep=lambda s: None)
        self.assertTrue(rows)
        self.assertTrue(all(c['status'] == 'projected_lineup_available'
                            for c in coverage))
        self.assertIn('december-21-2025', coverage[0]['source_url'])

    def test_all_404_reports_not_published_yet_with_detail(self):
        from urllib.error import HTTPError
        from scripts.snapshot_nhl_lineups import acquire_game
        def fetch(url, filename):
            raise HTTPError(url, 404, 'not found', {}, None)
        rows, coverage, _ = acquire_game(self._game(), '2026-12-22', fetch,
                                         sleep=lambda s: None)
        self.assertEqual(rows, [])
        self.assertEqual({c['status'] for c in coverage}, {'not_published_yet'})
        self.assertEqual({c['detail'] for c in coverage}, {'HTTPError 404'})

    def _soft_not_found(self):
        # Sanitized shape of NHL.com's missing-article page, captured
        # 2026-12-27: HTTP 200 after redirect to /errors/not-found, no
        # <article> body and no projected-lineup headings. The DAL@MTL
        # and OTT@NYI previews published after that day's capture, so
        # both games were misreported parse_failed/ValueError.
        return (b'<html><head><title>Official Site of the National '
                b'Hockey League | NHL.com</title>'
                b'<link rel="canonical" '
                b'href="https://www.nhl.com/errors/not-found" /></head>'
                b'<body><p>Page not found</p></body></html>')

    def test_soft_404_on_primary_falls_through_to_variant(self):
        from scripts.snapshot_nhl_lineups import acquire_game
        def fetch(url, filename):
            if 'roster' in url:
                return self._roster(), {'retrieved_at_utc': 't'}
            if 'december-27-2026' in url:
                return self._soft_not_found(), {'retrieved_at_utc': 't'}
            return self._article(), {'retrieved_at_utc': 't'}
        rows, coverage, _ = acquire_game(self._game(), '2026-12-27', fetch,
                                         sleep=lambda s: None)
        self.assertTrue(rows)
        self.assertTrue(all(c['status'] == 'projected_lineup_available'
                            for c in coverage))
        self.assertIn('december-27-2025', coverage[0]['source_url'])

    def test_all_soft_404_reports_not_published_yet_not_parse_failed(self):
        from scripts.snapshot_nhl_lineups import acquire_game
        def fetch(url, filename):
            return self._soft_not_found(), {'retrieved_at_utc': 't'}
        rows, coverage, _ = acquire_game(self._game(), '2026-12-27', fetch,
                                         sleep=lambda s: None)
        self.assertEqual(rows, [])
        self.assertEqual({c['status'] for c in coverage},
                         {'not_published_yet'})
        self.assertEqual({c['detail'] for c in coverage},
                         {'soft 404: no lineup sections'})

    def test_lineup_heading_without_rows_stays_parse_failed(self):
        # A real article whose sections stop parsing is a parser break,
        # not an unpublished preview: keep the parse_failed alarm.
        from scripts.snapshot_nhl_lineups import acquire_game
        def fetch(url, filename):
            return (b'<article><p>Blues projected lineup</p>'
                    b'<p>To be announced</p></article>',
                    {'retrieved_at_utc': 't'})
        rows, coverage, _ = acquire_game(self._game(), '2026-12-27', fetch,
                                         sleep=lambda s: None)
        self.assertEqual(rows, [])
        self.assertEqual({c['status'] for c in coverage}, {'parse_failed'})
        self.assertEqual({c['detail'] for c in coverage}, {'ValueError'})

    def test_transient_error_retried_once(self):
        from urllib.error import HTTPError
        from scripts.snapshot_nhl_lineups import acquire_game
        attempts = {'n': 0}
        def fetch(url, filename):
            if 'roster' in url:
                return self._roster(), {'retrieved_at_utc': 't'}
            attempts['n'] += 1
            if attempts['n'] == 1:
                raise HTTPError(url, 503, 'busy', {}, None)
            return self._article(), {'retrieved_at_utc': 't'}
        rows, coverage, _ = acquire_game(self._game(), '2026-12-22', fetch,
                                         sleep=lambda s: None)
        self.assertTrue(rows)
        self.assertEqual(attempts['n'], 2)

    def test_missing_team_section_salvages_opponent(self):
        from scripts.snapshot_nhl_lineups import acquire_game
        def fetch(url, filename):
            if 'roster' in url:
                return self._roster(), {'retrieved_at_utc': 't'}
            return self._article(teams=('Blues',)), {'retrieved_at_utc': 't'}
        rows, coverage, _ = acquire_game(self._game(), '2026-12-22', fetch,
                                         sleep=lambda s: None)
        by_team = {c['team']: c['status'] for c in coverage}
        self.assertEqual(by_team['STL'], 'projected_lineup_available')
        self.assertEqual(by_team['FLA'], 'parse_failed')
        self.assertTrue(rows and all(r['team'] == 'STL' for r in rows))


class FallbackTests(unittest.TestCase):
    def setUp(self):
        from scripts.snapshot_nhl_lineups import apply_fallbacks
        self.apply = apply_fallbacks
        self.games = [dict(id=2026020001)]
        self.coverage = [dict(game_id=2026020001, team='MIN', status='not_published_yet', detail='HTTPError 404'),
                         dict(game_id=2026020001, team='COL', status='projected_lineup_available', detail=None)]
        self.payload = {'data': {'games': [dict(game_id='2026020001',
            away=dict(team='MIN', goalie=dict(name='Goalie A', player_id=111, status='expected')),
            home=dict(team='COL', goalie=dict(name='Goalie B', player_id=222, status='confirmed'))),
            dict(game_id='999', away=dict(team='XXX', goalie=dict(name='Nope', player_id=1, status='confirmed')),
                 home=dict(team='YYY', goalie=None))]}}

    def boxscore(self):
        def players(prefix, n):
            return [dict(playerId=1000 + i, name=dict(default=f'{prefix}{i}'), toi=f'{20 - i}:00') for i in range(n)]
        return dict(awayTeam=dict(abbrev='MIN'), homeTeam=dict(abbrev='COL'),
                    playerByGameStats=dict(awayTeam=dict(forwards=players('F', 14), defense=players('D', 8)),
                                           homeTeam=dict(forwards=[], defense=[])))

    def test_puckapi_fills_miss_preserves_status_and_skips_offslate(self):
        rows, coverage = self.apply([], [dict(c) for c in self.coverage], self.games,
                                    '2026-12-22', 't', puckapi_payload=self.payload)
        goalies = [r for r in rows if r['projected_status'] == 'projected_goalie']
        self.assertEqual({r['team'] for r in goalies}, {'MIN', 'COL'})
        self.assertEqual({r['source_status'] for r in goalies}, {'puckapi_expected', 'puckapi_confirmed'})
        self.assertTrue(all(r['source'] == 'puckapi_goalies' for r in goalies))
        self.assertEqual(coverage[0]['goalie_source'], 'puckapi_expected')

    def test_nhl_goalie_not_overridden_and_unresolved_quarantined(self):
        existing = [dict(game_id=2026020001, team='MIN', projected_status='projected_goalie', match_status='matched')]
        payload = {'games': [dict(game_id=2026020001,
            away=dict(team='MIN', goalie=dict(name='Other', player_id=999, status='confirmed')),
            home=dict(team='COL', goalie=dict(name='No Id', player_id=None, status='likely')))]}
        rows, _ = self.apply(existing, [dict(c) for c in self.coverage], self.games,
                             '2026-12-22', 't', puckapi_payload=payload)
        self.assertEqual(len([r for r in rows if r['team'] == 'MIN']), 1)
        col = [r for r in rows if r['team'] == 'COL'][0]
        self.assertEqual((col['match_status'], col['player_id']), ('unresolved', None))

    def test_carry_forward_labelled_stale_top_toi_only_for_misses(self):
        rows, coverage = self.apply([], [dict(c) for c in self.coverage], self.games,
                                    '2026-12-22', 't',
                                    carry_fetch=lambda team: (self.boxscore(), '2026-12-20'))
        carried = [r for r in rows if r['source'] == 'carry_forward_last_game']
        self.assertEqual(len(carried), 18)
        self.assertTrue(all(r['team'] == 'MIN' for r in carried))
        self.assertTrue(all(r['projected_status'] == 'carry_forward_skater' for r in carried))
        self.assertTrue(all(r['source_as_of_date'] == '2026-12-20' for r in carried))
        self.assertEqual(coverage[0]['lineup_source'], 'carry_forward_last_game')
        self.assertIsNone(coverage[1]['lineup_source'])

    def test_fallback_failures_degrade(self):
        def boom(team):
            raise RuntimeError('down')
        rows, coverage = self.apply([], [dict(c) for c in self.coverage], self.games,
                                    '2026-12-22', 't', puckapi_payload={'data': None},
                                    carry_fetch=boom)
        self.assertEqual(rows, [])
        self.assertEqual(coverage[0]['status'], 'not_published_yet')


class QuarantineSafeFailureTests(unittest.TestCase):
    """Dec 26: one bad team/failure must not discard the whole snapshot."""

    def test_abbreviated_duplicate_names_distinct_ids_kept(self):
        from scripts.snapshot_nhl_lineups import quarantine_duplicate_teams
        rows = [dict(game_id=1, team='VAN', player_name='E. Pettersson', player_id=10),
                dict(game_id=1, team='VAN', player_name='E. Pettersson', player_id=11),
                dict(game_id=1, team='UTA', player_name='Other', player_id=12)]
        kept, quarantined = quarantine_duplicate_teams(rows)
        self.assertEqual(quarantined, set())
        self.assertEqual(len(kept), 3)

    def test_true_duplicate_quarantines_only_that_team(self):
        from scripts.snapshot_nhl_lineups import quarantine_duplicate_teams
        rows = [dict(game_id=1, team='VAN', player_name='E. Pettersson', player_id=10),
                dict(game_id=1, team='VAN', player_name='Elias Pettersson', player_id=10),
                dict(game_id=1, team='UTA', player_name='Other', player_id=12)]
        kept, quarantined = quarantine_duplicate_teams(rows)
        self.assertEqual(quarantined, {(1, 'VAN')})
        self.assertEqual([r['team'] for r in kept], ['UTA'])

    def test_roster_missing_group_quarantines_team_not_game(self):
        import json as _json
        from scripts.snapshot_nhl_lineups import acquire_game
        hardening = CaptureHardeningTests()
        def fetch(url, filename):
            if 'roster/STL' in url:
                # Missing 'goalies' group: shape surprise.
                return _json.dumps({'forwards': [], 'defensemen': []}).encode(), {'retrieved_at_utc': 't'}
            if 'roster' in url:
                return hardening._roster(), {'retrieved_at_utc': 't'}
            return hardening._article(), {'retrieved_at_utc': 't'}
        rows, coverage, _ = acquire_game(hardening._game(), '2026-12-26', fetch,
                                         sleep=lambda s: None)
        by_team = {c['team']: c['status'] for c in coverage}
        self.assertEqual(by_team['STL'], 'roster_identity_unavailable')
        self.assertEqual(by_team['FLA'], 'projected_lineup_available')
        self.assertTrue(rows and all(r['team'] == 'FLA' for r in rows))

    def test_run_snapshot_partial_fallback_failure_writes_manifest_coverage(self):
        import json as _json, tempfile
        from pathlib import Path
        from urllib.error import HTTPError
        from scripts.snapshot_nhl_lineups import run_snapshot
        game = CaptureHardeningTests()._game()
        schedule = {'gameWeek': [{'date': '2026-12-26', 'games': [dict(game, gameType=2)]}]}
        club = {'games': [{'gameType': 2, 'gameDate': '2026-12-21',
                           'gameState': 'OFF', 'id': 2026020588}]}
        def skaters(prefix):
            return [dict(playerId=2000 + i, name=dict(default='E. Pettersson' if i < 2 else f'{prefix}{i}'),
                         toi=f'{20 - i}:00') for i in range(14)]
        boxscore = dict(awayTeam=dict(abbrev='STL'), homeTeam=dict(abbrev='FLA'),
                        playerByGameStats=dict(
                            awayTeam=dict(forwards=skaters('F'), defense=[]),
                            homeTeam=dict(forwards=[], defense=[])))
        def fetch(url, filename):
            if 'schedule/2026-12-26' in url:
                return _json.dumps(schedule).encode(), {'file': filename}
            if 'club-schedule-season/STL' in url:
                return _json.dumps(club).encode(), {'file': filename}
            if 'club-schedule-season/FLA' in url:
                raise RuntimeError('down')
            if 'boxscore' in url:
                return _json.dumps(boxscore).encode(), {'file': filename}
            raise HTTPError(url, 404, 'not found', {}, None)
        with tempfile.TemporaryDirectory() as tmp:
            raw, out = Path(tmp) / 'raw', Path(tmp) / 'out'
            frame = run_snapshot('2026-12-26', True, raw, out, fetch)
            self.assertTrue((out / 'manifest.json').is_file())
            self.assertTrue((out / 'coverage.csv').is_file())
            manifest = _json.loads((out / 'manifest.json').read_text())
            self.assertIsNone(manifest['capture_failure'])
            carried = frame[frame.source == 'carry_forward_last_game']
            self.assertEqual(set(carried.team), {'STL'})
            self.assertTrue((carried.source_status == 'stale_last_game_not_projected').all())
            # Both abbreviated-name Petterssons (distinct ids) survive.
            self.assertEqual(int((carried.player_name == 'E. Pettersson').sum()), 2)
            coverage = pd.read_csv(out / 'coverage.csv')
            self.assertEqual(set(coverage.team), {'STL', 'FLA'})

    def test_run_snapshot_failure_writes_safe_capture_failure(self):
        import json as _json, tempfile
        from pathlib import Path
        from scripts.snapshot_nhl_lineups import run_snapshot
        def fetch(url, filename):
            raise RuntimeError('secret-token-in-message')
        with tempfile.TemporaryDirectory() as tmp:
            raw, out = Path(tmp) / 'raw', Path(tmp) / 'out'
            frame = run_snapshot('2026-12-26', True, raw, out, fetch)
            self.assertTrue(frame.empty)
            manifest = _json.loads((out / 'manifest.json').read_text())
            self.assertEqual(manifest['capture_failure']['exception_class'], 'RuntimeError')
            self.assertIn('snapshot_nhl_lineups.py:', manifest['capture_failure']['location'])
            self.assertNotIn('secret-token', (out / 'manifest.json').read_text())
            self.assertTrue((out / 'coverage.csv').is_file())
            self.assertTrue((out / 'projected_lineups.csv').is_file())
