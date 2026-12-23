#!/usr/bin/env python3
"""Issue the fitted team goal/win model, retaining the simple baseline alongside it."""
import argparse
from datetime import datetime,timezone,timedelta
import json
from pathlib import Path
import ssl
import sys
from urllib.request import Request,urlopen
import numpy as np
import pandas as pd
import truststore
from scipy.stats import poisson
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.fantasy.team_goal_model import load_history,build_features,predict_goals
from src.fantasy.walk_forward import walk_forward_refit
from src.fantasy.team_probability import scoring_win_probability
from src.fantasy.probability_calibration import calibrated_probability
from src.fantasy.history import archive_snapshot
from scripts.evaluate_daily_forecasts import verify_manifest_files,digest
from scripts.publish_results_update import page
from src.fantasy.model_policy import validate_current_model_policy


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--date',required=True)
    for key in ['model-release','moneypuck','boxscores','out']:ap.add_argument('--'+key,type=Path,required=True)
    ap.add_argument('--schedule-snapshot',type=Path)
    ap.add_argument('--probability-calibration-release',type=Path,
        help='Save experimental calibrated probabilities separately from selected raw probabilities')
    a=ap.parse_args()
    validate_current_model_policy(a.date)
    if a.out.exists():raise ValueError('Preserve previous issuances')
    mm=verify_manifest_files(a.model_release,[]);model=json.loads((a.model_release/'fitted_model.json').read_text())
    if model['training_through']>=a.date:raise ValueError('Fitted model contains target-date outcomes')
    if model['code_sha256']!=digest(Path('src/fantasy/team_goal_model.py')):raise ValueError('Model implementation changed since training')
    cutoff=str(pd.Timestamp(a.date).date()-timedelta(days=1))
    history,audit,_=load_history(a.moneypuck,a.boxscores,cutoff)
    now=datetime.now(timezone.utc)
    raw=a.schedule_snapshot or Path('data/raw/nhl/snapshots')/('team_model_schedule_'+now.strftime('%Y%m%dT%H%M%S%fZ'))
    if not a.schedule_snapshot:
        raw.mkdir(parents=True)
        url='https://api-web.nhle.com/v1/schedule/'+a.date
        with urlopen(Request(url,headers={'User-Agent':'Rink-Lab/0.1 research'}),context=truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT),timeout=60) as r:
            (raw/'schedule.json').write_bytes(r.read())
        (raw/'metadata.json').write_text(json.dumps(dict(url=url,retrieved_at_utc=datetime.now(timezone.utc).isoformat(),sha256=digest(raw/'schedule.json')),indent=2)+'\n')
    sm=json.loads((raw/'metadata.json').read_text())
    if digest(raw/'schedule.json')!=sm['sha256']:raise ValueError('Changed schedule source')
    scheduled=[g for d in json.loads((raw/'schedule.json').read_text())['gameWeek'] if d['date']==a.date for g in d['games'] if g['season']==20262027 and g['gameType']==2]
    if not scheduled or len({g['id'] for g in scheduled})!=len(scheduled):raise ValueError('Missing/duplicate scheduled games')
    excluded=[];games=[]
    for g in scheduled:
        start=pd.Timestamp(g['startTimeUTC'])
        if g['gameState'] not in {'FUT','PRE'} or start<=pd.Timestamp(now)+pd.Timedelta(minutes=10):
            excluded.append(dict(game_id=g['id'],away=g['awayTeam']['abbrev'],home=g['homeTeam']['abbrev'],
                start_time_utc=g['startTimeUTC'],game_state=g['gameState'],reason='started_or_within_10_minute_lead'))
        else:games.append(g)
    if not games:raise ValueError('No games remain with the required pregame lead')
    fixtures=[]
    for g in games:
        if pd.Timestamp(g['startTimeUTC'])<=pd.Timestamp(now)+pd.Timedelta(minutes=10):raise ValueError('Insufficient pregame lead')
        for side,opp in [('homeTeam','awayTeam'),('awayTeam','homeTeam')]:
            fixtures.append(dict(game_id=g['id'],date=a.date,season=2026,team=g[side]['abbrev'],opponent=g[opp]['abbrev'],is_home=int(side=='homeTeam')))
    features=build_features(history,pd.DataFrame(fixtures),model['config']['recent_games'],model['config']['prior_games'])
    means=features.baseline.to_numpy() if model['model'] is None else predict_goals(features,model['model'])
    # Walk-forward challenger: same frozen specification, coefficients refit
    # on expanding history through yesterday. Degraded-safe: failure leaves
    # selected issuance untouched and is labelled in the CSV/manifest.
    wf_means=None;wf_status='unavailable';wf_through=None
    try:
        wf_model=walk_forward_refit(history,model['config'],model['selected_model'],cutoff)
        wf_means=predict_goals(features,wf_model);wf_status='challenger_only';wf_through=cutoff
    except Exception as exc:
        wf_status='unavailable:'+type(exc).__name__
    features['expected_goals_walkforward']=wf_means if wf_means is not None else np.nan
    features['expected_goals']=means;features['poisson_p10']=poisson.ppf(.1,means).astype(int);features['poisson_p90']=poisson.ppf(.9,means).astype(int)
    rows=[]
    for g in games:
        f=features[features.game_id.eq(g['id'])].set_index('team');h=g['homeTeam']['abbrev'];away=g['awayTeam']['abbrev']
        prob=scoring_win_probability(f.loc[h,'expected_goals'],f.loc[away,'expected_goals'])
        wf_prob=(scoring_win_probability(f.loc[h,'expected_goals_walkforward'],f.loc[away,'expected_goals_walkforward'])
                 if wf_means is not None else np.nan)
        base=scoring_win_probability(f.loc[h,'baseline'],f.loc[away,'baseline'])
        rows.append(dict(game_id=g['id'],date=a.date,start_time_utc=g['startTimeUTC'],home=h,away=away,
            home_goal_mean=f.loc[h,'expected_goals'],away_goal_mean=f.loc[away,'expected_goals'],home_win_probability=prob,away_win_probability=1-prob,
            baseline_home_goals=f.loc[h,'baseline'],baseline_away_goals=f.loc[away,'baseline'],baseline_home_win_probability=base,
            probability_change_vs_baseline=prob-base,issued_at_utc=now.isoformat(),model=model['version'],specification=model['selected_model'],
            training_through=model['training_through'],status='updated_team_model_pending_prospective_validation',actual_home_win=None,
            walkforward_home_goals=f.loc[h,'expected_goals_walkforward'],walkforward_away_goals=f.loc[away,'expected_goals_walkforward'],
            walkforward_home_win_probability=wf_prob,walkforward_away_win_probability=1-wf_prob if wf_means is not None else np.nan,
            walkforward_status=wf_status,walkforward_training_through=wf_through))
    predictions=pd.DataFrame(rows)
    calibration=None
    if a.probability_calibration_release:
        verify_manifest_files(a.probability_calibration_release,[])
        calibration=json.loads((a.probability_calibration_release/'probability_calibration.json').read_text())
        if calibration['raw_model_release_sha256']!=digest(a.model_release/'manifest.json'):
            raise ValueError('Probability calibrator belongs to a different team model')
        predictions['calibrated_home_win_probability']=calibrated_probability(predictions.home_win_probability,calibration,a.date)
        predictions['calibrated_away_win_probability']=1-predictions.calibrated_home_win_probability
        predictions['probability_calibration_status']=calibration['status']
        predictions['probability_calibration_training_through']=calibration['training_through']
    a.out.mkdir(parents=True)
    predictions.to_csv(a.out/'team_win_probabilities.csv',index=False)
    # Freeze a parallel, unselected volatility forecast alongside this issue.
    # Missing/inconsistent archive or context evidence must never block the
    # selected direct-team release. Do not generate shadow rows after puck drop.
    volatility_status='unavailable'
    try:
        from src.fantasy.surprise_review import pregame_shadow
        shadow=pregame_shadow(a.out/'team_win_probabilities.csv',Path('docs/history'))
        if any(pd.Timestamp(g['startTimeUTC'])<=pd.Timestamp(datetime.now(timezone.utc))
               for g in games):
            # A delayed diagnostic is not prospective; omit any started rows.
            still_pregame={str(g['id']) for g in games if pd.Timestamp(g['startTimeUTC'])>pd.Timestamp(datetime.now(timezone.utc))}
            shadow['games']=[row for row in shadow['games'] if row['game_id'] in still_pregame]
        shadow['shadow_generated_at_utc']=datetime.now(timezone.utc).isoformat()
        (a.out/'volatility_shadow.json').write_text(json.dumps(shadow,indent=2,allow_nan=False)+'\n')
        volatility_status='shadow_only'
    except Exception as exc:
        volatility_status='unavailable:'+type(exc).__name__
    features.to_csv(a.out/'team_goal_forecasts.csv',index=False)
    audit.to_csv(a.out/'input_reconciliation.csv',index=False)
    view=predictions[['away','home','away_goal_mean','home_goal_mean','home_win_probability','baseline_home_win_probability','probability_change_vs_baseline']].copy()
    for c in ['home_win_probability','baseline_home_win_probability','probability_change_vs_baseline']:view[c]=100*view[c]
    view=view.rename(columns={'home_win_probability':'home_win_percent','baseline_home_win_probability':'baseline_home_win_percent','probability_change_vs_baseline':'change_percentage_points'})
    body=f'<p>{len(games)} of {len(scheduled)} scheduled games issued with at least ten minutes before puck drop. Fitted through {model["training_through"]}; uses official history through yesterday where available. Team offense, opposing defense, home ice, rest and lagged xG now affect goal means.</p><main>'+view.round(3).to_html(index=False)+'</main>'
    if excluded:
        body+='<p>Excluded from prospective forecasts: '+', '.join(f"{g['away']} at {g['home']} ({g['reason']})" for g in excluded)+'.</p>'
    body+='<p>Win probabilities are derived from the goal model, not a second independently fitted model. Positive change means higher home-win probability than the simple goal-history baseline. Lineups and starters are not confirmed inputs; p10–p90 goal ranges remain uncalibrated.</p><p><a href="team_win_probabilities.csv">Probability CSV</a> · <a href="../surprise/">Game surprise review</a> · <a href="team_goal_forecasts.csv">Goals and feature inputs CSV</a> · <a href="../history/'+a.model_release.name+'/README.md">Training and validation results</a></p>'
    (a.out/'index.html').write_text(page('Updated team model — '+a.date,body))
    excluded_label=', '.join(f"{g['away']} at {g['home']}" for g in excluded) or 'none'
    (a.out/'README.md').write_text(f'''# Updated team model — {a.date}

[Interactive forecasts](index.html) · [Goal and win forecasts](team_win_probabilities.csv) · [Lagged model inputs](team_goal_forecasts.csv).

{len(games)} of {len(scheduled)} scheduled games were issued before puck drop. Model `{model['selected_model']}` fit through {model['training_through']}.
Learned home ice, rest/back-to-back, own scoring and opposing goals allowed, plus lagged xG where applicable.
The simple baseline is preserved alongside every updated prediction. Player/fantasy conditional means are unchanged;
these are direct team forecasts, not a redistribution of player goals. No confirmed-goalie or injury effect is claimed.
Winner probabilities use independent Poisson scoring and equal tie splitting; intervals are not calibrated.
Model choice used the prior full season. Coefficients remain frozen through {model['training_through']};
today's lagged feature inputs include official history through {cutoff}, without refitting coefficients.
Future performance must be scored against this frozen release. Credit MoneyPuck.com for lagged xG data; absent or
disagreeing xG rows remain excluded from rate updates, with official goals and schedule retained. The MoneyPuck
input vintage is documented in the manifest and reconciliation table. Games already started or within ten minutes
of puck drop were excluded from this prospective issue: {excluded_label}.

Probability calibration challenger: {'saved separately in the probability CSV; raw probabilities remain selected' if calibration else 'not supplied'}.
''')
    (a.out/'manifest.json').write_text(json.dumps(dict(created_at_utc=now.isoformat(),date=a.date,method=model['version'],
        scheduled_games=len(scheduled),excluded_games=excluded,
        model_release=str(a.model_release),model_release_sha256=digest(a.model_release/'manifest.json'),
        moneypuck=str(a.moneypuck),moneypuck_sha256=digest(a.moneypuck/'all_teams.csv'),boxscores=str(a.boxscores),
        boxscores_sha256=digest(a.boxscores/'metadata.json'),schedule_snapshot=str(raw),schedule_sha256=digest(raw/'schedule.json'),
        probability_calibration_release=str(a.probability_calibration_release) if calibration else None,
        probability_calibration_manifest_sha256=digest(a.probability_calibration_release/'manifest.json') if calibration else None,
        probability_calibration_code_sha256=digest('src/fantasy/probability_calibration.py'),
        selected_probability_model='raw_direct_team',probability_calibration_status='challenger_only',
        volatility_shadow_status=volatility_status,
        code_sha256={name:digest(name) for name in ['scripts/issue_team_context_forecasts.py',
            'src/fantasy/model_policy.py','src/fantasy/team_probability.py',
            'config/team_goal_model_active.json']},
        files={p.name:digest(p) for p in a.out.iterdir() if p.is_file()}),indent=2)+'\n')
    archive_snapshot(a.out,Path('data/processed/prediction_history'),'team_context_predictions')
    print('Updated team forecast:',a.out);print(view.round(3).to_string(index=False))


if __name__=='__main__':main()
