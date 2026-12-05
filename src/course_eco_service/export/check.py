"""Manuscript typesetting / consistency checker.

The manuscript ``paper/draft.md`` is the single source of truth; this module
audits it against the conventions implemented by
``course_eco_service.export.latex`` and against the committed artefacts under
``data/processed/``.

Usage::

    python -m course_eco_service.export.check
    python -m course_eco_service.export.check --draft paper/draft.md \
        --out paper/submission-check.md --strict
    python -m course_eco_service.export.check --json

The checker never modifies the manuscript.  It only reads the draft and the
JSON artefacts, and writes a Markdown report.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Sequence

__all__ = [
    "Finding",
    "check_manuscript",
    "write_report",
    "main",
]

# ---------------------------------------------------------------------------
# constants
# ---------------------------------------------------------------------------

SEVERITIES = ("ERROR", "WARN", "INFO")

GROUP_TITLES: dict[str, str] = {
    "A": "图编号一致性",
    "B": "表编号一致性",
    "C": "货币与数学卫生",
    "D": "残留排版缺陷",
    "E": "数学卫生",
    "F": "标题结构",
    "G": "参考文献",
    "H": "数字与产物一致性",
}

GROUP_ORDER = ("A", "B", "C", "D", "E", "F", "G", "H")

CJK_RE = re.compile(
    r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\u3000-\u303f\uff00-\uffef]"
)

IMAGE_RE = re.compile(r"!\[(?P<alt>[^\]]*)\]\((?P<path>[^)]*)\)(?P<label>\s*\{#[^}]*\})?")
LABEL_RE = re.compile(r"\{#(?P<key>[^{}]+)\}")
CAPTION_RE = re.compile(r"^表[:：]\s*(?P<text>.+?)\s*(?:\{#(?P<key>[^{}]+)\})?\s*$")
TABLE_ROW_RE = re.compile(r"^\s*\|.*\|?\s*$")
TABLE_SEP_RE = re.compile(r"^\s*\|(?:\s*:?-+:?\s*\|)+\s*$")
HEADING_RE = re.compile(r"^(?P<hashes>#{1,6})\s+(?P<text>.*?)\s*$")
SECTION_NUMBER_RE = re.compile(r"^(?P<num>\d+(?:\.\d+)*)(?P<rest>[\s.、．]|$)")
REF_ENTRY_RE = re.compile(r"^(?P<num>\d+)\.\s+(?P<text>.+)$")
CITATION_RE = re.compile(r"\[(?P<num>\d{1,3})\](?!\()")
XREF_RE = re.compile(r"\[@(?P<key>[^\]]+)\]")
FIGURE_MENTION_RE = re.compile(r"图\s*(\d+)")
TABLE_MENTION_RE = re.compile(r"表\s*(\d+)")

# Section names that legitimately carry no manual number.
UNNUMBERED_SECTION_NAMES = {
    "参考文献",
    "附录",
    "致谢",
    "声明",
    "摘要",
    "abstract",
    "Abstract",
}

SUPERSCRIPT_DIGITS = {
    "⁰": "0",
    "¹": "1",
    "²": "2",
    "³": "3",
    "⁴": "4",
    "⁵": "5",
    "⁶": "6",
    "⁷": "7",
    "⁸": "8",
    "⁹": "9",
    "⁻": "-",
}


# ---------------------------------------------------------------------------
# data structures
# ---------------------------------------------------------------------------


@dataclass
class Finding:
    """A single checker finding."""

    severity: str
    group: str
    location: str
    message: str
    fix: str

    def as_dict(self) -> dict[str, str]:
        return {
            "severity": self.severity,
            "group": self.group,
            "location": self.location,
            "message": self.message,
            "fix": self.fix,
        }


@dataclass
class Segment:
    """A classified region of one manuscript line."""

    kind: str  # prose | code | math | display | figure | table | caption | heading
    text: str
    line: int  # 1-based
    col: int  # 1-based


@dataclass
class ArtefactCheck:
    """One headline number that the manuscript must still state."""

    artefact: str
    key: str
    label: str
    extra_forms: tuple[str, ...] = ()


ARTEFACT_CHECKS: tuple[ArtefactCheck, ...] = (
    ArtefactCheck(
        "data/processed/calibration_tests.json",
        "mean_market_brier",
        "市场臂平均 Brier 得分",
    ),
    ArtefactCheck(
        "data/processed/calibration_tests.json",
        "mean_probability_on_realised_bucket",
        "市场给实际落档的平均概率",
    ),
    ArtefactCheck(
        "data/processed/calibration_tests.json",
        "months_scored",
        "已评分月份数",
        extra_forms=("30 个月", "30 个月", "N = 30", "n=30", "N=30"),
    ),
    ArtefactCheck(
        "data/processed/calibration_tests.json",
        "top_bucket_accuracy.hits",
        "众数档命中数",
        extra_forms=("25/30", "25 / 30", "命中 25/30"),
    ),
    ArtefactCheck(
        "data/processed/carbon_chain_summary.json",
        "mean_npv_risk_neutral_usd",
        "风险中性 NPV 均值（30 个月）",
    ),
    ArtefactCheck(
        "data/processed/carbon_chain_summary.json",
        "mean_npv_risk_neutral_usd/mean_npv_no_market_usd",
        "市场 / 无市场 NPV 比值",
    ),
    ArtefactCheck(
        "data/processed/carbon_chain_summary.json",
        "mean_npv_increment_certainty_equivalent_usd/mean_npv_increment_risk_neutral_usd",
        "增量现值 CE / 风险中性比值",
    ),
    ArtefactCheck(
        "data/processed/carbon_chain_scenarios_summary.json",
        "mean_npv_market_over_no_market",
        "市场 / 无市场 NPV 比值（第二期口径）",
    ),
    ArtefactCheck(
        "data/processed/carbon_chain_scenarios_summary.json",
        "scenario_price_summary.expected_pi_usd_per_tco2",
        "情景加权影子价格 E[π]",
    ),
    ArtefactCheck(
        "data/processed/carbon_chain_scenarios_summary.json",
        "mean_npv_ratio_scenario_over_phase1",
        "第二期 / 第一期现值倍数",
    ),
    ArtefactCheck(
        "data/processed/threshold_summary.json",
        "structural_ceiling.max_mean_share_physical",
        "市场通道结构性份额上限",
    ),
    ArtefactCheck(
        "data/processed/threshold_summary.json",
        "knob_mispricing_sigma.sigma_star_mean_share",
        "市场误价门槛 σ*",
    ),
    ArtefactCheck(
        "data/processed/threshold_summary.json",
        "knob_pi_dispersion.f_star_mean_share",
        "影子价格离散压缩门槛 f*",
    ),
    ArtefactCheck(
        "data/processed/scenario_price_map.json",
        "price_vintage.factor",
        "价格年份换算因子（A12）",
    ),
    # --- ecosystem-service families cited in section 4.6 ------------------
    # The paper now states family-level numbers, so each adopted headline
    # number is pinned to the artefact that produces it (ticket 12,
    # question 3: the trigger "the paper uses this family's numbers").
    ArtefactCheck(
        "data/processed/precip_family_summary.json",
        "truth_in_winner_bucket",
        "降水族真值落档数（路径 A）",
        extra_forms=("30/30",),
    ),
    ArtefactCheck(
        "data/processed/precip_family_summary.json",
        "readings.month_end.coherent",
        "降水族月末读法自洽阶梯数（路径 A）",
        extra_forms=("43/51",),
    ),
    ArtefactCheck(
        "data/processed/precip_family_summary.json",
        "readings.month_end.mean_market_brier",
        "降水族月末读法市场 Brier（路径 A）",
    ),
    ArtefactCheck(
        "data/processed/precip_family_summary.json",
        "readings.month_end.mean_climatology_brier",
        "降水族月末读法气候学 Brier（路径 A）",
    ),
    ArtefactCheck(
        "data/processed/earthquake_family_summary.json",
        "truth_available",
        "地震族真值可得阶梯数（路径 C）",
        extra_forms=("26/26",),
    ),
    ArtefactCheck(
        "data/processed/earthquake_family_summary.json",
        "readings.window_end.mean_truth_brier",
        "地震族窗口终点真值档 Brier（路径 C）",
    ),
    ArtefactCheck(
        "data/processed/earthquake_family_summary.json",
        "readings.window_end.mean_climatology_truth_brier",
        "地震族窗口终点真值档气候学 Brier（路径 C）",
    ),
    ArtefactCheck(
        "data/processed/earthquake_family_summary.json",
        "readings.window_end.mean_market_brier",
        "地震族窗口终点市场档 Brier（路径 C）",
    ),
    ArtefactCheck(
        "data/processed/earthquake_family_summary.json",
        "readings.window_end.mean_climatology_brier",
        "地震族窗口终点市场档气候学 Brier（路径 C）",
    ),
    ArtefactCheck(
        "data/processed/temp_daily_family_summary.json",
        "family_readings.aw.day_open.coherent",
        "日高温族 11 月窗口自洽事件数（路径 J）",
        extra_forms=("146/150",),
    ),
    ArtefactCheck(
        "data/processed/temp_daily_family_summary.json",
        "family_readings.aw.day_open.mean_market_brier",
        "日高温族 11 月窗口市场 Brier（路径 J）",
    ),
    ArtefactCheck(
        "data/processed/temp_daily_family_summary.json",
        "family_readings.aw.day_open.mean_climatology_brier",
        "日高温族 11 月窗口气候学 Brier（路径 J）",
    ),
    ArtefactCheck(
        "data/processed/temp_daily_family_summary.json",
        "family_readings.aw.day_open.beats_climatology",
        "日高温族 11 月窗口胜气候学事件数（路径 J）",
        extra_forms=("132/150",),
    ),
)


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------


def _default_repo_root() -> Path:
    """Repository root inferred from this file's location."""

    return Path(__file__).resolve().parents[3]


