import json, re
from pathlib import Path

c = json.loads(Path("research/raw/oil_family_census3.json").read_text(encoding="utf-8"))
print({k: v for k, v in c["template_counts"].items()})

# sanity: how many "other" titles mention settle / bracket words?
import urllib.request, time
UA = "course-eco-service-research/0.1 (+course project; contact: repository owner)"

def get(url):
    r = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(r, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))

events = {}
for tag in (309, 250, 404):
    for closed in ("true", "false"):
        off = 0
        while True:
            p = get(f"https://gamma-api.polymarket.com/events?tag_id={tag}&closed={closed}&limit=50&offset={off}")
            page = p if isinstance(p, list) else p.get("events") or []
            if not page:
                break
            for e in page:
                events[int(e["id"])] = e
            if len(page) < 50:
                break
            off += 50
            time.sleep(0.3)

hits = []
for e in events.values():
    t = e.get("title") or ""
    if re.search(r"settle|bracket|range|monthly", t, re.I):
        hits.append((t, e.get("closed"), (e.get("endDate") or "")[:7], len(e.get("markets") or [])))

print("titles mentioning settle/bracket/range/monthly:", len(hits))
for t, c_, m, n in sorted(hits, key=lambda x: x[2]):
    print(f"  closed={c_} end={m} nmarkets={n} {t[:100]}")
