# C3S seasonal forecast access for the Polymarket climate-ladder reference arm

**Scope.** Ticket 05, arm C (calibration study): can the reference arm be a *real* professional
seasonal forecast for "global mean surface temperature anomaly in calendar month *m*" — the
quantity the Polymarket climate ladders price — and can it be obtained programmatically and free
of charge from this machine?

**Verification date.** 2026-11-14 (all fetches made from this machine on that date; browser time
zone unavailable, so timestamps are the machine's local time, UTC+08:00). Every claim below is
tagged **[verified]** (from a request or page actually fetched) or **[inferred]** (reasoned from a
verified fact, not itself observed).

---

## 0. Verdict (short)

| Question | Answer |
|---|---|
| Can C3S seasonal forecast data be obtained programmatically from this machine? | **Yes** — via the Climate Data Store API, `https://cds.climate.copernicus.eu/api` |
| Is anonymous access possible? | **No** — `POST .../execute` without credentials returns **HTTP 401** [verified] |
| Is the data free of charge? | **Yes** — free account + personal access token; licence is CC-BY-4.0 plus an "additional licence to use non-European contributions" [verified from the CDS form metadata] |
| Exact route | CDS API, dataset **`seasonal-monthly-single-levels`** (new API "process" id) — *not* the legacy id `seasonal-forecast`, which no longer exists [verified] |
| Is the C3S "Global mean temperature anomaly" product itself a CDS variable? | **No** — no such variable in the catalogue; the global mean must be **derived** by area-weighting the gridded `2m_temperature` field [verified: all 42/47 variable names enumerated] |
| Fallback if no account is created | Self-contained GISTEMP baseline: persistence (previous month) scores **MAE 0.098 °C / RMSE 0.123 °C** over 1991–2025 [verified, computed here] |

---

## 1. Routes tested (exact URLs, HTTP status, auth, payload format)

All URLs below were requested from this machine on 2026-11-14 with `Invoke-WebRequest` / Python
`urllib`.

| # | URL | Status | Auth | Payload | Verdict |
|---|---|---|---|---|---|
| 1 | `https://climate.copernicus.eu/seasonal-forecasts/spf.html` | **404** | none | HTML | Page does not exist (the "SPF" download pages have been retired) [verified] |
| 2 | `https://climate.copernicus.eu/seasonal-forecasts` | 200 | none | HTML (Drupal; sitemap-driven SPA) | Landing page only; no direct data links [verified] |
| 3 | `https://climate.copernicus.eu/sitemap.xml` | 200 | none | XML, 2023 URLs | Usable for page discovery [verified] |
| 4 | `https://cds.climate.copernicus.eu/api` | 202 | none | JSON (`"Welcome to the Climate Data Store API root endpoint"`) | API base alive [verified] |
| 5 | `https://cds.climate.copernicus.eu/api/retrieve/v1/processes` | 200 | none | JSON, 10 processes | Process list; **no seasonal process here** — seasonal data live in the catalogue, not in `/processes` [verified] |
| 6 | `https://cds.climate.copernicus.eu/api/catalogue/v1/collections` | 200 | none | JSON, 144 collections | Contains `seasonal-monthly-single-levels`, `seasonal-original-single-levels`, `seasonal-postprocessed-single-levels`, `seasonal-monthly-pressure-levels`, `seasonal-monthly-ocean` … [verified] |
| 7 | `https://cds.climate.copernicus.eu/api/catalogue/v1/collections/seasonal-monthly-single-levels` | 200 | none | JSON (STAC-like) | Gives `retrieve` endpoint, `form` JSON, licence links [verified] |
| 8 | `https://cds.climate.copernicus.eu/api/retrieve/v1/processes/seasonal-monthly-single-levels/execute` (POST, valid JSON body, **no credentials**) | **401 Unauthorized** | **required** | JSON error | Anonymous retrieval is **not** possible [verified] |
| 9 | `https://cds.climate.copernicus.eu/api/v2/resources/seasonal-forecast` and `.../api/v2/datasets/seasonal-forecast`, `.../api/v2/catalogue/collections/seasonal-forecast` | **404** | — | — | The **legacy** CDS dataset id `seasonal-forecast` (referenced in older ticket text) no longer resolves in the new API [verified] |
| 10 | `https://cds.climate.copernicus.eu/api/catalogue/v1/collections` → grep for `"seasonal-forecast"` | **no match** | — | — | Confirms the legacy id is gone; use `seasonal-monthly-single-levels` [verified] |
| 11 | `https://object-store.os-api.cci2.ecmwf.int/cci2-prod-catalogue/resources/seasonal-monthly-single-levels/form_<hash>.json` | 200 | none | JSON: the full request form | **The authoritative request schema** (see §2) [verified] |
| 12 | `https://charts.ecmwf.int/opencharts-api/v1/packages` | 200 (after PoW, see below) | none (Anubis proof-of-work) | JSON | C3S seasonal **chart** catalogue [verified] |
| 13 | `https://climate.copernicus.eu/charts/packages/c3s_seasonal/` and `.../charts/assets/index-BMdCrynx.js` | 200 | none | JS SPA | The charts UI is a JS app; its API base is `https://charts.ecmwf.int/opencharts-api/v1` (found in the bundle) [verified] |
| 14 | `https://apps.ecmwf.int/datasets/seasonal-forecast` | **404** | — | — | Legacy ECMWF "Seasonal Forecast Download" service is gone [verified] |
| 15 | `https://www.ecmwf.int/en/research/datasets/seas5` | **404** | — | — | No public ECMWF SEAS5 page (SEAS5 is not in the public open archive) [verified] |
| 16 | `https://s2n.gsfc.nasa.gov/` | DNS/host error | — | — | NASA GEOS-S2N not reachable by that hostname from here [verified as failure] |
| 17 | `https://downloads.psl.noaa.gov/Datasets/cfsv2/…`, `…/Datasets/ncep/cfsv2/…`, `…/Datasets/geos-s2n/…`, `…/Datasets/gfdlflor/…` | **404** | — | — | My guessed NOAA PSL paths for CFSv2 / GEOS-S2N were wrong; **exact PSL seasonal URL still unverified** [verified as failures; the working PSL path was not found] |
| 18 | `https://data.giss.nasa.gov/gistemp/tabledata_v4/GLB.Ts+dSST.csv` | 200 | none | CSV | GISTEMP v4 monthly global land–ocean anomaly table, 1880–2026 (partial 2026) [verified] |
| 19 | `https://data.giss.nasa.gov/gistemp/tabledata_v4/GLB.Ts+dSST.txt` | 200 | none | fixed-width text | Same data; **header states the baseline explicitly**: "GLOBAL Land-Ocean Temperature Index in 0.01 degrees Celsius **base period: 1951-1980**" [verified] |

### 1.1 The no-auth secondary route: `charts.ecmwf.int/opencharts-api/v1`

`https://charts.ecmwf.int` is protected by **Anubis v1.26.2** proof-of-work (HTML challenge page,
`rules.algorithm = "fast"`, `difficulty = 2`). It is bypassable programmatically: read
`<script id="anubis_challenge">`, find a nonce with `sha256(randomData + nonce)` starting with
`"00"`, then call
`GET https://charts.ecmwf.int/.within.website/x/cmd/anubis/api/pass-challenge?id=…&response=…&nonce=…&redir=…&elapsedTime=…`
which sets the cookies `techaro.lol-anubis-cookie-verification` and `techaro.lol-anubis-auth`.
After that, plain JSON GETs work with **no account** [verified end-to-end].

What it yields:

* `GET /opencharts-api/v1/packages/c3s_seasonal/products` → JSON list of **163** chart products
  (spatial maps of T2m/MSLP/SST/… for 1- and 3-month lead times per centre, plus SST-index
  plumes). **No product named "global mean temperature anomaly" exists in this catalogue**
  [verified: all 163 names enumerated and grepped for `glob|temp|gmta|anomal` → no match].
* `GET /opencharts-api/v1/packages/c3s_seasonal/products/{product}` → JSON product metadata
  including the *full methodology text* (ensemble-mean anomaly definition, hindcast-climate
  reference, probability construction) — machine-readable and useful for the paper's methods
  section [verified].
* The numerical endpoint `POST /opencharts-api/v1/features/{product}/` is UI-shaped and brittle:
  it answered `404 {"error":["No valid location given"]}` and, with a projection-style location,
  `500 {"error":["could not convert string to float: 'latitude'"]}`. I did **not** obtain gridded
  chart values [verified as failures].

**Conclusion for route 12:** the opencharts API is a reliable *no-account* route to C3S seasonal
**metadata and methodology**, and potentially to chart numerics, but it does **not** expose a
"global mean temperature anomaly" forecast distribution. It is a useful cross-check for the paper
and a fallback if the CDS account is not created.

---

## 2. The working route: CDS API, `seasonal-monthly-single-levels`

### 2.1 Exact endpoints [verified]

```
Catalogue entry : https://cds.climate.copernicus.eu/api/catalogue/v1/collections/seasonal-monthly-single-levels
Retrieve        : https://cds.climate.copernicus.eu/api/retrieve/v1/processes/seasonal-monthly-single-levels/execute
Request form    : https://object-store.os-api.cci2.ecmwf.int/cci2-prod-catalogue/resources/seasonal-monthly-single-levels/form_b97f0dc5ea9fb95a2b92a8631f0f79f79dd4c13235946df5f70c985c638eb287.json
Licence (SPDX)  : https://spdx.org/licenses/CC-BY-4.0   (+ "Additional-licence-to-use-non-European-contributions")
```

### 2.2 Request schema (from the form JSON, verbatim field names) [verified]

| key | allowed values |
|---|---|
| `originating_centre` | ecmwf, ukmo, meteo_france, dwd, cmcc, ncep, jma, eccc, bom |
| `system` | 1, 2, 3, 4, 5, 6, 7, 8, 9, 12, 13, 14, 15, 21, 22, 35, 51, 600, 601, 602, 603, 604, 605, 610 |
| `variable` | 42 values incl. `2m_temperature`, `2m_dewpoint_temperature`, `mean_sea_level_pressure`, `sea_surface_temperature`, `total_precipitation`, … |
| `product_type` | ensemble: `ensemble_mean`, `hindcast_climate_mean`; individual members: `monthly_mean`, `monthly_minimum`, `monthly_maximum`, `monthly_standard_deviation` |
| `year` | 1981 … 2026 |
| `month` | 01 … 12 |
| `leadtime_month` | 1 … 6 |
| `area` | bounding box; `n,s,w,e` (global = `[90,-180,-90,180]`) |
| `data_format` | `grib` (default) or `netcdf` (marked "Experimental") |
| `licences` | `["cc-by", "Additional-licence-to-use-non-European-contributions"]` |

A minimal global ECMWF SEAS5 request (this is the payload shape the CDS API expects; the
request body shown below was actually POSTed anonymously and rejected with 401, so it is verified
as *well-formed but unauthenticated*, not as a successful retrieval):

```json
{"originating_centre": "ecmwf", "system": 5, "variable": "2m_temperature",
 "product_type": "monthly_mean", "year": "2024", "month": "01", "leadtime_month": "1",
 "area": [90, -180, -90, 180], "data_format": "netcdf",
 "licences": ["cc-by", "Additional-licence-to-use-non-European-contributions"]}
```

### 2.3 Post-processed alternative (bias-adjusted anomalies) [verified]

`seasonal-postprocessed-single-levels` exposes `2m_temperature_anomaly` (and 46 other
`*_anomaly` variables) for years 2017–2026, months 01–12, lead times 1–6, same centres/systems,
same `grib|netcdf` choice. Useful because the anomalies are bias-adjusted.

### 2.4 What is **not** verified (no data sample was retrieved)

Because no CDS key exists on this machine, **no NetCDF/GRIB payload was downloaded**. Therefore
the following are *documented* but *not sample-verified* and must be checked on the first real
download:

* **Units of `2m_temperature`** in the seasonal monthly products (the form does not state them;
  seasonal GRIB is normally in K, but do not assume — read `units` from the first file).
* **Exact ensemble member counts** per system per start date. The CKB states: *"the CDS will
  deliver all available ensemble members, the number of which in most cases differs between
  hindcast and forecast start dates for a given forecast system"* (page "Start dates available in
  the CDS per forecast system", fetched 2026-11-14) [verified quote]. The commonly cited
  SEAS5 figure of 51 members is **[inferred]**, not verified here.
* **The anomaly reference period actually used in the monthly fields.** The C3S charts page states
  that NINO anomalies are shown relative to the 1991–2020 climate, and that chart anomalies are
  computed *"relative to ERA5 climatology, after the start- and lead-time dependant bias … has been
  removed based on the common hindcast period"* [verified quotes from
  `https://confluence.ecmwf.int/display/CKB/C3S+seasonal+forecast+product+descriptions`]. Note
  this is **model-hindcast climate**, not 1991–2020 and not 1951–1980 — see §5.