def _has_cjk(text: str) -> bool:
    return bool(CJK_RE.search(text))


def _normalize(text: str) -> str:
    """Normalise a string for tolerant number matching."""

    out = re.sub(r"\s+", "", text)
    out = out.replace("×", "*").replace("·", "*")
    # collapse runs of superscript digits into ^<digits>
    out = re.sub(
        r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+",
        lambda m: "^" + "".join(SUPERSCRIPT_DIGITS[c] for c in m.group(0)),
        out,
    )
    return out


def _contains_number(text: str, normalized: str, form: str) -> bool:
    """True when ``form`` occurs in the manuscript as a standalone number."""

    if not form:
        return False
    if re.fullmatch(r"[\d.,]+", form):
        pattern = r"(?<![\d.])" + re.escape(form) + r"(?![\d])"
        return bool(re.search(pattern, text))
    return form in text or form in normalized


def _value_forms(value: float) -> set[str]:
    """Accepted textual renderings of a canonical artefact value.

    Only *rounding* conventions are enumerated here; the canonical value
    itself is always read from the artefact at runtime.
    """

    forms: set[str] = set()
    if isinstance(value, int) or float(value).is_integer():
        forms.add(str(int(round(value))))
    for decimals in range(1, 7):
        forms.add(f"{value:.{decimals}f}")
    for sig in (3, 4, 6):
        forms.add(f"{value:.{sig}g}")
    magnitude = abs(float(value))
    if magnitude > 0:
        exponent = int(math.floor(math.log10(magnitude)))
        mantissa = value / (10**exponent)
        for sig in (2, 3, 4):
            head = f"{mantissa:.{sig - 1}f}"
            forms.add(f"{head}e{exponent}")
            forms.add(f"{head}e+{exponent}")
            forms.add(f"{head}*10^{exponent}")
        if 0 < magnitude < 1:
            for decimals in (2, 3, 4, 5):
                forms.add(f"{value * 100:.{decimals}f}%")
    return forms


def _numeric_tokens(text: str) -> list[dict[str, Any]]:
    """Extract numeric tokens (with optional ``*10^exp`` and ``%``) from text.

    The manuscript writes numbers in many shapes: ``120.78``, ``5.78*10^12``,
    ``2.33×10¹³``, ``0.0377%``.  Each token keeps the mantissa, its decimal
    precision and the optional exponent so that it can be compared against a
    canonical value by *rounding* rather than by string equality.
    """

    normalized = _normalize(text)
    tokens: list[dict[str, Any]] = []
    pattern = re.compile(
        r"(?<![\d.])(-?\d+(?:\.\d+)?)(?:\*10\^(-?\d+))?(%)?"
    )
    for match in pattern.finditer(normalized):
        mantissa_text = match.group(1)
        mantissa = float(mantissa_text)
        decimals = len(mantissa_text.split(".")[1]) if "." in mantissa_text else 0
        exponent = int(match.group(2)) if match.group(2) is not None else None
        percent = match.group(3) is not None
        digits = re.sub(r"[^0-9]", "", mantissa_text).lstrip("0")
        tokens.append(
            {
                "mantissa": mantissa,
                "decimals": decimals,
                "exponent": exponent,
                "percent": percent,
                "sig": len(digits),
                "display": match.group(0),
            }
        )
    return tokens


