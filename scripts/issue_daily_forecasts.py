#!/usr/bin/env python3
"""Refresh, build skaters/goalies, and validate one complete pregame release.

Requires network access and local ESPN credentials. --prepared-inputs accepts a
JSON of paths from already refreshed sources for reproducible build-only runs.
No outcomes or fitted parameters are changed; no external publication occurs.
"""
import argparse
from datetime import date, timedelta
import json
from pathlib import Path
import re
import subprocess
import sys


def run(script, args, marker=None):
    result=subprocess.run([sys.executable,str(Path('scripts')/script),*map(str,args)],
        text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    if result.returncode:
        last = next((line.strip() for line in reversed(result.stdout.splitlines()) if line.strip()), '')
        match = re.match(r'([A-Za-z_][A-Za-z0-9]*(?:Error|Exception))(?::|\b)', last)
        kind = match.group(1) if match else 'UnknownError'
        print(f'Forecast subprocess failed: {script} (exit code {result.returncode}; {kind})',
              file=sys.stderr, flush=True)
        raise subprocess.CalledProcessError(result.returncode, result.args, output=result.stdout)
    print(result.stdout,end='',flush=True)
    if marker:
        paths=[line.split(marker,1)[1].strip() for line in result.stdout.splitlines() if line.startswith(marker)]
        if len(paths)!=1 or not Path(paths[0]).is_dir(): raise ValueError('Invalid acquisition path')
        return paths[0]
    return result.stdout


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--date',type=date.fromisoformat,required=True)
    ap.add_argument('--template-forecast',type=Path,required=True)
    ap.add_argument('--prepared-inputs',type=Path)
    ap.add_argument('--allow-context-lag',action='store_true')
    ap.add_argument('--projected-lineups',type=Path,
                    help='Verified projected-lineup snapshot to apply to skater/goalie scenarios')
    ap.add_argument('--skip-team-context',action='store_true',
                    help='Skip the supplemental direct-team model release')
    a=ap.parse_args(); target=str(a.date)
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    from src.fantasy.model_policy import validate_current_model_policy
    validate_current_model_policy(target)
    if not (a.template_forecast/'manifest.json').is_file():
        ap.error('Template missing; select an existing validated per_game forecast before acquisition')
    team_model_config=Path('config/team_goal_model_active.json')
    team_model=json.loads(team_model_config.read_text()) if team_model_config.exists() else None
    if team_model and not a.skip_team_context:
        release=Path(team_model['model_release'])
        if not (release/'fitted_model.json').is_file():
            ap.error('Active team-model release missing before acquisition')
        if json.loads((release/'fitted_model.json').read_text())['training_through']>=target:
            ap.error('Active team model contains target-date outcomes; use an earlier model vintage')
    if a.prepared_inputs:
        inputs=json.loads(a.prepared_inputs.read_text())
    else:
        boxes=run('acquire_current_game_history.py',['--through',str(a.date-timedelta(days=1))],'Current history snapshot:')
        actuals=run('complete_fantasy_game_stats.py',['--boxscore-snapshots',boxes],'Fantasy game output:')
        toi=json.loads(run('acquire_game_toi.py',['--before',target,'--boxscore-snapshot',boxes]))['output']
        identity=run('acquire_nhl_roster_identity.py',['--date',target],'NHL identity snapshot:')
        espn=run('refresh_espn_snapshot.py',[
            '--nhl-identity-source',str(Path(identity)/'identity.csv')], 'Raw snapshot:')
        # Each projection export is immutable and paired with this crosswalk.
        benchmark=Path(actuals)/'espn_benchmark.csv'
        run('export_espn_projection_benchmark.py',['--espn-snapshot',espn,'--out',benchmark])
        mp=run('refresh_moneypuck.py',[],'MoneyPuck snapshot:')
        pbp=run('acquire_defense_play_by_play.py',['--boxscores',boxes],'Defense PBP output:')
        shots=run('acquire_moneypuck_shots.py',['--boxscores',boxes],'MoneyPuck shots output:')
        inputs=dict(boxscore_history=boxes,game_history=actuals,game_toi=toi,espn_benchmark=str(benchmark),
            moneypuck_snapshot=mp,defense_pbp=pbp,moneypuck_shots=shots)
    args=['--date',target,'--template-forecast',a.template_forecast]
    for key in ['game_history','boxscore_history','game_toi','espn_benchmark','moneypuck_snapshot','defense_pbp']:
        args += ['--'+key.replace('_','-'),inputs[key]]
    if inputs.get('moneypuck_shots'): args += ['--moneypuck-shots',inputs['moneypuck_shots']]
    if a.projected_lineups: args += ['--projected-lineups',a.projected_lineups]
    bundle=run('build_daily_forecasts.py',args,'Daily bundle:')
    goalie=run('build_goalie_game_forecasts.py',['--simulation',bundle,
        '--injury-context',str(Path(bundle)/'inputs/pregame_injury_context.csv'),
        '--game-history',inputs['game_history'],'--boxscore-history',inputs['boxscore_history'],
        '--historical-goalie-root',str(a.template_forecast),
        '--output-root',str(Path(bundle)/'inputs')],'Goalie output:')
    flags=['--allow-context-lag'] if a.allow_context_lag else []
    run('finalize_daily_bundle.py',['--bundle',bundle,'--goalies',goalie,*flags])
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    from src.fantasy.history import archive_snapshot
    archive_snapshot(bundle,Path('data/processed/prediction_history'),'predictions')
    if team_model and not a.skip_team_context:
        team_args=['--date',target,'--model-release',team_model['model_release'],
            '--moneypuck',inputs['moneypuck_snapshot'],'--boxscores',inputs['boxscore_history'],
            '--out',str(Path('outputs/per_game_forecast')/('team_context_'+Path(bundle).name))]
        if team_model.get('probability_calibration_release'):
            team_args+=['--probability-calibration-release',team_model['probability_calibration_release']]
        run('issue_team_context_forecasts.py',team_args)
    print('Issued bundle:',bundle)


if __name__=='__main__': main()
