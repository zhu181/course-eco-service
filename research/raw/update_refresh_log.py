from pathlib import Path

path = Path("data/processed/refresh_log.md")
text = path.read_text(encoding="utf-8")

row = (
    "| 2026-11-15 | **刷新成功**（VPN 可用），新快照已入库；冻结快照与已发布数字保持不变 | "
    "`data/raw/20261115T025554Z` | 30 | **无变化**：用新快照重跑全链路，30 个月、"
    "Brier 0.295878、命中 25/30、概率 0.661906、NPV 5.784e12、市场/无市场 1.5064 全部逐位相同；"
    "差异仅在**未结算的 2026 年 11 月阶梯**的实时报价与快照路径 |\n"
)
anchor = "| 2026-11-14 | 图/表规范化后的重跑（非刷新，数字不变） | 同上 | 30 | 无变化：仅图/表样式与表格单位标注变化 |\n"
assert anchor in text
text = text.replace(anchor, anchor + row)

section = """
## 2026-11-15 刷新详情

- 命令：`python -m course_eco_service.pipeline.collect --family temperature`（需 Warp VPN）
- 新快照：`data/raw/20261115T025554Z`（31 个事件、181 条腿、181 条腿有价格历史；与冻结快照的腿数相同）
- 复算：`python -m course_eco_service.reproduce --snapshot data/raw/20261115T025554Z`
- **结论：已结算样本没有增加**——2026 年 11 月阶梯尚未结算，10 月阶梯早已结算并已在基线中，因此**样本 N 仍为 30**。
- **逐位比对（用新快照 vs 冻结快照）**：

  | 指标 | 冻结快照（已发布） | 新快照 | 差异 |
  |---|---|---|---|
  | 评分月数 | 30 | 30 | 0 |
  | 市场 Brier 均值 | 0.295878 | 0.295878 | 0 |
  | 气候学 Brier 均值 | 1.946929 | 1.946929 | 0 |
  | 真实档位上的平均概率 | 0.661906 | 0.661906 | 0 |
  | 顶档命中 | 25 / 30 | 25 / 30 | 0 |
  | NPV（无风险中性，均值 USD） | 5.7842e12 | 5.7842e12 | 0 |
  | 市场 / 无市场 NPV 比 | 1.5064 | 1.5064 | 0 |
  | 方差份额（市场信念 / β / 碳价） | 0 / 0.0088 / 0.992 | 0 / 0.0088 / 0.992 | 0 |
  | 第二期 E[π]（USD/tCO₂）与水平比 | 120.78 / 4.026 | 120.78 / 4.026 | 0 |

- **唯一的实际差异**（已回滚，冻结产物未变）：
  - `data/processed/ladder_panel.csv` 与 `implied_scores.csv`：**未结算的 2026 年 11 月阶梯**的实时报价变化（overround 1.040 → 1.031），以及最后成交时间戳/成交量的刷新；
  - `panel_summary.json` / `sensitivity_summary.json`：记录的快照路径字符串；
  - `figures/fig1_ladder_structure.png`：由上面的实时报价变化引起（字节大小相同，内容随报价变动）。
- **处置**：已用 `git checkout -- data/processed figures` 把已发布产物恢复为冻结版本（**红线：已发布数字与产物不得因刷新而改变**），新快照仅作为**刷新证据**入库。相应地，`reproduce.py` 的默认快照改为读取 `data/processed/panel_summary.json` 里记录的快照（而不是「磁盘上最新」），以保证默认重跑仍逐位复现已发布产物；需要用新快照重算时显式传 `--snapshot`。
- **判定**：本轮刷新**没有改变任何结论**，正文、表格与图无需更新；按规则 3，只在本表记一行。
"""
anchor2 = "\n## 下一次刷新时需要执行的检查清单"
assert anchor2 in text
text = text.replace(anchor2, section + anchor2)

path.write_text(text, encoding="utf-8")
print("ok")
