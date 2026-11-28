"""Build a reveal.js 4.x deck from ``paper/slides/slides.md``.

The deck is *generated*; ``paper/slides/slides.md`` is the source of truth.

Source format
-------------

Slides are separated by a line containing only ``---``.  Inside a slide:

``#`` / ``##``
    title (level 1 = slide title, level 2 = sub-heading)
``-``
    bullet list item (``*`` and ``1.`` are accepted as well)
``![caption](path)``
    image; the caption becomes the ``figcaption``
``> text``
    speaker note (rendered as an ``aside class="notes"``)
``<!-- layout: name -->
    layout hint, currently only used for CSS classes

Usage::

    python -m course_eco_service.export.slides
    python -m course_eco_service.export.slides --source paper/slides/slides.md
"""

from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_SOURCE = REPO_ROOT / "paper" / "slides" / "slides.md"
DEFAULT_OUT = REPO_ROOT / "paper" / "slides" / "index.html"

REVEAL_VERSION = "4.6.1"
CDN = "https://cdn.jsdelivr.net/npm/reveal.js@%s" % REVEAL_VERSION

_IMAGE_RE = re.compile(r"^!\[(?P<caption>[^\]]*)\]\((?P<path>[^)]+)\)\s*$")
_LINK_RE = re.compile(r"\[(?P<text>[^\]]+)\]\((?P<url>[^)]+)\)")
_BOLD_RE = re.compile(r"\*\*(?P<text>.+?)\*\*")
_CODE_RE = re.compile(r"`(?P<text>.+?)`")
_ITALIC_RE = re.compile(r"(?<!\*)\*(?P<text>[^*]+)\*(?!\*)")
_LAYOUT_RE = re.compile(r"<!--\s*layout:\s*(?P<layout>[\w-]+)\s*-->")
_SEP_RE = re.compile(r"^\s*---\s*$")


def _inline(text: str) -> str:
    """Very small inline-markdown -> HTML converter."""
    escaped = html.escape(text, quote=False)
    escaped = _CODE_RE.sub(lambda m: "<code>%s</code>" % m.group("text"), escaped)
    escaped = _BOLD_RE.sub(lambda m: "<strong>%s</strong>" % m.group("text"), escaped)
    escaped = _ITALIC_RE.sub(lambda m: "<em>%s</em>" % m.group("text"), escaped)
    escaped = _LINK_RE.sub(
        lambda m: '<a href="%s" target="_blank" rel="noopener">%s</a>' % (m.group("url"), m.group("text")),
        escaped,
    )
    return escaped


def _split_slides(text: str) -> list[list[str]]:
    slides: list[list[str]] = []
    current: list[str] = []
    in_fence = False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            current.append(line)
            continue
        if not in_fence and _SEP_RE.match(line):
            slides.append(current)
            current = []
            continue
        current.append(line)
    if current and any(part.strip() for part in current):
        slides.append(current)
    return [s for s in slides if any(part.strip() for part in current)]


def _resolve_image(path: str, source: Path, out_dir: Path) -> tuple[str | None, bool]:
    """Return (relative URL, exists).

    Image paths in ``slides.md`` are given relative to the repository root
    (``figures/fig1.png``).  Paths relative to the source file are accepted as
    well.
    """
    candidates = []
    p = Path(path)
    if p.is_absolute():
        candidates.append(p)
    else:
        candidates.extend([REPO_ROOT / p, source.parent / p, out_dir / p])
    for cand in candidates:
        if cand.exists():
            try:
                rel = cand.resolve().relative_to(out_dir.resolve())
                return rel.as_posix(), True
            except ValueError:
                import os

                return os.path.relpath(cand.resolve(), out_dir.resolve()).replace("\\", "/"), True
    return path, False


_TABLE_ROW_RE = re.compile(r"^\s*\|(?P<body>.*)\|\s*$")
_TABLE_SEP_RE = re.compile(r"^\s*\|(?:\s*:?-{2,}:?\s*\|)+\s*$")


def _split_table_row(line: str) -> list[str]:
    body = line.strip().strip("|")
    return [cell.strip() for cell in body.split("|")]


