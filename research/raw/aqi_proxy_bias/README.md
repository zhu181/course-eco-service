# AQI proxy bias (path G)

**Answers one question:** how much does the regional-maximum daily PM2.5 AQI
(the contract's settlement quantity, used by path G as the exposure proxy)
overstate a station-weighted mean concentration, and what would the path-G
gross value become if exposure were population-weighted instead?

**Must not be used as:** a new gross value, a service-flow present value, or a
replacement settlement quantity. Both weightings here are stand-ins — the
repository has no population raster and no station-level exposure weights, and
the whole estimate rests on one smoke event (four cities, 15 city-days). The
numbers are a **bias band** attached to the published gross value, not a
corrected price. Path G's failure verdict (incoherent nested prices, no
baseline, no pre-event reading) is unchanged; see
`research/ecosystem-service-contract-paths.md` §29.

Reproduce (standard library only, no network):

```bash
uv run python research/raw/aqi_proxy_bias/replay.py
```

It reads the registered AirNow snapshot `data/raw/20261202T110108Z_airnow/`
and the settled exposure days and gross values from
`research/raw/aqi_gross_value/summary.json`, and rewrites `summary.json` here
byte-identically on every run.
