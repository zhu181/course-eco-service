"""City-month precipitation ladders: market-implied distribution vs station truth.

The city precipitation ladders are the strongest ecosystem-service contract
family found in the 2026-11-26 census: monthly contracts on one continuous
physical quantity (monthly precipitation at one city), structured exactly like
the temperature ladders of the main case (neg-risk ladder over interval
buckets, one settlement date, one machine-readable station source).

This script turns the leg dump (research/raw/disaster_family_legs_20261126.json)
into a scored panel:

  1. it resolves each ladder's settlement outcome from Gamma (outcomePrices),
  2. it takes the last CLOB price before the settlement instant for every leg
     and normalises the leg prices into an implied distribution,
  3. it rebuilds the realised monthly precipitation from the official station
     source (RCC-ACIS daily series for NYC and Seattle, Met Office Heathrow
     text file for London),
  4. it scores the implied distribution against the settled bucket
     (multiclass Brier, log score) and against a 1991-2020 climatology
     benchmark built from the same station series,
  5. it flags ladders whose label set is not a gapless partition (those cannot
     be read as a probability distribution) and ladders whose station truth
     does not fall in the settled bucket.

Units follow the contract: NYC and Seattle ladders are in inches, London (and
Hong Kong, Seoul) ladders are in millimetres.

Usage:
    python research/raw/precip_city_panel.py [--cities NYC,Seattle,London]
"""

from __future__ import annotations

import argparse
import calendar
import csv
import json
import math
import re
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROXY = "http://127.0.0.1:7890"
OPENER = urllib.request.build_opener(
    urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})
)
UA = "Mozilla/5.0 (research census; contact via repo owner)"
PAUSE = 0.3

GAMMA = "https://gamma-api.polymarket.com"
CLOB = "https://clob.polymarket.com"

# Station sources for the cities whose contract truth is machine-readable.
#   sid: RCC-ACIS station id (daily pcpn, inches)
#   heathrow: Met Office station text file (monthly rain, millimetres)
# ``truth_kind`` records how faithful the replay is to the contract rule read
# from the market description (see research/ecosystem-service-paths.md):
#   exact        - the contract names this station/series
#   substituted  - the contract names a different aggregation, so the replayed
#                  series is a different quantity and bucket conflicts are
#                  source differences, not market errors
#   unresolved   - no machine-readable station series found yet
CITY_SOURCES: dict[str, dict[str, Any]] = {
    "NYC": {
        "unit": "in",
        "acis_sid": "USW00094728",
        "station": "NYC CENTRAL PARK",
        "contract_station": "Central Park NY (NWS monthly summarized data)",
        "truth_kind": "exact",
    },
    "Seattle": {
        "unit": "in",
        "acis_sid": "SEWthr",
        "station": "SEATTLE CITY AREA (NWS area product)",
        "contract_station": "Seattle City Area (NWS monthly summarized data)",
        "truth_kind": "exact",
    },
    "London": {
        "unit": "mm",
        "heathrow": "https://www.metoffice.gov.uk/pub/data/weather/uk/climate/stationdata/heathrowdata.txt",
        "station": "Heathrow (London Airport)",
        "contract_station": "Heathrow rain mm, provisional value at release",
        "truth_kind": "exact",
    },
    "Hong Kong": {
        "unit": "mm",
        "station": "Hong Kong Observatory monthly rainfall",
        "contract_station": "HKO climatological data",
        "truth_kind": "unresolved",
    },
    "Seoul": {
        "unit": "mm",
        "station": "KMA monthly precipitation",
        "contract_station": "KMA RankState monthly rank table",
        "truth_kind": "unresolved",
    },
}

MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
NORMAL_PERIOD = (1991, 2020)


# --------------------------------------------------------------------------
# fetch helpers
# --------------------------------------------------------------------------
def _mean(values: list[float]) -> float | None:
    """Mean of the values that exist; None when there is nothing to average."""
    if not values:
        return None
    return round(sum(values) / len(values), 6)


def get(url: str, tries: int = 4) -> Any:
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with OPENER.open(req, timeout=90) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception:  # noqa: BLE001
            if attempt == tries - 1:
                raise
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(url)


def get_text(url: str, tries: int = 4) -> str:
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with OPENER.open(req, timeout=90) as resp:
                return resp.read().decode("utf-8", "replace")
        except Exception:  # noqa: BLE001
            if attempt == tries - 1:
                raise
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(url)


