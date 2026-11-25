"""Estimate the recall of the title-only service-pricing scan.

The first pass (`research/raw/service_contract_scan.py`) decided whether an
event was "service priced" from its **title** alone, even though the Gamma
search payload also carries the description, the tags and the resolution
source. A negative result quoted in the paper therefore needs a stated recall
bound rather than an assumption.

This script re-runs the same 24 queries **without** the volume filter and
applies three detectors to each event:

1. ``title``      — the original vocabulary, applied to the title (reproduces
   the first pass);
2. ``description`` — the same vocabulary, applied to the description text;
3. ``environmental_price`` — an environmental noun (carbon, emissions,
   biodiversity, wetland, water, ...) next to a price word, in title *or*
   description. This is the detector that matters for the claim: a contract
   whose payoff is the *price* of an environmental good, however it is worded.

Every event flagged by any detector is written out for manual audit; the
answer to "does the platform price ecosystem services" is decided by reading
that list, not by the regex.

Output: ``research/raw/service_contract_recall.json``.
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

QUERIES = [
    # service credits / offsets
    "carbon credit",
    "carbon offset",
    "emissions offset",
    "biodiversity credit",
    "wetland credit",
    "mangrove credit",
    "forest carbon credit",
    "soil carbon",
    "carbon market",
    # payments for ecosystem services
    "ecosystem service",
    "payments for ecosystem services",
    "environmental service",
    "conservation payment",
    # tradable rights
    "water right",
    "water rights",
    "hail insurance",
    "weather derivative",
    # prices of environmental goods
    "emissions price",
    "carbon price",
    "carbon tax",
    "cap and trade",
    "allowance price",
    "electricity price",
    "natural gas price",
]

# Same vocabulary as the first pass, applied to the title.
PRICE_WORDS = re.compile(
    r"\b(price|priced|pricing|cost|costs|level|levels|rate|rates|per (?:ton|mwh|kwh|bushel|acre|kg)|"
    r"how much|what will .* (?:cost|be worth)|value of)\b",
    re.IGNORECASE,
)
SERVICE_WORDS = re.compile(
    r"\b(credit|certificate|offset|allowance|quota|cap|permit|right|rights|"
    r"payment|payments|subsid|insurance|derivative|reserve|unit)\b",
    re.IGNORECASE,
)

# Environmental nouns that would make a price contract relevant to this study.
ENV_WORDS = re.compile(
    r"\b(carbon|co2|co₂|emission|emissions|greenhouse|ghg|biodiversity|wetland|mangrove|"
    r"forest|forestry|hammock|habitat|reef|water|watershed|air quality|pollution|"
    r"renewable|solar|wind|environmental|ecosystem|conservation|sustainab|"
    r"ecological|climate|carbon capture|offset|credit)\b",
    re.IGNORECASE,
)


def search(query: str) -> list[dict]:
    url = "https://gamma-api.polymarket.com/public-search?" + urllib.parse.urlencode(
        {"q": query, "limit_per_type": 50}
    )
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    with OPENER.open(request, timeout=45) as response:
        payload = json.loads(response.read().decode("utf-8"))
    events = payload.get("events") or []
    return events if isinstance(events, list) else []


def number(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def snippet(text: str, words: re.Pattern, width: int = 220) -> str:
    match = words.search(text or "")
    if not match:
        return (text or "")[:width].replace("\n", " ")
    start = max(0, match.start() - width // 2)
    return (text or "")[start : start + width].replace("\n", " ")


def main() -> None:
    seen: dict[str, dict] = {}
    per_query = []
    for query in QUERIES:
        events = search(query)
        per_query.append({"query": query, "events": len(events)})
        for event in events:
            slug = event.get("slug") or event.get("id")
            if slug not in seen:
                seen[slug] = event

    events = list(seen.values())
    flagged = []
    counts = {
        "title_price_and_service": 0,
        "description_price_and_service": 0,
        "environmental_price": 0,
    }
    low_volume_events = 0
    for event in events:
        title = event.get("title") or ""
        description = event.get("description") or ""
        volume = number(event.get("volume"))
        if volume < 1000:
            low_volume_events += 1
        title_hit = bool(PRICE_WORDS.search(title) and SERVICE_WORDS.search(title))
        description_hit = bool(
            PRICE_WORDS.search(description) and SERVICE_WORDS.search(description)
        )
        env_price = bool(
            ENV_WORDS.search(title + " " + description) and PRICE_WORDS.search(title + " " + description)
        )
        counts["title_price_and_service"] += int(title_hit)
        counts["description_price_and_service"] += int(description_hit)
        counts["environmental_price"] += int(env_price)
        if title_hit or description_hit or env_price:
            flagged.append(
                {
                    "slug": event.get("slug"),
                    "title": title,
                    "volume_usd": volume,
                    "tags": event.get("tags"),
                    "flags": {
                        "title_price_and_service": title_hit,
                        "description_price_and_service": description_hit,
                        "environmental_price": env_price,
                    },
                    "description_snippet": snippet(description, PRICE_WORDS),
                }
            )

    flagged.sort(key=lambda row: -row["volume_usd"])
    out = {
        "generated_at": "2026-11-26",
        "proxy": PROXY,
        "queries": len(QUERIES),
        "per_query": per_query,
        "events_unique": len(events),
        "events_below_volume_1000": low_volume_events,
        "detector_counts": counts,
        "flagged_events": flagged,
        "note": (
            "Every event flagged here is listed for manual audit; the regex "
            "detectors only decide what gets read, not whether a contract "
            "prices an ecosystem service."
        ),
    }
    path = os.path.join(RAW, "service_contract_recall.json")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(out, handle, ensure_ascii=False, indent=1)
    print(f"wrote {path}")
    print(f"events {len(events)} (below $1k: {low_volume_events})")
    for key, value in counts.items():
        print(f"  {key:34s} {value}")
    print(f"flagged for manual audit: {len(flagged)}")


if __name__ == "__main__":
    main()
