"""Path I / snow event 2: truth acceptance for "First snow of the 2026 season".

This is the deferred action from ticket 17 (see
``.scratch/ecosystem-service-paths/issues/17-snow-family-skill-and-cli-pipeline.md``):
the event settled on 2026-12-04, so the ACIS truth side is now run and compared
with the platform's resolved outcomes.

Contract (from each market description): each leg is a city + deadline binary,
resolving Yes if the named station records **any snowfall, including trace
("T")**, on any day between market creation (2026-09-02T20:31:03Z) and the
deadline, 11:59 PM local time.  Truth is NWS Daily Climate Report snowfall,
which is what ACIS ``elems=snow`` serves (inches; trace is the string "T").

Two declared limits:

* **Trace days**: the contract counts trace, and ACIS exposes trace as "T", so
  the truth side can reproduce Yes on a trace-only day *as a Yes*; what it
  cannot do is measure the amount (< 0.1 in).  Trace-only legs are flagged.
* **Missing ACIS days** (``M``) inside a window are not silently treated as
  zero.  Each one is listed and, where it matters, corroborated against the
  NWS CLI product's ``SNOWFALL / MONTH TO DATE`` (a trace shows as ``T`` there,
  so ``0.0`` means no snow and no trace).

Structural checks (nested staircase + prices) were frozen before settlement in
``snow_event2_replay.py``; this script does **not** re-read prices, because the
post-settlement price history is 0/1 and would destroy the event-preceding
reading.  It reads that frozen summary for leg identity and writes:

* ``research/raw/snow_event2_replay/truth_acceptance.json``
* ``research/raw/snow_event2_replay/truth_legs.csv``
* and patches the ``truth_acceptance`` block in ``summary.json``.

Run with the network proxy exported (the same convention as the other
research scripts)::

    HTTPS_PROXY=http://127.0.0.1:7890 python research/raw/snow_event2_truth.py
"""

from __future__ import annotations

import csv
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "research/raw/snow_event2_replay"
CACHE = REPO / "research/_cache"
ACIS_CACHE = CACHE / "acis_snow"
EVENT_CACHE = CACHE / "snow_event2_live_event.json"
DENVER_BBOX = "-105.6,39.4,-104.3,40.3"
DENVER_BBOX_CACHE = CACHE / "denver_bbox_snow_2026-11-03.json"

GAMMA = "https://gamma-api.polymarket.com/events?slug=first-snow-2026"
START = "2026-09-02"  # creationDate 2026-09-02T20:31:03Z -> local climate day
END = "2026-12-04"  # outer limit; no deadline is later than 2026-11-30
DEADLINE_NAMES = ("October 31", "November 15", "November 30")
DEADLINE_DATES = {
    "October 31": "2026-10-31",
    "November 15": "2026-11-15",
    "November 30": "2026-11-30",
}
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"

# The only ACIS ``M`` days inside a settled window (all others are 12-04, after
# the last deadline).  Each is resolved by a later NWS CLI report whose
# ``SNOWFALL / MONTH TO DATE`` is 0.0.  In CLI text a trace appears as ``T``,
# so 0.0 means neither snow nor trace.  Quotes were read on 2026-12-05.
MISSING_DAY_CORROBORATION = {
    "KMCI": {
        "missing_dates": ["2026-11-05", "2026-11-06", "2026-11-21"],
        "reports": [
            {
                "product": "CLIMATE REPORT, Kansas City International MO",
                "valid_for": "2026-11-21",
                "snowfall_month_to_date": "0.0",
                "url": "https://mesonet.agron.iastate.edu/cgi-bin/afos/retrieve.py"
                       "?pil=CLIMCI&sdate=2026-11-21&edate=2026-11-21&fmt=text",
                "quote": "SNOWFALL (IN) TODAY MM ... MONTH TO DATE 0.0 ... SINCE SEP 1 0.0",
            },
            {
                "product": "CLIMATE REPORT, Kansas City International MO",
                "valid_for": "2026-11-22",
                "snowfall_month_to_date": "0.0",
                "url": "https://forecast.weather.gov/product.php?site=NWS&issuedby=MCI"
                       "&product=CLI&format=CI&version=38&glossary=0",
                "quote": "SNOWFALL (IN) TODAY MM ... MONTH TO DATE 0.0 ... SINCE SEP 1 0.0",
            },
        ],
        "conclusion": "No snow and no trace through 2026-11-21; the 11-05/11-06 "
                      "and 11-21 gaps cannot hide a qualifying day.",
    },
    "KDCA": {
        "missing_dates": ["2026-11-27"],
        "reports": [
            {
                "product": "CLIMATE REPORT, Washington National DC",
                "valid_for": "2026-11-29",
                "snowfall_month_to_date": "0.0",
                "url": "https://mesonet.agron.iastate.edu/cgi-bin/afos/retrieve.py"
                       "?pil=CLIDCA&sdate=2026-11-29&edate=2026-11-29&fmt=text",
                "quote": "SNOWFALL (IN) TODAY 0.0 ... MONTH TO DATE 0.0 ... SINCE JUL 1 0.0",
            },
        ],
        "conclusion": "No snow and no trace through 2026-11-29; the 11-27 gap "
                      "cannot hide a qualifying day.",
    },
}

