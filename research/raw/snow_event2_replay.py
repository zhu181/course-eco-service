"""Path G / snow event 2: structural replay of "First snow of the 2026 season"
(slug ``first-snow-2026``).

Status: **structural check only — truth acceptance is pending settlement.**
The event's legs settle by 2026-12-04 (deadline 11/30 + 3-day outer limit +
report lag), so the ACIS truth side is written as an explicit TODO and must
be run only after settlement.

Contract (from the market description): each leg is a city + deadline binary
market resolving Yes if the city records **any snowfall, including trace
("T")**, between market creation and the deadline (NWS climate day, midnight
to midnight local).  Two reproducibility caveats, both declared:

* **Trace days**: ACIS reports trace as the string "T".  The contract counts
  trace as snowfall, but trace is by definition an unmeasurable amount
  (< 0.1 in), so reproducibility on trace days is limited: a leg that
  resolved Yes on a trace-only day cannot be confirmed or refuted to better
  than "the station reported T".  The truth replay (TODO) must treat trace
  days as Yes but flag them.
* **Window**: the window starts at market creation.  NOTE the creation
  timestamp observed on the event is 2026-09-02T20:28:10Z (Gamma
  ``creationDate``), earlier than the 2026-11-21 quoted in the routing task;
  the script uses the Gamma value and records the discrepancy for review.

Structural checks run NOW (before settlement):

* **Nested monotonicity** (package gate ``pipeline.coherence.nested_coherence``):
  within a city, P(any snow by Oct 31) <= P(any snow by Nov 15) <= P(any snow
  by Nov 30) — the deadlines are nested events, so the Yes prices must form a
  non-decreasing staircase.  Tolerance = 0.0 (the package's
  ``DEFAULT_NESTED_TOLERANCE``): legs are independent binary markets with
  tick-scale (0.001) quote noise, but a *decrease* across a strictly nested
  pair is a re-pricing failure at any sane tolerance, and the same strict
  choice reproduces the published 9/16 on the AQI family.
* **Price gate**: every YES price in [0, 1].
* **Divisibility gate**: NOT applicable — for a fixed deadline the legs are
  different cities (disjoint stations), so their probabilities need not sum
  to 1 (many cities may all record snow).  Recorded, not enforced.

Outputs land in ``research/raw/snow_event2_replay/``.
"""

from __future__ import annotations

import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, "src")
sys.path.insert(0, "research/raw")
from course_eco_service.pipeline.collect import fetch_price_history, yes_token_id  # noqa: E402
from course_eco_service.pipeline.coherence import nested_coherence, nested_sensitivity  # noqa: E402

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
GAMMA = "https://gamma-api.polymarket.com/events"
OUT = Path("research/raw/snow_event2_replay")
CACHE = Path("research/_cache/acis_snow")
SLUG = "first-snow-2026"
SETTLEMENT_DATE = "2026-12-04"  # outer limit; truth acceptance ONLY after this

DEADLINES = ["October 31", "November 15", "November 30"]


def fetch_event() -> dict:
    req = urllib.request.Request(f"{GAMMA}?slug={SLUG}", headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read())[0]


LEG_RE = re.compile(r"Will it snow in (.+), [A-Z]{2} by (October 31|November 15|November 30)\?")