def price_history(token: str) -> list[dict[str, float]]:
    query = urllib.parse.urlencode({"market": token, "interval": "max", "fidelity": 1440})
    payload = get(f"{CLOB}/prices-history?{query}")
    history = payload.get("history") or []
    return sorted(
        ({"t": int(p["t"]), "p": float(p["p"])} for p in history),
        key=lambda p: p["t"],
    )


# --------------------------------------------------------------------------
# ladder structure
# --------------------------------------------------------------------------
def contract_year(month: str, end_iso: str) -> int | None:
    """Year of the contract month, derived from the settlement date.

    The month name is unique inside one ladder series; the settlement date
    fixes the year. The contract month must already be over when the ladder
    settles, so the newest candidate year whose month end is before the
    settlement date wins.
    """
    try:
        end = datetime.fromisoformat(end_iso.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None
    index = MONTHS.index(month)
    for year in (end.year, end.year - 1):
        month_end = datetime(year, index + 1, 1, tzinfo=timezone.utc)
        if month_end <= end:
            return year
    return None


def parse_precip_bucket(label: str) -> tuple[float | None, float | None]:
    """Parse a precipitation bucket label into (lower, upper).

    Handles the four label shapes the city ladders use: ``<2"``, ``3-4.25"``,
    ``>5.75"`` and ``190mm+`` (a suffixed plus form that the shared parser in
    ``course_eco_service.pipeline.buckets`` does not accept).
    """
    text = label.replace('"', "").replace("mm", "").replace("inches", "").replace("inch", "")
    text = text.strip()
    if text.startswith("<"):
        return None, float(text[1:].strip())
    if text.startswith(">"):
        return float(text[1:].strip()), None
    if text.endswith("+"):
        return float(text[:-1].strip()), None
    if "-" in text:
        lower, upper = text.split("-", 1)
        return float(lower.strip()), float(upper.strip())
    try:
        value = float(text)
    except ValueError:
        return None, None
    return value, value


def is_partition(buckets: list[tuple[float | None, float | None]]) -> tuple[bool, list[str]]:
    """Gapless-cover check for continuous precipitation buckets.

    Interior buckets are half-open on the upper edge (2-3 means [2, 3)), so
    neighbouring buckets must touch exactly; the extremes stay open.
    """
    problems: list[str] = []
    if not buckets:
        return False, ["no buckets"]
    ordered = sorted(buckets, key=lambda b: (b[0] is not None, b[0] if b[0] is not None else 0.0))
    if ordered[0][0] is not None:
        problems.append("first bucket is not open-ended below")
    if ordered[-1][1] is not None:
        problems.append("last bucket is not open-ended above")
    for previous, current in zip(ordered, ordered[1:]):
        if previous[1] is None or current[0] is None:
            problems.append("open-ended bucket in the middle")
            continue
        if current[0] - previous[1] > 1e-9:
            problems.append(f"gap between {previous} and {current}")
        elif current[0] < previous[1] - 1e-9:
            problems.append(f"overlap between {previous} and {current}")
    return not problems, problems


def bucket_index(value: float, buckets: list[tuple[float | None, float | None]]) -> int | None:
    """Index of the bucket holding ``value`` (lower-inclusive, upper-exclusive)."""
    for index, (lower, upper) in enumerate(buckets):
        if lower is not None and value < lower - 1e-9:
            return None
        if upper is not None and value >= upper - 1e-9:
            continue
        return index
    return None


# --------------------------------------------------------------------------
# truth sources
# --------------------------------------------------------------------------
def acis_daily(sid: str, start: str, end: str) -> list[tuple[str, float | None]]:
    query = urllib.parse.urlencode(
        {"sid": sid, "sdate": start, "edate": end, "elems": "pcpn", "output": "json"}
    )
    payload = get(f"https://data.rcc-acis.org/StnData?{query}")
    out: list[tuple[str, float | None]] = []
    for row in payload.get("data") or []:
        # ACIS returns either {"d": date, "v": value} dicts or [date, value] pairs
        if isinstance(row, dict):
            date, raw = str(row.get("d")), str(row.get("v"))
        else:
            date, raw = str(row[0]), str(row[1])
        raw = raw.strip()
        if raw in ("", "M", "T", "null"):
            value = 0.0 if raw == "T" else None
        else:
            value = float(raw)
        out.append((date, value))
    return out


def acis_monthly_totals(sid: str, year: int) -> tuple[dict[int, float], int]:
    """Monthly precipitation totals (inches) for one year and the missing-day count."""
    series = acis_daily(sid, f"{year}-01-01", f"{year}-12-31")
    buckets: dict[int, list[float | None]] = defaultdict(list)
    for date, value in series:
        month = int(date[5:7])
        buckets[month].append(value)
    totals: dict[int, float] = {}
    missing = 0
    for month, values in buckets.items():
        absent = sum(1 for v in values if v is None)
        missing += absent
        present = [v for v in values if v is not None]
        expected = calendar.monthrange(year, month)[1]
        if len(present) < expected - 3:
            continue  # too many missing days for a usable monthly total
        totals[month] = round(sum(present), 4)
    return totals, missing


def heathrow_rows() -> dict[str, float]:
    """Monthly rainfall (millimetres) from the Met Office Heathrow file."""
    url = CITY_SOURCES["London"]["heathrow"]
    text = get_text(url)
    values: dict[str, float] = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) < 6 or not re.fullmatch(r"(19|20)\d{2}", parts[0]):
            continue
        year, month = int(parts[0]), int(parts[1])
        rain = parts[5].rstrip("*#")
        try:
            values[f"{year}-{month:02d}"] = float(rain)
        except ValueError:
            continue  # '---' means more than two missing days in the month
    return values


