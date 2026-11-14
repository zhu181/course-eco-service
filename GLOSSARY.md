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

A family of mutually exclusive, collectively exhaustive contracts on a single continuous physical quantity (e.g. global temperature anomaly in 0.05 °C bins). The **implied distribution** over the quantity is obtained by interpolating the ladder's boundary probabilities, not by reading a single price.

## Identifiability of WTP

The obstruction that a contract price pins down a probability while WTP is a monetary marginal utility: E[V] = p·V_Yes + (1−p)·V_No cannot be recovered without knowing the payoffs V_Yes and V_No. This is the central theoretical gap the project works around rather than through.

## Risk premium in prices

The systematic gap between a market price and the average belief of traders, arising from risk aversion, heterogeneous priors, thin books, and non-linear fees. Relevant to every use of Polymarket data here.

## Transmission chain

The route by which market-implied beliefs reach a service value: **implied physical distribution → event damage → service value**. Polymarket contributes only the first step; the damage function and the monetisation come from external natural-capital accounting.

## Shadow price

The imputed value of a change in a non-traded ecosystem service flow, derived from a benchmark market (e.g. carbon price) or from a stated-preference study. Used here to monetise services that have no scarcity price of their own.

## Natural capital accounting

The accounting framework (e.g. SEEA, NCAVES) that supplies biophysical service flows and their monetary valuation, including simulated exchange value techniques for non-traded services.

## Damage function (DDF)

The function mapping a physical climate or hazard quantity to an estimated loss in a service flow. It is external to the prediction market and is the largest modelling assumption in the chain.

## Overround

The amount by which the prices of a set of mutually exclusive contracts sum above (or below) 1. In a neg-risk market it is a **cost wedge**, not evidence of an inconsistent implied distribution: no-arbitrage requires the probabilities to sum to 1, and the excess is the cost of trading the bundle. For settled contracts the sum is exactly 1, so historical overround must be reconstructed from prices observed before settlement.

## Neg-risk contract set

A group of contracts in which one "No" outcome converts into a "Yes" outcome in every other member. The group must be priced jointly, and its marginal probabilities are not independent.

## GISTEMP baseline

The reference period used by NASA's GISTEMP global temperature series is **1951–1980**, not pre-industrial. A monthly anomaly of 1.30 ºC in GISTEMP therefore corresponds to roughly 0.7 ºC above a pre-industrial baseline. Comparing any forecast expressed against a pre-industrial baseline with a GISTEMP-based ladder requires this conversion.

## Commensurability protocol

The set of explicit transformations needed before probabilities about the same physical quantity from different platforms can be compared: baseline conversion, window alignment, index mapping, and mapping between a bracket ladder and a continuous forecast. The project treats this protocol as one of its methodological contributions.

## Dirichlet-multinomial smoothing

A Bayesian model that places a Dirichlet prior on the probabilities of a categorical outcome, used here to produce marginal intervals for the legs of a ladder rather than a point estimate.

## Block bootstrap

A resampling scheme that draws whole contiguous blocks of observations instead of individual points, used to build confidence intervals for month-level statistics because months within a ladder panel are serially dependent.

## Statistical power of a calibration test

The probability that a test detects a given size of miscalibration at a given sample size. Here the independent unit is the **month** (about 30), not the contract leg (about 180); treating legs as independent overstates power roughly sixfold. With the measured noise floor (sigma about 0.49), 30 months can only rule out a gross shift of roughly 20 percentage points on the main bucket and cannot detect a 5-point shift on a low-probability leg.

## Shadow price

The imputed value of a change in a non-traded ecosystem service flow, derived from a benchmark market or from a stated-preference study. In the first phase it is an external constant that does **not** vary with the market scenario, because no carbon-policy contract exists on the platform.

## Scenario-dependent shadow price

A shadow price that varies with the market-implied scenario rather than being a fixed external constant. Introduced in the second phase by using an energy-price ladder (WTI monthly brackets) as a proxy for the policy and energy-transition scenario. It adds an explicit modelling assumption (a mapping from the energy-price distribution to the carbon-price distribution) and gives market beliefs a second route into the valuation, through the price instead of through the service flow.

## Energy-price leg

A ladder whose underlying quantity is a traded commodity price rather than a physical climate variable. The strongest such family on the platform is the WTI monthly settlement-price ladder. It is not an admissible physical driver for a climate-impact chain, but it can serve as a proxy scenario carrier for the policy link, provided its settlement price can be checked against a public primary series.

## Two-channel decomposition

The separation of market belief's two routes into a service valuation: the physical channel (the implied distribution weights the service flow) and the price channel (the implied distribution moves the shadow price). The first phase reports a combined variance share of approximately zero; the second phase's purpose is to decide whether the price channel changes that result.