def _parse_slide(lines: list[str], source: Path, out_dir: Path) -> dict[str, Any]:
    title = ""
    subtitle = ""
    layout = "default"
    blocks: list[dict[str, Any]] = []
    notes: list[str] = []
    ordered = False
    list_block: dict[str, Any] | None = None

    def close_list() -> None:
        nonlocal list_block
        list_block = None

    index = 0
    while index < len(lines):
        raw = lines[index]
        line = raw.rstrip()
        index += 1
        if not line.strip():
            continue
        layout_match = _LAYOUT_RE.search(line)
        if layout_match:
            layout = layout_match.group("layout")
            continue
        if line.strip().startswith(">"):
            notes.append(line.strip().lstrip(">").strip())
            continue
        if line.startswith("# "):
            title = line[2:].strip()
            continue
        if line.startswith("## "):
            subtitle = line[3:].strip()
            continue
        if line.startswith("#"):
            # deeper heading -> treat as a bold lead-in line
            if list_block is None:
                list_block = {"type": "list", "items": []}
                blocks.append(list_block)
            list_block["items"].append({"indent": 0, "text": "**%s**" % line.lstrip("#").strip()})
            continue
        if line.strip().startswith("```"):
            close_list()
            code_lines: list[str] = []
            while index < len(lines) and not lines[index].strip().startswith("```"):
                code_lines.append(lines[index].rstrip())
                index += 1
            index += 1  # skip the closing fence
            blocks.append({"type": "code", "lines": code_lines})
            continue
        if _TABLE_ROW_RE.match(line):
            close_list()
            rows: list[list[str]] = []
            while index < len(lines) and _TABLE_ROW_RE.match(lines[index].rstrip()):
                row_line = lines[index].rstrip()
                index += 1
                if _TABLE_SEP_RE.match(row_line):
                    continue
                rows.append(_split_table_row(row_line))
            blocks.append({"type": "table", "rows": rows})
            continue
        if _IMAGE_RE.match(line.strip()):
            close_list()
            m = _IMAGE_RE.match(line.strip())
            assert m is not None
            url, exists = _resolve_image(m.group("path"), source, out_dir)
            blocks.append({
                "type": "image",
                "caption": m.group("caption"),
                "url": url,
                "exists": exists,
                "src": m.group("path"),
            })
            continue
        bullet = re.match(r"^(?P<indent>[ \t]*)[-*+]\s+(?P<text>.*)$", line)
        numbered = re.match(r"^(?P<indent>[ \t]*)\d+[.)]\s+(?P<text>.*)$", line)
        if bullet or numbered:
            is_ordered = numbered is not None
            match = bullet or numbered
            assert match is not None
            indent = len(match.group("indent").expandtabs(4))
            text = match.group("text")
            if is_ordered:
                ordered = True
            if list_block is None:
                list_block = {"type": "list", "items": []}
                blocks.append(list_block)
            list_block["items"].append({"indent": indent, "text": text, "ordered": is_ordered})
            continue
        # continuation line of the previous list item (indented, not a bullet)
        if line[:1] in (" ", "\t") and line.strip() and list_block is not None \
                and list_block["items"]:
            cont = line.strip()
            last = list_block["items"][-1]
            last["text"] = "%s %s" % (last["text"], cont)
            continue
        close_list()
        blocks.append({"type": "p", "text": line.strip()})

    close_list()

    return {
        "title": title,
        "subtitle": subtitle,
        "layout": layout,
        "blocks": blocks,
        "bullets": [b for b in blocks if b["type"] == "list"],
        "ordered": ordered,
        "notes": notes,
    }