def _match_value(canonical: float, tokens: list[dict[str, Any]]) -> str | None:
    """Return the manuscript token that states ``canonical``, if any.

    A token matches when it is a *correct rounding* of the canonical value at
    the token's own precision (this accepts ``0.015`` for ``0.0150461`` and
    ``5.78*10^12`` for ``5.7842453690647e12``), or when it agrees to within
    0.5 % with at least four significant digits.
    """

    if canonical == 0:
        return None
    matches: list[tuple[int, int, str]] = []
    for token in tokens:
        mantissa = token["mantissa"]
        decimals = token["decimals"]
        exponent = token["exponent"]
        scale = 100.0 if token["percent"] else 1.0
        target = canonical * scale
        if exponent is not None:
            target = target / (10**exponent)
        if abs(mantissa - target) <= 1e-9 * max(1.0, abs(target)):
            matches.append((decimals, token["sig"], token["display"]))
        elif decimals >= 2 and abs(mantissa - round(target, decimals)) <= 1e-9 * max(
            1.0, abs(mantissa)
        ):
            matches.append((decimals, token["sig"], token["display"]))
        elif token["sig"] >= 4 and abs(mantissa - target) <= 0.005 * abs(target):
            matches.append((decimals, token["sig"], token["display"]))
    if not matches:
        return None
    # prefer the most precise statement of the value
    matches.sort(key=lambda item: (item[0], item[1]))
    return matches[-1][2]


def _dig(data: Any, dotted: str) -> Any:
    current = data
    for part in dotted.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            raise KeyError(dotted)
    return current


def _artefact_value(data: Any, key: str) -> float:
    """Resolve an artefact key, supporting ``a/b`` ratios."""

    if "/" in key:
        left, right = key.split("/", 1)
        return float(_dig(data, left)) / float(_dig(data, right))
    return float(_dig(data, key))


def _split_line_spans(line: str) -> list[tuple[str, str, int]]:
    """Split one line into ``(kind, text, col)`` spans.

    kind is one of ``prose``, ``code``, ``math``.
    """

    spans: list[tuple[str, str, int]] = []
    buffer: list[str] = []
    buffer_start = 0
    length = len(line)

    def flush() -> None:
        if buffer:
            spans.append(("prose", "".join(buffer), buffer_start))
            buffer.clear()

    i = 0
    while i < length:
        char = line[i]
        if char == "`":
            j = i
            while j < length and line[j] == "`":
                j += 1
            run = j - i
            close: tuple[int, int] | None = None
            k = j
            while k < length:
                if line[k] == "`":
                    m = k
                    while m < length and line[m] == "`":
                        m += 1
                    if m - k == run:
                        close = (k, m)
                        break
                    k = m
                else:
                    k += 1
            if close is not None:
                flush()
                spans.append(("code", line[i : close[1]], i))
                i = close[1]
            else:
                buffer.append(line[i:j])
                i = j
            continue
        if char == "$":
            if line.startswith("$$", i):
                buffer.append("$$")
                i += 2
                continue
            end = line.find("$", i + 1)
            if end == -1:
                # unmatched dollar sign stays literal
                buffer.append(char)
                i += 1
                continue
            content = line[i + 1 : end]
            if _has_cjk(content) and content[:1].isdigit():
                # a currency amount, not an inline formula: keep the '$' literal
                buffer.append(char)
                i += 1
                continue
            flush()
            spans.append(("math", line[i : end + 1], i))
            i = end + 1
            continue
        buffer.append(char)
        i += 1
    flush()
    return spans


# ---------------------------------------------------------------------------
# document model
# ---------------------------------------------------------------------------


@dataclass
class Document:
    path: Path
    text: str
    lines: list[str]
    segments: list[Segment] = field(default_factory=list)
    fenced_lines: set[int] = field(default_factory=set)
    display_blocks: list[dict[str, Any]] = field(default_factory=list)
    headings: list[dict[str, Any]] = field(default_factory=list)
    images: list[dict[str, Any]] = field(default_factory=list)
    tables: list[dict[str, Any]] = field(default_factory=list)
    captions: list[dict[str, Any]] = field(default_factory=list)

    def prose_segments(self) -> list[Segment]:
        return [s for s in self.segments if s.kind == "prose"]

    def location(self, line: int) -> str:
        return f"{self.path.as_posix()}:{line}"


