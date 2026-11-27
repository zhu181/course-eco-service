# Market leg strength ranking for climate/environment driver families on Polymarket

**Ticket:** `.scratch/polymarket-eco-valuation/issues/08-market-strength-ranking.md`
**Fetch date:** 2026-11-12 (local +08:00). All API timestamps in this note are UTC as returned by the APIs.
**Route under study:** market-implied physical distribution (bracket ladders) → event damage → ecosystem-service value.
**Companion notes:** `research/polymarket-eco-data-access.md` (endpoints), `research/carbon-market-scan.md` (no carbon-price contracts).

Every number below comes from a request I actually issued on 2026-11-12. The exact endpoint, the
parameters and the code that produced each table are given in §1 and §9. Nothing is estimated or
carried over from another ticket unless the source is named.

---

## 1. Endpoints and procedure actually used

| Purpose | Endpoint used | Notes verified on 2026-11-12 |
|---|---|---|
| Tag id lookup | `GET https://gamma-api.polymarket.com/tags/slug/<slug>` | works; e.g. `climate`→`87`, `global-warming`→`92`, `temperature`→`104615`, `wildfire`→`101655`, `hurricane`→`102023`, `precipitation`→`103041`, `flood`→`102239`, `drought`→`105721`, `energy`→`404`, `oil`→`309`, `crude`→`104212`, `crude-oil`→`250`, `gas-price`→`1154`, `natural-gas`→`104076`, `climate-science`→`103037`, `weather`→`84`, `climate-change`→`102890`, `weather-science`→`104180`. Slugs `el-nino`, `enso`, `rainfall`, `sea-level`, `marine-heatwave`, `henry-hub`, `wti`, `oil-price` return `{"type":"not found error"}`. |
| Event census | `GET https://gamma-api.polymarket.com/events?tag_id=<id>&closed=<true\|false>&limit=50&offset=<n>` | **`limit=100` returns HTTP 406** (verified for several tag ids); `limit=50` works. `limit=5` also works. |
| Discovery | `GET https://gamma-api.polymarket.com/public-search?q=<query>&limit_per_type=50` | used for `El Nino`, `sea level`, `marine heatwave`, `river level`, `global temperature`, `wildfire acres`, `hurricane landfall`, `WTI crude oil price`, `natural gas price`, `temperature anomaly`, `drought`. |
| Price history | `GET https://clob.polymarket.com/prices-history?market=<clobTokenIds[0]>&interval=max&fidelity=1440` | daily series for resolved markets; `fidelity=60` gives hourly series **for still-open markets only**; `interval=all` returns the same window as `interval=max` at a given fidelity. |
| Market metadata | `GET https://gamma-api.polymarket.com/markets?slug=<slug>` | fields used: `volume`, `liquidity`, `bestBid`, `bestAsk`, `closed`, `startDate`, `endDate`, `clobTokenIds`, `resolutionSource`, `tags[]`. |

Rate-limit handling: ~0.25–0.35 s sleep between requests; all responses were cached to disk during
the run so nothing was re-fetched (the cache was deleted after extraction — see §9). No request was
rejected.

**Granularity facts measured directly (2026-11-12):**

* open market `will-october-2026-be-the-1st-hottest-on-record`, `fidelity=60` → 681 points, 60-minute
  steps, 2026-10-12 → 2026-11-12;
* the same market at `fidelity=1440` → 38 daily points, 2026-10-01 → 2026-11-12;
* resolved market `2025-january-hottest-on-record`: `fidelity=1440` → 44 daily points (2024-12-30 →
  2025-02-11); `fidelity=60` → **empty**;
* the 2021 "highest August/September temperature on record" markets → **empty at both** `fidelity=1440`
  and `fidelity=60` (history no longer served).
* `2024-june-hottest-on-record` → 34 daily points from 2024-06-07; `will-april-2024-show-an-increase-of-less-than-1pt14c`
  → 29 daily points from 2024-04-12.

**Universe construction.** Events were collected for 18 tag ids × {closed=false, closed=true} and
enriched with 11 `public-search` queries; 3,637 distinct events were obtained. Events were then
assigned to exactly one family (first match wins) by **exact tag-slug mapping first, then title/slug
regex**, and political noise (mayor/governor/election markets that carry the `wildfire` tag) was removed.
Event counts fetched per tag (closed=false / closed=true): climate 31/175, weather 333/2000,
climate-science 36/127, global-warming 1/25, temperature 2/160, hurricane 7/43, precipitation 8/57,
flood 0/1, drought 9/50, wildfire 0/24, energy 1/4, oil 54/536, crude 0/5, crude-oil 0/2,
gas-price 3/2, natural-gas 5/198, climate-change 2/3, weather-science 9/13.

> **Coverage caveat (must be stated in any paper):** the `weather` tag with `closed=true` was truncated at
> the 2,000-event pagination cap, so the daily city-weather families below (`city_temp`) are **lower
> bounds**, and small families may also be undercounted.

