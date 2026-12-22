# -*- coding: utf-8 -*-
"""按新文序重排 paper/draft.md 的参考文献：首次出现定序（GB/T 7714 数字制）。"""
import re, sys

path = r"D:\source\course-eco-service\paper\draft.md"
with open(path, encoding="utf-8") as f:
    text = f.read()

ref_pos = text.index("## 参考文献")
body, refs = text[:ref_pos], text[ref_pos:]

# 解析现有编号条目
entries = {}
for m in re.finditer(r"(?m)^(\d+)\. (.*)$", refs):
    entries[int(m.group(1))] = m.group(2)
assert len(entries) == 38, f"expect 38 entries, got {len(entries)}"

# 扫描正文引用 token，按首次出现定序
tokens = re.findall(r"\[(\d+)\]", body)
seen, order = set(), []
for t in tokens:
    n = int(t)
    if n not in seen:
        seen.add(n)
        order.append(n)
missing = set(entries) - seen
assert not missing, f"uncited entries: {sorted(missing)}"
assert len(order) == 38, f"order len {len(order)}"

# 旧号 -> 新号
remap = {old: i + 1 for i, old in enumerate(order)}

# 全局替换 token（正文 + 参考文献区以外的引用；参考文献条目行号单独重建）
def sub_token(m):
    return f"[{remap[int(m.group(1))]}]"

new_body = re.sub(r"\[(\d+)\]", sub_token, body)
# 参考文献区中的条目文本可能含 URL 数字等，但 \[\d+\] 形式（如 [R/OL] 不是）——
# 旧条目文本内不含 [n] 形式 token，安全。重建列表：
new_refs = "## 参考文献\n\n" + "\n".join(
    f"{i + 1}. {entries[old]}" for i, old in enumerate(order)
) + "\n"

with open(path, "w", encoding="utf-8", newline="") as f:
    f.write(new_body + new_refs)

print("new order (old -> new):")
for i, old in enumerate(order):
    print(f"  {old} -> {i + 1}")