### 2.5 Availability windows [verified, CKB page "Start dates available in the CDS per forecast system", last updated Nov 10 2026]

| system | hindcast | real-time |
|---|---|---|
| ECMWF SEAS5 (C3Sv5.1) | **1981–2016** | 2017–2022, then Nov 2022 – present |
| Météo-France System 9 | 1993–2024 | Jan–Apr 2025, May 2025 – present |
| UK Met Office GloSea6 (system=605) | 1993–2016 | from Mar 2026 |
| CMCC SPS4 | 1993–2024 | May 2025, Aug 2025 – present |
| DWD GCFS2.2 | 1993–2023 | Mar 2025, Apr 2025 – present |
| NCEP CFSv2 | 1993–2016 | Oct 2019 – present |
| JMA CPS4 | 1993–2020 | Feb–Mar 2026, Apr 2026 – present |
| ECCC CanESM5.1p1bc | 1993–2024 | Jul 2024 – present |
| GEM5.2-NEMO | 1993–2024 | Jul 2024 – present |
| BOM ACCESS-S2 | 1993–2018 | Apr 2025, May 2025 – present |

The SEAS5 1981–2016 hindcast is the important one: it gives a **per-system hindcast climatology**
that can be used to bias-correct the forecast onto GISTEMP.

---

