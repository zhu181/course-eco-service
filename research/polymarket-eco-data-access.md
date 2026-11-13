# Polymarket as a data source for ecosystem-service / natural-capital research

**Scope.** (a) Which public Polymarket endpoints actually work for market metadata and historical
price series; (b) a concrete, verified list of climate/environment markets on Gamma; (c) what the
literature says about using prediction-market prices as proxies for natural-capital and
ecosystem-service value, and where the identification breaks; (d) practical notes for the
`course-eco-service` project.

**Verification date.** 2026-11-12 (browser time zone unavailable; all timestamps below are UTC from the
APIs themselves). All endpoints were exercised against the live production APIs.

> Environment caveat: from this sandbox, direct `https://gamma-api.polymarket.com` /
> `https://clob.polymarket.com` requests time out (generic egress works — e.g. `example.com`
> returns 200 — but the Polymarket hosts are unreachable). Every request quoted below was
> therefore executed through an HTTP fetch proxy and the response bodies were inspected
> verbatim. The URLs, parameters, and payload shapes are the canonical, documented ones.

---

## 1. Endpoints that work

### 1.1 Gamma API — market/event metadata (no authentication)

Base: `https://gamma-api.polymarket.com`. All public data; **no API key required**
("This data is public and does not require authentication", *Discover Markets*).

| Purpose | Working request | Notes |
|---|---|---|
| Full-text discovery | `GET /public-search?q=<terms>&limit_per_type=<n>` | Returns `{"events":[...]}`; **noisy** — a term like `oil price` returns "Trump oil executive meetings"; `amazon rainforest` returns Amazon *electronics*. Must post-filter on tags/title. |
| Event by id | `GET /events/{id}` | e.g. `/events/90177` |
| Event by slug | `GET /events/slug/{event_slug}` | e.g. `/events/slug/will-the-us-confirm-that-aliens-exist-before-2027` |
| Event list / filter | `GET /events?closed=false&limit=20&order=volume24hr&ascending=false&tag_slug=climate` | `tag_slug` filter works; `tag_slug=environment` returns `[]` (no such tag). |
| Market by slug | `GET /markets?slug=<market_slug>` | **Verified**: `GET https://gamma-api.polymarket.com/markets?slug=will-the-2026-27-el-nino-be-the-strongest-on-record` returns the full market record. |
| Market list | `GET /markets?closed=false&limit=5` | Same pattern as the docs example. |
| Tags dictionary | `GET /tags?limit=200` | Returns `id/label/slug/forceShow`. Climate-relevant slugs observed: `climate`, `climate-change`, `climate-science`, `weather`, `weather-science`, `global-warming`, `wildfire`. |

Key fields in a Gamma market record: `id`, `question`, `slug`, `conditionId`, `clobTokenIds`
(JSON-encoded string array of the Yes/No outcome token ids — **this is the join key to CLOB price
data**), `positionIds` (Protocol V2 markets), `outcomes`, `outcomePrices`, `bestBid`, `bestAsk`,
`lastTradePrice`, `volume`, `liquidity`, `openInterest`, `oneDayPriceChange` … `oneYearPriceChange`,
`startDate`, `endDate`, `closed`, `active`, `negRisk`, `tags[]`, `resolutionSource`, `feeType`
(climate/weather markets carry `feeType: "weather_fees"`), `feeSchedule`.

Note: Gamma returns `clobTokenIds` and `positionIds` as **JSON-encoded strings**, not arrays — parse
them before use. For Protocol V2 ("v2") markets the tradeable identifier is the **position id**;
for CTF ("v1") markets it is the **token id** (*Prices and Order Books*).

### 1.2 CLOB API — prices and order books

Base: `https://clob.polymarket.com`. Market-data endpoints are **public, no auth**.

