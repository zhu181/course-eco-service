import json, gzip, re, collections

U = json.load(gzip.open('research/_universe.json.gz', 'rt', encoding='utf-8'))


def rows_of(slug):
    e = [x for x in U if x.get('slug') == slug][0]
    out = []
    for m in e['markets']:
        q = m.get('question', '')
        kind = 'HIGH' if '(HIGH)' in q else ('LOW' if '(LOW)' in q else '?')
        k = re.search(r'\$\s*([0-9]+)', q)
        p = json.loads(m.get('outcomePrices') or '["0","1"]')
        yes = (p[0] == '1')
        out.append((kind, int(k.group(1)) if k else None, yes, m.get('createdAt', '')[:10], q))
    return out


for slug in ['will-crude-oil-cl-hit-by-end-of-march', 'cl-hit-jun-2026']:
    print('=====', slug)
    by = collections.defaultdict(list)
    for kind, k, yes, c, q in rows_of(slug):
        by[c].append((kind, k, yes))
    for c in sorted(by):
        hi = sorted([(k, y) for kind, k, y in by[c] if kind == 'HIGH'])
        lo = sorted([(k, y) for kind, k, y in by[c] if kind == 'LOW'])
        print(' created', c, 'n=', len(by[c]))
        print('   HIGH', [(k, 'Y' if y else 'N') for k, y in hi])
        print('   LOW ', [(k, 'Y' if y else 'N') for k, y in lo])