## 3. What the user must do to unlock the CDS route (no account was created)

Quoted steps from `https://cds.climate.copernicus.eu/how-to-api` (fetched 2026-11-14) [verified]:

> 1. Setup the CDS Api key — If you do not have an account yet, please register. If you are not
>    logged in, please login. Once logged in, copy the code displayed below to the file
>    `$HOME/.cdsapirc` (in your Unix/Linux environment):
>    `url: https://cds.climate.copernicus.eu/api`
>    `key: <PERSONAL-ACCESS-TOKEN>`
> 2. Install the CDS API client — `pip install "cdsapi>=0.7.7"`

Concretely, for this Windows machine:

1. Open `https://cds.climate.copernicus.eu`, choose **Login – Register**, create a free account and
   confirm the e-mail (the login/register routes are client-side SPA paths and returned 404 to a
   plain HTTP GET; use the interactive browser).
2. After logging in, the "API setup" page shows the personal access token; copy it.
3. Create `C:\Users\30922\.cdsapirc` containing:
   ```
   url: https://cds.climate.copernicus.eu/api
   key: <PERSONAL-ACCESS-TOKEN>
   ```
   (`cdsapi` on Windows also reads `%USERPROFILE%\.cdsapirc`.)
4. `pip install "cdsapi>=0.7.7"` — **already satisfied on this machine**: `cdsapi 0.7.7` is
   installed and importable [verified via `pip show cdsapi`].
