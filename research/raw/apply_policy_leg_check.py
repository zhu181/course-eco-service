"""Record the platform-has-no-carbon-price-ladder check (2026-11-15) in the paper and ticket 02."""

from pathlib import Path

CHECK = (
    "**平台内不存在碳价阶梯**（2026-11-15 检索：10 组碳/ETS/碳配额查询、123 个事件、"
    "**0 个含 ≥3 条价格腿的碳价阶梯**；命中项为加密货币「Gemini Carbon」、大气 CO₂ ppm 阶梯与一条"
    "华盛顿反碳上限公投，均非价格阶梯）。因此第二期的政策合约**只能外取**："
    "π 的档位来自公开政策文本（NGFS / ICAP），平台在链条中不充当碳价合约。"
)


def edit(path: str, pairs: list[tuple[str, str]]) -> None:
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    for old, new in pairs:
        if text.count(old) != 1:
            raise SystemExit(f"{path}: pattern count {text.count(old)} for {old[:60]!r}")
        text = text.replace(old, new)
    p.write_text(text, encoding="utf-8")
    print(f"updated {path}")


edit(
    "paper/draft.md",
    [
        (
            "π 各档位已统一到 **2025 年美元**",
            CHECK + "\n\nπ 各档位已统一到 **2025 年美元**",
        ),
    ],
)

edit(
    ".scratch/polymarket-eco-value-chain/issues/02-energy-price-to-shadow-price-mapping.md",
    [
        (
            "## Answer",
            "## Answer\n\n"
            "> **2026-11-15 追加**：检索平台是否自带碳价/碳配额阶梯（10 组查询、123 个事件、"
            "0 个含 ≥3 条价格腿的碳价阶梯），确认平台**不能**充当政策合约腿。"
            "这与本票的映射家族选择一致：π 只能是外生的公开政策档位，"
            "平台负责的仍然只有物理量阶梯与油价情景的交叉检查。",
        ),
    ],
)