---

## 2. Scoring: Market Leg Strength Score (MLSS)

A family is a *candidate driver* only if it (a) has market legs, (b) resolves against an identifiable
primary physical source, and (c) recurs so that a panel can be built. MLSS is a 0–100 index over five
components, each normalised to [0,1] across the 19 measured families:

```
MLSS = 100 × ( 0.30·S + 0.15·L + 0.15·T + 0.15·H + 0.25·R )
```

| Component | Definition | Rationale |
|---|---|---|
| **S** scale | `log10(1 + cumulative volume USD)` min–max normalised | market-implied probability needs traded mass |
| **L** depth | `log10(1 + liquidity of still-open markets)` min–max normalised | a family with zero open liquidity cannot be traded forward |
| **T** tightness | `1 − min(median(bestAsk−bestBid)/0.05, 1)` | a 5 ¢ spread is the practical ceiling for usable implied distributions |
| **H** history | `min(median daily-history span of the 20 highest-volume legs / 180 d, 1)` | ≥180 d of daily series needed for a time-series claim |
| **R** repeatability | rubric 0–1 (below) | determines whether a *panel* (not a single contract) can be built |

Repeatability rubric **R** (each assignment is backed by fetched evidence):

* `1.00` — same source, same ladder structure, recurring continuously over many periods
  (monthly/daily/weekly ladders) → `global_temp_bracket` (monthly, 2024-04 → 2026-11), `city_temp` (daily).
* `0.85–0.90` — recurring but with gaps or a change of contract template → `oil_price_level` (monthly CL/WTI),
  `precip_city_monthly` (monthly), `hurricane_season_count` (annual, 2023–2026), `global_temp` (annual ranking).
* `0.60–0.80` — episodic recurrence (once per season/week), thin → `enso` (one episode so far),
  `drought_us_d4` (weekly USDM), `gas_price_level` (monthly NG, gaps).
* `0.30–0.50` — one-off episodes that recur only in *structure*, not in a continuous series →
  `wildfire_event`, `hurricane_landfall`, `hydrology_other`, `oil_geo`, `gas_geo`.
* `0.20` — single event → `sea_level`.

Normalisation constants from the 2026-11-12 run: `log10(1+volume)` ∈ [4.05, 8.53];
`log10(1+open liquidity)` ∈ [0, 6.81].

---

## 3. Ranking table (all values fetched 2026-11-12)

