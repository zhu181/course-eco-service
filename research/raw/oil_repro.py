"""Per-strike reproducibility check: does a free public series (FRED DCOILWTICO daily spot,
EIA RWTC monthly spot) reproduce the settled Yes/No of each oil ladder leg?

Rule per leg:
  HIGH strike K, market window = [creation of that leg's wave, event end date]
    resolved Yes  <=>  max(FRED, window) >= K
    resolved No   <=>  max(FRED, window) <  K
  LOW  strike K
    resolved Yes  <=>  min(FRED, window) <= K
    resolved No   <=>  min(FRED, window) >  K

Outputs: per-event agreement counts and the list of discrepant strikes with the residual.
"""
import gzip, json, re, csv
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
U = json.loads(gzip.open(REPO / "research/_universe.json.gz", "rt", encoding="utf-8").read())

fred = {}
with open(REPO / "research/raw/fred_dcoilwtico_daily.csv", encoding="utf-8") as f:
    for row in csv.DictReader(f):
        k = list(row.keys())
        d, v = row[k[0]].strip(), row[k[1]].strip()
        if v not in (".", "", "NA"):
            fred[d] = float(v)

MONTH = {m: i + 1 for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July", "August",
     "September", "October", "November", "December"])}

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

KINDS = [
    ("WTI_month_touch", re.compile(r"^What will WTI Crude Oil \(WTI\) hit in ([A-Z][a-z]+) (\d{4})\?$")),
    ("CL_month_end_touch", re.compile(r"^Will Crude Oil \(CL\) hit__ by end of ([A-Z][a-z]+)\?$")),
]

rows = []
for ev in U:
    title = ev.get("title", "")
    for kind, pat in KINDS:
        mm = pat.match(title)
        if not mm:
            continue
        mon = mm.group(1)
        yr = mm.group(2) if mm.lastindex and mm.lastindex >= 2 else "2026"
        ym = "%s-%02d" % (yr, MONTH[mon])
        end = (ev.get("endDate") or "")[:10]
        legs = []
        for m in ev.get("markets", []):
            q = m.get("question", "")
            if "hit (HIGH)" not in q and "hit (LOW)" not in q:
                continue
            ks = re.search(r"\$(\d+)", q)
            if not ks:
                continue
            legs.append(dict(dirn="HIGH" if "hit (HIGH)" in q else "LOW",
                             K=float(ks.group(1)),
                             start=(m.get("startDate") or "")[:10],
                             yes=yes_of(m), vol=float(m.get("volume") or 0),
                             q=q))
        rows.append((kind, ym, title, end, legs))

print("=== per-leg reproducibility vs FRED DCOILWTICO (daily Cushing WTI spot) ===")
tot = ok = bad = skip = 0
detail = []
for kind, ym, title, end, legs in sorted(rows, key=lambda r: (r[0], r[1])):
    e_ok = e_bad = 0
    disc = []
    for L in legs:
        if L["yes"] is None:
            skip += 1
            continue
        win = [v for d, v in fred.items() if L["start"] <= d <= end]
        if not win:
            skip += 1
            continue
        tot += 1
        if L["dirn"] == "HIGH":
            okhit = max(win) >= L["K"]
            resid = max(win) - L["K"]
        else:
            okhit = min(win) <= L["K"]
            resid = min(win) - L["K"]
        if okhit == L["yes"]:
            e_ok += 1; ok += 1
        else:
            e_bad += 1; bad += 1
            disc.append((L["dirn"], L["K"], L["yes"], round(resid, 2), L["start"], L["vol"]))
    print(f"\n{kind} {ym}  {title!r}  end={end}  legs={len(legs)}")
    print(f"   FRED-reproducible: {e_ok}   discrepant: {e_bad}")
    for d in disc:
        print(f"      discrepant dir={d[0]} K={d[1]} resolved={'Yes' if d[2] else 'No'} "
              f"FRED_extreme-K={d[3]:+} window_start={d[4]} leg_vol=${d[5]:,.0f}")
    detail.append((kind, ym, e_ok, e_bad, len(legs)))

print(f"\nTOTAL legs checked={tot}  reproduced={ok}  discrepant={bad}  skipped={skip}  "
      f"agreement={ok/tot*100:.1f}%" if tot else "no data")
json.dump({"total": tot, "reproduced": ok, "discrepant": bad, "skipped": skip,
           "per_event": [{"kind": k, "ym": y, "ok": o, "bad": b, "legs": n}
                         for k, y, o, b, n in detail]},
          open(REPO / "research/raw/oil_reproducibility.json", "w", encoding="utf-8"),
          indent=1)
