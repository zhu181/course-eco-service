import json, gzip, collections, re

U = json.load(gzip.open('research/_universe.json.gz', 'rt', encoding='utf-8'))
G = json.load(open('research/_groups.json', encoding='utf-8'))


def families(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, list) and v and isinstance(v[0], dict) and 'token' in v[0]:
                yield k, v
            else:
                yield from families(v)


fams = dict(families(G))
oil = fams['oil_price_level']
gas = fams['gas_price_level']

# --- WTI monthly event detail
print('### WTI monthly events')
for e in U:
    t = e.get('title') or ''
    if t.startswith('What will WTI Crude Oil (WTI) hit in'):
        legs = e.get('markets', [])
        src = collections.Counter((m.get('resolutionSource') or '(empty)') for m in legs)
        kinds = collections.Counter()
        for m in legs:
            q = m.get('question', '')
            kinds['HIGH' if '(HIGH)' in q else ('LOW' if '(LOW)' in q else '?')] += 1
        ks = []
        for m in legs:
            km = re.search(r'\$\s*([0-9]+)', m.get('question', ''))
            if km:
                ks.append(int(km.group(1)))
        print(' ', t, '| legs', len(legs), '| kinds', dict(kinds), '| strike range', min(ks), '-', max(ks),
              '| distinct strikes', len(set(ks)), '| end', e.get('endDate'), '| vol', round(e.get('volume') or 0),
              '| src', dict(src))
        # sample market description
        d = legs[0].get('description') or ''
        print('     sample desc:', d[:600].replace('\n', ' '))
        break

print()
print('### end months for oil PRICE-LADDER events only (title contains hit/settle/above)')
months = collections.Counter()
for e in U:
    t = e.get('title') or ''
    if ('hit' in t.lower() or 'settle at in' in t.lower()) and ('CL' in t or 'WTI' in t or 'Crude Oil' in t):
        m = (e.get('endDate') or '')[:7]
        months[(t[:52], m)] += 1
for (t, m), n in sorted(months.items(), key=lambda x: x[0][1]):
    print(f'  {m}  {t}  events={n}')

print()
print('### gas monthly-hit events')
for e in U:
    t = e.get('title') or ''
    if t.startswith('What will Natural Gas (NG) hit in'):
        legs = e.get('markets', [])
        src = collections.Counter((m.get('resolutionSource') or '(empty)') for m in legs)
        print(' ', t, '| legs', len(legs), '| vol', round(e.get('volume') or 0), '| end', e.get('endDate'),
              '| src', dict(src))
        print('     desc:', (legs[0].get('description') or '')[:500].replace('\n', ' '))
        break

print()
print('### gas family: open legs summary')
open_gas = [m for m in gas if not m.get('closed')]
print(' open legs', len(open_gas))
for m in open_gas[:20]:
    print('   ', (m.get('title') or '')[:60], '| bid', m.get('bestBid'), 'ask', m.get('bestAsk'),
          '| vol', m.get('volume'), '| liq', m.get('liquidity'))
