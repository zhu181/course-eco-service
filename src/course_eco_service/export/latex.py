"""Convert ``paper/draft.md`` into a XeLaTeX/ctexart document.

Design goals
------------
* stdlib only, offline, re-runnable (idempotent).
* Robust to content we have never seen: every block that is not understood is
  degraded gracefully instead of raising.
* Chinese-capable: ``\\documentclass[UTF8,11pt]{ctexart}`` + XeLaTeX.

Source conventions understood by this module
--------------------------------------------
* Inline math is written ``$...$`` (single line, no CJK inside) and is emitted
  verbatim as LaTeX math.  A ``$`` that does not form a matched pair is
  ordinary text and becomes ``\\$``.
* Display math is written as a ``$$`` block; an optional ``{#eq:key}`` suffix on
  the closing line turns it into a numbered, labelled equation.
* Tables may be preceded by a caption line ``表：<caption>`` (optionally
  ``{#tab:key}``).
* Figures are written as ``![图 1：<caption>](figures/x.png){#fig:key}``; the
  legacy sidecar file ``paper/latex/figures.md`` is still honoured as a
  fallback.
* Cross references are written ``[@fig:key]`` / ``[@tab:3]`` / ``[@eq:key]``.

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
#: Only ``.pdf`` and ``.png`` are directly usable by ``graphicx``; ``.svg``
#: needs extra tooling and is therefore never used.
FIGURE_PREFERENCE = (".pdf", ".png")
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
_LINK_RE = re.compile(r"\[([^\]]*?)\]\(([^)\s]+)\)")
_IMAGE_RE = re.compile(r"!\[([^\]]*?)\]\(([^)\s]+)\)")
_BOLD_RE = re.compile(r"\*\*(.+?)\*\*", re.DOTALL)
_ITALIC_RE = re.compile(r"(?<![\*\w])\*([^*\n]+?)\*(?!\*)")
_SUPERSCRIPT_RE = re.compile(r"(?P<base>[A-Za-z0-9\u4e00-\u9fff)\]])\^(?P<exp>\d+|\{[^{}]*\})")

#: cross references: ``[@fig:fig1]`` -> ``\ref{fig:fig1}``
_REF_RE = re.compile(r"\[@(?P<kind>[A-Za-z]+):(?P<key>[^\]\s]+)\]")

#: ``$$...$$`` written inside a paragraph (kept verbatim as math)
_DISPLAY_INLINE_RE = re.compile(r"\$\$[^\n]*?\$\$")

#: CJK ranges -- inline math must not contain them
_CJK_RE = re.compile(r"[\u3000-\u303f\u4e00-\u9fff\uff00-\uffef]")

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


class _Stats:
    """Counters and label registries collected while rendering."""

    def __init__(self) -> None:
        self.math_inline = 0
        self.math_display = 0
        self.equations_numbered = 0
        self.eq_labels: list[str] = []
        self.fig_labels: list[str] = []
        self.tab_labels: list[str] = []
        self.referenced: list[str] = []
        self.figures_with_label = 0


# --------------------------------------------------------------------------
# math extraction
# --------------------------------------------------------------------------


def _find_math_close(text: str, start: int) -> int | None:
    """Index of the ``$`` that closes an inline math span, or ``None``."""
    n = len(text)
    for j in range(start, n):
        if text[j] != "$":
            continue
        if j + 1 < n:
            nxt = text[j + 1]
            # a "$" directly followed by a word character is currency, not a
            # closing delimiter (``US$2010``)
            if nxt.isascii() and nxt.isalnum():
                continue
            if nxt == "$":
                continue
        return j
    return None


def _escape_math_percent(text: str) -> str:
    """Escape bare ``%`` inside LaTeX math (it would start a comment).

    An already escaped ``\\%`` is left untouched.
    """
    out: list[str] = []
    for index, ch in enumerate(text):
        if ch == "%" and (index == 0 or text[index - 1] != "\\"):
            out.append("\\%")
        else:
            out.append(ch)
    return "".join(out)


def _extract_inline_math(text: str, ph: _Placeholders, stats: _Stats) -> str:
    """Replace inline ``$...$`` spans by verbatim LaTeX math.

    The source reserves ``$`` for mathematics, so the rule is purely
    syntactic: a ``$`` that does not form a matched pair stays ordinary text
    and is escaped to ``\\$`` by :func:`escape_text` later on.
    """
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch != "$" or text.startswith("$$", i):
            out.append(ch)
            i += 1
            continue
        # an opening "$" must not follow an ASCII word character: that is the
        # "US$2010" currency form
        if i > 0 and text[i - 1].isascii() and text[i - 1].isalnum():
            out.append(ch)
            i += 1
            continue
        end = _find_math_close(text, i + 1)
        if end is None:
            out.append(ch)
            i += 1
            continue
        body = text[i + 1:end]
        if not body or "$" in body or _CJK_RE.search(body):
            out.append(ch)
            i += 1
            continue
        out.append(ph.add("$%s$" % _escape_math_percent(body)))
        stats.math_inline += 1
        i = end + 1
    return "".join(out)


def _convert_inline(
    text: str,
    ph: _Placeholders,
    images: list[dict[str, Any]],
    stats: _Stats | None = None,
) -> str:
    """Convert one line of inline markdown into LaTeX source."""
    if stats is None:
        stats = _Stats()
    if not text:
        return ""

    # 1. inline code spans (protect their content from every other rule)
    def code_sub(m: re.Match[str]) -> str:
        return ph.add(r"\texttt{%s}" % _escape_verbatim(m.group(2).strip()))

    text = _CODE_SPAN_RE.sub(code_sub, text)

    # 2. cross references: [@fig:fig1] -> \ref{fig:fig1}
    def ref_sub(m: re.Match[str]) -> str:
        target = "%s:%s" % (m.group("kind"), m.group("key"))
        stats.referenced.append(target)
        return ph.add(r"\ref{%s}" % target)

    text = _REF_RE.sub(ref_sub, text)

    # 3. $$...$$ written inside a paragraph stays verbatim math
    text = _DISPLAY_INLINE_RE.sub(lambda m: ph.add(_escape_math_percent(m.group(0))), text)

    # 4. inline math $...$ (the source reserves "$" for mathematics)
    text = _extract_inline_math(text, ph, stats)

    # 5. images
    def img_sub(m: re.Match[str]) -> str:
        alt, src = m.group(1), m.group(2)
        images.append({"alt": alt, **_figure_target(src)})
        return ph.add(r"\textit{[图：%s]}" % escape_text(alt or src))

    text = _IMAGE_RE.sub(img_sub, text)

    # 6. links
    def link_sub(m: re.Match[str]) -> str:
        label, url = m.group(1), m.group(2)
        if not label:
            label = url
        url_esc = (url.replace("\\", r"\textbackslash{}").replace("&", r"\&")
                   .replace("%", r"\%").replace("#", r"\#"))
        return ph.add(r"\href{%s}{%s}" % (url_esc, escape_text(label)))

    text = _LINK_RE.sub(link_sub, text)

    # 7. unicode super/subscripts -> \textsuperscript{} / \textsubscript{}
    def uni_sup(m: re.Match[str]) -> str:
        chars = "".join(_SUPER_MAP[c] for c in m.group(0)).replace("\u2212", "-")
        return ph.add(r"\textsuperscript{%s}" % chars)

    def uni_sub(m: re.Match[str]) -> str:
        chars = "".join(_SUB_MAP[c] for c in m.group(0)).replace("\u2212", "-")
        return ph.add(r"\textsubscript{%s}" % chars)

    text = _UNI_SUP_RE.sub(uni_sup, text)
    text = _UNI_SUB_RE.sub(uni_sub, text)

    # 7b. symbols / circled digits that the main font may not cover
    def sym_sub(m: re.Match[str]) -> str:
        return ph.add(_SYMBOL_MAP[m.group(0)])

    text = re.compile("[" + "".join(_SYMBOL_MAP) + "]").sub(sym_sub, text)
    text = re.compile("[" + "".join(_CIRCLED) + "]").sub(
        lambda m: ph.add(r"\textcircled{%d}" % _CIRCLED[m.group(0)]), text)

    # 8. conservative ascii superscripts (x^2)
    def ascii_sup(m: re.Match[str]) -> str:
        exp = m.group("exp").strip("{}")
        if not exp:
            return m.group(0)
        return ph.add("%s\\textsuperscript{%s}" % (m.group("base"), exp))

    text = _SUPERSCRIPT_RE.sub(ascii_sup, text)

    # 9. escape the remaining plain text
    text = escape_text(text)

    # 10. emphasis (after escaping, so the inserted commands stay intact)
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


#: standalone image line, optionally carrying a ``{#fig:key}`` attribute
_IMG_LINE_RE = re.compile(
    r"^!\[(?P<alt>[^\]]*)\]\((?P<src>[^)\s]+)\)"
    r"\s*(?:\{#fig:(?P<key>[^}]+)\})?\s*$"
)

#: standalone table caption line: ``表：<caption>`` (optional ``{#tab:key}``)
_TABLE_CAPTION_RE = re.compile(
    r"^表\s*(?:\d+)?\s*[:：]\s*(?P<text>.+?)\s*"
    r"(?:\{#tab:(?P<key>[^}]+)\})?$"
)

#: run-in bold lead paragraph: ``**5.1 标题**``
_RUNIN_RE = re.compile(
    r"^\*\*(?P<title>\d+(?:\.\d+)+\s*[^*\n]+?)\*\*\s*(?P<rest>.*)$", re.DOTALL
)

#: math attribute on a ``$$`` delimiter: ``{#eq:key}``
_MATH_ATTR_RE = re.compile(r"\{\#(eq:[^}]+)\}")


def _parse_math_attr(line: str) -> str | None:
    m = _MATH_ATTR_RE.search(line)
    return m.group(1) if m else None


def _strip_figure_prefix(alt: str) -> str:
    """Drop a leading ``图 N：`` from an image alt text."""
    return re.sub(r"^图\s*\d*\s*[:：]\s*", "", alt or "").strip()


def _figure_number(src: str, fallback: int) -> int:
    """Figure number taken from the image file name (``fig3_power.png`` -> 3).

    Keeping the number with the artefact file lets the manuscript, the slides
    and the figure files agree even when a figure is discussed before an
    earlier-numbered one appears.
    """
    match = re.search(r"fig(\d+)", Path(src).stem, re.IGNORECASE)
    return int(match.group(1)) if match else fallback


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


def _graphicx_path(info: dict[str, Any]) -> str:
    """Path handed to ``\\includegraphics`` (relative to ``\\graphicspath``)."""
    used = info.get("used")
    if not used:
        return ""
    p = Path(used)
    try:
        return str(p.relative_to(FIGURE_DIR)).replace("\\", "/")
    except ValueError:
        return str(p)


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


def _sidecar_key(entry: dict[str, Any]) -> str:
    """Derive a ``fig:`` key from a sidecar label such as ``图 1``."""
    m = re.search(r"(\d+)", entry.get("label", "") or "")
    if m:
        return m.group(1)
    slug = re.sub(r"[^\w-]+", "-", (entry.get("label") or "").strip()).strip("-")
    return slug


def _figure_environment(
    src: str,
    caption: str,
    label: str | None,
    ph: _Placeholders,
    stats: _Stats,
) -> tuple[str, bool]:
    """Render one ``figure`` environment; returns ``(latex, found_file)``."""
    info = _figure_target(src)
    cap = _convert_inline(caption, ph, [], stats)
    label_line = "\n\\label{%s}" % label if label else ""
    if not info["exists"] or not info["used"]:
        return (
            "\\begin{figure}[htbp]\n\\centering\n"
            "\\fbox{\\parbox{0.8\\textwidth}{\\centering 图示缺失：%s}}\n"
            "\\caption{%s}%s\n\\end{figure}" % (escape_text(src), cap, label_line),
            False,
        )
    return (
        "\\begin{figure}[htbp]\n\\centering\n"
        "\\includegraphics[width=0.85\\textwidth]{%s}\n"
        "\\caption{%s}%s\n\\end{figure}" % (_graphicx_path(info), cap, label_line),
        True,
    )


def _tabular(rows: list[list[str]], ph: _Placeholders, stats: _Stats) -> str:
    ncols = max(len(r) for r in rows)
    rows = [r + [""] * (ncols - len(r)) for r in rows]
    header, body = rows[0], rows[1:]
    spec = _col_spec([""] * ncols)
    lines = []
    lines.append(r"\begin{tabular}{%s}" % spec)
    lines.append(r"\toprule")
    lines.append(" & ".join(_convert_inline(c, ph, [], stats) for c in header) + r" \\")
    lines.append(r"\midrule")
    for r in body:
        lines.append(" & ".join(_convert_inline(c, ph, [], stats) for c in r) + r" \\")
    lines.append(r"\bottomrule")
    lines.append(r"\end{tabular}")
    return "\n".join(lines)


def _looks_like_formula(block: list[str]) -> bool:
    """Heuristic: does an indented block look like a formula?

    A formula-ish block contains ``=`` or a summation/fraction marker, mentions
    no shell keywords and is short enough to be a single display equation.
    """
    text = "\n".join(block)
    if not text.strip():
        return False
    if len(text) > 400 or text.count("\n") > 12:
        return False
    lowered = text.lower()
    for kw in ("powershell", "pwsh", "cmd", "bash", "shell", "invoke-", "set-",
               "get-", "echo", "python", "pip ", "sudo", "apt ", "npm ", "git "):
        if kw in lowered:
            return False
    has_marker = ("\\" in text or "frac" in lowered or "sum" in lowered
                  or "\u03a3" in text or "\u2211" in text)
    if "=" not in text and not has_marker:
        return False
    return True


def _render_display_math(lines: list[str], key: str | None, stats: _Stats) -> str:
    """Render a display math block as ``equation``/``align``."""
    content = [_escape_math_percent(l) for l in lines]
    body = "\n".join(content)
    has_rows = "\\\\" in body
    env = "align" if has_rows else "equation"
    if key:
        stats.eq_labels.append(key)
        stats.equations_numbered += 1
    else:
        env += "*"
    if has_rows:
        if key and content:
            last = content[-1].rstrip()
            if last.endswith("\\\\"):
                last = last[:-2].rstrip()
            content = content[:-1] + [last + " \\label{%s}" % key]
        inner = "\n".join(content)
    else:
        inner = body
        if key:
            inner = inner + "\n\\label{%s}" % key
    stats.math_display += 1
    return "\\begin{%s}\n%s\n\\end{%s}" % (env, inner, env)


def _next_is_table(lines: list[str], idx: int) -> bool:
    """Is the next non-empty line a Markdown table header?"""
    j = idx
    while j < len(lines) and not lines[j].strip():
        j += 1
    if j >= len(lines):
        return False
    if "|" not in lines[j]:
        return False
    k = j + 1
    while k < len(lines) and not lines[k].strip():
        k += 1
    if k >= len(lines):
        return False
    return _is_table_separator(lines[k])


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
        # display math block: $$ on its own line
        if stripped.startswith("$$") and not (stripped.count("$$") >= 2 and len(stripped) > 4):
            open_attr = _parse_math_attr(stripped)
            i += 1
            buf = []
            key = None
            while i < n:
                s = lines[i].strip()
                if s.startswith("$$"):
                    key = _parse_math_attr(s) or open_attr
                    i += 1
                    break
                buf.append(lines[i])
                i += 1
            out.append(("displaymath", (buf, key)))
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
        # standalone image line -> figure float
        m = _IMG_LINE_RE.fullmatch(stripped)
        if m:
            out.append(("figure", (m.group("alt"), m.group("src"), m.group("key"))))
            i += 1
            continue
        # table caption line immediately before a table
        m = _TABLE_CAPTION_RE.match(stripped)
        if m and _next_is_table(lines, i + 1):
            out.append(("table_caption", (m.group("text"), m.group("key"))))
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
            out.append(("indent", buf))
            continue
        # paragraph
        buf = []
        while i < n and lines[i].strip() \
                and not re.match(r"^\s*([-*+]|\d+\.)\s+", lines[i]) \
                and not lines[i].strip().startswith(">") \
                and not lines[i].strip().startswith("```") \
                and not _IMG_LINE_RE.fullmatch(lines[i].strip()) \
                and not lines[i].strip().startswith("$$") \
                and not (_TABLE_CAPTION_RE.match(lines[i].strip())
                         and _next_is_table(lines, i + 1)) \
                and not (buf and _RUNIN_RE.match(lines[i].strip())) \
                and not (lines[i].startswith("    ") and lines[i].strip()):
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
\setlength{\parskip}{0.4em}
\renewcommand{\arraystretch}{1.15}

% long equations may break across pages
\allowdisplaybreaks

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
    sidecar_by_stem: dict[str, dict[str, Any]] = {}
    for entry in pending_figures:
        sidecar_by_stem.setdefault(Path(entry["img"]).stem, entry)

    ph = _Placeholders()
    stats = _Stats()
    body: list[str] = []
    images: list[dict[str, Any]] = []
    headings: list[tuple[int, str]] = []
    table_no = 0
    fig_no = 0
    tables_with_caption = 0
    tables_without_caption = 0
    pending_caption: tuple[str, str | None] | None = None

    para_buffer: list[str] = []

    def flush_paragraph() -> None:
        nonlocal fig_no
        if not para_buffer:
            return
        text = " ".join(para_buffer)
        para_buffer.clear()
        stripped = text.strip()
        # legacy: a paragraph that is nothing but $$...$$
        if stripped.startswith("$$") and stripped.endswith("$$") and stripped.count("$$") == 2:
            body.append(_render_display_math([stripped[2:-2]], None, stats))
            return
        # run-in bold lead paragraph: **5.1 ...**
        m = _RUNIN_RE.match(stripped)
        if m:
            title = m.group("title").strip()
            rest = (m.group("rest") or "").strip()
            level = 3 + (title.count(".") - 1)
            level = max(1, min(6, level))
            headings.append((level, title))
            cmd = {1: "section", 2: "subsection", 3: "subsubsection",
                   4: "paragraph", 5: "subparagraph", 6: "subparagraph"}[level]
            body.append("\\%s{%s}" % (cmd, _convert_inline(title, ph, images, stats)))
            if rest:
                body.append(_convert_inline(rest, ph, images, stats))
                body.append("")
            return
        # a paragraph that is nothing but an image becomes a float
        m = _IMAGE_RE.fullmatch(stripped)
        if m:
            alt, src = m.group(1), m.group(2)
            fig_no += 1
            _emit_figure(src, alt, None)
            return
        body.append(_convert_inline(text, ph, images, stats))
        # an empty entry yields a blank line, i.e. a real paragraph break
        body.append("")
        _place_pending_figures(text)

    def _emit_figure(src: str, alt: str, key: str | None) -> None:
        """Render one figure float and register its label."""
        nonlocal fig_no
        caption_text = _strip_figure_prefix(alt)
        number = _figure_number(src, fig_no)
        fig_no = max(fig_no, number)
        side = sidecar_by_stem.get(Path(src).stem)
        if side is not None:
            # the sidecar entry is superseded by the source image
            if side in pending_figures:
                pending_figures.remove(side)
            if not key:
                caption_text = side["caption"] or caption_text
                key = "fig:%s" % _sidecar_key(side) if _sidecar_key(side) else None
        if not caption_text:
            caption_text = Path(src).name
        label = "fig:%s" % key if key and not key.startswith("fig:") else key
        if label is None:
            label = "fig:%d" % fig_no
        caption = "图 %d：%s" % (number, caption_text)
        latex, found = _figure_environment(src, caption, label, ph, stats)
        body.append(latex)
        stats.fig_labels.append(label)
        stats.figures_with_label += 1
        info = _figure_target(src)
        images.append({
            "alt": alt,
            "src": src,
            "preferred": info["preferred"],
            "used": info["used"],
            "path": info["path"],
            "exists": found,
            "candidates": info["candidates"],
        })

    def _place_pending_figures(raw_text: str) -> None:
        """Insert a figure float right after the paragraph that mentions it."""
        nonlocal fig_no
        for entry in list(pending_figures):
            anchor = entry["anchor"]
            if anchor and anchor in raw_text:
                pending_figures.remove(entry)
                fig_no += 1
                _emit_figure(entry["img"], entry["caption"], None)

    for kind, payload in blocks:
        if kind == "paragraph":
            para_buffer.append(payload)
            # every Markdown paragraph is its own LaTeX paragraph
            flush_paragraph()
            continue
        flush_paragraph()
        if kind == "table_caption":
            pending_caption = payload
            continue
        if pending_caption is not None and kind != "table":
            cap_text, cap_key = pending_caption
            pending_caption = None
            body.append(_convert_inline(cap_text, ph, images, stats))
        if kind == "heading":
            level, title = payload
            level = min(level, 6)
            headings.append((level, title))
            cmd = {1: "section", 2: "subsection", 3: "subsubsection",
                   4: "paragraph", 5: "subparagraph", 6: "subparagraph"}[level]
            body.append("\\%s{%s}" % (cmd, _convert_inline(title, ph, images, stats)))
        elif kind == "hr":
            body.append("\\medskip")
        elif kind == "code":
            body.append("\\begin{verbatim}\n" + "\n".join(payload) + "\n\\end{verbatim}")
        elif kind == "indent":
            if _looks_like_formula(payload):
                body.append(_render_display_math(payload, None, stats))
            else:
                body.append("\\begin{verbatim}\n" + "\n".join(payload) + "\n\\end{verbatim}")
        elif kind == "displaymath":
            content, key = payload
            body.append(_render_display_math(content, key, stats))
        elif kind == "figure":
            alt, src, key = payload
            fig_no += 1
            _emit_figure(src, alt, key)
        elif kind == "quote":
            inner = "\n".join(payload).strip()
            body.append("\\begin{quote}\n" + _convert_inline(inner, ph, images, stats) + "\n\\end{quote}")
        elif kind == "list":
            env = None
            for item_kind, text, sub in payload:
                if item_kind != env:
                    if env:
                        body.append("\\end{%s}" % env)
                    env = "enumerate" if item_kind == "ol" else "itemize"
                    body.append("\\begin{%s}" % env)
                body.append("\\item " + _convert_inline(text, ph, images, stats))
                for s in sub:
                    body.append("  \\item " + _convert_inline(s, ph, images, stats))
            if env:
                body.append("\\end{%s}" % env)
        elif kind == "table":
            header, align, rows = payload
            table_no += 1
            ncols = len(header)
            inner = _tabular([header] + rows, ph, stats)
            if pending_caption is not None:
                cap_text, cap_key = pending_caption
                pending_caption = None
                caption = "表 %d：%s" % (table_no, cap_text)
                label = "tab:%s" % cap_key if cap_key else "tab:%d" % table_no
                tables_with_caption += 1
            else:
                caption = "表 %d" % table_no
                label = "tab:%d" % table_no
                tables_without_caption += 1
            stats.tab_labels.append(label)
            tail = "\n\\caption{%s}\n\\label{%s}\n\\end{table}" % (caption, label)
            if ncols >= 6:
                body.append(
                    "\\begin{table}[htbp]\n\\centering\n\\small\n"
                    "\\resizebox{\\textwidth}{!}{%\n" + inner + "\n}\n" + tail
                )
            else:
                body.append(
                    "\\begin{table}[htbp]\n\\centering\n\\small\n" + inner + tail
                )
    flush_paragraph()
    if pending_caption is not None:
        cap_text, cap_key = pending_caption
        pending_caption = None
        body.append(_convert_inline(cap_text, ph, images, stats))

    # figures whose anchor text never appeared are appended at the end
    if pending_figures:
        body.append("\\section*{附图}")
        for entry in pending_figures:
            fig_no += 1
            _emit_figure(entry["img"], entry["caption"], None)
        pending_figures.clear()

    tex = PREAMBLE + "\n".join(body) + "\n\n\\end{document}\n"

    missing = [im for im in images if not im.get("exists", False)]
    defined = set(stats.fig_labels) | set(stats.tab_labels) | set(stats.eq_labels)
    missing_figure_keys = sorted(
        {r for r in stats.referenced if r.startswith("fig:") and r not in set(stats.fig_labels)}
    )
    report = {
        "draft": str(draft_path),
        "headings": len(headings),
        "heading_levels": {str(lvl): sum(1 for l, _ in headings if l == lvl) for lvl in range(1, 7)},
        "tables": table_no,
        "tables_with_caption": tables_with_caption,
        "tables_without_caption": tables_without_caption,
        "images_referenced": len(images),
        "images_missing": len(missing),
        "missing_images": missing,
        "blocks": len(blocks),
        "chars": len(tex),
        "math_inline": stats.math_inline,
        "math_display": stats.math_display,
        "equations_numbered": stats.equations_numbered,
        "figures_with_label": stats.figures_with_label,
        "missing_figure_keys": missing_figure_keys,
        "eq_labels": list(stats.eq_labels),
        "fig_labels": list(stats.fig_labels),
        "tab_labels": list(stats.tab_labels),
        "unresolved_references": sorted(
            {r for r in stats.referenced if r not in defined}
        ),
    }
    return tex, report


# --------------------------------------------------------------------------
# validation
# --------------------------------------------------------------------------

def validate(tex: str) -> list[str]:
    """Cheap static checks: balanced braces, environments, labels, refs."""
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

    labels = re.findall(r"\\label\{([^}]+)\}", tex)
    seen: set[str] = set()
    for name in labels:
        if name in seen:
            problems.append("duplicate \\label{%s}" % name)
        seen.add(name)
    for name in re.findall(r"\\ref\{([^}]+)\}", tex):
        if name not in seen:
            problems.append("\\ref{%s} has no matching \\label" % name)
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
        out.write_text(tex, encoding="utf-8", newline="\n")

    print("latex export")
    print("  source      : %s" % report["draft"])
    print("  output      : %s%s" % (out, " (not written: --check-only)" if args.check_only else ""))
    print("  headings    : %d %s" % (report["headings"], report["heading_levels"]))
    print("  tables      : %d -> tabular (%d with caption, %d without)"
          % (report["tables"], report["tables_with_caption"], report["tables_without_caption"]))
    print("  math        : %d inline, %d display (%d numbered)"
          % (report["math_inline"], report["math_display"], report["equations_numbered"]))
    print("  images      : %d referenced, %d missing" % (report["images_referenced"], report["images_missing"]))
    for m in report["missing_images"]:
        print("    MISSING   : %s" % m["src"])
    if report["missing_figure_keys"]:
        for key in report["missing_figure_keys"]:
            print("    MISSING REF: %s" % key)
    print("  validation  : %s" % ("OK (balanced braces & environments)" if not problems else "PROBLEMS"))
    for p in problems:
        print("    - %s" % p)
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
