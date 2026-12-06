#!/usr/bin/env python
"""Build the deck: Quarto renders the pptx, this script then tidies geometry.

    python paper/slides/build.py            # render + tidy
    python paper/slides/build.py --no-render

Why a tidy pass at all
----------------------
Pandoc's pptx writer only knows a handful of layouts, and whenever a slide has
both prose and a picture it always picks "Two Content": text in a 3.95 in
column, picture in the 4.6 in column beside it.  That is right for a portrait
or a 16:9 photo, but a 2.7:1 figure or a 4.4:1 flow diagram shrinks to a
thumbnail and its labels stop being legible.

So: for media wider than ``WIDE`` (aspect ratio), move the text to the full
width above and put the media on its own row below.  Nothing else is touched —
type sizes, colours and placeholder geometry all come from the reference deck
(see ``theme/build_reference.py``).
"""

from __future__ import annotations

import argparse
import math
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
QMD = HERE / "slides.qmd"
PPTX = HERE / "slides.pptx"

EMU = 914400
WIDE = 2.3              # aspect ratio above which the media gets its own row
LEFT = 0.55             # inches
CONTENT_W = 8.90
BODY_TOP = 1.12
BODY_H = 4.20
BOTTOM = 5.35
GAP = 0.18              # between text block and the media row
LINE = 0.27             # estimated line height at 16 pt
PARA_GAP = 0.06
CHAR_W = 0.225          # a full-width CJK glyph at 16 pt

SP = re.compile(r"<p:sp>.*?</p:sp>", re.S)
PIC = re.compile(r"<p:pic>.*?</p:pic>", re.S)
PH = re.compile(r"<p:ph([^/]*)/>")
XFRM = re.compile(
    r'<a:off x="(-?\d+)" y="(-?\d+)"\s*/>\s*<a:ext cx="(-?\d+)" cy="(-?\d+)"\s*/>'
)


def to_in(emu: str) -> float:
    return int(emu) / EMU


def set_xfrm(block: str, x: float, y: float, w: float, h: float) -> str:
    xfrm = (
        f'<a:xfrm><a:off x="{round(x * EMU)}" y="{round(y * EMU)}"/>'
        f'<a:ext cx="{round(w * EMU)}" cy="{round(h * EMU)}"/></a:xfrm>'
    )
    if "<a:xfrm>" in block:
        return re.sub(r"<a:xfrm>.*?</a:xfrm>", xfrm, block, count=1, flags=re.S)
    empty = re.search(r"<p:spPr\s*/>", block)
    if empty:
        return block[: empty.start()] + f"<p:spPr>{xfrm}</p:spPr>" + block[empty.end():]
    return block.replace("<p:spPr>", f"<p:spPr>{xfrm}", 1)


def body_rect(paragraphs: list[str]) -> tuple[float, float]:
    """Estimate how tall the text block needs to be at full width."""

    lines = 0
    for text in paragraphs:
        width = sum(1.0 if ord(ch) > 0x2E80 else 0.55 for ch in text)
        lines += max(1, math.ceil(width * CHAR_W / CONTENT_W))
    height = lines * LINE + max(0, len(paragraphs) - 1) * PARA_GAP
    return min(BODY_H, round(height + 0.10, 2)), lines


def paragraphs_of(block: str) -> list[str]:
    out = []
    for para in re.findall(r"<a:p>.*?</a:p>", block, re.S):
        text = "".join(re.findall(r"<a:t>([^<]*)</a:t>", para))
        if text.strip():
            out.append(text)
    return out


def tidy_slide(xml: str) -> tuple[str, str]:
    """Return (new_xml, note) for one slide."""

    pic = PIC.search(xml)
    if pic is None:
        return xml, ""

    g = XFRM.search(pic.group(0))
    if g is None:
        return xml, ""
    iw, ih = to_in(g.group(3)), to_in(g.group(4))
    if ih == 0 or iw / ih <= WIDE:
        return xml, ""

    body = None
    for block in SP.finditer(xml):
        ph = PH.search(block.group(0))
        if ph and 'type="body"' in ph.group(1):
            body = block
            break
    if body is None:
        return xml, ""

    text_h, lines = body_rect(paragraphs_of(body.group(0)))
    media_top = BODY_TOP + text_h + GAP
    media_h = BOTTOM - media_top
    if media_h < 1.2:                       # estimate went too far; clamp
        media_top = BOTTOM - 1.2
        media_h = 1.2

    scale = min(CONTENT_W / iw, media_h / ih)
    nw, nh = iw * scale, ih * scale
    nx = LEFT + (CONTENT_W - nw) / 2

    new_body = set_xfrm(body.group(0), LEFT, BODY_TOP, CONTENT_W, text_h)
    xml = xml.replace(body.group(0), new_body, 1)

    pic_block = PIC.search(xml).group(0)
    new_pic = set_xfrm(pic_block, nx, media_top, nw, nh)
    xml = xml.replace(pic_block, new_pic, 1)
    return xml, f"stacked: text {text_h:.2f} in / {lines} lines, media {nw:.2f}x{nh:.2f} in"


def apply_tidy(path: Path) -> int:
    tmp = path.with_suffix(".tmp.pptx")
    changed = 0
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            name = item.filename
            if re.fullmatch(r"ppt/slides/slide\d+\.xml", name):
                xml, note = tidy_slide(data.decode("utf-8"))
                if note:
                    changed += 1
                    print(f"  {name.split('/')[-1]:14s} {note}")
                data = xml.encode("utf-8")
            zout.writestr(item, data)
    shutil.move(str(tmp), str(path))
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-render", action="store_true", help="only tidy the existing pptx")
    args = parser.parse_args()

    if not args.no_render:
        result = subprocess.run(
            ["quarto", "render", QMD.name, "--to", "pptx"], cwd=HERE
        )
        if result.returncode != 0:
            print("quarto render failed", file=sys.stderr)
            return 1

    changed = apply_tidy(PPTX)
    print(f"tidied {changed} slide(s) in {PPTX.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
