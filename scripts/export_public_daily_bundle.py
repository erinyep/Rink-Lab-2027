#!/usr/bin/env python3
"""Export hash-verified daily projections without private fantasy ownership."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.validate_daily_bundle import validate
from src.fantasy.sog_bias_shadow import add_sog_bias_shadow, validate_shadow_config


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', required=True, type=Path)
    parser.add_argument('--out-root', type=Path, default=Path('outputs/per_game_forecast/frozen'))
    args = parser.parse_args()
    bundle = args.bundle
    validation = validate(bundle)
    source = json.loads((bundle / 'manifest.json').read_text())
    if not source.get('finalized_at_utc') or not source.get('release_validation'):
        raise ValueError('Only finalized and release-validated bundles can be exported')
    release = source['release_validation']

    stamp = bundle.name.rsplit('_', 1)[-1]
    out = args.out_root / f"daily_{source['date']}_{stamp}"
    out.mkdir(parents=True, exist_ok=False)
    # Use the issue-time config snapshot so later policy updates cannot rewrite
    # what a historical frozen release says was selected.
    current_config = json.loads((ROOT / 'config/daily_forecast_trial.json').read_text())
    model_config = source.get('config') or current_config
    # SOG bias shadow: derived only when the issue-time config registered
    # it, from that snapshot's factor. Legacy bundles get no column and
    # are never backfilled; selected means are untouched either way.
    shadow_config = model_config.get('sog_bias_shadow')
    if shadow_config is not None:
        validate_shadow_config(shadow_config)
    private_fields = {'fantasy_team_name', 'fantasy_team_id', 'espn_player_id'}
    source_files = {}
    rows = {}
    for name in ['player_projections.csv', 'team_projections.csv', 'goalie_projections.csv', 'game_team_coverage.csv']:
        frame = pd.read_csv(bundle / name)
        source_files[name] = sha(bundle / name)
        frame = frame.drop(columns=[c for c in private_fields if c in frame], errors='ignore')
        if name == 'player_projections.csv' and shadow_config is not None:
            frame = add_sog_bias_shadow(frame, shadow_config)
        frame.to_csv(out / name, index=False)
        rows[name] = len(frame)
    primary_sog_model = model_config.get('primary_sog_model', current_config.get('primary_sog_model', 'default'))
    primary_toi_model = (model_config.get('primary_toi_model', 'default')
                         if source['date'] >= model_config.get('primary_toi_effective_from', '9999-12-31')
                         else 'default')
    if primary_sog_model not in source['config']['models'] or primary_toi_model not in source['config']['models']:
        raise ValueError('Selected public model is absent from the frozen issue')
    raw_schedule = Path(source['raw_context']) / 'schedule.json'
    schedule = json.loads(raw_schedule.read_text())
    games = [g for day in schedule['gameWeek'] if day['date'] == source['date']
             for g in day['games'] if g['season'] == 20262027 and g['gameType'] == 2]
    late_ids = set()
    for filename in ['player_projections.csv', 'team_projections.csv', 'goalie_projections.csv']:
        late_ids.update(pd.read_csv(bundle / filename).loc[
            lambda f: f.issue_timing.eq('late_not_pregame'), 'game_id'].unique())
    late_games = [dict(game_id=g['id'], away=g['awayTeam']['abbrev'], home=g['homeTeam']['abbrev'])
                  for g in games if g['id'] in late_ids]
    late_matchups = ', '.join(f"{g['away']} at {g['home']}" for g in late_games) or 'none'
    mp = json.loads((Path(source['moneypuck_snapshot']) / 'metadata.json').read_text())
    boxscores = json.loads((Path(source['boxscore_history']) / 'metadata.json').read_text())
    season_dates = mp.get('latest_game_date_by_season', {})
    mp_last = season_dates.get('2026') or season_dates.get(2026)
    if not mp_last and mp.get('season_start_year') == 2026:
        mp_last = max(mp.get('latest_game_by_team', {}).values(), default=None)
    if mp_last:
        mp_last = str(mp_last)
        mp_last = f'{mp_last[:4]}-{mp_last[4:6]}-{mp_last[6:8]}'
    availability = ('ESPN injury and fantasy ownership data are unavailable in this public-data release.'
                    if source.get('availability_status') == 'disabled_public_data_only'
                    else 'Availability comes from a timestamped ESPN snapshot and does not confirm participation.')
    if source.get('projected_lineup_source'):
        availability += ' Complete matched NHL.com projected skater lineups inform lineup selection; projected status does not confirm participation.'
    context_note = ('A lag in MoneyPuck coverage was explicitly accepted in release validation.'
                    if source['release_validation']['context_lag_explicitly_accepted']
                    else 'MoneyPuck coverage passed the release freshness checks.')
    shadow_note = (
        f" `{shadow_config['field']}` is a shadow-only SOG bias challenger "
        f"(selected calibrated shots x{shadow_config['factor']}) on "
        "calibrated-model rows, scored prospectively against a paired "
        f"{shadow_config['gate_paired_games']}-game gate; it is not "
        "selected, not used for fantasy, and not in team totals."
        if shadow_config is not None else '')
    guide = f"""# Frozen daily projections — {source['date']}

