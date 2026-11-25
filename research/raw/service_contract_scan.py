"""Scan Polymarket for contracts that price ecosystem services directly.

The project's whole difficulty is that a contract price is a probability, not
a payment willingness (GLOSSARY.md: "Identifiability of WTP").  A contract on
the *price of a service* (a credit, an offset, a water right, a carbon
allowance) would carry a price rather than a probability, so it is the only
family that could attack that obstruction instead of working around it.

This script queries the public Gamma search endpoint for service-priced
vocabulary and records what comes back: event titles, tags, volume, and
whether the contract resolves on a *price* rather than on a physical event.
Nothing is scored here; the output is a census for a note.

Run:  python research/raw/service_contract_scan.py
"""
from __future__ import annotations

import json
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROXY = "http://127.0.0.1:7890"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({"http": PROXY, "https": PROXY}))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
PAUSE = 0.35
OUT_DIR = Path("research/raw")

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

# A contract is "service priced" when its own title/question asks for a price,
# a level, or a cost rather than for whether a physical event happened.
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


def search(query: str) -> list[dict[str, Any]]:
    url = "https://gamma-api.polymarket.com/public-search?" + urllib.parse.urlencode(
        {"q": query, "limit_per_type": 50}
    )
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    with OPENER.open(request, timeout=45) as response:
        payload = json.loads(response.read().decode("utf-8"))
    events = payload.get("events") or []
    return events if isinstance(events, list) else []


def main() -> None:
    out_path = OUT_DIR / "service_contract_scan_20261126.json"
    records: list[dict[str, Any]] = []
    seen: set[str] = set()
    for query in QUERIES:
        try:
            events = search(query)
        except Exception as error:  # noqa: BLE001 - census must not die on one query
            print(f"  !! {query}: {error}")
            continue
        time.sleep(PAUSE)
        kept = 0
        for event in events:
            slug = event.get("slug")
            if not slug or slug in seen:
                continue
            title = event.get("title") or ""
            tags = [t.get("label") for t in (event.get("tags") or []) if isinstance(t, dict)]
            volume = float(event.get("volume") or 0)
            if volume < 1000:
                continue
            seen.add(slug)
            kept += 1
            records.append(
                {
                    "query": query,
                    "slug": slug,
                    "title": title,
                    "tags": tags,
                    "volume": volume,
                    "liquidity": float(event.get("liquidity") or 0),
                    "closed": bool(event.get("closed")),
                    "end_date": event.get("endDate"),
                    "mentions_price": bool(PRICE_WORDS.search(title)),
                    "mentions_service": bool(SERVICE_WORDS.search(title)),
                }
            )
        print(f"  {query:34s} events={len(events):3d} kept={kept}")

    service_priced = [
        r
        for r in records
        if r["mentions_price"] and r["mentions_service"]
    ]
    summary = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ"),
        "queries": len(QUERIES),
        "events_kept": len(records),
        "service_priced_candidates": len(service_priced),
        "total_volume_usd": sum(r["volume"] for r in records),
        "note": (
            "Census only. A candidate is 'service priced' when the title asks for a "
            "price or level of a tradable environmental good (credit, allowance, "
            "right, payment); it still has to be checked for whether the contract "
            "resolves on a price index that is auditable and free."
        ),
        "records": records,
        "service_priced_candidates_detail": service_priced,
    }
    out_path.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if not isinstance(v, list)}, indent=1))
    for record in sorted(service_priced, key=lambda r: -r["volume"])[:40]:
        print(f"  ${record['volume']:12,.0f}  {record['title'][:80]}")


if __name__ == "__main__":
    main()
