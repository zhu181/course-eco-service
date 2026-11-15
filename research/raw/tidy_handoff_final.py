from pathlib import Path
import shutil, os

p = Path(".scratch/polymarket-eco-value-chain/handoff-phase2-2026-11-15.md")
text = p.read_text(encoding="utf-8")

old = "若已结算分档月份 ≥6 且一手可核，可恢复「市场油价分布给出情景权重」的版本。"
new = "该路线已被穷举复核关闭（见第 2 条），此处保留为历史记录。"
assert text.count(old) == 1
text = text.replace(old, new)

old = "- 网络现状：EIA 可达；gamma-api / clob **不可达**（需 Warp VPN）。"
new = "- 网络现状：EIA 可达；gamma-api 在开启 Warp VPN 后可达（2026-11-15 的集中批次即在 VPN 下完成）；clob 仍返回 403。"
assert text.count(old) == 1
text = text.replace(old, new)

p.write_text(text, encoding="utf-8")
print("handoff tidied")

dest = Path(os.environ["TEMP"]) / "handoff-course-eco-service-phase2-2026-11-15.md"
shutil.copyfile(p, dest)
print("copied to", dest)
