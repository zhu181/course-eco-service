"""Exhaustive census of the platform's monthly oil settlement-bracket ladders.

The 2026-11-15 re-check used Gamma free-text search, which returns at most a
page per query and therefore may miss older bracket months. This script crawls
the Gamma event lists of the oil tags instead (tag 309 "Oil", tag 250
"crude-oil"), paginating until the server stops returning new events, and then
resolves the winning leg of every closed monthly bracket ladder and checks it
against the public FRED DCOILWTICO daily series.

Run with the VPN up:  .venv\\Scripts\\python.exe research/raw/oil_bracket_census2.py

Output: research/raw/oil_bracket_census2.json
"""

from __future__ import annotations

import csv
import json
import re
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
GAMMA = "https://gamma-api.polymarket.com"
UA = "course-eco-service-research/0.1 (+course project; contact: repository owner)"
PAGE = 50

TAGS = [309, 250, 404]  # Oil, crude-oil, energy
MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11,
    "december": 12,
}
BRACKET_RE = re.compile(r"settle at in (?P<mon>[A-Z][a-z]+)\?$", re.IGNORECASE)
TOLERANCE_USD = 5.0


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
            url = (
                f"{GAMMA}/events?tag_id={tag_id}&closed={closed}"
                f"&limit={PAGE}&offset={offset}"
            )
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


def parse_bracket(text: str | None) -> tuple[float, float] | None:
    if not text:
        return None
    cleaned = text.replace("$", "").replace(",", "").strip()
    m = re.fullmatch(r"<\s*([\d.]+)", cleaned)
    if m:
        return (-1e9, float(m.group(1)))
    m = re.fullmatch(r">\s*([\d.]+)", cleaned)
    if m:
        return (float(m.group(1)), 1e9)
    m = re.fullmatch(r"([\d.]+)\s*\+", cleaned)
    if m:
        return (float(m.group(1)), 1e9)
    m = re.fullmatch(r"([\d.]+)\s*[-–]\s*([\d.]+)", cleaned)
    if m:
        return (float(m.group(1)), float(m.group(2)))
    return None


def read_reference() -> dict[str, dict]:
    reference: dict[str, dict] = defaultdict(dict)
    path = REPO / "research/raw/fred_dcoilwtico_daily.csv"
    if not path.exists():
        return {}
    monthly: dict[str, list[float]] = defaultdict(list)
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            date = (row.get("observation_date") or row.get("DATE") or "")[:7]
            raw = row.get("DCOILWTICO") or ""
            if not date or not raw:
                continue
            try:
                monthly[date].append(float(raw))
            except ValueError:
                continue
    for date, values in monthly.items():
        reference[date].update(
            {
                "fred_month_avg": round(sum(values) / len(values), 4),
                "fred_month_max": max(values),
                "fred_month_min": min(values),
                "fred_month_last": values[-1],
                "fred_n_days": len(values),
            }
        )
    return dict(reference)


def winner_of(event: dict) -> tuple[str | None, tuple[float, float] | None]:
    """Return (leg label, bounds) of the settled winning leg of a bracket."""
    for market in event.get("markets") or []:
        if not isinstance(market, dict):
            continue
        prices = market.get("outcomePrices")
        if isinstance(prices, str):
            try:
                prices = json.loads(prices)
            except json.JSONDecodeError:
                prices = []
        if not prices:
            continue
        try:
            yes = float(prices[0])
        except (TypeError, ValueError, IndexError):
            continue
        label = market.get("groupItemTitle") or market.get("question") or ""
        if yes >= 0.99:
            bounds = parse_bracket(label)
            if bounds:
                return label, bounds
    return None, None


def main() -> None:
    reference = read_reference()
    all_events: dict[int, dict] = {}
    per_tag: dict[str, int] = {}
    for tag in TAGS:
        events = crawl_tag(tag)
        per_tag[str(tag)] = len(events)
        for event in events:
            all_events[int(event["id"])] = event
        print(f"tag {tag}: {len(events)} events")

    brackets: list[dict] = []
    for event in all_events.values():
        title = event.get("title") or ""
        m = BRACKET_RE.search(title)
        if not m:
            continue
        month = MONTHS.get(m.group("mon").lower())
        if not month:
            continue
        year = (event.get("endDate") or "")[:4]
        label, bounds = winner_of(event)
        ref = reference.get(f"{year}-{month:02d}", {})
        row = {
            "event_id": event.get("id"),
            "title": title,
            "month": f"{year}-{month:02d}",
            "closed": event.get("closed"),
            "winner_label": label,
            "winner_bounds": list(bounds) if bounds else None,
            "reference": ref,
            "tags": [t.get("slug") for t in (event.get("tags") or []) if isinstance(t, dict)],
        }
        if bounds and ref:
            last = ref.get("fred_month_last")
            if last is not None:
                inside = bounds[0] < last <= bounds[1]
                row["inside_bracket"] = bool(inside)
                row["distance_to_bound"] = (
                    round(min(abs(last - bounds[0]), abs(last - bounds[1])), 4)
                )
                row["verdict"] = (
                    "consistent" if inside else
                    ("consistent_within_basis" if row["distance_to_bound"] <= TOLERANCE_USD
                     else "inconsistent")
                )
        brackets.append(row)

    brackets.sort(key=lambda r: (r["month"], str(r.get("title"))))
    months = sorted({r["month"] for r in brackets})
    closed_months = sorted({r["month"] for r in brackets if r.get("closed")})
    summary = {
        "events_crawled": len(all_events),
        "events_per_tag": per_tag,
        "bracket_events": len(brackets),
        "bracket_months": months,
        "closed_bracket_months": closed_months,
        "n_closed_bracket_months": len(closed_months),
        "consistent": sum(1 for r in brackets if r.get("verdict") == "consistent"),
        "consistent_within_basis": sum(
            1 for r in brackets if r.get("verdict") == "consistent_within_basis"
        ),
        "inconsistent": sum(1 for r in brackets if r.get("verdict") == "inconsistent"),
        "not_closed": sum(1 for r in brackets if r.get("verdict") is None),
    }
    out = {"summary": summary, "brackets": brackets}
    path = REPO / "research/raw/oil_bracket_census2.json"
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    for row in brackets:
        print(
            f"  {row['month']} {row.get('winner_label')} closed={row.get('closed')} "
            f"verdict={row.get('verdict')} last={row['reference'].get('fred_month_last')}"
        )


if __name__ == "__main__":
    main()
