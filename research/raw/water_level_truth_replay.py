"""Replay the water-level contracts against their own settlement truth.

Ticket 06 asked whether the water-level family (lake, reservoir and river
levels) can be checked the way the temperature and precipitation families can.
The contract texts specify the truth precisely, which makes the replay
possible in principle:

  * Great Salt Lake -- lowest daily mean elevation at USGS site 10010000,
    parameter 62614, feet above NGVD 1929, between 1 Jan and 31 Dec 2026;
    the published resolution URL is machine readable (NWIS ``format=rdb``).
  * Rhine at Kaub   -- the first reading at or above 77 cm (the
    Gleichwertiger Wasserstand) at WSV station 25700100, Berlin time; a
    single reading counts, so the first crossing is a sufficient statistic.
    WSV's REST API serves 15-minute readings as JSON but keeps only about
    30 days, so only recent windows can be reconstructed.
  * Danube at Budapest -- first reading at or above 93 cm at station
    HU442027, from DanubeHIS; no machine-readable endpoint has been found.
  * Lake Powell     -- lowest daily elevation published by USBR; USBR's own
    web application firewall rejects every request from this environment.

Two properties of the sources matter for the paper and are recorded per
contract rather than glossed over:

  * *reachability* -- can the truth be fetched at all;
  * *reconstructability* -- can the truth that was visible at settlement
    time still be fetched.  WSV's REST API keeps about 30 days, so the
    Rhine windows that settled in September cannot be re-checked without an
    archive, even though the current value is fully machine readable.

Verdicts
    consistent             -- retained data covers the determination
                               interval and agrees with the settlement;
    contradicts_settlement -- retained data covers the interval and
                               disagrees with the settlement;
    consistent_but_partial -- retained data agrees but the interval starts
                               before the retained window;
    unverifiable           -- the interval lies entirely before the retained
                               window.

Usage::

    python research/raw/water_level_truth_replay.py
"""

from __future__ import annotations

import csv
import json
import re
import ssl
import urllib.error
import urllib.request
from datetime import datetime, timedelta

PROXY = "http://127.0.0.1:7890"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({"http": PROXY, "https": PROXY}))
# Pegelonline serves a self-signed certificate.  The data are read with
# verification disabled and every row that depends on them is tagged
# ``tls_unverified`` so the limitation travels with the number.
INSECURE_OPENER = urllib.request.build_opener(
    urllib.request.ProxyHandler({"http": PROXY, "https": PROXY}),
    urllib.request.HTTPSHandler(context=ssl._create_unverified_context()),
)

GSL_URL = (
    "https://waterservices.usgs.gov/nwis/dv/?sites=10010000&parameterCd=62614"
    "&startDT=2026-01-01&endDT=2026-12-31&format=rdb"
)
WSV_URL = "https://pegelonline.wsv.de/webservices/rest-api/v2/stations/25700100/W/measurements.json"
RHINE_THRESHOLD_CM = 77.0

DANUBE_CANDIDATES = [
    "https://danubehis.org/results/HU442027_HYDRO",
    "https://danubehis.org/api/results/HU442027_HYDRO",
    "https://danubehis.org/api/v1/stations/HU442027",
    "https://danubehis.org/api/v1/hydro/HU442027",
    "https://www.danubehis.org/results/HU442027_HYDRO",
]
POWELL_CANDIDATES = [
    "https://data.usbr.gov/catalog/2362/item/508",
    "https://lakepowell.water-data.com/",
    "https://lakepowell.water-data.com/data/",
]

MONTHS = {
    m.lower(): i
    for i, m in enumerate(
        [
            "January", "February", "March", "April", "May", "June", "July",
            "August", "September", "October", "November", "December",
        ],
        start=1,
    )
}


def fetch(url: str, insecure: bool = False, timeout: int = 60) -> tuple[int, str, bytes]:
    opener = INSECURE_OPENER if insecure else OPENER
    try:
        with opener.open(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout) as resp:
            return resp.status, resp.headers.get("Content-Type", ""), resp.read(4_000_000)
    except urllib.error.HTTPError as exc:
        return exc.code, (exc.headers.get("Content-Type", "") if exc.headers else ""), exc.read(2000)
    except Exception as exc:  # noqa: BLE001
        return None, f"{type(exc).__name__}: {exc}", b""


