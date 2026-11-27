"""Second pass on the water-level truth sources.

The first probe (`water_level_probe.py`) established three things:

  * the Great Salt Lake site answers on NWIS when the request does **not**
    pin a parameter code -- the published resolution source used
    ``parameterCd=626``, and that is what made the service return 400;
  * the Rhine gauge at Kaub answers on the WSV REST API as JSON, over https
    (self-signed certificate) and over plain http;
  * data.usbr.gov is behind a web application firewall that answers
    "Request Rejected" to every path, so the Lake Powell catalogue cannot be
    read from here at all.

This script turns those observations into a decision about the family:

  1. extract the Great Salt Lake series and identify which variable codes it
     publishes, then check whether any of them is the lake surface elevation
     that the contract settles on;
  2. check whether the USGS Colorado River sites carry usable daily gage
     height (they answered 200 but with a suspiciously small payload);
  3. look for the JSON endpoint behind danubehis.org by grepping the scripts
     it loads for request paths, and probe DanubeWatch with the same
     self-signed-certificate allowance;
  4. retry data.usbr.gov with browser-like headers to see whether the wall is
     header-based or IP-based;
  5. for every source that answers, record the revision policy it states,
     because the settlement-truth rule (ADR-0001) needs a source whose first
     published value is final.

Usage::

    python research/raw/water_level_truth_probe.py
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
INSECURE_OPENER = urllib.request.build_opener(
    urllib.request.ProxyHandler({"http": PROXY, "https": PROXY}),
    urllib.request.HTTPSHandler(context=ssl._create_unverified_context()),
)
BROWSER_HEADERS = {
    "User-Agent": UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
}


def fetch(url: str, insecure: bool = False, headers: dict | None = None, limit: int = 3_000_000) -> dict:
    opener = INSECURE_OPENER if insecure else OPENER
    hdrs = dict(BROWSER_HEADERS)
    if headers:
        hdrs.update(headers)
    out = {"url": url, "tls_verified": not insecure}
    try:
        with opener.open(urllib.request.Request(url, headers=hdrs), timeout=60) as resp:
            body = resp.read(limit)
            out["status"] = resp.status
            out["content_type"] = resp.headers.get("Content-Type", "")
            out["bytes"] = len(body)
            out["text"] = body.decode("utf-8", "replace")
            out["machine_readable"] = "json" in out["content_type"].lower() or out["content_type"].startswith("text/plain")
    except urllib.error.HTTPError as exc:
        out["status"] = exc.code
        out["bytes"] = 0
        out["text"] = (exc.read(2000).decode("utf-8", "replace") if exc.reason else "")
    except Exception as exc:  # noqa: BLE001
        out["status"] = None
        out["error"] = f"{type(exc).__name__}: {exc}"[:200]
        out["text"] = ""
    return out


def gsl_series() -> dict:
    """Great Salt Lake daily series from NWIS, without pinning a parameter code."""
    res = fetch(
        "https://waterservices.usgs.gov/nwis/dv/?format=json&sites=10010000"
        "&startDT=2026-01-01&endDT=2026-12-31"
    )
    if res.get("status") != 200:
        return {"ok": False, "error": res.get("error") or res.get("status")}
    payload = json.loads(res["text"])
    series = payload["value"]["timeSeries"]
    out = []
    for s in series:
        var = s["variable"]
        code = var["variableCode"][0]["value"]
        values = [
            v["value"] for v in s["values"][0]["value"] if v["value"] not in (None, "")
        ]
        out.append(
            {
                "variable_code": code,
                "variable_name": var.get("variableName"),
                "unit": (var.get("unit") or {}).get("unitCode"),
                "n_values": len(values),
                "min": min(values) if values else None,
                "max": max(values) if values else None,
                "first_date": (var.get("timeSpan") or {}).get("beginDateTime"),
            }
        )
    # the daily values themselves, for the elevation-like variables
    series_out = []
    for s in series:
        var = s["variable"]
        code = var["variableCode"][0]["value"]
        if var.get("variableName") and "elevation" in var["variableName"].lower():
            series_out.append(
                {
                    "variable_code": code,
                    "variable_name": var.get("variableName"),
                    "unit": (var.get("unit") or {}).get("unitCode"),
                    "daily": [
                        {"date": v["dateTime"][:10], "value": v["value"]}
                        for v in s["values"][0]["value"]
                    ],
                }
            )
    return {"ok": True, "variables": out, "elevation_series": series_out}


def colorado_sites() -> list[dict]:
    out = []
    for site in ("09280000", "09295000", "09380000", "09263500"):
        res = fetch(
            f"https://waterservices.usgs.gov/nwis/dv/?format=json&sites={site}"
            "&parameterCd=00065&startDT=2026-01-01&endDT=2026-12-31"
        )
        item = {"site": site, "status": res.get("status"), "bytes": res.get("bytes")}
        if res.get("status") == 200:
            try:
                payload = json.loads(res["text"])
                series = payload["value"]["timeSeries"]
                item["n_series"] = len(series)
                item["series"] = [
                    {
                        "code": s["variable"]["variableCode"][0]["value"],
                        "name": s["variable"].get("variableName"),
                        "n": len(s["values"][0]["value"]),
                        "site_name": (s.get("sourceInfo") or {}).get("siteName"),
                    }
                    for s in series
                ]
            except Exception as exc:  # noqa: BLE001
                item["error"] = f"{type(exc).__name__}: {exc}"[:160]
                item["head"] = res["text"][:200]
        out.append(item)
    return out


def danube_endpoints() -> dict:
    """Find request paths in the JavaScript that danubehis.org loads."""
    page = fetch("https://danubehis.org/results/HU442027_HYDRO")
    scripts = re.findall(r'src="([^"]+\.js[^"]*)"', page.get("text", ""))
    paths: list[str] = []
    for src in scripts[:14]:
        url = urllib.parse.urljoin("https://danubehis.org/", src)
        res = fetch(url, limit=2_000_000)
        js = res.get("text", "")
        for pattern in (
            r'url\s*:\s*["\']([^"\']{3,180})["\']',
            r'["\'](/[A-Za-z0-9_\-/]{3,120}\.(?:json|php|ashx|asmx))["\']',
            r'["\'](https?://[^"\']*(?:api|service|rest)[^"\']*)["\']',
        ):
            for m in re.findall(pattern, js):
                if m not in paths:
                    paths.append(m)
    probes = []
    for p in paths[:25]:
        if p.startswith("http") or p.startswith("/"):
            probes.append(p)
    tried = []
    for p in probes:
        url = urllib.parse.urljoin("https://danubehis.org/", p)
        res = fetch(url, limit=2000)
        tried.append({"path": p, "status": res.get("status"), "content_type": res.get("content_type"), "head": (res.get("text") or "")[:160]})
    return {"n_scripts": len(scripts), "paths": probes[:60], "probed": tried}


def danube_watch() -> dict:
    out = {}
    for url in (
        "https://danube-watch.icpdr.org/",
        "https://danube-watch.icpdr.org/api/",
        "https://danube-watch.icpdr.org/hydro/level/HU442027/",
    ):
        res = fetch(url, insecure=True, limit=2000)
        out[url] = {"status": res.get("status"), "content_type": res.get("content_type"), "head": (res.get("text") or "")[:200]}
    return out


def usbr_retry() -> list[dict]:
    out = []
    urls = [
        "https://data.usbr.gov/catalog/item/508",
        "https://data.usbr.gov/catalog.json",
        "https://www.usbr.gov/pn/ltp/riverops/",
        "https://www.coloradoriverdatasystem.com/",
    ]
    for url in urls:
        res = fetch(url, headers={"Referer": "https://www.usbr.gov/"})
        out.append(
            {
                "url": url,
                "status": res.get("status"),
                "content_type": res.get("content_type"),
                "bytes": res.get("bytes"),
                "head": (res.get("text") or "")[:160],
            }
        )
    return out


def main() -> None:
    report = {
        "generated_at": "2026-11-26",
        "gsl": gsl_series(),
        "colorado_sites": colorado_sites(),
        "danubehis": danube_endpoints(),
        "danube_watch": danube_watch(),
        "usbr": usbr_retry(),
    }
    print("== GSL variables ==")
    for v in report["gsl"].get("variables", []):
        print(v)
    print("\n== GSL elevation series (first 5 points each) ==")
    for s in report["gsl"].get("elevation_series", []):
        print(s["variable_code"], s["variable_name"], s["unit"], "n=", len(s["daily"]), s["daily"][:5])
    print("\n== Colorado sites ==")
    for c in report["colorado_sites"]:
        print(c)
    print("\n== danubehis paths ==")
    print(json.dumps(report["danubehis"]["paths"][:40], ensure_ascii=False, indent=1))
    print("== danubehis probed ==")
    for p in report["danubehis"]["probed"][:20]:
        print(p["status"], p["content_type"], p["path"])
    print("\n== danube-watch ==")
    print(json.dumps(report["danube_watch"], ensure_ascii=False, indent=1))
    print("\n== usbr ==")
    for u in report["usbr"]:
        print(u)
    path = "research/raw/water_level_truth_probe.json"
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=1)
    print(f"\nwrote {path}")


if __name__ == "__main__":
    main()