def _analyse_document(path: Path, text: str) -> Document:
    doc = Document(path=path, text=text, lines=text.splitlines())
    lines = doc.lines

    # fenced code blocks: every line inside a fence is code
    fence_open = False
    for number, line in enumerate(lines, start=1):
        if re.match(r"^\s*(`{3,}|~{3,})", line):
            fence_open = not fence_open
            doc.fenced_lines.add(number)
            continue
        if fence_open:
            doc.fenced_lines.add(number)

    # indented code blocks (four spaces or a tab) — verbatim formula blocks
    previous_blank = True
    for number, line in enumerate(lines, start=1):
        indented = bool(re.match(r"^(?: {4,}|\t)", line))
        if indented and previous_blank:
            doc.fenced_lines.add(number)
            previous_blank = False
        elif not line.strip():
            previous_blank = True
        else:
            previous_blank = False

    # display math blocks
    display_rows: set[int] = set()
    index = 0
    while index < len(lines):
        number = index + 1
        line = lines[index]
        if number in doc.fenced_lines or "$$" not in line:
            index += 1
            continue
        occurrences = line.count("$$")
        if occurrences >= 2:
            display_rows.add(number)
            doc.display_blocks.append(
                {"start": number, "end": number, "label": _first_label(line)}
            )
            index += 1
            continue
        closing = index + 1
        while closing < len(lines) and (
            closing + 1 not in doc.fenced_lines and "$$" not in lines[closing]
        ):
            closing += 1
        if closing < len(lines):
            display_rows.update(range(index + 1, closing + 2))
            doc.display_blocks.append(
                {
                    "start": number,
                    "end": closing + 1,
                    "label": _first_label(lines[closing]),
                }
            )
            index = closing + 1
        else:
            display_rows.update(range(index + 1, len(lines) + 1))
            doc.display_blocks.append(
                {"start": number, "end": len(lines), "label": None}
            )
            index = len(lines)

    # tables
    index = 0
    while index < len(lines):
        number = index + 1
        if not TABLE_ROW_RE.match(lines[index]) or number in doc.fenced_lines:
            index += 1
            continue
        start = index
        while index < len(lines) and TABLE_ROW_RE.match(lines[index]):
            index += 1
        block = list(range(start + 1, index + 1))
        if not any(TABLE_SEP_RE.match(lines[i - 1]) for i in block):
            continue
        doc.tables.append({"start": block[0], "end": block[-1], "lines": block})

    # per-line segmentation
    for number, line in enumerate(lines, start=1):
        if number in doc.fenced_lines:
            doc.segments.append(Segment("code", line, number, 1))
            continue
        if number in display_rows:
            doc.segments.append(Segment("display", line, number, 1))
            continue
        heading = HEADING_RE.match(line)
        if heading:
            doc.headings.append(
                {
                    "level": len(heading.group("hashes")),
                    "text": heading.group("text"),
                    "line": number,
                }
            )
            doc.segments.append(Segment("heading", line, number, 1))
            for kind, text, col in _split_line_spans(heading.group("text")):
                doc.segments.append(Segment(kind, text, number, col + 1))
            continue
        if TABLE_ROW_RE.match(line):
            doc.segments.append(Segment("table", line, number, 1))
            continue
        caption = CAPTION_RE.match(line)
        if caption:
            doc.captions.append(
                {
                    "line": number,
                    "text": caption.group("text"),
                    "label": caption.group("key"),
                }
            )
            doc.segments.append(Segment("caption", line, number, 1))
            continue
        image_spans = [m.span() for m in IMAGE_RE.finditer(line)]
        for kind, text, col in _split_line_spans(line):
            if kind == "prose" and image_spans:
                for piece, offset in _cut_out(text, col, image_spans):
                    if piece.strip():
                        doc.segments.append(
                            Segment("prose", piece, number, offset + 1)
                        )
                continue
            doc.segments.append(Segment(kind, text, number, col + 1))
        for match in IMAGE_RE.finditer(line):
            label = _first_label(match.group("label") or "")
            doc.images.append(
                {
                    "line": number,
                    "alt": match.group("alt"),
                    "path": match.group("path"),
                    "label": label,
                    "col": match.start(),
                }
            )

    # number the figures / tables
    # figures keep the number carried by their file name (fig1_..., fig2_...) so
    # that the manuscript, the slides and the artefact files agree; tables are
    # numbered by order of appearance
    for index, image in enumerate(doc.images, start=1):
        image["number"] = _figure_number(image["path"], index)
    for index, table in enumerate(doc.tables, start=1):
        table["number"] = index
        caption = _caption_before(doc, table["start"])
        table["caption"] = caption
        table["caption_line"] = caption["line"] if caption else None
        table["label"] = caption.get("label") if caption else None
    return doc


def _figure_number(path: str, fallback: int) -> int:
    """Figure number taken from the file name (``fig3_power.png`` -> 3)."""
    stem = Path(str(path)).stem
    match = re.search(r"fig(\d+)", stem, re.IGNORECASE)
    return int(match.group(1)) if match else fallback


def _first_label(text: str) -> str | None:
    match = LABEL_RE.search(text or "")
    return match.group("key").strip() if match else None


def _cut_out(
    text: str, offset: int, ranges: Sequence[tuple[int, int]]
) -> list[tuple[str, int]]:
    """Remove ``ranges`` (absolute columns) from ``text`` (absolute offset)."""

    pieces: list[tuple[str, int]] = []
    cursor = 0
    local = [(max(0, start - offset), min(len(text), end - offset)) for start, end in ranges]
    local = [(s, e) for s, e in local if e > s]
    for start, end in sorted(local):
        if start > cursor:
            pieces.append((text[cursor:start], offset + cursor))
        cursor = max(cursor, end)
    if cursor < len(text):
        pieces.append((text[cursor:], offset + cursor))
    return pieces


def _caption_before(doc: Document, table_line: int) -> dict[str, Any] | None:
    for number in range(table_line - 1, 0, -1):
        line = doc.lines[number - 1]
        if not line.strip():
            continue
        if number in doc.fenced_lines:
            return None
        caption = CAPTION_RE.match(line)
        if caption:
            return {
                "line": number,
                "text": caption.group("text"),
                "label": caption.group("key"),
            }
        return None
    return None


# ---------------------------------------------------------------------------
# individual check groups
# ---------------------------------------------------------------------------


def _check_figures(doc: Document) -> list[Finding]:
    findings: list[Finding] = []
    figures = doc.images
    cited: set[int] = set()
    for segment in doc.prose_segments():
        for match in FIGURE_MENTION_RE.finditer(segment.text):
            number = int(match.group(1))
            if number > len(figures):
                findings.append(
                    Finding(
                        "ERROR",
                        "A",
                        doc.location(segment.line),
                        f"正文提到「图 {number}」，但稿件只定义了 {len(figures)} 个图。",
                        "补上该图，或改正图号引用。",
                    )
                )
                continue
            cited.add(number)
            figure = next((f for f in figures if f["number"] == number), None)
            if figure is None:
                continue
            alt = figure["alt"]
            alt_match = re.match(r"^图\s*(\d+)", alt)
            if alt_match:
                alt_number = int(alt_match.group(1))
                if alt_number != number:
                    findings.append(
                        Finding(
                            "ERROR",
                            "A",
                            doc.location(segment.line),
                            f"正文「图 {number}」与该图题注「图 {alt_number}」不一致。",
                            "统一图号，或调整图的出现顺序。",
                        )
                    )
            else:
                findings.append(
                    Finding(
                        "INFO",
                        "A",
                        doc.location(segment.line),
                        f"正文「图 {number}」无法与题注自动核对（题注不以「图 N：」开头）。",
                        "把题注写成「图 N：…」，以便自动核对。",
                    )
                )
    for figure in figures:
        if figure["number"] not in cited:
            findings.append(
                Finding(
                    "INFO",
                    "A",
                    doc.location(figure["line"]),
                    f"图 {figure['number']} 在正文中从未被引用。",
                    "在正文中引用该图，或删除它。",
                )
            )
    return findings


