import json

from course_eco_service.pipeline.oil_reference import fetch_cl_monthly
from course_eco_service.pipeline import scenario_map as sm

series = fetch_cl_monthly()
windows = [(1983, 1994), (1994, 2004), (2004, 2014), (2014, 2024)]
out = {}
for window in windows:
    subset = [(m, p) for m, p in series if window[0] <= int(m[:4]) <= window[1]]
    oil = sm.build_oil_scenarios(subset)
    entry = {"thresholds": oil["thresholds_usd_per_bbl"], "weights": oil["weights"]}
    for label, tiers in (("base", None), ("rev", sm.REVERSED_TIER_BY_SCENARIO)):
        for elasticity in (None, 0.03, 0.10, 0.58):
            rows = sm.scenario_price_map(oil, tier_by_scenario=tiers, elasticity=elasticity)
            key = f"{label}/e={elasticity}"
            entry[key] = sm.summarise(rows)["expected_pi_usd_per_tco2"]
    out[str(window)] = entry
print(json.dumps(out, indent=1))
