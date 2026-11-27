"""Bucket-label parsing shared by the collector and the analysis layers.

Two ladder families are supported:

* ``temperature`` — monthly global temperature anomaly ladders with labels
  like ``<1.35ºC``, ``1.35-1.39ºC``, ``>1.49ºC``;
* ``count`` — event-count ladders with labels like ``0``, ``1-3``, ``4-6``,
  ``7+``, ``Less than 2``, ``More than 13``.

Both return ``(lower, upper)`` bounds; ``None`` means an open-ended bound.

For count ladders the underlying quantity is an integer, so the labels are
read as inclusive integer intervals: ``<11`` means 0..10 and ``>14`` means
15 and above. This keeps neighbouring buckets disjoint and exactly
covering, which is what makes a partition check possible.
"""

from __future__ import annotations

import re

_NUMBER = r"(\d+(?:\.\d+)?)"
_LOWER_ONLY = re.compile(rf"<\s*{_NUMBER}")
_RANGE = re.compile(rf"{_NUMBER}\s*(?:-|to|–|—)\s*{_NUMBER}")
_UPPER_ONLY = re.compile(rf">\s*{_NUMBER}")
_PLUS = re.compile(rf"^\s*{_NUMBER}\s*\+")
_LESS_THAN_WORDS = re.compile(r"(?:less|fewer) than\s*{_NUMBER}")
_MORE_THAN_WORDS = re.compile(r"more than\s*{_NUMBER}".replace("{_NUMBER}", _NUMBER))
_BARE_NUMBER = re.compile(rf"^\s*{_NUMBER}\s*$")

# Measurement ladders (monthly precipitation) carry their unit in the label:
# '<2"', '3-4 inches', '<5mm', '190mm+'.  The unit is stripped before the
# bounds are parsed; the shared ``parse_bucket`` is left untouched so the
# frozen temperature ladder keeps its exact behaviour.
_UNIT = re.compile(r"(?<=[\d\s\"])(mm|cm|inches|inch|in)\b", re.IGNORECASE)
_QUOTE = re.compile(r"\"")

# Temperature ladders carry their unit after the number ("61°F or below",
# "9°C") and use the ladder wording "or below" / "or higher".
_TEMPERATURE_UNIT = re.compile(r"(?<=\d)\s*(?:°|º)?\s*[FC]\b", re.IGNORECASE)
_TEMPERATURE_BELOW = re.compile(r"^(-?\d+(?:\.\d+)?)\s+or\s+(?:below|less)\s*$", re.IGNORECASE)
_TEMPERATURE_ABOVE = re.compile(r"^(-?\d+(?:\.\d+)?)\s+or\s+(?:higher|more)\s*$", re.IGNORECASE)
_TEMPERATURE_RANGE = re.compile(
    r"^(?P<low>-?\d+(?:\.\d+)?)\s*(?:-|to|–|—)\s*(?P<high>-?\d+(?:\.\d+)?)$"
)
_TEMPERATURE_NUMBER = re.compile(r"-?\d+(?:\.\d+)?")
# The shared parser has no notion of a signed number, so the label is shifted
# into positive territory, parsed, and shifted back.
_TEMPERATURE_SHIFT = 200.0


def strip_measure_unit(label: str) -> str:
    """Remove a trailing measurement unit from a bracket label.

    Handles ``'<2"'`` (inch, written with a quote sign), ``'3-4 inches'`` and
    ``'190mm+'``.  The unit may sit before a plus sign, so it is removed
    anywhere it directly follows a digit, a space or a quote.
    """
    text = _QUOTE.sub(" ", label)
    text = _UNIT.sub(" ", text)
    return text.replace("ºC", "").replace("°C", "").strip()


def parse_measure_bucket(label: str, kind: str = "continuous") -> tuple[float | None, float | None]:
    """Parse a measurement bracket label into (lower, upper).

    Same contract as :func:`parse_bucket`, but units are stripped first, so
    ``'<5mm'``, ``'190mm+'`` and ``'3-4 inches'`` parse like their bare
    counterparts.  ``kind='count'`` keeps the integer convention.
    """
    return parse_bucket(strip_measure_unit(label), kind=kind)



