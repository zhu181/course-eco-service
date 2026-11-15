import json, gzip

U = json.load(gzip.open('research/_universe.json.gz', 'rt', encoding='utf-8'))


def dump(pred, maxlegs=200):
    for e in U:
        t = e.get('title') or ''
        if not pred(t, e):
            continue
        print('=== event', e.get('id'), e.get('slug'), '|', t, '| end', e.get('endDate'),
              '| negRisk', e.get('negRisk'), '| legs', len(e['markets']), '| vol', e.get('volume'))
        print('   desc:', (e.get('description') or '').replace('\n', ' ')[:700])
        for m in e['markets'][:maxlegs]:
            print('   -', m.get('question'), '|', m.get('outcomePrices'), '| cl', m.get('closed'),
                  '| res', (m.get('resolutionSource') or '')[:80])


print('###### CL settle brackets')
dump(lambda t, e: 'settle at in' in t and 'Crude Oil' in t)
print('###### WTI monthly hit (first 2 events)')
n = 0
for e in U:
    t = e.get('title') or ''
    if 'What will WTI Crude Oil (WTI) hit in' in t:
        n += 1
        if n > 2:
            break
        dump(lambda t2, e2: e2 is e)