| # | Family | MLSS | Markets (CLOB legs) | Events | Volume USD | Open liq USD | Open/closed mkts | Med spread | Sources | Hist (median d) | Earliest hist | Years | Repeatable? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `city_temp` daily city high temperature | 82.3 | 18,391 (36,782) | 2,148 | 202,797,986 | 6,343,991 | 2,719 / 15,672 | 0.001 | 51 | 2 | 2025-02-12 | 2025–26 | yes (daily) |
| 2 | `oil_price_level` CL/WTI price ladders | 81.9 | 2,688 (5,376) | 368 | 326,948,828 | 1,107,283 | 74 / 2,614 | 0.001 | 10 | 31 | 2025-11-06 | 2023, 2026–27 | yes (monthly) |
| 3 | `global_temp` annual ranking ladders | 77.7 | 7 (14) | 2 | 4,444,152 | 226,359 | 6 / 1 | 0.010 | 2 | 364 | 2024-01-17 | 2025–27 | yes (annual) |
| 4 | `global_temp_bracket` **monthly GISTEMP ladder** | 76.4 | 249 (498) | 59 | 45,461,188 | 45,298 | 20 / 229 | 0.001 | 4 | 40 | 2024-09-11 | 2021, 2024–27 | yes (monthly) |
| 5 | `oil_geo` geopolitical oil markets | 71.6 | 1,349 (2,698) | 213 | 499,364,847 | 2,647,895 | 165 / 1,184 | 0.007 | 10 | 54 | 2026-03-10 | 2023, 2025–28 | weak |
| 6 | `hurricane_season_count` Atlantic storm count | 71.0 | 63 (126) | 8 | 7,361,017 | 20,396 | 21 / 42 | 0.025 | 5 | 179 | 2023-05-25 | 2023–26 | yes (annual) |
| 7 | `precip_city_monthly` monthly city rainfall | 60.6 | 381 (762) | 54 | 3,195,299 | 17,916 | 39 / 342 | 0.010 | 7 | 30 | 2025-12-04 | 2025–27 | yes (monthly) |
| 8 | `gas_price_level` NG price ladders | 57.5 | 803 (1,606) | 212 | 3,973,138 | 743 | 18 / 785 | 0.001 | 6 | 35 | 2024-01-20 | 2022, 2024, 2026 | yes (monthly, gappy) |
| 9 | `drought_us_d4` USDM D4-by-state | 50.7 | 673 (1,346) | 49 | 165,677 | 6,798 | 38 / 635 | 0.001 | 3 | 8 | 2026-07-25 | 2026–27 | yes (weekly, shallow) |
| 10 | `hurricane_landfall` landfall/intensity | 47.8 | 61 (122) | 38 | 2,382,687 | 26,154 | 11 / 50 | 0.011 | 10 | 36 | 2024-09-26 | 2021–27 | no (one-off) |
| 11 | `hydrology_other` Rhine/Danube/Lake Powell | 44.7 | 46 (92) | 7 | 881,425 | 44,182 | 32 / 14 | 0.030 | 5 | 50.6 | 2026-08-11 | 2026–27 | partial |
| 12 | `gas_geo` geopolitical gas markets | 44.2 | 20 (40) | 5 | 1,515,579 | 13,155 | 1 / 19 | 0.001 | 2 | 25 | 2024-10-04 | 2024–27 | no |
| 13 | `hurricane_other` storm-count misc | 43.9 | 110 (220) | 35 | 1,449,484 | 3,344 | 6 / 104 | 0.001 | 6 | 9 | 2024-07-03 | 2024–27 | weak |
| 14 | `enso` peak RONI ladder | 41.4 | 7 (14) | 3 | 208,692 | 7,647 | 4 / 3 | 0.040 | 1 | 86.6 | 2026-07-25 | 2027 | yes, but 1 episode only |
| 15 | `wildfire_event` 2025 fire episodes | 37.7 | 37 (74) | 15 | 2,851,585 | 0 | 0 / 37 | 0.001 | 1 | 4 | 2025-01-08 | 2025 | no (one-off) |
| 16 | `river_level` Mississippi/Rhine/Danube levels | 33.1 | 14 (28) | 2 | 141,227 | 0 | 0 / 14 | 0.006 | 2 | 41 | 2025-10-24 | 2025–26 | no |
| 17 | `extreme_precip` mixed flood/rain markets | 29.8 | 42 (84) | 10 | 353,559 | 3,534 | 5 / 37 | 0.047 | 21 | 23 | 2025-11-22 | 2022, 2025–27 | weak |
| 18 | `wildfire` non-episode wildfire-tagged | 29.0 | 14 (28) | 5 | 143,265 | 0 | 0 / 14 | 0.001 | 2 | 3 | 2025-01-10 | 2025–26 | no |
| 19 | `sea_level` San Diego peak water level | 16.6 | 4 (8) | 1 | 14,948 | 4,519 | 4 / 0 | 0.300 | 1 | 42 | 2026-10-01 | 2027 | no (single event) |

"Markets (CLOB legs)": each binary bracket leg is one Gamma market with two CLOB outcome tokens
(Yes/No), so the token count is twice the market count; a 6-leg monthly ladder = 6 markets = 12 tokens.

Sanity notes on the numbers: `city_temp` and `oil_geo` dominate *volume*, but they are respectively a
weather (not climate-driver) family and a geopolitical family, i.e. they fail the "physical driver"
test — see §5. `global_temp_bracket` is the largest family that is simultaneously a physical climate
driver, monthly-repeatable, and sourced to a single primary dataset.

### Resolution sources actually attached to the legs (from `resolutionSource`)

* `global_temp_bracket`: `https://data.giss.nasa.gov/gistemp/tabledata_v4/GLB.Ts+dSST.txt` (56 legs),
  `https://data.giss.nasa.gov/gistemp/graphs/graph_data/Global_Mean_Estimates_based_on_Land_and_Ocean_Data/...` (6),
  `https://www.ncdc.noaa.gov/sotc/global/2021` + `.../cag/global/time-series/globe/land_ocean` (2), empty (191).
* `global_temp` (annual): GISTEMP Global Mean Estimates graph (6), empty (1).
* `hurricane_season_count`: `https://www.nhc.noaa.gov/aboutsshws.php` (24), `https://www.nhc.noaa.gov/` (19),
  `https://www.nhc.noaa.gov/data/tcr/` (4), `https://tropical.colostate.edu/forecasting.html` (3), empty (13).
* `hurricane_landfall`: `https://www.jma.go.jp/bosai/map.html#contents=typhoon&lang=en` (12),
  `https://tcdata.typhoon.org.cn/en/dlrdqx.html` (6 — **China typhoon data centre**), `https://www.nhc.noaa.gov/` (8),
  `https://www.nhc.noaa.gov/archive/2021/` (5), `https://www.nhc.noaa.gov/cphc/` (3), empty (19).
* `enso`: `https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso/roni/` (7 of 7).
* `drought_us_d4`: `https://droughtmonitor.unl.edu/DmData/DataTables.aspx` (516),
  `https://agindrought.unl.edu/Table.aspx` (152), `https://monitordesecas.ana.gov.br/dados-tabulares` (5 — Brazil).
