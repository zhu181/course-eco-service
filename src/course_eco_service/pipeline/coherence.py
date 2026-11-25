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
from dataclasses import dataclass

DEFAULT_TOLERANCE = 0.15
SENSITIVITY_THRESHOLDS = (0.05, 0.15, 0.30)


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
