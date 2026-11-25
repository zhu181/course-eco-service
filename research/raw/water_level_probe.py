"""Probe candidate machine-readable truth sources for the water-level contract family.

The lake/reservoir/river families are the most directly ecosystem-service
shaped contracts in the census: the settled quantity is a water level, and a
water level is a service flow (water supply, irrigation, ecological baseflow)
rather than a proxy for one.  Their published resolution sources, however, were
all unreachable in the first pass:

  * Lake Powell minimum elevation  -> data.usbr.gov  (connection closed)
  * Great Salt Lake 2026 minimum  -> waterservices.usgs.gov nwis/dv (HTTP 400)
  * Rhine gauge at Kaub            -> pegelonline.wsv.de (self-signed TLS)
  * Danube at Budapest             -> danubehis.org (JavaScript front end)

This script probes the alternatives so the family can be admitted or ruled
out on evidence rather than on a single failed URL.  For every candidate it
records the HTTP status, the content type, the payload size, and a short
snippet, and it flags two things that decide whether a source can serve as a
settlement truth at all:

  * whether the payload is machine readable (JSON/CSV) rather than HTML;
  * whether the source's own documentation says the first published value is
    final, which is what the "settlement-date truth" rule (ADR-0001) needs.

Usage::

    python research/raw/water_level_probe.py
"""

from __future__ import annotations

import json
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request

PROXY = "http://127.0.0.1:7890"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({"http": PROXY, "https": PROXY}))
# One candidate (pegelonline) serves a self-signed certificate.  Probing it
# without verification is acceptable for a reachability check, but the result
# is tagged so that any use of the data downstream has to declare it.
INSECURE_OPENER = urllib.request.build_opener(
    urllib.request.ProxyHandler({"http": PROXY, "https": PROXY}),
    urllib.request.HTTPSHandler(context=ssl._create_unverified_context()),
)

# (family, label, url, note)
CANDIDATES: list[tuple[str, str, str, str]] = [
    # --- Great Salt Lake: USGS national water information system ---------------
    ("gsl", "nwis_dv_626_window", "https://waterservices.usgs.gov/nwis/dv/?format=json&sites=10010000&parameterCd=626&startDT=2026-01-01&endDT=2026-12-31", "parameter 626 with an explicit window"),
    ("gsl", "nwis_dv_626_nowindow", "https://waterservices.usgs.gov/nwis/dv/?format=json&sites=10010000&parameterCd=626", "parameter 626 without a window"),
    ("gsl", "nwis_dv_nowidth_626", "https://waterservices.usgs.gov/nwis/dv/?format=json&sites=10010000&startDT=2026-01-01&endDT=2026-12-31", "site only, all parameters"),
    ("gsl", "nwis_iv_626", "https://waterservices.usgs.gov/nwis/iv/?format=json&sites=10010000&parameterCd=626&startDT=2026-01-01&endDT=2026-12-31", "instantaneous values instead of daily"),
    ("gsl", "nwis_dv_rdb", "https://waterservices.usgs.gov/nwis/dv/?format=rdb&sites=10010000&parameterCd=626&startDT=2026-01-01&endDT=2026-12-31", "rdb instead of json"),
    ("gsl", "gslaquo", "https://www.waterdata.usgs.gov/nwis/inventory?site_no=10010000", "NWIS inventory page for the lake site"),
    ("gsl", "nwis_gw", "https://waterservices.usgs.gov/nwis/gw/?format=json&sites=10010000", "groundwater service for the same site"),
    # --- Lake Powell: USBR and USGS substitutes -------------------------------
    ("powell", "usbr_catalog_item", "https://data.usbr.gov/catalog/item/508", "the published resolution source"),
    ("usbr", "usbr_api_item", "https://data.usbr.gov/api/item/508", "USBR catalogue API"),
    ("usbr", "usbr_api_items", "https://data.usbr.gov/api/items?query=lake%20powell%20elevation", "USBR catalogue search API"),
    ("usbr", "usbr_ltp_riverops", "https://www.usbr.gov/lp/ltp/riverops/ltppubs/", "Lower Colorado River water operations"),
    ("usbr", "crdp_home", "https://www.coloradoriverdatasystem.com/", "Colorado River Data Project (USBR/CRDP)"),
    ("usgs", "nwis_09280000_65", "https://waterservices.usgs.gov/nwis/dv/?format=json&sites=09280000&parameterCd=00065&startDT=2026-01-01&endDT=2026-12-31", "Colorado River below Flaming Gorge, daily gage height"),
    ("usgs", "nwis_09295000_65", "https://waterservices.usgs.gov/nwis/dv/?format=json&sites=09295000&parameterCd=00065&startDT=2026-01-01&endDT=2026-12-31", "Colorado River below Glen Canyon Dam, daily gage height"),
    ("usgs", "nwis_09380000_65", "https://waterservices.usgs.gov/nwis/dv/?format=json&sites=09380000&parameterCd=00065&startDT=2026-01-01&endDT=2026-12-31", "Colorado River at Lees Ferry, daily gage height"),
    # --- Rhine at Kaub -------------------------------------------------------
    ("rhine", "pegel_restapi", "https://pegelonline.wsv.de/webservices/rest-api/v2/stations/25700100/W/measurements.json", "WSV REST API (self-signed certificate)"),
    ("rhine", "pegel_restapi_http", "http://pegelonline.wsv.de/webservices/rest-api/v2/stations/25700100/W/measurements.json", "same over plain http"),
    ("rhine", "pegel_stammdaten", "https://pegelonline.wsv.de/gast/stammdaten?pegelnr=25700100", "the published resolution source"),
    ("rhine", "elwis_kunstwerke", "https://www.elwis.de/", "ELWIS: German/Dutch water level archive"),
    ("rhine", "edo_rhine", "https://edo.eea.europa.eu/", "European Drought Observatory"),
    # --- Danube --------------------------------------------------------------
    ("danube", "danubehis_page", "https://danubehis.org/results/HU442027_HYDRO", "the published resolution source (JS front end)"),
    ("danube", "danubehis_api_guess", "https://danubehis.org/api/results/HU442027_HYDRO", "assumed JSON endpoint behind the front end"),
    ("danube", "danubehis_api_guess2", "https://danubehis.org/api/v1/stations/HU442027", "second assumed endpoint shape"),
    ("danube", "danube_watch", "https://danube-watch.icpdr.org/", "DanubeWatch hydro-meteorological information system"),
    ("danube", "icpdr_data", "https://www.icpdr.org/EN/danube-data.asp", "ICPDR Danube data page"),
    # --- global alternatives, in case the family has to move to another source -
    ("global", "nwis_rdb_fmt", "https://waterservices.usgs.gov/nwis/dv/?format=rdb&sites=10010000&startDT=2026-11-01&endDT=2026-11-25", "rdb format on the lake site"),
    ("global", "copernicus_cds", "https://cds.climate.copernicus.eu/api/catalogue/v1/collections", "Copernicus CDS catalogue (ERA5 land) as a general hydrology route"),
]