def _check_tables(doc: Document) -> list[Finding]:
    findings: list[Finding] = []
    tables = doc.tables
    cited: set[int] = set()
    for segment in doc.prose_segments():
        for match in TABLE_MENTION_RE.finditer(segment.text):
            number = int(match.group(1))
            if number > len(tables):
                findings.append(
                    Finding(
                        "ERROR",
                        "B",
                        doc.location(segment.line),
                        f"正文提到「表 {number}」，但稿件只定义了 {len(tables)} 个表。",
                        "补上该表，或改正表号引用。",
                    )
                )
                continue
            cited.add(number)
            table = tables[number - 1]
            caption = table.get("caption")
            if caption:
                caption_match = re.match(r"^表\s*(\d+)", caption["text"])
                if caption_match and int(caption_match.group(1)) != number:
                    findings.append(
                        Finding(
                            "ERROR",
                            "B",
                            doc.location(segment.line),
                            f"正文「表 {number}」与表题「表 {caption_match.group(1)}」不一致。",
                            "统一表号。",
                        )
                    )
    for table in tables:
        if not table.get("caption"):
            findings.append(
                Finding(
                    "WARN",
                    "B",
                    doc.location(table["start"]),
                    f"表 {table['number']} 前面没有「表：…」题注行。",
                    "在表前补一行「表：<题注>」。",
                )
            )
    for caption in doc.captions:
        following = caption["line"] + 1
        while following <= len(doc.lines) and not doc.lines[following - 1].strip():
            following += 1
        is_table = any(t["start"] == following for t in tables)
        if not is_table:
            findings.append(
                Finding(
                    "ERROR",
                    "B",
                    doc.location(caption["line"]),
                    "题注行「表：…」后面不是 Markdown 表格。",
                    "删除该题注行，或在其后补上表格。",
                )
            )
    for table in tables:
        if table["number"] not in cited:
            findings.append(
                Finding(
                    "INFO",
                    "B",
                    doc.location(table["start"]),
                    f"表 {table['number']} 在正文中从未被引用。",
                    "在正文中引用该表，或删除它。",
                )
            )
    return findings


def _check_currency(doc: Document) -> list[Finding]:
    findings: list[Finding] = []
    for segment in doc.prose_segments():
        text = segment.text
        for match in re.finditer(r"\\\$", text):
            findings.append(
                Finding(
                    "ERROR",
                    "C",
                    doc.location(segment.line),
                    "源文件里出现了 `\\$` 转义。",
                    "去掉反斜杠；货币写作 US$… 或放进代码跨度。",
                )
            )
            break
        # `US$…` (letter directly before the sign) is the sanctioned currency
        # form; a bare `$` before a digit is the defect we are looking for.
        for match in re.finditer(r"(?<![A-Za-z])\$(?=\d)", text):
            findings.append(
                Finding(
                    "ERROR",
                    "C",
                    doc.location(segment.line),
                    "正文出现「$」紧跟数字，疑似货币写法。",
                    "改写为 US$…，或把该数字放进代码跨度。",
                )
            )
            break
    return findings


def _check_typography(doc: Document) -> list[Finding]:
    findings: list[Finding] = []
    ref_range = _references_range(doc)

    # masculine ordinal: caught anywhere in the manuscript
    for number, line in enumerate(doc.lines, start=1):
        if "º" in line:
            findings.append(
                Finding(
                    "ERROR",
                    "D",
                    doc.location(number),
                    "出现了阳序符号「º」（应为「°」）。",
                    "把「ºC」「º」改为「°C」「°」。",
                )
            )

    for segment in doc.prose_segments():
        text = segment.text
        line = segment.line
        if ref_range and ref_range[0] <= line <= ref_range[1]:
            # reference entries carry DOIs and URLs; their underscores are not
            # un-typeset subscripts
            continue
        for match in re.finditer(r"[σf]\\\*|\\\*(?=[^ ])", text):
            findings.append(
                Finding(
                    "ERROR",
                    "D",
                    doc.location(line),
                    "出现了反斜杠转义的星号（如 σ\\*、f\\*）。",
                    "写成 σ*、f*（或放进数学跨度）。",
                )
            )
            break
        for match in re.finditer(r"~\s*\d", text):
            findings.append(
                Finding(
                    "ERROR",
                    "D",
                    doc.location(line),
                    "波浪号被当作「约等于」使用。",
                    "改写为「约 0.7」或「~0.7 °C」的正确表述（不要用 ~）。",
                )
            )
            break
        for match in re.finditer(r"[A-Za-z]\u0302|[A-Za-z]\u0304", text):
            findings.append(
                Finding(
                    "ERROR",
                    "D",
                    doc.location(line),
                    "组合附加符号（p̂ / d̄ 一类）出现在正文而非数学跨度中。",
                    "把该符号移入数学跨度，或改写为 ASCII 记法。",
                )
            )
            break
        for match in re.finditer(r"(?<![A-Za-z0-9_])[A-Za-z][A-Za-z0-9]*_[A-Za-z0-9]", text):
            findings.append(
                Finding(
                    "WARN",
                    "D",
                    doc.location(line),
                    f"正文用下划线作下标：{match.group(0)}。",
                    "移入数学跨度（$p_k$），或改写为可读形式。",
                )
            )
            break
        for match in re.finditer(r"(?<! )  (?!\s*$)", text):
            findings.append(
                Finding(
                    "WARN",
                    "D",
                    doc.location(line),
                    "正文出现连续两个空格。",
                    "改为单个空格。",
                )
            )
            break
        for match in re.finditer(r"[ \t]+[，。；：、！？）】》」』“”]", text):
            findings.append(
                Finding(
                    "WARN",
                    "D",
                    doc.location(line),
                    "中文全角标点前多了一个空格。",
                    "删去标点前的空格。",
                )
            )
            break

    variants: dict[str, list[int]] = {}
    for number, line in enumerate(doc.lines, start=1):
        for match in re.finditer(r"(?:US\$|USD)\s*/\s*tCO(?:2|₂)", line):
            key = "tCO₂" if match.group(0).endswith("₂") else "tCO2"
            variants.setdefault(key, []).append(number)
    if len(variants) > 1:
        detail = "；".join(
            f"{key}（{len(lines_found)} 处，首见第 {lines_found[0]} 行）"
            for key, lines_found in sorted(variants.items())
        )
        findings.append(
            Finding(
                "INFO",
                "D",
                doc.location(min(l for v in variants.values() for l in v)),
                f"碳价单位写法不统一：{detail}。",
                "全文统一为「USD/tCO₂」或「USD/tCO2」之一。",
            )
        )
    return findings