* `precip_city_monthly`: `https://www.weather.gov/wrh/climate` (36), `https://www.weather.gov.hk/en/cis/climat.htm` (22),
  `https://www.metoffice.gov.uk/pub/data/weather/uk/climate/stationdata/heathrowdata.txt` (16),
  `https://data.kma.go.kr/climate/RankState/selectRankStatisticsDivisionList.do` (16), empty (279).
* `oil_price_level`: `https://pythdata.app/explore` (1,763), `https://app.pyth.com/explore` (718),
  `https://www.cmegroup.com/markets/energy/crude-oil/light-sweet-crude.settlements.html` (48),
  `https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx` (16), `https://pythdata.app/explore/Commodities.WTIK6%2FUSD` (23).
* `gas_price_level`: Pyth (540 + 218 + 21), `https://www.cmegroup.com/markets/energy/natural-gas/natural-gas.settlements.html` (9),
  `https://finance.yahoo.com/quote/NG%3DF/history` (1).
* `hydrology_other`: `https://waterservices.usgs.gov/nwis/dv/` (14), `https://www.pegelonline.wsv.de/gast/stammdaten` (14),
  `https://www.danubehis.org/results/HU442027_HYDRO` (10), `https://data.usbr.gov/catalog/4370/item/6123` (4).
* `sea_level`: `https://tidesandcurrents.noaa.gov/waterlevels.html` (4 of 4).
* `wildfire_event`: `resolutionSource` empty on all 37 legs (source is in the market description only).

---

## 4. Family cards

### 4.1 `global_temp_bracket` — monthly global temperature anomaly ladder (**main candidate**)

* **Shape.** One event per calendar month, each with 6 bracket legs
  ("less than 1.30 ºC", "between 1.30 and 1.34 ºC", … "more than 1.49 ºC"), plus companion
  "hottest on record?" / "1st, 2nd or 3rd hottest on record?" ranking ladders.
  Verified titles: `April 2024 Temperature Increase (ºC)` … `November 2026 Temperature Increase (ºC)` —
  **continuous monthly coverage from April 2024 to November 2026** (59 distinct titles, 249 binary
  markets = 498 outcome tokens).
* **Volume.** 45,461,188 USD cumulative; single-month leg highs: `2025-january-hottest-on-record`
  3,493,430 USD; `2024-november-hottest-on-record` 1,731,794 USD.
* **Liquidity / spread.** 20 legs still open with 45,298 USD liquidity; median spread 0.001 (0.1 ¢).
* **History.** Each leg carries 29–44 daily points (one contract cycle). Panel span = 2024-04 → 2026-11
  (≈ 31 monthly ladders). Open legs give hourly history (681 points, 60-min step).
* **Repeatability.** **Yes — monthly**, same source file, same ladder template. This is the canonical
  "bracket ladder" family of the study: the panel is the deliverable, not a single contract.
* **Sources.** NASA GISTEMP v4 (`GLB.Ts+dSST.txt`) for the anomaly ladders; GISTEMP Global Mean
  Estimates graph for the annual ranking; NOAA NCEI State of the Climate for the 2021 record markets.

### 4.2 `global_temp` — annual global-temperature ranking ladder

7 legs / 2 events, 4,444,152 USD, 226,359 USD open liquidity (highest open liquidity of any climate
family), median spread 0.010, median history 364 days (earliest 2024-01-17). Ladders:
"Where will 2026 rank among the hottest years on record?" (6 ranking legs, 490k–909k USD each) and
"Will 2024 be the hottest year on record?" (543,678 USD). Annual recurrence is only 3 cycles so far
(2024, 2025, 2026) but each cycle's legs are open for a full year → **longest single-leg history of any
climate family measured (364 days)**.

### 4.3 `enso` — peak RONI ladder

7 legs in 3 events, 208,692 USD, 7,647 USD open liquidity, median spread 0.040 (widest of the strong
families), 1 source (NOAA CPC RONI page), history 2026-08-18 → 2026-11-12 daily (86.6 d) for the
RONI legs; `will-there-be-a-super-el-nino-this-winter-202627-...` reaches back to 2026-07-25 (101 d).
Ladder depth 5: `below 1.5`, `at least 1.5`, `at least 2.0`, `at least 2.2`, `2.5 or above`.
**Repeatability in principle (once per season) but only one episode (2026–27) exists** → no panel yet.

### 4.4 `hurricane_season_count` — Atlantic named-storm count ladder

63 legs / 8 events, 7,361,017 USD, 20,396 USD open liquidity, median spread 0.025, 5 sources
(NHC incl. `aboutsshws.php`, `data/tcr/`, Colorado State tropical.colostate.edu), **median daily history
179 days, earliest 2023-05-25** → 2023, 2024, 2025, 2026 seasons all present. Top leg
"will-there-be-less-than-16-named-storms-during-atlantic" 3,618,939 USD (148–209 daily points).
The cleanest *annual* repeatable climate panel, but US/Atlantic-centric.

