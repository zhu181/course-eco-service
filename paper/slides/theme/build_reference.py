#!/usr/bin/env python
"""Rebuild ``reference.pptx`` from pandoc's default template, then patch it.

Pandoc's pptx writer copies placeholder geometry straight out of the reference
deck's slide layouts, so the only supported way to control the deck geometry
without touching the generated file is to change the layouts themselves.
Everything this script changes is listed below; rerun it to regenerate.

    python paper/slides/theme/build_reference.py

What it changes
---------------
1. ``theme1.xml``  — East-Asian typeface 宋体 -> 微软雅黑, latin -> Segoe UI.
2. ``slideMaster1.xml`` — title 26 pt bold in ink blue, body 20 pt with
   tighter paragraph spacing.
3. ``slideLayout1.xml``  — cover: centred title at 1.5", subtitle at 3.0", date line at 4.5".
4. ``slideLayout2.xml``  — title full width (9 in), body full width below it.
5. ``slideLayout8.xml``  — two content: title full width, text column 3.95 in,
   media column 4.6 in, both starting at 1.12 in.

Why the title needed fixing: pandoc reads the "Two Content" layout, whose title
placeholder is only as wide as the left text column (3.29 in), so every
image slide in the old deck wrapped its title after ~13 characters.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = HERE / "reference.pptx"

EMU = 914400  # per inch

#: body copy in the narrow text column: 18 pt, hanging bullet, tight spacing
BODY_STYLE = """
  <a:lvl1pPr marL="228600" indent="-228600">
    <a:spcBef><a:spcPct val="8000"/></a:spcBef>
    <a:buFont typeface="Arial"/><a:buChar char="\u2022"/>
    <a:defRPr sz="1600"/>
  </a:lvl1pPr>
