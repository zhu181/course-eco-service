import json, gzip, collections, re

U = json.load(gzip.open('research/_universe.json.gz', 'rt', encoding='utf-8'))

cme = 0
pyth = 0
ice = 0
other = 0
cme_events = collections.Counter()
pyth_events = collections.Counter()
for e in U:
    t = e.get('title') or ''
    for m in e.get('markets', []):
        d = (m.get('description') or '')
        is_cme = ('CME' in d) or ('CME Group' in d)
        is_pyth = 'Pyth' in d
        is_ice = 'ICE Futures Europe' in d
        if is_ice:
            ice += 1
        elif is_pyth:
            pyth += 1
        elif is_cme:
            cme += 1
        else:
            other += 1
        if is_cme:
            cme_events[t[:60]] += 1
        if is_pyth or is_ice:
            pyth_events[t[:60]] += 1
print('legs by rules-text basis: CME-only=%d Pyth=%d ICE/Pyth=%d other=%d' % (cme, pyth, ice, other))
print('\nCME-basis legs by event title (top 20):')
for t, n in cme_events.most_common(20):
    print('  ', n, t)
print('\nPyth/ICE-basis legs by event title (top 12):')
for t, n in pyth_events.most_common(12):
    print('  ', n, t)

# monthly ladder events by basis
print('\nMonthly price-ladder events: title | basis | legs | end | negRisk')
for e in U:
    t = e.get('title') or ''
    monthly = (t.startswith('What will WTI Crude Oil (WTI) hit in') or t.startswith('Will Crude Oil (CL) hit__ by end of')
               or t.startswith('What will Crude Oil (CL) settle at in'))
    if not monthly:
        continue
    legs = e.get('markets', [])
    d = (legs[0].get('description') or '') if legs else ''
    basis = 'ICE/Pyth' if ('ICE Futures Europe' in d or 'Pyth' in d) else ('CME' if 'CME' in d else 'other')
    print('  ', basis, '| legs', len(legs), '| negRisk', e.get('negRisk'), '| end', (e.get('endDate') or '')[:10],
          '|', t[:58], '|', e.get('slug'))

# bucket widths for the two partition ladders
for slug in ['what-will-crude-oil-cl-settle-at-in-march', 'cl-settle-jun-2026']:
    e = [x for x in U if x.get('slug') == slug][0]
    qs = [m.get('question', '').split('settle at ')[1].replace(' in ' + e['title'].split(' in ')[1].strip('?'), '').strip()
          for m in e['markets']]
    print('\n', slug, 'buckets:', qs)
