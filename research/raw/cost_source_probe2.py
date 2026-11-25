"""Cost side, second pass: probe the real candidate endpoints found by search.

Ticket ``.scratch/ecosystem-service-paths/issues/11-service-side-bridge-gaps.md``,
point 1.  The first pass guessed URLs and mostly hit 404s.  This pass uses the
endpoints that actually exist:

* data.gov CKAN API (machine readable catalogue, exposes resource URLs)
* the EPA National Stormwater Calculator cost spreadsheets on pasteur.epa.gov
* CSV cost tables published next to the Chesapeake Bay CAST documentation
* PDF unit cost tables (FEMA, Seattle DPD, California Waterboards)

Outputs: ``research/raw/cost_source_probe2.json``.
"""

from __future__ import annotations

import csv
import io
import json
import urllib.request
from datetime import datetime
from pathlib import Path

PROXY = "http://127.0.0.1:7890"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
ROOT = Path(__file__).resolve().parent
OUT = ROOT / "cost_source_probe2.json"

CANDIDATES: list[tuple[str, str, str, str]] = [
    (
        "data.gov CKAN: stormwater calculator cost variables",
        "https://catalog.data.gov/api/3/action/package_search?q=National+Stormwater+Calculator+cost",
        "json",
        "resource URLs for the SWC cost spreadsheets",
    ),
    (
        "data.gov CKAN: package_show for the SWC cost dataset",
        "https://catalog.data.gov/api/3/action/package_show?id=national-stormwater-calculator-unit-and-regional-cost-equations-and-data-variables",
        "json",
        "resource URLs and last-updated stamp",
    ),
    (
        "EPA data repository: SWC cost spreadsheets (DOI landing)",
        "https://doi.org/10.23719/1510483",
        "html",
        "spreadsheet downloads",
    ),
    (
        "EPA pasteur store: LID cost analysis report",
        "https://pasteur.epa.gov/uploads/10.23719/1510483/documents/LID%20Cost%20Analysis_Report_National%20SWC_2015.pdf",
        "pdf",
        "per-practice unit costs with price year",
    ),
    (
        "EPA pasteur store: SWC cost component variables",
        "https://pasteur.epa.gov/uploads/10.23719/1510483/EPAStormWaterCalcCostComponent-EPA_07132016_dp_cmb-COMBINED.pdf",
        "pdf",
        "unit cost variables and equations",
    ),
    (
        "CAST: Maryland cost per impervious acre by code (csv)",
        "https://higginsstrategy.com/data/br1-03-maryland-cost-per-impervious-acre-by-code.csv",
        "csv",
        "practice level cost per impervious acre",
    ),
    (
        "CAST: annualized cost per acre, CAST vs UMCES (csv)",
        "https://higginsstrategy.com/data/br3-06-annualized-cost-per-acre-cast-vs-umces.csv",
        "csv",
        "annualized (capital + O&M) cost per acre",
    ),
    (
        "FEMA P-2181 fact sheet 2.2 basins (pdf)",
        "https://www.fema.gov/sites/default/files/documents/fema_p-2181-fact-sheet-2-2-basins.pdf",
        "pdf",
        "detention basin cost guidance",
    ),
    (
        "FEMA hazard mitigation cost reference (pdf)",
        "https://www.fema.gov/pdf/library/haz_cost.pdf",
        "pdf",
        "unit costs for surface water improvements",
    ),
    (
        "Seattle DPD landslide study typical improvement unit costs (pdf)",
        "https://www.seattle.gov/dpd/landslidestudy/table%202-1.pdf",
        "pdf",
        "local unit costs for surface water improvements",
    ),
    (
        "California Waterboards: cost estimating resources (pdf)",
        "https://www.waterboards.ca.gov/water_issues/programs/stormwater/storms/docs/appendix_c_cost_estimate.pdf",
        "pdf",
        "LA stormwater control measure cost survey",
    ),
    (
        "Chesapeake Bay CAST cost profiles",
        "https://cast.chesapeakebay.net/Documentation/CostProfiles",
        "html",
        "cost profile documentation",
    ),
    (
        "International stormwater BMP cost database",
        "https://bmpdatabase.org/urban-bmp-cost",
        "html",
        "O&M reporting protocols and cost data",
    ),
]


def opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})
    )


def fetch(url: str) -> tuple[int, str, bytes]:
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    with opener().open(request, timeout=90) as response:
        return response.status, response.headers.get("Content-Type", ""), response.read()


def csv_preview(body: bytes, rows: int = 12) -> dict:
    try:
        text = body.decode("utf-8-sig", "replace")
    except Exception as exc:  # pragma: no cover
        return {"error": str(exc)}
    reader = list(csv.reader(io.StringIO(text)))
    return {
        "n_rows": len(reader),
        "preview": [r for r in reader[:rows]],
    }


def main() -> None:
    results = []
    for label, url, kind, need in CANDIDATES:
        record = {"label": label, "url": url, "kind": kind, "would_need": need}
        try:
            status, content_type, body = fetch(url)
            record.update(
                {
                    "status": status,
                    "content_type": content_type,
                    "bytes": len(body),
                    "final_url": url,
                }
            )
            if kind == "csv":
                record["csv"] = csv_preview(body)
            elif kind == "json":
                record["json_preview"] = json.dumps(json.loads(body), ensure_ascii=False)[:1500]
            elif kind == "html":
                text = body.decode("utf-8", "replace")
                links = [
                    link
                    for link in text.split('"')
                    if link.endswith((".xlsx", ".xls", ".csv", ".zip"))
                ][:20]
                record["spreadsheet_links"] = links
                record["mentions_price_year"] = any(
                    token in text.lower()
                    for token in ("cost year", "price year", "base year", "dollar year")
                )
            else:
                record["pdf_head"] = body[:8].decode("latin-1", "replace")
        except Exception as exc:
            record.update({"status": None, "error": f"{type(exc).__name__}: {exc}"})
        results.append(record)
        print(
            f"{label[:58]:58s} {record.get('status')} {record.get('content_type','')[:26]:26s} {record.get('bytes','')}",
            flush=True,
        )

    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "proxy": PROXY,
        "question": "is there a machine-readable, price-year-tagged unit cost for stormwater storage?",
        "results": results,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
