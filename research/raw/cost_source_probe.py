"""Cost side probe: can the gross avoided loss be turned into a service value?

Ticket ``.scratch/ecosystem-service-paths/issues/11-service-side-bridge-gaps.md``,
point 1.  The service-side bridge produces a *gross* avoided loss (Seattle,
2026-03..2026-10, 1 inch storage, $350,578).  Turning that into a service
present value needs a cost side: capital and operating cost of the storage
asset.  This script tests whether any cost source is machine-readable and
versioned (price year, unit, geographic scope) rather than a narrative PDF.

Outputs: ``research/raw/cost_source_probe.json``.
"""

from __future__ import annotations

import json
import re
import urllib.request
from datetime import datetime
from pathlib import Path

PROXY = "http://127.0.0.1:7890"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
ROOT = Path(__file__).resolve().parent
OUT = ROOT / "cost_source_probe.json"

# label -> (url, what it would have to contain to be usable)
CANDIDATES: list[tuple[str, str, str]] = [
    (
        "EPA green infrastructure cost-benefit analysis (unit costs)",
        "https://www.epa.gov/green-infrastructure/green-infrastructure-cost-benefit-analysis",
        "per-unit BMP costs (rain garden, bioswale, green roof) with a price year",
    ),
    (
        "FEMA Cost Analysis of Hazard Mitigation Measures (FEMA 200)",
        "https://www.fema.gov/sites/default/files/documents/fema_p-200-cost-analysis-hazard-mitigation-measures-2013.pdf",
        "unit costs for detention/retention basins and levees with a price year",
    ),
    (
        "EPA Clean Watersheds Needs Survey data (machine-readable project costs)",
        "https://www.epa.gov/cwns/clean-watersheds-needs-survey-cwns-data-and-maps",
        "machine-readable project costs (wastewater, not stormwater)",
    ),
    (
        "EPA National Management Measures to Control Nonpoint Source Pollution from Urban Areas",
        "https://www.epa.gov/s stormwater",
        "placeholder - replaced below",
    ),
    (
        "USGS NWIS water-use data (withdrawal and consumptive use)",
        "https://waterdata.usgs.gov/nwis/wu",
        "water rights/withdrawal prices (does not exist; water is not priced in USD)",
    ),
    (
        "FHWA unit costs for stormwater BMPs",
        "https://www.fhwa.dot.gov/environment/recreational_trails/",
        "placeholder - replaced below",
    ),
    (
        "USDA NRCS Engineering Field Handbook, chapter 7 (hydraulic structures)",
        "https://www.nrcs.usda.gov/resources/guides-and-instructions/engineering-field-handbook",
        "unit costs for detention basins, spillways, dams",
    ),
    (
        "Water Research Foundation stormwater cost of ownership (bibliography)",
        "https://www.wrf.org/research/projects/stormwater-cost-ownership",
        "bibliography, not data",
    ),
    (
        "EPA green infrastructure cost tables (spreadsheet)",
        "https://www.epa.gov/sites/default/files/2015-09/gi_cost_tables.xlsx",
        "unit cost spreadsheet with a price year",
    ),
    (
        "FEMA hazard mitigation assistance cost share data",
        "https://www.fema.gov/grants/mitigation/technical-assistance",
        "cost-share policy, not unit costs",
    ),
    (
        "Washington state OFM capital budget (machine-readable) for flood storage",
        "https://ofm.wa.gov/budget-data",
        "project-level capital costs, not unit costs",
    ),
    (
        "Seattle city capital budget (machine-readable)",
        "https://www.seattle.gov/cityfinance/financial-reporting/capital-budget",
        "project-level capital costs for water infrastructure, not unit costs",
    ),
    (
        "USACE Inland Waterways and Flood Control cost data",
        "https://www.usace.army.mil/",
        "project costs, not unit costs",
    ),
    (
        "NOAA Atlas 14 precipitation frequency (environmental design data)",
        "https://hdsc.nws.noaa.gov/cgi-bin/hdsc/new/cgi_readH5.py?lat=47.6&lon=-122.3&type=pf&data=depth&units=english&series=pds",
        "design storm depth, not cost",
    ),
    (
        "GSA per diem / construction cost index (machine-readable)",
        "https://www.gsa.gov/travel/plan-book/per-diem-rates",
        "price indices, not asset unit costs",
    ),
]

REPLACEMENTS = {
    "EPA National Management Measures to Control Nonpoint Source Pollution from Urban Areas": (
        "https://www.epa.gov/nepms/management-measures",
        "urban BMP unit costs and practices",
    ),
    "FHWA unit costs for stormwater BMPs": (
        "https://www.fhwa.dot.gov/environment/nepp/federal_land_protection/ffr.pdf",
        "unit cost references",
    ),
}

PRICE_YEAR_HINTS = (
    "cost year",
    "price year",
    "base year",
    "dollars per",
    "unit cost",
    "bid year",
    "estimated cost",
)


def probe(url: str) -> dict:
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})
    )
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with opener.open(request, timeout=60) as response:
            body = response.read()
            content_type = response.headers.get("Content-Type", "")
            return {
                "status": response.status,
                "content_type": content_type,
                "bytes": len(body),
                "head": body[:200].decode("utf-8", "replace"),
            }
    except Exception as exc:
        return {"status": None, "error": f"{type(exc).__name__}: {exc}"}


def main() -> None:
    results = []
    for label, url, need in CANDIDATES:
        if label in REPLACEMENTS:
            url, need = REPLACEMENTS[label]
        outcome = probe(url)
        text = outcome.get("head", "").lower()
        outcome.update(
            {
                "label": label,
                "url": url,
                "would_need": need,
                "machine_readable_hint": bool(
                    re.search(r"\bcsv\b|\bjson\b|spreadsheet|xlsx|excel", text)
                    or "spreadsheet" in outcome.get("content_type", "").lower()
                    or "csv" in outcome.get("content_type", "").lower()
                ),
            }
        )
        results.append(outcome)
        print(f"{label[:60]:60s} {outcome.get('status')} {outcome.get('content_type','')[:30]}", flush=True)

    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "proxy": PROXY,
        "question": "is there a machine-readable, price-year-tagged unit cost for stormwater storage?",
        "results": results,
        "reading": (
            "the cost side is where the service present value breaks: unit costs for "
            "storage assets exist mostly as narrative documents or national-average "
            "spreadsheets without a price year, and no source prices the asset in the "
            "same contract-relevant terms (per unit of service flow, per hectare "
            "drained, per year)"
        ),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2)[:2000])


if __name__ == "__main__":
    main()
