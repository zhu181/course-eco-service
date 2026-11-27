"""Probe the U.S. Drought Monitor DataTables WebMethods for machine-readable truth.

Run:  python research/raw/usdm_probe.py
Prints a short report of which endpoint/parameter combinations return JSON.
"""
from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request

PROXY = "http://127.0.0.1:7890"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({"http": PROXY, "https": PROXY}))
HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "X-Requested-With": "XMLHttpRequest",
    "Content-Type": "application/json; charset=utf-8",
}
BASE = "https://droughtmonitor.unl.edu/DmData/DataTables.aspx"


def get(url: str) -> str:
    req = urllib.request.Request(url, headers=HEADERS)
    return OPENER.open(req, timeout=90).read().decode("utf-8", "ignore")


def page() -> str:
    return get(f"{BASE}?state=0&type=state&dm=34")


def method(name: str, params: dict[str, str] | None = None) -> str:
    url = f"{BASE}/{name}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    return get(url)


def main() -> None:
    html = page()
    endpoints = sorted(set(re.findall(r'url:\s*"(/DmData/DataTables\.aspx/[A-Za-z_]+)"', html)))
    print("endpoints on page:", endpoints)
    quoted = {"area": "'0'", "statstype": "'1'", "diff": "'0'"}
    for endpoint in endpoints:
        if endpoint.endswith("_" + "state"):
            continue
    # area list endpoint (the JS populates #asel from something)
    for m in re.finditer(r"populateArea\s*\(\s*\)\s*\{", html):
        seg = html[m.start(): m.start() + 1800]
        print("--- populateArea ---")
        print(re.sub(r"\s+", " ", seg)[:1200])
        break
    # try the tabular endpoint with a few area encodings
    for area in ["'0'", "0", "'US'", "'national'", "'51'", "51", "'state'"]:
        try:
            out = method(
                "ReturnTabularDMAreaPercent_state",
                {"area": area, "statstype": "'1'", "diff": "'0'"},
            )
            payload = json.loads(out) if out.strip().startswith("{") else None
            rows = (payload or {}).get("d") if isinstance(payload, dict) else None
            print(f"area={area!r} -> json={payload is not None} rows={len(rows) if isinstance(rows, list) else rows}")
            if isinstance(rows, list) and rows:
                print("   sample:", json.dumps(rows[0], ensure_ascii=False)[:300])
        except Exception as exc:  # noqa: BLE001
            print(f"area={area!r} ERR {exc}")


if __name__ == "__main__":
    main()
