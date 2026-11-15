import csv
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
monthly = defaultdict(list)
with (REPO / "research/raw/fred_dcoilwtico_daily.csv").open(encoding="utf-8", newline="") as handle:
    rows = list(csv.DictReader(handle))
print("rows", len(rows), "fields", rows[0].keys())
for row in rows:
    date = (row.get("observation_date") or row.get("DATE") or "")[:7]
    raw = row.get("DCOILWTICO") or ""
    if not date or not raw:
        continue
    try:
        monthly[date].append(float(raw))
    except ValueError:
        continue
print("months", len(monthly))
for key in sorted(monthly):
    if key.startswith("2026"):
        values = monthly[key]
        print(key, "n=", len(values), "avg=", round(sum(values) / len(values), 2), "max=", max(values), "min=", min(values), "last=", values[-1])
