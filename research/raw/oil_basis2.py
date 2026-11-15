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
oil_tokens = set(m['token'] for m in oil)

# family-scoped rules-text basis
cnt = collections.Counter()
monthly_by_basis = collections.Counter()
for e in U:
    for m in e.get('markets', []):
        if m.get('clobTokenIds') not in oil_tokens and m.get('token') not in oil_tokens:
            pass
    # fall back: membership by slug
oil_slugs = set(m['slug'] for m in oil)
for e in U:
    for m in e.get('markets', []):
        if m.get('slug') in oil_slugs:
            d = m.get('description') or ''
            if 'ICE Futures Europe' in d or 'Pyth' in d:
                cnt['Pyth/ICE'] += 1
            elif 'CME' in d:
                cnt['CME'] += 1
            else:
                cnt['no-price-source'] += 1
print('oil family legs by rules-text basis:', dict(cnt), 'sum', sum(cnt.values()))

# strike grids + creation batches for the 12 monthly ladder events
print('\n%-56s %5s %5s %5s %-22s %s' % ('event', 'legs', 'batch', 'strikes', 'strike grid', 'basis'))
for e in U:
    t = e.get('title') or ''
    monthly = (t.startswith('What will WTI Crude Oil (WTI) hit in')
               or t.startswith('Will Crude Oil (CL) hit__ by end of')
               or t.startswith('What will Crude Oil (CL) settle at in'))
    if not monthly:
        continue
    legs = e.get('markets', [])
    d = (legs[0].get('description') or '') if legs else ''
    basis = 'ICE/Pyth' if ('ICE Futures Europe' in d or 'Pyth' in d) else ('CME' if 'CME' in d else 'other')
    ks, batches = [], collections.Counter()
    for m in legs:
        q = m.get('question', '')
        km = re.search(r'\$\s*([0-9]+)', q)
        if km:
            ks.append(int(km.group(1)))
        batches[(m.get('createdAt') or '')[:10]] += 1
    ks_sorted = sorted(set(ks))
    steps = sorted(set(b - a for a, b in zip(ks_sorted, ks_sorted[1:])))
    print('%-56s %5d %5d %5d %-22s %s' % (t[:56], len(legs), len(batches), len(ks_sorted),
                                          f'{ks_sorted[0]}-{ks_sorted[-1]} steps{steps}', basis))

# per-family resolutionSource field counts restricted to oil
print('\noil resolutionSource field counts:')
print(collections.Counter(m.get('res') for m in oil).most_common())
