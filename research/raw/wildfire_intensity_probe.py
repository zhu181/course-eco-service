"""Probe machine-readable wildfire intensity sources (ticket 07, path E).

The wildfire contracts on the platform are single-event containment contracts
("When will the Palisades wildfire be fully contained?") whose event records
carry **no** `resolutionSource` and whose descriptions never name a data
source. To turn the family into an intensity ladder we would need a per-fire,
per-year series of burned area (and, ideally, containment dates).

This script measures what is actually reachable from this environment:

1. the NIFC/WFIGS ArcGIS hub (perimeter polygons with acreage, containment,
   containment date and a monetary cost estimate);
2. the historical perimeter services (which years they actually cover);
3. CAL FIRE's own perimeter service and NASA FIRMS (both expected to be
   blocked or key-gated here).

Output: ``research/raw/wildfire_intensity_probe.json``.
"""

from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request

RAW = os.path.dirname(os.path.abspath(__file__))
PROXY = "http://127.0.0.1:7890"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
OPENER = urllib.request.build_opener(
    urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})
)
HUB = "https://services3.arcgis.com/T4QMspbfLg3qTGWY/ArcGIS/rest/services/"

PERIMETER_FIELDS = (
    "attr_IncidentName,poly_GISAcres,attr_CalculatedAcres,attr_PercentContained,"
    "attr_FireDiscoveryDateTime,attr_ContainmentDateTime,attr_IncidentSize,"
    "attr_EstimatedCostToDate,attr_EstimatedFinalCost,attr_POOState,poly_DateCurrent"
)


def get(url: str, timeout: int = 120) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    with OPENER.open(request, timeout=timeout) as response:
        return response.read().decode("utf-8", "replace")


def query(service: str, layer: int, params: dict) -> dict:
    base = f"{HUB}{service}/FeatureServer/{layer}/query"
    payload = dict(params)
    payload["f"] = "json"
    payload["returnGeometry"] = "false"
    try:
        return json.loads(get(base + "?" + urllib.parse.urlencode(payload)))
    except Exception as exc:  # noqa: BLE001
        return {"error": repr(exc)[:160]}


def largest_current_fires(record_count: int = 12) -> dict:
    data = query(
        "WFIGS_Interagency_Perimeters_Current",
        0,
        {
            "where": "1=1",
            "outFields": PERIMETER_FIELDS,
            "resultRecordCount": record_count,
            "orderByFields": "poly_GISAcres DESC",
        },
    )
    fires = []
    for feature in data.get("features", []):
        attributes = dict(feature.get("attributes", {}))
        for key in ("attr_FireDiscoveryDateTime", "attr_ContainmentDateTime", "poly_DateCurrent"):
            value = attributes.get(key)
            if isinstance(value, (int, float)) and value > 10**12:
                attributes[key] = str(value)
        fires.append(attributes)
    return {"rows": len(fires), "fires": fires, "error": data.get("error")}


def history_coverage() -> list[dict]:
    """Which fire years the historical perimeter services actually carry."""
    out = []
    services = [
        ("InterAgencyFirePerimeterHistory_2020s_Read_Only", 0),
        ("WFDSS_InteragencyFirePerimeterHistory_AllYears", 0),
        ("Historic_Geomac_Perimeters_Combined_2000_2018", 0),
    ]
    for service, layer in services:
        entry = {"service": service}
        try:
            meta = json.loads(get(f"{HUB}{service}/FeatureServer/{layer}?f=json"))
            names = [f["name"] for f in meta.get("fields", [])]
            year_field = next(
                (n for n in names if n.upper() in {"FIRE_YEAR_INT", "FIRE_YEAR", "YEAR"}), None
            )
            if year_field:
                data = query(
                    service,
                    layer,
                    {
                        "where": "1=1",
                        "outFields": f"INCIDENT,{year_field}",
                        "resultRecordCount": 3,
                        "orderByFields": f"{year_field} DESC",
                    },
                )
                entry["year_field"] = year_field
                entry["max_years"] = [
                    f.get("attributes", {}).get(year_field)
                    for f in data.get("features", [])
                ]
                entry["error"] = data.get("error")
            else:
                entry["year_field"] = None
                entry["fields_sample"] = names[:12]
        except Exception as exc:  # noqa: BLE001
            entry["error"] = repr(exc)[:160]
        out.append(entry)
    return out


def palisades_search() -> dict:
    """Can the 2025 contract fires (Palisades, Eaton) be found at all?"""
    data = query(
        "WFIGS_Interagency_Perimeters_Current",
        0,
        {
            "where": (
                "UPPER(attr_IncidentName) LIKE '%PALISADES%' OR UPPER(attr_IncidentName) LIKE '%EATON%' "
                "OR UPPER(attr_IncidentName) LIKE '%KENNETH%' OR UPPER(attr_IncidentName) LIKE '%SUNSET%'"
            ),
            "outFields": PERIMETER_FIELDS,
            "resultRecordCount": 10,
        },
    )
    return {
        "rows": len(data.get("features", [])),
        "fires": [f.get("attributes", {}) for f in data.get("features", [])],
        "error": data.get("error"),
    }


def reachability() -> dict:
    out = {}
    for name, url in {
        "calfire_perimeters_service": "https://gis-services.fire.ca.gov/arcgis/rest/services?f=json",
        "calfire_public_site": "https://www.fire.ca.gov/incidents/2026",
        "firms_country_csv": (
            "https://firms.modaps.eosdis.nasa.gov/api/country/csv/MCD64A1/VNP14IMGTDL_NRT/CAN,USA/-119,72,-40,19/2"
        ),
        "nifc_html": "https://www.nifc.gov/fire-information/nfn-releases",
    }.items():
        try:
            body = get(url, timeout=60)
            out[name] = {"ok": True, "bytes": len(body), "head": body[:120].replace("\n", " ")}
        except Exception as exc:  # noqa: BLE001
            out[name] = {"ok": False, "error": repr(exc)[:160]}
    return out


def main() -> None:
    out = {
        "generated_at": "2026-11-26",
        "proxy": PROXY,
        "largest_current_fires": largest_current_fires(),
        "history_coverage": history_coverage(),
        "contract_year_fires": palisades_search(),
        "reachability": reachability(),
        "note": (
            "attr_EstimatedCostToDate is a **firefighting suppression cost** "
            "estimate, not total economic damage; the two must not be conflated."
        ),
    }
    path = os.path.join(RAW, "wildfire_intensity_probe.json")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(out, handle, ensure_ascii=False, indent=1)
    print(f"wrote {path}")
    current = out["largest_current_fires"]
    print(f"current perimeters rows: {current['rows']}")
    for fire in current["fires"][:6]:
        acres = fire.get("poly_GISAcres")
        cost = fire.get("attr_EstimatedCostToDate")
        print(
            f"   {str(fire.get('attr_IncidentName'))[:28]:30s} acres={acres} "
            f"contained={fire.get('attr_PercentContained')} cost={cost}"
        )
    print("history coverage:")
    for entry in out["history_coverage"]:
        print("   ", entry["service"], entry.get("max_years"), entry.get("error"))
    print("2025 contract fires:", out["contract_year_fires"]["rows"])
    for name, value in out["reachability"].items():
        print(f"   {name:30s} ok={value['ok']} {value.get('error','')[:70]}")


if __name__ == "__main__":
    main()
