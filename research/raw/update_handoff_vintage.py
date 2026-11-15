from pathlib import Path

path = Path(".scratch/polymarket-eco-value-chain/handoff-phase2-2026-11-15.md")
text = path.read_text(encoding="utf-8")
text = text.replace(
    "- 双通道：物理 0.00014%–0.0052%；价格 ≥99.95%；交互 −0.08%–+0.045%。",
    "- 双通道：物理 0.00011%–0.0041%；价格 ≥99.95%；交互 −0.08%–+0.047%。",
)
text = text.replace(
    "3. **π 档位的价格年份统一**：NGFS 为 US$2010/tCO₂、ICAP 为 2025 USD，本期按各自口径引用、**未换算**；若要放进同一价格轴需另开一票（引入换算假设）。",
    "3. ~~π 档位的价格年份统一~~ **已做（假设 A12）**：NGFS 的 US$2010 档位用美国 GDP 平减指数（FRED GDPDEF，因子 1.4380）折算到 2025 年美元，敏感性 ±20%（E[π] 102.11–139.45）。遗留：换算只做了全经济平减指数这一种口径，未做碳市场专用指数的对照。",
)
path.write_text(text, encoding="utf-8")
print("ok")
