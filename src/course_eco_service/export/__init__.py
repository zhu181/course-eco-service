"""Export helpers: manuscript -> LaTeX, and manuscript -> reveal.js slides.

Both generators are pure-stdlib, offline and idempotent.

* :mod:`course_eco_service.export.latex`  -> ``paper/latex/main.tex``
* :mod:`course_eco_service.export.slides`  -> ``paper/slides/index.html``
* :mod:`course_eco_service.export.build`  -> both of the above
"""

from __future__ import annotations

__all__ = ["latex", "slides", "build"]
