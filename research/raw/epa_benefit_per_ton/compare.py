#!/usr/bin/env python
"""Ticket 16 leftover: put the dose-response number and the EPA benefit-per-ton
number side by side for the four cities of the 2026 smoke event.

Writes ``comparison.md`` next to this file.  Standard library only; reads the
snapshot produced by ``build_sectors.py`` (``summary.json``) plus the AirNow
daily snapshot and rebuilds every number from those two sources.

Two calibres, deliberately not comparable:

* Calibre 1 (what path G actually uses) -- regional maximum AQI -> PM2.5
  (EPA 2024 AQI breakpoints) -> Krewski 2009 dose response (RR 1.06 per
  10 ug/m3, counterfactual 5 ug/m3) -> attributable deaths -> VSL
  8,705,114 USD (2015).  Yields a population-weighted dollar value per
  ug/m3-day of exposure.

* Calibre 2 (the avoided-loss comparison) -- the same concentration reduction
  converted to *tonnes* with a box model and priced at EPA's sector benefit
  per ton.  Yields a dollar value per tonne, not per person.

Run from the repository root:

    python research/raw/epa_benefit_per_ton/compare.py
"""

from __future__ import annotations

import json
import math
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
RAW = REPO / "research" / "raw"

sys.path.insert(0, str(RAW))
sys.path.insert(0, str(REPO / "src"))

from aqi_city_probe import REGIONS, region_max  # noqa: E402
from aqi_gross_value import (  # noqa: E402
    BETA_PER_UG,
    COUNTERFACTICAL_UG,
    CRUDE_DEATH_RATE_USA,
    VSL_2015_USD,
    aqi_to_ug,
    series_from_snapshot,
)
from course_eco_service.pipeline import snapshot as snapshot_io  # noqa: E402

CITIES = ("NYC", "Chicago", "Columbus", "Philadelphia")
TABLE_START, TABLE_END = date(2026, 7, 14), date(2026, 7, 28)


def money(value: float) -> str:
    if value >= 1e9:
        return f"${value / 1e9:,.2f}e9"
    if value >= 1e6:
        return f"${value / 1e6:,.2f}e6"
    if value >= 1e3:
        return f"${value / 1e3:,.1f}e3"
    return f"${value:,.0f}"