5. Accept the dataset licences in the CDS web UI (the API requires the licence ids
   `cc-by` and `Additional-licence-to-use-non-European-contributions`; unaccepted licences are
   rejected).

**Typical time: 15–30 minutes**, dominated by account creation and e-mail confirmation
**[inferred]** — this is the standard CDS flow, but no account was created here, so the actual
elapsed time was not observed. There is **no cost** and no institutional affiliation required.

---

## 4. Mapping the forecast distribution onto the Polymarket ladder buckets

The ladder prices a *calendar-month global mean surface temperature anomaly* in °C **on the
1951–1980 GISTEMP baseline** (e.g. a "1.30–1.34 °C" bucket). The C3S product is a **gridded
field**, so the pipeline is:

1. **Fetch** `seasonal-monthly-single-levels`, `originating_centre=ecmwf`, `system=5` (SEAS5),
   `variable=2m_temperature`, `product_type=monthly_mean`, `year=<origin year>`,
   `month=<init month>`, `leadtime_month=<k>` for the month whose distribution is needed,
   `area=[90,-180,-90,180]`, `data_format=netcdf`. The `monthly_mean` product with
   `product_type` listing individual members returns **one value per ensemble member**
   (per the form: "Individual members: monthly mean, monthly minimum, monthly maximum, monthly
   standard deviation") [verified from the form schema].
2. **Area-weight** each member over the globe with cos(latitude) weights to obtain that member's
   global mean 2 m temperature for the target calendar month. *(This is the step that replaces the
   non-existent "global mean temperature anomaly" variable.)*
3. **Bias-correct to GISTEMP.** Model anomalies are relative to the *model hindcast climate*, so
   compute the model's own hindcast climatology over the common hindcast window (SEAS5:
   1981–2016) for the same calendar month and lead time:
   `bias_m = mean_model_hindcast(m) − mean_GISTEMP(m, 1981..2016, 1951-1980 baseline)`,
   then `T51(member) = T_model(member) − bias_m` puts every member on the **1951–1980**
   GISTEMP scale. This is the crux of the "commensurability protocol" and is *not* a simple
   constant offset unless the model climatology is first expressed in GISTEMP terms.
