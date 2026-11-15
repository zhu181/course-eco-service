"""Census of the `oil_price_level` family from the committed first-phase snapshot.

Inputs (all fetched 2026-11-12, see research/market-strength-ranking.md §1/§9):
  research/_groups.json   market-level records per family (clobTokenIds, volume,
                           bid/ask, start/end, resolutionSource)
  research/_table.json    per-family aggregates

Output: research/raw/oil_census.json  (sanitised aggregate numbers, no token ids)
Run:  python research/raw/oil_census.py
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
GROUPS = json.loads((REPO / "research/_groups.json").read_text(encoding="utf-8"))
TABLE = json.loads((REPO / "research/_table.json").read_text(encoding="utf-8"))

TEMPLATES = [
    ("monthly_hit", re.compile(r"hit in [A-Z][a-z]+ \d{4}\?$")),
    ("monthly_end_touch", re.compile(r"hit__? ?by end of [A-Z][a-z]+\?$")),
    ("weekly_hit", re.compile(r"hit Week of ")),
    ("daily_close_above", re.compile(r"closes above ___ on ")),
    ("other", re.compile(r".")),
]


def template_of(title: str) -> str:
    for name, pattern in TEMPLATES:
        if pattern.search(title):
            return name
    return "other"


def strike_of(slug: str) -> float | None:
    m = re.search(r"-(?:high-)?(\d+(?:\.\d+)?)-in-|above-(\d+(?:\.\d+)?)-on|hit-high-(\d+(?:\.\d+)?)", slug)
    if not m:
        m = re.search(r"(\d{2,3})(?:-|$)", slug)
        if not m:
            return None
        return float(m.group(1))
    for g in m.groups():
        if g:
            return float(g)
    return None


def build(family: str) -> dict:
    legs = GROUPS[family]
    out: dict = {"family": family, "legs": len(legs)}
    out["table"] = TABLE[family]

    tmpl = Counter(template_of(g["title"]) for g in legs)
    out["by_template"] = dict(tmpl)

    # per-template open/closed, volume, median spread
    per_t: dict[str, list] = defaultdict(list)
    for g in legs:
        per_t[template_of(g["title"])].append(g)
    tstats = {}
    for name, gs in per_t.items():
        spreads = [
            round(g["bestAsk"] - g["bestBid"], 4)
            for g in gs
            if g.get("bestBid") is not None and g.get("bestAsk") is not None
        ]
        spreads.sort()
        tstats[name] = {
            "legs": len(gs),
            "open": sum(1 for g in gs if not g["closed"]),
            "closed": sum(1 for g in gs if g["closed"]),
            "volume": round(sum(g.get("volume") or 0 for g in gs), 2),
            "median_spread": spreads[len(spreads) // 2] if spreads else None,
            "distinct_titles": len({g["title"] for g in gs}),
            "sources": dict(Counter((g.get("res") or "(empty)") for g in gs)),
        }
    out["template_stats"] = tstats

    # monthly ("hit in <Month> <Year>") events: group by title+end date
    mon: dict[tuple, list] = defaultdict(list)
    for g in legs:
        if template_of(g["title"]) == "monthly_hit":
            mon[(g["title"], g["end"][:10])].append(g)
    months = []
    for key, gs in sorted(mon.items()):
        strikes = sorted(s for s in (strike_of(g["slug"]) for g in gs) if s is not None)
        bids = [g["bestBid"] for g in gs if g.get("bestBid") is not None]
        asks = [g["bestAsk"] for g in gs if g.get("bestAsk") is not None]
        months.append({
            "title": key[0],
            "end": key[1],
            "legs": len(gs),
            "closed": sum(1 for g in gs if g["closed"]),
            "volume": round(sum(g.get("volume") or 0 for g in gs), 2),
            "strikes": strikes,
            "strike_min": strikes[0] if strikes else None,
            "strike_max": strikes[-1] if strikes else None,
            "sum_bid": round(sum(bids), 4),
            "sum_ask": round(sum(asks), 4),
            "sources": sorted({(g.get("res") or "(empty)") for g in gs}),
        })
    out["monthly_events"] = months
    out["n_monthly_events"] = len(months)
    out["distinct_month_labels"] = sorted({m["title"].replace("What will WTI Crude Oil (WTI) hit in ", "") for m in months})
    return out


def main() -> None:
    res = {fam: build(fam) for fam in ("oil_price_level", "gas_price_level", "oil_geo")}
    dest = REPO / "research/raw/oil_census.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("written", dest)


if __name__ == "__main__":
    main()
