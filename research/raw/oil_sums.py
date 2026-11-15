"""Settled-state sums for monthly oil ladders.

- Partition ladders (CL settle bracket): sum of settled leg prices should be exactly 1.0
  (mutually exclusive buckets) -> cost wedge at settlement.
- Nested ladders (CL month-end touch / WTI monthly hit): sum of settled Yes prices is a COUNT
  of touched strikes, not a cost wedge; report both the count and the naive 'wedge'.
"""
import gzip, json, re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
U = json.loads(gzip.open(REPO / "research/_universe.json.gz", "rt", encoding="utf-8").read())

def op_list(m):
    op = m.get("outcomePrices")
    if isinstance(op, str):
        try:
            op = json.loads(op)
        except Exception:
            return []
    return op or []

def yes_of(m):
    op = op_list(m)
    if not op:
        return None
    try:
        return float(op[0]) > 0.999
    except (ValueError, TypeError):
        return None

PATS = [
    ("CL_settle_bracket", r"^What will Crude Oil \(CL\) settle at in ([A-Z][a-z]+)\?$"),
    ("CL_month_end_touch", r"^Will Crude Oil \(CL\) hit__ by end of ([A-Z][a-z]+)\?$"),
    ("WTI_month_touch", r"^What will WTI Crude Oil \(WTI\) hit in ([A-Z][a-z]+) (\d{4})\?$"),
]
res = []
for ev in U:
    t = ev.get("title", "")
    for kind, p in PATS:
        m = re.match(p, t)
        if not m:
            continue
        ys = [yes_of(x) for x in ev.get("markets", [])]
        n_yes = sum(1 for y in ys if y is True)
        n_no = sum(1 for y in ys if y is False)
        n_un = sum(1 for y in ys if y is None)
        res.append((kind, t, ev.get("endDate", "")[:10], len(ys), n_yes, n_no, n_un,
                    float(ev.get("volume") or 0), ev.get("negRisk"),
                    (ev.get("description") or "")[:120].replace("\n", " ")))
print(f"{'kind':18s} {'legs':>5s} {'Yes':>4s} {'No':>4s} {'unk':>4s} {'sumYes':>7s} {'negRisk':>8s} {'vol':>14s}  title")
for r in sorted(res):
    print(f"{r[0]:18s} {r[3]:5d} {r[4]:4d} {r[5]:4d} {r[6]:4d} {r[4]:7d} {str(r[8]):>8s} ${r[7]:13,.0f}  {r[1]}")
json.dump([{"kind": r[0], "title": r[1], "end": r[2], "legs": r[3], "n_yes": r[4],
            "n_no": r[5], "n_unknown": r[6], "volume": r[7], "negRisk": r[8],
            "desc_head": r[9]} for r in res],
          open(REPO / "research/raw/oil_settled_sums.json", "w", encoding="utf-8"),
          indent=1, ensure_ascii=False)
