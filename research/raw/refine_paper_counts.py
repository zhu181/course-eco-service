from pathlib import Path

p = Path("paper/draft.md")
text = p.read_text(encoding="utf-8")

old = "月度阶梯只有 12 个事件、跨年不可比。"
new = "月度阶梯只有 12 个事件（复核后按已结算计 16 个）、跨年不可比。"
assert text.count(old) == 1
text = text.replace(old, new)

old2 = "**2026-11-15 复核改用阶梯自己的结算规则**（月末最后交易日的触及/收盘）后，12 项**全部一致**（如 2026-03 触及 ↑$100 ↔ FRED 月内最高 104.69；2026-08 触及 ↓$80 ↔ 月内最低 76.78）。"
new2 = "**2026-11-15 复核改用阶梯自己的结算规则**（月末最后交易日的触及/收盘）后，可核对的 13 项中 **12 项一致、1 项在基差容差内一致、0 项不一致**（如 2026-03 触及 ↑$100 ↔ FRED 月内最高 104.69；2026-08 触及 ↓$80 ↔ 月内最低 76.78）。"
assert text.count(old2) == 1
text = text.replace(old2, new2)

p.write_text(text, encoding="utf-8")
print("paper refined")
