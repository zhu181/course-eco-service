import json, gzip, collections, re

U = json.load(gzip.open('research/_universe.json.gz', 'rt', encoding='utf-8'))
G = json.load(open('research/_groups.json', encoding='utf-8'))

# 1) open events in oil family: negRisk? partition? leg count?
open_events = {}
for fam, rec in G.items() if isinstance(G, dict) else []:
    pass

# _groups.json structure?
print('groups type', type(G), (list(G.keys())[:5] if isinstance(G, dict) else len(G)))

def families(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, list) and v and isinstance(v[0], dict) and 'token' in v[0]:
                yield k, v
            else:
                yield from families(v)

oil = None
for k, v in families(G):
    if 'oil' in k:
        print('family key', k, 'legs', len(v))
        if 'price' in k:
            oil = v
print('oil legs', len(oil) if oil else None)

if oil:
    closed_titles = collections.Counter()
    open_rows = []
    for m in oil:
        closed_titles[(m.get('title'), bool(m.get('closed')))] += 1
    print('distinct titles', len(set(t for t, _ in closed_titles)))

    # map title -> events from universe
    by_title = {}
    for e in U:
        by_title.setdefault(e.get('title'), []).append(e)
    opentitles = sorted({m.get('title') for m in oil if not m.get('closed')})
    print('\nOPEN event titles:', len(opentitles))
    for t in opentitles:
        evs = by_title.get(t, [])
        for e in evs:
            legs = [m for m in e.get('markets', [])]
            nopen = sum(1 for m in legs if not m.get('closed'))
            print(f"  - {t[:60]:60s} | slug={e.get('slug')} negRisk={e.get('negRisk')} legs={len(legs)} open={nopen} end={e.get('endDate')}")

    # CL-family resolutionSource field counts (by rules-text family)
    print('\nresolutionSource field for CL monthly/settle events:')
    for e in U:
        t = e.get('title') or ''
        if t.startswith('Will Crude Oil (CL) hit__ by end of') or t.startswith('What will Crude Oil (CL) settle at in'):
            res = collections.Counter((m.get('resolutionSource') or '(empty)') for m in e.get('markets', []))
            print('  ', t, dict(res))

# 2) monthly ladder month inventory across family (events with month in title)
print('\nMonthly-granularity price events in oil family (title-matched):')
months = collections.Counter()
for e in U:
    t = e.get('title') or ''
    if 'hit in' in t and 'WTI' in t:
        months[t] += 1
for t, n in sorted(months.items()):
    print('  ', t, '| events', n)
