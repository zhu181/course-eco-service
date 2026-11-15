import json
import pathlib

d = json.loads(pathlib.Path("research/raw/oil_settled_recheck.json").read_text(encoding="utf-8"))
for r in d["rows"]:
    ref = r.get("reference") or {}
    print(
        f"{r.get('month_key')} | {r.get('template'):22s} | legs={r.get('legs')} | "
        f"winner={r.get('winner')} | bounds={r.get('bracket_bounds')} | "
        f"fred_last={ref.get('fred_month_last')} avg={ref.get('fred_month_avg')} "
        f"max={ref.get('fred_month_max')} min={ref.get('fred_month_min')} n={ref.get('fred_n_days')} | "
        f"check={r.get('check')} | {r.get('note','')}"
    )
print("summary:", {k: v for k, v in d.items() if k != "rows"})