LEG_RE = re.compile(
    r"Will it snow in (.+), [A-Z]{2} by (October 31|November 15|November 30)\?"
)

# The one leg that settled against its own stated source.  Evidence was read on
# 2026-12-05 from ACIS, the IEM AFOS archive for CLIDEN, KDEN METAR, and a
# CoCoRaHS bbox query around Denver.  This is a settlement anomaly, not a data
# gap: the source is complete and says No.
SETTLEMENT_ANOMALIES = {
    ("Denver", "November 15"): {
        "market_id": "4171005",
        "resolved_outcome": "Yes",
        "truth_outcome": "No",
        "settled_at": "2026-11-03T22:07:21Z",
        "source_station": "KDEN",
        "evidence": [
            "ACIS KDEN elems=snow: 0.0 on every day 2026-09-02..2026-11-15; "
            "the first trace is 2026-11-21.",
            "All 23 CLIDEN products archived for 2026-10-31..2026-11-05 either "
            "omit the SNOWFALL section or print MONTH TO DATE 0.0 / SINCE SEP 1 "
            "0.0; none reports snow or trace snow.",
            "The 2026-11-03 14:29 UTC CLIDEN (the latest report before the "
            "22:07 UTC settlement) shows PRECIPITATION TODAY T but no SNOWFALL "
            "section; the next report with a SNOWFALL section (2026-11-04 07:31 "
            "UTC) still shows 0.0.",
            "KDEN METAR 2026-11-01..2026-11-03 has no SN, SG, or other snow code "
            "(only -RA, BR, FG).",
            "On the 2026-11-03 climate day, 11 CoCoRaHS stations in the Denver "
            "foothills (Nederland, Evergreen, Conifer, Kittredge, Golden, Floyd "
            "Hill) reported T..0.2 in snow; KDEN, the contract's only station, "
            "did not.",
        ],
        "reading": "The settlement is not reproducible from the contract's "
                   "stated KDEN source.  The timing is consistent with a resolver "
                   "using nearby foothill stations (contrary to the KDEN-only "
                   "rule) or reading the 2026-11-03 trace precipitation as trace "
                   "snowfall; the data cannot distinguish these mechanisms.",
    },
}

STATION_RE = re.compile(r"station (K[A-Z]{3})")


def get(url: str, cache: Path | None = None) -> bytes:
    if cache is not None and cache.exists():
        return cache.read_bytes()
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=90) as resp:
        raw = resp.read()
    if cache is not None:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_bytes(raw)
    return raw


def live_event() -> dict:
    raw = get(GAMMA, EVENT_CACHE)
    events = json.loads(raw.decode("utf-8"))
    return events[0]


