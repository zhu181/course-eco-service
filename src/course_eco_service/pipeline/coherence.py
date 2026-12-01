"""The price-coherence gate: one definition, used by every family.

A bracket ladder only carries a distribution if the prices of its legs add up
to one.  On thin books the last trade of each leg is stale, and the resulting
sum is a collage rather than a distribution: in the drought family the mean
sum over 36 settled events is 2.33 and the median event traded $335 with a
single quoted leg.

This module makes the test a first-class object instead of a trick inside one
script.  The rule it encodes:

    A contract may enter Brier or log score only if its leg prices are
    coherent, i.e. |sum(price) - 1| <= tolerance.  Contracts that fail the
    gate stay in the diagnostic table; they are never scored.

The tolerance is a parameter, not a constant, because the gate has to be
sensitivity-checked: 0.15 is the working value, 0.05 and 0.30 bracket it.

This is the single implementation.  ``research/raw/price_coherence.py``
re-exports it so the one-off research scripts and the package share one
definition.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field

DEFAULT_TOLERANCE = 0.15
SENSITIVITY_THRESHOLDS = (0.05, 0.15, 0.30)

# The nested gate's default tolerance is 0 (strict non-decreasing); see the
# module comment on ``nested_coherence`` for why.  These are the brackets the
# research replay reports alongside the default.
DEFAULT_NESTED_TOLERANCE = 0.0
NESTED_SENSITIVITY_THRESHOLDS = (0.0, 0.01, 0.05)


@dataclass
class Coherence:
    """The verdict for one contract."""

    price_sum: float
    deviation: float
    coherent: bool
    tolerance: float = DEFAULT_TOLERANCE
    n_legs: int = 0
    legs_with_book: int | None = None
    legs_with_volume: int | None = None
    volume: float | None = None
    note: str = ""

    def as_row(self) -> dict:
        return {
            "price_sum": round(self.price_sum, 4),
            "deviation": round(self.deviation, 4),
            "coherent": self.coherent,
            "tolerance": self.tolerance,
            "n_legs": self.n_legs,
            "legs_with_book": self.legs_with_book,
            "legs_with_volume": self.legs_with_volume,
            "volume": self.volume,
            "note": self.note,
        }


def coherence(
    prices: list[float],
    tolerance: float = DEFAULT_TOLERANCE,
    *,
    n_legs: int | None = None,
    legs_with_book: int | None = None,
    legs_with_volume: int | None = None,
    volume: float | None = None,
    note: str = "",
) -> Coherence:
    """Judge one contract's leg prices.

    ``prices`` are the prices of the legs of a single contract, one per
    bracket.  Missing legs are an error rather than a zero: a ladder with a
    missing quote is not a distribution either, and silently treating the
    gap as a zero price would make the sum look coherent.
    """
    if not prices:
        return Coherence(float("nan"), float("nan"), False, tolerance, 0, note="no prices")
    total = float(sum(prices))
    deviation = abs(total - 1.0)
    return Coherence(
        price_sum=total,
        deviation=deviation,
        coherent=deviation <= tolerance,
        tolerance=tolerance,
        n_legs=len(prices) if n_legs is None else n_legs,
        legs_with_book=legs_with_book,
        legs_with_volume=legs_with_volume,
        volume=volume,
        note=note,
    )


def coherence_from_sum(
    price_sum: float,
    tolerance: float = DEFAULT_TOLERANCE,
    **kwargs,
) -> Coherence:
    """Judge a contract whose leg prices are only known as a sum.

    Several artifacts store the sum rather than the individual leg prices
    (the temperature case stores ``raw_price_sum``), and the sum is all the
    gate needs.
    """
    deviation = abs(float(price_sum) - 1.0)
    return Coherence(
        price_sum=float(price_sum),
        deviation=deviation,
        coherent=deviation <= tolerance,
        tolerance=tolerance,
        **kwargs,
    )


@dataclass
class NestedCoherence:
    """The verdict for one nested ladder (a series of dated legs)."""

    labels: list[str] = field(default_factory=list)
    p_by: list[float] = field(default_factory=list)
    increments: list[float] = field(default_factory=list)
    min_increment: float = 0.0
    max_p_by: float = 0.0
    coherent: bool = False
    tolerance: float = DEFAULT_NESTED_TOLERANCE
    n_legs: int = 0
    violations: list[str] = field(default_factory=list)
    note: str = ""

    def as_row(self) -> dict:
        return {
            "labels": list(self.labels),
            "p_by": [round(value, 6) for value in self.p_by],
            "increments": [round(value, 6) for value in self.increments],
            "min_increment": round(self.min_increment, 6),
            "max_p_by": round(self.max_p_by, 6),
            "coherent": self.coherent,
            "tolerance": self.tolerance,
            "n_legs": self.n_legs,
            "violations": list(self.violations),
            "note": self.note,
        }


def nested_coherence(
    p_by: list[float],
    tolerance: float = DEFAULT_NESTED_TOLERANCE,
    *,
    labels: list[str] | None = None,
    note: str = "",
) -> NestedCoherence:
    """The second price gate: nested ladders (ticket 15).

    A partition ladder (``coherence``) prices one distribution when its
    mutually exclusive brackets add up to one.  A nested ladder — a series of
    dated legs such as "cleared by day d", or one city's "snowed by Nov 15"
    deadlines — prices a cumulative distribution ``P(event by leg i)``
    instead, and the test that applies is different:

    1. **Non-decreasing staircase**: ``p_by[i] - p_by[i-1] >= -tolerance``
       for every adjacent pair.  The increments are the implied interval
       probabilities; a negative increment means two legs of the same ladder
       are priced so that no probability distribution can produce them.
    2. **Additivity / range**: each ``p_by[i]`` must lie in ``[0, 1]`` and the
       increments must sum to ``p_by[-1] <= 1``.  A staircase that leaves
       ``[0, 1]`` is not a distribution either.

    The default tolerance is 0 (strict), not the partition gate's 0.15, for
    three recorded reasons: (a) the figure already published for path G —
    9 of 16 (city × reading) combinations violating monotonicity — was
    computed strictly, and the gate must reproduce it; (b) nested legs are
    independent binary markets whose quotes are single daily CLOB prints,
    so intra-leg noise is at the tick scale (0.001–0.01), and *any* decrease
    in a staircase, however small, means the price set is not a CDF — a
    slack allowance would silently convert a re-pricing failure into a
    passing ladder (e.g. Chicago d3 drops 0.005, NYC d4 drops 0.012);
    (c) the violation that decides the family is structural (Columbus d2
    drops 0.310), so it survives every tolerance in the sensitivity set.
    Callers pass a positive tolerance only as a sensitivity bracket.
    """
    labels = labels or [str(i) for i in range(1, len(p_by) + 1)]
    values = [float(value) for value in p_by]
    violations: list[str] = []
    if not values:
        return NestedCoherence(labels=labels, note=note or "no prices", coherent=False,
                               tolerance=tolerance)
    if len(labels) != len(values):
        violations.append("label/price length mismatch")
    for label, value in zip(labels, values):
        if value < -tolerance or value > 1 + tolerance:
            violations.append(f"range:{label}={value:.4f}")
    increments = [0.0] + [values[i] - values[i - 1] for i in range(1, len(values))]
    for i in range(1, len(values)):
        if values[i] - values[i - 1] < -tolerance:
            violations.append(
                f"staircase:{labels[i]}-{labels[i - 1]}={values[i] - values[i - 1]:+.4f}"
            )
    return NestedCoherence(
        labels=labels,
        p_by=values,
        increments=increments,
        min_increment=min(increments),
        max_p_by=max(values),
        coherent=not violations,
        tolerance=tolerance,
        n_legs=len(values),
        violations=violations,
        note=note,
    )


def nested_sensitivity(
    p_by: list[float],
    thresholds: tuple[float, ...] = NESTED_SENSITIVITY_THRESHOLDS,
    **kwargs,
) -> dict:
    """Nested coherence of one ladder under several tolerances."""
    return {
        f"coherent_{t:g}": nested_coherence(p_by, t, **kwargs).coherent
        for t in thresholds
    }


def admits(verdict: Coherence) -> bool:
    """Whether this contract may be scored.

    Scoring a contract that failed the gate produces a number that looks
    like evidence and is not, so the check lives next to the scoring code
    rather than in the caller's judgement.
    """
    return bool(verdict.coherent)


def sensitivity(prices: list[float], thresholds: tuple[float, ...] = SENSITIVITY_THRESHOLDS) -> dict:
    """Coherence of one contract under several tolerances."""
    return {f"coherent_{t:g}": coherence(prices, t).coherent for t in thresholds}


def family_summary(
    verdicts: list[Coherence],
    thresholds: tuple[float, ...] = SENSITIVITY_THRESHOLDS,
) -> dict:
    """Admission evidence for one family.

    Two of the numbers the family-ranking note asks for come out of here:
    the share of settled contracts that are coherent, and the median number
    of legs that carry a quote.
    """
    if not verdicts:
        return {"contracts": 0}
    summary: dict = {"contracts": len(verdicts)}
    for t in thresholds:
        n = sum(1 for v in verdicts if v.deviation <= t)
        summary[f"coherent_{t:g}"] = n
        summary[f"coherent_share_{t:g}"] = round(n / len(verdicts), 4)
    deviations = [v.deviation for v in verdicts]
    summary["median_deviation"] = round(statistics.median(deviations), 4)
    summary["max_deviation"] = round(max(deviations), 4)
    books = [v.legs_with_book for v in verdicts if v.legs_with_book is not None]
    if books:
        summary["median_legs_with_book"] = statistics.median(books)
    volumes = [v.volume for v in verdicts if v.volume is not None]
    if volumes:
        summary["median_event_volume_usd"] = round(statistics.median(volumes), 2)
    return summary