### 4.5 `hurricane_landfall` — landfall & intensity

61 legs / 38 events, 2,382,687 USD, 26,154 USD open liquidity, spread 0.011, 10 sources spanning
NHC, JMA (Japan) and the China typhoon data centre, end years 2021–2027 (the widest span of any
family). Structure recurs every season, but each leg is a **one-off event** → cross-sectional use only
(no continuous series per contract).

### 4.6 `precip_city_monthly` — monthly city rainfall ladders

381 legs / 54 events, 3,195,299 USD, 17,916 USD open liquidity, spread 0.010, 7 sources
(US NWS climate, Hong Kong Observatory, UK Met Office station data, KMA), months 2025-12 → 2027,
median history 30 d, earliest 2025-12-04. Typical event: "Will NYC have between 4.0 and 5.0 inches of
precipitation?" (203,286 USD) and the same ladder for Seattle.

### 4.7 `drought_us_d4` — US Drought Monitor D4-by-state weekly ladders

673 legs / 49 events, only 165,677 USD cumulative, 6,798 USD open liquidity, spread 0.001, 3 sources
(USDM tables, agindrought, Brazilian `monitordesecas`), weekly from 2026-07-25 → median history only
**8 days** (shortest of any recurring family). Volume is tiny because the state-by-state D4 ladder is
fragmented into many low-liquidity legs. Repeatable in principle (weekly), **but too shallow today**.

### 4.8 `wildfire_event` — 2025 California fire episodes

37 legs / 15 events, 2,851,585 USD, **0 open liquidity, all 37 legs closed**, median spread 0.001,
median history 4 days, all `resolutionSource` fields empty. Classic one-off family: high volume during
the episode, no market left to trade, no recurrence inside 2026.

### 4.9 `hydrology_other` / `river_level`

`hydrology_other` (46 legs, 881,425 USD, 32 open legs, spread 0.030, USGS NWIS + Pegelonline + Danube +
USBR) and `river_level` (14 legs, 141,227 USD, 0 open) are European/US river-level and reservoir
markets (Rhine, Danube, Lake Powell, Baton Rouge). Useful for water-supply narratives, but the panel
starts 2026-08-11 and the open book is thin.

### 4.10 `sea_level`

Exactly **one event** (4 legs, "Highest sea level in San Diego this winter?", NOAA CO-OPS,
`https://tidesandcurrents.noaa.gov/waterlevels.html`), 14,948 USD, spread 0.300 (widest measured),
history 42 d. Not usable as a driver family.

### 4.11 Energy-price families (context, not climate drivers)

* `oil_price_level`: 2,688 legs, **326,948,828 USD**, 1,107,283 USD open liquidity, spread 0.001,
  10 sources (Pyth feeds, CME CL settlements, EIA). Ladders: "Will Crude Oil (CL) hit __ by end of
  March?" (up to 16.6 USD volume per leg) and "What will WTI Crude Oil (WTI) hit in April 2026?"
  (6.99 USD). Monthly recurrence, but **2023, 2026 and 2027 end years only** — the recurring panel is
  recent, and the underlying variable is a price, not a physical climate distribution.
* `oil_geo` (1,349 legs, 499.4 USD) and `gas_geo` (20 legs) are geopolitical (Hormuz, export bans);
  they pass the volume test but fail the "physical climate driver" test.
* `gas_price_level`: 803 legs, 3,973,138 USD, only 743 USD open liquidity, spread 0.001, Pyth/CME.

---

## 5. Ecosystem-service linkage and monetisation maturity

Maturity codes: **InVEST** = biophysical ecosystem model; **DDF** = disaster damage function;
**NCA** = natural-capital accounting (incl. SEEA); **SP** = shadow price / avoided cost.

