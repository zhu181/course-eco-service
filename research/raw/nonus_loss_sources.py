"""Probe non-US, event-level loss sources (ticket 05, point 4).

Path A's market leg spans New York, Seattle, London, Hong Kong and Seoul, but
the damage leg built from NCEI Storm Events only covers the United States. To
claim anything across cities we need a loss source for London, Hong Kong and
Seoul that is (a) event level, (b) machine readable, and (c) has a documented
currency/definition.

Candidates probed here:

* national statistics agencies (UK ABI / Met Office, HK Observatory + Drainage
  Services, Korea MOIS / BFS / NFA);
* international open databases that carry multi-country event-level damage
  (GDACS, EM-DAT, DesInventar);
* Copernicus Emergency Management Service rapid mapping (flood damage
  grading, vector download).

Output: ``research/raw/nonus_loss_sources.json``.
"""

from __future__ import annotations

import json
import os
import urllib.request

RAW = os.path.dirname(os.path.abspath(__file__))
PROXY = "http://127.0.0.1:7890"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
OPENER = urllib.request.build_opener(
    urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})
)

TARGETS = {
    # --- international open databases -----------------------------------
    "gdacs_rss": "https://www.gdacs.org/xml/rss.xml",
    "gdacs_geojson": "https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH?fromDate=2026-01-01&toDate=2026-11-01&country=GBR",
    "emdat_home": "https://www.emdat.be/",
    "emdat_public": "https://public.emdat.be/",
    "emdat_api": "https://api.emdat.be/",
    "desinventar_api": "https://api.desinventar.org/",
    "desinventar_data": "https://www.desinventar.org/",
    "copernicus_ems": "https://mapping.emergency.copernicus.eu/",
    "copernicus_rapid": "https://rapidmapping.emergency.copernicus.eu/",
    # --- United Kingdom ---------------------------------------------------
    "abi_home": "https://www.abi.org.uk/",
    "abi_news": "https://www.abi.org.uk/news/news-articles/",
    "metoffice_uk_storm": "https://www.metoffice.gov.uk/weather/warnings-and-advice/uk-storm-names/index.html",
    "uk_env_data": "https://environment.data.gov.uk/",
    "ea_flood_risk": "https://www.environment-agency.gov.uk/flood-risk",
    "govuk_flood_stats": "https://www.gov.uk/government/statistics/flood-and-coastal-erosion-risk-management-activity",
    # --- Hong Kong --------------------------------------------------------
    "hko_climate": "https://www.hko.gov.hk/en/climate/rainfall.htm",
    "hko_annual": "https://www.hko.gov.hk/cis/annualReport/files/2024e.pdf",
    "hk_dsd": "https://www.dsd.gov.hk/en/geospatial_data/publications/land_related_geospatial_data",
    "hk_censtatd": "https://www.censtatd.gov.hk/en/",
    "hk_ird": "https://www.ird.gov.hk/en/",
    # --- Korea ------------------------------------------------------------
    "mois_home": "https://www.mois.go.kr/eng/index.do",
    "mois_disaster": "https://www.mois.go.kr/frt/bbs/type010/commonSelectBoardArticle.do?bbsId=BBSMSTR_000000000008&nttId=00000000000000000000",
    "bfs_home": "https://www.bfs.go.kr/eng/main.do",
    "nfa_home": "https://www.nfa.go.kr/eng/index.do",
    "kosis": "https://kosis.kr/eng/",
}


def probe(url: str, timeout: int = 45) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with OPENER.open(request, timeout=timeout) as response:
            body = response.read(400_000)
            head = body[:400].decode("utf-8", "replace")
            return {
                "ok": True,
                "status": getattr(response, "status", 200),
                "content_type": response.headers.get("Content-Type", ""),
                "bytes_read": len(body),
                "head": head.replace("\n", " ")[:300],
            }
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": repr(exc)[:200]}


def main() -> None:
    out = {"generated_at": "2026-11-26", "proxy": PROXY, "targets": {}}
    for name, url in TARGETS.items():
        result = probe(url)
        out["targets"][name] = {"url": url, **result}
        print(f"{name:22s} ok={result['ok']} {result.get('status','')} "
              f"{result.get('content_type','')[:30]} {result.get('error','')[:60]}")
    path = os.path.join(RAW, "nonus_loss_sources.json")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(out, handle, ensure_ascii=False, indent=1)
    print("wrote", path)


if __name__ == "__main__":
    main()
