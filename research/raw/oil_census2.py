import json, gzip, collections, statistics

G = json.load(open('research/_groups.json', encoding='utf-8'))
T = json.load(open('research/_table.json', encoding='utf-8'))
U = json.load(gzip.open('research/_universe.json.gz', 'rt', encoding='utf-8'))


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


def spread(m):
    try:
        b, a = float(m.get('bestBid')), float(m.get('bestAsk'))
    except (TypeError, ValueError):
        return None
    if a < b:
        return None
    return round(a - b, 6)


def report(name, legs):
    sp = [s for s in (spread(m) for m in legs) if s is not None]
    op = [m for m in legs if not m.get('closed')]
    cl = [m for m in legs if m.get('closed')]
    so = [s for s in (spread(m) for m in op) if s is not None]
    sc = [s for s in (spread(m) for m in cl) if s is not None]
    print('=== %s: %d legs, %d open, %d closed' % (name, len(legs), len(op), len(cl)))
    print('  spread all    n=%d median=%.4f p90=%.4f max=%.4f  >0.03=%d'
          % (len(sp), statistics.median(sp), sorted(sp)[int(.9 * len(sp)) - 1], max(sp), sum(1 for s in sp if s > 0.03)))
    print('  spread open   n=%d median=%.4f p90=%.4f max=%.4f  >0.03=%d'
          % (len(so), statistics.median(so), sorted(so)[int(.9 * len(so)) - 1], max(so), sum(1 for s in so if s > 0.03)))
    print('  spread closed n=%d median=%.4f  >0.03=%d'
          % (len(sc), statistics.median(sc), sum(1 for s in sc if s > 0.03)))
    print('  volume=%s  open_volume=%s' % (round(sum(float(m.get('volume') or 0) for m in legs)),
                                           round(sum(float(m.get('volume') or 0) for m in op))))
    print('  liquidity=%s  open_liquidity=%s' % (round(sum(float(m.get('liquidity') or 0) for m in legs)),
                                                 round(sum(float(m.get('liquidity') or 0) for m in op))))


report('oil_price_level', oil)
report('gas_price_level', gas)

months = collections.Counter((m.get('end') or '')[:7] for m in oil)
print('\noil end-months:', dict(sorted(months.items())))
print('distinct end months:', len(months))
print('distinct event titles:', len(set(m.get('title') for m in oil)))
starts = sorted(m.get('start') for m in oil if m.get('start'))
print('earliest start:', starts[0], '| latest start:', starts[-1])

print('\nsettled leg-price sums (Gamma markets[].outcomePrices):')
for e in U:
    t = e.get('title') or ''
    if (t.startswith('What will WTI Crude Oil (WTI) hit in')
            or t.startswith('Will Crude Oil (CL) hit__ by end of')
            or t.startswith('What will Crude Oil (CL) settle at in')):
        tot, n_yes, n_price, n = 0.0, 0, 0, 0
        for m in e.get('markets', []):
            p = m.get('outcomePrices')
            if not p:
                continue
            n += 1
            pr = json.loads(p)
            if len(pr) < 2:
                continue
            n_price += 1
            tot += float(pr[0])
            if pr[0] == '1':
                n_yes += 1
        print('  %-56s legs=%3d priced=%3d yes=%3d sum=%.4f' % (t[:56], n, n_price, n_yes, tot))

oil_by_slug = {m['slug']: m for m in oil}
for slug in ['what-will-crude-oil-cl-settle-at-in-march', 'cl-settle-jun-2026']:
    ev = [e for e in U if e.get('slug') == slug][0]
    bids = asks = 0.0
    for m in ev['markets']:
        g = oil_by_slug.get(m.get('slug'))
        if g:
            bids += float(g.get('bestBid') or 0)
            asks += float(g.get('bestAsk') or 0)
    print('  book %s: sum_bid=%.3f sum_ask=%.3f' % (slug, bids, asks))

top = T['oil_price_level']['top']
ns = sorted(r['hist']['n'] for r in top)
print('\noil top-20 volume legs hist n:', ns, 'median', statistics.median(ns))
print('family med_hist_days', T['oil_price_level']['med_hist_days'], 'earliest_hist', T['oil_price_level']['earliest_hist'])
gns = sorted(r['hist']['n'] for r in T['gas_price_level']['top'])
print('gas top-20 hist n:', gns, 'median', statistics.median(gns))
print('gas med_hist_days', T['gas_price_level']['med_hist_days'], 'earliest', T['gas_price_level']['earliest_hist'])

print('\ngas monthly hit events:')
for e in U:
    t = e.get('title') or ''
    if t.startswith('What will Natural Gas (NG) hit in'):
        print('  %s | legs %d | vol %s | end %s' % (t, len(e.get('markets', [])), round(e.get('volume') or 0),
                                                   (e.get('endDate') or '')[:10]))
