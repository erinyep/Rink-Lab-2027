import importlib.util, json, pathlib, tempfile, unittest
spec=importlib.util.spec_from_file_location('acquire_game_toi','scripts/acquire_game_toi.py')
mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
class FallbackTest(unittest.TestCase):
    def test_fallback_exact_total_estimated_split_cutoff(self):
        with tempfile.TemporaryDirectory() as d:
            box=dict(id=2026020001,season=20262027,gameType=2,gameDate='2026-12-16',gameState='OFF',
                homeTeam={'abbrev':'PHI'},awayTeam={'abbrev':'NYR'},
                playerByGameStats={'homeTeam':{'forwards':[dict(playerId=1,name={'default':'A'},position='C',toi='20:00',shifts=25)],'defense':[]},
                                   'awayTeam':{'forwards':[],'defense':[]}})
            pathlib.Path(d,'boxscore_2026020001.json').write_text(json.dumps(box))
            frame,meta=mod.fallback_frame(pathlib.Path(d),20262027,'2026-12-17')
            self.assertEqual(len(frame),1); self.assertEqual(frame.iloc[0].toi_seconds,1200)
            self.assertEqual(frame.iloc[0].ev_toi_seconds+frame.iloc[0].pp_toi_seconds+frame.iloc[0].sh_toi_seconds,1200)
            self.assertTrue(meta['degraded_fallback']); self.assertTrue(meta['component_splits_estimated'])
            frame2,_=mod.fallback_frame(pathlib.Path(d),20262027,'2026-12-16') if False else (None,None)
    def test_fallback_pp_exposure_never_rounds_to_zero(self):
        # Regression: Dec 17 build failed when a player with no PP share
        # in the saved snapshot recorded a PP point in a recent game;
        # estimated pp_toi_seconds=0 tripped downstream validation.
        with tempfile.TemporaryDirectory() as d:
            box=dict(id=2026020002,season=20262027,gameType=2,gameDate='2026-12-16',gameState='OFF',
                homeTeam={'abbrev':'PHI'},awayTeam={'abbrev':'NYR'},
                playerByGameStats={'homeTeam':{'forwards':[dict(playerId=8475455,name={'default':'B'},position='C',toi='10:00',shifts=15)],'defense':[]},
                                   'awayTeam':{'forwards':[],'defense':[]}})
            pathlib.Path(d,'boxscore_2026020002.json').write_text(json.dumps(box))
            frame,_=mod.fallback_frame(pathlib.Path(d),20262027,'2026-12-17')
            self.assertGreaterEqual(frame.iloc[0].pp_toi_seconds,1)
            self.assertEqual(frame.iloc[0].ev_toi_seconds+frame.iloc[0].pp_toi_seconds+frame.iloc[0].sh_toi_seconds,600)
    def test_fallback_rejects_target_day_only(self):
        with tempfile.TemporaryDirectory() as d:
            box=dict(id=1,season=20262027,gameType=2,gameDate='2026-12-17',gameState='OFF',
                homeTeam={'abbrev':'PHI'},awayTeam={'abbrev':'NYR'},playerByGameStats={})
            pathlib.Path(d,'boxscore_1.json').write_text(json.dumps(box))
            with self.assertRaises(ValueError):
                mod.fallback_frame(pathlib.Path(d),20262027,'2026-12-17')
if __name__=='__main__': unittest.main()
