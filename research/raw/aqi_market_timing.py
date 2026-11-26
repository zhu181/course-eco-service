"""Market timing analysis for the air-quality family (path G).

The four "Air Quality Index below 100 by ...?" events are nested date ladders:
the leg for date *d* resolves Yes when the region's PM2.5 daily AQI drops
below 100 somewhere in ``[July 17, d]``. The four legs therefore form a
staircase of ``P(cleared by d)``, and the market prices the *timing* of the
end of a smoke episode rather than a magnitude.

This script asks whether that timing ladder is informative:

* the settlement is reproduced from the AirNow historical archive
  (``research/raw/aqi_city_probe.py`` does the reconstruction);
* the market's implied clearing-date distribution is compared with the truth
  and with a climatological baseline built from the same archive (2019-2025
  July windows);
* the implied distribution is scored with a Brier score on the four nested
  legs and a log score on the exact-date buckets.

Outputs land in ``research/raw/aqi_market_timing/``; downloads are cached in
the git-ignored ``research/_cache/aqi_daily/`` tree.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from aqi_city_probe import (  # noqa: E402 - local module, path set above
    REGIONS,
    clearing_date,
    city_of,
    daily_pm25,
    gamma_events,
    region_max,
)

from course_eco_service.pipeline.collect import fetch_price_history, yes_token_id  # noqa: E402

LEG_DATES = ["2026-07-18", "2026-07-19", "2026-07-20", "2026-07-21"]
WINDOW_START = "2026-07-17"
BUCKETS = ["by_Jul18", "Jul19", "Jul20", "Jul21", "after_Jul21"]
CLIMATOLOGY_YEARS = list(range(2019, 2026))


def epoch(day: str) -> int:
    return int(datetime.fromisoformat(day + "T00:00:00+00:00").timestamp())


def last_price_before(history: list[dict[str, float]], cutoff: int) -> float | None:
    """Last trade strictly before ``cutoff`` (in seconds)."""
    best = None
    for point in history:
        if point["t"] < cutoff and (best is None or point["t"] > best["t"]):
            best = point
    return None if best is None else best["p"]


def pmf_from_cdf(p_by: list[float]) -> list[float]:
    """Turn P(cleared by d) into a distribution over the five buckets."""
    buckets = [p_by[0]]
    for index in range(1, len(p_by)):
        buckets.append(p_by[index] - p_by[index - 1])
    buckets.append(1.0 - p_by[-1])
    return [max(0.0, value) for value in buckets]


def truth_bucket(clearing: str | None) -> int:
    if clearing is None:
        return 4
    if clearing <= "2026-07-18":
        return 0
    if clearing == "2026-07-19":
        return 1
    if clearing == "2026-07-20":
        return 2
    return 3


def brier_legs(p_by: list[float], truth_cdf: list[int]) -> float:
    """Mean squared error on the four nested legs."""
    total = 0.0
    for index, truth in enumerate(truth_cdf):
        total += (p_by[index] - truth) ** 2
    return total / len(truth_cdf)


def log_score(pmf: list[float], bucket: int) -> float:
    return math.log(max(pmf[bucket], 1e-6))


def series_for_year(year: int, cache: Path) -> dict[str, dict[str, int]]:
    return daily_pm25(date(year, 7, 14), date(year, 7, 28), cache)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="research/raw/aqi_market_timing", type=Path)
    parser.add_argument("--cache", default="research/_cache/aqi_daily", type=Path)
    args = parser.parse_args()
    out_dir = args.out
    out_dir.mkdir(parents=True, exist_ok=True)

    # --- contracts -------------------------------------------------------
    contracts: dict[str, list[dict]] = {}
    for event in gamma_events("Air Quality Index below 100"):
        title = event.get("title") or ""
        if "Air Quality Index below 100" not in title:
            continue
        city = city_of(title)
        legs = []
        for market in event.get("markets") or []:
            prices = market.get("outcomePrices")
            if isinstance(prices, str):
                prices = json.loads(prices)
            legs.append({
                "label": market.get("groupItemTitle"),
                "yes_token": yes_token_id(market),
                "outcome_prices": prices,
                "volume": market.get("volume"),
                "endDate": market.get("endDate"),
            })
        contracts[city] = sorted(legs, key=lambda leg: leg["label"])

    # --- truth from the AirNow archive ------------------------------------
    truth: dict[str, dict[str, str | None]] = {}
    for year in [2026] + CLIMATOLOGY_YEARS:
        series = series_for_year(year, args.cache)
        for city, membership in REGIONS.items():
            for variant in ("core", "extended"):
                values = {
                    day: region_max(counties, membership[variant]) for day, counties in series.items()
                }
                legs = [f"{year}-07-18", f"{year}-07-19", f"{year}-07-20", f"{year}-07-21"]
                found = clearing_date(values, f"{year}-07-17", legs)
                truth.setdefault(city, {}).setdefault(str(year), {})[variant] = found

    # --- prices -----------------------------------------------------------
    readings = {"open": epoch(WINDOW_START)}
    for index, day in enumerate(LEG_DATES, start=1):
        readings[f"d{index}"] = epoch(day)
    readings["settle"] = epoch(LEG_DATES[-1]) + 3 * 86400

    rows = []
    for city, legs in contracts.items():
        histories = {}
        for leg in legs:
            if not leg["yes_token"]:
                continue
            histories[leg["label"]] = fetch_price_history(leg["yes_token"])

        cleared = truth[city]["2026"]["core"]
        truth_cdf = [1 if cleared and cleared <= day else 0 for day in LEG_DATES]
        bucket = truth_bucket(cleared)

        for reading, cutoff in readings.items():
            prices = []
            for leg in legs:
                history = histories.get(leg["label"]) or []
                prices.append(last_price_before(history, cutoff))
            if any(price is None for price in prices):
                priced = [price for price in prices if price is not None]
                if len(priced) < 2:
                    continue
                prices = [price if price is not None else 0.0 for price in prices]
            else:
                priced = list(prices)
            p_by = list(prices)
            pmf = pmf_from_cdf(p_by)
            rows.append({
                "city": city,
                "reading": reading,
                "cutoff": datetime.fromtimestamp(cutoff, tz=timezone.utc).isoformat(),
                "n_priced_legs": len(priced),
                "p_by_jul18": p_by[0],
                "p_by_jul19": p_by[1],
                "p_by_jul20": p_by[2],
                "p_by_jul21": p_by[3],
                "price_sum": sum(p_by),
                "monotone": all(p_by[i] <= p_by[i + 1] for i in range(3)),
                "truth_clearing_date": cleared,
                "truth_bucket": BUCKETS[bucket],
                "brier_legs": brier_legs(p_by, truth_cdf),
                "log_score": log_score(pmf, bucket),
                "pmf": pmf,
            })

    # --- climatological baseline -----------------------------------------
    baseline_rows = []
    for city in contracts:
        per_year = {}
        for year in CLIMATOLOGY_YEARS:
            found = truth[city][str(year)]["core"]
            per_year[year] = found
        p_by = []
        for day in LEG_DATES:
            hits = sum(1 for found in per_year.values() if found and found <= day)
            p_by.append(hits / len(CLIMATOLOGY_YEARS))
        pmf = pmf_from_cdf(p_by)
        cleared = truth[city]["2026"]["core"]
        truth_cdf = [1 if cleared and cleared <= day else 0 for day in LEG_DATES]
        bucket = truth_bucket(cleared)
        baseline_rows.append({
            "city": city,
            "years": len(CLIMATOLOGY_YEARS),
            "clearing_by_year": {str(k): v for k, v in per_year.items()},
            "p_by_jul18": p_by[0],
            "p_by_jul19": p_by[1],
            "p_by_jul20": p_by[2],
            "p_by_jul21": p_by[3],
            "pmf": pmf,
            "brier_legs": brier_legs(p_by, truth_cdf),
            "log_score": log_score(pmf, bucket),
        })

    # --- write ------------------------------------------------------------
    fieldnames = [
        "city", "reading", "cutoff", "n_priced_legs", "p_by_jul18", "p_by_jul19", "p_by_jul20",
        "p_by_jul21", "price_sum", "monotone", "truth_clearing_date", "truth_bucket",
        "brier_legs", "log_score",
    ]
    with (out_dir / "legs.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row[key] for key in fieldnames})

    summary = {
        "contracts": contracts,
        "truth_clearing_date_2026": {city: truth[city]["2026"] for city in truth},
        "rows": rows,
        "baseline": baseline_rows,
        "note": (
            "Prices are the last CLOB trade strictly before the reading "
            "cutoff. The legs are nested: the leg for date d resolves Yes "
            "when the region AQI drops below 100 in [July 17, d], so the "
            "prices form a P(cleared by d) staircase."
        ),
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n"
    )

    for row in rows:
        print(
            f"{row['city']:13s} {row['reading']:6s} legs={row['n_priced_legs']} "
            f"p=({row['p_by_jul18']:.3f},"
            f"{row['p_by_jul19']:.3f},{row['p_by_jul20']:.3f},{row['p_by_jul21']:.3f}) "
            f"brier={row['brier_legs']:.4f} log={row['log_score']:.4f} "
            f"truth={row['truth_clearing_date']} monotone={row['monotone']}"
        )
    for row in baseline_rows:
        print(
            f"BASELINE {row['city']:13s} p=({row['p_by_jul18']:.3f},{row['p_by_jul19']:.3f},"
            f"{row['p_by_jul20']:.3f},{row['p_by_jul21']:.3f}) brier={row['brier_legs']:.4f} "
            f"log={row['log_score']:.4f} years={row['clearing_by_year']}"
        )


if __name__ == "__main__":
    main()
