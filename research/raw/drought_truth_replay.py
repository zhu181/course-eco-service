"""Replay the settlement of the U.S. drought contract families.

Three families are covered, all settled on U.S. Drought Monitor (USDM) releases:

* ``states_d4_count``  - "How many states will be in D4 - week of <date>?"
  Truth: number of coterminous states (48) whose D4 percent area is at least
  0.05 % in the USDM release of that week.
* ``crop_share``       - "Percent of <crop> in drought - week of <date>?" and
  "What percent of U.S. <crop> production area will be in drought?"
  Truth: the cumulative D1-D4 share of national <crop> area/inventory reported
  in the USDM agricultural table for that week, rounded to the nearest integer.
* ``state_d4_reach``   - "Will <state> reach D4 (Exceptional Drought) by <date>?"
  Truth: whether the state's D4 percent area reached 0.05 % or more in any
  USDM release up to and including that date.

Both truth endpoints are machine-readable:

* ``/DmData/DataTables.aspx/ReturnTabularDMAreaPercent_state``  (state table)
* ``https://agindrought.unl.edu/Home.aspx/ReturnCropData2020``   (crop table)

Run:  python research/raw/drought_truth_replay.py [--no-prices]
"""
from __future__ import annotations

import argparse
import csv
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
JSON_HEADERS = {
    "User-Agent": UA,
    "X-Requested-With": "XMLHttpRequest",
    "Content-Type": "application/json; charset=utf-8",
}
PAUSE = 0.25

# FIPS codes of the 48 coterminous states (all states except Alaska and Hawaii).
STATE_FIPS: dict[str, str] = {
    "01": "Alabama", "04": "Arizona", "05": "Arkansas", "06": "California",
    "08": "Colorado", "09": "Connecticut", "10": "Delaware", "12": "Florida",
    "13": "Georgia", "16": "Idaho", "17": "Illinois", "18": "Indiana",
    "19": "Iowa", "20": "Kansas", "21": "Kentucky", "22": "Louisiana",
    "23": "Maine", "24": "Maryland", "25": "Massachusetts", "26": "Michigan",
    "27": "Minnesota", "28": "Mississippi", "29": "Missouri", "30": "Montana",
    "31": "Nebraska", "32": "Nevada", "33": "New Hampshire", "34": "New Jersey",
    "35": "New Mexico", "36": "New York", "37": "North Carolina",
    "38": "North Dakota", "39": "Ohio", "40": "Oklahoma", "41": "Oregon",
    "42": "Pennsylvania", "44": "Rhode Island", "45": "South Carolina",
    "46": "South Dakota", "47": "Tennessee", "48": "Texas", "49": "Utah",
    "50": "Vermont", "51": "Virginia", "53": "Washington",
    "54": "West Virginia", "55": "Wisconsin", "56": "Wyoming",
}
COTERM = sorted(STATE_FIPS)
CROP_TYPES = {
    "cattle": "cattle",
    "corn": "corn",
    "hay": "hay",
    "hogs": "hogs",
    "milk cows": "milk cows",
    "soybeans": "soybeans",
    "winter wheat": "winter wheat",
    "cotton": "cotton",
}
FAMILY_FILES = [
    "research/raw/disaster_family_legs_20261126.json",
    "research/raw/disaster_family_legs_search_20261126.json",
    "research/raw/disaster_family_legs_wide_20261126.json",
]
INF = float("inf")


# ---------------------------------------------------------------------------
# fetch helpers
# ---------------------------------------------------------------------------
def get(url: str, tries: int = 4) -> Any:
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers=JSON_HEADERS)
            with OPENER.open(req, timeout=90) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception:  # noqa: BLE001
            if attempt == tries - 1:
                raise
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError("unreachable")


def gamma_event(slug: str) -> dict[str, Any] | None:
    events = get(f"https://gamma-api.polymarket.com/events?slug={urllib.parse.quote(slug)}")
    return events[0] if events else None


def price_history(token: str) -> list[dict[str, float]]:
    url = (
        "https://clob.polymarket.com/prices-history?"
        + urllib.parse.urlencode({"market": token, "interval": "max", "fidelity": 1440})
    )
    return get(url).get("history", [])


def last_price_before(history: list[dict[str, float]], cutoff: int) -> float | None:
    best = None
    for point in history:
        if point["t"] < cutoff:
            best = point["p"]
    return best


