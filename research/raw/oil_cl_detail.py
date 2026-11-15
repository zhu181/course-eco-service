import gzip, json, re
U = json.loads(gzip.open("research/_universe.json.gz", "rt", encoding="utf-8").read())
for title in ["Will Crude Oil (CL) hit__ by end of June?", "Will Crude Oil (CL) hit__ by end of March?"]:
    e = [x for x in U if x.get("title") == title][0]
    print("=== ", title, " markets:", len(e["markets"]))
    for m in sorted(e["markets"], key=lambda m: m.get("startDate") or ""):
        q = m.get("question", "")
        op = m.get("outcomePrices")
        if isinstance(op, str):
            op = json.loads(op)
        print(f"   {(m.get('startDate') or '')[:10]} {str(op):16s} vol={float(m.get('volume') or 0):>12,.0f}  {q}")
