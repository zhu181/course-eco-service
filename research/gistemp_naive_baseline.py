"""Self-contained fallback reference arm for ticket 05 (arm C).

Computes, from NASA GISTEMP v4 only (free, no auth):
  * the 1991-2020 -> 1951-1980 baseline offsets (annual and per calendar month);
  * scores of three naive reference forecasts against realised GISTEMP months:
      A seasonal climatology (1951-1980 mean of the calendar month)
      B persistence (previous month's realised value)
      C climatology + persistence drift (identical to B on the GISTEMP baseline)

Source : https://data.giss.nasa.gov/gistemp/tabledata_v4/GLB.Ts+dSST.csv
         (file header states base period 1951-1980)
Run    : python research/gistemp_naive_baseline.py
Output : research/gistemp_naive_baseline.json
"""
import csv, json, math, os, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
URL = "https://data.giss.nasa.gov/gistemp/tabledata_v4/GLB.Ts+dSST.csv"
CSV = os.path.join(HERE, "gistemp_GLBTs+dSST.csv")
OUT = os.path.join(HERE, "gistemp_naive_baseline.json")

if not os.path.exists(CSV):
    urllib.request.urlretrieve(URL, CSV)

rows = list(csv.reader(open(CSV, newline="", encoding="utf-8")))
data = {}
for r in rows[1:]:
    if not r or not r[0].strip().isdigit():
        continue
    vals = []
    for v in r[1:13]:
        try:
            vals.append(float(v))
        except ValueError:
            vals.append(None)
    data[int(r[0].strip())] = vals

MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def clim(lo, hi):
    out = []
    for m in range(12):
        xs = [data[y][m] for y in range(lo, hi + 1) if data[y][m] is not None]
        out.append(sum(xs) / len(xs))
    return out


clim51 = clim(1951, 1980)
clim91 = clim(1991, 2020)


def prev(m, y):
    if m == 0:
        return data.get(y - 1, [None] * 12)[11]
    return data[y][m - 1]


def score(pred, obs):
    e = [p - o for p, o in zip(pred, obs)]
    return (sum(abs(x) for x in e) / len(e),
            math.sqrt(sum(x * x for x in e) / len(e)),
            sum(e) / len(e))


def run(lo, hi):
    obs, pa, pb, pc = [], [], [], []
    for y in range(lo, hi + 1):
        for m in range(12):
            o = data[y][m]
            if o is None:
                continue
            obs.append(o)
            pa.append(clim51[m])
            p = prev(m, y)
            pb.append(p if p is not None else clim51[m])
            pc.append(clim51[m] + ((p - clim51[m]) if p is not None else 0.0))
    res = {}
    for name, pred in (("seasonal_climatology_1951-1980", pa),
                       ("persistence_prev_month", pb),
                       ("climatology_plus_persistence_drift", pc)):
        mae, rmse, bias = score(pred, obs)
        res[name] = dict(n=len(obs), MAE=round(mae, 4), RMSE=round(rmse, 4), bias=round(bias, 4))
    return res


a51 = sum(sum(data[y]) for y in range(1951, 1981)) / (30 * 12)
a91 = sum(sum(data[y]) for y in range(1991, 2021)) / (30 * 12)

out = {
    "source": URL,
    "years_present": [min(data), max(data)],
    "offset_monthly_1991_2020_minus_1951_1980": {MON[m]: round(clim91[m] - clim51[m], 4) for m in range(12)},
    "climatology_1951_1980": {MON[m]: round(clim51[m], 4) for m in range(12)},
    "climatology_1991_2020": {MON[m]: round(clim91[m], 4) for m in range(12)},
    "annual_mean_1951_1980": round(a51, 4),
    "annual_mean_1991_2020": round(a91, 4),
    "offset_annual": round(a91 - a51, 4),
    "scores": {"1991-2025": run(1991, 2025), "1971-1990": run(1971, 1990)},
}
json.dump(out, open(OUT, "w"), indent=1)

for k, v in out["offset_monthly_1991_2020_minus_1951_1980"].items():
    print(f"{k}  {v:+.4f}")
print("annual offset", out["offset_annual"])
for per, sc in out["scores"].items():
    print("--", per)
    for k, v in sc.items():
        print(f"   {k:38s} n={v['n']:4d} MAE={v['MAE']:.4f} RMSE={v['RMSE']:.4f} bias={v['bias']:+.4f}")
print("written:", OUT)
