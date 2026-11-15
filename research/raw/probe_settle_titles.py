import json
import urllib.parse
import urllib.request

UA = "course-eco-service-research/0.1 (+course project)"
GAMMA = "https://gamma-api.polymarket.com"

queries = ["crude oil settle", "oil settle price", "what will crude oil settle", "oil"]
seen = {}
for q in queries:
    url = f"{GAMMA}/public-search?q={urllib.parse.quote(q)}&limit_per_type=100"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        payload = json.loads(r.read().decode("utf-8"))
    print("QUERY", q, "type", type(payload).__name__, "keys", list(payload)[:10] if isinstance(payload, dict) else len(payload))
    if isinstance(payload, dict):
        for key, value in payload.items():
            if isinstance(value, list):
                print("  list key", key, len(value))
                for item in value[:400]:
                    if isinstance(item, dict):
                        title = item.get("title") or ""
                        if "ettle" in title or "CL" in title or "WTI" in title or "oil" in title.lower():
                            seen[item.get("slug", title)] = (title, item.get("closed"), item.get("endDate"))
print("matches:", len(seen))
for slug, (title, closed, end) in list(seen.items())[:80]:
    print(f"{closed} | {end} | {title} | {slug}")