def _check_math(doc: Document) -> list[Finding]:
    findings: list[Finding] = []
    labels: dict[str, int] = {}

    def register(label: str | None, line: int) -> None:
        if not label:
            return
        if label in labels:
            findings.append(
                Finding(
                    "ERROR",
                    "E",
                    doc.location(line),
                    f"标签 {label} 重复定义（首次在第 {labels[label]} 行）。",
                    "为每个公式/图/表使用唯一标签。",
                )
            )
        else:
            labels[label] = line

    for block in doc.display_blocks:
        if not block.get("label"):
            findings.append(
                Finding(
                    "WARN",
                    "E",
                    doc.location(block["start"]),
                    "显示公式块缺少 `{#eq:...}` 标签。",
                    "在公式块结尾加 `{#eq:名字}`。",
                )
            )
        else:
            register(block["label"], block["end"])
    for image in doc.images:
        register(image.get("label"), image["line"])
    for table in doc.tables:
        register(table.get("label"), table["caption_line"] or table["start"])

    figure_labels = {i["label"] for i in doc.images if i.get("label")}
    table_labels = {t["label"] for t in doc.tables if t.get("label")}
    eq_labels = {b["label"] for b in doc.display_blocks if b.get("label")}

    for segment in doc.segments:
        if segment.kind != "math":
            continue
        content = segment.text[1:-1]
        if _has_cjk(content):
            findings.append(
                Finding(
                    "ERROR",
                    "E",
                    doc.location(segment.line),
                    "行内数学跨度里出现了中文字符。",
                    "把中文移到数学跨度之外。",
                )
            )
        if len(content) > 120:
            findings.append(
                Finding(
                    "WARN",
                    "E",
                    doc.location(segment.line),
                    f"行内数学跨度长达 {len(content)} 字符。",
                    "拆成多个跨度，或改为显示公式。",
                )
            )

    for segment in doc.prose_segments():
        for match in XREF_RE.finditer(segment.text):
            key = match.group("key").strip()
            resolved = False
            if key.startswith("fig:"):
                resolved = key in figure_labels
            elif key.startswith("eq:"):
                resolved = key in eq_labels
            elif key.startswith("tab:"):
                suffix = key[4:]
                resolved = key in table_labels or (
                    suffix.isdigit() and 1 <= int(suffix) <= len(doc.tables)
                )
            else:
                resolved = key in labels
            if not resolved:
                findings.append(
                    Finding(
                        "ERROR",
                        "E",
                        doc.location(segment.line),
                        f"交叉引用 [@{key}] 没有对应的定义标签。",
                        "补上对应标签，或改正引用键。",
                    )
                )
    return findings


def _check_headings(doc: Document) -> list[Finding]:
    findings: list[Finding] = []
    headings = doc.headings
    numbers: dict[str, int] = {}
    parsed: list[dict[str, Any]] = []
    for heading in headings:
        text = heading["text"]
        match = SECTION_NUMBER_RE.match(text)
        number = match.group("num") if match else None
        parsed.append({**heading, "number": number})
        if number:
            if number in numbers:
                findings.append(
                    Finding(
                        "ERROR",
                        "F",
                        doc.location(heading["line"]),
                        f"章节号 {number} 重复（首次在第 {numbers[number]} 行）。",
                        "改正重复的章节号。",
                    )
                )
            else:
                numbers[number] = heading["line"]
        if heading["level"] > 3:
            findings.append(
                Finding(
                    "INFO",
                    "F",
                    doc.location(heading["line"]),
                    f"标题层级为 h{heading['level']}，超过三级。",
                    "避免使用四级及更深标题。",
                )
            )

    # gaps inside each numbered family
    families: dict[str, dict[int, int]] = {}
    for item in parsed:
        number = item["number"]
        if not number or "." not in number:
            continue
        parent, _, child = number.rpartition(".")
        if child.isdigit():
            families.setdefault(parent, {}).setdefault(int(child), item["line"])
    for parent, children in sorted(families.items()):
        highest = max(children)
        missing = [i for i in range(1, highest + 1) if i not in children]
        if missing:
            found = ", ".join(f"{parent}.{i}" for i in missing)
            anchor = numbers.get(parent, min(children.values()))
            findings.append(
                Finding(
                    "WARN",
                    "F",
                    doc.location(anchor),
                    f"章节号序列有缺口：缺少 {found}。",
                    "补齐缺失的小节，或重排小节编号。",
                )
            )

    # level-2 headings without a number while siblings have numbers
    level_two = [h for h in parsed if h["level"] == 2]
    numbered_two = [h for h in level_two if h["number"]]
    if numbered_two:
        for heading in level_two:
            if heading["number"]:
                continue
            text = heading["text"].strip()
            if text in UNNUMBERED_SECTION_NAMES:
                continue
            if re.match(r"^[A-Z]\.", text):
                continue
            findings.append(
                Finding(
                    "INFO",
                    "F",
                    doc.location(heading["line"]),
                    f"同级标题「{text}」没有编号，而其它同级标题带编号。",
                    "统一编号风格（或在检查器中登记为例外）。",
                )
            )

    # section 5 specifics
    section_five = None
    for index, heading in enumerate(parsed):
        if heading["level"] == 2 and heading["number"] == "5":
            section_five = index
            break
    if section_five is not None:
        end = len(parsed)
        for index in range(section_five + 1, len(parsed)):
            if parsed[index]["level"] <= 2:
                end = index
                break
        for item in parsed[section_five + 1 : end]:
            if item["level"] == 3 and item["number"]:
                child = item["number"].split(".")[-1]
                if not child.isdigit() or not (1 <= int(child) <= 5):
                    findings.append(
                        Finding(
                            "WARN",
                            "F",
                            doc.location(item["line"]),
                            f"§5 下的三级标题编号为 {item['number']}，不在 5.1–5.5 之内。",
                            "改为 5.1–5.5 之间的编号。",
                        )
                    )
    for segment in doc.prose_segments():
        if re.match(r"^\*\*\s*5\.\d+\s", segment.text):
            findings.append(
                Finding(
                    "WARN",
                    "F",
                    doc.location(segment.line),
                    "§5 里仍有「**5.x …**」式行内加粗小节标题。",
                    "改写为真正的三级标题「### 5.x …」。",
                )
            )
    return findings


def _references_range(doc: Document) -> tuple[int, int] | None:
    """Line range of the reference list, or ``None`` when there is none."""
    ref_heading = None
    for heading in doc.headings:
        if "参考文献" in heading["text"].strip():
            ref_heading = heading
            break
    if ref_heading is None:
        return None
    end = len(doc.lines)
    for heading in doc.headings:
        if heading["line"] > ref_heading["line"] and heading["level"] <= ref_heading["level"]:
            end = heading["line"] - 1
            break
    return ref_heading["line"], end