def parse_leg(question: str) -> tuple[str, str] | None:
    m = LEG_RE.match(question or "")
    return (m.group(1), m.group(2)) if m else None


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    event = fetch_event()
    markets = event["markets"]
    creation = event.get("creationDate")

    legs = []
    for m in markets:
        parsed = parse_leg(m.get("question", ""))
        if parsed is None:
            print(f"UNPARSED leg: {m.get('question')!r}")
            continue
        city, deadline = parsed
        token = yes_token_id(m)
        if token is None:
            print(f"NO TOKEN: {m.get('question')!r}")
            continue
        time.sleep(0.2)
        history = fetch_price_history(token, fidelity=1440)
        legs.append({
            "city": city, "deadline": deadline, "market_id": str(m["id"]),
            "token_id": token, "history": history,
            "last_price": history[-1]["p"] if history else None,
            "closed": m.get("closed"), "resolved": m.get("resolved"),
        })

    # --- nested monotonicity per city across its deadline staircase --------
    by_city: dict[str, dict[str, float | None]] = {}
    for leg in legs:
        by_city.setdefault(leg["city"], {})[leg["deadline"]] = leg["last_price"]

    per_city_gates = {}
    violations = []
    for city, p_by in sorted(by_city.items()):
        ordered = [(d, p_by.get(d)) for d in DEADLINES if d in p_by]
        prices = [p for _, p in ordered]
        labels = [d for d, _ in ordered]
        gate = nested_coherence(prices, 0.0, labels=labels,
                                note="snow event 2 deadline staircase")
        per_city_gates[city] = {
            "labels": labels,
            "prices": prices,
            "coherent": gate.coherent,
            "violations": gate.violations,
            "as_row": gate.as_row(),
        }
        if not gate.coherent:
            violations.append({"city": city, "violations": gate.violations})
    sens = {city: nested_sensitivity([p for p in g["prices"] if p is not None])
            for city, g in per_city_gates.items()
            if all(p is not None for p in g["prices"])}

    # --- price gate ---------------------------------------------------------
    price_gate_fail = [
        {"city": l["city"], "deadline": l["deadline"], "price": l["last_price"]}
        for l in legs if l["last_price"] is None or not (0.0 <= l["last_price"] <= 1.0)
    ]

    summary = {
        "event": {
            "slug": SLUG, "title": event.get("title"),
            "creation_date_gamma": creation,
            "creation_date_task_claim": "2026-11-21",
            "discrepancy_note": "Gamma creationDate is 2026-09-02T20:28:10Z, earlier than the "
                                "2026-11-21 quoted in the routing task; this script uses the "
                                "Gamma value and flags the discrepancy for review.",
            "end_date": event.get("endDate"),
            "n_markets": len(markets),
            "description_trace_clause": "any snowfall, including trace",
        },
        "status": "STRUCTURAL CHECK ONLY — truth acceptance is pending settlement "
                  f"(outer limit {SETTLEMENT_DATE}).",
        "truth_acceptance_todo": "TODO(run after 2026-12-04): for each city fetch ACIS "
                                 "elems=snow from the creation date to the deadline; count "
                                 "any snowfall incl. 'T' trace; flag trace-only Yes legs as "
                                 "'limited reproducibility on trace days'; compare with the "
                                 "resolved outcomes.",
        "reproducibility_caveats": [
            "Trace days: contract counts trace ('T') as snowfall, but trace is "
            "unmeasurable (< 0.1 in) — limited reproducibility on trace days.",
            "Window starts at market creation (Gamma creationDate).",
        ],
        "n_legs": len(legs),
        "cities": sorted(by_city),
        "per_city_nested_gate": per_city_gates,
        "nested_gate": {
            "tolerance": 0.0,
            "tolerance_rationale": "Strict 0.0: legs are independent binary markets, but a "
                                   "decrease across a strictly nested deadline pair is a "
                                   "re-pricing failure at any sane tolerance; the same strict "
                                   "choice reproduces the published 9/16 on the AQI family "
                                   "(see research/raw/aqi_nested_gate_replay).",
            "n_cities": len(by_city),
            "n_violated_cities": len(violations),
            "violations": violations,
        },
        "nested_sensitivity": sens,
        "price_gate": {"n_fail": len(price_gate_fail), "failures": price_gate_fail,
                       "note": "YES prices must lie in [0,1]; the event is a per-city binary "
                               "panel, so no divisibility (sum-to-1) gate applies across "
                               "cities at a fixed deadline."},
        "legs": [{k: v for k, v in l.items() if k != "history"} for l in legs],
    }
    (OUT / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n"
    )
    (OUT / "histories.json").write_text(
        json.dumps({l["market_id"]: l["history"] for l in legs}, indent=1),
        encoding="utf-8", newline="\n")

    print(f"legs parsed: {len(legs)}/{len(markets)}  cities: {len(by_city)}")
    print(f"nested gate: {len(by_city) - len(violations)}/{len(by_city)} cities coherent, "
          f"{len(violations)} violated")
    for v in violations:
        print("  VIOLATED", v["city"], v["violations"])
    print(f"price gate failures: {len(price_gate_fail)}")
    print("status: structural only; truth acceptance TODO after", SETTLEMENT_DATE)


if __name__ == "__main__":
    main()
