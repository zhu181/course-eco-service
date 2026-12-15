# Glossary

Terms used consistently in this repository. Definitions only — no implementation details.

## Ecosystem service

A flow of benefits that humans receive from ecosystems, commonly grouped into provisioning (e.g. carbon sequestration), regulating (e.g. flood regulation), cultural, and supporting services. In this project the term is always used in the sense of **a service whose value depends on a climate or disaster driver**, because that is what the Polymarket data can inform.

## Ecosystem service value

The monetary magnitude assigned to an ecosystem service flow. It is always distinguished from **market price**: a value is an accounting quantity derived from a biophysical flow and a price or shadow price, not an observed transaction price.

## Payment willingness (WTP)

The maximum amount an individual would pay to obtain an environmental improvement or avoid an ecological loss. Central to non-market valuation. **Never equated with a prediction-market price in this project** — see "Identifiability of WTP".

## Prediction market

A market in which participants trade contracts whose payoff depends on the resolution of a future event, so that the traded price aggregates beliefs about that event's probability.

## Implied probability

The market price of a binary contract, interpreted as the (risk-neutral, fee-and-spread adjusted) probability the market assigns to the contract's event. Price and probability coincide only under additional assumptions; see "Risk premium in prices".

## Bracket ladder

A family of mutually exclusive, collectively exhaustive contracts on a single continuous physical quantity (e.g. global temperature anomaly in 0.05 °C bins). The **implied distribution** is the discrete bucket-mass distribution read from the ladder's adjusted prices (with normalization or monotonicity enforcement where needed), not by reading a single price and not by interpolating a continuous density. This project deliberately does not interpolate: bucket width is itself information, and interpolation would smooth away disagreement between buckets and flatter calibration.

## Identifiability of WTP

The obstruction that a contract price pins down a probability while WTP is a monetary marginal utility: E[V] = p·V_Yes + (1−p)·V_No cannot be recovered without knowing the payoffs V_Yes and V_No. This is the central theoretical gap the project works around rather than through.

## Risk premium in prices

The systematic gap between a market price and the average belief of traders, arising from risk aversion, heterogeneous priors, thin books, and non-linear fees. Relevant to every use of Polymarket data here.

## Transmission chain

The route by which market-implied beliefs reach a service value: **implied physical distribution → event damage → service value**. Polymarket contributes only the first step; the damage function and the monetisation come from external natural-capital accounting.

## Natural capital accounting

The accounting framework (e.g. SEEA, NCAVES) that supplies biophysical service flows and their monetary valuation, including simulated exchange value techniques for non-traded services.

## Damage function (DDF)

The function mapping a physical climate or hazard quantity to an estimated loss in a service flow. It is external to the prediction market and is the largest modelling assumption in the chain.

## Dose-response unit value

A service-side unit value read as a **dose-response function**: a change in deaths or morbidity per 10 µg/m³ of PM2.5, multiplied by exposed population and a baseline mortality rate. It is preferred over a benefit-per-ton figure for the air-quality path because it describes the regulating service itself rather than an avoided-loss price, and because a per-ton value bundles in sector apportionment assumptions that the service flow does not need. In this project the adopted function is Krewski et al. (2009), all-cause mortality, RR = 1.06 per 10 µg/m³; its calibration domain is roughly 5-30 µg/m³, so smoke days near 500 µg/m³ are an extrapolation and the resulting gross value is a structural upper bound. See "Damage function (DDF)", "Gross avoided loss" and "Regional-maximum exposure proxy".

## Regional-maximum exposure proxy

The substitution of the contract's own resolution quantity — the regional maximum daily AQI across monitors — for population-weighted exposure when computing a health-damage gross value. Because a maximum is at least the population-weighted average, the substituted concentration overstates exposure, so the damage is an **overestimate** and the gross value is an **upper bound**. The direction was declared as an assumption for ticket 16; a 2026-12-03 replay on the path-G event quantified it at **1.10–1.45× in concentration** (event-combined 1.31×; AQI-ratio arithmetic gives only 1.17× because the AQI breakpoints are piecewise linear), i.e. the gross value is roughly one-third overstated. The population-weighted band is still a monitor-average proxy — no population raster or station exposure weights exist in the repository — so it is a bias band, not a new valuation. See §29 of `research/ecosystem-service-contract-paths.md`. See "Gross avoided loss" and "Dose-response unit value".