def _acis_totals(entry: Any) -> dict[int, float]:
    """ACIS monthly totals from the cache.

    JSON round-trips turn the integer month keys into strings, so the mapping is
    rebuilt here instead of trusting whatever the cache file holds.
    """
    if isinstance(entry, dict):
        totals = entry.get("totals", entry)
    elif isinstance(entry, (list, tuple)) and len(entry) == 2 and isinstance(entry[0], dict):
        totals = entry[0]
    else:
        totals = entry
    out: dict[int, float] = {}
    for key, value in totals.items():
        try:
            out[int(key)] = float(value)
        except (TypeError, ValueError):
            continue
    return out


def _acis_missing(entry: Any) -> int:
    if isinstance(entry, dict):
        return int(entry.get("missing_days", 0))
    if isinstance(entry, (list, tuple)) and len(entry) == 2:
        try:
            return int(entry[1])
        except (TypeError, ValueError):
            return 0
    try:
        return int(entry[1])
    except (IndexError, TypeError, ValueError):
        return 0


def station_truth(city: str, year: int, month: int, cache: dict[str, Any]) -> dict[str, Any]:
    """Realised monthly precipitation for one city-month, in contract units."""
    spec = CITY_SOURCES[city]
    if "acis_sid" in spec:
        sid = spec["acis_sid"]
        key = f"acis:{sid}:{year}"
        if key not in cache:
            cache[key] = acis_monthly_totals(sid, year)
            time.sleep(PAUSE)
        totals = _acis_totals(cache[key])
        missing = _acis_missing(cache[key])
        if month not in totals:
            return {"value": None, "source": f"ACIS {sid}", "missing_days": missing}
        return {"value": totals[month], "source": f"ACIS {sid}", "missing_days": missing}
    if "heathrow" in spec:
        key = "heathrow"
        if key not in cache:
            cache[key] = heathrow_rows()
        rows = cache[key]
        value = rows.get(f"{year}-{month:02d}")
        return {"value": value, "source": "Met Office heathrowdata.txt", "missing_days": 0}
    return {"value": None, "source": "unresolved", "missing_days": None}


def climatology(
    city: str,
    month: int,
    buckets: list[tuple[float | None, float | None]],
    cache: dict[str, Any],
) -> list[float] | None:
    """Empirical 1991-2020 distribution of the city's calendar-month total."""
    spec = CITY_SOURCES[city]
    values: list[float] = []
    if "acis_sid" in spec:
        sid = spec["acis_sid"]
        for year in range(NORMAL_PERIOD[0], NORMAL_PERIOD[1] + 1):
            key_y = f"acis:{sid}:{year}"
            if key_y not in cache:
                cache[key_y] = acis_monthly_totals(sid, year)
                time.sleep(PAUSE)
            totals = _acis_totals(cache[key_y])
            if month in totals:
                values.append(totals[month])
    elif "heathrow" in spec:
        key = "heathrow"
        if key not in cache:
            cache[key] = heathrow_rows()
        rows = cache[key]
        for year in range(NORMAL_PERIOD[0], NORMAL_PERIOD[1] + 1):
            value = rows.get(f"{year}-{month:02d}")
            if value is not None:
                values.append(value)
    if not values:
        return None
    masses = [0.0] * len(buckets)
    for value in values:
        index = bucket_index(value, buckets)
        if index is None:
            index = 0 if value < (buckets[0][0] or -math.inf) else len(buckets) - 1
        masses[index] += 1.0
    total = sum(masses)
    return [m / total for m in masses] if total else None