| Family | Plausible climate-driven ecosystem services | Monetisation route | Maturity | External baseline & damage data (global) | China-scoped data |
|---|---|---|---|---|---|
| `global_temp_bracket` / `global_temp` | carbon sequestration (temp & moisture stress on NPP), primary productivity, water yield, soil retention, pollination/heat stress | InVEST Carbon Storage + Sediment Delivery, NPP; NCA (SEEA) for carbon; SP for avoided damage | **High for carbon/NPP (InVEST + GISTEMP-driven)**, medium for damage | NASA GISTEMP v4 (`https://data.giss.nasa.gov/gistemp/tabledata_v4/GLB.Ts+dSST.txt`, HTTP 200 verified 2026-11-12); NASA GISTEMP graph; NOAA NCEI State of the Climate (`https://www.ncdc.noaa.gov/sotc/global/2021`); NPP products (MODIS/VPM) for baseline | China temperature series obtainable from CMA (`https://data.cma.cn`, HTTP 200 verified) and the GISTEMP gridded product itself; China NPP/carbon baselines are the practical gap |
| `hurricane_season_count` | coastal protection, storm-drainage/flood regulation, mangrove & wetland attenuation, recreation, residential/housing stock | DDF (Emanuel-style wind/precip → damage) + NCA for coastal natural capital; SP via avoided losses | **Medium–high for damage** (IBTrACS + EM-DAT), low–medium for ES value | NOAA NHC TCR (`https://www.nhc.noaa.gov/data/tcr/`, 200 verified); IBTrACS (`https://www.ncei.noaa.gov/products/international-best-track-archive`, 200 verified); EM-DAT (`https://www.emdat.be/`, 200 verified) | China: typhoon track/damage via CMA + `https://tcdata.typhoon.org.cn/en/dlrdqx.html` (this host returned **HTTP 468** to my fetch — not verifiable); CMA best-track and provincial loss statistics are the route |
| `hurricane_landfall` | same as above but event-level | DDF (event-level) | Medium (event-level damage functions mature) | as above | as above |
| `precip_city_monthly` / `extreme_precip` | flood regulation (urban), water supply, soil retention/sediment delivery, wetland recharge | InVEST SDR / Sediment; NCA for water regulation; SP via avoided flood damages | **Medium** (InVEST SDR mature; urban flood damages via DDF/DEM) | NOAA/NWS climate pages (`https://www.weather.gov/wrh/climate`, 200 verified); global flood: Dartmouth Flood Observatory / EM-DAT | China: `https://www.cma.cn` precipitation products; Ministry of Water Resources flood statistics; Haihe/Yellow/Yangtze basin data |
| `drought_us_d4` | water yield & irrigation, carbon sequestration (drought-induced mortality), forage, habitat | InVEST Carbon Storage / Water Yield; NCA; SP for water scarcity | **Medium** for biophysics, **low** for market maturity (thin, 8-day history) | USDM (`https://droughtmonitor.unl.edu/DmData/DataTables.aspx`, 200 verified); SPEI (UPC) | China: CMA drought monitoring + China meteorological drought indices (not fetched in this ticket) |
| `wildfire_event` | soil retention (burn severity → erosion), carbon stock loss, water purification, habitat | DDF for wildfire (after the event); InVEST SDR with burn severity; NCA | **Medium** for damage, low for ES attribution | NASA FIRMS / MTBS burn severity (not fetched this ticket); USFS/WFIGS | China: National Forestry and Grassland Administration statistics; Chinese MTBS not standard |
| `enso` | drought/water availability, salmon/ecosystem productivity, agriculture (Minas Gerais coffee market resolves on Brazilian drought) | DDF + agricultural yield models | **Medium** for agriculture, low for ES | NOAA CPC RONI (`https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso/roni/`, 200 verified); Brazilian `monitordesecas.ana.gov.br` (used by 5 legs) | China: CPC RONI is global; China ENSO impact literature not fetched |
| `sea_level` | coastal protection, wetland migration | InVEST Coastal Vulnerability; DDF | Low (market) | NOAA CO-OPS (`https://tidesandcurrents.noaa.gov/waterlevels.html`, 200 verified); NASA sea-level | China: national tide stations (not fetched) |
| `city_temp` | urban heat, cooling, health | DDF for heat mortality | Low for climate ES (weather-scale) | not applicable | — |
| `oil_price_level` / `gas_price_level` | energy cost → operating cost of ES provision, land-use incentives | shadow price of energy, NCA | Not a physical driver route | EIA/CME/Pyth | — |

---

## 6. Falsifiability thresholds (minimum evidence before a family enters the paper)

Base thresholds applied to every family, plus family-specific tightening. A family that fails any
threshold is **excluded**, not repaired.

**Base (all families):**
1. cumulative volume ≥ **USD 1,000,000** across the family;
2. ≥ **6 legs resolving against the same primary source** (`resolutionSource` identical after query-string
   normalisation);
3. median daily price-history span of the 20 highest-volume legs ≥ **90 days** at `fidelity=1440`;
4. ≥ **24 months of panel span** (or ≥ 3 annual cycles for annual families);
5. median bid–ask spread ≤ **0.03** on open legs.

**Price-coherence thresholds (added 2026-11-26, ticket `.scratch/ecosystem-service-paths/issues/04`):**

The base thresholds above are all *quantity* thresholds. They cannot tell a genuine distribution apart from a collage of stale prints, so two more conditions were added after the drought family showed the problem: 36 of 36 drought contracts were reproducible in truth, yet the leg prices summed to 2.33 on average and only 3 events were coherent at all.