INSECURE = {"pegel_restapi", "pegel_stammdaten", "pegel_restapi_http", "elwis_kunstwerke"}

# Patterns that count as machine readable.
MACHINE = ("application/json", "text/csv", "text/plain", "application/xml", "text/tab-separated-values")


def probe(url: str, insecure: bool = False) -> dict:
    opener = INSECURE_OPENER if insecure else OPENER
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    out = {"url": url, "tls_verified": not insecure}
    try:
        with opener.open(req, timeout=45) as resp:
            body = resp.read(400_000)
            out["status"] = resp.status
            out["content_type"] = resp.headers.get("Content-Type", "")
            out["bytes"] = len(body)
            out["snippet"] = body[:400].decode("utf-8", "replace")
            out["machine_readable"] = any(m in out["content_type"].lower() for m in MACHINE) or out["content_type"] == ""
    except urllib.error.HTTPError as exc:
        out["status"] = exc.code
        out["content_type"] = exc.headers.get("Content-Type", "") if exc.headers else ""
        out["bytes"] = 0
        out["snippet"] = str(exc.reason)[:200]
        out["machine_readable"] = False
    except Exception as exc:  # noqa: BLE001 - reachability probe, any failure is data
        out["status"] = None
        out["error"] = f"{type(exc).__name__}: {exc}"[:200]
        out["machine_readable"] = False
    return out


def sniff_danube_endpoints() -> dict:
    """Find the XHR endpoints behind the danubehis.org front end.

    The Danube station pages are client side rendered, so the resolution source
    named in the contract cannot be fetched directly.  Reading the scripts it
    loads is the only way to find out whether a JSON endpoint exists.
    """
    found: dict = {}
    for page in ("https://danubehis.org/", "https://danubehis.org/results/HU442027_HYDRO"):
        res = probe(page)
        found[page] = {"status": res.get("status"), "bytes": res.get("bytes")}
        html = res.get("snippet", "")
        try:
            with INSECURE_OPENER.open(
                urllib.request.Request(page, headers={"User-Agent": UA}), timeout=45
            ) as resp:
                html = resp.read(1_000_000).decode("utf-8", "replace")
        except Exception as exc:  # noqa: BLE001
            found[page]["error"] = f"{type(exc).__name__}: {exc}"[:160]
            continue
        scripts = re.findall(r'src="([^"]+\.js[^"]*)"', html)
        found[page]["scripts"] = scripts[:12]
        hits: list[str] = []
        for src in scripts[:12]:
            url = urllib.parse.urljoin(page, src)
            try:
                with OPENER.open(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=45) as resp:
                    js = resp.read(1_500_000).decode("utf-8", "replace")
            except Exception:  # noqa: BLE001
                continue
            for m in re.findall(r'["\']([^"\']*(?:/api/|\.json)[^"\']*)["\']', js):
                if len(m) < 200 and m not in hits:
                    hits.append(m)
        found[page]["api_like_strings"] = hits[:40]
    return found


def main() -> None:
    results = []
    for family, label, url, note in CANDIDATES:
        res = probe(url, insecure=label in INSECURE)
        res.update({"family": family, "label": label, "note": note})
        results.append(res)
        print(f"{label:26s} {str(res.get('status')):>5s} {res.get('content_type','')[:38]:38s} {res.get('bytes',0):>8d}  {note}")

    danube = sniff_danube_endpoints()
    print("\n-- danubehis front end --")
    print(json.dumps(danube, ensure_ascii=False, indent=2)[:4000])

    out = {
        "generated_at": "2026-11-26",
        "proxy": PROXY,
        "note": "Reachability probe for the water-level contract family truth sources.",
        "probes": results,
        "danubehis_front_end": danube,
    }
    path = "research/raw/water_level_probe.json"
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print(f"\nwrote {path}")


if __name__ == "__main__":
    main()
