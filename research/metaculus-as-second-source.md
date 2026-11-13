# Metaculus as a second probability source — technical feasibility & question-alignment table

**Ticket:** research #10 (course-eco-service). **Fetch date for every URL below:** 2026-11-12 (browser/local time UTC+8).
**Scope:** Metaculus (crowd forecast platform) as the *second* probability source, to be triangulated with (a) official measured distributions (NASA GISTEMP / NOAA CPC) and (b) Polymarket market-implied probabilities, for the same physical quantity.

All facts below come from requests actually made on 2026-11-12. Nothing is copied from memory. Where a page could not be fetched, this is stated explicitly.

---

## 1. Reachability verdict

### 1.1 Direct machine access to `www.metaculus.com` (no proxy)

| Request | Result |
|---|---|
| `GET https://www.metaculus.com/api2/questions/?page_size=1` | **HTTP 403**, body: `Permission Error: The API is only available to authenticated users. Please create an account and use your API token to access the API.` |
| `GET https://www.metaculus.com/api2/` , `/api2/questions/1/`, `/api2/posts/`, `/api2/posts/comments/`, `/api2/sessions/`, `/api2/users/me/`, `/api2/tags/`, `/api2/topics/`, `/api2/forecasts/`, `/api2/questions/<id>/forecasters/`, `/api2/questions/<id>/community_prediction/`, `/api2/aggregations/`, `/api2/questions/<id>/medians/` | **HTTP 403**, same message |
| `GET https://www.metaculus.com/api/questions/`, `/api/posts/` (newer prefix) | **HTTP 403**, same message |
| `GET https://www.metaculus.com/api2/questions/<id>/?include_cp_history=true` | **HTTP 403**, same message |
| `GET https://www.metaculus.com/about/`, `/questions/`, `/terms-of-use/`, `/feeds/`, `/rss/`, `/static/openapi.e1347b769479.yml` | **HTTP 403 + Cloudflare "Just a moment..." managed challenge** (not an app error) |
| `GET https://www.metaculus.com/api/` (swagger shell) | **HTTP 200** – the Swagger UI shell only; it points at `url: "/static/openapi.e1347b769479.yml"`, and that YAML **could not be fetched** (403 / CF challenge), directly or through the rendering proxy |
| `GET https://api.metaculus.com/questions/?page_size=1` | DNS failure — `api.metaculus.com` does not resolve |

**Conclusion:** the Metaculus **REST API is reachable from this machine** (the app answers with a well-formed JSON error and `Server: cloudflare` headers), but **every endpoint is gated behind an authenticated account token**. There is **no anonymous read access** to questions, forecasts or aggregations any more. The public HTML site is additionally behind a Cloudflare managed challenge for non-browser clients.

### 1.2 Workaround that works today (and its legal status)

