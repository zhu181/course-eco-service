import json, re
from collections import defaultdict

g = json.load(open("research/_groups.json", encoding="utf-8"))["oil_price_level"]
pat = re.compile(r"settle", re.IGNORECASE)
rows = [r for r in g if pat.search(r["title"])]
print("legs with 'settle' in title:", len(rows))
by_slug = defaultdict(list)
for r in rows:
    by_slug[r["slug"]].append(r)
print("distinct slugs:", len(by_slug))
for slug, legs in sorted(by_slug.items())[:80]:
    t = legs[0]["title"]
    print(f"  closed={legs[0]['closed']} end={legs[0]['end'][:10]} n={len(legs)} slug={slug[:70]}")
    print(f"      title={t[:110]}")
    if len(legs) > 1:
        for l in legs[:10]:
            print(f"        - {l['title'][:90]} bid={l['bestBid']} ask={l['bestAsk']} vol={l['volume']}")
