"""Exhaustive template census of the platform's oil-family events.

The 2026-11-15 re-check used free-text search, which can miss events. This
script crawls the Gamma event lists of the oil-related tags (309 "Oil",
250 "crude-oil", 404 "energy"), classifies every event title into a ladder
template and reports how many distinct settlement months exist per template.

Run with the VPN up:  .venv\\Scripts\\python.exe research/raw/oil_family_census3.py

Output: research/raw/oil_family_census3.json
"""

from __future__ import annotations

import json
import re
import time
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
GAMMA = "https://gamma-api.polymarket.com"
UA = "course-eco-service-research/0.1 (+course project; contact: repository owner)"
PAGE = 50
TAGS = [309, 250, 404]

TEMPLATES = [
    ("monthly_settle_bracket", re.compile(r"settle at in [A-Z][a-z]+\?$", re.IGNORECASE)),
    ("monthly_hit_max", re.compile(r"hit in [A-Z][a-z]+ \d{4}\?$", re.IGNORECASE)),
    ("monthly_hit_end", re.compile(r"hit__? ?by end of [A-Z][a-z]+\?$", re.IGNORECASE)),
    ("monthly_above_end", re.compile(r"above ___ end of [A-Z][a-z]+\?$", re.IGNORECASE)),
    ("weekly_hit", re.compile(r"hit Week of ", re.IGNORECASE)),
    ("daily_close_above", re.compile(r"closes above ___ on ", re.IGNORECASE)),
    ("daily_settle", re.compile(r"settle at on ", re.IGNORECASE)),
]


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


def crawl_tag(tag_id: int) -> list[dict]:
    events: dict[int, dict] = {}
    for closed in ("true", "false"):
        offset = 0
        while True:
            url = (f"{GAMMA}/events?tag_id={tag_id}&closed={closed}"
                   f"&limit={PAGE}&offset={offset}")
            payload = get_json(url)
            page = payload if isinstance(payload, list) else payload.get("events") or []
            if not page:
                break
            for event in page:
                if isinstance(event, dict) and event.get("id"):
                    events[int(event["id"])] = event
            if len(page) < PAGE:
                break
            offset += PAGE
            time.sleep(0.3)
    return list(events.values())


def template_of(title: str) -> str:
    for name, pattern in TEMPLATES:
        if pattern.search(title):
            return name
    return "other"


def main() -> None:
    events: dict[int, dict] = {}
    for tag in TAGS:
        for event in crawl_tag(tag):
            events[int(event["id"])] = event

    counts = Counter()
    closed_counts = Counter()
    months: dict[str, set] = defaultdict(set)
    closed_months: dict[str, set] = defaultdict(set)
    volumes: dict[str, float] = defaultdict(float)
    for event in events.values():
        title = event.get("title") or ""
        name = template_of(title)
        counts[name] += 1
        if event.get("closed"):
            closed_counts[name] += 1
        months[name].add((event.get("endDate") or "")[:7])
        if event.get("closed"):
            closed_months[name].add((event.get("endDate") or "")[:7])
        for market in event.get("markets") or []:
            if isinstance(market, dict):
                try:
                    volumes[name] += float(market.get("volume") or 0.0)
                except (TypeError, ValueError):
                    pass

    out = {
        "events_crawled": len(events),
        "tags": TAGS,
        "template_counts": dict(counts),
        "template_counts_closed": dict(closed_counts),
        "template_volume_usd": {k: round(v) for k, v in volumes.items()},
        "months_per_template": {k: sorted(v) for k, v in months.items()},
        "closed_months_per_template": {k: sorted(v) for k, v in closed_months.items()},
    }
    path = REPO / "research/raw/oil_family_census3.json"
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out["template_counts"], indent=2))
    print(json.dumps(out["template_counts_closed"], indent=2))
    for key in counts:
        print(key, "closed months:", out["closed_months_per_template"].get(key))


if __name__ == "__main__":
    main()
