"""Shadow matchup scenarios, not a calibrated win model or transaction engine.

The caller must provide both rosters' complete remaining scenario and the saved
current matchup totals; no default guesses for missing rates/exposures/starts.
Shared game shocks induce teammate/opponent correlation; the model's dispersion
and starter/appearance assumptions are deliberately provisional.
"""
from datetime import datetime, date
import hashlib
import math
import numpy as np
from .decisions import fit_lineup

COUNT_EVENTS = {'G':'goals','A':'assists','SOG':'shots','+/-':'plus_minus',
                'HIT':'hits','PIM':'penalty_minutes','PPP':'pp_points'}


def finite(value):
    try:
        return float(value) if math.isfinite(float(value)) else None
    except (ValueError, TypeError):
        return None


def matchup_ratio(category, totals):
    """Ratio from additive, exact exposure totals (no mean-of-means)."""
    n,d,scale = {'ATOI':('toi_minutes','skater_appearances',1),
                 'GAA':('goals_against','goalie_minutes',60),
                 'SV%':('saves','shots_against',1)}[category]
    a,b=finite(totals.get(n)),finite(totals.get(d))
    if a is None or b is None or b<=0 or a<0 or category=='SV%' and a>b:
        return None
    return scale*a/b


def conditional_action_delta(candidate, incumbent, current_atoi=None, appearances=None):
    """One-game conditional effect; matchup ATOI change only on exact exposure."""
    out={}
    for category,event in COUNT_EVENTS.items():
        key='expected_'+event+'_if_plays'
        a=finite(candidate.get(key)) if candidate else 0.
        b=finite(incumbent.get(key)) if incumbent else 0.
        out[category]=None if a is None or b is None else a-b
    a=finite(candidate.get('expected_toi_minutes_if_plays')) if candidate else 0.
    b=finite(incumbent.get('expected_toi_minutes_if_plays')) if incumbent else 0.
    out['conditional_toi_minutes_delta']=None if a is None or b is None else a-b
    mean,n=finite(current_atoi),finite(appearances)
    out['ATOI']=None
    out['atoi_direction']=None
    if a is not None and b is not None:
        if candidate and incumbent:
            out['atoi_direction']='up' if a>b else 'down' if a<b else 'flat'
        elif mean is not None and candidate:
            out['atoi_direction']='up' if a>mean else 'down' if a<mean else 'flat'
        elif mean is not None and incumbent:
            out['atoi_direction']='up' if b<mean else 'down' if b>mean else 'flat'
        if n is not None and n>=0 and n.is_integer() and (mean is not None or n==0):
            old_total=(mean or 0)*n
            base_n=n+bool(incumbent)
            new_n=n+bool(candidate)
            if base_n>0 and new_n>0:
                out['ATOI']=(old_total+a)/new_n-(old_total+b)/base_n
    return out


def _rng(seed,key):
    digest=hashlib.sha256(f'{seed}:{key}'.encode()).digest()
    return np.random.default_rng(int.from_bytes(digest[:8],'big'))


def _number(value,label,lo=0.,hi=None):
    v=finite(value)
    if v is None or v<lo or hi is not None and v>hi:
        raise ValueError('Invalid '+label)
    return v


