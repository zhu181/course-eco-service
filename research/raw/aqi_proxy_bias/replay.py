"""Quantify the regional-maximum AQI proxy bias for path G (ticket 15 residual).

Question answered
-----------------
Path G prices health damage from the **regional maximum daily PM2.5 AQI**
(the contract's own resolution quantity).  Health damage is driven by
**population exposure**, so the regional maximum overstates exposure and the
gross value is an upper bound.  That direction was declared in
``research/raw/aqi_gross_value/summary.json``; this replay puts a **magnitude**
on it, from the same registered AirNow snapshot.

What is computed
----------------
For each city and each exposure day recorded in
``research/raw/aqi_gross_value/summary.json`` (the settled exposure set is
*read*, never recomputed here):

* the station-level PM2.5 AQI distribution inside the city's **core** county
  set (same membership as the gross value), and the station concentrations
  obtained with the gross value's own AQI -> µg/m³ conversion;
* two weighting schemes on the station concentrations:
    - **station-equal weights** (no population raster in the repo);
    - **inverse-distance weights** ``1 / (1 + d_km)`` around the city's
      monitor-network centroid (``summary.json`` records no population-centre
      coordinates, so the centroid is the only available nucleus);
  plus ``1 / d_km²`` as a sensitivity, not a headline bound;
* the bias factor ``regional_max_concentration / weighted_mean_concentration``,
  per day, per city episode (concentration-days), and pooled over the event.
  AQI-based factors are reported beside the concentration factors but the
  conclusion uses concentration, because the AQI breakpoints are piecewise
  linear and the two are not proportional;
* the gross value linearly rescaled by each factor.  This is an **illustrative
  band only**: it is not a new, "correct" gross value -- the repository still
  has no population raster, no station-level exposure weights, and the whole
  event is a single sample.

Reproduce::

    uv run python research/raw/aqi_proxy_bias/replay.py

Standard library only; no network; the output is byte-identical across runs
(no timestamps, insertion order fixed, every float rounded before writing).
"""

from __future__ import annotations

import json
import math
import statistics
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
RAW = REPO / "data" / "raw"
GROSS_SUMMARY = REPO / "research" / "raw" / "aqi_gross_value" / "summary.json"
OUT_DIR = Path(__file__).resolve().parent

# EPA 2024 PM2.5-24hr AQI breakpoints, µg/m³ (same table, same convention as
# research/raw/aqi_gross_value.py; duplicated here so this replay stays
# standard-library-only and independent of the package import path).
AQI_BANDS = (
    (0, 50, 0.0, 12.0),
    (51, 100, 12.1, 35.4),
    (101, 150, 35.5, 55.4),
    (151, 200, 55.5, 150.4),
    (201, 300, 150.5, 250.4),
    (301, 500, 250.5, 500.4),
)


def aqi_to_ug(aqi: int) -> float:
    """Linear interpolation inside the EPA 2024 band; top band extrapolated.

    AirNow reports AQI > 500 on the 2026 smoke days (Chicago 511); the gross
    value extrapolates those on the top band's slope, so this replay does too
    (otherwise the regional maximum would not reproduce the gross value).
    """
    for lo, hi, clo, chi in AQI_BANDS:
        if lo <= aqi <= hi:
            return clo + (aqi - lo) * (chi - clo) / (hi - lo)
    lo, hi, clo, chi = AQI_BANDS[-1]
    return clo + (aqi - lo) * (chi - clo) / (hi - lo)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


def latest_airnow_snapshot() -> Path:
    """Newest ``data/raw/*_airnow`` directory whose manifest says airnow_daily.

    Mirrors ``course_eco_service.pipeline.snapshot.latest_airnow_daily``.
    """
    candidates = []
    for path in RAW.iterdir():
        manifest = path / "manifest.json"
        if not (path.is_dir() and manifest.exists()):
            continue
        if json.loads(manifest.read_text(encoding="utf-8")).get("family") == "airnow_daily":
            candidates.append(path)
    if not candidates:
        raise FileNotFoundError(f"no airnow_daily snapshot under {RAW}")
    return sorted(candidates)[-1]


def day_path(snapshot: Path, iso_day: str) -> Path:
    stamp = iso_day.replace("-", "")
    return snapshot / f"{stamp}_daily_data_v2.dat"