"""


def inches(*values: float) -> list[int]:
    return [round(v * EMU) for v in values]


SP = re.compile(r"<p:sp>.*?</p:sp>", re.S)
PH = re.compile(r"<p:ph([^/]*)/>")
IDX = re.compile(r'idx="(\d+)"')


def set_xfrm(block: str, x: int, y: int, w: int, h: int) -> str:
    xfrm = f'<a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/></a:xfrm>'
    if "<a:xfrm>" in block:
        return re.sub(r"<a:xfrm>.*?</a:xfrm>", xfrm, block, count=1, flags=re.S)
    empty = re.search(r"<p:spPr\s*/>", block)
    if empty:
        return block[: empty.start()] + f"<p:spPr>{xfrm}</p:spPr>" + block[empty.end():]
    return block.replace("<p:spPr>", f"<p:spPr>{xfrm}", 1)


def patch_layout(xml: str, boxes: dict[str, tuple[int, int, int, int]]) -> str:
    """Rewrite the geometry of the placeholders named in ``boxes``."""

    def repl(match: re.Match[str]) -> str:
        block = match.group(0)
        ph = PH.search(block)
        if ph is None:
            return block
        attrs = ph.group(1)
        idx = IDX.search(attrs)
        if 'type="ctrTitle"' in attrs or 'type="title"' in attrs:
            key = "title"
        elif 'type="subTitle"' in attrs:
            key = "subtitle"
        elif 'type="dt"' in attrs:
            key = "date"
        elif idx:
            key = "idx" + idx.group(1)
        else:
            return block
        if key not in boxes:
            return block
        return set_xfrm(block, *boxes[key])

    return SP.sub(repl, xml)


def set_placeholder_style(xml: str, key: str, style: str) -> str:
    """Replace one placeholder's ``<a:lstStyle>`` wholesale.

    Pandoc's stock "Two Content" body placeholder already carries a
    ``sz="1050"`` list style, so *adding* a rule is not enough - the block has
    to be replaced, otherwise image slides keep rendering body text at 10.5 pt.
    """

    def repl(match: re.Match[str]) -> str:
        block = match.group(0)
        ph = PH.search(block)
        attrs = ph.group(1) if ph else ""
        hit = (
            (key == "title" and 'type="ctrTitle"' in attrs and 'type="title"' not in attrs)
            or (key == "idx2" and 'idx="2"' in attrs)
            or (key == "idx1" and 'idx="1"' in attrs and 'type="subTitle"' not in attrs)
        )
        if not hit:
            return block
        return re.sub(
            r"<a:lstStyle>.*?</a:lstStyle>|<a:lstStyle\s*/>",
            f"<a:lstStyle>{style}</a:lstStyle>",
            block,
            count=1,
            flags=re.S,
        )

    return SP.sub(repl, xml)


def patch_theme(xml: str) -> str:
    xml = xml.replace('script="Hans" typeface="宋体"', 'script="Hans" typeface="微软雅黑"')
    xml = xml.replace('<a:latin typeface="Calibri"/>', '<a:latin typeface="Segoe UI"/>')
    xml = xml.replace('<a:latin typeface="Calibri" />', '<a:latin typeface="Segoe UI" />')
    xml = xml.replace('<a:ea typeface=""/>', '<a:ea typeface="微软雅黑"/>')
    xml = xml.replace('<a:ea typeface="" />', '<a:ea typeface="微软雅黑" />')
    return xml


def patch_master(xml: str) -> str:
    head, sep, tail = xml.partition("<p:titleStyle>")
    assert sep, "titleStyle not found"
    tail = re.sub(r'<a:lvl1pPr algn="ctr"', '<a:lvl1pPr algn="l"', tail, count=1)
    tail = re.sub(
        r'<a:defRPr sz="\d+" kern="1200"><a:solidFill><a:schemeClr val="tx1"\s*/></a:solidFill>',
        '<a:defRPr sz="2600" b="1" kern="1200"><a:solidFill><a:srgbClr val="1B3A57"/></a:solidFill>',
        tail,
        count=1,
    )
    xml = head + sep + tail

    head, sep, tail = xml.partition("<p:bodyStyle>")
    assert sep, "bodyStyle not found"
    body, endsep, rest = tail.partition("</p:bodyStyle>")
    body = re.sub(r'<a:defRPr sz="\d+" kern="1200">', '<a:defRPr sz="2000" kern="1200">', body, count=1)
    body = re.sub(
        r'<a:spcBef><a:spcPct val="\d+"\s*/></a:spcBef>',
        '<a:spcBef><a:spcPct val="12000"/></a:spcBef>',
        body,
    )
    body = re.sub(
        r"(<a:lvl1pPr[^>]*>)",
        lambda m: m.group(1) + '<a:lnSpc><a:spcPct val="108000"/></a:lnSpc>',
        body,
        count=1,
    )
    xml = head + sep + body + endsep + rest
    return xml


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        stock = Path(tmp) / "stock.pptx"
        with stock.open("wb") as handle:
            result = subprocess.run(
                ["pandoc", "--print-default-data-file", "reference.pptx"],
                stdout=handle,
            )
        if result.returncode != 0:
            print("pandoc failed to emit the default reference deck", file=sys.stderr)
            return 1

        title_box = inches(0.55, 0.20, 8.90, 0.85)
        body_left = inches(0.55, 1.12, 4.35, 4.20)
        body_full = inches(0.55, 1.12, 8.90, 4.20)
        media_right = inches(4.98, 1.12, 4.47, 4.20)

        with zipfile.ZipFile(stock) as zin, zipfile.ZipFile(TARGET, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                name = item.filename
                if name == "ppt/theme/theme1.xml":
                    data = patch_theme(data.decode("utf-8")).encode("utf-8")
                elif name == "ppt/slideMasters/slideMaster1.xml":
                    data = patch_master(data.decode("utf-8")).encode("utf-8")
                elif name == "ppt/slideLayouts/slideLayout1.xml":
                    xml = data.decode("utf-8")
                    xml = patch_layout(xml, {
                        "title": inches(1.00, 1.50, 8.00, 1.30),
                        "subtitle": inches(1.50, 3.00, 7.00, 1.10),
                        "date": inches(1.50, 4.50, 7.00, 0.50),
                    })
                    xml = set_placeholder_style(xml, "title", '<a:lvl1pPr algn="ctr" />')
                    data = xml.encode("utf-8")
                elif name == "ppt/slideLayouts/slideLayout2.xml":
                    xml = data.decode("utf-8")
                    xml = patch_layout(xml, {"title": title_box, "idx1": body_full})
                    data = xml.encode("utf-8")
                elif name == "ppt/slideLayouts/slideLayout8.xml":
                    xml = data.decode("utf-8")
                    xml = patch_layout(xml, {
                        "title": title_box,
                        "idx2": body_left,
                        "idx1": media_right,
                    })
                    xml = set_placeholder_style(
                        xml, "idx2", BODY_STYLE.replace("\n", "")
                    )
                    data = xml.encode("utf-8")
                zout.writestr(item, data)

    print("wrote", TARGET, TARGET.stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
