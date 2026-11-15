"""Convert ``paper/draft.md`` into a XeLaTeX/ctexart document.

Design goals
------------
* stdlib only, offline, re-runnable (idempotent).
* Robust to content we have never seen: every block that is not understood is
  degraded gracefully instead of raising.
* Chinese-capable: ``\\documentclass[UTF8,11pt]{ctexart}`` + XeLaTeX.

Usage
-----
    python -m course_eco_service.export.latex
    python -m course_eco_service.export.latex --draft paper/draft.md --out paper/latex/main.tex
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any

__all__ = ["build", "main", "REPO_ROOT", "DEFAULT_DRAFT", "DEFAULT_OUT"]

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DRAFT = REPO_ROOT / "paper" / "draft.md"
DEFAULT_OUT = REPO_ROOT / "paper" / "latex" / "main.tex"

FIGURE_DIR = REPO_ROOT / "figures"

#: Preference order when several renditions of the same figure exist.
#: ``.pdf`` and ``.png`` are directly usable by ``graphicx``; ``.svg`` needs
#: extra tooling, so it is only reported (and used as a last-resort note).
FIGURE_PREFERENCE = (".pdf", ".svg", ".png")
GRAPHICX_USABLE = (".pdf", ".png")

# --------------------------------------------------------------------------
# escaping helpers
# --------------------------------------------------------------------------

_TEXT_ESCAPES = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
    "<": r"\textless{}",
    ">": r"\textgreater{}",
    "|": r"\textbar{}",
}

_TEXT_ESCAPE_RE = re.compile("|".join(re.escape(k) for k in _TEXT_ESCAPES))


def escape_text(text: str) -> str:
    """Escape LaTeX specials in *plain* text (Chinese/UTF-8 passes through)."""
    return _TEXT_ESCAPE_RE.sub(lambda m: _TEXT_ESCAPES[m.group(0)], text)


def _escape_verbatim(text: str) -> str:
    """Escape specials for use inside ``\\texttt{}``."""
    out = escape_text(text)
    # \textbackslash{} inside \texttt is fine, but braces were escaped already.
    return out


# --------------------------------------------------------------------------
# inline markdown -> LaTeX
# --------------------------------------------------------------------------

_CODE_SPAN_RE = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", re.DOTALL)
_MATH_RE = re.compile(r"(\$\$.+?\$\$|\$[^$\n]+?\$)", re.DOTALL)
_LINK_RE = re.compile(r"\[([^\]]*?)\]\(([^)\s]+)\)")
_IMAGE_RE = re.compile(r"!\[([^\]]*?)\]\(([^)\s]+)\)")
_BOLD_RE = re.compile(r"\*\*(.+?)\*\*", re.DOTALL)
_ITALIC_RE = re.compile(r"(?<![\*\w])\*([^*\n]+?)\*(?!\*)")
_SUPERSCRIPT_RE = re.compile(r"(?P<base>[A-Za-z0-9\u4e00-\u9fff)\]])\^(?P<exp>\d+|\{[^{}]*\})")

#: unicode super/subscript digits -> LaTeX commands (font-independent)
_SUPER_MAP = {
    "\u2070": "0", "\u00b9": "1", "\u00b2": "2", "\u00b3": "3", "\u2074": "4",
    "\u2075": "5", "\u2076": "6", "\u2077": "7", "\u2078": "8", "\u2079": "9",
    "\u207a": "+", "\u207b": "-",
}
_SUB_MAP = {
    "\u2080": "0", "\u2081": "1", "\u2082": "2", "\u2083": "3", "\u2084": "4",
    "\u2085": "5", "\u2086": "6", "\u2087": "7", "\u2088": "8", "\u2089": "9",
    "\u208a": "+", "\u208b": "-",
}
_UNI_SUP_RE = re.compile("[" + "".join(_SUPER_MAP) + "]+")
_UNI_SUB_RE = re.compile("[" + "".join(_SUB_MAP) + "]+")

#: symbols that some Latin fonts (Times New Roman, Latin Modern) do not ship
_SYMBOL_MAP = {
    "\u2208": r"\ensuremath{\in}",
    "\u2209": r"\ensuremath{\notin}",
    "\u2205": r"\ensuremath{\varnothing}",
    "\u2286": r"\ensuremath{\subseteq}",
    "\u2282": r"\ensuremath{\subset}",
    "\u2260": r"\ensuremath{\neq}",
    "\u221d": r"\ensuremath{\propto}",
}
#: circled digits -> \textcircled
_CIRCLED = {chr(0x2460 + i): i + 1 for i in range(20)}


class _Placeholders:
    """Tiny registry of already-converted inline fragments."""

    def __init__(self) -> None:
        self._items: list[str] = []

    def add(self, latex: str) -> str:
        self._items.append(latex)
        return "\x00P%d\x00" % (len(self._items) - 1)

    def restore(self, text: str) -> str:
        for i, item in enumerate(self._items):
            text = text.replace("\x00P%d\x00" % i, item)
        return text


def _convert_superscripts(text: str) -> str:
    """``x^2`` -> ``x\\textsuperscript{2}`` (conservative, digits/brace only)."""

    def repl(m: re.Match[str]) -> str:
        exp = m.group("exp")
        if exp.startswith("{"):
            exp = exp[1:-1]
        if not exp:
            return m.group(0)
        return "%s\\textsuperscript{%s}" % (m.group("base"), escape_text(exp))

    return _SUPERSCRIPT_RE.sub(repl, text)


def _looks_like_math(raw: str) -> bool:
    """Heuristic: is this ``$...$`` span real math or just a currency symbol?

    Real math spans are short, contain no CJK text, and are not followed by a
    digit (which would suggest ``$5 ... $10``).
    """
    if raw.startswith("$$") and raw.endswith("$$"):
        body = raw[2:-2]
    else:
        body = raw[1:-1]
    if not body or len(body) > 80:
        return False
    if re.search(r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]", body):
        return False
    if "**" in body or "*" in body:
        return False
    if re.search(r"\$\d", raw[raw.rfind("$") + 1:]):
        return False
    if re.search(r"[A-Za-z]{4,}", body) and "=" not in body and "\\" not in body:
        # long words -> probably prose, not math
        return False
    return True


def _convert_inline(text: str, ph: _Placeholders, images: list[dict[str, Any]]) -> str:
    """Convert one line of inline markdown into LaTeX source."""
    if not text:
        return ""

    # 1. inline code spans (protect their content from every other rule)
    def code_sub(m: re.Match[str]) -> str:
        return ph.add(r"\texttt{%s}" % _escape_verbatim(m.group(2).strip()))

    text = _CODE_SPAN_RE.sub(code_sub, text)

    # 2. display math $$...$$ and inline math $...$ are kept as-is, but only
    #    when the span really looks like math (a lone "$" is usually money).
    def math_sub(m: re.Match[str]) -> str:
        raw = m.group(1)
        if _looks_like_math(raw):
            return ph.add(raw)
        # not math: let the plain escaper turn "$" into "\$"
        return raw

    text = _MATH_RE.sub(math_sub, text)

    # 3. images
    def img_sub(m: re.Match[str]) -> str:
        alt, src = m.group(1), m.group(2)
        images.append({"alt": alt, ** _figure_target(src)})
        return ph.add(r"\textit{[图：%s]}" % escape_text(alt or src))

    text = _IMAGE_RE.sub(img_sub, text)

    # 4. links
    def link_sub(m: re.Match[str]) -> str:
        label, url = m.group(1), m.group(2)
        if not label:
            label = url
        url_esc = (url.replace("\\", r"\textbackslash{}").replace("&", r"\&")
                   .replace("%", r"\%").replace("#", r"\#"))
        return ph.add(r"\href{%s}{%s}" % (url_esc, escape_text(label)))

    text = _LINK_RE.sub(link_sub, text)

    # 5. unicode super/subscripts -> \textsuperscript{} / \textsubscript{}
    def uni_sup(m: re.Match[str]) -> str:
        chars = "".join(_SUPER_MAP[c] for c in m.group(0)).replace("\u2212", "-")
        return ph.add(r"\textsuperscript{%s}" % chars)

    def uni_sub(m: re.Match[str]) -> str:
        chars = "".join(_SUB_MAP[c] for c in m.group(0)).replace("\u2212", "-")
        return ph.add(r"\textsubscript{%s}" % chars)

    text = _UNI_SUP_RE.sub(uni_sup, text)
    text = _UNI_SUB_RE.sub(uni_sub, text)

    # 5b. symbols / circled digits that the main font may not cover
    def sym_sub(m: re.Match[str]) -> str:
        return ph.add(_SYMBOL_MAP[m.group(0)])

    text = re.compile("[" + "".join(_SYMBOL_MAP) + "]").sub(sym_sub, text)
    text = re.compile("[" + "".join(_CIRCLED) + "]").sub(
        lambda m: ph.add(r"\textcircled{%d}" % _CIRCLED[m.group(0)]), text)

    # 6. conservative ascii superscripts (x^2)
    def ascii_sup(m: re.Match[str]) -> str:
        exp = m.group("exp").strip("{}")
        if not exp:
            return m.group(0)
        return ph.add("%s\\textsuperscript{%s}" % (m.group("base"), exp))

    text = _SUPERSCRIPT_RE.sub(ascii_sup, text)

    # 7. escape the remaining plain text
    text = escape_text(text)

    # 8. emphasis (after escaping, so the inserted commands stay intact)
    text = _BOLD_RE.sub(lambda m: r"\textbf{%s}" % m.group(1), text)
    text = _ITALIC_RE.sub(lambda m: r"\emph{%s}" % m.group(1), text)

    return ph.restore(text)


# --------------------------------------------------------------------------
# block level parsing
# --------------------------------------------------------------------------


def _split_table_row(line: str) -> list[str]:
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [c.strip() for c in line.split("|")]


_ALIGN_RE = re.compile(r"^:?-{1,}:?$")


def _is_table_separator(line: str) -> bool:
    if "|" not in line:
        return False
    cells = _split_table_row(line)
    return bool(cells) and all(_ALIGN_RE.match(c) for c in cells if c != "")


def _col_spec(cells: list[str]) -> str:
    spec = []
    for c in cells:
        c = c.strip()
        if c.startswith(":") and c.endswith(":"):
            spec.append("c")
        elif c.endswith(":"):
            spec.append("r")
        else:
            spec.append("l")
    return "".join(spec) or "l"


def _figure_target(src: str) -> dict[str, Any]:
    """Resolve a markdown image path to the best available rendition."""
    p = Path(src)
    base = p.stem
    parent = p.parent
    if parent.is_absolute():
        search_dirs = [parent]
    else:
        search_dirs = [REPO_ROOT / parent, REPO_ROOT / "figures", Path.cwd() / parent]
    found: dict[str, Any] = {
        "src": src,
        "preferred": None,
        "used": None,
        "path": None,
        "exists": False,
        "candidates": [],
    }
    for parent_dir in search_dirs:
        for ext in FIGURE_PREFERENCE:
            cand = parent_dir / (base + ext)
            if cand.exists():
                found["candidates"].append(str(cand))
                if found["preferred"] is None:
                    found["preferred"] = str(cand)
        if found["candidates"]:
            break
    found["exists"] = bool(found["candidates"])
    if found["exists"]:
        chosen = None
        for ext in GRAPHICX_USABLE:
            for cand in found["candidates"]:
                if cand.lower().endswith(ext):
                    chosen = cand
                    break
            if chosen:
                break
        found["used"] = chosen
        found["path"] = chosen
    return found


def _load_figure_sidecar(path: Path) -> list[dict[str, Any]]:
    """Read an optional figure sidecar file.

    Each line has the form::

        图 1 | figures/fig1_ladder_structure | 阶梯结构与腿价演化 | after:图 1

    Fields: label, image path, caption, optional anchor.  The anchor is the
    text after ``after:``; when the anchor is missing it defaults to the
    label.  Empty lines and ``#`` comments are ignored.
    """
    entries: list[dict[str, Any]] = []
    if not path.exists():
        return entries
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) < 3:
            continue
        label, img, caption = parts[0], parts[1], parts[2]
        anchor = label
        if len(parts) >= 4:
            anchor = parts[3]
            if anchor.startswith("after:"):
                anchor = anchor[len("after:"):].strip()
        entries.append({"label": label, "img": img, "caption": caption, "anchor": anchor})
    return entries


def _figure_float(entry: dict[str, Any], ph: _Placeholders) -> tuple[str, bool]:
    """Render one ``figure`` environment; returns (latex, found_file)."""
    info = _figure_target(entry["img"])
    cap = _convert_inline(entry["caption"], ph, [])
    if not info["exists"] or not info["used"]:
        return (
            "\\begin{figure}[htbp]\n\\centering\n"
            "\\fbox{\\parbox{0.8\\textwidth}{\\centering 图示缺失：%s}}\n"
            "\\caption{%s}\n\\end{figure}" % (escape_text(entry["img"]), cap),
            False,
        )
    used = Path(info["used"])
    return (
        "\\begin{figure}[htbp]\n\\centering\n"
        "\\includegraphics[width=0.92\\textwidth]{%s}\n"
        "\\caption{%s}\n\\end{figure}" % (used.name, cap),
        True,
    )


def _tabular(rows: list[list[str]], ph: _Placeholders) -> str:
    ncols = max(len(r) for r in rows)
    rows = [r + [""] * (ncols - len(r)) for r in rows]
    header, body = rows[0], rows[1:]
    spec = _col_spec([""] * ncols)
    lines = []
    lines.append(r"\begin{tabular}{%s}" % spec)
    lines.append(r"\toprule")
    lines.append(" & ".join(_convert_inline(c, ph, []) for c in header) + r" \\")
    lines.append(r"\midrule")
    for r in body:
        lines.append(" & ".join(_convert_inline(c, ph, []) for c in r) + r" \\")
    lines.append(r"\bottomrule")
    lines.append(r"\end{tabular}")
    return "\n".join(lines)


def _blocks(md: str) -> list[tuple[str, Any]]:
    lines = md.splitlines()
    out: list[tuple[str, Any]] = []
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            i += 1
            continue
        # fenced code
        if stripped.startswith("```") or stripped.startswith("~~~"):
            fence = stripped[:3]
            i += 1
            buf = []
            while i < n and not lines[i].strip().startswith(fence):
                buf.append(lines[i])
                i += 1
            i += 1
            out.append(("code", buf))
            continue
        # heading
        m = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if m:
            out.append(("heading", (len(m.group(1)), m.group(2).strip())))
            i += 1
            continue
        # horizontal rule
        if re.match(r"^(-{3,}|\*{3,}|_{3,})$", stripped):
            out.append(("hr", None))
            i += 1
            continue
        # table
        if "|" in line and i + 1 < n and _is_table_separator(lines[i + 1]):
            header = _split_table_row(line)
            align = _split_table_row(lines[i + 1])
            i += 2
            body = []
            while i < n and lines[i].strip() and "|" in lines[i]:
                body.append(_split_table_row(lines[i]))
                i += 1
            out.append(("table", (header, align, body)))
            continue
        # blockquote
        if stripped.startswith(">"):
            buf = []
            while i < n and lines[i].strip().startswith(">"):
                buf.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            out.append(("quote", buf))
            continue
        # list
        if re.match(r"^\s*([-*+]|\d+\.)\s+", line):
            items: list[tuple[str, str, list[str]]] = []
            while i < n:
                lm = re.match(r"^(\s*)([-*+]|\d+\.)\s+(.*)$", lines[i])
                if not lm:
                    if lines[i].strip() and lines[i].startswith("  ") and items:
                        items[-1][2].append(lines[i].strip())
                        i += 1
                        continue
                    break
                indent = len(lm.group(1))
                marker = lm.group(2)
                kind = "ol" if marker[0].isdigit() else "ul"
                body_txt = lm.group(3).strip()
                if indent >= 2 and items and items[-1][0] == "ul":
                    items[-1][2].append(body_txt)
                else:
                    items.append((kind, body_txt, []))
                i += 1
            out.append(("list", items))
            continue
        # indented code block (4 spaces)
        if line.startswith("    ") and stripped:
            buf = []
            while i < n and (lines[i].startswith("    ") or not lines[i].strip()):
                buf.append(lines[i][4:] if lines[i].startswith("    ") else "")
                i += 1
            while buf and not buf[-1].strip():
                buf.pop()
            out.append(("code", buf))
            continue
        # paragraph
        buf = []
        while i < n and lines[i].strip() and not re.match(r"^\s*([-*+]|\d+\.)\s+", lines[i]) \
                and not lines[i].strip().startswith(">") and not lines[i].strip().startswith("```"):
            buf.append(lines[i].strip())
            i += 1
        if buf:
            out.append(("paragraph", " ".join(buf)))
    return out


# --------------------------------------------------------------------------
# document assembly
# --------------------------------------------------------------------------

PREAMBLE = r"""\documentclass[UTF8,11pt]{ctexart}
\usepackage[a4paper,margin=2.4cm]{geometry}
\usepackage{booktabs}
\usepackage{longtable}
\usepackage{graphicx}
\usepackage{amsmath}
\usepackage{caption}
\usepackage{enumitem}
\usepackage{hyperref}

