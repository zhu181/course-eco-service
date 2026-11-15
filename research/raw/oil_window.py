import json, gzip, re, collections, csv

U = json.load(gzip.open('research/_universe.json.gz', 'rt', encoding='utf-8'))

# --- FRED daily: print Jan-Apr 2026 daily lows and monthly extremes with dates
rows = []
with open('research/raw/fred_dcoilwtico_daily.csv', newline='', encoding='utf-8') as f:
    for r in csv.DictReader(f):
        k = list(r.keys())
        d = r[k[0]]
        v = r[k[1]]
        if v in ('.', ''):
            continue
        rows.append((d, float(v)))
print('FRED rows', len(rows), 'first', rows[0], 'last', rows[-1])
for m in ['2026-01', '2026-02', '2026-03', '2026-04', '2026-05', '2026-06']:
    sub = [x for x in rows if x[0].startswith(m)]
    mn = min(sub, key=lambda x: x[1]); mx = max(sub, key=lambda x: x[1])
    print(m, 'n', len(sub), 'min', mn, 'max', mx, 'last', sub[-1])

print()
print('### daily detail 2026-02-20..2026-04-05')
for d, v in rows:
    if '2026-02-20' <= d <= '2026-04-05':
        print(d, v)


# --- monthly ladder events: creation windows and per-batch implied bounds
def monthly_events():
    out = []
    for e in U:
        t = e.get('title') or ''
        s = e.get('slug') or ''
        if t.startswith('What will WTI Crude Oil (WTI) hit in') or 'cl-hit' in s:
            out.append(e)
    return out


def parse_legs(e):
    out = []
    for m in e['markets']:
        q = m.get('question', '')
        kind = 'HIGH' if '(HIGH)' in q else ('LOW' if '(LOW)' in q else '?')
        k = re.search(r'\$\s*([0-9]+)', q)
        p = m.get('outcomePrices')
        yes = None
        if p:
            p = json.loads(p)
            yes = (p[0] == '1')
        out.append((kind, int(k.group(1)) if k else None, yes, m.get('createdAt', '')[:10]))
    return out


print()
print('### monthly ladder event inventory')
for e in sorted(monthly_events(), key=lambda x: x.get('startDate') or ''):
    legs = parse_legs(e)
    nlegs = len(legs)
    batches = collections.defaultdict(list)
    for kind, k, yes, c in legs:
        batches[c].append((kind, k, yes))
    hi_all = [(k, y) for kind, k, y, c in legs if kind == 'HIGH' and y is not None]
    dup = len(hi_all) - len(set(k for k, y in hi_all))
    print('---', e.get('slug'), '|', e.get('title'))
    print('    event start', e.get('startDate'), 'end', e.get('endDate'), 'legs', nlegs,
          'batches', len(batches), 'dup-strike-legs', dup, 'vol', e.get('volume'))
    for c in sorted(batches):
        hi = sorted([(k, y) for kind, k, y in batches[c] if kind == 'HIGH'])
        lo = sorted([(k, y) for kind, k, y in batches[c] if kind == 'LOW'])
        def bounds(lst, hi_side):
            ys = [k for k, y in lst if y]
            ns = [k for k, y in lst if not y]
            if hi_side:
                return (max(ys) if ys else None, min(ns) if ns else None)
            return (min(ys) if ys else None, max(ns) if ns else None)
        hb = bounds(hi, True)
        lb = bounds(lo, False)
        print('      batch', c, 'n', len(batches[c]),
              '| HIGH yesmax/nomin', hb, '| LOW yesmin/maxno', lb)
