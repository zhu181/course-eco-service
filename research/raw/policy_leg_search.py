"""Search the platform for a policy-contract leg (carbon price / allowance markets).

Phase 2 closed the "no policy contract leg" gap by making the shadow price a
function of an external policy tier. Before calling that the only option, this
script checks whether the platform itself carries a carbon-price or
carbon-policy ladder that could serve as the contract leg.

Run with the VPN up:  .venv\\Scripts\\python.exe research/raw/policy_leg_search.py

Output: research/raw/policy_leg_search.json
"""

from __future__ import annotations

import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
GAMMA = "https://gamma-api.polymarket.com"
UA = "course-eco-service-research/0.1 (+course project; contact: repository owner)"

QUERIES = [
    "carbon price",
    "carbon tax",
    "carbon credit",
    "carbon allowance",
    "EU ETS",
    "emissions price",
    "carbon market",
    "CO2 price",
    "carbon auction",
    "emission trading",
]

# A ladder is only useful as a policy contract if it is a *price* ladder with
# mutually exclusive strike legs; single-outcome propositions about policy
# decisions are a different object and are listed separately.
LADDER_RE = re.compile(
    r"(above|below|between|range|price|\$|per ton|per tonne|tCO2)", re.IGNORECASE
)
POLICY_RE = re.compile(
    r"(carbon|co2|emission|ets|allowance|carbon tax|carbon credit)", re.IGNORECASE
)


def get_json(url: str, retries: int = 4) -> object:
    last: Exception | None = None
    for attempt in range(retries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.loads(response.read().decode("utf-8"))
        except Exception as error:  # noqa: BLE001
            last = error
            time.sleep(2.0 * (attempt + 1))
    raise RuntimeError(f"failed to fetch {url}: {last}")


def main() -> None:
    seen: dict[str, dict] = {}
    per_query: dict[str, int] = {}
    for query in QUERIES:
        url = f"{GAMMA}/public-search?q={urllib.parse.quote(query)}&limit_per_type=100"
        payload = get_json(url)
        events = payload.get("events") or [] if isinstance(payload, dict) else []
        per_query[query] = len(events)
        for event in events:
            if isinstance(event, dict) and event.get("slug"):
                seen.setdefault(event["slug"], event)
        time.sleep(0.4)

    relevant = []
    for event in seen.values():
        title = event.get("title") or ""
        if not POLICY_RE.search(title):
            continue
        markets = [m for m in (event.get("markets") or []) if isinstance(m, dict)]
        legs = len(markets)
        relevant.append(
            {
                "title": title,
                "slug": event.get("slug"),
                "closed": event.get("closed"),
                "end": (event.get("endDate") or "")[:10],
                "legs": legs,
                "volume": sum(
                    float(m.get("volume") or 0.0) for m in markets
                ),
                "ladder_like": bool(LADDER_RE.search(title)),
                "leg_titles": [
                    (m.get("groupItemTitle") or m.get("question") or "")[:60]
                    for m in markets[:12]
                ],
            }
        )
    relevant.sort(key=lambda r: (-r["volume"], r["title"]))

    ladders = [r for r in relevant if r["ladder_like"] and r["legs"] >= 3]
    out = {
        "queries": per_query,
        "events_seen": len(seen),
        "policy_titled_events": len(relevant),
        "price_ladders_with_3plus_legs": len(ladders),
        "verdict": (
            "no carbon-price ladder found"
            if not ladders
            else f"{len(ladders)} candidate price ladder(s) found"
        ),
        "candidates": ladders,
        "all_policy_events": relevant[:80],
    }
    path = REPO / "research/raw/policy_leg_search.json"
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "all_policy_events"}, indent=2)[:2500])
    for row in relevant[:25]:
        print(f"  legs={row['legs']} vol={row['volume']:.0f} closed={row['closed']} {row['title'][:95]}")


if __name__ == "__main__":
    main()
