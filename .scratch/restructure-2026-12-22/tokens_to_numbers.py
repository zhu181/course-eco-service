"""Convert citation tokens to GB/T 7714 numeric order by first appearance."""
from __future__ import annotations

import re
from pathlib import Path

DRAFT = Path("paper/draft.md")

TOKENS = [
    "HSU", "DATH", "RKA", "RKB", "BROWN", "CROSIER", "KAGAN", "MANSKI",
    "WOLFERS", "PAGE", "FERRO", "FERROFRICKER", "DELSOLE", "LANOTTE",
    "POTSCHIN", "WONG", "HARRISON", "TURNER", "BARTON", "PLUMMER",
    "GALLAY", "BOTZEN", "BERZAGHI", "VARI", "LUTZ", "MA", "MAXAND",
    "MOULIM", "BECKERT", "MACKENZIE", "KING", "KOUSKY", "KOUSKY2024",
    "PEREZ", "REYERS", "MAECHLER", "SCHURER", "MANRIQUE", "WILKS",
    "RILEY", "NOAA", "GISTEMP", "EIARCLC1", "EIARWTC", "FREDWTI",
    "NGFS", "ICAPETS", "GDPDEF", "ICAPAPE", "ECB",
]


def main() -> int:
    text = DRAFT.read_text(encoding="utf-8")
    head, sep, refs = text.partition("\n## 参考文献\n")
    assert sep, "reference section missing"

    entries: dict[str, str] = {}
    for line in refs.splitlines():
        m = re.match(r"^(\d+)\.\s+(.*)$", line)
        if not m:
            continue
        index = int(m.group(1))
        entries[TOKENS[index - 1]] = m.group(2)
    assert len(entries) == len(TOKENS), (len(entries), len(TOKENS))

    # first appearance order in the body
    order: list[str] = []
    for m in re.finditer(r"\[([A-Z][A-Z0-9]*)\]", head):
        token = m.group(1)
        assert token in entries, f"unknown token {token}"
        if token not in order:
            order.append(token)
    missing = [t for t in TOKENS if t not in order]
    assert not missing, f"never cited: {missing}"

    number = {token: i + 1 for i, token in enumerate(order)}
    body = re.sub(
        r"\[([A-Z][A-Z0-9]*)\]", lambda m: f"[{number[m.group(1)]}]", head
    )

    lines = ["", "## 参考文献", ""]
    for token in order:
        lines.append(f"{number[token]}. {entries[token]}")
    DRAFT.write_text(body + "\n".join(lines) + "\n", encoding="utf-8")
    print(f"references={len(order)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
