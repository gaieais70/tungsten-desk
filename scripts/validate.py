"""Gate for a data refresh: exits 1 if the outputs are stale, incomplete or implausible.

Usage:  python scripts/validate.py [--max-age-days 10]
"""
import argparse
import json
import math
import sys
from datetime import date

from common import DATA, SITE_DATA
from prices_db import OBS, STREAMS, read_rows

MAX_STEP = 0.35          # largest believable move between consecutive prints of one stream
RECENT_PRINTS = 15       # only recent prints are step-checked; history is already reviewed


def non_finite(node, path=''):
    if isinstance(node, dict):
        for k, v in node.items():
            yield from non_finite(v, f'{path}.{k}')
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from non_finite(v, f'{path}[{i}]')
    elif isinstance(node, float) and not math.isfinite(node):
        yield path


def check(max_age):
    errors = []
    today = date.today()

    def age(d):
        return (today - date.fromisoformat(d)).days

    # Published price prints
    rows = read_rows(OBS)
    for stream in STREAMS:
        sub = [r for r in rows if r['stream'] == stream]
        if not sub:
            errors.append(f'{stream}: no observations')
            continue
        last = sub[-1]['date']
        if age(last) > max_age:
            errors.append(f'{stream}: latest print {last} is {age(last)} days old')
        if age(last) < 0:
            errors.append(f'{stream}: latest print {last} is in the future')
        mids = [(r['date'], (float(r['low']) + float(r['high'])) / 2) for r in sub][-RECENT_PRINTS:]
        for (_, a), (d, b) in zip(mids, mids[1:]):
            if abs(b / a - 1) > MAX_STEP:
                errors.append(f'{stream}: {d} moved {b / a - 1:+.0%} in one print ({a:,.0f} -> {b:,.0f})')

    # Market data
    market = json.load(open(DATA / 'market_raw.json', encoding='utf-8'))
    for sym, label in market['labels'].items():
        series = market['series'].get(sym) or []
        monthly = sym.endswith('_FRED')
        if not series:
            errors.append(f'{label} ({sym}): no market data')
        elif not monthly and age(series[-1][0]) > max(max_age, 14):
            print(f'[WARN] {label} ({sym}): last close {series[-1][0]}')

    # Every stock in the equity index needs its own history back to the 2025 base date
    for sym in json.load(open(SITE_DATA / 'models_output.json', encoding='utf-8'))['equity_model']['constituents']:
        series = [r for r in market['series'].get(sym) or [] if r[0] >= '2025-01-01']
        if not series or series[0][0] > '2025-01-10':
            errors.append(f'{sym}: equity index constituent lacks history back to January 2025')
        for (_, a), (d, b) in zip(series, series[1:]):
            if not 1 / 3 < b / a < 3:
                errors.append(f'{sym}: {d} close moved {a} -> {b} (unadjusted split?)')

    # Model output
    text = (SITE_DATA / 'models_output.json').read_text(encoding='utf-8')
    if text != (DATA / 'models_output.json').read_text(encoding='utf-8'):
        errors.append('data/ and site/data/ copies of models_output.json differ')
    out = json.loads(text)
    bad = list(non_finite(out))
    if bad:
        errors.append(f'{len(bad)} NaN/inf values in models_output.json, e.g. {bad[:3]} (browsers cannot parse these)')
    newest = max(r['date'] for r in rows)
    if out['latest']['row_composite']['date'] != max(r['date'] for r in rows if 'apt' in r['stream']):
        errors.append(f'models were not rebuilt from the latest prints ({newest})')
    row = out['latest']['row_composite']['value']
    lenses = [c['latest_usd_mtu'] for c in out['row_composite_model']['components']]
    weights = sum(c['weight'] for c in out['row_composite_model']['components'])
    if abs(weights - 1) > 1e-6:
        errors.append(f'composite weights sum to {weights}')
    if not min(lenses) <= row <= max(lenses):
        errors.append(f'composite {row} is outside its lens range {min(lenses)}-{max(lenses)}')

    # Futures comparison
    trades = out.get('futures', {}).get('trades', [])
    if len(trades) != len(read_rows(DATA / 'futures_trades.csv')):
        errors.append('futures comparison is missing or out of date; run scripts/futures.py')
    for t in trades:
        if not 0.4 < t['price'] / out['latest']['reported_rotterdam']['value'] < 2.5:
            errors.append(f"futures trade {t['trade_date']} at {t['price']} is far from spot (unit or typing error?)")

    # News feed
    news = json.load(open(SITE_DATA / 'news.json', encoding='utf-8'))
    dates = [n['date'] for n in news]
    if not dates or dates != sorted(dates, reverse=True) or any(len(d) != 10 for d in dates):
        errors.append('news.json is empty or not in newest-first ISO date order')

    print(f'prints through {newest} | composite ${row:,.2f}/mtu | {len(rows):,} observations | {len(news)} news items')
    return errors


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--max-age-days', type=int, default=10)
    problems = check(ap.parse_args().max_age_days)
    for p in problems:
        print(f'[FAIL] {p}', file=sys.stderr)
    print('VALIDATION ' + ('FAILED' if problems else 'PASSED'))
    sys.exit(1 if problems else 0)
