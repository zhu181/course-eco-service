"""Audit cross-check v2: wave-aware implied brackets from settled Polymarket oil ladders
vs FRED DCOILWTICO (Cushing WTI spot, daily) and EIA monthly spot.

Inputs (cached):
  research/_universe.json.gz  (Gamma events, cached 2026-11-12; markets[].outcomePrices is a JSON *string*)
  research/raw/fred_dcoilwtico_daily.csv (fetched 2026-11-14)
  research/raw/eia_rwtc_monthly.html, research/raw/eia_rbrte_monthly.html (fetched 2026-11-14)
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

def mstats(ym, lo_d=None):
    vals = {d: v for d, v in fred.items() if d.startswith(ym)}
    if lo_d:
        lo_d = lo_d[:10]
        hi = ym + "-31"
        vals = {d: v for d, v in fred.items() if lo_d <= d <= hi}
    if not vals:
        return None
    last = max(vals)
    return dict(n=len(vals), max=max(vals.values()), min=min(vals.values()),
                last=vals[last], last_date=last, first=min(vals))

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
    ("CL_settle_bracket", re.compile(r"^What will Crude Oil \(CL\) settle at in ([A-Z][a-z]+)\?$")),
]

out = []
for ev in U:
    title = ev.get("title", "")
    for kind, pat in KINDS:
        mm = pat.match(title)
        if not mm:
            continue
        mon = mm.group(1)
        yr = mm.group(2) if mm.lastindex and mm.lastindex >= 2 else "2026"
        ym = "%s-%02d" % (yr, MONTH[mon])
        M = ev.get("markets", [])
        waves = sorted({m.get("startDate", "") for m in M})
        highs, lows, buckets = {}, {}, []
        for m in M:
            q = m.get("question", "")
            y = yes_of(m)
            sd = (m.get("startDate") or "")[:10]
            if "hit (HIGH)" in q:
                k = float(re.search(r"\$(\d+)", q).group(1))
                highs.setdefault(k, []).append((sd, y, m.get("volume") or 0))
            elif "hit (LOW)" in q:
                k = float(re.search(r"\$(\d+)", q).group(1))
                lows.setdefault(k, []).append((sd, y, m.get("volume") or 0))
            else:
                buckets.append((q, y, float(m.get("volume") or 0)))
        def agg(dd):
            # union semantics: a strike was touched if ANY wave resolved Yes (Yes dominates);
            # waves are re-lists of the same question with later start dates
            yes, no, unk, conflict = [], [], [], []
            for k, waves in dd.items():
                ys = [y for _, y, _ in waves]
                if any(y is True for y in ys):
                    yes.append(k)
                    if any(y is False for y in ys):
                        conflict.append(k)
                elif any(y is False for y in ys):
                    no.append(k)
                else:
                    unk.append(k)
            return sorted(yes), sorted(no), sorted(unk), sorted(conflict)
        h_hits, h_miss, h_unk, h_conf = agg(highs)
        l_hits, l_miss, l_unk, l_conf = agg(lows)
        max_br = (max(h_hits), min(h_miss)) if h_hits and h_miss else None
        min_br = (max(l_miss), max(l_hits)) if l_hits and l_miss else None
        if h_conf:
            max_br = (max(h_hits), min([k for k in h_miss if k not in h_conf]) or None)
        if l_conf:
            min_br = (max([k for k in l_miss if k not in l_conf]) or None, max(l_hits))
        out.append(dict(kind=kind, ym=ym, title=title, legs=len(M), waves=len(waves),
                        vol=ev.get("volume"), closed=ev.get("closed"),
                        h_hits=h_hits, h_miss=h_miss, h_unk=h_unk, h_conf=h_conf,
                        l_hits=l_hits, l_miss=l_miss, l_unk=l_unk, l_conf=l_conf,
                        max_br=max_br, min_br=min_br, buckets=buckets,
                        wave_dates=waves,
                        window_start=min([w for w in waves if w]) if any(waves) else None))

print("=== A. monthly touch ladders: implied brackets (any wave) vs FRED spot ===")
for r in sorted(out, key=lambda x: (x["kind"], x["ym"])):
    st = mstats(r["ym"], r.get("window_start"))
    print(f"\n{r['kind']} {r['ym']}  title={r['title']!r}")
    print(f"   legs={r['legs']} waves={r['waves']} vol=${r['vol']:,.0f} closed={r['closed']} window_start={r.get('window_start')}")
    print(f"   HIGH strikes Yes={r['h_hits']} No={r['h_miss']} unknown={r['h_unk']}")
    print(f"   LOW  strikes Yes={r['l_hits']} No={r['l_miss']} unknown={r['l_unk']}")
    print(f"   implied max bracket = {r['max_br']}   implied min bracket = {r['min_br']}")
    if st:
        print(f"   FRED DCOILWTICO {r['ym']}: n={st['n']} max={st['max']} min={st['min']} last={st['last']} ({st['last_date']})")
        chk = []
        if r["max_br"]:
            lo, hi = r["max_br"]
            chk.append(f"max_in[{lo},{hi}): " + ("OK" if (st["max"] >= lo and st["max"] < hi) else "MISMATCH"))
        if r["min_br"]:
            lo, hi = r["min_br"]
            chk.append(f"min_in({lo},{hi}]: " + ("OK" if (st["min"] > lo and st["min"] <= hi) else "MISMATCH"))
        if chk:
            print("   check:", " | ".join(chk))

print("\n=== B. partition (settle bracket) ladders ===")
for r in out:
    if r["kind"] != "CL_settle_bracket":
        continue
    st = mstats(r["ym"])
    print(f"\n{r['ym']} title={r['title']!r} legs={r['legs']} vol=${r['vol']:,.0f} waves={r['waves']}")
    tot = 0.0
    for q, y, v in sorted(r["buckets"], key=lambda t: t[2], reverse=True):
        p = 1.0 if y else 0.0
        tot += p
        print(f"   {'YES' if y else 'no '} p={p} vol=${v:,.0f}  {q}")
    print(f"   sum of settled leg prices = {tot}")
    if st:
        print(f"   FRED {r['ym']}: max={st['max']} min={st['min']} last={st['last']} ({st['last_date']})")