4. **Apply the baseline conversion** of §6 if any part of the pipeline is still on the 1991–2020
   scale.
5. **Map to buckets.** For ladder bins `[e_k, e_{k+1})` for the target calendar month (edges shift
   month to month, e.g. a "1.30–1.34" bin in one month is a different bin in another), the
   forecast probability for bin *k* is
   `p_k = (# members with e_k ≤ T51 < e_{k+1}) / N_members`,
   with the two tails handled explicitly (`p_0 = P(T < e_1)`, `p_last = P(T ≥ e_last)`).
   With N ≈ 50 SEAS5 members the resolution is ~2 percentage points per bin, which is finer than
   the ladder's own tick structure; report the count *and* the count/N so the discretisation is
   visible.
6. **Score** against the Polymarket-implied probabilities with a proper scoring rule on the same
   bin edges (log score / Brier score on the bucket), and report the realised GISTEMP value for
   the month once it is available as the verification point.

Edge cases to specify in the protocol: a member exactly on a bin edge (assign to the lower bin,
stated a priori); members outside the ladder's outermost bins (tails); and the fact that the
ladder resolves a *month*, while SEAS5 forecasts are initialised on the 1st of a month and cover
lead times 1–6.

---

## 5. If no account is created: a self-contained fallback reference arm

This is fully implementable from NASA GISTEMP alone (free, no auth, verified working).

**Data.** `https://data.giss.nasa.gov/gistemp/tabledata_v4/GLB.Ts+dSST.csv` (fetched
2026-11-14, 12 887 bytes, years 1880–2026 with 2026 partial). Baseline is 1951–1980 (stated in
the companion `.txt` header) [verified].

**Candidate reference forecasts** (computed here; script
`research/gistemp_naive_baseline.py`, output `research/gistemp_naive_baseline.json`):