% figures live next to the manuscript source
\graphicspath{{../figures/}{../../figures/}}

\hypersetup{
  colorlinks=true,
  linkcolor=black,
  citecolor=black,
  urlcolor=blue,
  pdftitle={course-eco-service manuscript},
}

% Latin Modern has no Greek / math symbols (pi, beta, sigma, <=, >=, approx,
% in, <->); prefer a system font that covers them when one is available.
\IfFontExistsTF{Times New Roman}{\setmainfont{Times New Roman}}{}
\IfFontExistsTF{DejaVu Serif}{\setmainfont{DejaVu Serif}}{}
\IfFontExistsTF{Liberation Serif}{\setmainfont{Liberation Serif}}{}
\IfFontExistsTF{Consolas}{\setmonofont{Consolas}}{}
\IfFontExistsTF{DejaVu Sans Mono}{\setmonofont{DejaVu Sans Mono}}{}
\IfFontExistsTF{Liberation Mono}{\setmonofont{Liberation Mono}}{}

\captionsetup{font=small,labelfont=bf}
\setlist{nosep,leftmargin=2em}
\setlist[itemize]{label=\textbullet}
\setlength{\parskip}{0.4em}
\renewcommand{\arraystretch}{1.15}

\begin{document}
"""


def build(
    draft_path: Path | str = DEFAULT_DRAFT,
    figure_map: Path | str | None = None,
) -> tuple[str, dict[str, Any]]:
    """Convert *draft_path* and return ``(tex_source, report)``."""
    draft_path = Path(draft_path)
    md = draft_path.read_text(encoding="utf-8")
    blocks = _blocks(md)

    if figure_map is None:
        figure_map = REPO_ROOT / "paper" / "latex" / "figures.md"
    pending_figures = _load_figure_sidecar(Path(figure_map))

    ph = _Placeholders()
    body: list[str] = []
    images: list[dict[str, Any]] = []
    headings: list[tuple[int, str]] = []
    table_no = 0
    fig_no = [0]

    para_buffer: list[str] = []
    table_specs: list[tuple[str, list[list[str]]]] = []

    def flush_paragraph() -> None:
        if not para_buffer:
            return
        text = " ".join(para_buffer)
        para_buffer.clear()
        stripped = text.strip()
        if stripped.startswith("$$") and stripped.endswith("$$") and stripped.count("$$") == 2:
            body.append("\\[" + stripped[2:-2] + "\\]")
            return
        # a paragraph that is nothing but an image becomes a float
        m = _IMAGE_RE.fullmatch(stripped)
        if m:
            alt, src = m.group(1), m.group(2)
            info = _figure_target(src)
            images.append({"alt": alt, **info})
            fig_no[0] += 1
            if info["used"]:
                body.append(
                    "\\begin{figure}[htbp]\n\\centering\n"
                    "\\includegraphics[width=0.85\\textwidth]{%s}\n"
                    "\\caption{%s}\n\\end{figure}" % (info["used"], escape_text(alt or src))
                )
            else:
                body.append(
                    "\\begin{figure}[htbp]\n\\centering\n"
                    "\\fbox{\\parbox{0.8\\textwidth}{\\centering 图示缺失：%s}}\n"
                    "\\caption{%s}\n\\end{figure}" % (escape_text(src), escape_text(alt or src))
                )
            return
        body.append(_convert_inline(text, ph, images))
        _place_pending_figures(text)

    def _place_pending_figures(raw_text: str) -> None:
        """Insert a figure float right after the paragraph that mentions it."""
        for entry in list(pending_figures):
            anchor = entry["anchor"]
            if anchor and anchor in raw_text:
                pending_figures.remove(entry)
                latex, found = _figure_float(entry, ph)
                body.append(latex)
                if found:
                    images.append({
                        "alt": entry["label"],
                        "src": entry["img"],
                        "preferred": None,
                        "used": entry["img"],
                        "path": None,
                        "exists": True,
                        "candidates": [],
                    })
                else:
                    images.append({
                        "alt": entry["label"],
                        "src": entry["img"],
                        "preferred": None,
                        "used": None,
                        "path": None,
                        "exists": False,
                        "candidates": [],
                    })

    for kind, payload in blocks:
        if kind == "paragraph":
            para_buffer.append(payload)
            continue
        flush_paragraph()
        if kind == "heading":
            level, title = payload
            level = min(level, 6)
            headings.append((level, title))
            cmd = {1: "section", 2: "subsection", 3: "subsubsection",
                   4: "paragraph", 5: "subparagraph", 6: "subparagraph"}[level]
            body.append("\\%s{%s}" % (cmd, _convert_inline(title, ph, images)))
        elif kind == "hr":
            body.append("\\medskip")
        elif kind == "code":
            body.append("\\begin{verbatim}\n" + "\n".join(payload) + "\n\\end{verbatim}")
        elif kind == "quote":
            inner = "\n".join(payload).strip()
            body.append("\\begin{quote}\n" + _convert_inline(inner, ph, images) + "\n\\end{quote}")
        elif kind == "list":
            env = None
            for item_kind, text, sub in payload:
                if item_kind != env:
                    if env:
                        body.append("\\end{%s}" % env)
                    env = "enumerate" if item_kind == "ol" else "itemize"
                    body.append("\\begin{%s}" % env)
                body.append("\\item " + _convert_inline(text, ph, images))
                for s in sub:
                    body.append("  \\item " + _convert_inline(s, ph, images))
            if env:
                body.append("\\end{%s}" % env)
        elif kind == "table":
            header, align, rows = payload
            table_no += 1
            table_specs.append(("t", [header] + rows))
            ncols = len(header)
            inner = _tabular([header] + rows, ph)
            if ncols >= 6:
                body.append(
                    "\\begin{table}[htbp]\n\\centering\n\\small\n"
                    "\\resizebox{\\textwidth}{!}{%\n" + inner + "\n}\n"
                    "\\caption{%s}\n\\end{table}" % ("表 %d" % table_no)
                )
            else:
                body.append(
                    "\\begin{table}[htbp]\n\\centering\n\\small\n" + inner +
                    "\n\\caption{%s}\n\\end{table}" % ("表 %d" % table_no)
                )
    flush_paragraph()

    # figures whose anchor text never appeared are appended at the end
    if pending_figures:
        body.append("\\section*{附图}")
        for entry in pending_figures:
            latex, found = _figure_float(entry, ph)
            body.append(latex)
            images.append({
                "alt": entry["label"], "src": entry["img"], "preferred": None,
                "used": entry["img"] if found else None, "path": None,
                "exists": found, "candidates": [],
            })
        pending_figures.clear()

    tex = PREAMBLE + "\n".join(body) + "\n\n\\end{document}\n"

    missing = [im for im in images if not im.get("exists", False)]
    report = {
        "draft": str(draft_path),
        "headings": len(headings),
        "heading_levels": {str(lvl): sum(1 for l, _ in headings if l == lvl) for lvl in range(1, 7)},
        "tables": table_no,
        "images_referenced": len(images),
        "images_missing": len(missing),
        "missing_images": missing,
        "blocks": len(blocks),
        "chars": len(tex),
    }
    return tex, report


# --------------------------------------------------------------------------
# validation
# --------------------------------------------------------------------------

def validate(tex: str) -> list[str]:
    """Cheap static checks: balanced braces and balanced environments."""
    problems: list[str] = []
    depth = 0
    i = 0
    in_verbatim = False
    while i < len(tex):
        ch = tex[i]
        if tex.startswith("\\begin{verbatim}", i):
            in_verbatim = True
            i += len("\\begin{verbatim}")
            continue
        if tex.startswith("\\end{verbatim}", i):
            in_verbatim = False
            i += len("\\end{verbatim}")
            continue
        if in_verbatim:
            i += 1
            continue
        if ch == "\\" and i + 1 < len(tex):
            # skip escaped char, but a command word follows
            i += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth < 0:
                problems.append("unbalanced '}' at offset %d" % i)
                depth = 0
        i += 1
    if depth != 0:
        problems.append("unbalanced braces: net depth %d" % depth)

    envs = re.findall(r"\\(begin|end)\{([^}]+)\}", tex)
    stack: list[str] = []
    for kind, name in envs:
        if kind == "begin":
            stack.append(name)
        else:
            if not stack:
                problems.append("\\end{%s} without matching \\begin" % name)
            elif stack[-1] != name:
                problems.append("environment mismatch: \\end{%s} closes \\begin{%s}" % (name, stack[-1]))
                stack.pop()
            else:
                stack.pop()
    for name in stack:
        problems.append("unclosed environment: %s" % name)
    return problems


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Convert paper/draft.md to LaTeX.")
    ap.add_argument("--draft", default=str(DEFAULT_DRAFT))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--check-only", action="store_true", help="do not write the file")
    ap.add_argument("--figure-map", default=None,
                    help="figure sidecar file (default: paper/latex/figures.md)")
    args = ap.parse_args(argv)

    draft = Path(args.draft)
    out = Path(args.out)
    tex, report = build(draft, args.figure_map)
    problems = validate(tex)

    if not args.check_only:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(tex, encoding="utf-8")

    print("latex export")
    print("  source      : %s" % report["draft"])
    print("  output      : %s%s" % (out, " (not written: --check-only)" if args.check_only else ""))
    print("  headings    : %d %s" % (report["headings"], report["heading_levels"]))
    print("  tables      : %d -> tabular" % report["tables"])
    print("  images      : %d referenced, %d missing" % (report["images_referenced"], report["images_missing"]))
    for m in report["missing_images"]:
        print("    MISSING   : %s" % m["src"])
    print("  validation  : %s" % ("OK (balanced braces & environments)" if not problems else "PROBLEMS"))
    for p in problems:
        print("    - %s" % p)
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
