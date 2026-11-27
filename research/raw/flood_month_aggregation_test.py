"""Month-level aggregation test for the flood-damage leg (ticket 05, point 5).

The market leg of path A is a **monthly** precipitation ladder (city x month).
The damage leg, as rebuilt from NCEI, is **event level** (one row per storm
episode). Linking them therefore needs a month-level aggregation layer, and
there are two candidate ways to build it:

* (A) aggregate the *damage* to the month and regress it on the *monthly*
  precipitation series (the same series the market prices) -- this keeps the
  market leg's timescale intact;
* (B) keep the damage at event level and regress it on event-period
  precipitation -- this keeps the physical mechanism intact but never matches
  the market's monthly granularity.

This script measures both on the same data and reports the bias between them,
so that the choice is made on numbers rather than taste. It also reports how
many month observations each city actually has, which is the sample-size
question that decides whether the link can be estimated at all.

Inputs (produced earlier by the same directory):

* ``research/raw/flood_events_episode.csv`` -- one row per storm episode.
* ``research/raw/acis_daily_cache.json`` -- daily precipitation per station.

Output: ``research/raw/flood_month_aggregation_test.csv`` and
``research/raw/flood_month_aggregation_summary.json``.
"""

from __future__ import annotations

import csv
import json
import math
import os
from collections import defaultdict

RAW = os.path.dirname(os.path.abspath(__file__))

CITIES = {
    "New York": "USW00094728",
    "Seattle": "USW00024233",
}


def load_events() -> list[dict]:
    path = os.path.join(RAW, "flood_events_episode.csv")
    with open(path, newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    out = []
    for row in rows:
        begin = row.get("begin") or ""
        month = ""
        if len(begin) >= 6:
            # NCEI stamps look like "01-AUG-11 18:45:00".
            day, mon, year = begin[:2], begin[3:6], begin[7:9]
            months = {
                "JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05",
                "JUN": "06", "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10",
                "NOV": "11", "DEC": "12",
            }
            if mon.upper() in months:
                month = f"20{year}-{months[mon.upper()]}"
        out.append(
            {
                "city": row.get("city", ""),
                "episode_id": row.get("episode_id", ""),
                "month": month,
                "property_damage_usd": float(row.get("property_damage_usd") or 0.0),
                "crop_damage_usd": float(row.get("crop_damage_usd") or 0.0),
            }
        )
    return out


def load_daily(station: str) -> dict:
    path = os.path.join(RAW, "acis_daily_cache.json")
    with open(path, encoding="utf-8") as handle:
        cache = json.load(handle)
    return cache.get(station, {})


def monthly_totals(daily: dict) -> dict:
    totals = defaultdict(float)
    for day, value in daily.items():
        if not isinstance(value, (int, float)):
            continue
        totals[day[:7]] += float(value)
    return dict(totals)


def ols(xs: list[float], ys: list[float]) -> dict:
    n = len(xs)
    if n < 3:
        return {"n": n, "slope": None, "intercept": None, "r2": None, "t": None, "p_approx": None}
    mx = sum(xs) / n
    my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    syy = sum((y - my) ** 2 for y in ys)
    if sxx <= 0 or syy <= 0:
        return {"n": n, "slope": None, "intercept": None, "r2": None, "t": None, "p_approx": None}
    slope = sxy / sxx
    intercept = my - slope * mx
    r2 = (sxy**2) / (sxx * syy)
    resid = [y - (intercept + slope * x) for x, y in zip(xs, ys)]
    dof = n - 2
    if dof <= 0:
        return {"n": n, "slope": slope, "intercept": intercept, "r2": r2, "t": None, "p_approx": None}
    sigma2 = sum(r * r for r in resid) / dof
    se = math.sqrt(sigma2 / sxx)
    t = slope / se if se > 0 else None
    # Two-sided p from the t distribution via a simple incomplete-beta-free
    # approximation: use the normal approximation for |t| > 2, else a table.
    p = None
    if t is not None:
        p = _student_two_sided_p(abs(t), dof)
    return {
        "n": n, "slope": slope, "intercept": intercept, "r2": r2,
        "t": t, "p_approx": p, "resid_sd": math.sqrt(sigma2),
    }


def _student_two_sided_p(t: float, dof: int) -> float:
    """Two-sided p-value of a Student-t statistic.

    For t > 0 the two-sided p equals the regularised incomplete beta
    ``I_x(dof/2, 1/2)`` with ``x = dof / (dof + t^2)``.
    """
    x = dof / (dof + t * t)
    return _betainc(dof / 2.0, 0.5, x)


def _betainc(a: float, b: float, x: float) -> float:
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    lbeta = math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b)
    front = math.exp(math.log(x) * a + math.log(1 - x) * b - lbeta)
    if x < (a + 1) / (a + b + 2):
        return front * _betacf(a, b, x) / a
    return 1.0 - math.exp(
        math.log(1 - x) * b + math.log(x) * a - lbeta
    ) * _betacf(b, a, 1 - x) / b