def denver_foothills_hits() -> list[dict]:
    """CoCoRaHS stations with snow on 2026-11-03 near Denver.

    Used only to describe the Denver settlement anomaly: the contract's station
    is KDEN, but a resolver reading the wider metro area would have seen snow
    in the foothills that day.  Cached because the endpoint is slow.
    """
    if not DENVER_BBOX_CACHE.exists():
        payload = json.dumps({
            "bbox": DENVER_BBOX,
            "sdate": "2026-11-03",
            "edate": "2026-11-03",
            "elems": "snow",
            "output": "json",
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://data.rcc-acis.org/MultiStnData",
            data=payload,
            headers={"User-Agent": UA, "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            raw = resp.read()
        DENVER_BBOX_CACHE.parent.mkdir(parents=True, exist_ok=True)
        DENVER_BBOX_CACHE.write_bytes(raw)
    data = json.loads(DENVER_BBOX_CACHE.read_bytes().decode("utf-8"))
    hits = []
    for station in data.get("data", []):
        values = station.get("data") or []
        if not values:
            continue
        raw = values[0][0] if isinstance(values[0], list) else values[0]
        if raw in (None, "M", "0.0", "0"):
            continue
        hits.append({
            "name": station["meta"]["name"],
            "sid": station["meta"]["sids"][-1],
            "date": "2026-11-03",
            "snow": raw,
        })
    return sorted(hits, key=lambda h: h["name"])


def acis_rows(sid: str) -> list[dict]:
    url = (
        "https://data.rcc-acis.org/StnData"
        f"?sid={sid}&sdate={START}&edate={END}&elems=snow&output=json"
    )
    cache = ACIS_CACHE / f"{sid}_{START}_{END}.json"
    data = json.loads(get(url, cache).decode("utf-8"))
    rows = []
    for d, raw in data.get("data", []):
        if isinstance(raw, dict):
            raw = raw.get("snow")
        elif isinstance(raw, list) and raw:
            raw = raw[0]
        if raw is None:
            continue
        if isinstance(raw, str):
            raw = raw.strip()
            if raw == "T":
                rows.append({"date": d, "snow": "T", "inches": 0.0})
                continue
            if re.fullmatch(r"\d+(\.\d+)?", raw):
                rows.append({"date": d, "snow": float(raw), "inches": float(raw)})
                continue
            rows.append({"date": d, "snow": None, "missing": raw})
            continue
        rows.append({"date": d, "snow": float(raw), "inches": float(raw)})
    return rows


def any_snow(rows: list[dict], start: str, end: str) -> dict:
    window = [r for r in rows if start <= r["date"] <= end]
    qualifying = [
        r for r in window
        if r["snow"] == "T" or (isinstance(r["snow"], float) and r["snow"] > 0)
    ]
    missing = [r["date"] for r in window if r.get("missing")]
    trace_days = [r["date"] for r in qualifying if r["snow"] == "T"]
    measured_days = [r["date"] for r in qualifying if isinstance(r["snow"], float)]
    return {
        "n_days": len(window),
        "qualifying_days": [r["date"] for r in qualifying],
        "first_qualifying_date": qualifying[0]["date"] if qualifying else None,
        "trace_days": trace_days,
        "measured_days": measured_days,
        "trace_only": bool(qualifying) and not measured_days,
        "total_inches": round(
            sum(r["inches"] for r in qualifying if "inches" in r), 2
        ),
        "missing_days": missing,
    }


def outcome_yes(market: dict) -> bool:
    prices = market.get("outcomePrices")
    if isinstance(prices, str):
        prices = json.loads(prices)
    return str(prices[0]).strip() == "1"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    frozen = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))
    frozen_by_market = {str(l["market_id"]): l for l in frozen["legs"]}

    event = live_event()
    markets = event["markets"]

    station_rows: dict[str, list[dict]] = {}
    legs = []
    city_first: dict[str, dict] = {}

    for market in markets:
        question = market.get("question", "")
        match = LEG_RE.match(question)
        if match is None:
            raise SystemExit(f"unparsed question: {question!r}")
        city, deadline = match.group(1), match.group(2)
        station = STATION_RE.search(market.get("description") or "")
        if station is None:
            raise SystemExit(f"no station in description: {question!r}")
        sid = station.group(1)

        rows = station_rows.setdefault(sid, acis_rows(sid))
        truth = any_snow(rows, START, DEADLINE_DATES[deadline])
        resolved = outcome_yes(market)
        expected = truth["first_qualifying_date"] is not None
        corroboration = MISSING_DAY_CORROBORATION.get(sid)
        unresolved_missing = [
            d for d in truth["missing_days"]
            if not corroboration or d not in corroboration["missing_dates"]
        ]

        record = {
            "market_id": str(market["id"]),
            "city": city,
            "station": sid,
            "deadline": deadline,
            "window": [START, DEADLINE_DATES[deadline]],
            **truth,
            "expected_yes": expected,
            "resolved_yes": resolved,
            "match": expected == resolved,
            "trace_only_yes": expected and truth["trace_only"],
            "unresolved_missing_days": unresolved_missing,
            "closed_time": market.get("closedTime"),
            "last_price_pre_settlement": frozen_by_market.get(
                str(market["id"]), {}
            ).get("last_price"),
        }
        legs.append(record)
        city_first.setdefault(city, {})[deadline] = record

    mismatches = [l for l in legs if not l["match"]]
    trace_only = [l for l in legs if l["trace_only_yes"]]
    missing = [
        {"city": l["city"], "station": l["station"], "deadline": l["deadline"],
         "missing_days": l["missing_days"],
         "unresolved_missing_days": l["unresolved_missing_days"]}
        for l in legs if l["missing_days"]
    ]

    settlement_anomalies = []
    for l in mismatches:
        key = (l["city"], l["deadline"])
        known = SETTLEMENT_ANOMALIES.get(key)
        record = {
            "city": l["city"],
            "station": l["station"],
            "deadline": l["deadline"],
            "market_id": l["market_id"],
            "first_qualifying_date": l["first_qualifying_date"],
            "expected_yes": l["expected_yes"],
            "resolved_yes": l["resolved_yes"],
            "closed_time": l["closed_time"],
            **(known or {
                "reading": "Mismatch not covered by the hand-checked anomaly "
                           "set; inspect before accepting.",
                "evidence": [],
            }),
        }
        if key == ("Denver", "November 15"):
            record["nearby_stations_2026-11-03"] = denver_foothills_hits()
        settlement_anomalies.append(record)

    # A nested deadline staircase must also be monotone in truth.
    staircase_violations = []
    for city, by_deadline in city_first.items():
        seq = [by_deadline[d]["expected_yes"] for d in DEADLINE_NAMES
               if d in by_deadline]
        if any(a and not b for a, b in zip(seq, seq[1:])):
            staircase_violations.append({"city": city, "expected_yes": seq})

    result = {
        "event": {
            "slug": event.get("slug"),
            "title": event.get("title"),
            "creation_date": event.get("creationDate"),
            "end_date": event.get("endDate"),
            "closed": event.get("closed"),
            "n_markets": len(markets),
        },
        "status": (
            "TRUTH ACCEPTANCE COMPLETE (settled 2026-12-04)"
            if not mismatches else
            "TRUTH ACCEPTANCE COMPLETE WITH SETTLEMENT ANOMALIES "
            "(settled 2026-12-04)"
        ),
        "truth_source": {
            "product": "RCC-ACIS StnData, elems=snow (NWS Daily Climate Report)",
            "url_template": "https://data.rcc-acis.org/StnData?sid={sid}"
                            "&sdate=2026-09-02&edate=2026-12-04&elems=snow&output=json",
            "units": "inches",
            "trace": '"T" = trace, counted as Yes per the contract',
        },
        "window": {"start": START, "end": END,
                   "rule": "creation through deadline, 11:59 PM local time"},
        "reproducibility_caveats": [
            "Trace days: a trace-only Yes is reproduced as Yes (ACIS 'T') but the "
            "amount is unmeasurable (< 0.1 in).",
            "Missing ACIS days inside a window are listed, never imputed as zero; "
            "the two stations with such days are corroborated by later NWS CLI "
            "reports with SNOWFALL MONTH TO DATE 0.0.",
            "The truth side does not re-read prices; pre-settlement prices are the "
            "frozen ones in summary.json / histories.json.",
        ],
        "missing_day_corroboration": MISSING_DAY_CORROBORATION,
        "counts": {
            "n_legs": len(legs),
            "n_expected_yes": sum(1 for l in legs if l["expected_yes"]),
            "n_resolved_yes": sum(1 for l in legs if l["resolved_yes"]),
            "n_match": sum(1 for l in legs if l["match"]),
            "n_mismatch": len(mismatches),
            "n_settlement_anomalies": len(settlement_anomalies),
            "n_unexplained_mismatches": sum(
                1 for a in settlement_anomalies
                if not SETTLEMENT_ANOMALIES.get((a["city"], a["deadline"]))
            ),
            "n_trace_only_yes": len(trace_only),
            "n_legs_with_missing_days": len(missing),
            "n_unresolved_missing_legs": sum(
                1 for l in legs if l["unresolved_missing_days"]
            ),
            "n_truth_staircase_violations": len(staircase_violations),
        },
        "mismatches": [
            {k: l[k] for k in ("city", "station", "deadline", "first_qualifying_date",
                               "expected_yes", "resolved_yes")}
            for l in mismatches
        ],
        "settlement_anomalies": settlement_anomalies,
        "trace_only_legs": [
            {k: l[k] for k in ("city", "station", "deadline", "trace_days")}
            for l in trace_only
        ],
        "staircase_violations": staircase_violations,
        "missing_days": missing,
        "legs": legs,
    }

    (OUT / "truth_acceptance.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n"
    )

    nearby = []
    for a in settlement_anomalies:
        nearby.extend(a.get("nearby_stations_2026-11-03", []))
    if nearby:
        with (OUT / "denver_foothills_2026-11-03.csv").open(
            "w", encoding="utf-8", newline=""
        ) as fh:
            writer = csv.DictWriter(
                fh, fieldnames=["name", "sid", "date", "snow"],
                lineterminator="\n",
            )
            writer.writeheader()
            writer.writerows(nearby)

    fieldnames = [
        "market_id", "city", "station", "deadline", "window_start", "window_end",
        "first_qualifying_date", "qualifying_days", "trace_days", "measured_days",
        "trace_only", "total_inches", "missing_days", "unresolved_missing_days",
        "expected_yes", "resolved_yes", "match", "trace_only_yes",
        "last_price_pre_settlement", "closed_time",
    ]
    with (OUT / "truth_legs.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for l in legs:
            writer.writerow({
                **{k: l[k] for k in fieldnames if k in l},
                "window_start": l["window"][0],
                "window_end": l["window"][1],
                "qualifying_days": ";".join(l["qualifying_days"]),
                "trace_days": ";".join(l["trace_days"]),
                "measured_days": ";".join(l["measured_days"]),
                "missing_days": ";".join(l["missing_days"]),
                "unresolved_missing_days": ";".join(l["unresolved_missing_days"]),
            })

    # Keep the frozen structural summary self-describing, without touching its
    # structural numbers.
    frozen["status"] = (
        "STRUCTURAL CHECK (pre-settlement, frozen) + TRUTH ACCEPTANCE COMPLETE "
        "(2026-12-04 settlement)"
    )
    frozen["truth_acceptance"] = {
        "status": result["status"],
        "artifact": "truth_acceptance.json",
        "legs_csv": "truth_legs.csv",
        "n_match": result["counts"]["n_match"],
        "n_legs": result["counts"]["n_legs"],
        "n_mismatch": result["counts"]["n_mismatch"],
        "n_settlement_anomalies": result["counts"]["n_settlement_anomalies"],
        "n_unexplained_mismatches": result["counts"]["n_unexplained_mismatches"],
        "n_trace_only_yes": result["counts"]["n_trace_only_yes"],
        "n_unresolved_missing_legs": result["counts"]["n_unresolved_missing_legs"],
    }
    frozen.pop("truth_acceptance_todo", None)
    (OUT / "summary.json").write_text(
        json.dumps(frozen, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n"
    )

    print(f"legs: {len(legs)}  match: {result['counts']['n_match']}/{len(legs)}  "
          f"mismatch: {len(mismatches)}")
    print(f"expected Yes: {result['counts']['n_expected_yes']}  "
          f"resolved Yes: {result['counts']['n_resolved_yes']}")
    print(f"trace-only Yes legs: {len(trace_only)}  "
          f"unresolved missing legs: {result['counts']['n_unresolved_missing_legs']}")
    for m in mismatches:
        print("  MISMATCH", m)
    for a in settlement_anomalies:
        print("  ANOMALY", a["city"], a["deadline"], a["resolved_outcome"],
              "vs truth", a["truth_outcome"])
    for t in trace_only:
        print("  TRACE-ONLY YES", t["city"], t["deadline"], t["trace_days"])


if __name__ == "__main__":
    sys.exit(main())
