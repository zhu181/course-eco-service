"""Per-batch (per market-creation cohort) audit of monthly oil ladders against FRED DCOILWTICO daily spot.

Rules text semantics:
  CL touch: 'resolve Yes if, on any trading day, the official CME settlement price for the Active Month
            (front month) of CL futures is equal to or above the listed price by the final trading day of <Month>'
            -> window = [market creation, final trading day of month]
  LOW legs: 'equal to or below the listed price between market creation and the final trading day'
  WTI monthly: Pyth 1-minute candle High/Low of Active Month WTI future.

Test: for each leg, expected Yes iff (max of FRED daily spot over [createdAt_date, event_end_date] >= K) for HIGH,
                                         (min <= K) for LOW.
Report per-batch agreement, residual (smallest |K - extreme| sign mismatch), by template.
"""
import json, gzip, re, csv, collections

U = json.load(gzip.open('research/_universe.json.gz', 'rt', encoding='utf-8'))
daily = []
with open('research/raw/fred_dcoilwtico_daily.csv', newline='', encoding='utf-8') as f:
    rd = csv.DictReader(f)
    ks = list(rd.fieldnames)
    for r in rd:
        d, v = r[ks[0]], r[ks[1]]
        if v in ('.', ''):
            continue
        daily.append((d, float(v)))
by_date = dict(daily)


def win_max(d0, d1):
    vals = [v for d, v in daily if d0 <= d <= d1]
    return (max(vals), min(vals)) if vals else (None, None)


def legs(e):
    out = []
    for m in e['markets']:
        q = m.get('question', '')
        kind = 'HIGH' if '(HIGH)' in q else ('LOW' if '(LOW)' in q else '?')
        km = re.search(r'\$\s*([0-9]+)', q)
        if not km:
            continue
        p = m.get('outcomePrices')
        if not p:
            continue
        p = json.loads(p)
        out.append(dict(kind=kind, K=int(km.group(1)), yes=(p[0] == '1'),
                        created=m.get('createdAt', '')[:10], slug=m.get('slug', ''),
                        closed=m.get('closed')))
    return out


TEMPL = [
    ('CL_touch', lambda t: t.startswith('Will Crude Oil (CL) hit__ by end of')),
    ('WTI_monthly', lambda t: t.startswith('What will WTI Crude Oil (WTI) hit in')),
    ('CL_settle_bracket', lambda t: t.startswith('What will Crude Oil (CL) settle at in')),
]

summary = collections.defaultdict(lambda: collections.Counter())
resid = collections.defaultdict(list)
for name, pred in TEMPL:
    for e in U:
        t = e.get('title') or ''
        if not pred(t):
            continue
        end = (e.get('endDate') or '')[:10]
        for lg in legs(e):
            d0, d1 = lg['created'], end
            hi, lo = win_max(d0, d1)
            if hi is None:
                summary[name]['skipped'] += 1
                continue
            if lg['kind'] == 'HIGH':
                exp = hi >= lg['K']
                resid_val = (lg['K'] - hi) if (exp != lg['yes']) else None
            else:
                exp = lo <= lg['K']
                resid_val = (lg['K'] - lo) if (exp != lg['yes']) else None
            summary[name]['n'] += 1
            if exp == lg['yes']:
                summary[name]['agree'] += 1
            else:
                summary[name]['disagree'] += 1
                resid[name].append((t, lg['slug'], lg['kind'], lg['K'], lg['yes'], d0, d1,
                                    round(hi, 2), round(lo, 2), None if resid_val is None else round(resid_val, 2)))

for name, c in summary.items():
    n = c['n']
    print(f"{name}: n={n} agree={c['agree']} disagree={c['disagree']} skipped={c['skipped']} "
          f"agreement={100.0*c['agree']/max(n,1):.1f}%")

for name, rows in resid.items():
    print('\n--- mismatches', name, len(rows))
    for r in sorted(rows, key=lambda x: abs(x[-1] or 0), reverse=True):
        print('   ', r[0][:46], '|', r[2], r[3], 'actualYes=', r[4], '| window', r[5], '->', r[6],
              '| fred max', r[7], 'min', r[8], '| residual', r[9], '|', r[1][:60])

json.dump({k: dict(v) for k, v in summary.items()}, open('research/raw/oil_batch_audit.json', 'w'), indent=1)
