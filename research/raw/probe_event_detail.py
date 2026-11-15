import json
import urllib.parse
import urllib.request

UA = "course-eco-service-research/0.1 (+course project)"
GAMMA = "https://gamma-api.polymarket.com"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


url = f"{GAMMA}/public-search?q={urllib.parse.quote('what will crude oil settle')}&limit_per_type=100"
payload = get(url)
events = payload["events"]
print("events:", len(events))
for e in events:
    print("---", e.get("slug"))
    print("keys:", sorted(e.keys()))
    print("title:", e.get("title"), "| closed:", e.get("closed"), "| end:", e.get("endDate"))
    print("markets in event:", len(e.get("markets") or []))
    for m in (e.get("markets") or [])[:3]:
        print("   mkt keys:", sorted(m.keys())[:20])
        print("   ", m.get("question"), "|", m.get("groupItemTitle"), "|", m.get("outcomePrices"), "|", m.get("closed"), "|", m.get("volume"))
    print("   resolutionSource:", e.get("resolutionSource"))
    break

slug = "cl-settle-jun-2026"
detail = get(f"{GAMMA}/events?slug={slug}")
if isinstance(detail, list) and detail:
    ev = detail[0]
    print("\nDETAIL", ev.get("slug"), ev.get("title"))
    print("markets:", len(ev.get("markets") or []))
    for m in (ev.get("markets") or []):
        print("  ", m.get("groupItemTitle"), "|", m.get("outcomePrices"), "|", m.get("closed"), "|", m.get("question"))
    print("  resolutionSource:", ev.get("resolutionSource"))
    print("  description:", (ev.get("description") or "")[:600])