def read_stations(path: Path) -> dict[str, dict]:
    """One ``daily_data_v2.dat`` -> ``{AQSID: station record}``.

    Filter and column conventions are the repository's (``docs/data-sources.md``,
    ``snapshot.parse_airnow_daily``): AQI is field 8, only rows whose 4th field
    starts with ``PM2.5`` (or ``OZONE``) are kept, non-numeric / negative AQI
    skipped, per station the maximum wins.  Latitude/longitude are fields 10/11.
    """
    stations: dict[str, dict] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.split("|")
        if len(parts) < 12:
            continue
        parameter = parts[3]
        if parameter.startswith("PM2.5"):
            pollutant = "PM2.5"
        elif parameter.startswith("OZONE-8HR"):
            pollutant = "OZONE-8HR"
        else:
            continue
        try:
            aqi = int(float(parts[8]))
        except ValueError:
            continue
        if aqi < 0:
            continue
        key = (pollutant, parts[1])
        record = stations.get(key)
        if record is None or aqi > record["aqi"]:
            stations[key] = {
                "aqsid": parts[1],
                "county": parts[1][:5],
                "name": parts[2],
                "aqi": aqi,
                "lat": float(parts[10]),
                "lon": float(parts[11]),
            }
    return stations


def station_centroid(records: list[dict]) -> tuple[float, float]:
    """Unweighted mean of distinct monitor coordinates (a network centroid)."""
    seen = {r["aqsid"]: (r["lat"], r["lon"]) for r in records}
    coords = list(seen.values())
    return (
        sum(c[0] for c in coords) / len(coords),
        sum(c[1] for c in coords) / len(coords),
    )


def distribution(rows: list[dict], centroid: tuple[float, float]) -> dict:
    """Station distribution for one city-day (already filtered to core counties).

    ``rows`` are PM2.5 station records.  Concentrations use the gross value's
    AQI -> µg/m³ table so the ratio is in the same units as the gross value.
    """
    concs = sorted(aqi_to_ug(r["aqi"]) for r in rows)
    aqis = sorted(r["aqi"] for r in rows)
    weights = []
    weights_sq = []
    for r in rows:
        d = haversine_km(centroid[0], centroid[1], r["lat"], r["lon"])
        weights.append(1.0 / (1.0 + d))
        # Inverse-square is a sensitivity only; the 0.5 km floor keeps a
        # monitor sitting on the centroid from taking infinite weight.
        weights_sq.append(1.0 / (d * d) if d > 0.5 else 1.0 / (0.5 * 0.5))
    total_w = sum(weights)
    total_w2 = sum(weights_sq)
    dist_mean = sum(w * aqi_to_ug(r["aqi"]) for w, r in zip(weights, rows)) / total_w
    dist2_mean = sum(w * aqi_to_ug(r["aqi"]) for w, r in zip(weights_sq, rows)) / total_w2
    return {
        "n_stations": len(rows),
        "max_aqi": max(aqis),
        "median_aqi": statistics.median(aqis),
        "max_ug": max(concs),
        "median_ug": statistics.median(concs),
        "mean_ug": statistics.fmean(concs),
        "dist_weighted_mean_ug": dist_mean,
        "dist2_weighted_mean_ug": dist2_mean,
        "max_over_median_aqi": max(aqis) / statistics.median(aqis),
        "max_over_median_ug": max(concs) / statistics.median(concs),
        "aqi_equal_mean": statistics.fmean(aqis),
        "aqi_dist_weighted_mean": sum(w * r["aqi"] for w, r in zip(weights, rows)) / total_w,
    }


def factor_block(regional_max_ug: float, dist: dict) -> dict:
    return {
        "ug_equal_mean": regional_max_ug / dist["mean_ug"],
        "ug_equal_median": regional_max_ug / dist["median_ug"],
        "ug_dist": regional_max_ug / dist["dist_weighted_mean_ug"],
        "ug_dist2": regional_max_ug / dist["dist2_weighted_mean_ug"],
        "aqi_equal_mean": dist["max_aqi"] / dist["aqi_equal_mean"],
        "aqi_dist": dist["max_aqi"] / dist["aqi_dist_weighted_mean"],
    }


def r3(value: float) -> float:
    return round(value, 3)


def r1(value: float) -> float:
    return round(value, 1)


def r2(value: float) -> float:
    return round(value, 2)


def scale_gross(gross_usd: float, factors: dict) -> dict:
    """Linear rescaling of a gross value: gross / factor (per day, then summed)."""
    return {name: r2(gross_usd / factor) for name, factor in factors.items()}


