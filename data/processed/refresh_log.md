# 数据刷新日志

规则（票 00 定案，票 04 执行）：

1. **只纳入已结算的月份**。刷新时新增的市场事件必须已有确定结算结果，未结算的开放阶梯不进入校准与价值链。
2. 每次刷新后**重跑 `exports`**，并核对论文正文引用的数字是否仍与 `data/processed/*_summary.json` 一致；正文不硬编码数字。
3. 若刷新改变了任何关键数字（Brier、命中率、NPV、方差份额），在下方表格记一行：日期、样本 N、变化量。
4. 刷新只写入**新的快照目录**（`data/raw/<utc_timestamp>/`），旧快照保持不变以保证已发布数字可复现。

## 日志

| 日期 | 动作 | 快照 | 样本 N（已结算月） | 关键数字变化 |
|---|---|---|---|---|
| 2026-11-13 | 初始快照抓取（温度家族） | `data/raw/20261113T100627Z` | 30 | — （基线） |
| 2026-11-13 | 初始快照抓取（风暴计数家族） | `data/raw/20261113T115602Z` | 3 个可评分阶梯 | — |
| 2026-11-14 | **刷新尝试失败（网络不可达）** | 无新快照 | — | 无变化：分析层仍读旧快照 |
| 2026-11-14 | 图/表规范化后的重跑（非刷新，数字不变） | 同上 | 30 | 无变化：仅图/表样式与表格单位标注变化 |
| 2026-11-15 | **刷新成功**（VPN 可用），新快照已入库；冻结快照与已发布数字保持不变 | `data/raw/20261115T025554Z` | 30 | **无变化**：用新快照重跑全链路，30 个月、Brier 0.295878、命中 25/30、概率 0.661906、NPV 5.784e12、市场/无市场 1.5064 全部逐位相同；差异仅在**未结算的 2026 年 11 月阶梯**的实时报价与快照路径 |

## 2026-11-14 刷新尝试详情

- 命令：`python -m course_eco_service.pipeline.collect --family temperature`
- 结果：`RuntimeError: failed to fetch https://gamma-api.polymarket.com/public-search?q=temperature+increase&limit_per_type=100: <urlopen error [WinError 10060] 连接尝试失败>`
- 判定：这是已知的**出口路由问题**（HTTP 000 类；gamma-api 在具备可用出口时通常直连可达），不是 Polymarket 接口或解析逻辑的问题。
- 处置：**未产生半成品快照**（`data/raw/` 下仍只有上述两个冻结快照），**论文数字不变**。恢复出口后可直接重跑同一条命令。
- 由于本轮未能引入新样本，**N 仍为 30**，正文与附录 C 无需改动；附录 C 已改为一条命令复现（`python -m course_eco_service.reproduce --snapshot data/raw/20261113T100627Z`）。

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

## 下一次刷新时需要执行的检查清单

1. 新快照 → `python -m course_eco_service.reproduce --snapshot data/raw/<new_stamp>`（重跑全链路并回读关键数字）。
2. 比对 `data/processed/calibration_summary.json` / `carbon_chain_summary.json` 与旧值，逐项确认是否改变 Brier、命中率、NPV、方差份额。
3. 若有变化且新样本已结算：在上表加一行，并同步更新正文 §4.2/§4.4/§6 中受影响的数字（正文数字应始终来自 `data/processed/`，不得手工写死）。
4. 复现检查：从干净工作树跑 `python -m course_eco_service.reproduce`，确认 `figures/`、`tables/`、`data/processed/` 与提交一致（`git status` 干净）。