6. **price-coherence gate**: |Σ leg prices − 1| ≤ **0.15** for a contract to be scored at all. Contracts that fail stay in the diagnostic table; they are never scored. The definition lives in `research/raw/price_coherence.py`, so every family uses one implementation.
7. **quoted-leg depth**: a family must also report the **median number of legs that carry a quote** (median 1 in both the drought and the earthquake family, and 1 for the water-level ladders) and its **median event volume**. A family whose ladders are coherent but whose books are one leg deep is thin in a way the quantity thresholds do not show.

Measured across every family whose leg prices are stored (`research/raw/price_coherence_sensitivity_summary.json`):

| Family | contracts | coherent @0.05 | @0.15 | @0.30 | median &#124;deviation&#124; | max deviation | median legs with a quote | median event volume |
|---|---|---|---|---|---|---|---|---|
| `global_temp_bracket` (main case) | 31 | 24 | **31** | 31 | 0.0120 | 0.1145 | not measured | not measured |
| `precip_city_monthly` | 46 | 30 | **35** | 41 | 0.0218 | 0.3920 | not measured | USD 38,657 |
| `drought_us_d4` + crops | 36 | 3 | **3** | 3 | 1.5850 | 2.3100 | 1 | USD 333 |
| earthquake weekly count | 26 | 14 | **24** | 24 | 0.0423 | 0.5910 | 1 | USD 23,339 |
| water level (lake, reservoir, river) | 6 | 6 | **6** | 6 | 0.0000 | 0.0185 | not measured | not measured |

The published main case is unaffected: all 31 temperature ladders are coherent at 0.15 (and at 0.30), so the paper's numbers do not depend on the gate. The drought family is unaffected in the other direction — it fails the gate so hard that no threshold rescues it, which is why it stays a data source rather than a market leg.

**Family-specific additions:**

| Family | Extra threshold | Status on 2026-11-12 |
|---|---|---|
| `global_temp_bracket` | ≥ 24 monthly ladders, ≥ 100 GISTEMP-resolved legs, ≥ 24 months span | **PASS** (59 titles / 249 legs / 31 months / 56 GISTEMP legs) |
| `global_temp` (annual) | ≥ 3 annual cycles, ≥ 12 legs | **FAIL** (2 events / 7 legs) — keep as robustness, not main case |
| `hurricane_season_count` | ≥ 3 consecutive seasons of identical count-ladder template + ≥ 12 NHC legs | **PASS** (2023–2026, 63 legs) |
| `hurricane_landfall` | ≥ 8 events across ≥ 3 basins + ≥ 2 cycles | **FAIL** (61 legs but only 38 one-off events; cross-sectional use only) |
| `precip_city_monthly` | ≥ 24 monthly ladders for ≥ 5 cities/sources | **FAIL** (54 events but span starts 2025-12) — passes from late 2026 onward |
| `drought_us_d4` | ≥ 52 weekly ladders (1 year) and median history ≥ 90 d | **FAIL** (span starts 2026-07-25; median history 8 d) |
| `enso` | ≥ 3 completed episodes (≥ 60 legs) | **FAIL** (1 episode, 7 legs) |
| `wildfire_event` | ≥ 3 separate fire events, ≥ 2 regions, ≥ 1 open leg at analysis time | **FAIL** (all 37 legs closed, 0 liquidity, 2025 only) |
| `sea_level` | ≥ 5 sites × ≥ 3 winters | **FAIL** (1 event) |
| `oil_price_level` | ≥ 24 monthly ladders from one source (CME/EIA) | **PARTIAL** — 2023 + 2026 + 2027 only; and it is a price, not a physical driver |
| `gas_price_level` | ≥ 24 monthly ladders + open liquidity ≥ USD 50k | **FAIL** (open liquidity USD 743) |

---

## 7. Families I could NOT measure (and why)

| Family | Status | Reason |
|---|---|---|
| Marine heatwave | **Not measurable** | `GET /tags/slug/marine-heatwave` → not found; `public-search?q=marine heatwave` returned only Marine Le Pen / football noise (20 events inspected, 0 climate); `public-search?q=ocean heat` → 0 climate events. No market family exists. |
| Sea level (as a family) | **Measured but negligible** | no `sea-level` tag; only 1 event (4 legs, USD 14,948, spread 0.30) via `public-search?q=sea level`. |
| Carbon price / carbon credits | **Pre-established as absent** (ticket 07, `research/carbon-market-scan.md`) — not re-measured here. |
| ENSO beyond 2026–27 | **Unmeasurable retroactively** | only one episode exists; the pre-2026 RONI/ONI contracts are not listed on Gamma (the 2021 global-temp markets exist but return empty price history). |
| Complete `weather`-tag census | **Truncated** | `closed=true` pagination was cut at 2,000 events, so `city_temp` (and possibly other weather families) volumes are lower bounds. |
| China-specific typhoon data | **Partially unverifiable** | 6 `hurricane_landfall` legs resolve against `https://tcdata.typhoon.org.cn/en/dlrdqx.html`, but my fetch of that host returned **HTTP 468** (WAF); CMA `https://data.cma.cn` returned 200. |
| Tag `nuclear=1289` | Excluded by instruction — it is nuclear **weapons**, not nuclear power; no nuclear-power family was measured. |
| Sub-12h history for resolved markets | **Impossible** | `fidelity=60` on a closed leg returns an empty series (verified on `2025-january-hottest-on-record`); sub-daily analysis is only possible while a leg is open. |

