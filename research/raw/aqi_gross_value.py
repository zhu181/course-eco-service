"""Gross avoided-health-damage value for path G (ticket 16).

Ruling (ticket 16, do not re-litigate):

* The unit value is a **dose-response function** (PM2.5 concentration →
  all-cause mortality per 10 µg/m³), not EPA benefit-per-ton; the BPT
  document is cited only as the avoided-loss comparison and is not adopted.
* The exposure proxy is the **regional maximum AQI** (the contract's own
  resolution quantity).  The regional maximum is >= the population-weighted
  exposure, so the damage computed from it is an **overestimate** and the
  gross value is an **upper bound**.  This direction is declared, not tested.
* Only the **gross value + structural upper bound** is reported — the same
  termination condition as path A (§2.5.1): the gross avoided damage is not
  the present value of the service flow, and no service-flow present value
  is computed here.

External parameters, all recorded with source and version:

* Dose-response: Krewski et al. (2009), ACS cohort, all-cause mortality,
  RR = 1.06 per 10 µg/m³ PM2.5 — the central relative risk used in EPA
  BenMAP-Box.  Linearised: beta = ln(1.06)/10 per µg/m³.
* Counterfactual concentration: 5 µg/m³ (WHO 2021 annual AQ guideline),
  declared assumption.
* AQI → PM2.5 concentration: EPA 2024 AQI breakpoints (March 2024 revision,
  AQI Technical Assistance Document), linear interpolation within a band.
* VSL = 8,705,114 USD (2015 dollars), EPA (2024) "Estimating PM2.5- and
  Ozone-Attributable Health Benefits: 2024 Update", Table 22 — the same
  value path J uses (research/raw/heat_service_bridge.py).
* Baseline mortality: crude death rate 9.2 / 1000 / year (World Bank WDI
  SP.DYN.CDRT.IN, USA 2023) — same as path J.
* Population: metro areas, Wikidata P1082 largest claim — same convention
  as path J; Columbus and Philadelphia fetched this round.

Also does the ±3-day analog-anchor sensitivity (ticket 15 question 5):
recomputes the conditional analog pool at anchors July 14 / 17 / 20 from the
episode lists in ``research/raw/aqi_analog_baseline/summary.json``.

AirNow daily archives enter the frozen-snapshot system as family
``"airnow_daily"`` snapshots under ``data/raw/<utc stamp>_airnow/`` (ticket 15
question 3, resolved): one byte-for-byte ``<YYYYMMDD>_daily_data_v2.dat`` per
UTC day plus a ``manifest.json``.  The replay prefers the registered snapshot
(passed via ``--snapshot`` or auto-discovered as the newest
``data/raw/*_airnow`` directory) and only falls back to the git-ignored
``research/_cache/aqi_daily/`` tree when no snapshot exists.

Outputs land in ``research/raw/aqi_gross_value/``.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from aqi_city_probe import REGIONS, daily_pm25, region_max  # noqa: E402
from course_eco_service.pipeline import snapshot as snapshot_io  # noqa: E402

# --- external unit values --------------------------------------------------
VSL_2015_USD = 8_705_114.0
CRUDE_DEATH_RATE_USA = 9.2  # per 1000 per year, WDI SP.DYN.CDRT.IN 2023
RR_PER_10_UG = 1.06  # Krewski et al. (2009), ACS cohort, all-cause
BETA_PER_UG = math.log(RR_PER_10_UG) / 10.0
COUNTERFACTICAL_UG = 5.0  # WHO 2021 annual AQG

# EPA 2024 AQI breakpoints for PM2.5-24hr (concentration in µg/m³).
AQI_BANDS = [
    (0, 50, 0.0, 12.0),
    (51, 100, 12.1, 35.4),
    (101, 150, 35.5, 55.4),
    (151, 200, 55.5, 150.4),
    (201, 300, 150.5, 250.4),
    (301, 500, 250.5, 500.4),
]

POPULATION = {
    "NYC": 19_940_274,
    "Chicago": 10_055_638,
    "Columbus": 2_138_926,
    "Philadelphia": 6_245_051,
}
POPULATION_SOURCE = {
    "NYC": "Wikidata Q683705 P1082 (path J convention)",
    "Chicago": "Wikidata Q1754965 P1082 (path J convention)",
    "Columbus": "Wikidata Q5149985 (Columbus metropolitan area) P1082",
    "Philadelphia": "Wikidata Q1925894 (Philadelphia metropolitan area) P1082, largest claim",
}


def aqi_to_ug(aqi: int) -> float:
    """Linear interpolation within the EPA 2024 PM2.5 AQI breakpoint bands.

    AirNow files can report AQI > 500 (off-scale, e.g. the 2026 Chicago smoke
    day); those are extrapolated on the top band's slope so the concentration
    stays monotone in the AQI.  The 2024 table ends at AQI 500 = 500.4 µg/m³.
    """
    for lo, hi, clo, chi in AQI_BANDS:
        if lo <= aqi <= hi:
            return clo + (aqi - lo) * (chi - clo) / (hi - lo)
    if aqi > 500:
        lo, hi, clo, chi = AQI_BANDS[-1]
        return clo + (aqi - lo) * (chi - clo) / (hi - lo)
    raise ValueError(f"AQI {aqi} out of range")


def days_in_range(start: date, end: date) -> list[date]:
    out, day = [], start
    while day <= end:
        out.append(day)
        day += timedelta(days=1)
    return out


def series_from_snapshot(snapshot_dir: Path, start: date, end: date) -> dict[str, dict[str, int]]:
    """Build the per-day county AQI map from a registered ``airnow_daily`` snapshot."""
    files = snapshot_io.airnow_daily_files(snapshot_dir)
    missing = [d.isoformat() for d in days_in_range(start, end) if d.isoformat() not in files]
    if missing:
        raise FileNotFoundError(
            f"snapshot {snapshot_dir} does not cover: {', '.join(missing)}")
    return {day: snapshot_io.parse_airnow_daily(path.read_bytes())
            for day, path in files.items() if start.isoformat() <= day <= end.isoformat()}


def resolve_snapshot_dir(explicit: str | None) -> Path | None:
    """Explicit ``--snapshot`` wins; else the newest ``data/raw/*_airnow``."""
    if explicit:
        return Path(explicit)
    try:
        return snapshot_io.latest_airnow_daily()
    except FileNotFoundError:
        return None


def snapshot_label(snapshot_dir: Path) -> str:
    """Repo-relative POSIX path when possible (keeps summary.json portable)."""
    try:
        return snapshot_dir.resolve().relative_to(Path(__file__).resolve().parents[2]).as_posix()
    except ValueError:
        return snapshot_dir.as_posix()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--snapshot", default=None,
        help="AirNow daily snapshot directory under data/raw (default: the newest "
             "data/raw/*_airnow directory; falls back to research/_cache/aqi_daily)")
    args = parser.parse_args()

    out_dir = Path(__file__).resolve().parent / "aqi_gross_value"
    out_dir.mkdir(parents=True, exist_ok=True)

    # --- exposure segments from the AirNow archive (recomputed) ----------
    start, end = date(2026, 7, 14), date(2026, 7, 28)
    snapshot_dir = resolve_snapshot_dir(args.snapshot)
    if snapshot_dir is not None:
        series = series_from_snapshot(snapshot_dir, start, end)
        airnow_input = {
            "mode": "registered_snapshot",
            "snapshot": snapshot_label(snapshot_dir),
            "family": snapshot_io.manifest(snapshot_dir).get("family"),
        }
    else:
        cache = Path("research/_cache/aqi_daily")
        series = daily_pm25(start, end, cache)
        airnow_input = {"mode": "cache_fallback", "cache": str(cache)}
    exposure: dict[str, dict] = {}
    for city, membership in REGIONS.items():
        region = {day: region_max(counties, membership["core"]) for day, counties in series.items()}
        days_sorted = sorted(region)
        exposed = [d for d in days_sorted if region[d] is not None and region[d] >= 100]
        # contiguous episode containing the peak day (matches §17.2's segment
        # definition; later isolated >=100 days are separate episodes)
        if exposed:
            peak_day = max(exposed, key=lambda d: region[d])
            lo = hi = days_sorted.index(peak_day)
            while lo > 0 and days_sorted[lo - 1] in exposed:
                lo -= 1
            while hi < len(days_sorted) - 1 and days_sorted[hi + 1] in exposed:
                hi += 1
            exposed = days_sorted[lo:hi + 1]
        else:
            peak_day = None
        exposure[city] = {
            "exposure_days": exposed,
            "n_exposure_days": len(exposed),
            "peak_aqi": region[peak_day] if peak_day else None,
            "peak_day": peak_day,
            "daily": {d: region[d] for d in exposed},
        }

    # --- gross avoided damage per city ------------------------------------
    per_city = {}
    for city, exp in exposure.items():
        pop = POPULATION[city]
        base_daily_deaths = pop * CRUDE_DEATH_RATE_USA / 1000.0 / 365.0
        total_excess = 0.0
        daily_rows = []
        for day in exp["exposure_days"]:
            aqi = exp["daily"][day]
            conc = aqi_to_ug(aqi)
            delta = max(0.0, conc - COUNTERFACTICAL_UG)
            excess = base_daily_deaths * (math.exp(BETA_PER_UG * delta) - 1.0)
            total_excess += excess
            daily_rows.append({
                "day": day, "aqi": aqi, "pm25_ug": round(conc, 1),
                "excess_deaths": round(excess, 4),
                "gross_usd": round(excess * VSL_2015_USD, 2),
            })
        gross = total_excess * VSL_2015_USD
        per_city[city] = {
            "population": pop,
            "population_source": POPULATION_SOURCE[city],
            "base_daily_deaths": round(base_daily_deaths, 2),
            "n_exposure_days": exp["n_exposure_days"],
            "peak_aqi": exp["peak_aqi"],
            "peak_day": exp["peak_day"],
            "daily": daily_rows,
            "total_excess_deaths": round(total_excess, 3),
            "gross_usd": round(gross, 2),
            "gross_per_exposure_day_usd": round(gross / max(exp["n_exposure_days"], 1), 2),
        }

    # --- ±3-day analog-anchor sensitivity (ticket 15 Q5) -------------------
    analog = json.load(open(
        Path(__file__).resolve().parent / "aqi_analog_baseline" / "summary.json",
        encoding="utf-8"))
    episodes = analog["episodes"]

    def pool_at(anchor_month_day: str) -> dict:
        out = {}
        for city, per_year in episodes.items():
            n = 0
            for year, eps in per_year.items():
                for ep in eps:
                    if ep["onset"][5:] <= anchor_month_day <= ep["last"][5:]:
                        n += 1
            out[city] = n
        return out

    anchors = {"jul_14": pool_at("07-14"), "jul_17_baseline": pool_at("07-17"),
               "jul_20": pool_at("07-20")}

    summary = {
        "unit_value": {
            "dose_response": "Krewski et al. (2009) ACS cohort, all-cause mortality, "
                             f"RR = {RR_PER_10_UG} per 10 µg/m³ PM2.5 (EPA BenMAP-Box central CRF); "
                             f"beta = ln(1.06)/10 per µg/m³ = {BETA_PER_UG:.6f}",
            "counterfactual_concentration_ug": COUNTERFACTICAL_UG,
            "counterfactual_source": "WHO 2021 annual AQ guideline (declared assumption)",
            "aqi_to_concentration": "EPA 2024 PM2.5-24hr AQI breakpoints (March 2024 revision), linear within band",
            "vsl_2015_usd": VSL_2015_USD,
            "vsl_source": "EPA (2024) Estimating PM2.5- and Ozone-Attributable Health "
                          "Benefits: 2024 Update, Table 22 (same value as path J)",
            "crude_death_rate_per_1000": CRUDE_DEATH_RATE_USA,
            "crude_death_rate_source": "World Bank WDI SP.DYN.CDRT.IN, USA 2023 (same as path J)",
            "benefit_per_ton_comparison": "EPA Technical Support Document 'Estimating the "
                                          "Benefit per Ton of Reducing PM2.5 and Ozone Precursors "
                                          "from 21 Sectors' — cited as the avoided-loss comparison "
                                          "only, NOT adopted as the unit value (ticket 16 answer)",
        },
        "proxy_bias": "Regional maximum AQI >= population-weighted exposure => concentration "
                      "overstates the population's exposure => gross value is an UPPER BOUND. "
                      "Direction declared in ticket 16; magnitude quantified in research/raw/aqi_proxy_bias/ (see research/ecosystem-service-contract-paths.md section 29).",
        "crf_extrapolation_caveat": "The Krewski CRF was validated on ambient annual means "
                      "(roughly 5-30 µg/m³). The 2026 Chicago smoke days reach ~505 µg/m³ "
                      "(AQI 511), far outside that range, and the exponential form is "
                      "extrapolated linearly in log-risk. The reported gross values are "
                      "therefore structural upper bounds illustrating path G's boundary, "
                      "NOT usable service-flow estimates (path-A-type termination).",
        "termination_condition": "Same type as path A (§2.5.1): gross avoided damage is not the "
                                 "present value of the service flow; no service-flow PV computed.",
        "exposure_2026": exposure,
        "gross_value": per_city,
        "gross_total_usd": round(sum(v["gross_usd"] for v in per_city.values()), 2),
        "anchor_sensitivity": {
            "note": "Conditional analog pool = smoke episodes (2019-2025 June-Aug, from "
                    "aqi_analog_baseline) still active on the anchor day. Baseline anchor is "
                    "July 17 (the day the contracts were created); ±3 days widen it.",
            "pools": anchors,
            "conclusion": "Even widened to ±3 days the conditional pool stays near zero "
                          "(each city <= a handful of episodes in 7 years), so no calibration "
                          "statement becomes available; the 'no usable baseline' finding is "
                          "not an artifact of the anchor width.",
        },
        "airnow_input": airnow_input,
        "airnow_snapshot_note": "AirNow archives enter data/raw/ as family 'airnow_daily' "
                                  "snapshots (one byte-for-byte <YYYYMMDD>_daily_data_v2.dat per "
                                  "UTC day + manifest.json); this replay prefers the registered "
                                  "snapshot and only falls back to the git-ignored "
                                  "research/_cache/aqi_daily/ tree when no snapshot exists "
                                  "(ticket 15 Q3, resolved).",
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n"
    )

    print(f"{'city':13s} {'days':>4s} {'peakAQI':>7s} {'excess deaths':>13s} {'gross USD':>14s}")
    for city, v in per_city.items():
        print(f"{city:13s} {v['n_exposure_days']:4d} {str(v['peak_aqi']):>7s} "
              f"{v['total_excess_deaths']:13.3f} {v['gross_usd']:14,.2f}")
    print(f"TOTAL gross {summary['gross_total_usd']:,.2f} USD")
    for name, pool in anchors.items():
        print(f"anchor {name}: pool {pool}")


if __name__ == "__main__":
    main()