def main() -> None:
    gross = json.loads(GROSS_SUMMARY.read_text(encoding="utf-8"))
    snapshot = latest_airnow_snapshot()
    manifest = json.loads((snapshot / "manifest.json").read_text(encoding="utf-8"))
    regions = manifest["regions"]

    cities: dict[str, dict] = {}
    city_raw: dict[str, list[dict]] = {}
    consistency: dict[str, bool] = {}

    for city, gross_row in gross["gross_value"].items():
        core = set(regions[city]["core"])
        exposure_days = list(gross["exposure_2026"][city]["exposure_days"])
        gross_by_day = {row["day"]: row["gross_usd"] for row in gross_row["daily"]}

        # Pass 1: collect the city's monitor network across its exposure days,
        # so the distance-decay centroid is stable from day to day.
        per_day_pm25: dict[str, list[dict]] = {}
        per_day_ozone: dict[str, list[dict]] = {}
        network: list[dict] = []
        for day in exposure_days:
            stations = read_stations(day_path(snapshot, day))
            pm25 = [r for (p, _), r in stations.items()
                    if p == "PM2.5" and r["county"] in core]
            ozone = [r for (p, _), r in stations.items()
                     if p == "OZONE-8HR" and r["county"] in core]
            if not pm25:
                raise RuntimeError(f"{city} {day}: no PM2.5 stations in core counties")
            per_day_pm25[day] = pm25
            per_day_ozone[day] = ozone
            network.extend(pm25)
        centroid = station_centroid(network)

        daily = []
        raw = []  # unrounded per-day values for the episode/pooled arithmetic
        for day in exposure_days:
            dist = distribution(per_day_pm25[day], centroid)
            regional_max_aqi = gross["exposure_2026"][city]["daily"][day]
            regional_max_ug = aqi_to_ug(regional_max_aqi)
            consistency[f"{city} {day}"] = (dist["max_aqi"] == regional_max_aqi)
            factors = factor_block(regional_max_ug, dist)
            raw.append({"day": day, "dist": dist, "factors": factors,
                        "regional_max_aqi": regional_max_aqi,
                        "regional_max_ug": regional_max_ug,
                        "gross_usd": gross_by_day[day]})
            day_gross = gross_by_day[day]
            daily.append({
                "day": day,
                "pm25": {
                    "n_stations": dist["n_stations"],
                    "max_aqi": dist["max_aqi"],
                    "median_aqi": r1(dist["median_aqi"]),
                    "max_ug": r1(dist["max_ug"]),
                    "median_ug": r1(dist["median_ug"]),
                    "mean_ug": r1(dist["mean_ug"]),
                    "dist_weighted_mean_ug": r1(dist["dist_weighted_mean_ug"]),
                    "dist2_weighted_mean_ug": r1(dist["dist2_weighted_mean_ug"]),
                    "max_over_median_aqi": r3(dist["max_over_median_aqi"]),
                    "max_over_median_ug": r3(dist["max_over_median_ug"]),
                },
                "regional_max": {"aqi": regional_max_aqi, "ug": r1(regional_max_ug)},
                "factor": {k: r3(v) for k, v in factors.items()},
                "gross_usd": day_gross,
                "scaled_gross_usd": scale_gross(day_gross, factors),
            })

        # City episode: concentration-days (sum over the episode), so a
        # high-emission day weighs more than a marginal one.  The AQI factor is
        # reported for contrast only.
        sum_max_ug = sum(r["regional_max_ug"] for r in raw)
        sum_mean = sum(r["dist"]["mean_ug"] for r in raw)
        sum_median = sum(r["dist"]["median_ug"] for r in raw)
        sum_dist = sum(r["dist"]["dist_weighted_mean_ug"] for r in raw)
        sum_dist2 = sum(r["dist"]["dist2_weighted_mean_ug"] for r in raw)
        sum_max_aqi = sum(r["regional_max_aqi"] for r in raw)
        sum_aqi_mean = sum(r["dist"]["aqi_equal_mean"] for r in raw)
        sum_aqi_dist = sum(r["dist"]["aqi_dist_weighted_mean"] for r in raw)
        episode_factors = {
            "ug_equal_mean": sum_max_ug / sum_mean,
            "ug_equal_median": sum_max_ug / sum_median,
            "ug_dist": sum_max_ug / sum_dist,
            "ug_dist2": sum_max_ug / sum_dist2,
            "aqi_equal_mean": sum_max_aqi / sum_aqi_mean,
            "aqi_dist": sum_max_aqi / sum_aqi_dist,
        }
        city_gross = sum(day["gross_usd"] for day in daily)
        published_city_gross = gross_row["gross_usd"]
        scaled_episode = {
            name: r2(sum(r["gross_usd"] / r["factors"][name] for r in raw))
            for name in ("ug_equal_mean", "ug_equal_median", "ug_dist", "ug_dist2")
        }

        city_raw[city] = raw
        cities[city] = {
            "population": gross_row["population"],
            "n_exposure_days": len(exposure_days),
            "exposure_days": exposure_days,
            "monitor_network": {
                "n_distinct_stations": len({r["aqsid"] for r in network}),
                "centroid_lat": round(centroid[0], 5),
                "centroid_lon": round(centroid[1], 5),
                "nucleus": "monitor-network centroid (no population-centre coordinates "
                           "are recorded in research/raw/aqi_gross_value/summary.json)",
            },
            "daily": daily,
            "episode": {
                "regional_max_ug_days": r1(sum_max_ug),
                "weighted_mean_ug_days": {
                    "equal_mean": r1(sum_mean),
                    "equal_median": r1(sum_median),
                    "dist": r1(sum_dist),
                    "dist2": r1(sum_dist2),
                },
                "factor": {k: r3(v) for k, v in episode_factors.items()},
                "gross_usd": r2(published_city_gross),
                "gross_usd_sum_of_daily": r2(city_gross),
                "scaled_gross_usd": scaled_episode,
            },
            "ozone_secondary": [
                {
                    "day": day,
                    "n_stations": len(per_day_ozone[day]),
                    "max_aqi": max((r["aqi"] for r in per_day_ozone[day]), default=None),
                    "median_aqi": (r1(statistics.median([r["aqi"] for r in per_day_ozone[day]]))
                                   if per_day_ozone[day] else None),
                    "max_over_median": (
                        r3(max(r["aqi"] for r in per_day_ozone[day]) /
                           statistics.median([r["aqi"] for r in per_day_ozone[day]]))
                        if per_day_ozone[day] else None),
                }
                for day in exposure_days
            ],
        }

    # --- pooled event level (all city-days) -------------------------------
    all_raw = [r for city in city_raw.values() for r in city]
    pooled_max = sum(r["regional_max_ug"] for r in all_raw)
    pooled_mean = sum(r["dist"]["mean_ug"] for r in all_raw)
    pooled_median = sum(r["dist"]["median_ug"] for r in all_raw)
    pooled_dist = sum(r["dist"]["dist_weighted_mean_ug"] for r in all_raw)
    pooled_dist2 = sum(r["dist"]["dist2_weighted_mean_ug"] for r in all_raw)
    pooled_max_aqi = sum(r["regional_max_aqi"] for r in all_raw)
    pooled_aqi_mean = sum(r["dist"]["aqi_equal_mean"] for r in all_raw)
    pooled_aqi_dist = sum(r["dist"]["aqi_dist_weighted_mean"] for r in all_raw)
    pooled_factors = {
        "ug_equal_mean": pooled_max / pooled_mean,
        "ug_equal_median": pooled_max / pooled_median,
        "ug_dist": pooled_max / pooled_dist,
        "ug_dist2": pooled_max / pooled_dist2,
        "aqi_equal_mean": pooled_max_aqi / pooled_aqi_mean,
        "aqi_dist": pooled_max_aqi / pooled_aqi_dist,
    }

    event_gross = gross["gross_total_usd"]
    scaled_sum = {
        name: r2(sum(city["episode"]["scaled_gross_usd"][name] for city in cities.values()))
        for name in ("ug_equal_mean", "ug_equal_median", "ug_dist", "ug_dist2")
    }
    # Cross-check: the same pooled factor applied to the published total at
    # once (differs from the per-day sum only through rounding / weighting).
    scaled_total = {name: r2(event_gross / value) for name, value in pooled_factors.items()
                    if name.startswith("ug_")}

    headline = ["ug_equal_mean", "ug_dist"]
    headline_factors = [pooled_factors[name] for name in headline]
    city_factors = [c["episode"]["factor"][name]
                    for c in cities.values() for name in headline]
    band_factors = [min(city_factors), max(city_factors)]
    band_scaled = [min(scaled_sum[name] for name in headline),
                   max(scaled_sum[name] for name in headline)]

    summary = {
        "question": "How large is the regional-maximum AQI proxy bias in path G "
                    "(regional max vs population-proxy exposure), and what does the "
                    "gross value become under a population-weighted reading?",
        "status": "magnitude band, not a replacement gross value",
        "snapshot": {
            "family": manifest["family"],
            "path": snapshot.relative_to(REPO).as_posix(),
            "coverage": manifest["coverage"],
            "conventions": {
                "station": "AQSID = split('|')[1]; coordinates = fields 10/11; per station and "
                           "pollutant the day's maximum AQI wins",
                "row_filter": "PM2.5 rows (field 3 starts with 'PM2.5') in the city's core "
                              "county FIPS set from the snapshot manifest; OZONE-8HR reported "
                              "separately as a secondary check",
                "concentration": "AQI -> µg/m³ with the EPA 2024 PM2.5-24hr breakpoints used by "
                                 "research/raw/aqi_gross_value.py; AQI > 500 extrapolated on the "
                                 "top band, as in the gross value",
                "exposure_days": "read from research/raw/aqi_gross_value/summary.json, not "
                                 "recomputed here",
            },
        },
        "weighting": {
            "station_equal": "unweighted mean over the city's monitors (the simplest stand-in "
                             "when no population raster exists); the station median is reported "
                             "as a robustness figure",
            "distance_decay": "w = 1/(1+d_km) around the monitor-network centroid; chosen over "
                              "1/d² because with 4-10 monitors per city 1/d² collapses the "
                              "weight onto the nearest monitor and makes the weighted mean "
                              "unstable when that monitor is missing; 1/d² is reported as a "
                              "sensitivity, not a headline bound",
            "headline_bounds": "station-equal mean and inverse-distance mean; their spread "
                               "across days and cities defines the bias interval",
        },
        "regional_max_check": {
            "all_days_match_gross_value": all(consistency.values()),
            "days_checked": len(consistency),
            "note": "The station set's daily maximum AQI must equal the regional maximum the "
                    "gross value used; a mismatch would mean the monitor filter no longer "
                    "reproduces the settlement quantity.",
        },
        "cities": cities,
        "event": {
            "n_city_days": len(all_raw),
            "regional_max_ug_days": r1(pooled_max),
            "weighted_mean_ug_days": {
                "equal_mean": r1(pooled_mean),
                "equal_median": r1(pooled_median),
                "dist": r1(pooled_dist),
                "dist2": r1(pooled_dist2),
            },
            "factor": {k: r3(v) for k, v in pooled_factors.items()},
            "gross_usd": r2(event_gross),
            "gross_source_note": "the published total is used as-is; the per-city published "
                                  "values sum to it, while the sum of the rounded daily rows "
                                  "can differ by one cent (Philadelphia: 5,934,814,783.64 vs "
                                  "5,934,814,783.65)",
            "scaled_gross_usd": scaled_sum,
            "scaled_gross_crosscheck_pooled_factor": scaled_total,
            "factor_band": {
                "low": r3(band_factors[0]),
                "high": r3(band_factors[1]),
                "basis": "min/max of the per-city episode factors under the two headline "
                         "weighting schemes",
            },
            "scaled_gross_band_usd": {
                "low": r2(band_scaled[0]),
                "high": r2(band_scaled[1]),
                "basis": "sum of per-city per-day linear rescalings under the two headline "
                         "schemes; low/high are the smaller/larger outcome, so the higher "
                         "factor gives the lower value",
            },
        },
        "limitations": [
            "No population raster or gridded population weights: both schemes are proxies. "
            "Station-equal weights ignore where people live; the distance-decay scheme "
            "replaces population density with distance to the monitor-network centroid.",
            "The centroid is a monitor-network centroid, not a population centre: "
            "research/raw/aqi_gross_value/summary.json records no coordinates for the metro "
            "populations it uses.",
            "One event, four cities, 15 city-days: descriptive only (repo §9 convention), no "
            "confidence interval, no p-value.",
            "The gross-value rescaling is linear in concentration, as instructed; the CRF "
            "itself is exponential, so a full recomputation would move further toward the "
            "weighted mean (the linear rescaling is the conservative, higher number).",
            "The regional maximum is the contract's settlement quantity and is retained; this "
            "replay changes no settlement number and no published gross value.",
            "AQI-based factors are shown for contrast only: the AQI breakpoints are piecewise "
            "linear, so an AQI ratio is not a concentration ratio.",
        ],
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8", newline="\n",
    )

    print(f"snapshot {summary['snapshot']['path']}")
    print(f"regional-max check: {sum(consistency.values())}/{len(consistency)} days match")
    for city, row in cities.items():
        ep = row["episode"]
        print(f"{city:13s} days {row['n_exposure_days']}  "
              f"factor equal {ep['factor']['ug_equal_mean']:.3f}  "
              f"dist {ep['factor']['ug_dist']:.3f}  "
              f"gross {ep['gross_usd']:,.2f} -> "
              f"{ep['scaled_gross_usd']['ug_equal_mean']:,.2f} / "
              f"{ep['scaled_gross_usd']['ug_dist']:,.2f}")
    print(f"event factor equal {pooled_factors['ug_equal_mean']:.3f}  "
          f"dist {pooled_factors['ug_dist']:.3f}")
    print(f"event gross {event_gross:,.2f} -> band "
          f"{band_scaled[0]:,.2f} … {band_scaled[1]:,.2f}")


if __name__ == "__main__":
    main()