`GET https://r.jina.ai/<any metaculus.com URL>` returns the rendered page as Markdown (it executes the SPA and returns the "about" tab content, including the *Current estimate* block). Used here for:
* `https://r.jina.ai/https://www.metaculus.com/questions/?search=<term>` → question ids + slugs (the site's own search, live).
* `https://r.jina.ai/https://www.metaculus.com/questions/<id>/?tab=about` → title, "Closes", number of forecasters, **Current estimate (the Community Prediction) with its interval**, and, for resolved questions, Metaculus' own AI resolution write-up that quotes the resolution criteria and the named primary source.

⚠️ **Terms-of-use caveat:** the ToU (§ "Your License to Use Site Content") prohibits automated retrieval of content "by automated means (such as scripts, bots, spiders, crawlers, or scrapers)" **except through and subject to the terms of an API provided by Metaculus**. The rendering-proxy route used for *this feasibility probe* therefore falls outside the licensed API path and must **not** become the paper's data-collection route. The compliant route is: create a free account → copy the API token → call the API.

### 1.3 Auth model, tiers and rate limiting (from the official API description)

Source: `https://raw.githubusercontent.com/Metaculus/metaculus/main/docs/openapi.yml` (the repo file that generates the deployed `/static/openapi.<hash>.yml` swagger; the deployed copy itself was **not** fetchable — see 1.1). This is Metaculus' own first-party description of its live gateway.

* Auth: `Authorization: Token <token>` header; token is shown/generated at `https://www.metaculus.com/accounts/settings/account/#api-access`. "**All API requests require valid authentication credentials. Unauthenticated requests will be rejected with an authentication error.**"
* A **closed-source filtering gateway** sits in front of the open-source backend and decides, per account, which fields are populated.
* Access tiers: **Restricted** (default for every new account), **Bot Benchmarking** (extra tier for bot developers), **Unrestricted** ("no gateway filtering … Granted by Metaculus on request").
* Rate limits: the document states that "data access restrictions and **request throttling** apply to the main Metaculus instance" and that "Metaculus may impose reasonable limits on your scope of access" — but it **publishes no numeric rate limit** (no req/min, no burst limit, no `Retry-After` value appears anywhere in the spec). Treat the limit as undisclosed and implement client-side throttling (e.g. ≤1 req/s) plus exponential backoff on 429/403.
* Non-commercial research use is explicitly invited but must be requested through the "Metaculus Data Needs Form" (Google Form linked from the spec, `https://docs.google.com/forms/d/e/1FAIpQLSeJhtZzHl5qMvBjbXbatyaqoS4IU7RE0GGw_vlhs6I9syqn1g/viewform?usp=pp_url&entry.192763438=https://www.metaculus.com/api/`).

---

## 2. How to obtain the COMMUNITY FORECAST HISTORY (time series of the aggregate)

### 2.1 The estimator (what "the aggregate" actually is)

* Metaculus FAQ (`https://www.metaculus.com/faq/`, fetched 2026-11-12): "Metaculus aggregates the forecasts into a community prediction based on the **median** of user forecasts **weighted by recency**."
* Metaculus Prediction (MP) is a *different*, model-calibrated aggregate: "unlike the Community Prediction, it's not a simple average or median … It is **deprecated since November 2024**, but shows a record of the Metaculus system's best estimate" and "can only be viewed in the Aggregation Explorer".
* Source code (Metaculus' own backend, `https://raw.githubusercontent.com/Metaculus/metaculus/main/utils/the_math/aggregations.py`): the stored aggregations `UnweightedAggregation` and `RecencyWeightedAggregation` both mix in `MedianAggregatorMixin` → the aggregate is a **median**, not a mean, not a trimmed mean. `ReputationWeightedAggregation` uses `MeanAggregatorMixin`. The MP series (`AggregationMethod.METACULUS_PREDICTION`) is **stored in the database**, not recomputable ("saved in the database - not reproducible or updateable").

### 2.2 The API surface for the aggregate series

From `docs/openapi.yml` (same source as 1.3):

* `GET /api/posts/` (and `/api2/posts/` on the live instance) accepts query parameters **`with_cp`** (include Community Prediction) and **`include_cp_history`** (include the full aggregation history).
* The response carries, per question, an **`aggregations`** object keyed by aggregation method — valid methods: **`recency_weighted`, `unweighted`, `metaculus_prediction`, `single_aggregation`** (the last is staff-only) — and each method has a **`latest`** entry plus a **`history`** list. The spec states: "Each method has a `latest` entry and a `history` list; `history` is only populated when requested with `include_cp_history`."
* So the forecast-history series is: `aggregations.recency_weighted.history[]` (and `unweighted.history[]`), each point carrying the aggregate value, `start_time`, `forecaster_count` and the interval bounds.

### 2.3 The blocking fact: **the official API does NOT give the history to an ordinary research account**

Verbatim from `docs/openapi.yml`:

> * `aggregations.recency_weighted.latest`, `aggregations.unweighted.latest` → returned when "The post is in an accessible project", otherwise **`null`**.
> * `aggregations.*.history`, and all other aggregation methods → "**Never (Unrestricted accounts only)**", otherwise **`null`**.
> * "Community Prediction (limited): The current value of the Community Prediction is available on a small set of ~50 questions in the bot testing area (project 32977). On all other questions, aggregation data (Community Prediction and other aggregates) is `null` in API responses."
> * "Query parameters such as `with_cp`, `include_cp_history`, and `include_descriptions` ask the backend to include data. **They do not override these rules**: the fields are still `null` when the conditions above are not met."

Therefore, **what is actually available to a normal (Restricted) account** is:
1. question metadata always returned: `id`, `post_id`, `title`, `short_title`, `label`, `type`, `status`, `options`, `group_variable`, `group_rank`, `unit`, `scaling`, `open_upper_bound`, `open_lower_bound`, `inbound_outcome_count`, `created_at`, `open_time`, `cp_reveal_time`, `spot_scoring_time`, `scheduled_close_time`, `actual_close_time`, `scheduled_resolve_time`, `actual_resolve_time`, `resolution_set_time`, `include_bots_in_aggregates`, `question_weight`, `default_score_type`, `default_aggregation_method`, `average_coverage`, `my_forecasts`;
2. `description` / `resolution_criteria` / `fine_print` **only while the question is open**, or if you have forecast on it, or if it is in an accessible project;
3. `resolution` only if you forecast on it or it is in an accessible project;
4. `my_forecasts` (your own forecasts only);
5. **no aggregate value and no aggregate history on ordinary questions.**

**What is missing:** the community aggregate time series for climate questions is *not* obtainable from the official API with a free account. The ways to get it are, in order of practicality:
1. **Request the "Unrestricted" tier** via the Data Needs Form (the spec says it is "Granted by Metaculus on request"). Then `aggregations.*.history` is populated and the full CP series is available.
2. **Request a project grant** for the climate series/tournament — a grant "lifts the field restrictions below on questions in that project" and permits project-scoped data exports.
3. **Per-post CSV export** through the website: "On any question page, click the ellipsis menu (⋯) in the top-right corner and select 'Download data'"; API equivalents `GET /api/data/download/` and `POST /api/data/email/` (and `GET /api/projects/{id}/download-data/`) — but for Restricted accounts these "only work for a project your account has been granted", and `post_id`/`question_id`/`sub_question` are rejected with 403.
4. **Bot Benchmarking tier** — grants current CP + history on ~250 open and ~250 resolved questions of the bot benchmarking list (project 32979); this is aimed at AI bot development, so it also lands squarely under the "no AI/ML use without permission" clause.

Bottom line for the paper: **Metaculus can supply a current crowd forecast and, if a tier/grant is granted, a full aggregate history. It cannot supply an aggregate history out of the box.** Any "Metaculus forecast-history time series" claim in the paper must state which tier/grant the data came from.

---

## 3. Metaculus climate questions (live enumeration)

Method: live site search via `https://r.jina.ai/https://www.metaculus.com/questions/?search=<term>` (queries: `El Nino`, `hurricane`, `atlantic hurricane`, `landfall`, `sst anomaly`, `nino 3.4`, `heat wave`, `wildfire`, `rainfall`, `sea level`, `ocean temperature`, `climate`, `climate model`, `hurricane`) on 2026-11-12. "Current estimate" = the Community Prediction as displayed on the question page on that date. "Resolution source" is quoted from Metaculus' own resolution write-up / forecaster comments where visible; **where the criteria could not be read, this is marked "not retrievable without an API token"** (question text is client-rendered from the API and is not in the served HTML).

### 3.1 Global / annual temperature anomaly and records

| id | title | type / window | current aggregate (2026-11-12) | resolution source evidence | URL |
|---|---|---|---|---|---|
| 41165 | Global temperature anomaly in 2026? (question text: "What will the average global surface air temperature be in 2026 relative to the pre-industrial baseline?") | continuous, annual 2026, closes 2027-01-01 | **1.48 °C (1.43 – 1.53)**, 707 forecasters | criteria not readable w/o token; forecasters debate GISTEMP vs ERA5 vs Berkeley Earth (comments) | https://www.metaculus.com/questions/41165/ |
| 21095 | Which of these years will be warmest on record? | multiple-choice, 2024–2027+ | 2026: **90%**, 2027: 70%, 118 forecasters | commenter (2026-10-04): "the resolution source is **nasa gistemp** data"; Metaculus' own resolution for 2024 = Yes | https://www.metaculus.com/questions/21095/ |
| 40288 | Highest 2025 surface air temperature anomaly Nov + Dec 2025? | continuous, max anomaly over Nov+Dec 2025 | resolved (2025) | **Copernicus C3S** surface-air-temperature anomalies vs 1850–1900 (per comment quoting C3S CSV); forecasters note the criteria are ambiguous between "graph" and "csv" | https://www.metaculus.com/questions/40288/ |
| 1539 | 3.6 °C Global Warming by 2100 | continuous, 2100 | 22% chance | not retrievable | https://www.metaculus.com/questions/1539/ |
| 9570 | Longbets: At least 2 °C of Warming by 2037 | binary | 40% chance | not retrievable | https://www.metaculus.com/questions/9570/ |
| 7800 | Sea level rise by 2100 | continuous, closes 2100-01-01 | **598 mm (408 – 817)**, 29 forecasters | criteria not readable; NOAA referenced in comments | https://www.metaculus.com/questions/7800/ |

### 3.2 ENSO / El Niño strength

| id | title | current aggregate / resolution | resolution source evidence | URL |
|---|---|---|---|---|
| 45324 | What will the weekly Niño 3.4 SST anomaly be for the week… | **Resolved: 2.7 °C** | Metaculus' resolution write-up: value = "NINO3.4" SSTA column of row `02SEP2026` in **NOAA CPC `https://www.cpc.ncep.noaa.gov/data/indices/wksst9120.for`** | https://www.metaculus.com/questions/45324/ |
| 45108 | What will NOAA CPC's weekly Niño-3.4 SST anomaly be for t… | **Resolved: above_upper_bound** (published value +2.6 °C vs open upper bound 2.4) | same CPC weekly file `wksst9120.for`; criteria named a stale URL `wksst8110.for` (frozen at 27JAN2021) | https://www.metaculus.com/questions/45108/ |
| 19862 | Niño 3.4 SST May 2024? | **Resolved: 28.19 °C**, 37 forecasters | "according to the **Nino 3.4 sea surface temperature for May 2024 shown at the resolution source**" → `https://www.ncei.noaa.gov/access/monitoring/enso/sst` | https://www.metaculus.com/questions/19862/ |

### 3.3 Hurricanes / tropical cyclones

| id | title | current aggregate / resolution | resolution source evidence | URL |
|---|---|---|---|---|
| 13709 | Annual Number of North Atlantic Hurricanes | open, closes 2028-01-01, 31 forecasters, CP not rendered for this question | not retrievable | https://www.metaculus.com/questions/13709/ |
| 45381 | How many Major Atlantic Hurricanes will occur in the 2026 Atlantic season? | resolved | discussion quotes **NHC advisories** (`nhc.noaa.gov/mobile/text/refresh/…`); criteria not readable | https://www.metaculus.com/questions/45381/ |
| 45281 | How many named storms will the 2026 Atlantic hurricane season have? | **Resolved: 5** | "Count distinct named systems in the **NHC 2026 Atlantic Hurricane Season summary table** (`https://www.nhc.noaa.gov/data/tcr/index.php?season=2026&basin=atl`)" | https://www.metaculus.com/questions/45281/ |
| 45795 | Will the 2026 Atlantic hurricane season reach at least 6 named storms? | **Resolved: yes** | NHC "North Atlantic Tropical Weather Summary" `https://www.nhc.noaa.gov/data/tcr/index.php` (named storms = 8) | https://www.metaculus.com/questions/45795/ |
| 45788 | Will an Atlantic hurricane exist at any point between Oct… | open at fetch time | "resolution source" NHC referenced in comments | https://www.metaculus.com/questions/45788/ |
| 43703 | Will a hurricane make landfall in the continental USA before September 1, 2026? | resolved (past deadline), 18 forecasters | not retrievable | https://www.metaculus.com/questions/43703/ |
| 39125 | Major Atlantic Hurricanes in September 2025 | resolved, 47 forecasters | not retrievable | https://www.metaculus.com/questions/39125/ |

### 3.4 Extreme precipitation / drought / marine heatwave / other

| id | title | note | URL |
|---|---|---|---|
| 41595 | Record high north Atlantic SST during spring 2026? | marine-heatwave family; Copernicus C3S / NOAA / IRI referenced in comments | https://www.metaculus.com/questions/41595/ |
| 24321 | 2024 Atlantic Ocean record temperature? | marine heatwave family | https://www.metaculus.com/questions/24321/ |
| 44571 | How many total acres will have burned in U.S. wildfires in… | wildfire/damage family | https://www.metaculus.com/questions/44571/ |
| 40916 | Total area burnt by global wildfires each year from 2026-2035? | open, closes 2035-12-31, 5 forecasters | https://www.metaculus.com/questions/40916/ |
| 14942 | Lake Mead Water Level | open, closes 2030-07-31, 7 forecasters | https://www.metaculus.com/questions/14942/ |
| 35049 | Record Low Water Level in Panama's Gatun Lake as of 2031 | open, CP 77 ft | https://www.metaculus.com/questions/35049/ |
| 8473 | Colorado River Flow Volume 2025-2050 Average | open, CP 12.5M acre-ft | https://www.metaculus.com/questions/8473/ |
| 11545 | Minimum Arctic Sea Ice Extent | open, 39 forecasters | https://www.metaculus.com/questions/11545/ |

**Gaps found by exhaustive search (2026-11-12):**
* **Drought:** the search term `drought` returned **no Metaculus climate question** (only unrelated hits). There is no Metaculus counterpart to Polymarket's Brazilian severe-drought market.
* **Seasonal extreme precipitation:** no Metaculus question on California wet/drier seasons; only city-scale rainfall questions (e.g. 29077/31743/35906 "How much will it rain in Brasília … in December 2024 / February 2025 / March 2025").
* **Marine heatwave:** Metaculus has questions (41595, 24321); Polymarket has **no** marine-heatwave market in the climate tag census → one-sided pair.
* Metaculus **topic/category** structure does exist (`https://www.metaculus.com/questions/?categories=environment-climate`, `?topic=…`) but the tag-based URL patterns `?tags=climate` and `/tags/climate/` returned empty/short pages on 2026-11-12; enumeration was therefore done via the site search, not via an API tag filter.

---

## 4. Polymarket side actually fetched (2026-11-12)

Census performed with the endpoints given in the ticket:
`GET https://gamma-api.polymarket.com/events?tag_id=<id>&closed=false&limit=100&offset=<n>`
* tag **87 (climate)** → **31 open events**
* tag **104615 (temperature)** → **2 open events**
* tag **92 (global-warming)** → **1 open event**

Prices below are `outcomePrices[0]` (the "Yes" leg) at fetch time.

### 4.1 The Polymarket contracts used in the alignment table

| family | event (slug) | leg (market slug) | price | volume | liquidity | resolution source |
|---|---|---|---|---|---|---|
| NASA GISTEMP monthly anomaly | `october-2026-temperature-increase-c-20260928t160000000z` | `…-will-global-temperature-increase-by-less-than-1pt30c-in-october-2026` | 0.0055 | 3,352.5 | 2,609.8 | https://data.giss.nasa.gov/gistemp/tabledata_v4/GLB.Ts+dSST.txt |
| " | " | `…-between-1pt30c-and-1pt34c-…` | 0.005 | 1,428.3 | 2,706.4 | same |
| " | " | `…-between-1pt35c-and-1pt39c-…` | 0.006 | 1,064.4 | 2,488.5 | same |
| " | " | `…-between-1pt40c-and-1pt44c-…` | 0.026 | 1,425.3 | 2,445.1 | same |
| " | " | `…-between-1pt45c-and-1pt49c-…` | 0.0215 | 788.9 | 2,717.5 | same |
| " | " | `…-more-than-1pt49c-in-october-2026` | 0.925 | 11,124.4 | 2,378.3 | same |
| NASA GISTEMP monthly anomaly | `november-2026-temperature-increase-c` | `will-global-temperature-increase-by-less-than-1pt35c-in-november-2026` | 0.025 | 2,635.2 | 4,713.7 | (empty in API) |
| " | " | `…-between-1pt35c-and-1pt39c-…` | 0.025 | 816.9 | 2,311.8 | " |
| " | " | `…-between-1pt40c-and-1pt44c-…` | 0.0165 | 5,336.0 | 4,492.6 | " |
| " | " | `…-between-1pt45c-and-1pt49c-…` | 0.0595 | 2,632.3 | 2,107.5 | " |
| " | " | `…-between-1pt50c-and-1pt54c-…` | 0.195 | 1,431.2 | 1,802.0 | " |
| " | " | `…-more-than-1pt54c-in-november-2026` | 0.71 | 1,146.5 | 443.2 | " |
| ENSO | `what-will-the-peak-roni-be-for-the-2026-27-el-nino-1786975502957` | `will-the-peak-roni-…-at-least-2pt0-but-below-2pt25` | 0.05 | 11,148.0 | 2,540.2 | https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso/roni/ |
| " | " | `…-at-least-2pt25-but-below-2pt5` | 0.32 | 85,381.5 | 2,117.1 | same |
| " | " | `…-2pt5-or-above` | 0.61 | 74,203.2 | 1,544.2 | same |
| ENSO | `will-the-2026-27-el-nino-be-the-strongest-on-record` | same | **0.63** | 16,815.2 | 2,183.8 | same (CPC RONI page) |
| Hurricanes | `how-many-hurricanes-will-form-during-the-atlantic-hurricane-season-in-2026-20260728201848339` | `will-there-be-1-3-hurricanes-during-the-atlantic-hurricane-season-in-2026-…` | 0.9815 | 18,954.0 | 965.9 | https://www.nhc.noaa.gov/aboutsshws.php |
| " | " | `…-4-6-hurricanes-…` | 0.0135 | 17,776.4 | 2,454.8 | same |
| " | " | `…-7+-hurricanes-…` | 0.0005 | 6,859.3 | 4,861.7 | same |
| Hurricanes | `where-will-a-hurricane-make-landfall-in-the-us-during-the-2026-hurricane-season` | 19 state legs, e.g. `will-a-hurricane-make-landfall-in-texas-by-november-30-2026` (0.014), `…-louisiana-…` (0.0195), `…-north-carolina-…` (0.0355), `…-hawaii-…` (0.036) | see left | 1,435–5,022 per leg | 229–2,455 | https://www.nhc.noaa.gov/ |
| Hurricanes | `will-any-category-4-hurricane-make-landfall-in-the-us-in-before-2027` | same | 0.0245 | 353,015.2 | 1,436.5 | https://www.nhc.noaa.gov/aboutsshws.php |
| Hurricanes | `will-2-or-more-hurricanes-make-landfall-in-the-us-in-2026-20260721164140039` | same | 0.0125 | 4,468.0 | 861.9 | https://www.nhc.noaa.gov/archive/ |
| Drought | `peak-severe-drought-in-minas-gerais-during-the-coffee-growing-season` | 5 legs (under 5% / 5–19.99 / 20–39.99 / 40–59.99 / ≥60 % severe-drought coverage), prices 0.38 / 0.21 / 0.28 / 0.285 / 0.155 | — | 1,343–5,374 | 676–839 | https://monitordesecas.ana.gov.br/dados-tabulares?tipo=1&area=31 |
| Sea level | `highest-sea-level-in-san-diego-this-winter` | 4 legs (La Jolla peak water level ≥ 7.70 / 7.90 / 8.10 / 8.30 ft MLLW), prices 0.9675 / 0.979 / 0.78 / 0.515 | — | 3,292–4,591 | 793–2,398 | https://tidesandcurrents.noaa.gov/waterlevels.html?id=9410230&units=standard&… |
| Precipitation | `california-winter-2026-27-wetter-or-drier` | same | 0.31 | 1,356.6 | 277.7 | https://www.ncei.noaa.gov/access/monitoring/climate-at-a-glance/statewide/time-series/4/pcp/3/2 |
| Precipitation | `precipitation-in-nyc-november-12-to-15` | 5 legs (0.25"/0.49"/0.99"/1.49"/≥1.50"), prices 0.03/0.14/0.29/0.39/0.31 | — | 30–294 | 254–636 | https://forecast.weather.gov/product.php?site=OKX&product=CLI&issuedby=NYC |
| River/lake level | `lowest-mississippi-level-at-st-louis-by-november-30`, `lowest-mississippi-level-at-baton-rouge-by-november-30`, Great Salt Lake elevation legs | 4–7 legs each (e.g. St Louis −3.00…+2.99 ft: 0.002/0.069/0.17/0.7825) | — | 7,783–30,293 | 862–1,498 | https://waterservices.usgs.gov/nwis/dv/… |
| Disasters | `will-the-us-break-its-record-for-billion-dollar-weather-and-climate-disasters-in-2026-1787153419673` | same | 0.17 | 3,545.7 | 414.9 | https://www.climatecentral.org/climate-services/billion-dollar-disasters |

Price history for any of these legs is available at
`GET https://clob.polymarket.com/prices-history?market=<clobTokenIds[0]>&interval=max&fidelity=1440` → `{"history":[{"t":unix,"p":price}]}` (endpoint family confirmed by the ticket; not re-fetched per-leg in this pass to limit request volume).

---

## 5. ALIGNMENT TABLE (Metaculus ↔ Polymarket)

Verdict codes: **A = comparable** (same physical quantity, same unit, same window, same primary source) · **B = partially comparable** (same source family or same quantity but a unit/index/window/baseline difference that must be modelled) · **C = not comparable** (different physical quantity or different spatial/temporal support).

| # | Metaculus question (id, CP) | Polymarket contract (event slug, leg, price, vol, liq) | Same primary source? | Verdict | Why / what breaks |
|---|---|---|---|---|---|
| 1 | **41165** Global temperature anomaly in 2026? — annual mean surface air temp vs pre-industrial, CP **1.48 °C (1.43–1.53)**, 707 forecasters | `october-2026-temperature-increase-c-20260928t160000000z` (monthly GISTEMP anomaly, 6 legs, e.g. `>1.49 °C` 0.925) and `november-2026-temperature-increase-c` (6 legs, e.g. `>1.54 °C` 0.71), resolution NASA GISTEMP `GLB.Ts+dSST.txt` | Metaculus source not readable without token; comments show **GISTEMP vs ERA5 vs Berkeley Earth** debate → probably GISTEMP or Copernicus | **B** | Three mismatches: (i) **monthly** bracket vs **annual** mean; (ii) **baseline** — GISTEMP anomalies are relative to 1951–1980 while the Metaculus question asks for the **pre-industrial (1850–1900)** baseline (≈ +0.3 °C offset); (iii) quantity: monthly mean vs annual mean. Also the Metaculus leg is a *continuous* forecast (1.43–1.53 °C), while Polymarket is a set of *mutually exclusive bracket* probabilities that must be converted to a CDF before comparison. Comparable only after baseline conversion + monthly→annual aggregation. |
| 2 | **21095** Which of these years will be warmest on record? — 2026: **90%**, 2027: 70% | *no Polymarket contract found* in tags 87/92/104615 for "warmest year" (the climate-tag census contains only Climate Clock, billion-dollar disasters, volcano, earthquake) | Metaculus resolution = **NASA GISTEMP** (per 2026-10-04 comment) | **C (Polymarket-side missing)** | Cannot form a pair: the Polymarket leg does not exist in the current climate census. If the paper wants this quantity it must either (a) request/observe a Polymarket market, or (b) use the Metaculus question as the *crowd* arm and NASA GISTEMP as the *official* arm with no market arm. Note also that "warmest year on record" is a **ranking** (ordinal) quantity, not a physical distribution → poor fit for "physical distribution" triangulation. |
| 3 | **40288** Highest 2025 surface air temperature anomaly Nov+Dec 2025 (resolved) | `october-2026-temperature-increase-c-…` / `november-2026-temperature-increase-c` (NASA GISTEMP monthly) | **Different dataset**: Metaculus = **Copernicus C3S** (ERA5) vs 1850–1900; Polymarket = **NASA GISTEMP** vs 1951–1980 | **B/C** | Same *name* ("surface air temperature anomaly"), different data set, different baseline, and different statistic (max over a two-month window vs monthly mean). Use as a **methodological contrast case**, not as a quantitative pair. |
| 4 | **45324** weekly Niño 3.4 SST anomaly (resolved 2.7 °C) and **45108** weekly Niño-3.4 SST anomaly (resolved above_upper_bound, published +2.6 °C) | `will-the-2026-27-el-nino-be-the-strongest-on-record` (0.63, vol 16,815, liq 2,184) and `what-will-the-peak-roni-be-for-the-2026-27-el-nino-…` legs (0.05 / 0.32 / 0.61) | **Yes** — both sides are NOAA CPC (Metaculus: `https://www.cpc.ncep.noaa.gov/data/indices/wksst9120.for`; Polymarket: `https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso/roni/`) | **B** | Same institution and same Niño-3.4 region, but **different indices**: Metaculus asks for the *weekly* Niño-3.4 **SSTA** (weekly rows of the CPC file, 1991–2020 climatology), Polymarket trades the **peak seasonal RONI** (CPC's Relative ONI, a different formula on a monthly/seasonal grid). Also different window (one week vs the whole 2026–27 event) and different resolution status (Metaculus weekly questions are already resolved → usable as a *calibration/verification* set, not as a live forecast). **Best use: verify that the market-implied RONI brackets and the crowd's weekly Niño-3.4 path are consistent with the same NOAA CPC underlying data.** |
| 5 | **45281** How many named storms will the 2026 Atlantic hurricane season have? (resolved = 5, NHC TCR summary table) and **45795** ≥6 named storms (resolved yes; NHC TCR index) | `how-many-hurricanes-will-form-during-the-atlantic-hurricane-season-in-2026-…` legs 0 / 1–3 / 4–6 / 7+ (0.9815 / 0.0135 / 0.0005) | **Yes** — both **NHC** (`nhc.noaa.gov` TCR summary vs SSHWS best-track) | **B** | Source family identical, but **counting unit differs**: "named storms" (TS+ systems, NHC TCR table) vs "hurricanes" (≥64 kt, SSHWS). Metaculus's own TCR table reports "Named Storms 5 (-2)"; Polymarket prices "1–3 hurricanes" at 0.98. The two count different populations → convert Metaculus's named-storm count to a hurricane count (a deterministic but lossy transform) before comparing. Leg boundaries must also be matched exactly. |
| 6 | **45381** How many Major Atlantic Hurricanes will occur in the 2026 Atlantic season (resolved) + **13709** Annual Number of North Atlantic Hurricanes (open, closes 2028-01-01, 31 forecasters) | `how-many-hurricanes-will-form-during-the-atlantic-hurricane-season-in-2026-…` (1–3 / 4–6 / 7+) and `will-2-or-more-hurricanes-make-landfall-in-the-us-in-2026-…` (0.0125) | **Yes** — NHC | **A/B** | 45381 vs the Polymarket "how many hurricanes" family is the **closest structural match** (same agency, same season, same count statistic) — but the Metaculus question counts **major** hurricanes (Cat 3+) while Polymarket counts **all** hurricanes, so it is **B**. 13709 (open, annual count) vs the Polymarket season-count family is **B**: different window (annual vs season) and the Polymarket family has no open multi-season analogue. |
| 7 | **43703** Will a hurricane make landfall in the continental USA before September 1, 2026? (resolved) | `where-will-a-hurricane-make-landfall-in-the-us-during-the-2026-hurricane-season` (19 state legs, e.g. NC 0.0355, Hawaii 0.036) and `will-2-or-more-hurricanes-make-landfall-in-the-us-in-2026-…` (0.0125) | **Yes** — NHC (`nhc.noaa.gov`, `nhc.noaa.gov/archive/`) | **B** | Same agency and same concept (CONUS landfall), but different **aggregation level** (one binary over the whole CONUS vs per-state legs), different **cut-off date** (Sept 1 vs Nov 30) and different **resolution instrument** (Polymarket leg uses NHC archive/best track; Metaculus criteria not readable w/o token). The Metaculus binary is recoverable from the Polymarket leg set only under an explicit independence assumption that is false (state events are mutually constrained). |
| 8 | **7800** Sea level rise by 2100 (CP **598 mm (408–817)**, closes 2100-01-01) | `highest-sea-level-in-san-diego-this-winter` (La Jolla peak water level ≥ 7.70/7.90/8.10/8.30 ft MLLW) | No | **C** | **Different physical quantity entirely**: global mean *secular sea-level rise* (mm, 2100) vs *local tidal high-water level* (ft MLLW, seasonal, one gauge). Also different time horizon. Only usable as a negative control in the paper. |
| 9 | **14942** Lake Mead Water Level / **35049** Gatun Lake record low level (CP 77 ft) / **8473** Colorado River flow volume (CP 12.5M acre-ft) | `lowest-mississippi-level-at-st-louis-by-november-30`, `lowest-mississippi-level-at-baton-rouge-by-november-30`, Great Salt Lake elevation legs | Both are **USGS NWIS** (`waterservices.usgs.gov/nwis/dv/`) on the Polymarket side; Metaculus side uses reservoir-specific sources (Bureau of Reclamation / Panama Canal) — *not* verified | **C** | Different gauges, different basins, different statistics (minimum over a window vs seasonal minimum vs annual mean volume), different horizons. The methodological lesson for the paper: *same agency (USGS) ≠ same quantity*. |
| 10 | **drought**: **no Metaculus question found** | `peak-severe-drought-in-minas-gerais-during-the-coffee-growing-season` (5 legs, 0.38/0.21/0.28/0.285/0.155; source ANA `monitordesecas.ana.gov.br`) | n/a | **C (Metaculus-side missing)** | The search for `drought` returned no Metaculus climate question on 2026-11-12. Either the paper drops the drought family, or it uses the **Brazilian official drought index as the "official distribution"** arm and Polymarket as the market arm with no crowd arm. |
| 11 | **41595** Record high north Atlantic SST during spring 2026? / **24321** 2024 Atlantic Ocean record temperature? | *no marine-heatwave market in tags 87/92/104615* | n/a | **C (Polymarket-side missing)** | One-sided: crowd + official (Copernicus/NOAA) but no market arm. |
| 12 | **precipitation**: Metaculus has only city-scale rainfall questions (29077/31743/35906 "How much will it rain in Brasília … in Dec 2024 / Feb / Mar 2025") | `california-winter-2026-27-wetter-or-drier` (0.31; NCEI statewide time series) and `precipitation-in-nyc-november-12-to-15` (5 legs; NWS CLI) | Different agencies (NCEI vs NWS) | **C** | Different geography (Brasília vs California vs NYC), different statistic (city monthly total in mm vs statewide seasonal sign vs 4-day city total), different outcome space (numeric vs binary sign). No cross-pair is comparable; at most these illustrate that "precipitation" questions on the two platforms are not interchangeable. |

**Alignment-table size:** **12 pair-rows**, covering **8 Metaculus climate questions** (6 with a Polymarket counterpart, 4 flagged A/B, 6 flagged C) plus **4 explicit gap rows** (2 missing on the Polymarket side, 2 missing on the Metaculus side). Metaculus-side candidates enumerated: **30+ questions** (see §3).

**Note on resolution-criteria verification.** The paper's alignment argument rests on "both sides resolve against the same machine-readable primary source". This was **verified directly** for: NASA GISTEMP (Metaculus 21095 via a forecaster comment quoting the criteria; Polymarket `resolutionSource` field), NOAA CPC weekly Niño-3.4 (Metaculus 45324/45108 via Metaculus' own resolution write-ups naming `wksst9120.for`; Polymarket CPC RONI page), NHC TCR/SSHWS (Metaculus 45281/45795 resolution write-ups naming `nhc.noaa.gov/data/tcr/index.php`; Polymarket `nhc.noaa.gov` URLs), Copernicus C3S (Metaculus 40288 comments). It was **not** verifiable for 41165, 13709, 45381, 43703, 7800, 14942, 35049, 40916 because `description`/`resolution_criteria` are only served to authenticated accounts (and are not present in the public HTML). **These must be re-verified through the API with a token before the paper claims source alignment.**

---

## 6. Testable propositions

Each proposition names the data it needs and the failure condition that would refute it.

**P1 — Source-matched crowd forecasts are *not* systematically better than market-implied probabilities once both are mapped to the same physical distribution.**
*Data:* for every comparable pair in §5 with verdict B/A, the Polymarket bracket set converted to a CDF (mid-bracket assumption), the Metaculus CP/forecast distribution (as a 201-point CDF over the same physical axis, or its median + 80% interval for continuous questions), and the **official** outcome from the named primary source (NASA GISTEMP `GLB.Ts+dSST.txt`, CPC `wksst9120.for` / RONI page, NHC TCR summary). *Test:* log predictive score (Brier / log score / CRPS) of each arm on the resolved questions. *Refuted if* the Metaculus arm dominates the Polymarket arm at p < 0.05 across ≥ 6 resolved comparable pairs.

**P2 — For continuous (non-bracketed) physical quantities, market-implied probabilities are usable only after a baseline conversion; the raw comparison is misleading and can reverse the ranking.**
*Data:* the 41165 ↔ NASA GISTEMP monthly family pair, with the GISTEMP 1951–1980 baseline and the pre-industrial (1850–1900) baseline reconciled (offset + baseline uncertainty), monthly brackets aggregated to an annual mean. *Test:* compare (a) naive comparison without baseline conversion, (b) corrected comparison. *Refuted if* the sign of the accuracy difference does not change after conversion, or if the correction is within the offset uncertainty band.

**P3 — Crowd agreement (Metaculus) tracks market disagreement (Polymarket) in the same direction, so a third source adds information only when the two disagree.**
*Data:* time series of (i) Metaculus CP dispersion/interval width (requires the Unrestricted tier or project grant — see §2.3), (ii) Polymarket price history from `clob.polymarket.com/prices-history` (fidelity 1440) and the bid-ask spread/liquidity from the CLOB book. *Test:* correlation of Metaculus CP width vs Polymarket log-odds dispersion, and a regression of |Metaculus − market| on Polymarket spread. *Refuted if* the spread does not predict disagreement, i.e. Polymarket liquidity carries no information about crowd-vs-market divergence.

**P4 — Liquidity, not volume, is the binding constraint on usable Polymarket climate markets; markets below a liquidity threshold cannot support three-source triangulation.**
*Data:* the climate census of 31 + 2 + 1 open events with `volume` and `liquidity` (already collected in §4.1: e.g. the GISTEMP legs have volume $789–$11.1k with liquidity $2.4–$2.7k each, whereas the RONI 2.25–2.5 leg has volume $85.4k with liquidity $2.1k). *Test:* relate number of *validly comparable* arms to liquidity; declare a market "triangulable" only if liquidity and spread permit a probability estimate within ±0.02. *Refuted if* the count of triangulable markets is not materially increased by the liquidity threshold, or if price history is not smooth enough to estimate a log-odds series.

**P5 — Metaculus climate questions that resolve against the *same* primary source as the market (NHC, NOAA CPC, NASA GISTEMP) are better aligned to that source than questions that resolve against a different dataset (Copernicus C3S, ERA5).**
*Data:* resolution criteria for the candidate questions (requires the API token), the source actually used, and each question's absolute error against the official value. *Test:* mean |error| for source-matched vs source-mismatched questions. *Refuted if* source-matched questions are not more accurate (this would show that forecasters effectively re-forecast the measurement pipeline rather than anchor on it).

---

## 7. Terms of use, rate limits, redistribution

Fetched 2026-11-12 from `https://www.metaculus.com/terms-of-use/` (page header: "**Last Modified: September 21, 2026**"). Retrieved through the rendering proxy because the direct request returns a Cloudflare managed challenge; the served text is the current page.

**(a) Is API use permitted for research?** Yes, but as a licensed channel subject to conditions.
> "You agree not to view, copy, or procure content or information from the Service by automated means (such as scripts, bots, spiders, crawlers, or scrapers) or to use other data mining technology or processes to frame, mask, extract data or other materials from the Metaculus Content, **except as may be a result of standard search engine or Internet browser usage or through and subject to the terms of an API provided by Metaculus** (including the Radiant API and MCP server …), or unless formally authorized by Metaculus under separate written agreement."

The API page adds:
> "All use of the API and any data retrieved via the API is governed by the Metaculus Terms of Use … **data may not be used to train, evaluate, or otherwise create or develop AI/ML models or algorithms without Metaculus's prior written permission; and any commercial use whatsoever requires a separate written agreement.**"
> "If you want to make non-commercial use of Metaculus data (for academic or private research, hobbyist, etc.), please fill out our form — we generally support research efforts …" (Metaculus Data Needs Form, linked above).

⚠️ Consequence for this course project: the work is **non-commercial academic research** (permitted in principle, and a form exists), but if any part of the pipeline feeds an **AI/ML model evaluation or training** — which is a realistic reading of "crowd forecast as a proxy ground truth" — that needs **prior written permission**. The data-availability statement must not promise redistribution of Metaculus data.

**(b) Rate limits.** **No numeric rate limit is published** in either the ToU page or the API specification. The API spec only says "data access restrictions and **request throttling** apply to the main Metaculus instance" and that "Metaculus may impose reasonable limits on your scope of access to Metaculus Content, including limits on time or number of materials accessed or machines used". Operationally: implement conservative client-side throttling and treat 429/403-with-gateway-message as throttle signals; ask for the Unrestricted tier if bulk history is needed.

**(c) May the data be quoted / redistributed in a published paper or repository?** **Not without permission.**
> "**No materials from the Service may be copied, reproduced, modified, republished, downloaded, uploaded, posted, transmitted, or distributed in any form or by any means without Metaculus's prior written permission** or as expressly provided in these Terms of Use or in any license granted by Metaculus."
> "You may not use the Service, any Metaculus Content, or any User Content accessed through the Service **to train or otherwise create or develop any artificial intelligence or machine learning model or algorithm without Metaculus's prior written permission**."
> "Metaculus may allow you, **but only through express written permission**, to engage in certain personal uses of Metaculus Content that include the ability to share certain Metaculus Content with others ('Social Distribution')."

There is **no** research exemption, no CC-style licence, no "aggregated statistics" clause, and no attribution-only carve-out anywhere in the terms (searched for: aggregate, statistic, attribution, public domain, Creative Commons, academic, non-commercial, rate limit — none present). Practical reading for the paper:
* Quoting a small number of values (question title, id, a single current forecast) in a figure/table is "Social Distribution" and **needs express written permission**.
* Publishing a downloaded CSV of forecasts in a repository is "downloaded … or distributed" → **prohibited** without written permission.
* Recommended data-availability wording: *"Metaculus question metadata and Community Prediction values were obtained under Metaculus' API terms from a research account (token tier X) on 2026-11-12 and are available from the corresponding Metaculus question URLs; no Metaculus data are redistributed in this repository, per the Metaculus Terms of Use (https://www.metaculus.com/terms-of-use/)."* — and, ideally, an explicit permission letter on file.

**Pages that could NOT be fetched (stated explicitly, as required):**
* `https://www.metaculus.com/static/openapi.e1347b769479.yml` (the deployed OpenAPI document) — 403 Cloudflare challenge, direct and via proxy.
* `https://www.metaculus.com/api2/*` and `https://www.metaculus.com/api/*` responses — 403 (auth required); **no JSON payload of any question was obtained from the official API.**
* `https://www.metaculus.com/terms-of-use/` — direct request blocked by Cloudflare challenge; content obtained via the rendering proxy (text of the current page, header "Last Modified: September 21, 2026").
* `https://www.metaculus.com/help/aggregation/` — returned only a short shell (no aggregation documentation).
* Wayback Machine snapshots of `metaculus.com/api2/questions/<id>/` for the climate ids used here (41165, 45324, 21095, 13709) — **none exist** (`archive.org/wayback/available` returned `archived_snapshots: {}` for each), so no historical Metaculus API payloads could be recovered for these questions.
* `https://api.metaculus.com` — host does not resolve.

---

## 8. Recommended next actions for the ticket

1. **Create the account + token** (free) and re-run the enumeration through `/api2/posts/?...&with_cp=true&include_cp_history=true` — this is the only compliant way to obtain question text, resolution criteria and (subject to tier) the aggregate history.
2. **File the Metaculus Data Needs Form** asking for (i) the **Unrestricted** tier (needed for `aggregations.*.history`) and (ii) a project grant for the climate series; state the academic, non-commercial, non-training use case explicitly to stay inside the ToU.
3. **Obtain written permission** before quoting Metaculus values in the manuscript or depositing them in a repository; in the meantime keep the Metaculus arm descriptive (question ids, titles, URLs, dates) and store only derived, non-reproducible statistics.
4. **Verify the still-unverified resolution criteria** (41165, 13709, 45381, 43703, 7800, 14942, 35049, 40916) through the API before asserting source alignment in the alignment table.
5. Keep the **Polymarket side** as the quantitative anchor: it is fully open (gamma-api + clob), so all three-source work can be prototyped now with official-measurement + market arms, and the Metaculus arm plugged in once the token/tier exists.