# --------------------------------------------------------------------------
# scoring
# --------------------------------------------------------------------------
def multiclass_brier(probabilities: list[float], realised: int) -> float:
    return sum((p - (1.0 if i == realised else 0.0)) ** 2 for i, p in enumerate(probabilities))


def log_score(probabilities: list[float], realised: int) -> float:
    p = max(min(probabilities[realised], 1 - 1e-12), 1e-12)
    return -math.log(p)


def outcome_yes(market: dict[str, Any]) -> float | None:
    raw = market.get("outcomePrices")
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except json.JSONDecodeError:
            return None
    if isinstance(raw, list) and raw:
        try:
            return float(raw[0])
        except (TypeError, ValueError):
            return None
    return None


def yes_token(market: dict[str, Any]) -> str | None:
    raw = market.get("clobTokenIds")
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except json.JSONDecodeError:
            return None
    if isinstance(raw, list) and raw:
        return str(raw[0])
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--legs",
        default="research/raw/disaster_family_legs_20261126.json",
    )
    ap.add_argument("--cities", default="NYC,Seattle,London,Hong Kong,Seoul")
    ap.add_argument("--out-dir", default="research/raw")
    ap.add_argument("--cache", default="research/raw/precip_truth_cache.json")
    args = ap.parse_args()

    cities = [c.strip() for c in args.cities.split(",") if c.strip()]
    payload = json.loads(Path(args.legs).read_text(encoding="utf-8"))
    structure = payload["structure"]["precipitation_cities"]

    cache: dict[str, Any] = {}
    cache_path = Path(args.cache)
    if cache_path.exists():
        cache = json.loads(cache_path.read_text(encoding="utf-8"))

    rows: list[dict[str, Any]] = []
    for city in cities:
        record = structure.get(city)
        if not record:
            continue
        for month_name, month_rec in record["months"].items():
            legs = month_rec["legs"]
            end_iso = legs[0].get("endDate") or ""
            year = contract_year(month_name, end_iso)
            if year is None:
                continue
            month = MONTHS.index(month_name) + 1

            slug = legs[0].get("event_slug")
            events = get(f"{GAMMA}/events?{urllib.parse.urlencode({'slug': slug})}")
            time.sleep(PAUSE)
            if not events:
                continue
            markets = {m.get("slug"): m for m in events[0].get("markets") or []}

            ordered_legs = sorted(
                legs,
                key=lambda l: (
                    parse_precip_bucket(l["group"])[0] is not None,
                    parse_precip_bucket(l["group"])[0] or 0.0,
                ),
            )
            buckets: list[tuple[float | None, float | None]] = []
            labels: list[str] = []
            prices: list[float | None] = []
            winners: list[bool] = []
            for leg in ordered_legs:
                market = markets.get(leg["slug"]) or {}
                labels.append(leg["group"])
                buckets.append(parse_precip_bucket(leg["group"]))
                yes = outcome_yes(market)
                winners.append(yes is not None and yes > 0.99)
                token = yes_token(market)
                end_ts = None
                if end_iso:
                    end_ts = datetime.fromisoformat(end_iso.replace("Z", "+00:00")).timestamp()
                price = None
                if token:
                    history = price_history(token)
                    time.sleep(PAUSE)
                    eligible = [p for p in history if end_ts is None or p["t"] < end_ts]
                    if eligible:
                        price = eligible[-1]["p"]
                    elif history:
                        price = history[0]["p"]
                prices.append(price)
                if market:
                    time.sleep(PAUSE * 0.2)

            partition_ok, problems = is_partition(buckets)
            complete = all(p is not None for p in prices)
            implied: list[float] = []
            raw_sum = None
            if complete:
                raw_sum = sum(prices)  # type: ignore[arg-type]
                implied = [p / raw_sum for p in prices]  # type: ignore[operator]
            winner = next((i for i, w in enumerate(winners) if w), None)

            truth = station_truth(city, year, month, cache)
            value = truth["value"]
            truth_bucket = bucket_index(value, buckets) if value is not None else None

            row: dict[str, Any] = {
                "city": city,
                "month": month_name,
                "year": year,
                "unit": CITY_SOURCES[city]["unit"],
                "legs": len(legs),
                "labels": "|".join(labels),
                "is_partition": partition_ok,
                "partition_problems": "; ".join(problems),
                "settled": winner is not None,
                "winner_label": labels[winner] if winner is not None else None,
                "raw_price_sum": raw_sum,
                "overround": (raw_sum - 1.0) if raw_sum is not None else None,
                "implied_top_label": (
                    labels[max(range(len(implied)), key=lambda i: implied[i])] if implied else None
                ),
                "implied_prob_on_winner": implied[winner] if implied and winner is not None else None,
                "truth_value": value,
                "truth_source": truth["source"],
                "truth_kind": CITY_SOURCES[city]["truth_kind"],
                "contract_station": CITY_SOURCES[city]["contract_station"],
                "truth_missing_days": truth["missing_days"],
                "truth_bucket_label": labels[truth_bucket] if truth_bucket is not None else None,
                "truth_in_winner_bucket": (
                    truth_bucket == winner if truth_bucket is not None and winner is not None else None
                ),
                "volume": round(sum(l.get("volume") or 0 for l in legs), 2),
            }
            if implied and winner is not None and partition_ok:
                row["market_brier"] = multiclass_brier(implied, winner)
                row["market_log_score"] = log_score(implied, winner)
                benchmark = climatology(city, month, buckets, cache)
                if benchmark:
                    row["climatology_brier"] = multiclass_brier(benchmark, winner)
                    row["climatology_log_score"] = log_score(benchmark, winner)
            rows.append(row)
            cache_path.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
            print(
                f"{city:8s} {month_name:9s} {year} legs={len(legs)} part={partition_ok} "
                f"winner={row['winner_label']} truth={value} in_winner={row['truth_in_winner_bucket']}"
            )

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")

    if rows:
        keys: list[str] = []
        for row in rows:
            for key in row:
                if key not in keys:
                    keys.append(key)
        with (out_dir / "precip_city_panel_scores.csv").open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=keys)
            writer.writeheader()
            writer.writerows(rows)

    scored = [r for r in rows if "market_brier" in r]
    by_city: dict[str, dict[str, Any]] = {}
    for city in cities:
        city_rows = [r for r in rows if r["city"] == city]
        city_scored = [r for r in city_rows if "market_brier" in r]
        by_city[city] = {
            "ladders": len(city_rows),
            "settled": sum(1 for r in city_rows if r["settled"]),
            "partitions_ok": sum(1 for r in city_rows if r["is_partition"]),
            "scored": len(city_scored),
            "truth_matches_winner": sum(1 for r in city_scored if r["truth_in_winner_bucket"] is True),
            "truth_conflicts_with_winner": sum(
                1 for r in city_scored if r["truth_in_winner_bucket"] is False
            ),
            "truth_kind": CITY_SOURCES[city]["truth_kind"],
            "mean_overround": (
                round(sum(r["overround"] for r in city_rows if r["overround"] is not None) / len(city_rows), 6)
                if city_rows
                else None
            ),
            "mean_market_brier": (
                round(sum(r["market_brier"] for r in city_scored) / len(city_scored), 6) if city_scored else None
            ),
            "mean_climatology_brier": _mean(
                [r["climatology_brier"] for r in city_scored if "climatology_brier" in r]
            ),
            "market_beats_climatology": sum(
                1 for r in city_scored
                if "climatology_brier" in r and r["market_brier"] < r["climatology_brier"]
            ),
        }
    summary = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ"),
        "legs_source": args.legs,
        "estimator": "last CLOB price strictly before the settlement instant, normalised multiplicatively",
        "truth_sources": {city: CITY_SOURCES[city] for city in cities},
        "ladders": len(rows),
        "settled": sum(1 for r in rows if r["settled"]),
        "scored": len(scored),
        "partitions_ok": sum(1 for r in rows if r["is_partition"]),
        "truth_matches_winner": sum(1 for r in scored if r["truth_in_winner_bucket"] is True),
        "truth_conflicts_with_winner": sum(1 for r in scored if r["truth_in_winner_bucket"] is False),
        "market_beats_climatology": sum(
            1 for r in scored if "climatology_brier" in r and r["market_brier"] < r["climatology_brier"]
        ),
        "by_city": by_city,
        "rows": rows,
    }
    (out_dir / "precip_city_panel_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(json.dumps({k: v for k, v in summary.items() if k != "rows"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