def _validate(scenario, categories, capacities):
    if scenario.get('schema_version')!=1 or scenario.get('scope')!='matchup_remaining' or scenario.get('complete') is not True:
        raise ValueError('Complete remaining matchup scenario required')
    cutoff=datetime.fromisoformat(scenario['as_of_utc'])
    if cutoff.tzinfo is None:
        raise ValueError('Timezone-aware scenario cutoff required')
    end=date.fromisoformat(scenario['matchup_end_date'])
    if end<date.fromisoformat(scenario['date']):
        raise ValueError('Matchup end precedes scenario date')
    rows=scenario['players']
    if set(scenario['current'])!={'own','opponent'}:
        raise ValueError('Both current team totals required')
    for totals in scenario['current'].values():
        for key,value in totals.items():
            if value is not None:
                _number(value,key,lo=-100000 if key=='+/-' else 0)
        for key in ('GS','skater_appearances'):
            val=finite(totals.get(key))
            if val is not None and not val.is_integer():
                raise ValueError('Invalid count denominator')
        sa=finite(totals.get('shots_against'))
        sv=finite(totals.get('saves'))
        if sa is not None and sv is not None and sv>sa:
            raise ValueError('Saves exceed shots against')
    if not isinstance(rows,list):
        raise ValueError('Players must be a list')
    seen=set()
    for r in rows:
        key=str(r['id'])
        if key in seen:
            raise ValueError('Duplicate player-game scenario identity')
        seen.add(key)
        if r['side'] not in ('own','opponent') or r['game_side'] not in ('home','away'):
            raise ValueError('Invalid side')
        if not date.fromisoformat(scenario['date'])<=date.fromisoformat(r['date'])<=end:
            raise ValueError('Player-game outside matchup window')
        start=datetime.fromisoformat(r['start_utc'])
        source=datetime.fromisoformat(r['source_as_of_utc'])
        if start.tzinfo is None or source.tzinfo is None or source>cutoff or start<=cutoff:
            raise ValueError('Unverified pregame cutoff or already underway')
        if not r.get('game_id') or not r.get('player_id'):
            raise ValueError('Game and player identifiers required')
        if not isinstance(r.get('active'),bool) or not isinstance(r.get('is_goalie'),bool):
            raise ValueError('Explicit active/goalie scenario required')
        if not isinstance(r.get('eligible'),list):
            raise ValueError('Missing eligibility')
        _number(r['appearance_probability'],'appearance probability',hi=1)
        if r['is_goalie']:
            if 'Goalie' not in r['eligible']:
                raise ValueError('Goalie slot incompatible')
            sa=_number(r['shots_against'],'shots against')
            _number(r['goals_against'],'goals against',hi=sa)
            _number(r['minutes'],'goalie minutes',hi=65)
            _number(r['home_win_probability'],'home win probability',hi=1)
        else:
            for c,e in COUNT_EVENTS.items():
                if c in categories or c in ('G','A','SOG','PPP'):
                    _number(r['means'].get(e),e,lo=-100 if c=='+/-' else 0)
            g=_number(r['means']['goals'],'goals')
            shots=_number(r['means']['shots'],'shots')
            if g>shots or r['means']['pp_points']>g+r['means']['assists']:
                raise ValueError('Incoherent conditional skater means')
            _number(r['means']['toi_minutes'],'toi minutes',hi=65)
    # Each physical player appears just once per NHL game; no double-counted
    # player across the two fantasy teams or changed row identity.
    if len({(str(r['game_id']),str(r['player_id'])) for r in rows})!=len(rows):
        raise ValueError('Duplicate NHL player-game')
    for side in ('own','opponent'):
        for day in {r['date'] for r in rows}:
            active=[dict(id=r['id'],eligible=r['eligible']) for r in rows
                    if r['side']==side and r['date']==day and r['active']]
            if fit_lineup(active,capacities) is None:
                raise ValueError('Remaining lineup violates active slots')
    return rows


def _draws(rows, draws, seed):
    """Stable player-level draws, reusable across hold and every action."""
    game_context={gid:_rng(seed,'game:'+gid).gamma(25,1/25,draws)
                  for gid in {str(r['game_id']) for r in rows}}
    start_masks={}
    for key in {(str(r['game_id']),r['game_side']) for r in rows if r['is_goalie']}:
        options=sorted((r for r in rows if r['is_goalie'] and
                        (str(r['game_id']),r['game_side'])==key),key=lambda r:str(r['id']))
        probabilities=[r['appearance_probability'] for r in options]
        if sum(probabilities)>1+1e-9:
            raise ValueError('Goalie starter shares exceed one per NHL team/game')
        u=_rng(seed,'starter:'+str(key)).random(draws)
        lo=0.
        for r,q in zip(options,probabilities):
            start_masks[r['id']]=(u>=lo)&(u<lo+q)
            lo+=q
    output={}
    for r in rows:
        rng=_rng(seed,'player:'+str(r['id']))
        gid=str(r['game_id'])
        context=game_context[gid]
        p=r['appearance_probability']
        active=start_masks[r['id']] if r['is_goalie'] else rng.random(draws)<p
        if r['is_goalie']:
            # One winning team per game, with the issued home-win assumption.
            probs={float(x['home_win_probability']) for x in rows
                   if str(x['game_id'])==gid and x['is_goalie']}
            if len(probs)!=1:
                raise ValueError('Inconsistent goalie game winner probability')
            homewin=_rng(seed,'winner:'+gid).random(draws)<probs.pop()
            win=homewin if r['game_side']=='home' else ~homewin
            shots=rng.poisson(r['shots_against']*context)
            q=r['goals_against']/r['shots_against'] if r['shots_against'] else 0.
            ga=rng.binomial(shots,q)
            stats={'W':win.astype(float),'GS':active.astype(float),
                   'shots_against':shots,'saves':shots-ga,'goals_against':ga,
                   'goalie_minutes':np.full(draws,r['minutes'])}
        else:
            m=r['means']
            shots=rng.poisson(m['shots']*context)
            goals=rng.binomial(shots,m['goals']/m['shots'] if m['shots'] else 0.)
            assists=rng.poisson(m['assists']*context)
            point_mean=m['goals']+m['assists']
            ppp=rng.binomial(goals+assists,m['pp_points']/point_mean if point_mean else 0.)
            stats={'G':goals,'A':assists,'SOG':shots,'PPP':ppp,
                'toi_minutes':np.clip(rng.normal(m['toi_minutes'],2.,draws),0,65),
                'skater_appearances':np.ones(draws)}
            for cat in ('HIT','PIM'):
                if COUNT_EVENTS[cat] in m:
                    stats[cat]=rng.poisson(m[COUNT_EVENTS[cat]]*context)
            if 'plus_minus' in m:
                mu=m['plus_minus']
                stats['+/-']=rng.poisson((1+max(0,mu))*context)-rng.poisson((1+max(0,-mu))*context)
        output[r['id']]={k:np.asarray(v)*active for k,v in stats.items()}
    return output