# ---------------------------------------------------------------------------
# truth sources
# ---------------------------------------------------------------------------
def usdm_state_series(fips: str) -> list[dict[str, Any]]:
    url = (
        "https://droughtmonitor.unl.edu/DmData/DataTables.aspx/ReturnTabularDMAreaPercent_state?"
        + urllib.parse.urlencode({"area": f"'{fips}'", "statstype": "'1'", "diff": "'0'"})
    )
    return get(url).get("d", [])


def ag_crop_series(crop: str) -> list[dict[str, Any]]:
    url = (
        "https://agindrought.unl.edu/Home.aspx/ReturnCropData2020?"
        + urllib.parse.urlencode(
            {"ctype": f'"{crop}"', "ltype": '"national"', "loc": '"United States"'}
        )
    )
    return get(url).get("d", [])


# ---------------------------------------------------------------------------
# bracket parsing
# ---------------------------------------------------------------------------
Bracket = tuple[float, float, bool]  # (lower, upper, upper inclusive)


def parse_bracket(text: str) -> Bracket:
    """Parse one bracket phrase such as '1-2 states', '10+', 'Under 15%'."""
    cleaned = text.strip().lower().replace("%", "")
    if "under" in cleaned:
        value = float(re.sub(r"[^0-9.]", "", cleaned))
        return (0.0, value, False)
    if "or more" in cleaned or "+" in cleaned:
        value = float(re.sub(r"[^0-9.]", "", cleaned))
        return (value, INF, True)
    numbers = re.findall(r"[0-9.]+", cleaned)
    if len(numbers) >= 2:
        return (float(numbers[0]), float(numbers[1]), True)
    if numbers:
        value = float(numbers[0])
        return (value, value, True)
    raise ValueError(f"unparsed bracket: {text!r}")


def event_brackets(description: str) -> list[Bracket]:
    match = re.search(r"Brackets:\s*([^\n.]+)\.", description or "")
    if not match:
        return []
    parts = [p.strip() for p in match.group(1).split("/") if p.strip()]
    return [parse_bracket(p) for p in parts]


def question_bracket(question: str) -> Bracket | None:
    """Read the bracket a market question is about."""
    q = question.lower()
    q = re.sub(r"\bd\d(?:\s*-\s*d?\d)?\b", " ", q)  # drop 'D1' / 'D1-D4' severity labels
    q = q.replace("%", " ")
    if "no states" in q:
        return (0.0, 0.0, True)
    span = re.search(r"(\d+)\s*(?:-|to)\s*(\d+)", q)
    if span:
        return (float(span.group(1)), float(span.group(2)), True)
    more = re.search(r"(\d+)\s*or more", q)
    if more:
        return (float(more.group(1)), INF, True)
    under = re.search(r"under\s*(\d+)", q)
    if under:
        return (0.0, float(under.group(1)), False)
    return None


def format_bracket(bracket: Bracket | None) -> str:
    if bracket is None:
        return ""
    low, high, inclusive = bracket
    if high == INF:
        return f"[{low:g}, inf)"
    return f"[{low:g}, {high:g}]" if inclusive else f"[{low:g}, {high:g})"


def in_bracket(value: float, bracket: Bracket) -> bool:
    low, high, inclusive = bracket
    if value < low:
        return False
    if high == INF:
        return True
    return value <= high if inclusive else value < high


