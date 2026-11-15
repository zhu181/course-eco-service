import json, gzip, csv, collections

T = json.load(open('research/_table.json', encoding='utf-8'))
oil = T['oil_price_level']
print('oil keys:', list(oil.keys()))
print('top20 field sample:')
t20 = oil.get('top20') or oil.get('top_legs') or oil.get('legs_top20')
if t20:
    for r in t20[:20]:
        print('  ', json.dumps(r, ensure_ascii=False)[:260])

print('\ngas:')
gas = T['gas_price_level']
for k in ['n', 'volume', 'liquidity', 'open_mk', 'closed_mk', 'open_volume', 'open_liquidity', 'med_spread',
          'med_hist_days', 'earliest_hist', 'end_years']:
    print('  ', k, gas.get(k))

print('\ngas sources:', json.dumps(gas.get('sources'), ensure_ascii=False))
print('oil sources:', json.dumps(oil.get('sources'), ensure_ascii=False))
print('oil end_years:', oil.get('end_years'), 'distinct_sources:', oil.get('distinct_sources'))

# settle bracket final-day check vs FRED
daily = {}
with open('research/raw/fred_dcoilwtico_daily.csv', newline='', encoding='utf-8') as f:
    rd = csv.DictReader(f)
    ks = list(rd.fieldnames)
    for r in rd:
        if r[ks[1]] not in ('.', ''):
            daily[r[ks[0]]] = float(r[ks[1]])


def bucket_of(v, edges, open_low, open_high):
    # edges: list of (lo, hi) ascending
    for lo, hi in edges:
        if lo <= v <= hi:
            return f'${lo}-${hi}'
    return None


march_edges = [(60, 65), (65, 70), (70, 75), (75, 80), (80, 85), (85, 90)]
june_edges = [(42, 49), (49, 56), (56, 63), (63, 70), (70, 77), (77, 84)]
for label, day, edges, winner in [('March', '2026-03-31', march_edges, '$90+'),
                                  ('June', '2026-06-30', june_edges, '$63-$70')]:
    v = daily.get(day)
    b = bucket_of(v, edges, None, None)
    print(f'\n{label}: final trading day {day} FRED DCOILWTICO close = {v}')
    print(f'   spot-implied bucket = {b or ("<$60" if label=="March" else "<$42")}'
          f' ; market winner = {winner} ; consistent = {b == winner}')

# monthly ladder event table
U = json.load(gzip.open('research/_universe.json.gz', 'rt', encoding='utf-8'))
rows = []
for e in U:
    t = e.get('title') or ''
    if (t.startswith('What will WTI Crude Oil (WTI) hit in')
            or t.startswith('Will Crude Oil (CL) hit__ by end of')
            or t.startswith('What will Crude Oil (CL) settle at in')):
        legs = e.get('markets', [])
        d = (legs[0].get('description') or '') if legs else ''
        basis = 'ICE/Pyth(CLL)' if ('ICE Futures Europe' in d or 'Pyth' in d) else ('CME settlement' if 'CME' in d else 'other')
        res = collections.Counter((m.get('resolutionSource') or '(empty)') for m in legs)
        closed = sum(1 for m in legs if m.get('closed'))
        rows.append((t[:58], len(legs), closed, basis, (e.get('endDate') or '')[:10], e.get('negRisk'),
                     round(e.get('volume') or 0), dict(res)))
print('\n%-60s %5s %6s %-16s %-11s %-8s %12s  %s' % ('event', 'legs', 'closed', 'basis', 'end', 'negRisk', 'volume', 'resolutionSource'))
for r in sorted(rows, key=lambda x: x[4]):
    print('%-60s %5d %6d %-16s %-11s %-8s %12d  %s' % r)
print('\nmonthly ladder events:', len(rows), '| distinct end months:', len(set(r[4][:7] for r in rows)))
print('distinct end months:', sorted(set(r[4][:7] for r in rows)))