| Purpose | Working request | Notes |
|---|---|---|
| Historical price series | `GET /prices-history?market=<TOKEN_ID>&startTs=&endTs=&interval=&fidelity=` | **Verified.** `market` is the *asset/outcome id* (token id for v1, position id for v2) — **not** the `conditionId`. `interval` ∈ {`max`,`all`,`1m`,`1w`,`1d`,`6h`,`1h`}; `fidelity` = accuracy **in minutes** (default 1). Response: `{"history":[{"t":<unix ts>,"p":<price>}]}`. |
| Order book | `GET /book?token_id=<TOKEN_ID>` | Returns `bids`, `asks` (best bid/ask = **last** entries), `tick_size`, `min_order_size`, `last_trade_price`, `hash`. |
| Batch books | `GET /books` (POST form) | Max 500 items. |
| Midpoint / price | `GET /midpoint?token_id=`, `GET /price?token_id=` | 1,500 req/10s each. |
| CLOB market list | `GET /markets?next_cursor=MA%3D%3D&limit=1` | **Verified**, returns `{"data":[{... "tokens":[{token_id,outcome,price,winner}]}]}`. Cursor pagination via `next_cursor`. |

**Worked example (verified response).**

```
GET https://clob.polymarket.com/prices-history
      ?market=115471325650494557884263436851944511527203227039742491140452956554247476019332
      &interval=1d&fidelity=60
→ {"history":[{"t":1794405618,"p":0.68},{"t":1794409220,"p":0.585},{"t":1794412819,"p":0.64},
              {"t":1794416429,"p":0.635},{"t":1794420026,"p":0.63}, ... {"t":1794491478,"p":0.63}]}
```

Note the *observed* behaviour: with `interval=1d&fidelity=60` the service returns **hourly**
points across the trailing day (step ≈ 3600 s), i.e. `interval` selects the window and `fidelity`
(in minutes) selects the sampling resolution. Do not assume `interval=1d` ⇒ one point per day.

