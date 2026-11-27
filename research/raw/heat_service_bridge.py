"""Service-side bridge for the city daily temperature ladder family (path J).

The ladder family gives a market-implied *distribution* over the daily
maximum temperature of one city on one day.  This script turns that
distribution into the two quantities the ecosystem-service framing needs:

1. a physical quantity -- the expected excess heat above the minimum
   mortality temperature, under the market beliefs, under climatology and
   under the realised temperature;
2. a service quantity -- the health damages of that heat, and the shadow
   price of one degree of cooling service.

The damage side is deliberately built out of published, machine-readable
anchors rather than a hand-picked elasticity:

* dose response: a one-sided heat model ``RR(T) = exp(beta * (T - MMT)+)``
  where the elasticity ``beta`` is *calibrated* per city so that the model's
  annual heat-attributable share of deaths reproduces a published value
  (Gasparrini et al., Lancet 2015: 0.42% of deaths heat related; Zhao et
  al., Lancet Planetary Health 2021: 0.91% heat related).  The calibration
  uses the city's own 1991-2025 daily-maximum climatology.
* baseline mortality: World Bank crude death rate (SP.DYN.CDRT.IN).
* value of a statistical life: EPA, *Estimating PM2.5- and Ozone-Attributable
  Health Benefits: 2024 Update* (June 2024), Table 22: 8,705,114 (2015$).

Nothing here writes to ``data/``: the script is a research-side bridge and
its outputs live under ``research/raw/heat_service_bridge/``.

Usage:
    python research/raw/heat_service_bridge.py \
        --sample research/raw/heat_daily_sample/window_1110_1124 \
        --out research/raw/heat_service_bridge
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import statistics
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, "src")

from heat_daily_sample_replay import CITIES, REANALYSIS  # noqa: E402

PROXY = "http://127.0.0.1:7890"
CACHE = Path("research/_cache/bridge")

# --- external parameters -------------------------------------------------
# Value of a statistical life, undiscounted, 2015 USD.
# EPA (2024), Estimating PM2.5- and Ozone-Attributable Health Benefits:
# 2024 Update, Table 22 (central estimate from 26 value-of-life studies).
VSL_2015_USD = 8_705_114.0
# Crude death rate per 1,000 population per year (World Bank WDI
# SP.DYN.CDRT.IN, 2023).
CRUDE_DEATH_RATE = {"USA": 9.2, "FRA": 9.4, "KOR": 6.9}
# Metro population (Wikidata P1082, largest claim; metropolitan area items).
POPULATION = {
    "nyc": 19_940_274,
    "chicago": 10_055_638,
    "miami": 6_138_333,
    "dallas": 7_637_387,
    "houston": 7_122_240,
    "atlanta": 6_089_815,
    "los-angeles": 18_644_680,
    "denver": 2_963_821,
    "paris": 13_125_142,
    "seoul": 24_105_000,
}
# Population source strings, kept next to the numbers they justify.
POPULATION_SOURCE = {
    "nyc": "Wikidata Q683705 (New York metropolitan area) P1082",
    "chicago": "Wikidata Q1754965 (Chicago metropolitan area) P1082",
    "miami": "Wikidata Q2915506 (Miami metropolitan area) P1082",
    "dallas": "Wikidata Q179295 (Dallas-Fort Worth metroplex) P1082",
    "houston": "Wikidata Q426435 (Greater Houston) P1082",
    "atlanta": "Wikidata Q971998 (Metro Atlanta) P1082",
    "los-angeles": "Wikidata Q1050826 (Greater Los Angeles) P1082",
    "denver": "Wikidata Q2750084 (Denver metropolitan area) P1082",
    "paris": "Wikidata Q1081225 (Paris metropolitan area) P1082",
    "seoul": "Wikidata Q407538 (Seoul metropolitan area) P1082",
}
COUNTRY = {
    "nyc": "USA",
    "chicago": "USA",
    "miami": "USA",
    "dallas": "USA",
    "houston": "USA",
    "atlanta": "USA",
    "los-angeles": "USA",
    "denver": "USA",
    "paris": "FRA",
    "seoul": "KOR",
}
# Minimum-mortality temperature as a percentile of the city's own annual
# daily-maximum distribution (Gasparrini et al. 2015 find the minimum
# mortality percentile between roughly 60% in tropical cities and 80-90% in
# temperate ones; 75% is the mid-point assumption used here).
MMT_PERCENTILE = 75.0
# Annual heat-attributable share of deaths used to calibrate the elasticity.
# Gasparrini et al., Lancet 2015 (doi:10.1016/S0140-6736(14)62114-0):
# 0.42% (95% eCI 0.39-0.44) of deaths attributable to heat.
# Zhao et al., Lancet Planetary Health 2021 (doi:10.1016/S2542-5196(21)00081-4):
# 0.91% (0.56-1.36) attributable to heat.
TARGET_SHARES = {"gasparrini2015": 0.0042, "zhao2021": 0.0091}

OPEN_HANDLER = urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})
OPENER = urllib.request.build_opener(OPEN_HANDLER)
UA = "course-eco-service-research/0.1"


def http_json(url: str, tries: int = 4, pause: float = 1.5) -> object:
    last = None
    for attempt in range(tries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": UA})
            with OPENER.open(request, timeout=60) as handle:
                return json.loads(handle.read().decode("utf-8"))
        except Exception as error:  # noqa: BLE001 - network retry
            last = error
            time.sleep(pause * (attempt + 1))
    raise RuntimeError(f"failed to fetch {url}: {last}")


# --- band parsing --------------------------------------------------------
BAND_RE = re.compile(
    r"^\s*(?P<lo>-?\d+(?:\.\d+)?)?\s*(?P<unit>°[FC])?\s*"
    r"(?P<sep>-|to)?\s*(?P<hi>-?\d+(?:\.\d+)?)?\s*(?P<unit2>°[FC])?\s*"
    r"(?P<edge>or below|or higher|or more)?\s*$"
)


def parse_band(label: str) -> tuple[float, float, bool]:
    """Return (low, high, is_point) for one ladder label.

    Open bands are returned with an infinite side; the caller truncates them
    with the ladder's band width.
    """
    unit_is_f = "F" in label
    text = label.replace("°F", "").replace("°C", "").strip()
    edge = None
    if "or below" in text:
        edge = "below"
    elif "or higher" in text or "or more" in text:
        edge = "higher"
    core = re.sub(r"or\s+(below|higher|more)", "", text).strip()
    span = re.match(r"^(-?\d+(?:\.\d+)?)\s*(?:-|to|–)\s*(-?\d+(?:\.\d+)?)$", core)
    single = re.match(r"^(-?\d+(?:\.\d+)?)$", core)
    if span:
        low, high, point = float(span.group(1)), float(span.group(2)), False
    elif single:
        low = high = float(single.group(1))
        point = True
    else:
        raise ValueError(f"cannot parse band label: {label!r}")
    if edge == "below":
        low = -math.inf
    elif edge == "higher":
        high = math.inf
    if not unit_is_f:
        low = low * 9 / 5 + 32 if math.isfinite(low) else low
        high = high * 9 / 5 + 32 if math.isfinite(high) else high
    return low, high, point


def band_widths(labels: list[str]) -> float:
    """Typical band width of a ladder, in Fahrenheit."""
    widths = []
    for label in labels:
        low, high, point = parse_band(label)
        if point or not (math.isfinite(low) and math.isfinite(high)):
            continue
        widths.append(high - low)
    if widths:
        return statistics.median(widths)
    # Point-mass ladders (the European one-degree ladders) still need a width
    # to truncate the open end bands.
    return 1.8 if any("C" in label for label in labels) else 2.0


def truncate(low: float, high: float, width: float) -> tuple[float, float]:
    if not math.isfinite(low):
        low = high - width
    if not math.isfinite(high):
        high = low + width
    return low, high


def integrate(function, low: float, high: float) -> float:
    """Average of ``function`` over a uniform distribution on [low, high]."""
    if high <= low:
        return function(low)
    # Simpson rule on the band; the functions used here are smooth.
    n = 8
    step = (high - low) / n
    total = function(low) + function(high)
    for index in range(1, n):
        weight = 4 if index % 2 else 2
        total += weight * function(low + index * step)
    return total * step / (3 * (high - low))


def band_excess_above(labels: list[str], probs: list[float], threshold: float) -> float:
    """E[(T - threshold)+] under a band-uniform distribution."""
    width = band_widths(labels)
    total = 0.0
    for label, prob in zip(labels, probs):
        if prob is None or prob <= 0:
            continue
        low, high, point = parse_band(label)
        low, high = truncate(low, high, width)
        if point:
            total += prob * max(low - threshold, 0.0)
        else:
            total += prob * integrate(lambda t: max(t - threshold, 0.0), low, high)
    return total


def band_excess_prob(labels: list[str], probs: list[float], threshold: float) -> float:
    """P(T > threshold) under a band-uniform distribution."""
    width = band_widths(labels)
    total = 0.0
    for label, prob in zip(labels, probs):
        if prob is None or prob <= 0:
            continue
        low, high, point = parse_band(label)
        low, high = truncate(low, high, width)
        if point:
            total += prob * (1.0 if low > threshold else 0.0)
        else:
            total += prob * integrate(lambda t: 1.0 if t > threshold else 0.0, low, high)
    return total


def band_rr_excess(
    labels: list[str], probs: list[float], mmt: float, beta: float, shift: float = 0.0
) -> float:
    """E[RR(T) - 1] with RR(T) = exp(beta * (T - mmt)+), optionally shifted."""
    width = band_widths(labels)
    total = 0.0
    for label, prob in zip(labels, probs):
        if prob is None or prob <= 0:
            continue
        low, high, point = parse_band(label)
        low, high = truncate(low, high, width)
        low += shift
        high += shift
        if point:
            value = math.exp(beta * max(low - mmt, 0.0)) - 1.0
        else:
            value = integrate(
                lambda t: math.exp(beta * max(t - mmt, 0.0)) - 1.0, low, high
            )
        total += prob * value
    return total


def claim_price(labels: list[str], probs: list[float], threshold: float) -> float:
    """Price of a claim paying 1 USD per degree of excess heat above threshold.

    The ladder legs are mutually exclusive binaries that pay 1 USD each, so a
    portfolio with weights ``c_i`` (the band average of the claim) pays the
    claim.  Its price is ``sum(c_i * p_i)``.
    """
    width = band_widths(labels)
    total = 0.0
    for label, prob in zip(labels, probs):
        if prob is None or prob <= 0:
            continue
        low, high, point = parse_band(label)
        low, high = truncate(low, high, width)
        if point:
            value = max(low - threshold, 0.0)
        else:
            value = integrate(lambda t: max(t - threshold, 0.0), low, high)
        total += prob * value
    return total


def tail_probability(labels: list[str], probs: list[float], level: float) -> float:
    """P(T >= level) under a band-uniform distribution."""
    width = band_widths(labels)
    total = 0.0
    for label, prob in zip(labels, probs):
        if prob is None or prob <= 0:
            continue
        low, high, point = parse_band(label)
        low, high = truncate(low, high, width)
        if point:
            total += prob * (1.0 if low >= level else 0.0)
        else:
            total += prob * integrate(lambda t: 1.0 if t >= level else 0.0, low, high)
    return total


# --- climatology ---------------------------------------------------------
def acis_daily_max(sid: str, start: str, end: str) -> list[tuple[str, float]]:
    """Daily maximum temperature series from RCC-ACIS (Fahrenheit)."""
    cache = CACHE / f"acis_maxt_{sid}_{start}_{end}.json"
    if cache.exists():
        payload = json.loads(cache.read_text(encoding="utf-8"))
    else:
        query = urllib.parse.urlencode(
            {
                "sid": sid,
                "sdate": start,
                "edate": end,
                "elems": "maxt",
                "output": "json",
            }
        )
        payload = http_json(f"https://data.rcc-acis.org/StnData?{query}")
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(payload), encoding="utf-8")
    rows = payload.get("data", []) if isinstance(payload, dict) else payload
    series = []
    for row in rows or []:
        if not isinstance(row, (list, tuple)) or len(row) < 2:
            continue
        stamp, value = row[0], row[1]
        try:
            number = float(value)
        except (TypeError, ValueError):
            continue
        series.append((str(stamp)[:10], number))
    return series


def open_meteo_daily_max(lat: float, lon: float, start: str, end: str) -> list[tuple[str, float]]:
    cache = CACHE / f"om_{lat}_{lon}_{start}_{end}.json"
    if cache.exists():
        payload = json.loads(cache.read_text(encoding="utf-8"))
    else:
        query = urllib.parse.urlencode(
            {
                "latitude": lat,
                "longitude": lon,
                "start_date": start,
                "end_date": end,
                "daily": "temperature_2m_max",
                "timezone": "UTC",
            }
        )
        payload = http_json(
            f"https://archive-api.open-meteo.com/v1/archive?{query}"
        )
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(payload), encoding="utf-8")
    daily = payload.get("daily", {}) or {}
    times = daily.get("time", []) or []
    values = daily.get("temperature_2m_max", []) or []
    return [
        (stamp, float(value))
        for stamp, value in zip(times, values)
        if value is not None
    ]


def city_climatology(city: str) -> list[tuple[str, float]]:
    """1991-2025 daily-maximum climatology for one city, in Fahrenheit."""
    config = CITIES[city]
    start, end = "1991-01-01", "2025-12-31"
    if config.get("acis"):
        series = acis_daily_max(config["acis"], start, end)
        return [(stamp, value) for stamp, value in series]
    lat, lon = REANALYSIS[city][0], REANALYSIS[city][1]
    series = open_meteo_daily_max(lat, lon, start, end)
    return [(stamp, value * 9 / 5 + 32) for stamp, value in series]


def calibrate_beta(
    climatology: list[tuple[str, float]], mmt: float, target_share: float
) -> float:
    """Elasticity (per degree Fahrenheit) reproducing a published heat share.

    The model's annual heat-attributable share of deaths is the average over
    the year of ``E[RR(T) - 1]`` where ``T`` follows the climatological
    distribution of that calendar date.
    """
    by_date: dict[str, list[float]] = {}
    for stamp, value in climatology:
        by_date.setdefault(stamp[5:], []).append(value)

    def annual_share(beta: float) -> float:
        shares = []
        for values in by_date.values():
            mean = sum(values) / len(values)
            # A narrow normal around the calendar-date mean is enough for a
            # calibration of the annual average; the ladder itself is only
            # used for the event-level computations.
            spread = statistics.pstdev(values) if len(values) > 1 else 0.0
            if spread <= 0:
                excess = math.exp(beta * max(mean - mmt, 0.0)) - 1.0
            else:
                # numeric integration over the empirical grid
                grid = sorted(values)
                step = len(grid)
                excess = 0.0
                for index, value in enumerate(grid):
                    excess += math.exp(beta * max(value - mmt, 0.0)) - 1.0
                excess /= step
            shares.append(excess)
        return sum(shares) / len(shares)

    low, high = 0.0, 0.05
    while annual_share(high) < target_share and high < 2.0:
        high *= 2
    for _ in range(60):
        middle = (low + high) / 2
        if annual_share(middle) < target_share:
            low = middle
        else:
            high = middle
    return (low + high) / 2


# --- main ----------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample", default="research/raw/heat_daily_sample/window_1110_1124")
    parser.add_argument("--out", default="research/raw/heat_service_bridge")
    parser.add_argument("--target", default="gasparrini2015", choices=sorted(TARGET_SHARES))
    args = parser.parse_args()

    sample = Path(args.sample)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    with (sample / "probs.csv").open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            rows.append(row)

    target_share = TARGET_SHARES[args.target]

    city_stats: dict[str, dict] = {}
    for city in sorted({row["city"] for row in rows}):
        config = CITIES[city]
        climatology = city_climatology(city)
        values = [value for _, value in climatology]
        mmt = sorted(values)[int(len(values) * MMT_PERCENTILE / 100)]
        beta = calibrate_beta(climatology, mmt, target_share)
        population = POPULATION[city]
        rate = CRUDE_DEATH_RATE[COUNTRY[city]]
        baseline_deaths = population * rate / 1000.0 / 365.0
        city_stats[city] = {
            "name": config["name"],
            "unit": config["unit"],
            "population": population,
            "population_source": POPULATION_SOURCE[city],
            "country": COUNTRY[city],
            "crude_death_rate_per_1000": rate,
            "baseline_deaths_per_day": baseline_deaths,
            "mmt_f": mmt,
            "beta_per_f": beta,
            "climatology_points": len(climatology),
            "annual_heat_share_target": target_share,
        }
        print(
            f"{city}: mmt={mmt:.1f}F beta={beta:.5f}/F "
            f"baseline={baseline_deaths:.1f} deaths/day"
        )

    output_rows = []
    rows_without_prices = 0
    for row in rows:
        city = row["city"]
        stats = city_stats[city]
        mmt = stats["mmt_f"]
        beta = stats["beta_per_f"]
        labels = json.loads(row["labels"])
        probs = json.loads(row["probs"]) if row["probs"] else []
        clim = json.loads(row["climatology_probs"]) if row["climatology_probs"] else []
        if not probs or not clim:
            rows_without_prices += 1
            continue
        truth_value = row.get("truth_value")
        truth_point = [0.0] * len(labels)
        truth_index = row.get("truth_index")
        if truth_index not in (None, ""):
            truth_point[int(truth_index)] = 1.0

        excess_market = band_excess_above(labels, probs, mmt)
        excess_clim = band_excess_above(labels, clim, mmt)
        excess_truth = band_excess_above(labels, truth_point, mmt)
        exceed_market = band_excess_prob(labels, probs, mmt)
        exceed_clim = band_excess_prob(labels, clim, mmt)
        exceed_truth = band_excess_prob(labels, truth_point, mmt)

        price_market = claim_price(labels, probs, mmt)
        price_clim = claim_price(labels, clim, mmt)

        rr_market = band_rr_excess(labels, probs, mmt, beta)
        rr_clim = band_rr_excess(labels, clim, mmt, beta)
        rr_truth = band_rr_excess(labels, truth_point, mmt, beta)
        rr_market_cool = band_rr_excess(labels, probs, mmt, beta, shift=-1.0)
        rr_clim_cool = band_rr_excess(labels, clim, mmt, beta, shift=-1.0)

        base = stats["baseline_deaths_per_day"]
        damage_market = base * rr_market * VSL_2015_USD
        damage_clim = base * rr_clim * VSL_2015_USD
        damage_truth = base * rr_truth * VSL_2015_USD
        cooling_value = (rr_market - rr_market_cool) * base * VSL_2015_USD
        cooling_value_clim = (rr_clim - rr_clim_cool) * base * VSL_2015_USD

        # market tail curve: P(T >= x) at one degree steps around the MMT
        tail_market = {
            f"{level:.0f}": tail_probability(labels, probs, level)
            for level in range(int(mmt) - 2, int(mmt) + 14)
        }
        tail_clim = {
            f"{level:.0f}": tail_probability(labels, clim, level)
            for level in range(int(mmt) - 2, int(mmt) + 14)
        }
        marginal_market = (tail_market[f"{int(mmt) + 1:.0f}"] - tail_market[f"{int(mmt):.0f}"])
        marginal_clim = (tail_clim[f"{int(mmt) + 1:.0f}"] - tail_clim[f"{int(mmt):.0f}"])
        # The ladder legs pay 1 USD each, so the price of a claim paying
        # 1 USD per degree of excess heat is the market's implied expected
        # heat load in dollars.  The dollar size of that claim is set by the
        # contract notional (1 USD), not by the city; comparing it with the
        # societal damage per degree therefore needs an explicit notional
        # assumption and is left to the write-up, not to this script.
        social_marginal_per_f = (
            base * beta * math.exp(beta * max(mmt + 1 - mmt, 0.0)) * VSL_2015_USD
        )

        output_rows.append(
            {
                "city": city,
                "observation_date": row["observation_date"],
                "reading": row["reading"],
                "coherent": row["coherent"],
                "volume": row["volume"],
                "mmt_f": mmt,
                "beta_per_f": beta,
                "excess_market_f": excess_market,
                "excess_climatology_f": excess_clim,
                "excess_truth_f": excess_truth,
                "exceed_market": exceed_market,
                "exceed_climatology": exceed_clim,
                "exceed_truth": exceed_truth,
                "claim_price_market_usd": price_market,
                "claim_price_climatology_usd": price_clim,
                "claim_risk_premium_usd": price_market - price_clim,
                "damage_market_usd": damage_market,
                "damage_climatology_usd": damage_clim,
                "damage_truth_usd": damage_truth,
                "cooling_shadow_price_usd_per_f": cooling_value,
                "cooling_shadow_price_climatology_usd_per_f": cooling_value_clim,
                "cooling_shadow_price_usd_per_100k_per_f": cooling_value
                / (population / 100_000.0),
                "damage_error_market_usd": damage_market - damage_truth,
                "damage_error_climatology_usd": damage_clim - damage_truth,
                "marginal_market_prob_per_f": marginal_market,
                "marginal_climatology_prob_per_f": marginal_clim,
                "social_marginal_usd_per_f": social_marginal_per_f,
            }
        )

    columns = list(output_rows[0].keys())
    with (out_dir / "events.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for row in output_rows:
            writer.writerow(row)

    def mean(values):
        values = [v for v in values if v is not None]
        return sum(values) / len(values) if values else None

    def block(subset):
        return {
            "events": len(subset),
            "volume": sum(float(r["volume"] or 0) for r in subset),
            "mean_excess_market_f": mean([r["excess_market_f"] for r in subset]),
            "mean_excess_climatology_f": mean([r["excess_climatology_f"] for r in subset]),
            "mean_excess_truth_f": mean([r["excess_truth_f"] for r in subset]),
            "mean_exceed_market": mean([r["exceed_market"] for r in subset]),
            "mean_exceed_climatology": mean([r["exceed_climatology"] for r in subset]),
            "mean_exceed_truth": mean([r["exceed_truth"] for r in subset]),
            "market_heat_load_above_climatology": sum(
                1
                for r in subset
                if r["excess_market_f"] > r["excess_climatology_f"]
            ),
            "mean_claim_price_market_usd": mean(
                [r["claim_price_market_usd"] for r in subset]
            ),
            "mean_claim_price_climatology_usd": mean(
                [r["claim_price_climatology_usd"] for r in subset]
            ),
            "mean_damage_market_usd": mean([r["damage_market_usd"] for r in subset]),
            "mean_damage_climatology_usd": mean([r["damage_climatology_usd"] for r in subset]),
            "mean_damage_truth_usd": mean([r["damage_truth_usd"] for r in subset]),
            "mean_cooling_shadow_price_usd_per_f": mean(
                [r["cooling_shadow_price_usd_per_f"] for r in subset]
            ),
            "mean_cooling_shadow_price_climatology_usd_per_f": mean(
                [r["cooling_shadow_price_climatology_usd_per_f"] for r in subset]
            ),
            "mean_social_marginal_usd_per_f": mean(
                [r["social_marginal_usd_per_f"] for r in subset]
            ),
            "mean_cooling_shadow_price_usd_per_100k_per_f": mean(
                [r["cooling_shadow_price_usd_per_100k_per_f"] for r in subset]
            ),
            "mean_abs_damage_error_market_usd": mean(
                [abs(r["damage_error_market_usd"]) for r in subset]
            ),
            "mean_abs_damage_error_climatology_usd": mean(
                [abs(r["damage_error_climatology_usd"]) for r in subset]
            ),
        }

    summary = {
        "sample": str(sample),
        "target": args.target,
        "target_share": target_share,
        "rows_without_prices": rows_without_prices,
        "vsl_2015_usd": VSL_2015_USD,
        "mmt_percentile": MMT_PERCENTILE,
        "parameters": {
            "beta_calibration": "per city, matching the published annual heat-attributable share",
            "crude_death_rate_source": "World Bank WDI SP.DYN.CDRT.IN (2023)",
            "vsl_source": "EPA 2024 TSD Table 22 (2015 USD)",
            "population_source": "Wikidata P1082, metropolitan area items",
        },
        "cities": city_stats,
        "overall": block(output_rows),
        "by_city": {
            city: block([r for r in output_rows if r["city"] == city])
            for city in sorted(city_stats)
        },
        "by_reading": {
            reading: block([r for r in output_rows if r["reading"] == reading])
            for reading in sorted({r["reading"] for r in output_rows})
        },
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(summary["overall"], indent=2))


if __name__ == "__main__":
    main()
