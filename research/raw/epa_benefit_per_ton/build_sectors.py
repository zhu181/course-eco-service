#!/usr/bin/env python
"""Snapshot EPA benefit-per-ton (BPT) tables into ``sectors.csv`` + ``summary.json``.

Ticket 16's leftover: EPA's BPT is the *avoided-loss comparison* for path G,
never its unit value.  This builder extracts the machine-readable sector tables
from the EPA 2024 BPT archive so ``compare.py`` can put a per-ton number next
to the dose-response number without any network access at comparison time.

Source (EPA 2024 BPT archive, downloaded by hand into the git-ignored
``research/_cache/epa_bpt/``):

  https://www.epa.gov/benmap/sector-based-pm25-and-ozone-benefit-ton-estimates
  https://gaftp.epa.gov/benmap/bpts/archives/2024%20bpts/2025_BPT_PM_results_newHIF.xlsx
  https://gaftp.epa.gov/benmap/bpts/archives/2024%20bpts/2025_BPT_O3_results_newHIF.xlsx
  https://gaftp.epa.gov/benmap/bpts/archives/2024%20bpts/2025_BPT_PM_results_newHIF_eaf.xlsx
  https://gaftp.epa.gov/benmap/bpts/archives/2024%20bpts/2025_BPT_O3_results_newHIF_eaf.xlsx

The XLSX files are read with the standard library only (``zipfile`` +
``xml.etree.ElementTree``): no openpyxl, no pandas.

Outputs (committed, small):
  research/raw/epa_benefit_per_ton/sectors.csv
  research/raw/epa_benefit_per_ton/summary.json

The workbook's own naming distinguishes a "lo" and a "hi" estimate for PM
(``BPT.2.lo`` / ``BPT.2.hi``).  EPA's published headline table uses the "lo"
column, so ``bpt_usd_per_ton`` here is the ``.lo`` (headline) value and
``bpt_high_usd_per_ton`` is the ``.hi`` value.  The O3 workbook has no
low/high split and instead reports short-term and long-term ozone mortality;
both are kept in the ``ozone_metric`` column.

Run from the repository root:

    python research/raw/epa_benefit_per_ton/build_sectors.py
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import math
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
CACHE = REPO / "research" / "_cache" / "epa_bpt"

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"

SOURCES = {
    "pm": {
        "file": "2025_BPT_PM_results_newHIF.xlsx",
        "url": "https://gaftp.epa.gov/benmap/bpts/archives/2024%20bpts/2025_BPT_PM_results_newHIF.xlsx",
    },
    "o3": {
        "file": "2025_BPT_O3_results_newHIF.xlsx",
        "url": "https://gaftp.epa.gov/benmap/bpts/archives/2024%20bpts/2025_BPT_O3_results_newHIF.xlsx",
    },
    "pm_eaf": {
        "file": "2025_BPT_PM_results_newHIF_eaf.xlsx",
        "url": "https://gaftp.epa.gov/benmap/bpts/archives/2024%20bpts/2025_BPT_PM_results_newHIF_eaf.xlsx",
    },
    "o3_eaf": {
        "file": "2025_BPT_O3_results_newHIF_eaf.xlsx",
        "url": "https://gaftp.epa.gov/benmap/bpts/archives/2024%20bpts/2025_BPT_O3_results_newHIF_eaf.xlsx",
    },
}

# The four comparison cities' EPA locations.
CITY_REGION = {
    "NYC": {"census_division": "Mid Atlantic", "north_south_west": "NORTH"},
    "Chicago": {"census_division": "East North Central", "north_south_west": "NORTH"},
    "Columbus": {"census_division": "East North Central", "north_south_west": "NORTH"},
    "Philadelphia": {"census_division": "Mid Atlantic", "north_south_west": "NORTH"},
}

# Directly-emitted PM2.5 is the precursor that matches a wildfire smoke plume;
# residential woodstoves is the only biomass-combustion sector among the 21.
COMPARISON_SECTOR = "residential woodstoves"
COMPARISON_PRECURSOR = "PM"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _shared_strings(archive: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in archive.namelist():
        return []
    root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
    return ["".join(t.text or "" for t in si.iter(NS + "t")) for si in root]


def _sheet_paths(archive: zipfile.ZipFile) -> dict[str, str]:
    workbook = ET.fromstring(archive.read("xl/workbook.xml"))
    rels = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
    target = {
        rel.get("Id"): rel.get("Target")
        for rel in rels
    }
    paths = {}
    for sheet in workbook.find(NS + "sheets"):
        rel_id = sheet.get(REL_NS + "id")
        paths[sheet.get("name")] = "xl/" + target[rel_id].lstrip("/")
    return paths


def read_sheet(path: Path, sheet_name: str) -> list[dict[str, str]]:
    """Return the sheet as a list of ``{column letter: value}`` dicts."""
    with zipfile.ZipFile(path) as archive:
        shared = _shared_strings(archive)
        root = ET.fromstring(archive.read(_sheet_paths(archive)[sheet_name]))
    rows: list[dict[str, str]] = []
    for row in root.iter(NS + "row"):
        values: dict[str, str] = {}
        for cell in row.iter(NS + "c"):
            letter = re.match(r"[A-Z]+", cell.get("r", "")).group()
            kind = cell.get("t")
            value_el = cell.find(NS + "v")
            if kind == "inlineStr":
                value = "".join(t.text or "" for t in cell.iter(NS + "t"))
            elif value_el is None:
                value = ""
            elif kind == "s":
                value = shared[int(value_el.text)]
            else:
                value = value_el.text or ""
            values[letter] = value.strip()
        rows.append(values)
    return rows


def table(path: Path, sheet_name: str) -> list[dict[str, str]]:
    """Header-keyed rows: the first row supplies the column names."""
    raw = read_sheet(path, sheet_name)
    if not raw:
        return []
    header = raw[0]
    out = []
    for row in raw[1:]:
        record = {}
        for letter, name in header.items():
            if name:
                record[name] = row.get(letter, "")
        if any(record.values()):
            out.append(record)
    return out


def number(value: str) -> str:
    """Keep the workbook's dollar integers as integers; blank stays blank.

    EPA's workbooks contain ``Inf`` / ``-Inf`` where the precursor's emissions
    (and therefore the denominator) are zero.  Those cells are kept verbatim
    rather than dropped, so a reader can see the division-by-zero instead of a
    silently missing row.
    """
    if value == "" or value is None:
        return ""
    try:
        parsed = float(value)
    except ValueError:
        return value
    if not math.isfinite(parsed):
        return value
    return str(int(round(parsed)))


def field(record: dict[str, str], *names: str) -> str:
    """First non-empty value among ``names`` (column names differ per sheet)."""
    for name in names:
        if record.get(name):
            return record[name]
    return ""


def pollutant_of(record: dict[str, str]) -> str:
    """The pollutant column is ``pollutant_short`` in PM, ``pollutant`` in O3."""
    return field(record, "pollutant_short", "pollutant")


def region_value(record: dict[str, str], base: str) -> str:
    """Regional sheets sometimes suffix the column with ``.region``."""
    return field(record, base + ".region", base)


SECTOR_SPELLINGS = {
    "electric arc furnaces and argonoxy.": "electric arc furnaces and argon-oxy.",
    "Boilers": "boilers",
    "ICE": "ice",
}


def canonical_sector(name: str) -> str:
    return SECTOR_SPELLINGS.get(name.strip(), name.strip())


def add_row(rows, *, source_file, scope, sector, precursor, region_type,
            region, ozone_metric, central, high):
    rows.append({
        "source_file": source_file,
        "scope": scope,
        "year": "2025",
        "sector": sector,
        "precursor": precursor,
        "region_type": region_type,
        "region": region,
        "ozone_metric": ozone_metric,
        "discount_pct": "2",
        "bpt_usd_per_ton": number(central),
        "bpt_high_usd_per_ton": number(high),
        "unit_basis": "2016 USD",
    })


def pm_rows(path: Path, source_file: str) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    # In the national/regional sheets the pollutant is a *column* (one row per
    # sector x pollutant); in the most-sectors sheets it is a column *header*.
    for record in table(path, "PM_national_results"):
        pollutant = pollutant_of(record)
        if not pollutant:
            continue
        add_row(rows, source_file=source_file, scope="pm25",
                sector=canonical_sector(record["sectorname"]),
                precursor=pollutant,
                region_type="national", region="national", ozone_metric="",
                central=record.get("BPT.2.lo", ""),
                high=record.get("BPT.2.hi", ""))
    for record in table(path, "PM_regional_results"):
        pollutant = pollutant_of(record)
        if not pollutant:
            continue
        add_row(rows, source_file=source_file, scope="pm25",
                sector=canonical_sector(record["sectorname"]),
                precursor=pollutant,
                region_type="census_division",
                region=record.get("region", ""), ozone_metric="",
                central=region_value(record, "BPT.2.lo"),
                high=region_value(record, "BPT.2.hi"))
    # "most sectors" are regionalised to NORTH / SOUTH / WEST only.
    central_rows = table(path, "most_sectors_low_2")
    high_rows = table(path, "most_sectors_high_2")
    high_by_sector = {r["sectorname"]: r for r in high_rows}
    for record in central_rows:
        sector_label = record["sectorname"]
        base_sector, _, region = sector_label.rpartition(" - ")
        high = high_by_sector.get(sector_label, {})
        for precursor in ("PM", "SO2", "NOX", "NH3"):
            if precursor not in record:
                continue
            add_row(rows, source_file=source_file, scope="pm25",
                    sector=canonical_sector(base_sector), precursor=precursor,
                    region_type="north_south_west", region=region,
                    ozone_metric="",
                    central=record.get(precursor, ""),
                    high=high.get(precursor, ""))
    return rows


def o3_rows(path: Path, source_file: str) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []

    def add(sector, precursor, region_type, region, central_short,
            central_long):
        for metric, value in (("short", central_short),
                              ("long", central_long)):
            add_row(rows, source_file=source_file, scope="o3",
                    sector=sector, precursor=precursor,
                    region_type=region_type, region=region,
                    ozone_metric=metric, central=value, high="")

    for record in table(path, "O3_national_results"):
        pollutant = pollutant_of(record)
        if not pollutant:
            continue
        add(canonical_sector(record.get("sectorname", "")), pollutant,
            "national", "national",
            record.get("BPT.2.short", ""), record.get("BPT.2.long", ""))
    for record in table(path, "O3_regional_results"):
        pollutant = pollutant_of(record)
        if not pollutant:
            continue
        add(canonical_sector(record.get("sectorname", "")), pollutant,
            "census_division", record.get("region", ""),
            region_value(record, "BPT.2.short"),
            region_value(record, "BPT.2.long"))
    short_rows = table(path, "most_sectors_short_2")
    long_rows = table(path, "most_sectors_long_2")
    long_by_sector = {r["sectorname"]: r for r in long_rows}
    for record in short_rows:
        sector_label = record["sectorname"]
        base_sector, _, region = sector_label.rpartition(" - ")
        long_record = long_by_sector.get(sector_label, {})
        for precursor in ("NOX", "VOC"):
            if precursor not in record:
                continue
            add(canonical_sector(base_sector), precursor,
                "north_south_west", region,
                record.get(precursor, ""), long_record.get(precursor, ""))
    return rows


def eaf_rows(path: Path, source_file: str, scope: str) -> list[dict[str, str]]:
    """The EAF companion workbook holds a single combined sector."""
    sector = "eaf & iis combined"
    rows: list[dict[str, str]] = []
    national_sheet = "PM_national_results" if scope == "pm25" else "O3_national_results"
    regional_sheet = "PM_regional_results" if scope == "pm25" else "O3_regional_results"
    for record in table(path, national_sheet):
        pollutant = pollutant_of(record)
        if not pollutant:
            continue
        if scope == "pm25":
            add_row(rows, source_file=source_file, scope=scope,
                    sector=sector, precursor=pollutant,
                    region_type="national", region="national",
                    ozone_metric="", central=record.get("BPT.2.lo", ""),
                    high=record.get("BPT.2.hi", ""))
        else:
            for metric, key in (("short", "BPT.2.short"),
                                ("long", "BPT.2.long")):
                add_row(rows, source_file=source_file, scope=scope,
                        sector=sector, precursor=pollutant,
                        region_type="national", region="national",
                        ozone_metric=metric,
                        central=record.get(key, ""), high="")
    for record in table(path, regional_sheet):
        region = record.get("region", "")
        pollutant = pollutant_of(record)
        if not pollutant:
            continue
        if scope == "pm25":
            add_row(rows, source_file=source_file, scope=scope,
                    sector=sector, precursor=pollutant,
                    region_type="north_south_west", region=region,
                    ozone_metric="",
                    central=region_value(record, "BPT.2.lo"),
                    high=region_value(record, "BPT.2.hi"))
        else:
            for metric, key in (("short", "BPT.2.short"),
                                ("long", "BPT.2.long")):
                add_row(rows, source_file=source_file, scope=scope,
                        sector=sector, precursor=pollutant,
                        region_type="north_south_west", region=region,
                        ozone_metric=metric,
                        central=region_value(record, key), high="")
    return rows


def dedupe(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    seen: dict[tuple, dict[str, str]] = {}
    for row in rows:
        key = tuple(row[k] for k in ("source_file", "scope", "year", "sector",
                                     "precursor", "region_type", "region",
                                     "ozone_metric", "discount_pct"))
        if key in seen:
            if seen[key] != row:
                raise SystemExit(f"conflicting duplicate rows for {key}: "
                                 f"{seen[key]} vs {row}")
            continue
        seen[key] = row
    return list(seen.values())


def slice_for_city(rows: list[dict[str, str]], city: str) -> dict:
    """The BPT values used in the comparison for one city."""
    location = CITY_REGION[city]
    division = location["census_division"]
    north_south = location["north_south_west"]

    def pick(region_type, region):
        for row in rows:
            if (row["scope"] == "pm25"
                    and row["sector"] == COMPARISON_SECTOR
                    and row["precursor"] == COMPARISON_PRECURSOR
                    and row["region_type"] == region_type
                    and row["region"] == region):
                return row
        raise SystemExit(f"no BPT row for {city} in {region_type}={region}")

    return {
        "census_division": division,
        "north_south_west_region": north_south,
        "sector": COMPARISON_SECTOR,
        "precursor": COMPARISON_PRECURSOR,
        "national": pick("national", "national"),
        "north_south_west_row": pick("north_south_west", north_south),
        "census_division_row": None,
        "census_division_note": (
            "EPA only publishes Census-division BPT for boilers and ICE; for "
            "residential woodstoves the finest regional split is "
            "NORTH / SOUTH / WEST, so all four cities' regional value is the "
            "NORTH row."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", default=str(CACHE),
                        help="directory holding the downloaded EPA workbooks")
    args = parser.parse_args()
    cache = Path(args.cache)

    missing = [spec["file"] for spec in SOURCES.values()
               if not (cache / spec["file"]).exists()]
    if missing:
        raise SystemExit(
            "missing workbooks in the cache; download them first: "
            + ", ".join(missing))

    rows: list[dict[str, str]] = []
    files = {}
    for key, spec in SOURCES.items():
        path = cache / spec["file"]
        stat = path.stat()
        files[key] = {
            "file": spec["file"],
            "url": spec["url"],
            "sha256": sha256(path),
            "bytes": stat.st_size,
            "downloaded_utc": dt.datetime.fromtimestamp(
                stat.st_mtime, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        if key == "pm":
            rows += pm_rows(path, spec["file"])
        elif key == "o3":
            rows += o3_rows(path, spec["file"])
        elif key == "pm_eaf":
            rows += eaf_rows(path, spec["file"], "pm25")
        else:
            rows += eaf_rows(path, spec["file"], "o3")

    rows = dedupe(rows)
    rows.sort(key=lambda r: (r["scope"], r["region_type"], r["region"],
                             r["sector"], r["precursor"], r["ozone_metric"]))

    fieldnames = ["source_file", "scope", "year", "sector", "precursor",
                  "region_type", "region", "ozone_metric", "discount_pct",
                  "bpt_usd_per_ton", "bpt_high_usd_per_ton", "unit_basis"]
    with (HERE / "sectors.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    sectors = sorted({r["sector"] for r in rows})
    # Cross-sector spread for directly-emitted PM2.5 (2% central, national).
    pm_direct = sorted(
        (int(r["bpt_usd_per_ton"]), r["sector"]) for r in rows
        if r["scope"] == "pm25" and r["precursor"] == "PM"
        and r["region_type"] == "national"
        and r["bpt_usd_per_ton"].lstrip("-+").isdigit())
    slices = {city: slice_for_city(rows, city) for city in CITY_REGION}

    gross_summary = REPO / "research" / "raw" / "aqi_gross_value" / "summary.json"

    summary = {
        "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "purpose": (
            "Ticket 16 leftover: a per-ton comparison against the EPA BPT "
            "sector tables. BPT is an avoided-loss comparison only; it is NOT "
            "path G's unit value (the unit value stays the Krewski 2009 "
            "dose-response function)."
        ),
        "source": {
            "publisher": "US EPA, BenMAP",
            "page": "https://www.epa.gov/benmap/sector-based-pm25-and-ozone-benefit-ton-estimates",
            "tsd_page": "https://www.epa.gov/benmap/estimating-benefit-ton-reducing-directly-emitted-pm25-pm25-precursors-and-ozone-precursors",
            "tsd_pdf": "https://www.epa.gov/system/files/documents/2021-10/source-apportionment-tsd-oct-2021_0.pdf",
            "archive": "https://gaftp.epa.gov/benmap/bpts/archives/2024%20bpts/",
            "files": files,
            "version_year": 2024,
            "analysis_year": 2025,
            "valuation": "2016 USD",
            "discount_rate": "2% (the headline table's rate; 3% and 7% exist in the workbook but are not extracted)",
            "mortality_risk": "Turner et al. (2015) PM2.5 and ozone mortality risk estimates (per the EPA page)",
            "retrieved_utc": max(v["downloaded_utc"] for v in files.values()),
            "retrieved_note": (
                "download timestamps are the cache files' mtimes; the files were "
                "fetched in this round with curl from the EPA archive above"
            ),
            "archive_listing": "research/_cache/epa_bpt/2024_listing.html",
        },
        "coverage": {
            "scopes": {
                "pm25": "benefits of reducing directly-emitted PM2.5 and PM2.5 precursors (PM, SO2, NOX, NH3)",
                "o3": "benefits of reducing ozone precursors (NOX, VOC)",
            },
            "regions": {
                "national": "one row per sector x precursor",
                "census_division": "9 Census divisions, but only for boilers and ICE",
                "north_south_west": "NORTH / SOUTH / WEST, the regionalisation EPA gives the other sectors",
            },
            "states": "state-level sheets exist in the workbooks (boilers, ICE) but are not extracted",
            "sectors_in_main_workbooks": 18,
            "sectors_in_eaf_workbook": 1,
            "sector_list": sectors,
            "ozone_metrics": ["short", "long"],
            "note": (
                "The PM workbook splits each estimate into '.lo' and '.hi'; "
                "EPA's published headline table uses '.lo', so bpt_usd_per_ton "
                "is the '.lo' value and bpt_high_usd_per_ton the '.hi' value. "
                "The O3 workbook has no lo/hi split and instead reports "
                "short- and long-term ozone mortality (ozone_metric)."
            ),
        },
        "columns": {
            "source_file": "workbook the row came from",
            "scope": "pm25 | o3",
            "sector": "EPA sector label",
            "precursor": "PM | SO2 | NOX | NH3 | VOC",
            "region_type": "national | census_division | north_south_west",
            "region": "region label, or 'national'",
            "ozone_metric": "short | long | blank (PM rows)",
            "discount_pct": "2 (only 2% extracted)",
            "bpt_usd_per_ton": "2% headline ('.lo') benefit per ton, 2016 USD",
            "bpt_high_usd_per_ton": "2% '.hi' benefit per ton, 2016 USD (PM only)",
            "unit_basis": "2016 USD",
        },
        "comparison_slice": {
            "why_this_sector": (
                "A wildfire smoke plume is directly-emitted PM2.5 from biomass "
                "combustion; EPA's 21 sectors contain no wildfire sector, so "
                "residential woodstoves (the only biomass-combustion sector) is "
                "used as the closest sector analogue. The four cities all sit in "
                "EPA's NORTH region."
            ),
            "cities": slices,
            "pm_direct_national_cross_sector": {
                "min": {"bpt_usd_per_ton": pm_direct[0][0],
                        "sector": pm_direct[0][1]},
                "max": {"bpt_usd_per_ton": pm_direct[-1][0],
                        "sector": pm_direct[-1][1]},
                "n_sectors": len(pm_direct),
            },
        },
        "area_assumption": {
            "status": "declared approximation",
            "problem": (
                "research/raw/aqi_gross_value/summary.json records population "
                "but no metropolitan area, and the Census Gazetteer/API is "
                "HTTP 403 from this network. Two footprints are therefore "
                "carried side by side."
            ),
            "core_county_km2": {
                "note": (
                    "land+water area of the exact core county sets that "
                    "aqi_city_probe uses to compute the regional maximum AQI; "
                    "Wikidata P2046, square miles converted at 2.589988 km2"
                ),
                "NYC": 926.24,
                "Chicago": 4233.70,
                "Columbus": 1408.0,
                "Philadelphia": 370.37,
            },
            "metro_km2": {
                "note": (
                    "metropolitan-area footprint from Wikidata P2046; the "
                    "numeric values are those cached in "
                    "research/_cache/epa_bpt/wikidata_metro_area.json "
                    "(NYC's unit label is 'square mile' but the magnitude is "
                    "the MSA land area in km2, 13,318 km2 = 5,143 sq mi; "
                    "Chicago's 28,120 km2 is the CSA footprint)"
                ),
                "NYC": 13318.0,
                "Chicago": 28120.0,
                "Columbus": 8207.7,
                "Philadelphia": 11922.0,
            },
        },
        "box_model": {
            "mass_formula": "tons = delta_C[ug/m3] * area[km2] * H[m] * 1e-6 [t per ug/m3 per km2 per m]",
            "mixing_height_m": 1000.0,
            "note": (
                "A surface concentration is converted to a mass with a box "
                "model. H = 1,000 m is a declared central assumption for a "
                "daytime mixed layer; the BPT-implied value scales linearly in "
                "H, so H = 500 m halves it and H = 1,500 m raises it by half."
            ),
        },
        "inputs": {
            "aqi_gross_value_summary": "research/raw/aqi_gross_value/summary.json",
            "aqi_gross_value_summary_sha256": sha256(gross_summary),
            "airnow_snapshot": "data/raw/20261202T110108Z_airnow",
        },
        "reproduce": {
            "build": "python research/raw/epa_benefit_per_ton/build_sectors.py",
            "compare": "python research/raw/epa_benefit_per_ton/compare.py",
        },
    }
    with (HERE / "summary.json").open("w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=1, ensure_ascii=False)
        handle.write("\n")

    print(f"wrote {len(rows)} rows to sectors.csv")
    print(f"sectors: {len(sectors)}")
    print("files:", {k: v["sha256"][:12] for k, v in files.items()})


if __name__ == "__main__":
    main()
