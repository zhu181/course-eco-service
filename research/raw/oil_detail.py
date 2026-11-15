"""Deeper census numbers for research/energy-price-leg-admission.md.

Reads research/_groups.json (fetched 2026-11-12) and research/raw/oil_census.json.
Prints: open-leg spread stats, year/month coverage, strike grids, settled
hit-structure per monthly event (implied monthly-max bracket).
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
G = json.loads((REPO / "research/_groups.json").read_text(encoding="utf-8"))
legs = G["oil_price_level"]


def strike(slug: str):
    m = re.search(r"hit-high-(\d+(?:\.\d+)?)-in-", slug)
    if m:
        return float(m.group(1))
    m = re.search(r"above-(\d+(?:\.\d+)?)-on-", slug)
    if m:
        return float(m.group(1))
    m = re.search(r"hit-high-(\d+(?:\.\d+)?)-by-", slug)
    if m:
        return float(m.group(1))
    return None


print("== volume / open split ==")
vol = sum(g.get("volume") or 0 for g in legs)
openv = sum(g.get("volume") or 0 for g in legs if not g["closed"])
print(f"legs={len(legs)} events=368 (first-phase) volume={vol:,.0f} open_legs={sum(1 for g in legs if not g['closed'])} open_vol={openv:,.0f}")

print("\n== open-leg spread ==")
sp = sorted(round(g["bestAsk"] - g["bestBid"], 4) for g in legs if not g["closed"] and g.get("bestBid") is not None)
print("open legs with book:", len(sp), "median", sp[len(sp) // 2], "max", sp[-1], "min", sp[0])
spall = sorted(round(g["bestAsk"] - g["bestBid"], 4) for g in legs if g.get("bestBid") is not None and g.get("bestAsk") is not None)
print("all legs median spread", spall[len(spall) // 2])

print("\n== year coverage (end date year) ==")
print(Counter(g["end"][:4] for g in legs))
print("distinct end months:", len({g["end"][:7] for g in legs}))
yrs = defaultdict(set)
for g in legs:
    yrs[g["end"][:4]].add(g["end"][:7])
for y in sorted(yrs):
    print(" ", y, len(yrs[y]), "end months:", sorted(yrs[y]))

print("\n== market start range ==")
starts = sorted(g["start"][:10] for g in legs if g.get("start"))
print("earliest start", starts[0], "latest start", starts[-1])

print("\n== resolutionSource census (all legs) ==")
for s, n in Counter((g.get("res") or "(empty)") for g in legs).most_common():
    print(f"  {n:5d}  {s}")

print("\n== monthly 'hit in <Month> <Year>' events: settled hit structure ==")
mon = defaultdict(list)
for g in legs:
    m = re.match(r"What will WTI Crude Oil \(WTI\) hit in ([A-Z][a-z]+ \d{4})\?$", g["title"])
    if m:
        mon[(m.group(1), g["end"][:10])].append(g)
for key, gs in sorted(mon.items()):
    ss = []
    for g in gs:
        k = strike(g["slug"])
        if k is None:
            continue
        ss.append((k, g["bestBid"], g["bestAsk"], g["closed"], g.get("res")))
    ss.sort()
    hits = [k for k, b, a, c, r in ss if b is not None and b > 0.5]
    miss = [k for k, b, a, c, r in ss if b is not None and b <= 0.5]
    print(f"{key[0]} (settle {key[1]}): legs={len(ss)} grid {ss[0][0]}-{ss[-1][0]} "
          f"step={round(ss[1][0]-ss[0][0],2) if len(ss)>1 else None}")
    print(f"   settled-hit strikes: {hits}")
    print(f"   not-hit strikes: {miss[:6]}{'...' if len(miss)>6 else ''} (n={len(miss)})")
    print(f"   implied max bracket: [{max(hits) if hits else None}, {min([k for k in miss], default=None)})"
          if hits and miss else "   (not resolvable)")

print("\n== 'closes above ___ on <date>' template ==")
dc = defaultdict(list)
for g in legs:
    m = re.match(r"WTI Crude Oil \(WTI\) closes above ___ on (.+)\?$", g["title"])
    if m:
        dc[m.group(1)].append(g)
for d, gs in sorted(dc.items(), key=lambda kv: kv[0])[:4]:
    ss = sorted((strike(g["slug"]) or -1, g["bestBid"], g["closed"]) for g in gs)
    print(" ", d, "legs", len(ss), "strikes", [s[0] for s in ss], "bids", [s[1] for s in ss])
print("  distinct dates:", len(dc), "date range:", min(dc), max(dc))

print("\n== CL touch template ('by end of <Month>') ==")
cl = defaultdict(list)
for g in legs:
    m = re.match(r"Will Crude Oil \(CL\) hit__? ?by end of ([A-Z][a-z]+)\?$", g["title"])
    if m:
        cl[m.group(1)].append(g)
for k, gs in sorted(cl.items()):
    ss = sorted((strike(g["slug"]) or -1, g["bestBid"], g["closed"], g.get("res")) for g in gs)
    print(" ", k, "legs", len(ss), "strikes", [s[0] for s in ss])
    print("    bids", [s[1] for s in ss], "sources", sorted({s[3] for s in ss}))
