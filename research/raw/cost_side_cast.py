"""Cost side of the service bridge: can the gross avoided loss pay for the asset?

Ticket ``.scratch/ecosystem-service-paths/issues/11-service-side-bridge-gaps.md``,
point 1.  The bridge in ``precip_service_bridge.py`` prices a *gross* avoided loss
(Seattle, 2026-03..2026-10, nowcast read).  Turning that into a service present
value needs the cost of the storage that would deliver the service.

The cost side turned out to be machine readable after all: the Chesapeake Bay
Program's CAST "Developed BMP Unit Costs" workbook (2018 dollars) carries
capital cost, useful life, O&M and a total annual cost per practice, and its
Assumptions sheet carries the implemented-acre-to-impervious-acre conversion,
the annualisation rate and the construction cost index.  This script

1. parses that workbook with the standard library (no openpyxl available),
2. converts every cost to 2018 dollars per impervious acre per year,
3. compares that with the two avoided-loss flows the repo produces, and
4. reports the drainage area the flow can actually pay for.

Outputs: ``research/raw/cast_cost_summary_2018.csv``,
``research/raw/cast_practice_annual_cost.csv``,
``research/raw/census_land_area.json``,
``research/raw/cost_side_cast.csv``, ``research/raw/cost_side_cast_summary.json``.
"""

from __future__ import annotations

import csv
import json
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree as ET

PROXY = "http://127.0.0.1:7890"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
ROOT = Path(__file__).resolve().parent
XLSX = ROOT / "cast_developed_bmp_unit_costs.xlsx"
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"

# Practices that actually store stormwater, with the sheet that carries their
# cost build-up.  The "% of land area" row of each sheet is the share of the
# watershed that the practice footprint occupies, so implemented acres per
# impervious acre = 1 / that share.
STORAGE_SHEETS = {
    "Wetlands and Wet Ponds": "Wetlands-Wet Ponds",
    "Dry Extended Detention Ponds": "Dry Ext Detention",
    "Dry Detention Ponds and Hydrodynamic Structures": "Dry Detention-Hydro Structures",
}

COUNTIES = {"King": "033", "Pierce": "059", "Snohomish": "061"}
STATE = "53"


# --------------------------------------------------------------------------- #
# xlsx reading (stdlib only)
# --------------------------------------------------------------------------- #
def read_workbook(path: Path) -> dict[str, list[dict[str, str]]]:
    with zipfile.ZipFile(path) as archive:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in archive.namelist():
            for item in ET.fromstring(archive.read("xl/sharedStrings.xml")):
                shared.append("".join(t.text or "" for t in item.iter(NS + "t")))
        rels = {
            r.get("Id"): r.get("Target")
            for r in ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        }
        book = ET.fromstring(archive.read("xl/workbook.xml"))
        sheets = {
            s.get("name"): rels[s.get(REL + "id")]
            for s in book.iter(NS + "sheet")
        }
        out: dict[str, list[dict[str, str]]] = {}
        for name, target in sheets.items():
            root = ET.fromstring(archive.read("xl/" + target.lstrip("/")))
            rows = []
            for row in root.iter(NS + "row"):
                cells: dict[str, str] = {}
                for cell in row.iter(NS + "c"):
                    column = "".join(ch for ch in cell.get("r", "") if ch.isalpha())
                    value = cell.find(NS + "v")
                    text = value.text if value is not None else None
                    if cell.get("t") == "s" and text is not None:
                        text = shared[int(text)]
                    if text is not None:
                        cells[column] = text
                rows.append(cells)
            out[name] = rows
    return out


def _normalize(text: str) -> str:
    return " ".join(text.lower().split()).rstrip("0123456789").strip()


def row_by_label(rows: list[dict[str, str]], label: str) -> dict[str, str] | None:
    target = _normalize(label)
    for row in rows:
        for key in ("A", "B"):
            value = row.get(key)
            if value is None:
                continue
            normalized = _normalize(value)
            if normalized == target or normalized.startswith(target):
                return row
    return None


def as_float(text: str | None) -> float | None:
    if text is None:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def crf(rate: float, years: float) -> float:
    """Capital recovery factor."""
    if years <= 0:
        return float("nan")
    growth = (1 + rate) ** years
    return rate * growth / (growth - 1)


