"""De-vigged market consensus from The Odds API payloads (benchmark only).

Market prices (DraftKings/FanDuel/Pinnacle via The Odds API, Kalshi) are
display/benchmark columns, never model inputs, until the paired-sample
promotion gate (60 paired games, pre-registered margin) is met. Capture is
optional and degraded-safe: no ODDS_API_KEY means skip, never block.
"""
import math

import pandas as pd

DISPLAY_BOOKS = ('pinnacle', 'draftkings')


def devig_two_way(decimal_a, decimal_b):
    """Normalize two decimal prices to fair probabilities summing to 1."""
    if not decimal_a or not decimal_b or decimal_a <= 1 or decimal_b <= 1:
        return None, None
    qa, qb = 1.0 / decimal_a, 1.0 / decimal_b
    total = qa + qb
    if not math.isfinite(total) or total <= 0:
        return None, None
    return qa / total, qb / total


def consensus_from_payload(events, sampled_at_utc=None):
    """One row per event: de-vigged consensus + Pinnacle/DK display + total.

    Consensus is the median de-vigged home probability across books with a
    complete two-way h2h market. Incomplete/crossed books are skipped,
    never guessed.
    """
    rows = []
    for event in events:
        home, away = event.get('home_team'), event.get('away_team')
        if not home or not away:
            continue
        per_book, totals = {}, []
        for book in event.get('bookmakers', []):
            for market in book.get('markets', []):
                outcomes = {o.get('name'): o for o in market.get('outcomes', [])}
                if market.get('key') == 'h2h' and home in outcomes and away in outcomes:
                    fair_home, _ = devig_two_way(
                        outcomes[home].get('price'), outcomes[away].get('price'))
                    if fair_home is not None:
                        per_book[book.get('key')] = fair_home
                elif market.get('key') == 'totals':
                    points = [o.get('point') for o in market.get('outcomes', [])
                              if o.get('point') is not None]
                    if points:
                        totals.append(float(points[0]))
        if not per_book:
            continue
        row = dict(
            event_id=event.get('id'), home_team=home, away_team=away,
            commence_time_utc=event.get('commence_time'),
            sampled_at_utc=sampled_at_utc,
            market_home_win_probability_devigged=float(
                pd.Series(list(per_book.values())).median()),
            market_books_used=len(per_book),
            market_total_line=float(pd.Series(totals).median()) if totals else None,
            market_source='the_odds_api_devigged_consensus_benchmark_only',
        )
        for book in DISPLAY_BOOKS:
            row[f'{book}_home_win_probability_devigged'] = per_book.get(book)
        rows.append(row)
    return pd.DataFrame(rows)


def add_market_display(watch, consensus, aliases):
    """Join market display columns onto streamer rows by mapped team abbrev.

    `aliases` maps normalize_team(full name) -> abbrev (from the schedule).
    Unmapped events are quarantined (NaN), never fuzzy-matched. Display
    only: ranking and selected forecasts are untouched.
    """
    from src.fantasy.schedule import normalize_team
    watch = watch.copy()
    cols = ('market_team_win_probability_devigged',
            'pinnacle_team_win_probability_devigged',
            'draftkings_team_win_probability_devigged', 'market_total_line')
    for col in cols:
        watch[col] = float('nan')
    if consensus is None or consensus.empty:
        return watch
    by_team = {}
    for r in consensus.itertuples():
        home = aliases.get(normalize_team(r.home_team))
        away = aliases.get(normalize_team(r.away_team))
        if not home or not away:
            continue
        for team, flip in ((home, False), (away, True)):
            def pick(value):
                if value is None or (isinstance(value, float) and math.isnan(value)):
                    return float('nan')
                return 1.0 - value if flip else value
            by_team[team] = dict(
                market_team_win_probability_devigged=pick(
                    r.market_home_win_probability_devigged),
                pinnacle_team_win_probability_devigged=pick(
                    getattr(r, 'pinnacle_home_win_probability_devigged', None)),
                draftkings_team_win_probability_devigged=pick(
                    getattr(r, 'draftkings_home_win_probability_devigged', None)),
                market_total_line=r.market_total_line)
    for col in cols:
        watch[col] = watch.team.map(
            lambda t: by_team.get(t, {}).get(col, float('nan')))
    return watch