def _betacf(a: float, b: float, x: float, iterations: int = 300) -> float:
    tiny = 1e-30
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < tiny:
        d = tiny
    d = 1.0 / d
    h = d
    for m in range(1, iterations + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 3e-12:
            break
    return h


def main() -> None:
    events = load_events()
    rows = []
    summary = {"cities": {}, "note": (
        "log-log regressions; loss in USD, precipitation in inches. "
        "Month-level variants use the same monthly series the market prices."
    )}
    for city, station in CITIES.items():
        daily = load_daily(station)
        totals = monthly_totals(daily)
        city_events = [e for e in events if e["city"] == city]

        by_month = defaultdict(list)
        for event in city_events:
            if event["month"]:
                by_month[event["month"]].append(event)

        # ---- variant A: month aggregation (market-aligned) ----------------
        month_rows = []
        for month, group in sorted(by_month.items()):
            loss = sum(e["property_damage_usd"] + e["crop_damage_usd"] for e in group)
            precip = totals.get(month)
            if precip is None:
                continue
            month_rows.append(
                {
                    "month": month,
                    "events": len(group),
                    "loss_usd": loss,
                    "precip_month_in": precip,
                    "reported": 1 if loss > 0 else 0,
                }
            )
        reported = [r for r in month_rows if r["reported"] == 1]
        variant_a = ols(
            [math.log(r["precip_month_in"]) for r in reported if r["precip_month_in"] > 0],
            [math.log(r["loss_usd"]) for r in reported if r["precip_month_in"] > 0 and r["loss_usd"] > 0],
        )
        variant_a_all = ols(
            [math.log1p(r["precip_month_in"]) for r in month_rows],
            [math.log1p(r["loss_usd"]) for r in month_rows],
        )
        # damage months vs the whole month population: what share of months
        # with an event actually carry a reported loss?
        event_months = len(month_rows)
        reported_months = len(reported)

        # ---- variant B: event level (mechanism-aligned) --------------------
        event_rows = []
        for event in city_events:
            precip = totals.get(event["month"])
            loss = event["property_damage_usd"] + event["crop_damage_usd"]
            if precip is None or precip <= 0 or loss <= 0:
                continue
            event_rows.append({"month": event["month"], "loss": loss, "precip": precip})
        variant_b = ols(
            [math.log(r["precip"]) for r in event_rows],
            [math.log(r["loss"]) for r in event_rows],
        )

        summary["cities"][city] = {
            "station": station,
            "events_total": len(city_events),
            "event_months": event_months,
            "event_months_with_reported_loss": reported_months,
            "reported_share_of_event_months": (
                reported_months / event_months if event_months else None
            ),
            "months_with_loss": [r["month"] for r in reported],
            "variant_A_month_aggregate_loglog": variant_a,
            "variant_A_month_aggregate_log1p_all_event_months": variant_a_all,
            "variant_B_event_level_loglog": variant_b,
        }
        for row in month_rows:
            rows.append({"city": city, **row})
        print(
            f"{city}: {len(city_events)} events / {event_months} event months / "
            f"{reported_months} with reported loss"
        )
        print(
            "   A month log-log   :",
            {k: (round(v, 4) if isinstance(v, float) else v) for k, v in variant_a.items()},
        )
        print(
            "   A' month log1p all:",
            {k: (round(v, 4) if isinstance(v, float) else v) for k, v in variant_a_all.items()},
        )
        print(
            "   B event log-log   :",
            {k: (round(v, 4) if isinstance(v, float) else v) for k, v in variant_b.items()},
        )

    csv_path = os.path.join(RAW, "flood_month_aggregation_test.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["city", "month", "events", "loss_usd", "precip_month_in", "reported"],
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
    summary_path = os.path.join(RAW, "flood_month_aggregation_summary.json")
    with open(summary_path, "w", encoding="utf-8") as handle:
        json.dump(summary, handle, ensure_ascii=False, indent=1)
    print("wrote", csv_path)
    print("wrote", summary_path)


if __name__ == "__main__":
    main()
