"""Catalogue the high-volume disaster contracts that are not bracket ladders.

The families studied so far (temperature, precipitation, drought, earthquake
count, water level) are all **ladders**: mutually exclusive brackets over a
countable physical quantity. The contracts collected here are a different
structural type:

* **tail bundles** — one binary whose resolution rule is a disjunction of
  severe events ("any of: Cat 5 US landfall, 10kt+ meteor, VEI>=6 eruption,
  8.5+ earthquake");
* **record / monetary tails** — a binary on a *monetary* disaster aggregate
  (Climate Central's billion-dollar disaster count);
* **river stage maxima** — an intensity ladder whose resolution source is an
  instantaneous gage series;
* **price ladders** — ladders over a *price* rather than a physical count
  (the dozen-eggs family, kept here as a positive control: the platform can
  host price ladders, it just does not host them for ecosystem services).

For every contract the script records the rule text, the resolution source,
the legs with their prices, the leg-price sum, and two structural checks that
matter for any estimator:

* ``brackets_overlap`` — whether the leg brackets include both of their
  bounds (the St. Johns contract says they do, which makes the ladder
  non-exclusive and the leg-price sum an upper bound rather than a
  probability sum);
* ``has_resolution_source`` — whether the event carries a machine-readable
  resolution source at all.

Output: ``research/raw/disaster_tail_bundles.json``.
"""

from __future__ import annotations

import json
import os
import re
import urllib.parse
import urllib.request

RAW = os.path.dirname(os.path.abspath(__file__))
PROXY = "http://127.0.0.1:7890"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
OPENER = urllib.request.build_opener(
    urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})
)

TARGETS = [
    ("tail_bundle", "Natural Disaster in 2026"),
    ("tail_bundle", "Major volcano eruption"),
    ("tail_bundle", "cat 5 hurricane make US landfall"),
    ("monetary_tail", "billion-dollar weather and climate disasters in 2026"),
    ("river_stage", "Highest St. Johns River level at Cocoa"),
    ("price_ladder_control", "Price of dozen eggs"),
]

BOUND = re.compile(r"^\s*<?\s*(-?[\d.,]+)\s*(?:to|-|–)\s*(-?[\d.,]+)\s*(?:ft)?\s*$", re.IGNORECASE)
SINGLE = re.compile(r"^\s*<?\s*(-?[\d.,]+)\s*(?:ft|\$)?\s*$", re.IGNORECASE)
RANGE = re.compile(r"(-?[\d.,]+)\s*(?:to|-|–)\s*(-?[\d.,]+)", re.IGNORECASE)
BELOW = re.compile(r"^\s*(?:below|less than|under)\s*\$?(-?[\d.,]+)", re.IGNORECASE)
ABOVE = re.compile(r"^\s*(?:above|more than|or more|or above|>=?)\s*\$?(-?[\d.,]+)", re.IGNORECASE)


def get(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    with OPENER.open(request, timeout=60) as response:
        return response.read().decode("utf-8", "replace")


def search(query: str) -> list[dict]:
    url = "https://gamma-api.polymarket.com/public-search?" + urllib.parse.urlencode(
        {"q": query, "limit_per_type": 30}
    )
    payload = json.loads(get(url))
    events = payload.get("events") or []
    return events if isinstance(events, list) else []


def number(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def brackets_overlap(labels: list[str]) -> bool:
    """True when consecutive brackets share a boundary value.

    The St. Johns rule states that each bracket includes both of its listed
    bounds, so 18.49 and 18.50 are counted twice. That makes the ladder
    non-exclusive: the leg prices cannot sum to a probability sum.
    """
    intervals = []
    for label in labels:
        if not label:
            continue
        match = RANGE.search(label)
        if match:
            low, high = float(match.group(1).replace(",", "")), float(match.group(2).replace(",", ""))
            intervals.append((low, high))
            continue
        below = BELOW.match(label)
        if below:
            intervals.append((float("-inf"), float(below.group(1).replace(",", ""))))
            continue
        above = ABOVE.match(label)
        if above:
            intervals.append((float(above.group(1).replace(",", "")), float("inf")))
            continue
        single = SINGLE.match(label)
        if single:
            value = float(single.group(1).replace(",", ""))
            intervals.append((value, value))
    intervals.sort()
    for (_, high), (low, _) in zip(intervals, intervals[1:]):
        if low <= high:
            return True
    return False


def main() -> None:
    rows = []
    seen = set()
    for kind, query in TARGETS:
        for event in search(query):
            slug = event.get("slug")
            if not slug or slug in seen:
                continue
            title = event.get("title") or ""
            if kind == "price_ladder_control" and "egg" not in title.lower():
                continue
            if kind == "monetary_tail" and "billion-dollar" not in title.lower():
                continue
            if kind == "river_stage" and "St. Johns" not in title:
                continue
            if kind == "tail_bundle" and not (
                "Natural Disaster in 2026" in title
                or "volcano eruption" in title.lower()
                or "cat 5" in title.lower()
            ):
                continue
            seen.add(slug)
            markets = event.get("markets") or []
            labels = [m.get("groupItemTitle") or "" for m in markets]
            yes_prices = []
            for market in markets:
                prices = market.get("outcomePrices")
                if isinstance(prices, str):
                    try:
                        prices = json.loads(prices)
                    except json.JSONDecodeError:
                        prices = []
                if prices:
                    yes_prices.append(number(prices[0]))
            rows.append(
                {
                    "kind": kind,
                    "query": query,
                    "slug": slug,
                    "title": title,
                    "volume_usd": number(event.get("volume")),
                    "closed": event.get("closed"),
                    "end_date": event.get("endDate"),
                    "resolution_source": event.get("resolutionSource") or "",
                    "has_resolution_source": bool(event.get("resolutionSource")),
                    "description": (event.get("description") or "")[:1200],
                    "legs": [
                        {
                            "label": market.get("groupItemTitle"),
                            "yes": (market.get("outcomePrices") or [None])[0]
                            if isinstance(market.get("outcomePrices"), str)
                            else (market.get("outcomePrices") or [None])[0],
                            "bid": market.get("bestBid"),
                            "ask": market.get("bestAsk"),
                            "volume_usd": number(market.get("volume")),
                        }
                        for market in markets
                    ],
                    "n_legs": len(markets),
                    "leg_price_sum": sum(yes_prices),
                    "brackets_overlap": brackets_overlap(labels),
                    "resolution_source_in_legs": sorted(
                        {
                            m.get("resolutionSource") or ""
                            for m in markets
                            if m.get("resolutionSource")
                        }
                    ),
                }
            )

    rows.sort(key=lambda row: -row["volume_usd"])
    out = {
        "generated_at": "2026-11-26",
        "proxy": PROXY,
        "note": (
            "Structural types outside the ladder families: tail bundles, "
            "monetary tails, river-stage maxima, and one price-ladder "
            "positive control."
        ),
        "contracts": rows,
    }
    path = os.path.join(RAW, "disaster_tail_bundles.json")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(out, handle, ensure_ascii=False, indent=1)
    print(f"wrote {path} ({len(rows)} contracts)")
    for row in rows:
        print(
            f"  {row['kind']:22s} ${row['volume_usd']:>12,.0f} legs={row['n_legs']:2d} "
            f"sum={row['leg_price_sum']:.4f} overlap={row['brackets_overlap']} "
            f"src={row['has_resolution_source']} {row['title'][:58]}"
        )


if __name__ == "__main__":
    main()
