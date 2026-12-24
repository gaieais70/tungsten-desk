"""Compare the Rotterdam forecast with CME (COMEX: TUG) Tungsten APT futures.

  data/futures_trades.csv     reported trades, one row each, entered from a cited source
  data/forecast_history.csv   what we forecast for each contract month, at every refresh

A trade is always judged against the newest forecast published BEFORE it, so later
refreshes cannot improve the record. TUG settles on the average Fastmarkets assessment over
the contract month, so forecasts are averaged over the same month.

Usage:  python scripts/futures.py            record this refresh and update the site data
        python scripts/futures.py --record models_output.json   add an older forecast only
"""
import csv
import json
import re
import sys
from calendar import monthrange
from datetime import date

from common import DATA, RAW, SITE_DATA, log
from prices_db import read_rows

TRADES = DATA / 'futures_trades.csv'
HISTORY = DATA / 'forecast_history.csv'
FIELDS = ['published', 'as_of', 'contract', 'spot', 'forecast', 'lo', 'hi']


def month_average(series, contract):
    """Mean of a [[date, value]] curve over a 'YYYY-MM' month, or None if not fully covered."""
    y, m = map(int, contract.split('-'))
    first, n = date(y, m, 1).toordinal(), monthrange(y, m)[1]
    pts = [(date.fromisoformat(d).toordinal(), v) for d, v in series]
    if not pts or pts[0][0] > first or pts[-1][0] < first + n - 1:
        return None
    total, i = 0.0, 0
    for day in range(first, first + n):
        while pts[i + 1][0] < day:
            i += 1
        (a, u), (b, v) = pts[i], pts[i + 1]
        total += u + (v - u) * (day - a) / (b - a)
    return total / n


def snapshot(out):
    """Forecast rows, one per full contract month, from a models_output document."""
    s = out['series']
    as_of, spot = s['observed_rotterdam_mtu'][-1]
    months = sorted({d[:7] for d, _ in s['forecast_rotterdam_12m']})
    rows = []
    for c in months:
        vals = [month_average(s[k], c) for k in
                ('forecast_rotterdam_12m', 'forecast_bear_80_lo', 'forecast_bull_80_hi')]
        if None not in vals:
            rows.append(dict(zip(FIELDS, [out['generated_utc'][:10], as_of, c, spot] + [round(v, 1) for v in vals])))
    return rows


def record(rows):
    """Append a forecast. One already published for the same price date is never rewritten."""
    history = read_rows(HISTORY)
    if rows and rows[0]['as_of'] not in {h['as_of'] for h in history}:
        history = sorted(history + rows, key=lambda r: (r['as_of'], r['contract']))
        with open(HISTORY, 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator='\n')
            w.writeheader()
            w.writerows(history)
    return history


def compare(trades, history, observations):
    """One row per trade: the forecast standing at the time, the latest one, and the outcome."""
    newest = max(r['date'] for r in observations)
    out = []
    for t in sorted(trades, key=lambda t: t['trade_date']):
        price = float(t['price'])
        same = [h for h in history if h['contract'] == t['contract']]
        before = [h for h in same if h['published'] < t['trade_date']]

        def view(h):
            f = float(h['forecast'])
            return {'published': h['published'], 'forecast': f, 'lo': float(h['lo']), 'hi': float(h['hi']),
                    'error_pct': round((f / price - 1) * 100, 1),
                    'inside_band': float(h['lo']) <= price <= float(h['hi'])}

        # Stand-in for the official settlement: our own Rotterdam prints over the finished month
        mids = [(float(r['low']) + float(r['high'])) / 2 for r in observations
                if r['stream'] == 'apt_eu_usd_mtu' and r['date'][:7] == t['contract']]
        done = newest[:7] > t['contract'] and mids
        out.append({
            'trade_date': t['trade_date'], 'contract': t['contract'], 'price': price, 'lots': int(t['lots']),
            'source': t['source'], 'url': t['url'],
            'at_trade': view(max(before, key=lambda h: h['published'])) if before else None,
            'latest': view(max(same, key=lambda h: h['published'])) if same else None,
            'month_avg_spot': round(sum(mids) / len(mids), 1) if done else None,
        })
    return out


def flag_unread_reports(trades):
    """Point at recent CTIA articles that may report a trade we have not entered."""
    def post_id(url):
        return int((re.findall(r'(\d+)\.html', url) or [0])[0])

    seen = max((post_id(t['url']) for t in trades), default=0)
    for line in open(RAW / 'ctia_posts.jsonl', encoding='utf-8'):
        p = json.loads(line)
        if p['id'] > seen and (date.today() - date.fromisoformat(p['date'])).days <= 14 \
                and re.search(r'\b(CME|COMEX)\b', p['text']) and re.search(r'futures', p['text'], re.I):
            log(f'futures: check for new trades: {p["date"]} {p["link"]}', 'WARN')


def main():
    if '--record' in sys.argv:
        record(snapshot(json.load(open(sys.argv[sys.argv.index('--record') + 1], encoding='utf-8'))))
        return 0
    path = SITE_DATA / 'models_output.json'
    out = json.load(open(path, encoding='utf-8'))
    history = record(snapshot(out))
    trades = read_rows(TRADES)
    out['futures'] = {'trades': compare(trades, history, read_rows())}
    for p in (path, DATA / 'models_output.json'):
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(out, f, indent=1)
    for t in out['futures']['trades']:
        v = t['at_trade']
        print(f"{t['trade_date']} {t['contract']} ${t['price']:,.0f}: " + (
            f"forecast ${v['forecast']:,.0f} ({v['error_pct']:+.1f}%), published {v['published']}" if v else 'no prior forecast'))
    flag_unread_reports(trades)
    return 0


if __name__ == '__main__':
    sys.exit(main())