def _check_references(doc: Document) -> list[Finding]:
    findings: list[Finding] = []
    ref_heading = None
    for heading in doc.headings:
        text = heading["text"].strip()
        if "参考文献" in text:
            ref_heading = heading
            break
    if ref_heading is None:
        findings.append(
            Finding(
                "INFO",
                "G",
                doc.location(1),
                "稿件中没有「参考文献」章节，无法核对引用。",
                "补上「## 参考文献」并列出全部条目。",
            )
        )
        return findings

    end = len(doc.lines)
    for heading in doc.headings:
        if heading["line"] > ref_heading["line"] and heading["level"] <= ref_heading["level"]:
            end = heading["line"] - 1
            break

    entries: list[dict[str, Any]] = []
    for number in range(ref_heading["line"] + 1, end + 1):
        line = doc.lines[number - 1]
        match = REF_ENTRY_RE.match(line.strip())
        if match:
            entries.append(
                {
                    "number": int(match.group("num")),
                    "line": number,
                    "text": match.group("text"),
                }
            )
    if not entries:
        findings.append(
            Finding(
                "WARN",
                "G",
                doc.location(ref_heading["line"]),
                "参考文献章节里没有解析到任何「1. …」条目。",
                "按「1. 作者. 题名[类型]. …」的格式列出条目。",
            )
        )
        return findings

    for entry in entries:
        if not re.search(r"\[(J|EB/OL|R|M|C)(/[^]]*)?\]", entry["text"]):
            findings.append(
                Finding(
                    "WARN",
                    "G",
                    doc.location(entry["line"]),
                    f"参考文献 {entry['number']} 缺少 GB/T 7714 文献类型标识（[J]/[EB/OL]/[R]/[M]/[C]）。",
                    "在条目末尾补上类型标识。",
                )
            )

    expected = list(range(1, len(entries) + 1))
    actual = [e["number"] for e in entries]
    if actual != expected:
        findings.append(
            Finding(
                "ERROR",
                "G",
                doc.location(entries[0]["line"]),
                f"参考文献编号不连续：实际为 {actual}，应为 1..{len(entries)}。",
                "重新编号，使序号从 1 起连续。",
            )
        )

    entry_numbers = {e["number"] for e in entries}
    ref_range = _references_range(doc)
    cited: set[int] = set()
    for segment in doc.prose_segments():
        stripped = segment.text.strip()
        if ref_range and ref_range[0] <= segment.line <= ref_range[1]:
            # a reference entry itself, not an in-text citation
            continue
        for match in CITATION_RE.finditer(segment.text):
            number = int(match.group("num"))
            cited.add(number)
            if number not in entry_numbers:
                findings.append(
                    Finding(
                        "ERROR",
                        "G",
                        doc.location(segment.line),
                        f"正文引用 [{number}]，但参考文献中没有第 {number} 条。",
                        "补上该条目，或改正引用编号。",
                    )
                )
    for entry in entries:
        if entry["number"] not in cited:
            findings.append(
                Finding(
                    "WARN",
                    "G",
                    doc.location(entry["line"]),
                    f"参考文献 {entry['number']} 在正文中从未被引用。",
                    "在正文中引用该条目，或删除它。",
                )
            )
    return findings


def _check_artefacts(doc: Document, repo_root: Path) -> tuple[list[Finding], list[dict[str, Any]]]:
    findings: list[Finding] = []
    rows: list[dict[str, Any]] = []
    normalized = _normalize(doc.text)
    tokens = _numeric_tokens(doc.text)
    for check in ARTEFACT_CHECKS:
        path = repo_root / check.artefact
        row: dict[str, Any] = {
            "artefact": check.artefact,
            "key": check.key,
            "label": check.label,
            "value": None,
            "forms": [],
            "found": False,
            "matched": None,
        }
        if not path.exists():
            row["found"] = None
            row["matched"] = "artefact missing"
            rows.append(row)
            findings.append(
                Finding(
                    "INFO",
                    "H",
                    f"{check.artefact}:{check.key}",
                    f"产物 {check.artefact} 不存在，无法核对「{check.label}」。",
                    "先生成该产物，或忽略这一项。",
                )
            )
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            value = _artefact_value(data, check.key)
        except (KeyError, ValueError, json.JSONDecodeError) as exc:
            row["found"] = None
            row["matched"] = f"unreadable: {exc}"
            rows.append(row)
            findings.append(
                Finding(
                    "INFO",
                    "H",
                    f"{check.artefact}:{check.key}",
                    f"产物 {check.artefact} 的键 {check.key} 无法读取（{exc}）。",
                    "检查产物结构是否变化。",
                )
            )
            continue
        forms = _value_forms(value) | set(check.extra_forms)
        row["value"] = value
        row["forms"] = sorted(forms)
        # Numeric matching is authoritative: it compares the manuscript's
        # rounding of a number with the artefact value.  Extra forms are
        # phrase-shaped renderings ("25/30", "30 个月") that no parser sees.
        matched = _match_value(value, tokens)
        if matched is None:
            matched = next(
                (form for form in check.extra_forms if form in doc.text),
                None,
            )
        row["matched"] = matched
        row["found"] = matched is not None
        rows.append(row)
        if matched is None:
            findings.append(
                Finding(
                    "ERROR",
                    "H",
                    doc.location(1),
                    f"稿件不再陈述产物值：{check.label}（{check.artefact} → {check.key} = {value!r}）。",
                    "把该数字写回正文，或更新产物后重跑检查。",
                )
            )
    return findings, rows


# ---------------------------------------------------------------------------
# public API
# ---------------------------------------------------------------------------