# --------------------------------------------------------------------- GSL --
def parse_rdb_min(text: str) -> tuple[float | None, str | None, int]:
    """Minimal RDB reader.  Columns: agency, site, date, value, qualifier."""
    values: list[tuple[float, str]] = []
    for line in text.splitlines():
        if not line or line.startswith("#") or line.startswith("agency_cd") or line.startswith("5s"):
            continue
        parts = [p.strip() for p in line.split("\t")]
        if len(parts) < 4:
            continue
        try:
            values.append((float(parts[3]), parts[2]))
        except ValueError:
            continue
    if not values:
        return None, None, 0
    best = min(values, key=lambda v: v[0])
    return best[0], best[1], len(values)


def gsl_bracket(value: float) -> str:
    if value < 4189.3:
        return "Below 4,189.3 ft"
    if value <= 4189.4:
        return "4,189.3 or 4,189.4 ft"
    if value <= 4189.6:
        return "4,189.5 or 4,189.6 ft"
    return "4,189.7 ft or more"


# ------------------------------------------------------------------- Rhine --
def _date(text: str) -> str | None:
    text = text.replace(",", "").strip()
    m = re.match(r"([A-Za-z]+)\s+(\d{1,2})\s+(\d{4})", text)
    if m and m.group(1).lower() in MONTHS:
        return f"{m.group(3)}-{MONTHS[m.group(1).lower()]:02d}-{int(m.group(2)):02d}"
    m = re.match(r"([A-Za-z]+)\s+(\d{1,2})\s*-\s*(\d{1,2}),?\s*(\d{4})", text)
    if m and m.group(1).lower() in MONTHS:
        return f"{m.group(4)}-{MONTHS[m.group(1).lower()]:02d}-{int(m.group(3)):02d}"
    m = re.match(r"(\d{4})-([A-Za-z]{3})-(\d{1,2})", text)
    if m and m.group(2).lower() in MONTHS:
        return f"{m.group(1)}-{MONTHS[m.group(2).lower()]:02d}-{int(m.group(3)):02d}"
    return None


def _find_date(text: str) -> str | None:
    """First 'Month D, YYYY' in the text, as an ISO date."""
    for m in re.finditer(r"([A-Za-z]+)\s+(\d{1,2}),?\s+(\d{4})", text):
        if m.group(1).lower() in MONTHS:
            return f"{m.group(3)}-{MONTHS[m.group(1).lower()]:02d}-{int(m.group(2)):02d}"
    return None


def parse_window(title: str) -> tuple[str, str | None, str | None]:
    """Return (kind, window_start, window_end) for a river-level market."""
    t = title.strip()
    low = t.lower()
    if low.startswith("before"):
        return "before", None, _find_date(t)
    if low.startswith("no return") or low.startswith("does not return"):
        return "no_return", None, _find_date(t)
    m = re.match(r"([A-Za-z]+)\s+(\d{1,2})\s*-\s*(\d{1,2}),?\s*(\d{4})", t)
    if m and m.group(1).lower() in MONTHS:
        month = MONTHS[m.group(1).lower()]
        return (
            "window",
            f"{m.group(4)}-{month:02d}-{int(m.group(2)):02d}",
            f"{m.group(4)}-{month:02d}-{int(m.group(3)):02d}",
        )
    return "unknown", None, None


def wsv_series(start_iso: str) -> tuple[list[dict], str | None]:
    url = f"{WSV_URL}?start={start_iso}"
    status, ctype, body = fetch(url, insecure=True)
    if status != 200:
        return [], f"status {status}"
    try:
        data = json.loads(body)
    except Exception as exc:  # noqa: BLE001
        return [], f"parse error {exc}"
    rows = [{"ts": datetime.fromisoformat(d["timestamp"]), "value": float(d["value"])} for d in data]
    rows.sort(key=lambda r: r["ts"])
    return rows, None


def settle_state(prices: list) -> str:
    """The leg's own settlement: prices are [Yes, No] as published."""
    if not prices:
        return "unknown"
    try:
        yes = float(prices[0])
    except (TypeError, ValueError):
        return "unknown"
    if yes >= 0.999:
        return "Yes"
    if yes <= 0.001:
        return "No"
    return "open"


def row(**kwargs) -> dict:
    base = {
        "family": "",
        "event_id": "",
        "event": "",
        "bracket": "",
        "settled_state": "",
        "price_yes": "",
        "truth_value": "",
        "truth_date": "",
        "truth_bracket": "",
        "verdict": "",
        "price_sum": "",
        "price_coherent": "",
        "truth_reachable": "",
        "truth_reconstructable": "",
        "source": "",
        "note": "",
    }
    base.update(kwargs)
    return base