def parse_bucket(label: str, kind: str = "continuous") -> tuple[float | None, float | None]:
    """Parse a bracket label into (lower, upper); None means open-ended.

    ``kind`` is ``"continuous"`` for temperature ladders and ``"count"`` for
    integer-count ladders, where the bounds are shifted to keep neighbouring
    buckets disjoint (``<11`` -> 0..10, ``>14`` -> 15..).
    """
    text = label.replace("ºC", "").replace("°C", "").strip()
    if not text:
        return None, None

    integer_counts = kind == "count"

    lower_match = _LOWER_ONLY.search(text)
    if lower_match:
        upper = float(lower_match.group(1))
        return None, (upper - 1 if integer_counts else upper)

    plus_match = _PLUS.match(text)
    if plus_match:
        return float(plus_match.group(1)), None

    upper_match = _UPPER_ONLY.search(text)
    if upper_match:
        lower = float(upper_match.group(1))
        return (lower + 1 if integer_counts else lower), None

    more_match = _MORE_THAN_WORDS.search(text)
    if more_match:
        lower = float(more_match.group(1))
        return (lower + 1 if integer_counts else lower), None

    less_match = _LESS_THAN_WORDS.search(text)
    if less_match:
        upper = float(less_match.group(1))
        return None, (upper - 1 if integer_counts else upper)

    range_match = _RANGE.search(text)
    if range_match:
        return float(range_match.group(1)), float(range_match.group(2))

    bare_match = _BARE_NUMBER.match(text)
    if bare_match:
        value = float(bare_match.group(1))
        return value, value  # an exact single-value bucket

    return None, None


def parse_temperature_band(label: str) -> tuple[float | None, float | None]:
    """Parse a temperature ladder label into (lower, upper).

    The city daily high-temperature ladders come in two flavours: the US
    cities use two-degree bands ("62-63°F"), the European cities use
    one-degree bands ("9°C"), and both ends of the ladder are written as
    "61°F or below" and "80°F or higher".

    The unit and the ladder wording are normalised first and the shared
    :func:`parse_bucket` does the rest, so the bound conventions stay in one
    place.  ``parse_bucket`` itself is left untouched: the frozen global
    temperature ladder depends on its exact behaviour.  The only thing the
    shared parser cannot express is a signed bound ("-5°C or below"), so
    such labels are shifted into positive territory before the call and
    shifted back afterwards.
    """
    text = _TEMPERATURE_UNIT.sub(" ", label or "")
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return None, None

    below = _TEMPERATURE_BELOW.match(text)
    above = _TEMPERATURE_ABOVE.match(text)
    span = _TEMPERATURE_RANGE.match(text)
    if below:
        text = f"<{below.group(1)}"
    elif above:
        text = f"{above.group(1)}+"
    elif span:
        text = f"{span.group('low')} - {span.group('high')}"
    if not _TEMPERATURE_NUMBER.search(text):
        return None, None

    def shift(match: re.Match[str]) -> str:
        value = float(match.group(0)) + _TEMPERATURE_SHIFT
        return str(int(value)) if value == int(value) else str(value)

    shifted = _TEMPERATURE_NUMBER.sub(shift, text)
    lower, upper = parse_bucket(shifted)
    if lower is not None:
        lower -= _TEMPERATURE_SHIFT
    if upper is not None:
        upper -= _TEMPERATURE_SHIFT
    return lower, upper


def covers_continuously(
    buckets: list[tuple[float | None, float | None]],
    allowed_gap: float = 0.0,
    lower_end: float | None = None,
) -> tuple[bool, list[str]]:
    """Check that buckets form a gapless, non-overlapping cover of the line.

    ``allowed_gap`` absorbs the labelling convention: count ladders are
    integer intervals, so neighbouring buckets differ by one unit
    (``allowed_gap=1``); temperature ladders print their upper edge rounded
    down (``1.30-1.34`` really means ``[1.30, 1.35)``), so a gap of one bin
    width is expected (``allowed_gap=0.05``).

    ``lower_end`` sets the natural floor of the quantity. Count ladders count
    events, so a ladder may start at 0 instead of running to minus infinity
    (``lower_end=0``); temperature ladders must stay open at the bottom.

    Returns (ok, problems). Buckets are sorted by their lower bound; open
    ends are expected at the two extremes only.
    """
    problems: list[str] = []
    if not buckets:
        return False, ["no buckets"]
    ordered = sorted(buckets, key=lambda b: (b[0] is not None, b[0]))
    if ordered[0][0] is None:
        pass
    elif lower_end is not None and ordered[0][0] <= lower_end + 1e-9:
        pass
    else:
        problems.append("first bucket is not open-ended below")
    if ordered[-1][1] is not None:
        problems.append("last bucket is not open-ended above")
    for previous, current in zip(ordered, ordered[1:]):
        if previous[1] is None or current[0] is None:
            problems.append("open-ended bucket in the middle")
            continue
        if current[0] - previous[1] > allowed_gap + 1e-9:
            problems.append(f"gap between {previous} and {current}")
        elif current[0] < previous[1] - allowed_gap - 1e-9:
            problems.append(f"overlap between {previous} and {current}")
    return not problems, problems