def check_manuscript(
    draft_path: str | Path = "paper/draft.md",
    repo_root: str | Path | None = None,
) -> dict[str, Any]:
    """Audit the manuscript and return findings, counts and collected sections."""

    root = Path(repo_root).resolve() if repo_root else _default_repo_root()
    draft = Path(draft_path)
    if not draft.is_absolute():
        draft = root / draft
    if not draft.exists():
        result = {
            "findings": [
                Finding(
                    "ERROR",
                    "A",
                    draft.as_posix(),
                    "稿件文件不存在。",
                    "检查 --draft 路径。",
                ).as_dict()
            ],
            "counts": {"ERROR": 1, "WARN": 0, "INFO": 0},
            "sections": {},
        }
        return result

    text = draft.read_text(encoding="utf-8")
    doc = _analyse_document(draft, text)

    findings: list[Finding] = []
    findings.extend(_check_figures(doc))
    findings.extend(_check_tables(doc))
    findings.extend(_check_currency(doc))
    findings.extend(_check_typography(doc))
    findings.extend(_check_math(doc))
    findings.extend(_check_headings(doc))
    findings.extend(_check_references(doc))
    artefact_findings, artefact_rows = _check_artefacts(doc, root)
    findings.extend(artefact_findings)

    counts = {"ERROR": 0, "WARN": 0, "INFO": 0}
    for finding in findings:
        counts[finding.severity] = counts.get(finding.severity, 0) + 1

    order = {severity: index for index, severity in enumerate(SEVERITIES)}
    findings.sort(key=lambda f: (order.get(f.severity, 9), f.group, f.location))

    sections = {
        "draft": draft.as_posix(),
        "figures": {
            "count": len(doc.images),
            "items": [
                {
                    "number": image["number"],
                    "line": image["line"],
                    "alt": image["alt"],
                    "label": image.get("label"),
                }
                for image in doc.images
            ],
        },
        "tables": {
            "count": len(doc.tables),
            "items": [
                {
                    "number": table["number"],
                    "line": table["start"],
                    "caption": (table.get("caption") or {}).get("text"),
                    "label": table.get("label"),
                }
                for table in doc.tables
            ],
        },
        "headings": [
            {
                "level": heading["level"],
                "text": heading["text"],
                "line": heading["line"],
            }
            for heading in doc.headings
        ],
        "display_math_blocks": doc.display_blocks,
        "artefacts": artefact_rows,
    }
    return {
        "findings": [finding.as_dict() for finding in findings],
        "counts": counts,
        "sections": sections,
    }


# ---------------------------------------------------------------------------
# report rendering
# ---------------------------------------------------------------------------


def _escape(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def write_report(result: dict[str, Any], out_path: str | Path) -> Path:
    """Render the Markdown report to ``out_path``."""

    out = Path(out_path)
    if out.parent and not out.parent.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
    findings = result.get("findings", [])
    counts = result.get("counts", {})
    sections = result.get("sections", {})

    lines: list[str] = []
    lines.append("# 稿件提交前一致性检查报告")
    lines.append("")
    lines.append(f"- 稿件：`{sections.get('draft', '?')}`")
    lines.append(
        f"- 图：{sections.get('figures', {}).get('count', 0)} 个；"
        f"表：{sections.get('tables', {}).get('count', 0)} 个；"
        f"标题：{len(sections.get('headings', []))} 个"
    )
    lines.append("")
    lines.append("## 一、严重度统计")
    lines.append("")
    lines.append("| 严重度 | 数量 |")
    lines.append("|---|---|")
    for severity in SEVERITIES:
        lines.append(f"| {severity} | {counts.get(severity, 0)} |")
    lines.append("")

    for group in GROUP_ORDER:
        if group == "H":
            continue
        rows = [f for f in findings if f.get("group") == group]
        lines.append(f"## {GROUP_TITLES[group]}（检查组 {group}）")
        lines.append("")
        if rows:
            lines.append("| 严重度 | 位置 | 问题 | 建议 |")
            lines.append("|---|---|---|---|")
            for row in rows:
                lines.append(
                    "| {sev} | {loc} | {msg} | {fix} |".format(
                        sev=row.get("severity", ""),
                        loc=_escape(str(row.get("location", ""))),
                        msg=_escape(str(row.get("message", ""))),
                        fix=_escape(str(row.get("fix", ""))),
                    )
                )
        else:
            lines.append("（无发现）")
        lines.append("")

    lines.append("## 数字与产物一致性")
    lines.append("")
    lines.append(
        "读取 `data/processed/` 下的已入库产物，逐项核对正文是否仍然陈述该数值。"
    )
    lines.append("")
    lines.append("| 产物 | 键 | 说明 | 规范值 | 稿件中的写法 | 状态 |")
    lines.append("|---|---|---|---|---|---|")
    for row in sections.get("artefacts", []):
        found = row.get("found")
        if found is None:
            status = "⚠ 产物缺失"
            matched = row.get("matched") or ""
        elif found:
            status = "✓ 一致"
            matched = row.get("matched") or ""
        else:
            status = "✗ 缺失"
            matched = "—"
        value = row.get("value")
        lines.append(
            "| {art} | `{key}` | {label} | {value} | {matched} | {status} |".format(
                art=_escape(row.get("artefact", "")),
                key=_escape(row.get("key", "")),
                label=_escape(row.get("label", "")),
                value="—" if value is None else _escape(repr(value)),
                matched=_escape(str(matched)),
                status=status,
            )
        )
    lines.append("")
    rows = [f for f in findings if f.get("group") == "H"]
    if rows:
        lines.append("| 严重度 | 位置 | 问题 | 建议 |")
        lines.append("|---|---|---|---|")
        for row in rows:
            lines.append(
                "| {sev} | {loc} | {msg} | {fix} |".format(
                    sev=row.get("severity", ""),
                    loc=_escape(str(row.get("location", ""))),
                    msg=_escape(str(row.get("message", ""))),
                    fix=_escape(str(row.get("fix", ""))),
                )
            )
        lines.append("")

    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return out


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check the manuscript for typesetting and consistency defects."
    )
    parser.add_argument("--draft", default="paper/draft.md", help="manuscript path")
    parser.add_argument(
        "--out", default="paper/submission-check.md", help="report output path"
    )
    parser.add_argument(
        "--repo-root", default=None, help="repository root (default: inferred)"
    )
    parser.add_argument(
        "--strict", action="store_true", help="also fail on WARN findings"
    )
    parser.add_argument("--json", action="store_true", help="print findings as JSON")
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="run the checks without writing the report file",
    )
    args = parser.parse_args(argv)

    result = check_manuscript(args.draft, args.repo_root)
    if not args.check_only:
        write_report(result, args.out)

    counts = result["counts"]
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        target = "(not written)" if args.check_only else args.out
        print(
            "ERROR={ERROR} WARN={WARN} INFO={INFO} -> {out}".format(
                ERROR=counts.get("ERROR", 0),
                WARN=counts.get("WARN", 0),
                INFO=counts.get("INFO", 0),
                out=target,
            )
        )
    if counts.get("ERROR", 0):
        return 1
    if args.strict and counts.get("WARN", 0):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
