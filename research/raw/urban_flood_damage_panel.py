#!/usr/bin/env python3
"""Urban flood damage panel: monthly precipitation (ACIS) vs monthly NCEI Storm Events flood damage.

Purpose
-------
This script tests the *physical* leg of the urban-ecosystem-service research path
(city monthly precipitation -> runoff -> flood damage -> avoided-loss value)
for the five cities whose monthly precipitation ladders exist on Polymarket:
New York, Seattle, London, Hong Kong, Seoul.

It does NOT price anything. It only asks: for the locations that have a
market ladder, can the precipitation -> damage link be estimated from public,
machine-readable data, and how noisy is it?

Outputs
-------
research/raw/urban_flood_damage_monthly.csv    monthly pairs per city/county
research/raw/urban_flood_damage_summary.json    correlation + regression summaries
research/raw/stormevents_monthly_damage.csv     cached county-month damage aggregate
research/raw/acis_precip_monthly_cache.json     cached ACIS monthly totals

Usage
-----
python research/raw/urban_flood_damage_panel.py
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import math
import os
import re
import statistics
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
PROXY = os.environ.get("COURSE_ECO_PROXY", "http://127.0.0.1:7890")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
ACIS = "https://data.rcc-acis.org/StnData"

STORM_EVENTS_INDEX = "https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/"
DETAILS_RE = re.compile(r"StormEvents_details-ftp_v1\.0_d(\d{4})_c(\d{8})\.csv\.gz")
MONEY_RE = re.compile(r"^([\d.]+)\s*([KMB])?$")

# counties we keep, per city. "state" is the NCEI STATE name, "counties" the C-zone names.
CITIES = {
    "New York": {
        "state": "NEW YORK",
        "counties": ["NEW YORK", "KINGS", "QUEENS", "BRONX", "RICHMOND"],
        "acis_sid": "USW00094728",
        "unit": "in",
    },
    "Seattle": {
        "state": "WASHINGTON",
        "counties": ["KING", "PIERCE", "SNOHOMISH"],
        "acis_sid": "USW00024233",
        "unit": "in",
    },
    "London": {
        "state": None,  # no US Storm Events coverage
        "counties": [],
        "acis_sid": None,
        "unit": "mm",
    },
    "Hong Kong": {
        "state": None,
        "counties": [],
        "acis_sid": None,
        "unit": "mm",
    },
    "Seoul": {
        "state": None,
        "counties": [],
        "acis_sid": None,
        "unit": "mm",
    },
}

FLOOD_EVENTS = {"Flood", "Flash Flood", "Heavy Rain", "Storm Surge", "Hurricane (Typhoon)"}
YEARS = [2021, 2022, 2023, 2024, 2025, 2026]


# ----------------------------------------------------------------------------- http


def opener():
    op = urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})
    )
    op.addheaders = [("User-Agent", UA)]
    return op


def get(url: str, timeout: int = 300) -> bytes:
    with opener().open(urllib.request.Request(url), timeout=timeout) as r:
        return r.read()


def money(text) -> float:
    """Parse NCEI damage strings such as '1.00K', '250K', '1.5M', ''."""
    if not text:
        return 0.0
    m = MONEY_RE.match(str(text).strip())
    if not m:
        return 0.0
    mult = {"K": 1e3, "M": 1e6, "B": 1e9}.get(m.group(2), 1.0)
    return float(m.group(1)) * mult


# ------------------------------------------------------------------- storm events


def latest_details_files() -> dict:
    """Map year -> newest StormEvents details gzip filename (per the NCEI index)."""
    html = get(STORM_EVENTS_INDEX, timeout=120).decode("utf-8", "replace")
    best: dict[int, tuple[str, str]] = {}
    for name in re.findall(r'href="([^"]+\.csv\.gz)"', html):
        m = DETAILS_RE.match(name)
        if not m:
            continue
        year, cutoff = int(m.group(1)), m.group(2)
        if year not in best or cutoff > best[year][1]:
            best[year] = (name, cutoff)
    return {y: v[0] for y, v in best.items()}


def stormevents_monthly(cache_csv: str) -> list[dict]:
    """County-month property/crop damage for flood-family events, cached as CSV."""
    if os.path.exists(cache_csv):
        with open(cache_csv, newline="", encoding="utf-8") as fh:
            return list(csv.DictReader(fh))

    files = latest_details_files()
    rows_out = []
    for year in YEARS:
        name = files.get(year)
        if not name:
            print(f"[stormevents] {year}: no details file", file=sys.stderr)
            continue
        raw = get(STORM_EVENTS_INDEX + name, timeout=600)
        rows = list(csv.DictReader(io.StringIO(gzip.decompress(raw).decode("utf-8", "replace"))))
        agg: dict[tuple, list] = {}
        for r in rows:
            if r.get("EVENT_TYPE") not in FLOOD_EVENTS:
                continue
            if r.get("CZ_TYPE") != "C":
                continue
            key = (r["STATE"], r["CZ_NAME"].upper(), r["YEAR"], r["MONTH_NAME"])
            slot = agg.setdefault(key, [0, 0.0, 0.0])
            slot[0] += 1
            slot[1] += money(r.get("DAMAGE_PROPERTY"))
            slot[2] += money(r.get("DAMAGE_CROPS"))
        for (state, cz, yr, month), (n, pd, cd) in agg.items():
            rows_out.append(
                {
                    "state": state,
                    "county": cz,
                    "year": yr,
                    "month": month,
                    "events": n,
                    "property_damage_usd": round(pd, 2),
                    "crop_damage_usd": round(cd, 2),
                }
            )
        print(f"[stormevents] {year}: {len(rows)} events scanned", file=sys.stderr)

    rows_out.sort(key=lambda r: (r["state"], r["county"], r["year"], r["month"]))
    with open(cache_csv, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows_out[0].keys()))
        w.writeheader()
        w.writerows(rows_out)
    return rows_out


# ----------------------------------------------------------------------------- acis


def acis_monthly(sid: str, cache_path: str) -> dict:
    """{ 'YYYY-MM': total } monthly precipitation totals for an ACIS station."""
    cache = {}
    if os.path.exists(cache_path):
        with open(cache_path, encoding="utf-8") as fh:
            cache = json.load(fh)

    key = sid
    if key in cache:
        return cache[key]

    url = (
        f"{ACIS}?sid={sid}&sdate=2021-01-01&edate=2026-12-31"
        "&elems=pcpn&output=json"
    )
    payload = json.loads(get(url, timeout=180).decode("utf-8", "replace"))
    rows = payload["data"] if isinstance(payload, dict) else payload
    totals: dict[str, float] = {}
    missing: dict[str, int] = {}
    for row in rows:
        d = row[0]
        v = row[1]
        year, month = int(d[:4]), int(d[5:7])
        ym = f"{year:04d}-{month:02d}"
        if v in (None, "M", "T", ""):
            missing[ym] = missing.get(ym, 0) + 1
            continue
        totals[ym] = totals.get(ym, 0.0) + float(v)

    cache[key] = {"totals": totals, "missing_days": missing}
    with open(cache_path, "w", encoding="utf-8") as fh:
        json.dump(cache, fh, indent=1, sort_keys=True)
    return cache[key]


# -------------------------------------------------------------------- statistics


def pearson(xs, ys) -> float:
    n = len(xs)
    if n < 3:
        return float("nan")
    mx, my = statistics.mean(xs), statistics.mean(ys)
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if sx == 0 or sy == 0:
        return float("nan")
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy)


def spearman(xs, ys) -> float:
    def rank(vals):
        order = sorted(range(len(vals)), key=lambda i: vals[i])
        r = [0.0] * len(vals)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]:
                j += 1
            avg = (i + j) / 2 + 1
            for k in range(i, j + 1):
                r[order[k]] = avg
            i = j + 1
        return r

    return pearson(rank(xs), rank(ys))


def ols(xs, ys) -> dict:
    n = len(xs)
    if n < 3:
        return {"n": n}
    mx, my = statistics.mean(xs), statistics.mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0:
        return {"n": n}
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    slope = sxy / sxx
    intercept = my - slope * mx
    resid = [y - (intercept + slope * x) for x, y in zip(xs, ys)]
    sst = sum((y - my) ** 2 for y in ys)
    sse = sum(r * r for r in resid)
    se = math.sqrt((sse / (n - 2)) / sxx) if n > 2 else float("nan")
    return {
        "n": n,
        "slope": slope,
        "intercept": intercept,
        "r2": (1 - sse / sst) if sst > 0 else float("nan"),
        "slope_stderr": se,
        "t": (slope / se) if se and se > 0 else float("nan"),
    }


# --------------------------------------------------------------------------- main


def main() -> int:
    os.chdir(REPO)

    se_rows = stormevents_monthly(os.path.join(HERE, "stormevents_monthly_damage.csv"))
    print(f"[stormevents] cached months: {len(se_rows)}", file=sys.stderr)

    cache_path = os.path.join(HERE, "acis_precip_monthly_cache.json")
    city_blocks = {}
    pairs_out = []

    for city, spec in CITIES.items():
        block = {"city": city, "counties": spec["counties"], "state": spec["state"]}
        if not spec["acis_sid"] or not spec["counties"]:
            block["status"] = "no_us_damage_coverage"
            city_blocks[city] = block
            continue

        acis = acis_monthly(spec["acis_sid"], cache_path)
        totals = acis["totals"]
        missing = acis.get("missing_days", {})

        dmg_by_month: dict[str, dict] = {}
        for r in se_rows:
            if r["state"] != spec["state"] or r["county"] not in spec["counties"]:
                continue
            ym = f"{r['year']}-{_month_num(r['month']):02d}"
            slot = dmg_by_month.setdefault(ym, {"events": 0, "property": 0.0, "crop": 0.0})
            slot["events"] += int(r["events"])
            slot["property"] += float(r["property_damage_usd"])
            slot["crop"] += float(r["crop_damage_usd"])

        xs, ys, rows_city = [], [], []
        for ym in sorted(set(totals) | set(dmg_by_month)):
            p = totals.get(ym)
            d = dmg_by_month.get(ym)
            if p is None or d is None:
                continue
            rows_city.append(
                {
                    "city": city,
                    "month": ym,
                    "precip": round(p, 3),
                    "unit": spec["unit"],
                    "flood_events": d["events"],
                    "property_damage_usd": round(d["property"], 2),
                    "crop_damage_usd": round(d["crop"], 2),
                    "missing_truth_days": missing.get(ym, 0),
                }
            )
            xs.append(p)
            ys.append(d["property"])

        fit = ols(xs, ys) if len(xs) >= 3 else {"n": len(xs)}
        block.update(
            {
                "status": "ok",
                "acis_sid": spec["acis_sid"],
                "months_paired": len(xs),
                "months_with_damage_events": sum(1 for y in ys if y > 0),
                "total_property_damage_usd": round(sum(ys), 2),
                "total_crop_damage_usd": round(
                    sum(float(r["crop_damage_usd"]) for r in rows_city), 2
                ),
                "pearson_r": pearson(xs, ys) if len(xs) >= 3 else None,
                "spearman_rho": spearman(xs, ys) if len(xs) >= 3 else None,
                "ols_property_on_precip": fit,
                "months_missing_truth_days": sum(1 for r in rows_city if r["missing_truth_days"]),
            }
        )
        city_blocks[city] = block
        pairs_out.extend(rows_city)
        print(
            f"[panel] {city}: paired={len(xs)} pearson={block['pearson_r']} "
            f"rho={block['spearman_rho']} r2={fit.get('r2')}",
            file=sys.stderr,
        )

    out_csv = os.path.join(HERE, "urban_flood_damage_monthly.csv")
    with open(out_csv, "w", newline="", encoding="utf-8") as fh:
        fields = [
            "city",
            "month",
            "precip",
            "unit",
            "flood_events",
            "property_damage_usd",
            "crop_damage_usd",
            "missing_truth_days",
        ]
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(pairs_out)

    summary = {
        "generated_at": __import__("datetime").datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "purpose": (
            "physical leg check for the urban precipitation -> flood damage -> "
            "avoided-loss ecosystem service path"
        ),
        "damage_source": (
            "NCEI Storm Events Database, details files, flood-family events "
            "(Flood, Flash Flood, Heavy Rain, Storm Surge, Hurricane (Typhoon)), "
            "county (CZ) zones, property + crop damage"
        ),
        "precip_source": "RCC-ACIS StnData, sid-specific daily pcpn, monthly sums",
        "years": YEARS,
        "cities": city_blocks,
    }
    with open(os.path.join(HERE, "urban_flood_damage_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=1, ensure_ascii=False)
    print(json.dumps(summary["cities"], indent=1)[:4000])
    return 0


_MONTHS = {
    "January": 1,
    "February": 2,
    "March": 3,
    "April": 4,
    "May": 5,
    "June": 6,
    "July": 7,
    "August": 8,
    "September": 9,
    "October": 10,
    "November": 11,
    "December": 12,
}


def _month_num(name: str) -> int:
    return _MONTHS.get(name, 0)


if __name__ == "__main__":
    raise SystemExit(main())