def _summary(scenario,rows,values,enabled,categories,draws):
    totals={}
    for side in ('own','opponent'):
        current=scenario['current'][side]
        totals[side]={k:np.full(draws,finite(v) if finite(v) is not None else np.nan)
                      for k,v in current.items()}
        for r in rows:
            if r['side']!=side or r['id'] not in enabled:
                continue
            for k,v in values[r['id']].items():
                if k in totals[side]:
                    totals[side][k]+=v
    minimum=scenario.get('goalie_minimum')
    qualifying={}
    for side in totals:
        gs=totals[side].get('GS',np.full(draws,np.nan))
        qualifying[side]=(gs>=minimum) if minimum is not None and np.isfinite(gs).all() else None
    output={}
    for c in categories:
        arrays=[]
        for side in ('own','opponent'):
            t=totals[side]
            if c in ('ATOI','GAA','SV%'):
                n,d,scale={'ATOI':('toi_minutes','skater_appearances',1),
                           'GAA':('goals_against','goalie_minutes',60),
                           'SV%':('saves','shots_against',1)}[c]
                a,b=t.get(n,np.full(draws,np.nan)),t.get(d,np.full(draws,np.nan))
                v=np.divide(a*scale,b,out=np.full(draws,np.nan),where=b>0)
            else:
                v=t.get(c,np.full(draws,np.nan))
            arrays.append(v)
        a,b=arrays
        valid=np.isfinite(a)&np.isfinite(b)
        if c in ('W','GAA','SV%'):
            if any(v is None for v in qualifying.values()):
                valid[:]=False
            else:
                valid &= qualifying['own'] & qualifying['opponent']
        # Missing-denominator/qualification scenarios are not scored as
        # losses or wins. Show the coverage of the conditional comparison.
        n=int(valid.sum())
        if not n:
            output[c]=dict(win=None,tie=None,loss=None,comparison_fraction=0.)
            continue
        diff=(b-a if c=='GAA' else a-b)[valid]
        tied=np.isclose(diff,0,atol=1e-9,rtol=0)
        output[c]=dict(win=float(np.mean((diff>0)&~tied)),tie=float(np.mean(tied)),
            loss=float(np.mean((diff<0)&~tied)),comparison_fraction=n/draws)
    return dict(categories=output,qualification_probability={
        k:float(v.mean()) if v is not None else None for k,v in qualifying.items()})


def simulate_matchup(scenario,categories,capacities,*,draws=6000,seed=20261223):
    """Conditional win/tie/loss estimates and paired eligible actions.

    A complete scenario is required. Any current ratio exposure that is absent
    stays absent. Actions are roster-only start/bench swaps on scenario date;
    free-agent acquisitions are deliberately not simulated absent verified
    allowance, timing, effective roster and drop cost.
    """
    if not 100<=draws<=100000:
        raise ValueError('Unsupported simulation size')
    rows=_validate(scenario,categories,capacities)
    minimum=scenario.get('goalie_minimum')
    if minimum is not None:
        _number(minimum,'goalie minimum')
    values=_draws(rows,draws,seed)
    base={r['id'] for r in rows if r['active']}
    hold=_summary(scenario,rows,values,base,categories,draws)
    today=[r for r in rows if r['side']=='own' and r['date']==scenario['date']]
    actions=[]
    for candidate in [r for r in today if not r['active'] and r.get('action_eligible') is True]:
        swaps=[None]+[r for r in today if r['active'] and r.get('action_eligible') is True
                      and r['is_goalie']==candidate['is_goalie']]
        for incumbent in swaps:
            enabled=(base-{incumbent['id']} if incumbent else set(base))|{candidate['id']}
            lineup=[dict(id=r['id'],eligible=r['eligible']) for r in today if r['id'] in enabled]
            if fit_lineup(lineup,capacities) is None:
                continue
            result=_summary(scenario,rows,values,enabled,categories,draws)
            delta={}
            for c in categories:
                a,b=result['categories'][c],hold['categories'][c]
                # Only compare conditional changes on comparable coverage.
                delta[c]=(a['win']-b['win'] if a['win'] is not None and b['win'] is not None
                          and a['comparison_fraction']==b['comparison_fraction']==1 else None)
            actions.append(dict(start=candidate['player_name'],bench=incumbent['player_name'] if incumbent else None,
                                categories=result['categories'],qualification_probability=result['qualification_probability'],
                                win_probability_delta=delta))
    return dict(status='shadow_scenario',scope='remaining_matchup_conditional',draws=draws,seed=seed,
                hold=hold,actions=actions,
                note='Scenario assumptions, not calibrated probabilities. Goalie categories compare conditional on both teams qualifying; rates use exact exposures. No add/drop recommendations.')