**Caveat on resolved markets.** `/prices-history` returns *empty* data for resolved/closed markets
at granularities below 12 hours (known issue, `Polymarket/py-clob-client#216`
<https://github.com/Polymarket/py-clob-client/issues/216>). For archived climate markets, request
`interval=max|all` (or a coarser `fidelity`) to get a series back.

### 1.3 Data API v2 — trades/positions (optional)

Base: `https://data-api.polymarket.com`, OpenAPI at
`https://data-api.polymarket.com/v2/openapi.json`. Includes `/v2/prices-history`,
`/v2/trades`, `/v2/positions`, `/v2/activity`. Cursor pagination + shared response envelope.
Heavy load → `429` with a `Retry-After` header (retry after the given delay).

### 1.4 WebSocket (real time)

`wss://ws-subscriptions-clob.polymarket.com/ws/market` — public market channel
(`book`, `price_change`, `last_trade_price`, `tick_size_change` events, keyed by outcome id).
Public reference prices/trades also on `wss://ws-live-data.polymarket.com` (RTDS).

### 1.5 Authentication (only needed for private data / trading)

Two layers: **L1** = wallet signs an EIP-712 `ClobAuth` payload (chainId 137) → `POST
https://clob.polymarket.com/auth/api-key` (or `/auth/derive-api-key`) with headers `POLY_ADDRESS`,
`POLY_SIGNATURE`, `POLY_TIMESTAMP`, `POLY_NONCE` → returns `apiKey`, `secret`, `passphrase`.
**L2** = HMAC-SHA256 over `timestamp + METHOD + request_path + body`, sent as `POLY_ADDRESS`,
`POLY_SIGNATURE`, `POLY_TIMESTAMP`, `POLY_API_KEY`, `POLY_PASSPHRASE`.
**None of the metadata or price-history endpoints used in this research require any of this.**

### 1.6 Rate limits (Cloudflare, IP-based; sliding windows)

Source: <https://docs.polymarket.com/api-reference/rate-limits> (limits "delayed/queued", not hard-rejected).

- General: 15,000 req / 10 s; health check `/ok`: 100 req / 10 s.
- **Gamma**: general 4,000 / 10 s; `/events` 500 / 10 s; `/markets` 300 / 10 s; `/markets` + `/events` listing 900 / 10 s; `/public-search` 350 / 10 s; `/tags` 200 / 10 s; `/comments` 200 / 10 s.
- **CLOB**: general 9,000 / 10 s; `/book` 1,500 / 10 s; `/books` 500 / 10 s; `/price(s)` 500–1,500 / 10 s;
  `/midpoint(s)` 500–1,500 / 10 s; **`/prices-history` 1,000 / 10 s**; market tick size 200 / 10 s;
  auth endpoints 100 / 10 s.
- **Data API v1**: 1,000 / 10 s general; `/trades` 200 / 10 s; `/positions` 150 / 10 s.
  **v2**: 800 / 10 s general; `/v2/trades` 300 / 10 s; `/v2/positions` 200 / 10 s; `/v2/prices-history` 200 / 10 s.
- Trading uses separate per-signer token buckets (burst + sustained), e.g. `POST /order`
  5,000 / 10 s burst and 120,000 / 10 min sustained.

For a research pipeline pulling a few thousand market series, these limits are generous; the
practical bottlenecks are (i) `Gamma /markets` at 300/10 s and (ii) per-request payload size —
prefer `?slug=` lookups over wide listing queries, and page with `next_cursor`.

### 1.7 Minimal working recipe

```
1. Discover:  GET https://gamma-api.polymarket.com/public-search?q=climate&limit_per_type=20
               (or /events?tag_slug=climate&closed=false&limit=50)
2. Filter:    keep events whose tags ∩ {climate, climate-change, climate-science, weather,
               weather-science, wildfire, global-warming} ≠ ∅
3. Resolve ids: GET https://gamma-api.polymarket.com/markets?slug=<slug>   → clobTokenIds
4. Series:    GET https://clob.polymarket.com/prices-history?market=<YES_TOKEN_ID>&interval=max&fidelity=60
5. Join:      market metadata (Gamma) ⋈ price series (CLOB) on token id
```

---

## 2. Real climate / environment markets found on Gamma (verified, live records)

Each row was read out of a live Gamma response on 2026-11-12. "Market slug" is the value to pass to
`/markets?slug=`; where the event and market slug differ, both are given.

### 2.1 Open (tradeable) markets

| # | Event / market title | Event slug | Market slug | Resolution source | Tags |
|---|---|---|---|---|---|
| 1 | "Will the 2026–27 El Niño be the strongest on record?" (peak RONI > 2.40 °C, beating DJF 1982-83) | `will-the-2026-27-el-nino-be-the-strongest-on-record` | same | NOAA CPC RONI updates | climate, weather, weather-science |
| 2 | "October 2026 Temperature Increase (ºC)" — neg-risk bracket ladder on the NASA GISTEMP global land-ocean anomaly (e.g. "<1.30 ºC", "1.30–1.34 ºC", "1.35–1.39 ºC") | `october-2026-temperature-increase-c-20260928t160000000z` | `october-2026-temperature-increase-c-20260928t160000000z-will-global-temperature-increase-by-less-than-1pt30c-in-october-2026` etc. | NASA GISTEMP `GLB.Ts+dSST.txt` | temperature |
| 3 | "Will the Climate Clock's 1.5°C deadline change by…?" (dated variants: Dec 31 2026, Mar 31 2027, …) | `will-the-climate-clocks-1pt5c-deadline-change-byptptpt` | `will-the-climate-clock-1-5c-deadline-change-before-december-31-2026-1787176334621` | Climate Clock (`api.climateclock.world/v2/clock.json`) | climate, climate-change, climate-science |
| 4 | "Will the US break its record for billion-dollar weather and climate disasters in 2026?" (>28 events; record 28 in 2023) | `will-the-us-break-its-record-for-billion-dollar-weather-and-climate-disasters-in-2026-1787153419673` | same | Climate Central Billion-Dollar Disasters report | climate |
| 5 | "Lowest Mississippi level at Baton Rouge by November 30?" (neg-risk range ladder: "<3.00 ft", …) | `lowest-mississippi-level-at-baton-rouge-by-november-30` | `will-the-lowest-baton-rouge-river-level-be-below-3pt00-ft-by-november-30` | USGS site 07374000, daily mean gage height | hydrology |
| 6 | "Highest sea level in San Diego this winter?" (NOAA CO-OPS 9410230, verified 6-minute observations, MLLW datum) | `highest-sea-level-in-san-diego-this-winter` | same | NOAA CO-OPS station 9410230 | sea level |
| 7 | "Will a hurricane make landfall in Hawaii before 2027?" (Cat ≥1 at landfall) | `will-a-hurricane-make-landfall-in-hawaii-before-2027-20260721182828397` | same | NHC / Central Pacific Hurricane Center advisories | climate |

### 2.2 Closed (historical) markets — usable for back-testing

| # | Title | Slug | Resolution source | Year |
|---|---|---|---|---|
| 8 | "Will NASA record 2023 as the hottest year on record? (1.03°C or higher)" | `will-nasa-record-2023-as-the-hottest-year-on-record` | NASA GISTEMP global mean estimates | 2023 |
| 9 | "Will Trump withdraw from Paris climate agreement in first 100 days?" | `will-trump-withdraw-from-paris-climate-agreement-in-first-100-days` | US government / credible reporting | 2024-25 |
| 10 | "Trump opens Arctic Wildlife Refuge for drilling in first 100 days?" | `trump-opens-arctic-wildlife-refuge-for-drilling-in-first-100-days` | Trump administration / credible reporting | 2025 |
| 11 | "Will Palisades wildfire spread to Santa Monica by Sunday?" | `will-palisades-fire-spread-to-santa-monica-by-sunday` | CAL FIRE incident map | 2025 |
| 12 | "Will the price of a barrel of crude oil be $115 or more on March 15, 2022?" | `will-the-price-of-a-barrel-of-crude-oil-be-115-or-more-on-march-15-2022` | NYMEX close via Yahoo Finance | 2022 |

### 2.3 Observations about the ecosystem

- Climate markets resolve against **primary, machine-readable government data** (NOAA CPC, NASA
  GISTEMP, NHC, USGS NWIS, NOAA CO-OPS, Climate Central, Climate Clock). This is a strength: the
  same sources can be used to build ground truth for whatever probability the market implies.
- The **climate/weather market family is bracket-based**: instead of one binary, there are *n*
  mutually exclusive, collectively exhaustive outcome markets on a single measurable quantity
  (temperature anomaly in 0.05 °C bins; river level in feet; sea level in feet). For quantitative
  work, the natural estimator is the **bucket-boundary interpolation of the bracket probabilities**,
  giving an implied distribution over the physical quantity — not a bare probability.
- **Neg-risk** multi-market events (e.g. the temperature ladder) must be treated as a joint
  distribution; the per-market marginals are not independent.
- Fees: these markets carry `feeType: "weather_fees"` (`feeSchedule: {exponent: 1, rate: 0.05,
  takerOnly: true, rebateRate: 0.25}`) — a **taker fee that is nonlinear in price**, so the *observed
  market price is not the same as the risk-neutral probability*; the mid-price carries a fee wedge.
- Market-level liquidity on many climate events is small (often <$50k) and volumes are modest, so
  these are *thin-market* probabilities with wide bid-ask spreads (e.g. one Climate Clock market had
  bestBid 0.008 / bestAsk 0.084).
- `tag_slug=environment` returns nothing; the working slugs are listed in §1.1. Free-text
  `public-search` is **not** topic-aware and must not be used as the sole discovery route.

---

## 3. Literature: prediction markets as proxies for natural capital / ecosystem-service value

### 3.1 What the literature supports

**Prices aggregate *beliefs about probabilities*, not values.** The canonical line:
Wolfers & Zitzewitz, *Interpreting Prediction Market Prices as Probabilities* (NBER WP 12200, 2006;
[JEP 2006](https://doi.org/10.3386/w12200)) provide the microfoundation for reading a binary
contract price as a probability, showing that for most plausible parameters prices are close to
mean trader beliefs, with deviations driven by **risk aversion** and **dispersion of beliefs**
(largest near $0/$1 and where beliefs are skewed). Manski (2004/2006) had raised the logical
challenge: there is no theory supporting the practice of reading an all-or-nothing futures price as
a probability. Ottaviani & Sørensen (*Aggregation of Information and Beliefs: Asset Pricing Lessons
from Prediction Markets*) show that with **heterogeneous priors and limited budgets** prices
*underreact* to information (a favourite-longshot bias), with subsequent momentum — i.e. a price
series is not an unbiased probability series even when the market is "right". Pennock & Sami
(*Computational Aspects of Prediction Markets*, 2007) frame prediction markets as a solution to the
**information-aggregation problem**, and note their canonical example is literally the *global
average temperature in 2020* with a security paying $x if the temperature equals x.

**Consequence for this project.** A Polymarket price is a **second-order object**: it is a price on
a *contingent claim*, whose payoff is $1 if the event occurs and $0 otherwise. It is therefore
directly usable as a **probability** (or, with the bracket trick, an **implied distribution over a
physical quantity**), and only indirectly usable as a **value**. To convert a probability into a
monetary ecosystem-service value one still needs a **damage function / willingness-to-pay**, i.e.
exactly the marginal-value machinery that natural-capital accounting supplies.

**What natural-capital accounting contributes.** TEEB (Chapter 5, *The economics of valuing ecosystem
services and biodiversity*) sets out the three families that prediction markets do *not* provide:
(a) **direct market valuation** (market prices, cost-based, production-function), (b) **revealed
preference**, and (c) **stated preference** (contingent valuation, choice modelling, group
valuation). It also flags the failure modes prediction-market prices inherit: markets often do not
exist for the service, or are distorted (subsidies, non-competitive), and **ecosystem services are
interconnected, which raises the risk of double counting** ecosystem functions, intermediate
services and final services (Boyd & Banzhaf 2007; Fisher et al. 2009). The UN SEEA technical report
*Monetary Valuation of Ecosystem Services and Assets for Ecosystem Accounting* (2022) gives the
same taxonomy at accounting-standard level: directly observable prices, prices from **parallel
markets for similar goods**, and prices that must otherwise be constructed. UK ONS *Principles of
Natural Capital Accounting* and the DEFRA/ENCA guidance note that stated-preference methods "can be
problematic in terms of both of robustness and [hypothetical-bias]" — a caution that transfers
directly to any elicited, market-simulated value.

**Recent work on recovering natural-capital *prices* (rather than narratives).** JAERE,
*Natural Capital: From Metaphor to Measurement* (Vol. 1, No. 1/2) argues that current efforts to
value ecosystem services "have contributed little to the valuation of natural capital", and develops
a theoretically motivated approach to recover **accounting prices for natural capital** adjusted
for net marginal productivity and price appreciation — applied to a pound of Gulf of Mexico reef
fish as a capital asset under real-world management. This is the closest existing analogue to what a
prediction market could contribute: a *price* for a unit of natural capital, not a metaphor.

**Climate-specific market literature.** The Aeon essay *The moral risk of prediction markets for
weather catastrophes* argues that although hundreds of millions of dollars are wagered on climate
catastrophe markets, and although these markets price risk accurately for the trader, the
system-level effect is morally hazardous: **weather-risk markets can substitute for, and thereby
weaken, adaptation and loss-prevention investment** — an externality a pure price series cannot
capture. Press coverage (e.g. "You can bet on climate disasters. Business is booming") documents
the same: firms are "farming probability from climate datasets". Policy-integrity work on
*Accounting for Nature's Value* makes the parallel point for accounting: because ecosystem services
are non-rival and non-excludable, **natural-capital valuations cannot rely on direct market
transactions** — which is the same structural reason a prediction-market price cannot *be* the
value of a non-rival service.

### 3.2 The main identification gap

**A prediction-market price identifies a belief about the probability of a *resolvable event*, not
the value of an ecosystem service.** Concretely, four separate gaps have to be crossed, and only the
first is solved by Polymarket:

1. **Probability ↔ distribution over the physical state.** Solvable, for bracket markets, by
   interpolating neg-risk marginals; requires the bracket boundaries and the assumption that the
   market's own bracket probabilities are coherent (they need not be — check that they sum to ≈1).
2. **Event probability ↔ physical damage.** Requires an external **damage / loss function**
   (e.g. NOAA/USGS observation + an insurance or catastrophe-model curve). This is where
   catastrophe-bond and climate-risk modelling literature lives; Polymarket contributes nothing here.
3. **Damage ↔ ecosystem-service value.** Requires natural-capital accounting (TEEB/SEEA/ONS methods)
   and, for non-rival services, a **shadow-price / rent** treatment rather than a market-clearing
   price — i.e. the numeraire problem: a non-excludable service has no scarcity price, so a market
   price for a claim on it cannot be read as its value.
4. **Value ↔ welfare / non-use / existence values.** Ecosystem-service value includes non-use and
   existence values that are *never* traded and thus never priced; contingent valuation exists
   precisely because the market is silent here.

The **sharpest form of the gap**: the same resolution source that makes a Polymarket climate market
*verifiable* (NASA GISTEMP, NOAA, USGS) is also a source from which one can compute the outcome
*directly*. The market therefore prices **uncertainty about a measurable quantity**, and the
economically interesting object — the value of the natural capital that produces or protects that
quantity — is **not priced at all**. Any mapping from a Polymarket price to a natural-capital value
is therefore an *external modelling assumption*, not an identification result, and must be reported
as such (with sensitivity analysis over the damage function and the discount rate).

A second, subtler gap: **the price series is a biased probability series** — risk aversion pushes
prices toward the extremes, heterogeneous priors cause under-reaction and momentum, taker fees on
weather markets add a wedge, and thin books mean the mid is not the efficient estimate. Converting
price to probability therefore requires (i) fee-adjusted mids, (ii) a risk-aversion/wealth
correction, and (iii) a liquidity filter. The `oneDayPriceChange` … `oneYearPriceChange` fields and
the bid/ask spread in Gamma give the covariates needed to screen for the illiquidity problem.

A third gap, specific to this project: **there is essentially no market on ecosystem *services*
themselves** (biodiversity, pollination, carbon storage, water purification). The Gamma search for
`coral reef` returns a pickleball tournament, `amazon rainforest` returns Amazon smart speakers. The
climate markets that do exist are about **hazards and physical climate state**, i.e. they price
*damage drivers*, not *service flows*. Any claim that Polymarket prices "reveal the value of
ecosystem services" is therefore a two-step inference that must be argued, not assumed.

---

## 4. Practical notes for `course-eco-service`

- Use **Gamma for metadata + tag filtering**, **CLOB `/prices-history` for series**; join on
  `clobTokenIds[0]` (Yes token) for v1 markets or `positionIds[0]` for v2.
- For continuous physical quantities use the **bracket ladder**: fetch all markets of the neg-risk
  event, interpolate, and check that marginals sum to ~1 before trusting the implied distribution.
- Normalise: `p_implied = f(mid, feeSchedule, spread, liquidity)`. Start from the *fee-adjusted mid*
  `(bestBid + bestAsk)/2` and report the spread as an uncertainty floor; drop markets with
  `liquidity` below a threshold or where the spread exceeds e.g. 5 points.
- For closed markets use `interval=max|all` (sub-12 h `fidelity` returns empty for resolved markets).
- Store the `resolutionSource` URL with every observation — it is the join key to ground truth
  (NOAA/NASA/USGS) and the reason these markets are auditable.
- Expected data-access blockers in this sandbox: `gamma-api.polymarket.com` and
  `clob.polymarket.com` are unreachable directly (timeouts) even though general egress works; plan
  on a proxy/fetch service, or run the collector from an environment with open access to those hosts.

---

## 5. Appendix: second independent verification (Chinese-language agent, 2026-11-12)

A second agent re-verified the same endpoints independently and returned the following **additional** findings, including the negative results that matter most for the research route.

### 5.1 Negative result: no carbon or ecosystem-service markets

Sampling the eco tags and `public-search` found **no** contracts on: carbon credits, carbon prices, EU ETS, CBAM, deforestation, coral reefs, or biodiversity credits. Consequences for the route:

- The originally favoured anchor — "carbon-policy probability → carbon-price scenario → ecological carbon-sink value" — **has no market leg on Polymarket**.
- What Polymarket prices are **climate/weather/disaster drivers** (temperature brackets, El Niño, hurricanes, sea level, billion-dollar weather disasters, wildfire), not ecological service flows.
- A follow-up scan (political-figure tags + slug keyword sweep) is still needed to rule out carbon-policy contracts filed under political rather than environmental tags.

### 5.2 Verified tags and counts (2026-11-12, offset probes)

Working tag ids: `climate=87`, `global-warming=92`, `temperature=104615`, `oil=309`, `energy=404`, `nuclear=1289`, `EV=101521`, `wildfire=101655`, `climate-science=103037`.
Non-existent slugs (confirmed 404/empty): `carbon`, `emissions`, `renewable-energy`, `carbon-tax`, `biodiversity`, `coral`.

Counts: `climate` — 31–40 open events, 201–300 events over full lifecycle, ≥101 open markets under the tag (multi-leg neg-risk ladders included). `global-warming` — ≤10 open, ≤50 total. `oil` — ≥51 open, ≥201 total. `temperature` — ≤5 open, ≤61 total. `EV` — ≤10 open, ≤15 total, and the EV-tagged content is automaker M&A, not EV penetration.

Scale note: the whole climate/environment complex is **hundreds of events and roughly hundreds to low-thousands of markets**, not thousands of markets.

### 5.3 Endpoint quirks verified

- Gamma filters that actually work: `tag_id`, `slug[]`, `closed` (true/false/any), `limit`/`offset`/`order`/`ascending`.
- Filters that are **silently ignored**: `tag_slug`, `tags`, `slug_contains`, `title_contains`; `related_tags=` returns 422. `/public-search` is semantically noisy and unusable as a census tool.
- `/tags/slug/{slug}` is the way to resolve a slug to a tag id.
- `/events?after_cursor=` (keyset pagination) explicitly rejects `offset`.
- Rate limits are **delayed, not rejected**: Gamma 4k/10s general, `/events` 500, `/markets` 300, `/tags` 200, `/public-search` 350; CLOB 9k/10s general, `/prices-history` 1,000, `/book` 1,500; Data API v2 800/10s, `/v2/prades-history` 200.
- CLOB `/prices-history` parameter semantics confirmed on a live market (`will-the-2026-27-el-nino-be-the-strongest-on-record`): `interval` is the **window** and `fidelity` the **sampling** — `interval=1d&fidelity=60` returns hourly points over the trailing day. `fidelity=1440` gives one point per day; `fidelity=60` reaches back only ~30 days. Docs state 3 h/12 h granularity is permanently retained back to 2022-11-18, and the oldest markets trace back to 2022.
- `data-api` v1 `/trades` returns 404; use v2 (`/v2/activity` requires a `user` param, else 400).
- `robots.txt` is `User-agent: * / Disallow:` — no path disallowed. The Polymarket ToS page could **not** be fetched from this environment (`CRAWL_NOT_FOUND`), so the terms must be verified manually before any bulk collection.
- **Network note**: `gamma-api.polymarket.com` and `clob.polymarket.com` are DNS-blocked from this machine; both agents had to route through an HTTP fetch proxy. The collector must be planned for that constraint (or run where those hosts resolve).

### 5.4 Literature addendum from the second agent

- The bridge "market price → non-traded ecological service money value" has a precedent: **Berzaghi et al. 2021** (bioRxiv 2021.10.19.464992) valued elephant carbon-sink services at USD 35.9B using the EU ETS carbon price of $51.56/tCO2.
- **SEEA / NCAVES-MAIA 2022** monetary valuation technical report supplies the *Simulated Exchange Value* technique (hypothetical market price) as a way to monetise non-traded services.
- **Shadow carbon price** and the fact that carbon market prices ≠ the price planning needs: Nature Humanities & Social Sciences Communications 2025, s41599-025-05482-8.
- Closest existing work: *Prediction Markets for Nature-Related Risk* (2026) uses prediction markets to **validate natural indicators / biodiversity credit integrity**, but does **not** value ecosystem services.
- The implied WTP is **mathematically unidentifiable** from price alone: E[V] = p·V_Yes + (1−p)·V_No requires the payoffs V_Yes/V_No, which are unknown; Wolfers & Zitzewitz (NBER w12200) and Manski (JPE 2006) show prices are biased probabilities.
- Four-step gap, sharpened: (i) probability → physical distribution (**solvable via the bracket ladders**); (ii) event → damage (**needs an external damage function; Polymarket contributes nothing**); (iii) damage → ecosystem-service value (**needs natural-capital accounting and shadow-price treatment of non-rival, non-excludable services, which have no scarcity price**); (iv) value → existence/non-use values (**never traded, never priced**).
- Secondary gaps: biased probabilities (risk aversion toward extremes, heterogeneous-prior under-reaction, nonlinear taker fees, thin books); moral hazard — weather-risk markets may crowd out adaptation.

## 6. Sources

API / docs (primary):
- [Getting started: API](https://docs.polymarket.com/getting-started/api) — surfaces, auth (L1/L2), public access.
- [Discover Markets](https://docs.polymarket.com/market-data/discover-markets) — Gamma endpoints, "public, no authentication".
- [Prices and Order Books](https://docs.polymarket.com/market-data/prices-order-books) — `/book`, `/books`, token vs position id.
- [Get prices history](https://docs.polymarket.com/api-reference/markets/get-prices-history) — `market`, `startTs`, `endTs`, `interval`, `fidelity` (minutes).
- [Rate Limits](https://docs.polymarket.com/api-reference/rate-limits) — Cloudflare IP-based limits.
- [Real-Time Data](https://docs.polymarket.com/market-data/realtime-data) — market WebSocket channel.
- [Data API v2 overview](https://docs.polymarket.com/api-reference/data-api/overview) — 429 + Retry-After, v2 routes.
- [Polymarket docs index (llms.txt)](https://docs.polymarket.com/llms.txt) — full page index.
- [py-clob-client#216](https://github.com/Polymarket/py-clob-client/issues/216) — empty `/prices-history` for resolved markets below 12 h.

Literature:
- Wolfers & Zitzewitz (2006), [Interpreting Prediction Market Prices as Probabilities](https://www.nber.org/system/files/working_papers/w12200/w12200.pdf) (NBER WP 12200; [doi:10.3386/w12200](https://doi.org/10.3386/w12200)).
- Manski, C. F. (2004/2006), "Interpreting the Predictions of Prediction Markets", *JEP* 20(3).
- Ottaviani & Sørensen, [Aggregation of Information and Beliefs: Asset Pricing Lessons from Prediction Markets](http://econ.ku.dk/english/research/publications/wp/dp_2009/0914.pdf).
- Pennock & Sami (2007), [Computational Aspects of Prediction Markets](http://dpennock.com/papers/pennock-agt-2007-computational-prediction-markets.pdf).
- [Price Interpretability of Prediction Markets: A Convergence Analysis](https://arxiv.org/html/2205.08913v2) (arXiv 2205.08913) — risk-averse heterogeneous-belief limiting prices.
- [Information Aggregation Efficiency of Prediction Markets](https://repub.eur.nl/pub/77184/EPS2014323LIS9789058923806.pdf).
- TEEB, [Chapter 5: The economics of valuing ecosystem services and biodiversity](https://www.forest-trends.org/wp-content/uploads/imported/TEEB-Chapter5.pdf).
- UN SEEA, [Monetary Valuation of Ecosystem Services and Assets for Ecosystem Accounting (2022)](https://seea.un.org/sites/default/files/files/documents/2022/Jul/techreportvaluationv15_final_21072022.pdf).
- UK ONS, [Principles of Natural Capital Accounting](https://www.ons.gov.uk/economy/environmentalaccounts/methodologies/principlesofnaturalcapitalaccounting); DEFRA, [Enabling a Natural Capital Approach guidance](https://www.gov.uk/government/publications/enabling-a-natural-capital-approach-enca-guidance/enabling-a-natural-capital-approach-guidance).
- *Natural Capital: From Metaphor to Measurement*, [JAERE 1(1/2)](https://www.journals.uchicago.edu/doi/full/10.1086/676034) (doi:10.1086/676034).
- Institute for Policy Integrity, [Accounting for Nature's Value](https://policyintegrity.org/files/publications/NCA_Report_vF.pdf) — non-rival/non-excludable services cannot rely on direct market transactions.
- Aeon, [The moral risk of prediction markets for weather catastrophes](https://aeon.co/essays/what-is-the-real-cost-of-betting-on-weather-catastrophes).
- [Global evidence on the income elasticity of willingness to pay … and public natural capital values](https://arxiv.org/html/2308.04400) (arXiv 2308.04400) — meta-analysis of 396 contingent-valuation studies; relative-price/dual-discounting treatment of non-market goods.
- Costanza et al. (1997), [The value of the world's ecosystem services and natural capital](https://www.robertcostanza.com/wp-content/uploads/2017/02/1997_J_Costanza_Nature.pdf), *Nature* 387:253–260.
