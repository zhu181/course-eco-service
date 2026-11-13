"""Bucket-label parsing shared by the collector and the analysis layers.

Two ladder families are supported:

* ``temperature`` — monthly global temperature anomaly ladders with labels
  like ``<1.35ºC``, ``1.35-1.39ºC``, ``>1.49ºC``;
* ``count`` — event-count ladders with labels like ``0``, ``1-3``, ``4-6``,
  ``7+``, ``Less than 2``, ``More than 13``.

Both return ``(lower, upper)`` bounds; ``None`` means an open-ended bound.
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


def parse_bucket(label: str) -> tuple[float | None, float | None]:
    """Parse a bracket label into (lower, upper); None means open-ended."""
    text = label.replace("ºC", "").replace("°C", "").strip()
    if not text:
        return None, None

    lower_match = _LOWER_ONLY.search(text)
    if lower_match:
        return None, float(lower_match.group(1))

    plus_match = _PLUS.match(text)
    if plus_match:
        return float(plus_match.group(1)), None

    upper_match = _UPPER_ONLY.search(text)
    if upper_match:
        return float(upper_match.group(1)), None

    more_match = _MORE_THAN_WORDS.search(text)
    if more_match:
        return float(more_match.group(1)), None

    less_match = _LESS_THAN_WORDS.search(text)
    if less_match:
        return None, float(less_match.group(1))

    range_match = _RANGE.search(text)
    if range_match:
        return float(range_match.group(1)), float(range_match.group(2))

    bare_match = _BARE_NUMBER.match(text)
    if bare_match:
        value = float(bare_match.group(1))
        return value, value  # an exact single-value bucket

    return None, None