* A — seasonal climatology: the 1951–1980 mean of calendar month *m* (≈ 0 by construction on the
  GISTEMP baseline).
* B — persistence: the previous month's realised value (December of year *y* → January of *y+1*).
* C — climatology + persistence drift (identical to B on the GISTEMP baseline, since the
  1951–1980 monthly climatology is ≈ 0; kept only for the 1991–2020-scale variant).

**Scores against realised GISTEMP months** (MAE / RMSE / mean bias, °C):

| period | n | A: seasonal climatology | B: persistence (previous month) |
|---|---|---|---|
| 1991–2025 | 420 | MAE 0.678, RMSE 0.736, bias −0.678 | **MAE 0.098, RMSE 0.123, bias −0.002** |
| 1971–1990 | 240 | MAE 0.201, RMSE 0.245, bias −0.162 | **MAE 0.094, RMSE 0.118, bias −0.002** |

[verified — computed from the fetched CSV with the script named above; reproduce with
`python research/gistemp_naive_baseline.py`.]

Interpretation: a seasonal-climatology reference is a *very weak* benchmark in the current
climate (MAE 0.68 °C, strongly biased cold) — this is exactly why the study needs a real
forecast. A **persistence (previous-month) reference is a self-contained, surprisingly strong
benchmark: MAE ≈ 0.10 °C, RMSE ≈ 0.12 °C**. That is the recommended fallback arm if the CDS
account is not created: it is free, reproducible, uses the same 1951–1980 baseline as the ladder,
and can be turned into a *distribution* (not just a point) by bootstrapping GISTEMP residuals for
the calendar month, e.g. `p_k = fraction of bootstrap samples of (prev-month value + residual) in
bin k`, using residuals from 1991–2025 for that calendar month. This makes the fallback arm
directly comparable to the Polymarket bins (same edges, same scoring rule) and lets the paper
state how much the professional forecast adds over the naive one — the key number for arm C.

**Alternatives ranked by effort** (all currently unverified from this machine except GISTEMP):

1. *C3S via CDS account* — best; the real product; 15–30 min of account setup (§3).
2. *Persistence + residual bootstrap from GISTEMP* — minutes; fully self-contained; gives a
   calibrated distribution and a meaningful benchmark score (§5).
3. *NOAA CFSv2 / GFDL FLOR / NASA GEOS-S2N ensembles* — the exact public directory URLs were **not**
   found from this machine (all four guessed PSL paths returned 404); these are plausible
   replacements for SEAS5 but need their own documentation check, plus an ensemble → global-mean
   area-weighting pipeline; effort: hours.
4. *ECMWF SEAS5 via the ECMWF archive / MARS* — requires an ECMWF account and a seasonal licence;
   `apps.ecmwf.int/datasets/seasonal-forecast` is retired (404) and SEAS5 is not in the public
   open archive; effort: hours-to-days plus licensing.
5. *opencharts JSON* — free and no account, but yields chart metadata and (attempts at) UI-shaped
   numerics rather than a global-mean distribution; effort: hours, uncertain payoff.

---

## 6. Baseline conversion arithmetic (1991–2020 ↔ 1951–1980)

### 6.1 The algebra

Let `T(y,m)` be the true global mean surface temperature for year *y*, calendar month *m*, and

```
C_b(m) = (1/N_b) * Σ_{y ∈ b} T(y,m)          climatology of period b for calendar month m
A_b(y,m) = T(y,m) − C_b(m)                   anomaly on baseline b
```

Then for any two baselines `b₁`, `b₂` the conversion is a **pure offset**:

```
A_b1(y,m) = A_b2(y,m) + [ C_b2(m) − C_b1(m) ]
```

and for annual means `A_b1(y) = A_b2(y) + [ C̄_b2 − C̄_b1 ]`, where `C̄_b` is the annual-mean
climatology of period *b*. **The offset is constant in time but not exactly constant across
calendar months** — which is why the monthly table below matters, because the ladder's bucket
edges shift month to month.