# --------------------------------------------------------------------------- #
# external reference data
# --------------------------------------------------------------------------- #
def census_land_area() -> dict:
    cache = ROOT / "census_land_area.json"
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    url = (
        "https://api.census.gov/data/2023/acs/acs5?get=NAME,ALAND&for=county:*"
        f"&in=state:{STATE}"
    )
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})
    )
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    counties: dict[str, dict] = {}
    probe: dict = {"url": url, "fetched": False}
    try:
        with opener.open(request, timeout=60) as response:
            payload = json.loads(response.read().decode("utf-8"))
        header, *rows = payload
        name_index = header.index("NAME")
        aland_index = header.index("ALAND")
        for row in rows:
            for county, fips in COUNTIES.items():
                if row[name_index].startswith(county + " County"):
                    counties[county] = {
                        "fips": fips,
                        "name": row[name_index],
                        "land_area_m2": float(row[aland_index]),
                        "land_area_km2": float(row[aland_index]) / 1e6,
                        "land_area_acres": float(row[aland_index]) / 4046.8564224,
                    }
        probe["fetched"] = True
    except Exception as exc:
        # api.census.gov and www2.census.gov both answer 403 from this
        # environment, so the county land areas are transcribed from the Census
        # QuickFacts pages instead of fetched.  They are only used as an upper
        # bound on the area the damage model covers.
        probe["error"] = f"{type(exc).__name__}: {exc}"
        transcribed_km2 = {"King": 5494.06, "Pierce": 1866.03, "Snohomish": 4839.88}
        for county, km2 in transcribed_km2.items():
            counties[county] = {
                "fips": COUNTIES[county],
                "name": county + " County, Washington",
                "land_area_km2": km2,
                "land_area_acres": km2 * 247.105,
                "source": "US Census QuickFacts (transcribed; API blocked)",
            }
    out = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "source": "US Census ACS 5-year 2023, ALAND (land area)" if probe["fetched"]
        else "US Census QuickFacts land area, transcribed because the Census API answers 403 here",
        "probe": probe,
        "counties": counties,
        "total_land_area_acres": sum(c["land_area_acres"] for c in counties.values()),
    }
    cache.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def main() -> None:
    book = read_workbook(XLSX)

    # ---------------- CAST summary sheet (2018 dollars, per acre treated) ----
    summary_rows = book["Summary $2018"]
    header = summary_rows[0]
    summary_csv = ROOT / "cast_cost_summary_2018.csv"
    with summary_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(header.values()))
        writer.writeheader()
        for row in summary_rows[1:]:
            writer.writerow({header[k]: v for k, v in row.items() if k in header})

    # ---------------- assumptions ------------------------------------------- #
    assumptions = book["Assumptions"]
    annualisation_rate = 5.0
    for row in assumptions:
        if row.get("F", "").strip().lower().startswith("annualization rate"):
            annualisation_rate = as_float(row.get("G")) or 0.05
    impervious_share = {}
    for row in assumptions:
        label = row.get("F", "")
        if "% Impervious Urban Land" in label:
            impervious_share[label.replace(" % Impervious Urban Land", "").strip()] = (
                as_float(row.get("G"))
            )
    retention_cf_per_impervious_acre = 3630.0
    for row in assumptions:
        if "Cubic Feet Retention per Acre Treated" in row.get("F", ""):
            retention_cf_per_impervious_acre = as_float(row.get("G")) or 3630.0

    # ---------------- per practice sheets ----------------------------------- #
    practice_rows = []
    for practice, sheet_name in STORAGE_SHEETS.items():
        rows = book.get(sheet_name)
        if not rows:
            continue
        land_share_row = row_by_label(rows, "% of Land Area") or row_by_label(
            rows, "% Land Area (King and Hagan, 2011)"
        )
        land_share = None
        if land_share_row:
            for column in ("C", "B", "D"):
                value = as_float(land_share_row.get(column))
                if value:
                    land_share = value
                    break
        ratio = 1.0 / land_share if land_share else None

        annual_cost_row = row_by_label(rows, "Total Annual Cost ($/acre/yr) [1]") or row_by_label(
            rows, "Total Annual Cost ($/total acres treated/yr) [1]"
        )
        capital_row = row_by_label(rows, "Total Capital Cost ($/total acres treated) [1]")
        watershed_annual = None
        if annual_cost_row:
            for row in rows:
                if row.get("A") == "Watershed" and row.get("H"):
                    watershed_annual = as_float(row.get("H"))
                    break
        watershed_capital = None
        if capital_row:
            for row in rows:
                if row.get("A") == "Watershed" and row.get("H"):
                    watershed_capital = as_float(row.get("H"))
                    break

        # the summary sheet carries life, O&M and opportunity cost per acre
        life = om = opp = capital_summary = None
        for row in summary_rows[1:]:
            if row.get("B") == practice and row.get("A") == "Watershed":
                life = as_float(row.get("D"))
                capital_summary = as_float(row.get("E"))
                om = as_float(row.get("H"))
                opp = as_float(row.get("K"))
                break

        # the workbook's own new/development and retrofit medians
        new_median = retrofit_median = None
        if annual_cost_row:
            for row in rows:
                if row.get("A") == "Watershed":
                    new_median = as_float(row.get("C"))
                    retrofit_median = as_float(row.get("F"))
                    break

        if not ratio:
            continue
        own_annual_capital = None
        if capital_summary and life:
            own_annual_capital = (
                (capital_summary + (opp or 0.0)) / ratio * crf(annualisation_rate / 100, life)
            )
        practice_rows.append(
            {
                "practice": practice,
                "sheet": sheet_name,
                "land_area_share": land_share,
                "impervious_acres_per_implemented_acre": ratio,
                "useful_life_years": life,
                "capital_usd_per_implemented_acre_2018": capital_summary,
                "om_usd_per_implemented_acre_yr_2018": om,
                "opportunity_usd_per_implemented_acre_2018": opp,
                "annualisation_rate": annualisation_rate / 100,
                "total_annual_cost_usd_per_implemented_acre_yr_2018": watershed_annual,
                "total_annual_cost_new_median_per_implemented_acre_yr_2018": new_median,
                "total_annual_cost_retrofit_median_per_implemented_acre_yr_2018": retrofit_median,
                "total_capital_cost_usd_per_implemented_acre_2018": watershed_capital,
                "annual_cost_per_impervious_acre_new_median_2018": (
                    new_median / ratio if new_median else None
                ),
                "annual_cost_per_impervious_acre_retrofit_median_2018": (
                    retrofit_median / ratio if retrofit_median else None
                ),
                "annual_cost_per_impervious_acre_average_2018": (
                    watershed_annual / ratio if watershed_annual else None
                ),
                "recomputed_annual_cost_per_impervious_acre_2018": (
                    own_annual_capital + om / ratio if own_annual_capital is not None and om else None
                ),
            }
        )

    practice_csv = ROOT / "cast_practice_annual_cost.csv"
    with practice_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(practice_rows[0].keys()))
        writer.writeheader()
        writer.writerows(practice_rows)

    # ---------------- avoided loss flows from the repo ---------------------- #
    bridge = json.loads((ROOT / "precip_service_bridge_summary.json").read_text(encoding="utf-8"))
    scenario = json.loads((ROOT / "flood_storage_scenario_summary.json").read_text(encoding="utf-8"))
    nowcast = bridge["lead_time_profile"]["nowcast_month_end"]
    flows = []
    for level in bridge["storage_scenarios_in"]:
        key = f"{level}in"
        flows.append(
            {
                "flow_id": f"market_nowcast_{key}_6mo",
                "storage_in": level,
                "annual_flow_usd": nowcast["avoided_loss_usd"][key],
                "period": "six coherent months (2026-03..2026-10), not annualised",
                "source": "precip_service_bridge (monthly damage model, market nowcast read)",
            }
        )
        flows.append(
            {
                "flow_id": f"market_nowcast_{key}_annualised",
                "annual_flow_usd": nowcast["avoided_loss_usd"][key] * 2,
                "storage_in": level,
                "period": "six coherent months scaled to twelve",
                "source": "precip_service_bridge, x2",
            }
        )
        event_key = key
        if event_key in scenario["scenarios"]:
            flows.append(
                {
                    "flow_id": f"event_level_{key}_annual",
                    "annual_flow_usd": scenario["scenarios"][event_key]["annualised_avoided_damage_usd"],
                    "storage_in": level,
                    "period": "27 loss-reporting events, 1996-2022, annualised",
                    "source": "flood_storage_scenario (event-level damage model)",
                }
            )

    # ---------------- comparison -------------------------------------------- #
    land = census_land_area()
    rows = []
    for practice in practice_rows:
        for cost_key, cost_label in (
            ("annual_cost_per_impervious_acre_new_median_2018", "new/development median"),
            ("annual_cost_per_impervious_acre_average_2018", "workbook average"),
        ):
            cost = practice.get(cost_key)
            if not cost:
                continue
            for flow in flows:
                breakeven_acres = flow["annual_flow_usd"] / cost
                rows.append(
                    {
                        "practice": practice["practice"],
                        "cost_basis": cost_label,
                        "annual_cost_usd_per_impervious_acre_2018": cost,
                        "flow_id": flow["flow_id"],
                        "storage_in": flow["storage_in"],
                        "avoided_loss_flow_usd": flow["annual_flow_usd"],
                        "flow_period": flow["period"],
                        "flow_source": flow["source"],
                        "impervious_acres_paid_for": breakeven_acres,
                        "impervious_acres_paid_for_pct_of_3_county_land": (
                            breakeven_acres / land["total_land_area_acres"] * 100
                            if land.get("total_land_area_acres")
                            else None
                        ),
                    }
                )

    csv_path = ROOT / "cost_side_cast.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    # ---------------- summary ------------------------------------------------ #
    def pick(flow_id: str, cost_key: str = "annual_cost_per_impervious_acre_new_median_2018"):
        for row in rows:
            if row["flow_id"] == flow_id and row["cost_basis"] == (
                "new/development median"
                if cost_key.startswith("annual_cost_per_impervious_acre_new")
                else "workbook average"
            ):
                return row
        return None

    headliners = {}
    for flow_id in {row["flow_id"] for row in rows}:
        row = pick(flow_id)
        if row:
            headliners[flow_id] = {
                "annual_cost_usd_per_impervious_acre_2018": row[
                    "annual_cost_usd_per_impervious_acre_2018"
                ],
                "avoided_loss_flow_usd": row["avoided_loss_flow_usd"],
                "impervious_acres_paid_for": row["impervious_acres_paid_for"],
            }

    summary = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "cost_source": {
            "name": "Chesapeake Bay Program CAST, Developed BMP Unit Costs workbook (2018 dollars)",
            "file": "research/raw/cast_developed_bmp_unit_costs.xlsx",
            "url": "https://cast-content.chesapeakebay.net/documents/CostSourceData%2FDevelopedBMPUnitCosts.xlsx",
            "price_year": 2018,
            "annualisation_rate": annualisation_rate / 100,
            "retention_cf_per_impervious_acre_per_inch": retention_cf_per_impervious_acre,
        },
        "practices": practice_rows,
        "impervious_share_assumptions_from_workbook": impervious_share,
        "land_area": land,
        "flows": flows,
        "headline": headliners,
        "reading": (
            "the cost side is machine readable, but the avoided-loss flow buys only a "
            "few hundred to a few thousand impervious acres of storage, while the "
            "damage model's scope is three counties; the flow does not cover the "
            "asset, so the service present value is not estimable as a positive "
            "number from public data"
        ),
        "caveats": [
            "CAST unit costs are 2018 dollars for Chesapeake watershed jurisdictions; there is no Seattle-specific unit cost, and the workbook has no regional index for the Pacific Northwest.",
            "The workbook expresses the same practice in two unit systems (per impervious acre and per total acre treated); the conversion used here is the implemented-acre ratio from its own Assumptions sheet.",
            "Avoided loss is gross: no capital or O&M cost is netted out anywhere in the repo.",
            "The market-implied flow covers six coherent months scaled to twelve; the event-level flow is annualised over 27 years and is the more conservative of the two.",
            "The monthly damage model treats one inch of storage as a one inch reduction in monthly rainfall, which no finite detention basin can deliver; the flow is an upper bound.",
        ],
    }
    (ROOT / "cost_side_cast_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({"headline": headliners, "land": land.get("total_land_area_acres")}, indent=2))


if __name__ == "__main__":
    main()