def _render_list(items: list[dict[str, Any]]) -> str:
    """Render bullet items as a nested tree based on their indentation."""
    root: list[dict[str, Any]] = []
    stack: list[tuple[int, list[dict[str, Any]]]] = [(-1, root)]
    for item in items:
        indent = item.get("indent", 0)
        node = {"text": item["text"], "ordered": bool(item.get("ordered")), "children": []}
        while stack and stack[-1][0] >= indent:
            stack.pop()
        parent = stack[-1][1] if stack else root
        parent.append(node)
        stack.append((indent, node["children"]))

    def render(nodes: list[dict[str, Any]]) -> str:
        if not nodes:
            return ""
        tag = "ol" if nodes[0]["ordered"] else "ul"
        out = ["<%s>" % tag]
        for node in nodes:
            inner = render(node["children"])
            out.append("<li>%s%s</li>" % (_inline(node["text"]), inner))
        out.append("</%s>" % tag)
        return "\n".join(out)

    return render(root)


def _render_table(rows: list[list[str]]) -> str:
    if not rows:
        return ""
    width = max(len(r) for r in rows)
    padded = [r + [""] * (width - len(r)) for r in rows]
    out = ["<table>"]
    head, body = padded[0], padded[1:]
    out.append("<thead><tr>%s</tr></thead>"
               % "".join("<th>%s</th>" % _inline(cell) for cell in head))
    out.append("<tbody>")
    for row in body:
        out.append("<tr>%s</tr>" % "".join("<td>%s</td>" % _inline(cell) for cell in row))
    out.append("</tbody>")
    out.append("</table>")
    return "\n".join(out)


def _render_slide(slide: dict[str, Any], index: int, total: int) -> str:
    classes = ["slide"]
    if slide["layout"] and slide["layout"] != "default":
        classes.append("layout-%s" % slide["layout"])
    parts = ["<section class=\"%s\">" % " ".join(classes)]
    if slide["title"]:
        parts.append("<h2>%s</h2>" % _inline(slide["title"]))
    if slide["subtitle"]:
        parts.append("<h3>%s</h3>" % _inline(slide["subtitle"]))
    for block in slide["blocks"]:
        if block["type"] == "list":
            parts.append(_render_list(block["items"]))
        elif block["type"] == "table":
            parts.append(_render_table(block["rows"]))
        elif block["type"] == "code":
            parts.append(
                "<pre><code>%s</code></pre>"
                % html.escape("\n".join(block["lines"]), quote=False)
            )
        elif block["type"] == "p":
            parts.append("<p>%s</p>" % _inline(block["text"]))
        elif block["type"] == "image":
            img = block
            if img["exists"]:
                parts.append(
                    "<figure><img src=\"%s\" alt=\"%s\">"
                    "<figcaption>%s</figcaption></figure>"
                    % (html.escape(img["url"], quote=True),
                       html.escape(img["caption"], quote=True),
                       _inline(img["caption"]))
                )
            else:
                parts.append(
                    "<div class=\"missing-image\">［图示缺失：%s（%s）］</div>"
                    % (html.escape(img["caption"]), html.escape(img["src"]))
                )
    if slide["notes"]:
        parts.append(
            "<aside class=\"notes\">%s</aside>"
            % "<br>".join(_inline(n) for n in slide["notes"])
        )
    parts.append("</section>")
    return "\n".join(parts)


CSS = """
:root { --ink:#1d2733; --muted:#5b6b7c; --accent:#2f6f9f; --accent2:#a3412b; }
html, body { margin:0; padding:0; background:#fbfbfd; color:var(--ink); }
.reveal { font-family: "Source Han Sans SC", "Microsoft YaHei", "Noto Sans CJK SC",
          "PingFang SC", "Hiragino Sans GB", sans-serif; font-size: 26px; }
.reveal h1 { font-size: 1.9em; color: var(--accent); margin-bottom: .35em; }
.reveal h2 { font-size: 1.35em; color: var(--accent); margin: 0 0 .5em 0; }
.reveal h3 { font-size: 1.0em; color: var(--muted); margin: .2em 0 .4em 0; font-weight: 500; }
.reveal ul, .reveal ol { display: block; width: 100%; margin: .3em 0; }
.reveal li { margin: .28em 0; line-height: 1.45; }
.reveal li strong { color: var(--accent2); }
.reveal code { background: #eef2f6; padding: .05em .3em; border-radius: 3px; font-size: .85em; }
.reveal pre { background: #eef2f6; border-radius: 4px; padding: .5em .8em; font-size: .5em;
              text-align: left; box-shadow: none; }
.reveal pre code { background: none; padding: 0; }
.reveal table { border-collapse: collapse; width: 100%; font-size: .5em; margin: .4em 0; }
.reveal th, .reveal td { border-bottom: 1px solid #dde3ea; padding: .25em .45em; text-align: left; }
.reveal th { color: var(--accent); font-weight: 600; }
.reveal p { font-size: .8em; margin: .3em 0; }
.reveal figure { margin: .4em 0 0 0; }
.reveal img { max-height: 300px; border: 1px solid #dde3ea; border-radius: 4px; background:#fff; }
.reveal figcaption { font-size: .45em; color: var(--muted); margin-top: .25em; }
.reveal .missing-image { border: 1px dashed #c9d2dc; color: var(--muted);
                         padding: .6em 1em; border-radius: 4px; font-size: .6em; }
.reveal .notes { display: none; }
.reveal .slide-title { }
.reveal .deck-footer { position: fixed; right: 14px; bottom: 10px; font-size: 13px; color: #9aa8b6; }
.reveal .progress { color: var(--accent); }
"""

