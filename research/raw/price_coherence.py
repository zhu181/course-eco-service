"""The price-coherence gate: one definition, used by every family.

The implementation lives in the package
(:mod:`course_eco_service.pipeline.coherence`) so that the analysis layer and
the one-off research scripts cannot drift apart; this module re-exports it
for the research scripts, which run as plain scripts from the repository root
and therefore need the ``src`` directory on ``sys.path``.

See the package module for the rule and the reasons behind it.
"""

from __future__ import annotations

import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parents[2] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from course_eco_service.pipeline.coherence import (  # noqa: E402
    DEFAULT_TOLERANCE,
    SENSITIVITY_THRESHOLDS,
    Coherence,
    admits,
    coherence,
    coherence_from_sum,
    family_summary,
    sensitivity,
)

__all__ = [
    "DEFAULT_TOLERANCE",
    "SENSITIVITY_THRESHOLDS",
    "Coherence",
    "admits",
    "coherence",
    "coherence_from_sum",
    "family_summary",
    "sensitivity",
]