# ---------------------------------------------------------------------------
# event discovery
# ---------------------------------------------------------------------------
def collect_events() -> list[dict[str, Any]]:
    """Pick the drought families of interest out of the leg-level census files."""
    found: dict[str, dict[str, Any]] = {}
    for path in FAMILY_FILES:
        file = Path(path)
        if not file.exists():
            continue
        data = json.loads(file.read_text(encoding="utf-8"))

        def walk(node: Any) -> None:
            if isinstance(node, dict):
                if "event_title" in node and "legs" in node:
                    title = node["event_title"]
                    family = None
                    if title.startswith("How many states will be in D4"):
                        family = "states_d4_count"
                    elif title.startswith("Percent of ") and "drought" in title:
                        family = "crop_share"
                    elif title.startswith("What percent of U.S."):
                        family = "crop_share"
                    elif "reach D4" in title:
                        family = "state_d4_reach"
                    if family:
                        slug = node["legs"][0].get("event_slug")
                        if slug and slug not in found:
                            found[slug] = {
                                "event_slug": slug,
                                "event_title": title,
                                "family": family,
                                "legs": node["legs"],
                                "negRisk": node["legs"][0].get("negRisk"),
                                "volume": sum(float(l.get("volume") or 0) for l in node["legs"]),
                            }
                for value in node.values():
                    walk(value)
            elif isinstance(node, list):
                for value in node:
                    walk(value)

        walk(data)
    return sorted(found.values(), key=lambda e: (e["family"], e["event_title"]))


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", default="research/raw")
    parser.add_argument("--no-prices", action="store_true")
    args = parser.parse_args()

    events = collect_events()
    print(f"drought events to replay: {len(events)}")

    cache_path = Path(args.out_dir) / "drought_truth_cache.json"
    cache: dict[str, Any] = {}
    if cache_path.exists():
        cache = json.loads(cache_path.read_text(encoding="utf-8"))

    print("fetching USDM state series ...")
    state_series: dict[str, list[dict[str, Any]]] = {}
    for fips in COTERM:
        key = f"state:{fips}"
        if key not in cache:
            cache[key] = usdm_state_series(fips)
            time.sleep(PAUSE)
        state_series[fips] = cache[key]
    print("fetching agindrought crop series ...")
    crop_series: dict[str, list[dict[str, Any]]] = {}
    for crop in sorted(set(CROP_TYPES.values())):
        key = f"crop:{crop}"
        if key not in cache:
            cache[key] = ag_crop_series(crop)
            time.sleep(PAUSE)
        crop_series[crop] = cache[key]
    cache_path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")

    def state_d4(fips: str, date: str) -> float | None:
        for row in state_series.get(fips, []):
            if row.get("Date") == date:
                try:
                    return float(row.get("D4"))
                except (TypeError, ValueError):
                    return None
        return None

    def states_in_d4(date: str) -> tuple[int, list[str]]:
        hits = []
        for fips in COTERM:
            value = state_d4(fips, date)
            if value is not None and value >= 0.05:
                hits.append(STATE_FIPS.get(fips, fips))
        return len(hits), hits

    def crop_d1(crop: str, date: str) -> float | None:
        for row in crop_series.get(crop, []):
            if row.get("Date") == date:
                value = row.get("D1")
                return float(value) if value is not None else None
        return None

    rows: list[dict[str, Any]] = []
    for event in events:
        title = event["event_title"]
        gamma = gamma_event(event["event_slug"])
        time.sleep(PAUSE)
        if not gamma:
            print(f"  !! no gamma event for {title}")
            continue
        description = re.sub(r"<[^>]+>", " ", gamma.get("description") or "")
        brackets = event_brackets(description)
        week = ""
        match = re.search(r"week of ([A-Z][a-z]+ \d{1,2}, \d{4})", title)
        if match:
            week = datetime.strptime(match.group(1), "%B %d, %Y").date().isoformat()
        else:
            match = re.search(r"week of ([A-Z][a-z]+ \d{1,2})\b", title)
            if match:
                parsed = datetime.strptime(f"{match.group(1)} 2026", "%B %d %Y")
                week = parsed.date().isoformat()
        crop = ""
        crop_match = re.search(r"Percent of ([A-Za-z ]+?) in drought", title)
        if crop_match:
            crop = crop_match.group(1).strip().lower()
        else:
            crop_match = re.search(
                r"What percent of U\.S\. ([a-z ]+?) (?:production area|inventory area)", title
            )
            if crop_match:
                crop = crop_match.group(1).strip().lower()

        truth_value: float | None = None
        truth_note = ""
        if event["family"] == "states_d4_count" and week:
            count, hits = states_in_d4(week)
            truth_value = float(count)
            truth_note = "; ".join(hits)
        elif event["family"] == "crop_share" and week and crop in CROP_TYPES:
            raw = crop_d1(CROP_TYPES[crop], week)
            truth_value = None if raw is None else float(round(raw))
            truth_note = f"D1-D4 raw {raw}"
        elif event["family"] == "state_d4_reach":
            state_match = re.search(r"Will ([A-Za-z ]+?) reach D4", title)
            reach_match = re.search(r"by ([A-Z][a-z]+ \d{1,2}, \d{4})", title)
            if state_match and reach_match:
                end = datetime.strptime(reach_match.group(1), "%B %d, %Y").date().isoformat()
                name = state_match.group(1).strip()
                fips = next((f for f, n in STATE_FIPS.items() if n == name), None)
                if fips:
                    first_hit = ""
                    reached = False
                    for row in state_series.get(fips, []):
                        if row.get("Date", "") <= end:
                            try:
                                if float(row.get("D4")) >= 0.05:
                                    reached = True
                                    first_hit = row.get("Date", "")
                                    break
                            except (TypeError, ValueError):
                                continue
                    truth_value = 1.0 if reached else 0.0
                    truth_note = f"first hit {first_hit}"

        winner = None
        winner_question = ""
        winner_index = -1
        winner_group_item = ""
        for index, market in enumerate(gamma.get("markets", [])):
            prices = market.get("outcomePrices") or []
            if isinstance(prices, str):
                try:
                    prices = json.loads(prices)
                except json.JSONDecodeError:
                    prices = []
            if prices and str(prices[0]) in {"1", "1.0"}:
                winner = market
                winner_question = market.get("question", "")
                winner_group_item = market.get("groupItemTitle") or ""
                winner_index = index
                break
        winner_bracket = None
        if winner_group_item:
            try:
                winner_bracket = parse_bracket(winner_group_item)
            except ValueError:
                winner_bracket = None
        if winner_bracket is None:
            winner_bracket = question_bracket(winner_question)
        if winner_bracket is None and brackets and 0 <= winner_index < len(brackets):
            # markets and the description bracket list are published in the same order
            winner_bracket = brackets[winner_index]
        truth_in_winner = None
        if truth_value is not None and winner_bracket:
            truth_in_winner = in_bracket(truth_value, winner_bracket)
        elif truth_value is not None and event["family"] == "state_d4_reach":
            truth_in_winner = truth_value >= 1.0

        last_price = None
        if not args.no_prices and winner:
            tokens = winner.get("clobTokenIds")
            if isinstance(tokens, str):
                tokens = json.loads(tokens)
            if tokens:
                history = price_history(tokens[0])
                time.sleep(PAUSE)
                cutoff = int(
                    datetime.fromisoformat(winner["endDate"].replace("Z", "+00:00")).timestamp()
                )
                last_price = last_price_before(history, cutoff)

        rows.append(
            {
                "family": event["family"],
                "event_title": title,
                "event_slug": event["event_slug"],
                "week": week,
                "crop": crop,
                "negRisk": event["negRisk"],
                "volume": round(event["volume"], 2),
                "legs": len(gamma.get("markets", [])),
                "winner_question": winner_question,
                "winner_group_item": winner_group_item,
                "winner_bracket": format_bracket(winner_bracket),
                "truth_value": truth_value,
                "truth_note": truth_note,
                "truth_in_winner_bucket": truth_in_winner,
                "last_price_before_settlement": last_price,
            }
        )
        print(
            f"  {event['family']:16s} {title[:58]:58s} truth={truth_value} "
            f"winner={winner_question[:44]!r} match={truth_in_winner} p={last_price}"
        )

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "drought_truth_replay.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    summary: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ"),
        "events": len(rows),
        "by_family": {},
        "truth_sources": {
            "usdm_state": "https://droughtmonitor.unl.edu/DmData/DataTables.aspx/ReturnTabularDMAreaPercent_state",
            "agindrought": "https://agindrought.unl.edu/Home.aspx/ReturnCropData2020",
        },
        "caveats": [
            "USDM and agindrought series are the current (possibly revised) publications; "
            "the contracts settle on the first published release of each week.",
            "State D4 threshold 0.05 % and the 48 coterminous states follow the contract rule text.",
        ],
        "rows": rows,
    }
    for row in rows:
        bucket = summary["by_family"].setdefault(
            row["family"], {"events": 0, "match": 0, "mismatch": 0, "unknown": 0}
        )
        bucket["events"] += 1
        if row["truth_in_winner_bucket"] is None:
            bucket["unknown"] += 1
        elif row["truth_in_winner_bucket"]:
            bucket["match"] += 1
        else:
            bucket["mismatch"] += 1
    (out_dir / "drought_truth_replay_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(json.dumps(summary["by_family"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