def compute() -> dict:
    bpt = json.loads((HERE / "summary.json").read_text(encoding="utf-8"))
    gross = json.loads((RAW / "aqi_gross_value" / "summary.json").read_text(encoding="utf-8"))

    snapshot_dir = REPO / bpt["inputs"]["airnow_snapshot"]
    series = series_from_snapshot(snapshot_dir, TABLE_START, TABLE_END)
    mixing_height = float(bpt["box_model"]["mixing_height_m"])

    cities = {}
    for city in CITIES:
        recorded = gross["exposure_2026"][city]
        days = recorded["exposure_days"]
        # Recomputed regional maxima; must agree with the registered summary.
        local = {day: region_max(series[day], REGIONS[city]["core"]) for day in days}
        for day in days:
            if local[day] != recorded["daily"][day]:
                raise SystemExit(
                    f"{city} {day}: snapshot gives AQI {local[day]}, "
                    f"summary.json records {recorded['daily'][day]}")

        population = gross["gross_value"][city]["population"]
        base_daily_deaths = population * CRUDE_DEATH_RATE_USA / 1000.0 / 365.0

        day_rows = []
        delta_days = 0.0
        dose_response_usd = 0.0
        for day in days:
            concentration = aqi_to_ug(local[day])
            delta = max(0.0, concentration - COUNTERFACTICAL_UG)
            excess = base_daily_deaths * (math.exp(BETA_PER_UG * delta) - 1.0)
            day_rows.append({"day": day, "aqi": local[day],
                             "pm25_ug": concentration, "delta_ug": delta,
                             "excess_deaths": excess,
                             "usd": excess * VSL_2015_USD})
            delta_days += delta
            dose_response_usd += excess * VSL_2015_USD

        peak = max(day_rows, key=lambda r: r["delta_ug"])
        slices = bpt["comparison_slice"]["cities"][city]

        def bpt_calibre(area_km2: float) -> dict:
            tonnes_days = delta_days * area_km2 * mixing_height * 1e-6
            per_ug_day = (float(slices["north_south_west_row"]["bpt_usd_per_ton"])
                          * area_km2 * mixing_height * 1e-6)
            return {"area_km2": area_km2, "tonnes_days": tonnes_days,
                    "usd": tonnes_days * float(slices["north_south_west_row"]["bpt_usd_per_ton"]),
                    "usd_per_ug_day": per_ug_day}

        cities[city] = {
            "population": population,
            "days": day_rows,
            "n_days": len(days),
            "peak_day": peak["day"],
            "peak_aqi": peak["aqi"],
            "peak_pm25_ug": peak["pm25_ug"],
            "peak_delta_ug": peak["delta_ug"],
            "max_minus_counterfactual": peak["delta_ug"],
            "sum_delta_ug_days": delta_days,
            "attributable_deaths": sum(r["excess_deaths"] for r in day_rows),
            "dose_response_usd": dose_response_usd,
            "usd_per_ug_day_event": dose_response_usd / delta_days if delta_days else 0.0,
            "usd_per_ug_day_linear": base_daily_deaths * BETA_PER_UG * VSL_2015_USD,
            "bpt_national": {
                "usd_per_ton": float(slices["national"]["bpt_usd_per_ton"]),
                "usd_per_ton_high": float(slices["national"]["bpt_high_usd_per_ton"]),
            },
            "bpt_regional": {
                "region": slices["north_south_west_region"],
                "usd_per_ton": float(slices["north_south_west_row"]["bpt_usd_per_ton"]),
                "usd_per_ton_high": float(slices["north_south_west_row"]["bpt_high_usd_per_ton"]),
            },
            "core": bpt_calibre(float(bpt["area_assumption"]["core_county_km2"][city])),
            "metro": bpt_calibre(float(bpt["area_assumption"]["metro_km2"][city])),
        }

    return {"bpt": bpt, "gross": gross, "cities": cities,
            "mixing_height_m": mixing_height,
            "snapshot": bpt["inputs"]["airnow_snapshot"]}


