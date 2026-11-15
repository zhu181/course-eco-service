"""Final numbers for research/energy-price-leg-admission.md.

Combines:
  research/_groups.json      (per-leg market records, fetched 2026-11-12)
  research/_table.json       (per-family aggregates)
  research/_universe.json.gz (raw Gamma event payloads incl. rules text)

Outputs research/raw/oil_event_census.json and prints the tables used in the note.
"""

from __future__ import annotations

import gzip
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
G = json.loads((REPO / "research/_groups.json").read_text(encoding="utf-8"))
U = json.loads(gzip.open(REPO / "research/_universe.json.gz", "rt", encoding="utf-8").read())

OIL_RE = re.compile(r"WTI|Crude Oil \(CL\)|Crude Oil \(WTI\)")


def basis_of(event: dict) -> str:
    """Settlement basis of an event, from its rules text / resolutionSource."""
    desc = (event.get("description") or "") + " " + (event.get("resolutionSource") or "")
    if "CME" in desc:
        return "CME settlement (rules text)"
    if "pyth" in desc.lower():
        return "Pyth oracle"
    if "EIA" in desc or "eia.gov" in desc:
        return "EIA"
    return "unspecified"


def template_of(title: str) -> str:
    if re.match(r"What will Crude Oil \(CL\) settle at in", title):
        return "CL_settle_bracket"
    if re.match(r"Will Crude Oil \(CL\) hit__? ?by end of", title):
        return "CL_month_end_touch"
    if re.match(r"Will Crude Oil \(CL\) hit__? ?Week of", title):
        return "CL_week_touch"
    if re.match(r"What will WTI Crude Oil \(WTI\) hit in", title):
        return "WTI_month_touch"
    if re.match(r"What will WTI Crude Oil \(WTI\) hit Week of", title):
        return "WTI_week_touch"
    if re.match(r"WTI Crude Oil \(WTI\) closes above", title):
        return "WTI_daily_close_strike"
    if re.match(r"WTI Crude Oil \(WTI\) Up or Down", title):
        return "WTI_daily_direction"
    if re.match(r"Crude Oil \(CL\) Up or Down", title):
        return "CL_daily_direction"
    if re.match(r"Will WTI Crude Oil \(WTI\) hit Week of", title):
        return "WTI_week_touch"
    return "other"


oil_events = [e for e in U if OIL_RE.search(e.get("title", ""))]
print(f"oil-related events in universe: {len(oil_events)}")

# ---- per-event template x basis census, with legs/volume from _groups.json
legs_by_slug = {}
for fam in ("oil_price_level", "oil_geo", "gas_price_level"):
    for g in G[fam]:
        legs_by_slug.setdefault(g["slug"], g)

rows = []
for e in oil_events:
    ms = e.get("markets") or []
    legrec = [legs_by_slug.get(m.get("slug")) for m in ms]
    legrec = [r for r in legrec if r]
    vol = sum(r.get("volume") or 0 for r in legrec)
    closed = sum(1 for r in legrec if r["closed"])
    rows.append({
        "id": e.get("id"),
        "title": e.get("title"),
        "template": template_of(e.get("title", "")),
        "basis": basis_of(e),
        "legs": len(legrec),
        "closed": closed,
        "volume": round(vol, 2),
        "end": (e.get("endDate") or "")[:10],
        "closed_event": e.get("closed"),
    })

agg = defaultdict(lambda: {"events": 0, "legs": 0, "closed_legs": 0, "volume": 0.0, "titles": []})
for r in rows:
    a = agg[r["template"]]
    a["events"] += 1
    a["legs"] += r["legs"]
    a["closed_legs"] += r["closed"]
    a["volume"] += r["volume"]
    if len(a["titles"]) < 6:
        a["titles"].append(r["title"])
print("\n== event template x basis (events found in universe; legs/volumes from _groups.json) ==")
basis_of_template = defaultdict(Counter)
for r in rows:
    basis_of_template[r["template"]][r["basis"]] += 1
for t, a in sorted(agg.items(), key=lambda kv: -kv[1]["volume"]):
    print(f"{t:24s} events={a['events']:4d} legs={a['legs']:5d} closed_legs={a['closed_legs']:5d} "
          f"vol=${a['volume']:,.0f}  bases={dict(basis_of_template[t])}")
    print("      e.g.", a["titles"][:3])

# ---- partition ladders (mutually exclusive buckets): settlement brackets
print("\n== CL settlement bracket ladders (partition type) ==")
for r in rows:
    if r["template"] == "CL_settle_bracket":
        e = [x for x in oil_events if x.get("id") == r["id"]][0]
        print(f"  event {r['id']} '{r['title']}' legs={r['legs']} vol=${r['volume']:,.0f} end={r['end']}")
        for m in e["markets"]:
            print(f"     {m.get('question')}  outcomePrices={m.get('outcomePrices')} "
                  f"closed={m.get('closed')} vol={float(m.get('volume') or 0):,.0f}")

# ---- open legs: spread distribution (the headline 0.001 comes from settled books)
print("\n== spread: open legs vs all legs ==")
for fam in ("oil_price_level", "gas_price_level"):
    legs = G[fam]
    op = [g for g in legs if not g["closed"]]
    def sp(g):
        if g.get("bestBid") is None or g.get("bestAsk") is None:
            return None
        return round(g["bestAsk"] - g["bestBid"], 4)
    op_sp = sorted(x for x in map(sp, op) if x is not None)
    all_sp = sorted(x for x in map(sp, legs) if x is not None)
    cl_sp = sorted(x for x in map(sp, [g for g in legs if g["closed"]]) if x is not None)
    print(f"  {fam}: open legs={len(op)} with book={len(op_sp)} median={op_sp[len(op_sp)//2] if op_sp else None} "
          f"p90={op_sp[int(len(op_sp)*0.9)] if op_sp else None} max={op_sp[-1] if op_sp else None}")
    print(f"     open legs with spread>0.03: {sum(1 for x in op_sp if x > 0.03)}/{len(op_sp)}")
    print(f"     closed legs median spread (residual book) = {cl_sp[len(cl_sp)//2] if cl_sp else None}; "
          f"all legs median = {all_sp[len(all_sp)//2] if all_sp else None}")

# ---- open events of the family, for the live-scenario picture
print("\n== open oil events (closed=False) ==")
op_ev = [r for r in rows if r["closed_event"] is False]
for r in sorted(op_ev, key=lambda r: -r["volume"])[:20]:
    print(f"  {r['template']:24s} {r['title'][:60]:62s} legs={r['legs']:3d} vol=${r['volume']:,.0f} end={r['end']}")

dest = REPO / "research/raw/oil_event_census.json"
dest.write_text(json.dumps({"events": rows, "templates": {k: dict(v) for k, v in agg.items()}},
                           ensure_ascii=False, indent=1), encoding="utf-8")
print("\nwritten", dest)