## Overround

The amount by which the prices of a set of mutually exclusive contracts sum above (or below) 1. In a neg-risk market it is a **cost wedge**, not evidence of an inconsistent implied distribution: no-arbitrage requires the probabilities to sum to 1, and the excess is the cost of trading the bundle. For settled contracts the sum is exactly 1, so historical overround must be reconstructed from prices observed before settlement.

## Neg-risk contract set

A group of contracts in which one "No" outcome converts into a "Yes" outcome in every other member. The group must be priced jointly, and its marginal probabilities are not independent.

## GISTEMP baseline

The reference period used by NASA's GISTEMP global temperature series is **1951–1980**, not pre-industrial. A monthly anomaly of 1.30 ºC in GISTEMP therefore corresponds to roughly 0.7 ºC above a pre-industrial baseline. Comparing any forecast expressed against a pre-industrial baseline with a GISTEMP-based ladder requires this conversion.

## Commensurability protocol

The set of explicit transformations needed before probabilities about the same physical quantity from different platforms can be compared: baseline conversion, window alignment, index mapping, and distribution-form alignment (placing a continuous forecast onto the ladder's discrete buckets, or mapping bucket masses across different bucket grids, without unearned interpolation). Individual transformations have precedents in the literature; the project treats the combination as an explicit, auditable protocol and quantifies the cost of skipping it.

## Dirichlet-multinomial smoothing

A Bayesian model that places a Dirichlet prior on the probabilities of a categorical outcome, used here to produce marginal intervals for the legs of a ladder rather than a point estimate.

## Block bootstrap

A resampling scheme that draws whole contiguous blocks of observations instead of individual points, used to build confidence intervals for month-level statistics because months within a ladder panel are serially dependent.

## Statistical power of a calibration test

The probability that a test detects a given size of miscalibration at a given sample size. Here the independent unit is the **month** (N=30), not the contract leg (about 180); treating legs as independent overstates power roughly sixfold. The measured month-level paired-difference noise floor is σ=0.492 (market vs persistence) and σ=0.408 (market vs climatology). With N=30, the design can only rule out a gross shift of greater than 20 percentage points on the main bucket and cannot detect a 5-point shift on a low-probability bucket; the public power table gives minimum detectable effects by effect size.

## Shadow price

The imputed value of a change in a non-traded ecosystem service flow, derived from a benchmark market (e.g. a carbon price) or from a stated-preference study. Used here to monetise services that have no scarcity price of their own. In the first phase it is an external constant that does **not** vary with the market scenario, because no carbon-policy contract exists on the platform.

## Scenario-dependent shadow price

A shadow price that varies with an explicit policy/energy-transition scenario rather than being a fixed external constant. Introduced in the second phase: the scenario weights come from the historical frequencies of a **public, auditable** monthly oil settlement series (EIA RCLC1), and the price levels come from **published policy tiers** (NGFS scenario bands, ICAP auction records). The tiers are put on one price vintage (assumption **A12**: NGFS US$2010 bands converted to 2025 USD with the US GDP implicit price deflator, factor 1.4380, tested at ±20%). It adds an explicit modelling assumption (A11: how the oil-price scenario indexes policy ambition) and it does **not** give market beliefs a second route into the valuation, because the platform's own energy-price ladders did not meet the admission rule (they could only be checked against a public proxy within a basis tolerance, and too few settled bracket ladders exist). See "Energy-price leg" and "Two-channel decomposition".

## Energy-price leg

A ladder whose underlying quantity is a traded commodity price rather than a physical climate variable. The platform's oil family contains two structurally different things: **settlement-price bracket ladders** (mutually exclusive partitions of the price space, resolved on the CME active-month settlement) and **"touch" ladders** (independent strike events, not a partition). Only the first satisfies the "Bracket ladder" requirement; an exhaustive crawl of the platform's oil tags (2026-11-15) finds only three settled monthly brackets (2026-02, 2026-03, 2026-06), fewer than the six the admission rule requires, so the "market oil distribution supplies the scenario weights" route is closed rather than pending. Two auditability facts frame the verdict: the family's headline median spread of 0.001 is an artefact of settled legs' residual bookkeeping (on live/open legs the median is 0.040, with 42 of 74 above 0.03), and the only free first-party front-month settlement series (EIA RCLC1) **stops at 2024-04-05**, so the 2025-2026 settlement prices have no free first-party counterpart - the daily proxy FRED DCOILWTICO (to 2026-11-11) can only check them within a basis tolerance. The 2026-11-15 re-check against that proxy found **0 inconsistencies across 16 settled monthly ladders** (one bracket differs by 0.56 USD, i.e. within basis), so the leg's own verdicts are largely reproducible; the leg is nevertheless used in this project as an **internal-consistency check only**, never as an audited truth source or as a market weight.

## Two-channel decomposition

The separation of market belief's two possible routes into a service valuation: the **physical channel** (the implied distribution weights the service flow) and the **price channel** (a scenario-dependent shadow price). Computed by freezing one channel at a time inside the Monte Carlo and reporting each channel's variance share plus the interaction term. In the second phase the physical channel contributes 0.0001%-0.005% of the value variance and the price channel more than 99.95%: making the price assumption scenario-dependent makes the **external** price assumption even more dominant, it does not make the market more influential.

## Structural ceiling of the market channel

The largest share of value variance the market (physical) channel can reach **under the contract structure that actually exists**, as opposed to the share it happens to reach in the data. Because a bracket ladder's geometry bounds how dispersed an implied shift can be (a fully diffuse posterior over the published buckets expresses at most about 0.03 degC of shift dispersion), the ceiling is about 0.04% - three orders of magnitude below the 5% rewrite threshold the second phase pre-committed to. A ceiling is a statement about the contracts, not about the moment: a finer ladder or a continuous quote would raise it.

## Threshold analysis of the market channel

Turning "if the market's share exceeded 5% we would rewrite the conclusion" into a computable condition. Two monotone devices are used: a **market mispricing error** sigma (degC added to the implied shift) and a **compression factor** on the scenario shadow-price dispersion. Both are counterfactual model devices (assumption **A13**), never observed quantities, so the resulting statements are conditional: any mispricing smaller than about 0.385 degC, or any price-scenario dispersion not compressed to about 1.5% of its baseline, leaves the market channel below 5%. See "Structural ceiling of the market channel" and "Scenario-dependent shadow price".

## Price-coherence gate

The check a set of mutually exclusive contract prices must pass before it may be read as a probability distribution: the prices of a complete ladder must sum close to one. A contract set that fails the gate is diagnostic only and never enters a calibration score. The reason is mechanical rather than statistical: on a thin book the last traded price of each leg is a collage of stale single prints, so the sum can be far from one even when every individual price looks reasonable. Passing the gate is necessary, not sufficient — it says the prices are shaped like a distribution, not that the book is deep or the sample is large.

## Settlement-time truth

The truth value of a contract is the value as published at the moment of settlement, not the value the source reports today. Sources revise: magnitudes are recomputed, indices are restated, gauges are re-published. Replaying a contract against the current source therefore mixes two things — what the market judged and what the source later decided — and the difference must be reported explicitly rather than booked as a market error. See ADR-0001 for the temperature case.

## Service-priced contract

A contract that settles on the **price of a service or environmental good** rather than on the occurrence of an event. Such a contract would let a monetary quantity be read directly off the market and would remove the step from probability to willingness to pay. Measured on the platform used here, no service-priced environmental contract exists, which is why the gap between price and willingness to pay is worked around rather than through. See "Identifiability of WTP".

## Event-level deduplication

The rule that one hazard event reported by several administrative units is counted once, not once per unit. Administrative loss records are unit-level, so summing them across units multiplies a single storm by the number of reporting jurisdictions. Deduplication changes the observation unit from "unit-event" to "event", which changes both the sample size and the meaning of the reported rate. See "Damage function (DDF)".

## Reading convention

The convention fixing **when a contract's price is read** along its own timeline. This project uses three settings: `pre_publication` (the last print before the source publishes), `at_end_date` (the contract's own end date), and `post_publication` (after the source publishes, reportable only as an echo ceiling). Reading the price "at settlement" is **not safe across families**: settlement stamps the winning leg at 1.0, so a settlement-time reading mixes settlement information into what is supposed to be a forecast. See "Price-coherence gate" and "Settlement-time truth".