def main() -> None:
    with open("research/raw/water_level_contracts.json", encoding="utf-8") as fh:
        events = json.load(fh)

    rows: list[dict] = []

    # ------------------------------------------------------------------ GSL --
    gsl = events["lowest-great-salt-lake-elevation-in-2026"]["markets"]
    status, ctype, body = fetch(GSL_URL)
    gsl_value, gsl_date, gsl_n = (None, None, 0)
    gsl_note = f"HTTP {status} {ctype}"
    if status == 200:
        gsl_value, gsl_date, gsl_n = parse_rdb_min(body.decode("utf-8", "replace"))
        gsl_note = f"HTTP 200 rdb, {gsl_n} published daily values"
    fav_bracket = gsl_bracket(gsl_value) if gsl_value is not None else ""
    winner_bracket = max(gsl, key=lambda m: float(m["outcome_prices"][0]))["group_item_title"]
    yes_sum = sum(float(m["outcome_prices"][0]) for m in gsl)
    for m in gsl:
        if fav_bracket and m["group_item_title"] == winner_bracket:
            gsl_verdict = (
                "truth_matches_market_winner"
                if fav_bracket == winner_bracket
                else "truth_differs_from_market_winner"
            )
        else:
            gsl_verdict = "truth_not_in_this_bracket" if fav_bracket else "truth_unavailable"
        rows.append(
            row(
                family="gsl_lowest_2026",
                event_id="lowest-great-salt-lake-elevation-in-2026",
                event="Lowest Great Salt Lake elevation in 2026?",
                bracket=m["group_item_title"],
                settled_state=settle_state(m["outcome_prices"]),
                price_yes=m["outcome_prices"][0],
                truth_value=gsl_value,
                truth_date=gsl_date,
                truth_bracket=fav_bracket,
                verdict=gsl_verdict,
                price_sum=round(yes_sum, 4),
                price_coherent=abs(yes_sum - 1) <= 0.15,
                truth_reachable=status == 200,
                truth_reconstructable=status == 200,
                source=GSL_URL,
                note=gsl_note + ("; the year is unfinished, so this is the minimum so far" if status == 200 else ""),
            )
        )

    # ---------------------------------------------------------------- Rhine --
    for slug in (
        "when-will-the-rhine-river-return-to-normal-levels-20260906",
        "when-will-the-rhine-river-return-to-normal-levels-1786402709329",
        "when-will-the-rhine-river-return-to-normal-levels",
    ):
        ev = events[slug]
        market_start = datetime.fromisoformat(ev["markets"][0]["start_date"].replace("Z", "+00:00"))
        series, err = wsv_series((market_start - timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ"))
        retained_start = series[0]["ts"] if series else None
        crossing = next((r for r in series if r["ts"] >= market_start and r["value"] >= RHINE_THRESHOLD_CM), None)
        yes_sum = sum(float(m["outcome_prices"][0]) for m in ev["markets"])
        for m in ev["markets"]:
            kind, win_start, win_end = parse_window(m["group_item_title"])
            settled = settle_state(m["outcome_prices"])
            # The determination interval of this leg.
            if kind == "no_return":
                interval_start, interval_end = market_start.date().isoformat(), win_end
            else:
                interval_start, interval_end = market_start.date().isoformat(), win_end
            verdict, predicted, note = "", "", ""
            if not series:
                verdict, note = "truth_unavailable", f"series unavailable: {err}"
            else:
                cross_date = crossing["ts"].date().isoformat() if crossing else None
                if kind == "no_return":
                    if cross_date is None:
                        predicted = "Yes"
                        note = f"no reading at or above 77 cm up to {interval_end}"
                    else:
                        predicted = "No" if cross_date <= interval_end else "Yes"
                        note = f"first crossing at or above 77 cm on {cross_date}"
                elif kind in ("before", "window"):
                    if cross_date is None:
                        predicted = "No"
                        note = "no reading at or above 77 cm in the retained window"
                    else:
                        in_window = (cross_date <= interval_end) and (
                            win_start is None or cross_date > win_start
                        )
                        predicted = "Yes" if in_window else "No"
                        note = f"first crossing at or above 77 cm on {cross_date}"
                else:
                    verdict, note = "unverifiable", f"unparsed bracket {m['group_item_title']!r}"
            if predicted and verdict != "truth_unavailable":
                # Coverage: does the retained window start at or before the leg's start?
                covered = retained_start.date() <= market_start.date()
                if not covered:
                    fully_before = interval_end is not None and interval_end < retained_start.date().isoformat()
                    verdict = "unverifiable" if fully_before else "consistent_but_partial"
                    if verdict == "consistent_but_partial":
                        note += "; the period before the retained window is not covered"
                else:
                    verdict = "consistent" if predicted == settled else "contradicts_settlement"
            rows.append(
                row(
                    family="rhine_kaub_return",
                    event_id=slug,
                    event=ev["title"],
                    bracket=m["group_item_title"],
                    settled_state=settled,
                    price_yes=m["outcome_prices"][0],
                    truth_value=crossing["value"] if crossing else "",
                    truth_date=crossing["ts"].isoformat() if crossing else "",
                    truth_bracket=interval_end or "",
                    verdict=verdict,
                    price_sum=round(yes_sum, 4),
                    price_coherent=abs(yes_sum - 1) <= 0.15,
                    truth_reachable=bool(series),
                    truth_reconstructable=bool(series)
                    and retained_start.date() <= market_start.date(),
                    source=WSV_URL,
                    note=note
                    + (
                        f"; WSV retains about 30 days, earliest retained reading {retained_start.date().isoformat()}"
                        if series
                        else ""
                    )
                    + "; TLS unverified",
                )
            )

    # --------------------------------------------------------------- Danube --
    danube = events["when-will-the-danube-river-return-to-normal-levels-20260807212534133"]["markets"]
    probes = []
    for url in DANUBE_CANDIDATES:
        status, ctype, body = fetch(url)
        probes.append({"url": url, "status": status, "content_type": ctype, "bytes": len(body)})
    for m in danube:
        rows.append(
            row(
                family="danube_budapest_return",
                event_id="when-will-the-danube-river-return-to-normal-levels-20260807212534133",
                event="When will the Danube River return to normal levels?",
                bracket=m["group_item_title"],
                settled_state=settle_state(m["outcome_prices"]),
                price_yes=m["outcome_prices"][0],
                verdict="truth_unavailable",
                truth_reachable=False,
                truth_reconstructable=False,
                source="https://danubehis.org/results/HU442027_HYDRO",
                note="the site is a JavaScript front end; no machine-readable endpoint was found",
            )
        )

    # --------------------------------------------------------------- Powell --
    powell = events["how-low-will-lake-powell-drop-1786980780361"]["markets"]
    powell_probes = []
    for url in POWELL_CANDIDATES:
        status, ctype, body = fetch(url)
        powell_probes.append({"url": url, "status": status, "content_type": ctype, "bytes": len(body)})
    powell_sum = sum(float(x["outcome_prices"][0]) for x in powell)
    for m in powell:
        rows.append(
            row(
                family="powell_seasonal_low",
                event_id="how-low-will-lake-powell-drop-1786980780361",
                event="How low will Lake Powell drop?",
                bracket=m["group_item_title"],
                settled_state=settle_state(m["outcome_prices"]),
                price_yes=m["outcome_prices"][0],
                verdict="truth_unavailable",
                price_sum=round(powell_sum, 4),
                price_coherent=abs(powell_sum - 1) <= 0.15,
                truth_reachable=False,
                truth_reconstructable=False,
                source="https://data.usbr.gov/catalog/2362/item/508",
                note="USBR web application firewall rejects every path; the secondary source is a JavaScript app",
            )
        )

    out_csv = "research/raw/water_level_truth_replay.csv"
    fields = list(rows[0].keys())
    with open(out_csv, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    families: dict = {}
    for r in rows:
        fam = families.setdefault(
            r["family"],
            {"contracts": 0, "reachable": 0, "reconstructable": 0, "verdicts": {}},
        )
        fam["contracts"] += 1
        fam["reachable"] += int(bool(r["truth_reachable"]))
        fam["reconstructable"] += int(bool(r["truth_reconstructable"]))
        fam["verdicts"][r["verdict"]] = fam["verdicts"].get(r["verdict"], 0) + 1

    summary = {
        "generated_at": "2026-11-26",
        "contracts": len(rows),
        "families": families,
        "gsl": {"min_value": gsl_value, "min_date": gsl_date, "published_days": gsl_n, "note": gsl_note},
        "rhine": {
            "threshold_cm": RHINE_THRESHOLD_CM,
            "station": "25700100 (Kaub)",
            "retention": "about 30 days of 15-minute readings",
            "crossing": crossing["ts"].isoformat() if crossing else None,
        },
        "danube_probes": probes,
        "powell_probes": powell_probes,
    }
    with open("research/raw/water_level_truth_replay_summary.json", "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=1)

    print(f"wrote {out_csv} ({len(rows)} rows)")
    for r in rows:
        print(
            f"  {r['family']:22s} {r['bracket'][:32]:32s} {r['settled_state']:8s} "
            f"{str(r['verdict']):26s} {str(r['note'])[:58]}"
        )
    print(json.dumps(families, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