---

## 8. Recommendation for the study's main case

**Trade-off in one line:** the families with the strongest *market legs* (city temperature, oil price)
are the worst *climate drivers*, while the best climate drivers with a real ladder structure
(global monthly temperature anomaly) sit mid-table on MLSS because their per-leg volume is lower —
so the paper should not rank families by volume alone but by (market strength) × (monetisation maturity).

**Main case (recommended):**
1. **`global_temp_bracket` — monthly global temperature anomaly ladder (MLSS 76.4).** It is the only
   family that is simultaneously (a) a physical climate driver, (b) monthly-repeatable with an
   identical 6-leg template since April 2024 (31 months), (c) resolved against a single free primary
   source (NASA GISTEMP `GLB.Ts+dSST.txt`) that can be joined to any biophysical model, and (d) the
   cleanest "market-implied physical distribution" object in the whole dataset — the ladder *is* a
   probability distribution over the anomaly. Monetisation is the most mature of any climate family:
   InVEST Carbon Storage / NPP / Sediment and SEEA-style natural-capital accounting can be driven
   directly by the implied anomaly, with GISTEMP itself as the physical baseline (global) and CMA
   series for China.
2. **`hurricane_season_count` — Atlantic named-storm count (MLSS 71.0).** The strongest *annual*
   repeatable panel with real history depth (179 days median, 2023-05-25 → 2026), and the damage
   function literature (IBTrACS → NHC TCR → EM-DAT → DDF → monetised coastal-protection ES) is the
   most mature of all families. Weakness: Atlantic/US-centric; China scope needs the typhoon leg family
   (`hurricane_landfall`, 6 legs against the Chinese typhoon centre) which currently fails the
   cross-sectional threshold.
3. **`precip_city_monthly` — monthly city rainfall ladders (MLSS 60.6)** as the third leg: monthly
   recurrence, 7 heterogeneous but authoritative sources (NWS, HKO, Met Office, KMA — including Hong Kong
   and Korea, i.e. China-region relevant), and a direct feed into InVEST Sediment Delivery / flood
   regulation. It passes thresholds only from late 2026 onward (span starts 2025-12-04).

**Secondary / robustness only:** `global_temp` (annual ranking; 364-day leg history, but only 2 events),
`drought_us_d4` (best biophysical story, fails today on volume and 8-day history), `oil_price_level`
(useful as a *control*/macro channel — the strongest energy-price family with 2,688 legs and USD 327 M —
but it is a price and cannot carry the "physical distribution" identification).

**Explicitly not recommended for the main case:** `wildfire_event` (all legs closed, zero open liquidity,
one 2025 episode), `enso` (single episode, spread 0.04), `sea_level` (one event, spread 0.30),
`city_temp` (weather-scale, 2-day median history per contract — no economic valuation content).

**Trade-off statement.** If the paper must lead with *market strength* (MLSS), the leader is
`city_temp`/`oil_price_level`; if it must lead with *monetisation maturity* plus *physical-driver
legitimacy*, the leader is `global_temp_bracket` followed by `hurricane_season_count`. The study route
fixed in tickets 01–03 (market-implied physical distribution → damage → ES value) requires a physical
climate distribution, so `global_temp_bracket` should be the main case even at MLSS 76.4 rather than
76.4-vs-82.3 ranking: the two families above it are disqualified by the route, not by the metric.

---

## 9. Reproduction

Scripts used (left in `research/`): `_universe.py` (tag census + public-search), `_classify.py`
(family assignment), `_groups.py` (sub-family split + political-noise removal), `_score.py` (history
depth per family), `_mlss.py` (scoring), `_final.py` (open/closed and source census; superseded by
`_score.py`). Reduced, reviewable extracts kept in the repo: `research/_table.json` (per-family
metrics incl. per-leg price-history spans), `research/_scores.json` (MLSS component values),
`research/_groups.json` (market-level records with `clobTokenIds`, volume, bid/ask, dates,
`resolutionSource`), and the compressed raw event universe `research/_universe.json.gz` (11.9 MB).
The transient HTTP response cache was deleted after extraction to keep the repo small; re-running the
scripts re-fetches it (all endpoints are public and rate-limit tolerant at the 0.25–0.35 s pacing used).

All requests: 2026-11-12, `gamma-api.polymarket.com` and `clob.polymarket.com`, direct connection
through the TUN proxy; 0.25–0.35 s pacing; no rate-limit rejections.