## Settlement granularity

The difference in granularity between the way a contract settles and the way its truth can be read by machine — a regional-area product against an airport station, or a routine hourly observation against a daily extreme. A truth conflict must first be checked against this gap and the sampling-granularity error excluded before it may be called a market error. See "Settlement-time truth".

## Nested monotonicity gate

The second price gate, for nested ladders (a series of dated legs such as "cleared by day d"), as opposed to the partition test carried by the "Price-coherence gate". It requires the cumulative probability by date to be non-decreasing across legs and the legs to be additive. A ladder that violates it does not price a distribution, whatever its leg count. See "Price-coherence gate".

## Service-flow present value

The discounted value, over a multi-year service period, of a flow of ecosystem-service benefits. It is **not** the same framework as gross avoided loss: a gross avoided loss is an undiscounted upper bound on the benefits of a stated event or period, while a service-flow present value additionally requires a defined service area, a service period and a discount rate. In this project the service-flow present value is not estimable for the urban-precipitation path. See "Ecosystem service value" and "Path termination condition".

## Gross avoided loss

The undiscounted dollar amount of damage avoided by a stated ecosystem service, computed as the market-implied probability distribution multiplied by a damage function. It is an **upper bound** on the value of the service, because it takes the most favourable loss setting and prices the event as if it were certain to occur. It is **not** a service-flow present value (that would need a defined service area, service period and discount rate) and **not** a market price of the service. See "Service-flow present value", "Damage function (DDF)" and "Path termination condition".

