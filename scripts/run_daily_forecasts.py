#!/usr/bin/env python3
"""Refresh, issue and finalize a daily bundle; stop immediately on failed stages."""
import argparse
from datetime import date, timedelta
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def run(script, *arguments):
    subprocess.run([sys.executable, str(ROOT / 'scripts' / script), *map(str, arguments)],
                   cwd=ROOT, check=True)


def new_output(script, parent, pattern, *arguments):
    before = set(parent.glob(pattern))
    run(script, *arguments)
    created = set(parent.glob(pattern)) - before
    if len(created) != 1:
        raise RuntimeError(f'{script}: expected one new output, found {len(created)}')
    return created.pop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--date', required=True, type=date.fromisoformat)
    parser.add_argument('--template-forecast', required=True, type=Path)
    parser.add_argument('--report-team-id',type=int,help='Override configured team for the category report')
    parser.add_argument('--without-espn', action='store_true',
                        help='Issue public-only scenarios with unknown injuries and ownership')
    parser.add_argument('--boxscore-history', type=Path)
    parser.add_argument('--game-history', type=Path)
    parser.add_argument('--game-toi', type=Path)
    parser.add_argument('--moneypuck-snapshot', type=Path)
    parser.add_argument('--projected-lineups', type=Path,
                        help='Verified projected-lineup snapshot to apply to skater scenarios')
    parser.add_argument('--defense-pbp',type=Path)
    parser.add_argument('--moneypuck-shots',type=Path)
    parser.add_argument('--allow-context-lag',action='store_true')
    args = parser.parse_args()
    # Resolve repository-relative paths consistently even when invoked elsewhere.
    import os
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    from src.fantasy.model_policy import validate_current_model_policy
    validate_current_model_policy(args.date.isoformat())
    template_manifest = args.template_forecast / 'manifest.json'
    if not template_manifest.is_file():
        parser.error('Template missing: restore prior data or run build_per_game_forecast.py after NHL season acquisition')
    historical_goalies = []
    if json.loads(template_manifest.read_text()).get('historical_goalie_files'):
        historical_goalies = ['--historical-goalie-root', args.template_forecast]
    if not args.without_espn:
        # Validate private configuration before potentially expensive acquisition.
        sys.path.insert(0, str(ROOT))
        from src.fantasy.espn_client import ESPNConfig
        ESPNConfig.from_env()
        identity = new_output('acquire_nhl_roster_identity.py', Path('data/processed/nhl'),
                              'roster_identity_*', '--date', args.date)
        espn = new_output('refresh_espn_snapshot.py', Path('data/raw/espn/snapshots'), 'espn_*',
                          '--nhl-identity-source', identity / 'identity.csv')
        benchmark = Path('data/processed/espn') / espn.name / 'projection_benchmark.csv'
        run('export_espn_projection_benchmark.py', '--espn-snapshot', espn, '--out', benchmark)
    else:
        benchmark = None
    boxes = args.boxscore_history or new_output('acquire_current_game_history.py',
        Path('data/raw/nhl/snapshots'), 'current_game_history_*', '--through', args.date - timedelta(days=1))
    games = args.game_history or new_output('complete_fantasy_game_stats.py',
        Path('data/processed/forecasts'), 'fantasy_game_details_*', '--boxscore-snapshots', boxes)
    toi = args.game_toi
    if toi is None:
        toi = new_output('acquire_game_toi.py', Path('data/processed/nhl'), 'game_toi_*',
                         '--before', args.date, '--boxscore-snapshot', boxes) / 'player_game_toi.csv'
    mp = args.moneypuck_snapshot or new_output('acquire_moneypuck_team_games.py',
        Path('data/raw/moneypuck/snapshots'), 'team_games_*')
    pbp=args.defense_pbp or new_output('acquire_defense_play_by_play.py',
        Path('data/processed/forecasts'),'defense_pbp_*','--boxscores',boxes)
    shots=args.moneypuck_shots or new_output('acquire_moneypuck_shots.py',
        Path('data/processed/forecasts'),'moneypuck_shots_*','--boxscores',boxes)
    extra = ['--without-espn'] if args.without_espn else ['--espn-benchmark', benchmark]
    if args.projected_lineups:
        extra += ['--projected-lineups', args.projected_lineups]
    bundle = new_output('build_daily_forecasts.py', Path('data/processed/forecasts'), f'daily_{args.date}_*',
        '--date', args.date, '--template-forecast', args.template_forecast,
        '--game-history', games, '--boxscore-history', boxes,
        '--moneypuck-snapshot', mp, '--game-toi', toi,
        '--defense-pbp',pbp,'--moneypuck-shots',shots,*extra)
    goalies = new_output('build_goalie_game_forecasts.py', bundle / 'inputs', f'goalies_{args.date}_*',
        '--simulation', bundle, '--injury-context', bundle / 'inputs/pregame_injury_context.csv',
        '--game-history', games, '--boxscore-history', boxes, '--output-root', bundle / 'inputs',
        *historical_goalies)
    flags=['--allow-context-lag'] if args.allow_context_lag else []
    run('finalize_daily_bundle.py', '--bundle', bundle, '--goalies', goalies,*flags)
    run('validate_daily_bundle.py', '--bundle', bundle)
    sys.path.insert(0, str(ROOT))
    from src.fantasy.history import archive_snapshot
    archive_snapshot(bundle, Path('data/processed/prediction_history'), 'predictions')
    team_config=ROOT/'config/team_goal_model_active.json'
    if team_config.exists():
        active=json.loads(team_config.read_text())
        team_args=['--date',args.date,'--model-release',active['model_release'],
            '--moneypuck',mp,'--boxscores',boxes,
            '--out',ROOT/'outputs/per_game_forecast'/('team_context_'+bundle.name)]
        if active.get('probability_calibration_release'):
            team_args+=['--probability-calibration-release',active['probability_calibration_release']]
        run('issue_team_context_forecasts.py',*team_args)
    outlook_args=['--bundle',bundle,'--out',bundle/'nhl_outlook']
    model_review=ROOT/'docs/history/november_model_review_2026-11-20'
    review_summary=model_review/'summary.json'
    if review_summary.exists():
        review=json.loads(review_summary.read_text())
        if review.get('through','9999-12-31') < args.date.isoformat():
            outlook_args += ['--model-review',model_review]
    run('build_nhl_outlook.py',*outlook_args)
    report_config=ROOT/'config/fantasy_report.json'
    report_team=args.report_team_id
    if report_team is None and report_config.exists():
        report_team=json.loads(report_config.read_text()).get('team_id')
    if report_team is not None and not args.without_espn:
        rules=new_output('acquire_fantasy_rules.py',Path('data/raw/espn/snapshots'),'rules_*')
        future=new_output('acquire_future_roster.py',Path('data/raw/espn/snapshots'),'future_roster_*')
        report_out=Path('reports/today')/f'{args.date}_team_{report_team}_{bundle.name}'
        run('build_today_report.py','--bundle',bundle,'--rules',rules,'--future-roster',future,
            '--team-id',report_team,'--out',report_out)
    print('Completed daily bundle:', bundle)
    print('Availability:', json.loads((bundle / 'manifest.json').read_text())['availability_status'])


if __name__ == '__main__':
    main()
