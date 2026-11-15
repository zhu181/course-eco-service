"""Live re-check of the platform oil ladders (phase 2, ticket 01 follow-up).

Run with the VPN up:  .venv\\Scripts\\python.exe research/raw/oil_settled_recheck.py

What it does
------------
1. Census of the live oil ladder family through the Gamma public-search API
   (monthly settlement brackets, monthly "hit" ladders, end-of-month "above"
   ladders). The raw event list is cached in research/raw/oil_events_live.json.
2. For every closed monthly ladder, resolves the winning leg from the settled
   outcomePrices.
3. Cross-checks each winner against the public monthly reference series
   (FRED DCOILWTICO daily closes; EIA RWTC monthly spot averages where the
   cached page still parses).

Output: research/raw/oil_settled_recheck.json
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

QUERIES = [
    "oil",
    "crude oil",
    "crude oil settle",
    "what will crude oil settle",
    "WTI",
    "WTI hit",
    "crude oil price",
    "oil price",
]

MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11,
    "december": 12,
}

BRACKET_RE = re.compile(r"settle at in (?P<mon>[A-Z][a-z]+)\?$", re.IGNORECASE)
TOUCH_MONTH_RE = re.compile(r"hit in (?P<mon>[A-Z][a-z]+) (?P<year>20\d\d)\?$", re.IGNORECASE)
TOUCH_END_RE = re.compile(r"hit__? ?by end of (?P<mon>[A-Z][a-z]+)\?$", re.IGNORECASE)
ABOVE_END_RE = re.compile(r"above ___ end of (?P<mon>[A-Z][a-z]+)\?$", re.IGNORECASE)

# A public spot series and a CME active-month settlement differ by the
# basis, so agreement is judged with a tolerance instead of exact equality.
TOLERANCE_USD = 5.0


def get_json(url: str, retries: int = 5) -> object:
    last: Exception | None = None
    for attempt in range(retries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.loads(response.read().decode("utf-8"))
        except Exception as error:  # noqa: BLE001 - the tunnel resets connections
            last = error
            time.sleep(2.0 * (attempt + 1))
    raise RuntimeError(f"failed to fetch {url}: {last}")


def fetch_events() -> list[dict]:
    events: dict[str, dict] = {}
    for query in QUERIES:
        url = f"{GAMMA}/public-search?q={urllib.parse.quote(query)}&limit_per_type=100"
        payload = get_json(url)
        if isinstance(payload, dict):
            for item in payload.get("events") or []:
                if isinstance(item, dict) and item.get("slug"):
                    events.setdefault(item["slug"], item)
    return list(events.values())


def classify(event: dict) -> tuple[str, str | None]:
    title = event.get("title") or ""
    match = BRACKET_RE.search(title)
    if match:
        month = MONTHS.get(match.group("mon").lower())
        if month:
            return "monthly_settle_bracket", f"{(event.get('endDate') or '')[:4]}-{month:02d}"
    match = TOUCH_MONTH_RE.search(title)
    if match:
        month = MONTHS.get(match.group("mon").lower())
        if month:
            return "monthly_touch_max", f"{match.group('year')}-{month:02d}"
    for pattern, name in ((TOUCH_END_RE, "monthly_touch_end"), (ABOVE_END_RE, "monthly_above_end")):
        match = pattern.search(title)
        if match:
            month = MONTHS.get(match.group("mon").lower())
            if month:
                return name, f"{(event.get('endDate') or '')[:4]}-{month:02d}"
    return "other", None


def event_legs(event: dict) -> list[dict]:
    legs = []
    for market in event.get("markets") or []:
        if not isinstance(market, dict):
            continue
        prices = market.get("outcomePrices")
        if isinstance(prices, str):
            try:
                prices = json.loads(prices)
            except json.JSONDecodeError:
                prices = []
        legs.append(
            {
                "group_item": market.get("groupItemTitle"),
                "question": market.get("question"),
                "outcome_prices": prices,
                "closed": market.get("closed"),
                "volume": market.get("volume"),
            }
        )
    return legs


def parse_bracket(text: str | None) -> tuple[float, float] | None:
    """Parse a bracket label such as ``$63-$70``, ``>$90``, ``$90+`` or ``<$60``."""
    if not text:
        return None
    cleaned = text.replace("$", "").replace(",", "").strip()
    match = re.fullmatch(r"<\s*([\d.]+)", cleaned)
    if match:
        return (-1e9, float(match.group(1)))
    match = re.fullmatch(r">\s*([\d.]+)", cleaned)
    if match:
        return (float(match.group(1)), 1e9)
    match = re.fullmatch(r"([\d.]+)\s*\+", cleaned)
    if match:
        return (float(match.group(1)), 1e9)
    match = re.fullmatch(r"([\d.]+)\s*[-–]\s*([\d.]+)", cleaned)
    if match:
        return (float(match.group(1)), float(match.group(2)))
    return None


def parse_touch(text: str | None) -> tuple[str, float] | None:
    """Parse a touch ladder label such as ``↑ $100`` or ``↓ $90``."""
    if not text:
        return None
    match = re.search(r"([↑↓])\s*\$?\s*([\d.]+)", text)
    if not match:
        return None
    return ("max" if match.group(1) == "↑" else "min", float(match.group(2)))


def read_reference() -> dict[str, dict]:
    reference: dict[str, dict] = defaultdict(dict)

    fred = REPO / "research/raw/fred_dcoilwtico_daily.csv"
    if fred.exists():
        monthly: dict[str, list[float]] = defaultdict(list)
        with fred.open(encoding="utf-8", newline="") as handle:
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

    rwtc = REPO / "research/raw/eia_rwtc_monthly.html"
    if rwtc.exists():
        text = rwtc.read_text(encoding="utf-8", errors="ignore")
        rows = re.findall(
            r"<td[^>]*>\s*(\d{4})\s*</td>\s*<td[^>]*>\s*([^<]+?)\s*</td>",
            text,
        )
        for year, value in rows:
            try:
                number = float(value)
            except ValueError:
                continue
            for month in range(1, 13):
                reference[f"{year}-{month:02d}"].setdefault("eia_rwtc_month", number)

    return dict(reference)


def check_bracket(bounds: tuple[float, float], ref: dict) -> tuple[str, str]:
    """Judge a settled bracket against the public series.

    The market resolves on the CME active-month settlement of the final
    trading day, so the closest public proxy is the final daily close. The
    monthly average, maximum and minimum are reported alongside it because
    they bracket the settlement value.
    """
    low, high = bounds
    values = {
        "last": ref.get("fred_month_last"),
        "avg": ref.get("fred_month_avg"),
        "max": ref.get("fred_month_max"),
        "min": ref.get("fred_month_min"),
        "eia_month": ref.get("eia_rwtc_month"),
    }
    present = {k: v for k, v in values.items() if isinstance(v, (int, float))}
    if not present:
        return "no_reference", ""
    detail = " ".join(f"{k}={v}" for k, v in present.items())
    primary = present.get("last")
    if primary is None:
        primary = present.get("avg")
    if low <= primary <= high:
        return "consistent", detail
    if low - TOLERANCE_USD <= primary <= high + TOLERANCE_USD:
        return "consistent_within_basis", detail
    if any(low <= v <= high for v in present.values()):
        return "consistent_within_basis", detail
    return "inconsistent", detail


def check_touch(touch: tuple[str, float], ref: dict) -> tuple[str, str]:
    direction, strike = touch
    value = ref.get("fred_month_max") if direction == "max" else ref.get("fred_month_min")
    if not isinstance(value, (int, float)):
        return "no_reference", ""
    ok = value >= strike - TOLERANCE_USD if direction == "max" else value <= strike + TOLERANCE_USD
    return ("consistent" if ok else "inconsistent"), f"strike={strike} fred_{direction}={value}"


def check_above_end(strike: float, ref: dict) -> tuple[str, str]:
    last = ref.get("fred_month_last")
    if not isinstance(last, (int, float)):
        return "no_reference", ""
    ok = last > strike
    return ("consistent" if ok else "inconsistent"), f"strike={strike} fred_last={last}"


def main() -> None:
    events = fetch_events()
    (REPO / "research/raw/oil_events_live.json").write_text(
        json.dumps(events, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    reference = read_reference()
    rows = []

    for event in events:
        template, month_key = classify(event)
        if month_key is None:
            continue
        legs = event_legs(event)
        winner = None
        for leg in legs:
            prices = leg["outcome_prices"]
            if isinstance(prices, list) and prices:
                try:
                    if float(prices[0]) > 0.99:
                        winner = leg
                        break
                except (TypeError, ValueError):
                    continue
        ref = reference.get(month_key, {})
        check, note = "not_settled", ""
        bounds = None
        if winner is not None:
            if template == "monthly_settle_bracket":
                bounds = parse_bracket(winner["group_item"])
                if bounds:
                    check, note = check_bracket(bounds, ref)
            elif template in ("monthly_touch_max", "monthly_touch_end"):
                touch = parse_touch(winner["group_item"])
                if touch:
                    check, note = check_touch(touch, ref)
            elif template == "monthly_above_end":
                parsed = parse_bracket(winner["group_item"])
                if parsed:
                    check, note = check_above_end(parsed[0], ref)
        rows.append(
            {
                "template": template,
                "month_key": month_key,
                "title": event.get("title"),
                "slug": event.get("slug"),
                "end_date": event.get("endDate"),
                "closed": event.get("closed"),
                "event_volume": event.get("volume"),
                "resolution_source": event.get("resolutionSource"),
                "legs": len(legs),
                "winner": winner["group_item"] if winner else None,
                "winner_question": winner["question"] if winner else None,
                "winner_volume": winner["volume"] if winner else None,
                "bracket_bounds": list(bounds) if bounds else None,
                "reference": ref,
                "check": check,
                "note": note,
            }
        )

    rows.sort(key=lambda row: (row["template"], row["month_key"]))
    brackets = [row for row in rows if row["template"] == "monthly_settle_bracket"]
    settled = [row for row in rows if row["winner"]]
    summary = {
        "events_searched": len(events),
        "monthly_ladders_seen": len(rows),
        "settled_ladders": len(settled),
        "settled_bracket_months": sum(1 for row in brackets if row["winner"]),
        "bracket_consistent": sum(
            1 for row in brackets if row["check"] in ("consistent", "consistent_within_basis")
        ),
        "bracket_inconsistent": sum(1 for row in brackets if row["check"] == "inconsistent"),
        "bracket_without_reference": sum(1 for row in brackets if row["check"] == "no_reference"),
        "other_ladder_checks": {
            check: sum(1 for row in rows if row["check"] == check)
            for check in sorted({row["check"] for row in rows})
        },
        "queries": QUERIES,
        "rows": rows,
    }
    dest = REPO / "research/raw/oil_settled_recheck.json"
    dest.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "rows"}, indent=1))
    for row in rows:
        print(
            f"{row['template']:24s} {row['month_key']} closed={row['closed']} "
            f"winner={row['winner']} check={row['check']} {row['note']}"
        )


if __name__ == "__main__":
    main()