## Path termination condition

A condition under which a research path is closed, as opposed to a task still to be done. For example, if the gross avoided loss cannot buy the physical asset it is meant to replace, the path terminates with what is legitimately deliverable rather than with a service valuation. This is a statement about a **path**; "Service-flow present value" is the **object** whose estimability such a condition may settle. See "Service-flow present value" and "Damage function (DDF)".

## Service interface

A point where an ecosystem-service quantity can be attached to a market-implied distribution: a service whose input is a climate or disaster driver that the market prices, and whose output is a service flow that can be valued. Interfaces differ in whether they are **closed** (market distribution → service flow → money, with every step defined) or **open** (a step is missing, e.g. no damage function, no defined service area). The paper maps ten candidate interfaces and reports which are open and where they terminate. See "Path termination condition", "Scenario layer" and "Claimable boundary".

## Scenario layer

The layer of an ecosystem-service valuation that a prediction market can legitimately inform: the central, dated distribution of the physical driver (e.g. daily excess heat, monthly precipitation). The market moves the **central scenario**, not the risk and not the monetisation — the dispersion it carries produces only a fraction of a percent change in the certainty equivalent, and monetisation is dominated by external assumptions. The scenario layer is the **only** layer the market is used for. See "Two-channel decomposition", "Shadow price" and "Claimable boundary".

## Claimable boundary

The statement of what a given result may and may not be used to assert, given the evidence behind it. In this project it is set per family by three gates: **truth replayable**, **price informative (or a necessary negative result)**, **supporting the paper's scenario-layer spine**. A result that fails a gate is not suppressed — it is filed in the research report as a row with its reason, so that the boundary of the claim is auditable rather than implied. See "Service interface", "Scenario layer" and "Path termination condition".