JS = """
Reveal.initialize({
  hash: true,
  slideNumber: 'c/t',
  transition: 'none',
  plugins: []
});
"""


def build(source: Path | str = DEFAULT_SOURCE, out: Path | str = DEFAULT_OUT) -> tuple[str, dict[str, Any]]:
    """Render the deck; returns ``(html_source, report)``."""
    source = Path(source)
    out = Path(out)
    out_dir = out.parent
    text = source.read_text(encoding="utf-8")
    raw_slides = _split_slides(text)
    slides = [_parse_slide(lines, source, out_dir) for lines in raw_slides]

    body = "\n".join(_render_slide(s, i + 1, len(slides)) for i, s in enumerate(slides))
    title = slides[0]["title"] if slides else "Slides"
    subtitle = slides[0]["subtitle"] if slides else ""

    doc = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>%(title)s</title>
<link rel="stylesheet" href="%(cdn)s/dist/reveal.css">
<link rel="stylesheet" href="%(cdn)s/dist/theme/white.css" id="theme">
<style>%(css)s</style>
</head>
<body>
<div class="reveal">
  <div class="slides">
%(body)s
  </div>
  <div class="deck-footer">course-eco-service · %(count)d slides</div>
</div>
<script src="%(cdn)s/dist/reveal.js"></script>
<script>%(js)s</script>
</body>
</html>
""" % {
        "title": html.escape(title),
        "subtitle": html.escape(subtitle),
        "cdn": CDN,
        "css": CSS,
        "js": JS,
        "body": body,
        "count": len(slides),
    }

    images = [b for s in slides for b in s["blocks"] if b["type"] == "image"]
    tables = [b for s in slides for b in s["blocks"] if b["type"] == "table"]
    report = {
        "source": str(source),
        "output": str(out),
        "slides": len(slides),
        "images": len(images),
        "images_missing": sum(1 for im in images if not im["exists"]),
        "notes": sum(1 for s in slides if s["notes"]),
        "tables": len(tables),
        "chars": len(doc),
        "titles": [s["title"] for s in slides],
    }
    return doc, report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build the reveal.js deck from slides.md.")
    ap.add_argument("--source", default=str(DEFAULT_SOURCE))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--check-only", action="store_true", help="do not write the file")
    args = ap.parse_args(argv)

    doc, report = build(args.source, args.out)
    out = Path(args.out)
    if not args.check_only:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(doc, encoding="utf-8", newline="\n")

    print("slides export")
    print("  source      : %s" % report["source"])
    print("  output      : %s%s" % (out, " (not written: --check-only)" if args.check_only else ""))
    print("  slides      : %d" % report["slides"])
    print("  images      : %d referenced, %d missing" % (report["images"], report["images_missing"]))
    print("  tables      : %d" % report["tables"])
    print("  notes       : %d slides carry speaker notes" % report["notes"])
    for i, title in enumerate(report["titles"], 1):
        print("    %2d. %s" % (i, title))
    return 0


if __name__ == "__main__":
    sys.exit(main())