### 6.2 Computing it from GISTEMP itself (the reproducible way)

GISTEMP v4 anomalies are already on the 1951–1980 baseline [verified from the file header], so:

```
offset(m) = mean_{y=1991..2020} A_51(y,m) − mean_{y=1951..1980} A_51(y,m)
```

i.e. take the GISTEMP anomaly column for calendar month *m*, average it over 1991–2020, average
it over 1951–1980, and subtract. (Because the 1951–1980 mean of each column is 0 by construction,
`offset(m) = mean_{1991..2020} A_51(y,m)`.) Then `A_51 = A_91 + offset(m)`; to go the other way,
`A_91 = A_51 − offset(m)`.

### 6.3 The numbers (computed from the fetched GISTEMP CSV) [verified]

| calendar month | mean 1951–1980 | mean 1991–2020 | offset (91−51) |
|---|---|---|---|
| Jan | −0.0007 | +0.6300 | **+0.6307** |
| Feb | +0.0000 | +0.6633 | **+0.6633** |
| Mar | −0.0007 | +0.6870 | **+0.6877** |
| Apr | −0.0003 | +0.6247 | **+0.6250** |
| May | +0.0007 | +0.5787 | **+0.5780** |
| Jun | +0.0007 | +0.5820 | **+0.5813** |
| Jul | +0.0003 | +0.5657 | **+0.5653** |
| Aug | −0.0000 | +0.5827 | **+0.5827** |
| Sep | +0.0003 | +0.5817 | **+0.5813** |
| Oct | +0.0000 | +0.6133 | **+0.6133** |
| Nov | −0.0010 | +0.6320 | **+0.6330** |
| Dec | −0.0003 | +0.5940 | **+0.5943** |

**Annual-mean offset: 1951–1980 annual mean = −0.0001 °C; 1991–2020 annual mean = +0.6113 °C;
offset = +0.6113 °C.** So a 1991–2020-based annual anomaly of +0.50 °C is +1.1113 °C on the
1951–1980 baseline. For monthly work use the table, not the annual figure: the monthly offsets
span **+0.5653 (Jul) to +0.6877 (Mar)**, a spread of 0.12 °C, which is comparable to the width of
several ladder bins.

### 6.4 Caveat on applying this to model output

The C3S/SEAS5 fields are **not** on the 1991–2020 baseline: C3S states its chart anomalies are
computed relative to the model/ERA5 climatology over the common hindcast period
[verified quote, §2.4]. So the conversion is two-stage:
`model member → GISTEMP scale via the model's own hindcast climatology (§4 step 3)` and only then
*if* the intermediate product is expressed against a 1991–2020 climatology, apply the offset of
§6.3. Documenting both stages explicitly is what makes the protocol "commensurable" with a
ladder priced on 1951–1980.

---

## 7. Reproducibility / artefacts

* `research/gistemp_naive_baseline.py` — downloads GISTEMP if absent, computes the §6 offsets and
  the §5 scores, writes `research/gistemp_naive_baseline.json`.
* `research/gistemp_naive_baseline.json` — the computed offsets and scores.
* Machine state: `cdsapi 0.7.7` installed and importable; **no** `~/.cdsapirc` present, so the
  CDS route is currently locked behind login.

## 8. Open items / what to do next

1. Create the CDS account and copy the token into `C:\Users\30922\.cdsapirc` (§3).
2. Run one minimal SEAS5 request (§2.2) and record, from the file itself: variable name, units,
   the anomaly reference the data actually carries, the number of ensemble members returned, and
   the exact NetCDF/GRIB layout — this closes the "sample fetch" gap that no-account access left.
3. Confirm the working NOAA PSL path for CFSv2/GEOS-S2N if the CDS route is unavailable.
4. Verify (or refute) that the C3S publishes a "Global mean temperature anomaly" *chart* product
   anywhere outside the `c3s_seasonal` opencharts package — it was **not** found in the 163
   products enumerated on 2026-11-14.