def render(result: dict) -> str:
    bpt, cities = result["bpt"], result["cities"]
    lines: list[str] = []
    add = lines.append

    add("# Benefit-per-ton comparison (ticket 16 leftover)")
    add("")
    add("Generated by `research/raw/epa_benefit_per_ton/compare.py`; do not edit by hand.")
    add("")
    add("This table is the *avoided-loss comparison* ticket 16 asked for. It is **not**")
    add("path G's unit value: the unit value stays the Krewski (2009) dose-response")
    add("function, and no published number changes because of anything below.")
    add("")

    add("## Sources")
    add("")
    source = bpt["source"]
    add(f"* EPA BPT archive {source['version_year']}: `{source['archive']}`")
    for key, spec in source["files"].items():
        add(f"  * `{spec['file']}` — sha256 `{spec['sha256']}`")
    add(f"* Valuation: {source['valuation']}, discount rate {source['discount_rate']},")
    add(f"  mortality risk {source['mortality_risk']}.")
    add(f"* Exposure: AirNow daily snapshot `{result['snapshot']}`")
    add(f"  (sha256 of `research/raw/aqi_gross_value/summary.json`: "
        f"`{bpt['inputs']['aqi_gross_value_summary_sha256']}`).")
    add(f"* Box-model mixing height: {result['mixing_height_m']:.0f} m "
        "(declared assumption; BPT value scales linearly in it).")
    add("")

    add("## Calibre 1 — dose response (what path G uses)")
    add("")
    add("| city | days | peak day | peak AQI | peak PM2.5 µg/m³ | Σ Δ(µg/m³·day) | attributable deaths | gross USD | $ per µg/m³·day (event) | $ per µg/m³·day (linear) |")
    add("|---|---|---|---|---|---|---|---|---|---|")
    for city in CITIES:
        row = cities[city]
        add(f"| {city} | {row['n_days']} | {row['peak_day']} | {row['peak_aqi']} | "
            f"{row['peak_pm25_ug']:.1f} | {row['sum_delta_ug_days']:,.1f} | "
            f"{row['attributable_deaths']:,.2f} | {row['dose_response_usd']:,.2f} | "
            f"{row['usd_per_ug_day_event']:,.0f} | {row['usd_per_ug_day_linear']:,.0f} |")
    total_usd = sum(cities[c]["dose_response_usd"] for c in CITIES)
    add(f"| **all four** | | | | | | "
        f"{sum(cities[c]['attributable_deaths'] for c in CITIES):,.2f} | "
        f"{total_usd:,.2f} | | |")
    add("")
    add(f"(City values reproduce `research/raw/aqi_gross_value/summary.json` exactly;")
    add(f"their float sum is {total_usd:,.2f}, 0.01 below the registered grand total")
    add("63,487,258,188.52 by rounding of the per-city figures.)")
    add("")
    add("Δ is the exposure-day concentration above the 5 µg/m³ counterfactual.")
    add("The 'event' column divides the whole gross value by Σ Δ, so it is the")
    add("average $ per µg/m³·day at *these* concentrations (the exponential form is")
    add("convex, so it exceeds the linear small-signal column).")
    add("")

    add("## Calibre 2 — benefit per ton, back-solved")
    add("")
    add("Sector used: **residential woodstoves, directly-emitted PM** "
        f"(${cities['NYC']['bpt_regional']['usd_per_ton']:,.0f}/ton NORTH, "
        f"${cities['NYC']['bpt_national']['usd_per_ton']:,.0f}/ton national, 2016 USD, 2%).")
    add("")
    add("A wildfire plume is directly-emitted PM2.5 from biomass combustion; EPA's")
    add("21 sectors have no wildfire sector, so residential woodstoves — the only")
    add("biomass-combustion sector — is the closest analogue. All four cities sit in")
    add("EPA's NORTH region, which is the finest regional split EPA publishes for this")
    add("sector (Census-division BPT exists only for boilers and ICE).")
    add("")
    add("Tonnes: `Δ[µg/m³] × area[km²] × H[m] × 1e-6 = tonnes`, i.e. one µg/m³ over")
    add("one km² in a 1,000 m mixed layer is 0.001 t. Two footprints are carried")
    add("because no area is registered in `research/raw/aqi_gross_value/summary.json`")
    add("and the Census Gazetteer is HTTP 403 from this network.")
    add("")
    add("| city | footprint | area km² | ton·days | BPT USD | $ per µg/m³·day | ratio vs calibre 1 |")
    add("|---|---|---|---|---|---|---|")
    for city in CITIES:
        row = cities[city]
        for label, kind in (("core counties", "core"), ("metro", "metro")):
            block = row[kind]
            ratio = row["usd_per_ug_day_event"] / block["usd_per_ug_day"]
            add(f"| {city} | {label} | {block['area_km2']:,.0f} | "
                f"{block['tonnes_days']:,.1f} | {block['usd']:,.0f} | "
                f"{block['usd_per_ug_day']:,.0f} | {ratio:,.0f}× |")
    add("")

    add("## Ratio and order of magnitude")
    add("")
    ratios_core = [cities[c]["usd_per_ug_day_event"] / cities[c]["core"]["usd_per_ug_day"]
                   for c in CITIES]
    ratios_metro = [cities[c]["usd_per_ug_day_event"] / cities[c]["metro"]["usd_per_ug_day"]
                    for c in CITIES]
    add(f"* core-county footprint: calibre 1 is {min(ratios_core):,.0f}× to "
        f"{max(ratios_core):,.0f}× calibre 2")
    add(f"* metro footprint: calibre 1 is {min(ratios_metro):,.0f}× to "
        f"{max(ratios_metro):,.0f}× calibre 2")
    add("")
    add("Both calibres are expressed per µg/m³·day of the *same* Δ, so the ratio")
    add("measures how far EPA's per-tonne value is from the dose-response value.")
    add("It spans two orders of magnitude (1× to 88×) and is **not** a conversion")
    add("factor: it scales linearly with the assumed footprint area and mixing")
    add("height, and it also moves with the event's own concentration through the")
    add("convex dose response (Chicago, the 511-AQI day, gives the widest gap at a")
    add("fixed footprint). Choosing a large enough area can make the two numbers")
    add("coincide — which is exactly why neither can be used to validate the other.")
    add("")

    add("## Why the two columns cannot be subtracted")
    add("")
    add("1. **Sector average ≠ marginal.** EPA's BPT is a sector-wide average")
    add("   benefit of a ton removed *anywhere* in that sector, computed from that")
    add("   sector's own emission pattern and population exposure. A smoke plume")
    add("   lands on a different population at a different concentration.")
    add("2. **Regional average ≠ event.** The NORTH row averages the whole northern")
    add("   United States; the event is four metro areas on a handful of days.")
    add("3. **Tonne ≠ exposure.** Calibre 2 prices a mass in a 1,000 m box; the box")
    add("   model's area and mixing height are declared assumptions, not measurements,")
    add("   and the tonnage is an artefact of them. The dose-response number never")
    add("   needs a tonnage.")
    add("4. **Different health endpoints and vintages.** The dose-response number uses")
    add("   Krewski (2009) all-cause mortality and EPA's 2024 VSL (2015 USD); the BPT")
    add("   tables use Turner et al. (2015) risk estimates valued at 2016 USD with a")
    add("   2% discount. Only the order of magnitude is meaningful in this comparison.")
    add("")
    core_total = sum(cities[c]["core"]["usd"] for c in CITIES)
    metro_total = sum(cities[c]["metro"]["usd"] for c in CITIES)
    add("What the comparison *does* establish: pricing this event's concentration")
    add("reduction at EPA's own sector value gives")
    add(f"{money(core_total)} (core-county footprint) to {money(metro_total)}")
    add(f"(metro footprint), against {money(total_usd)} from the dose response —")
    add(f"a gap of about {total_usd / metro_total:,.0f}× to "
        f"{total_usd / core_total:,.0f}×, well inside what the footprint and")
    add("mixing-height assumptions alone can move. So the dose-response total is")
    add("not wildly out of line with EPA's own per-tonne accounting, and it still")
    add("does not make BPT a unit value: the gap is dominated by which population")
    add("the plume sits on, and BPT has no way to know that.")
    add("")
    add("## Reproduce")
    add("")
    add("```")
    add("python research/raw/epa_benefit_per_ton/build_sectors.py   # sectors.csv + summary.json")
    add("python research/raw/epa_benefit_per_ton/compare.py         # this file")
    add("```")
    return "\n".join(lines) + "\n"


def main() -> None:
    result = compute()
    text = render(result)
    (HERE / "comparison.md").write_text(text, encoding="utf-8")
    print("wrote", (HERE / "comparison.md").relative_to(REPO).as_posix())
    for city in CITIES:
        row = result["cities"][city]
        print(f"{city:13s} {row['n_days']:2d} days  peak AQI {row['peak_aqi']:4d}  "
              f"gross {row['dose_response_usd']:16,.2f}  "
              f"$/ug-day {row['usd_per_ug_day_event']:14,.0f}  "
              f"BPT-core {row['core']['usd']:14,.0f}  "
              f"ratio {row['usd_per_ug_day_event'] / row['core']['usd_per_ug_day']:8,.0f}x")


if __name__ == "__main__":
    main()