Issued {source['created_at_utc']}. Official statistical history ends {source['statistical_history_last_game_date']} ({boxscores['final_games']} completed games). The slate contains {release['pregame_games']} pregame game forecasts and {release['late_games']} late-issued game scenario(s).

Start with `player_projections.csv`, `team_projections.csv`, and `goalie_projections.csv`. Player means are conditional on playing; assumed lineups and goalie start shares are not confirmed. Selected all-player models: `{primary_sog_model}` for shots and `{primary_toi_model}` for conditional ATOI. Fantasy category selection is separately recorded in its policy; alternative rows are preserved for comparison.{shadow_note}

Late-issued scenario(s), excluded from prospective scoring: {late_matchups}.

{availability} MoneyPuck team-game data covered through {mp_last}. {context_note} This export omits fantasy team names and ESPN player IDs.
"""
    (out / 'README.md').write_text(guide)
    manifest = dict(
        date=source['date'],
        released_at_utc=source['finalized_at_utc'],
        statistical_history_last_game_date=source['statistical_history_last_game_date'],
        games=validation['games'],
        pregame_games=release['pregame_games'],
        late_games=late_games,
        models=source['config']['models'],
        primary_sog_model=primary_sog_model,
        primary_sog_effective_from=model_config.get(
            'primary_sog_effective_from',
            current_config.get('primary_sog_effective_from')),
        primary_toi_model=primary_toi_model,
        primary_toi_effective_from=model_config.get(
            'primary_toi_effective_from',
            current_config.get('primary_toi_effective_from')),
        sog_bias_shadow=(shadow_config if shadow_config is not None
                         else {'status': 'not_in_issue_config'}),
        availability=source.get('availability_status'),
        injuries_as_of_utc=source.get('injuries_as_of_utc'),
        moneypuck_latest_game_date=mp_last,
        moneypuck_retrieved_at_utc=mp.get('retrieved_at_utc'),
        moneypuck_context_lag_explicitly_accepted=source['release_validation']['context_lag_explicitly_accepted'],
        source_bundle_manifest_sha256=sha(bundle / 'manifest.json'),
        source_files_sha256=source_files,
        privacy_note='Public projection files omit fantasy-team names and ESPN player IDs. Raw snapshots, credentials and league ownership remain local.',
        rows=rows,
        files={p.name: sha(p) for p in out.iterdir() if p.is_file() and p.name != 'manifest.json'},
    )
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print('Public frozen release:', out)
    print('Games:', validation['games'], 'Pregame:', release['pregame_games'], 'Late:', release['late_games'])
    print('Player rows:', rows['player_projections.csv'], 'Team rows:', rows['team_projections.csv'],
          'Goalie rows:', rows['goalie_projections.csv'])


if __name__ == '__main__':
    main()
