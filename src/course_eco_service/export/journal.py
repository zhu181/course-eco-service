"""Render ``paper/draft.md`` as a 地理学报-style XeLaTeX manuscript.

The Word template supplied by the user (``20190408223048.docx``) defines the
target layout; ``paper/journal/actageo.cls`` encodes that layout as a LaTeX
class.  This module reuses the repository's Markdown -> LaTeX converter
(:mod:`course_eco_service.export.latex`) for the body text, then reshapes the
front matter, headings, captions and references to the journal convention.

The Markdown draft remains the single source of truth: the generated
``paper/journal/main.tex`` must not be edited by hand.

Usage::

    python -m course_eco_service.export.journal
    python -m course_eco_service.export.journal --draft paper/draft.md --out paper/journal/main.tex
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from . import latex

__all__ = ["build", "main", "DEFAULT_DRAFT", "DEFAULT_OUT", "CLASS_OUT"]

REPO_ROOT = latex.REPO_ROOT
DEFAULT_DRAFT = REPO_ROOT / "paper" / "draft.md"
DEFAULT_OUT = REPO_ROOT / "paper" / "journal" / "main.tex"
CLASS_OUT = REPO_ROOT / "paper" / "journal" / "actageo.cls"

# --------------------------------------------------------------------------
# Front matter supplied by this project (the Markdown draft has no author
# block and no English abstract; the Word template only carried placeholders).
# --------------------------------------------------------------------------
CN_AUTHOR = "课程论文作者（请补充姓名与顺序）"
CN_AFFILIATION = "（单位信息请补充）"
EN_AUTHOR = "Course paper author (to be supplied)"
EN_AFFILIATION = "(Affiliation to be supplied)"

EN_TITLE = (
    "What Can Prediction Markets Do for Ecosystem Services? "
    "Scenario Weights, Calibration Evidence, and the Boundary of Monetization"
)

EN_ABSTRACT = (
    "Ecosystem services are non-market public goods whose value cannot be formed through ordinary "
    "transactions. Contingent valuation can estimate such values but elicits preferences once and for "
    "all, without updating as events and policies unfold. Prediction markets use real money to bet on "
    "climate events; prices update continuously and their settlement rules are auditable. A price is a "
    "probability, whereas willingness to pay is a monetized marginal utility; treating the former as "
    "the latter is a known dead end. This paper takes a narrower step: it makes the chain from contract "
    "prices to implied probability distributions, calibration tests, scenario weighting and service-value "
    "intervals auditable, and marks the strength of evidence at each link. On 30 settled monthly global "
    "temperature-anomaly ladders, the market-implied distribution is consistent with settlement outcomes "
    "at the bucket level (mean probability assigned to the realized bucket 0.662; mode hit rate 83\\%; "
    "paired p = 5.0×10$^{-5}$), and the tests can only rule out miscalibration on the order of more than "
    "20 percentage points. Used as scenario weights in a present-value framework for service flows, market "
    "information shifts the central scenario by +51\\% in the same direction in all 30 months but contributes "
    "almost no risk premium; 99.2\\% of value variance comes from the external shadow price. Across ten "
    "candidate service interfaces, the only closed coupling is daily extreme heat to heat-related health "
    "damage and cooling services: market-implied damage is of the same order as the truth, whereas the "
    "climatological approach underestimates it by about 27\\%. Stormwater regulation and slope protection each "
    "hit a stopping condition because an undefined denominator and a missing damage function stand between "
    "gross avoided losses and service-flow present value. The platform lists no contract settled on a service "
    "price (24 search terms, 400 events, zero genuine description-level hits; a positive control confirms a "
    "topic gap rather than a platform capability gap). The conclusion is that the market leg is usable at the "
    "scenario layer but unreachable at the monetization layer: its proper use is to update the central scenario "
    "of future service flows, not to compress valuation intervals or create risk premiums. Prices can also be "
    "read as market participants' expectations; when expectations feed back through insurance, investment and "
    "policy, objective and expectation-consistent service present values are two separate accounts. This paper "
    "estimates only the present value weighted by market beliefs; the reflexive component is left as a testable "
    "proposition."
)

EN_KEYWORDS = (
    "ecosystem services; prediction markets; implied probability; scenario weights; "
    "calibration test; commensurability protocol; stopping condition"
)

FIGURE_CAPTIONS_EN = {
    1: "Ladder structure, leg-price evolution and pre-settlement overround",
    2: "Monthly calibration comparison between the market and the climatological baseline",
    3: "Minimum detectable shift and test power",
    4: "Present value of service flows and uncertainty intervals",
    5: "Variance decomposition of service value",
}

TABLE_CAPTIONS_EN = {
    1: "Data sources and freeze handling",
    2: "Attributes of the main case: monthly global temperature anomaly ladders",
    3: "Four explicit transformations in the commensurability protocol",
    4: "Responsibility allocation across the three stages of the value chain",
    5: "Notation and meaning of key symbols",
    6: "Identification assumptions and their status",
    7: "Comparison of first-release and current-revised GISTEMP bucket assignments",
    8: "Four-arm calibration comparison over 30 settled months",
    9: "Central-scenario present value under market-implied scenarios (30-month mean)",
    10: "Risk-neutral versus certainty-equivalent present values",
    11: "One-factor variance decomposition of service value",
    12: "Three-gate assessment of ten candidate service interfaces",
    13: "Market distribution, climatological distribution and observed temperature in the summer window (10 cities × 7 days)",
    14: "Three readings of the same price",
    15: "Main-case figures under contract-end and post-publication readings (same frozen snapshot and estimator)",
}

# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
_HEADING_RE = re.compile(
    r"^\\(?P<cmd>section|subsection|subsubsection|paragraph|subparagraph)\{(?P<text>.*)\}$"
)
_NUMBER_RE = re.compile(r"^\s*\d+(?:\.\d+)*\.?\s*")
_FULL_CAPTION_RE = re.compile(r"^\\caption\{(?P<prefix>图|表)\s*(?P<num>\d+)[：:]\s*(?P<text>.*)\}$")
_URL_RE = re.compile(r"https?://[^\s\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]+")


def _wrap_urls(line: str) -> str:
    """Turn escaped bare URLs into breakable \\url commands.

    Trailing sentence punctuation is captured before unescaping: the
    ``\\&`` -> ``&`` replacements shorten the URL, so slicing the tail
    off the *original* match afterwards would copy stray characters.
    """
    def repl(match: re.Match[str]) -> str:
        url = match.group(0)
        bare = url.rstrip(".,;")
        tail = url[len(bare):]
        for escaped, plain in ((r"\%", "%"), (r"\_", "_"), (r"\&", "&"),
                               (r"\#", "#"), (r"\{", "{"), (r"\}", "}")):
            bare = bare.replace(escaped, plain)
        return "\\url{%s}%s" % (bare, tail)
    return _URL_RE.sub(repl, line)


def _shift_heading(line: str) -> str:
    """Remove source numbering and map draft levels onto journal levels."""
    m = _HEADING_RE.match(line)
    if m is None:
        return line
    cmd = m.group("cmd")
    text = m.group("text")
    shifted = {
        "section": "section",
        "subsection": "section",
        "subsubsection": "subsection",
        "paragraph": "subsubsection",
        "subparagraph": "paragraph",
    }[cmd]
    if shifted == "section":
        # Journal sections are numbered automatically by LaTeX. Lower levels
        # keep the numbers written in the Markdown source (1.1, 4.6.1, A.).
        text = _NUMBER_RE.sub("", text)
    return "\\%s{%s}" % (shifted, text)


def _extract_front_matter(lines: list[str]) -> tuple[list[str], str, str]:
    """Return (journal front matter lines, remaining lines, collected warnings)."""
    warnings: list[str] = []

    # The first heading is the paper title; the following quote is the
    # course-draft note, which is not part of a journal submission.
    title_text = ""
    for i, line in enumerate(lines):
        m = _HEADING_RE.match(line)
        if m and m.group("cmd") == "section":
            title_text = m.group("text")
            del lines[i]
            break
    else:
        warnings.append("title heading not found; using fallback title")
        title_text = "论文标题"

    # Remove the draft-note quote block right after the title.
    for i, line in enumerate(lines):
        if line.strip() == "\\begin{quote}":
            j = i
            while j < len(lines) and lines[j].strip() != "\\end{quote}":
                j += 1
            if j < len(lines):
                del lines[i : j + 1]
            break

    # Abstract + keywords live between the 摘要 heading and the first section.
    abs_start = None
    for i, line in enumerate(lines):
        if line.strip() in {r"\subsection{摘要}", r"\section{摘要}"}:
            abs_start = i
            break
    if abs_start is None:
        warnings.append("abstract heading not found; front matter is incomplete")
        abstract_lines: list[str] = []
        keywords = "关键词（请补充）"
    else:
        del lines[abs_start]
        end = len(lines)
        for i in range(abs_start, len(lines)):
            if _HEADING_RE.match(lines[i]):
                end = i
                break
        abstract_lines = [
            ln for ln in lines[abs_start:end] if ln.strip() and ln.strip() != "\\medskip"
        ]
        keywords = "关键词（请补充）"
        for i in range(len(abstract_lines) - 1, -1, -1):
            if abstract_lines[i].startswith("关键词："):
                keywords = abstract_lines[i].split("：", 1)[1].strip()
                del abstract_lines[i]
                break
        del lines[abs_start:end]

    # Split the Chinese title into main title + optional subtitle at the first colon.
    if "：" in title_text:
        main_title, subtitle = title_text.split("：", 1)
    else:
        main_title, subtitle = title_text, ""
    ctitle = "\\ctitle{%s}" % main_title
    if subtitle:
        ctitle = "\\ctitle[%s]{%s}" % (subtitle, main_title)

    front = [
        ctitle,
        "\\cauthor{%s}" % CN_AUTHOR,
        "\\caffiliation{%s}" % CN_AFFILIATION,
        "\\begin{cabstract}",
        *abstract_lines,
        "\\end{cabstract}",
        "\\ckeywords{%s}" % keywords,
        "",
    ]
    return front, lines, "; ".join(warnings)


def _reshape_references(lines: list[str]) -> None:
    """Merge the bibliography lists into one journal reference environment."""
    for i, line in enumerate(lines):
        if line.strip() not in {r"\section{参考文献}", r"\subsection{参考文献}"}:
            continue
        end = len(lines)
        for j in range(i + 1, len(lines)):
            if _HEADING_RE.match(lines[j]):
                end = j
                break
        block = [_wrap_urls(ln) for ln in lines[i + 1 : end]
                 if ln.strip() not in {"\\begin{enumerate}", "\\end{enumerate}"}]
        lines[i + 1 : end] = ["\\begin{references}", *block, "\\end{references}", ""]
        return


def _merge_enumerates(lines: list[str]) -> list[str]:
    """Join consecutive one-item Markdown lists into one numbered list."""
    out: list[str] = []
    i = 0
    while i < len(lines):
        if lines[i].strip() != "\\begin{enumerate}":
            out.append(lines[i])
            i += 1
            continue
        items: list[str] = []
        j = i
        while True:
            k = j + 1
            while k < len(lines) and lines[k].strip() != "\\end{enumerate}":
                k += 1
            if k >= len(lines):
                out.extend(lines[i:])
                i = len(lines)
                break
            items.extend(lines[j + 1 : k])
            nxt = k + 1
            while nxt < len(lines) and not lines[nxt].strip():
                nxt += 1
            if nxt < len(lines) and lines[nxt].strip() == "\\begin{enumerate}":
                j = nxt
                continue
            out.append("\\begin{enumerate}")
            out.extend(items)
            out.append("\\end{enumerate}")
            i = k + 1
            break
    return out


def _fit_tables(lines: list[str]) -> list[str]:
    """Make every tabular fit the text block without ever enlarging it.

    Narrow tables keep their natural (uniform 7.5pt) size; only tables
    wider than the text block are scaled down, via the ``agfittable``
    environment defined in actageo.cls.  The blanket
    ``\\resizebox{\\textwidth}{!}`` used before also blew narrow tables
    up to full width, which produced oversized table fonts.
    """
    out: list[str] = []
    i = 0
    while i < len(lines):
        if not lines[i].startswith("\\begin{table}"):
            out.append(lines[i])
            i += 1
            continue
        j = i
        while j < len(lines) and not lines[j].startswith("\\end{table}"):
            j += 1
        out.extend(_to_agfittable(lines[i : j + 1]))
        i = j + 1
    return out


_RESIZE_OPEN = "\\resizebox{\\textwidth}{!}{%"

# 184mm page minus 2x20mm margins; 2x6pt \tabcolsep per column.
_TEXTWIDTH_PT = 409.0
_TABPAD_PT = 12.0
_PCOL_FLOOR_PT = 24.0

_TABULAR_SPEC_RE = re.compile(r"\\begin\{tabular\}\{(?P<spec>[^}]*)\}")
_RULE_LINES = ("\\toprule", "\\midrule", "\\bottomrule")


def _strip_markup(cell: str) -> str:
    """Reduce a LaTeX cell to plain text for width estimation."""
    prev = None
    while prev != cell:
        prev = cell
        cell = re.sub(r"\\[a-zA-Z]+\*?\{([^{}]*)\}", r"\1", cell)
    for esc, plain in ((r"\&", "&"), (r"\%", "%"), (r"\_", "_"),
                       (r"\#", "#"), (r"\$", "$")):
        cell = cell.replace(esc, plain)
    return cell.replace("$", "").replace("\\", "")


def _char_w(ch: str) -> float:
    o = ord(ch)
    if o >= 0x2E80 or 0xFF00 <= o <= 0xFFEF or 0x3000 <= o <= 0x303F:
        return 7.5                # CJK / fullwidth: one em
    if ch.isupper() or ch.isdigit():
        return 5.2
    if ch.islower():
        return 3.9
    return 2.6


def _cell_width_pt(cell: str) -> float:
    return sum(_char_w(ch) for ch in _strip_markup(cell))


# Unbreakable token = a maximal run of non-space, non-CJK characters;
# xeCJK can break around CJK freely but never inside such a run.
_TOKEN_RE = re.compile(r"[^\s\u2E80-\u9FFF\u3000-\u303F\uFF00-\uFFEF]+")


def _col_token_floor_pt(rows: list[list[str]], i: int) -> float:
    best = 0.0
    for r in rows:
        for tok in _TOKEN_RE.findall(_strip_markup(r[i])):
            best = max(best, sum(_char_w(c) for c in tok))
    return best


def _pcol_spec(letter: str, width_pt: float) -> str:
    w = "%.1fpt" % width_pt
    if letter == "c":
        return ">{\\centering\\arraybackslash}p{%s}" % w
    if letter == "r":
        return ">{\\raggedleft\\arraybackslash}p{%s}" % w
    return "p{%s}" % w


def _widen_to_pcolumns(block: list[str]) -> list[str]:
    """Give an over-wide tabular fixed-width wrapping columns.

    Widths are estimated from cell contents; only tables whose estimated
    natural width exceeds the text block are rewritten.  A p-column table
    is exactly \\textwidth wide, so it never triggers the shrink-to-fit
    path and keeps the same 7.5pt table font as every other table.
    """
    for k, ln in enumerate(block):
        m = _TABULAR_SPEC_RE.search(ln)
        if m is None:
            continue
        spec = [c for c in m.group("spec") if c in "lcr"]
        if not spec:
            return block
        end = next(j for j, x in enumerate(block) if x.startswith("\\end{tabular}"))
        rows = []
        for ln2 in block[k + 1 : end]:
            s = ln2.strip()
            if s in _RULE_LINES or not s:
                continue
            rows.append([c.strip() for c in s.rstrip("\\").rstrip(" ").split(" & ")])
        ncols = len(spec)
        if not rows or any(len(r) != ncols for r in rows):
            return block
        ests = [max(_cell_width_pt(r[i]) for r in rows) for i in range(ncols)]
        natural = sum(ests) + _TABPAD_PT * ncols
        if natural <= _TEXTWIDTH_PT:
            return block
        avail = _TEXTWIDTH_PT - _TABPAD_PT * ncols
        # Every column must at least fit its widest unbreakable token,
        # otherwise the cell overflows instead of wrapping.  The remaining
        # space is shared proportionally to how much each column wants
        # beyond that floor, so the total is exactly the text width.
        floors = [max(_PCOL_FLOOR_PT, _col_token_floor_pt(rows, i))
                  for i in range(ncols)]
        slacks = [max(0.0, ests[i] - floors[i]) for i in range(ncols)]
        if sum(floors) >= avail:
            scale = avail / sum(floors)
            widths = [f * scale for f in floors]
        else:
            rest = avail - sum(floors)
            slack_total = sum(slacks) or 1.0
            widths = [floors[i] + rest * slacks[i] / slack_total
                      for i in range(ncols)]
        new_spec = " ".join(_pcol_spec(spec[i], widths[i]) for i in range(ncols))
        block[k] = _TABULAR_SPEC_RE.sub(
            lambda _: "\\begin{tabular}{%s}" % new_spec, ln)
        return block
    return block


def _to_agfittable(block: list[str]) -> list[str]:
    """Unwrap any resizebox, widen over-wide tabulars to p-columns, then
    keep agfittable as a shrink-only safety net."""
    for k, ln in enumerate(block):
        if ln.strip() == _RESIZE_OPEN:
            for m in range(len(block) - 1, k, -1):
                if block[m].strip() == "}":
                    block = block[:k] + block[k + 1 : m] + block[m + 1 :]
                    break
            break
    block = _widen_to_pcolumns(block)
    centre = next((k for k, ln in enumerate(block) if ln.strip() == "\\centering"), None)
    caption = next((k for k, ln in enumerate(block) if ln.strip().startswith("\\caption{")), None)
    if centre is None or caption is None or caption <= centre:
        return block
    return (block[: centre + 1] + ["\\begin{agfittable}"]
            + block[centre + 1 : caption] + ["\\end{agfittable}"]
            + block[caption:])


def _add_english_captions(lines: list[str]) -> list[str]:
    out: list[str] = []
    for line in lines:
        m = _FULL_CAPTION_RE.match(line.strip())
        if m is None:
            out.append(line)
            continue
        kind, num, text = m.group("prefix"), int(m.group("num")), m.group("text")
        table = TABLE_CAPTIONS_EN if kind == "表" else FIGURE_CAPTIONS_EN
        english = table.get(num)
        out.append("\\caption{%s}" % text)
        if english:
            label = "Tab." if kind == "表" else "Fig."
            out.append("\\engcap{%s %d  %s}" % (label, num, english))
    return out


def build(draft_path: Path | str = DEFAULT_DRAFT, out_path: Path | str | None = None) -> tuple[str, dict]:
    """Build the journal-style LaTeX source; return ``(source, report)``."""
    draft_path = Path(draft_path)
    tex, report = latex.build(draft_path)
    body = tex.partition("\\begin{document}")[2].rpartition("\\end{document}")[0]
    lines = body.strip("\n").splitlines()

    front, lines, warnings = _extract_front_matter(lines)
    lines = [_shift_heading(line) for line in lines]
    # Keep floats next to the paragraph/caption that introduces them.
    lines = [line.replace("\\begin{table}[htbp]", "\\begin{table}[H]")
                  .replace("\\begin{figure}[htbp]", "\\begin{figure}[H]")
             for line in lines]
    _reshape_references(lines)
    lines = _merge_enumerates(lines)
    lines = _fit_tables(lines)
    lines = _add_english_captions(lines)

    english_front = [
        "\\etitle{%s}" % EN_TITLE,
        "\\eauthor{%s}" % EN_AUTHOR,
        "\\eaffiliation{%s}" % EN_AFFILIATION,
        "\\begin{eabstract}",
        EN_ABSTRACT,
        "\\end{eabstract}",
        "\\ekeywords{%s}" % EN_KEYWORDS,
    ]

    source = (
        "% Generated from paper/draft.md by course_eco_service.export.journal.\n"
        "% Do not edit by hand; edit the Markdown draft and regenerate.\n"
        "\\documentclass[UTF8]{actageo}\n"
        "\\graphicspath{{../../figures/}{../figures/}}\n"
        "\\begin{document}\n"
        "% Fill in the journal volume/issue/date when known.\n"
        "\\setagvol{第 xx 卷 第 x 期}\n"
        "\\setagdate{20xx 年 x 月}\n"
        "\\setagenvol{Vol. xx, No. x}\n"
        "\\setagendate{Month, 20xx}\n"
        + "\n".join(front + lines + [""] + english_front)
        + "\n\\end{document}\n"
    )

    if out_path is not None:
        out = Path(out_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(source, encoding="utf-8")

    report = dict(report)
    report.update(
        {
            "template": str(CLASS_OUT),
            "source_length": len(source),
            "journal_warnings": warnings,
            "english_captions": len(FIGURE_CAPTIONS_EN) + len(TABLE_CAPTIONS_EN),
        }
    )
    return source, report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--draft", default=str(DEFAULT_DRAFT))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args(argv)

    source, report = build(args.draft, args.out)
    print("journal LaTeX: %s" % args.out)
    print("  bytes       : %d" % report["source_length"])
    print("  headings    : %d" % report["headings"])
    print("  tables      : %d" % report["tables"])
    print("  figures     : %d" % report["images_referenced"])
    print("  en captions : %d" % report["english_captions"])
    if report["journal_warnings"]:
        print("  WARN        : %s" % report["journal_warnings"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
