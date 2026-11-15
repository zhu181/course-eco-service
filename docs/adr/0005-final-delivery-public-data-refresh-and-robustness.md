# Phase 5 — 终稿交付、公开数据刷新、三项稳健性检验与打包归档

- Status: accepted
- Date: 2026-11-15
- Scope: `.scratch/polymarket-eco-value-chain-phase5/`

## Context

第四期把稿件变成了可投稿的形态（单一真源、标准 LaTeX 数学、GB/T 7714 参考文献、脚本化投稿自检）。第五期处理四件事：把终稿与其数据/代码可用性说明交付到位（不导出 Word，只以 LaTeX 为终稿）、用公开免鉴权接口重新抓取平台数据并核对已发布数字是否仍然逐位成立、给第二期的核心映射做稳健性补强、以及把仓库打包成可分发形态。

## Decision

1. **终稿形态**：Markdown `paper/draft.md` 仍是唯一真源；`paper/latex/main.pdf`（XeLaTeX 编译，25 页）为终稿；不导出 Word（作者决定）。
2. **数据来源边界**：只使用**公开、免鉴权、免付费许可**的数据（Gamma 公开搜索、Polymarket CLOB 公开行情端点、EIA/FRED/ICAP/NOAA/NGFS 公开序列）；不使用需付费或授权的数据（如 CME 结算文件、实时行情），这一排除是**方法边界**，不是待补数据。
3. **刷新与核对**：2026-11-15 重新抓取快照 `data/raw/20261115T095546Z`（31 个事件 / 181 条腿，含 CLOB 历史），在全链条上重放并逐键比对产物——除记录的快照路径字符串外**逐位一致**；已发布产物保持不变（`git checkout -- data/processed figures tables` 还原）。
4. **油价指数稳健性**：把情景权重的基准序列由 RCLC1 换成 RWTC（WTI 现货）或 RBRTE（Brent 现货），E[π] 的跨指数极差只有 **0.249%**（120.48–120.78），比值极差 0.010，市场/无市场比恒为 1.5064；切分点移动 +10.3%/+17.4% → 价值水平来自政策档位，不来自切分点。
5. **公开碳价交叉核查**：用 ICAP Allowance Price Explorer 公开接口（免登录）+ ECB 日均汇率公开镜像取 2025 年各碳市场价格，与 π 带 73.08–168.48 比较：多数体系落在带内或带下，最高的一级拍卖价（瑞士 103.78）也远低于上沿。因此 **π 带的角色被明确为覆盖既有观测的上界区间**，而不是可实现的碳价水平；该核查不改变任何已发布数字。
6. **打包**：新增 `README.md`（数字全部从 `data/processed/*_summary.json` 读取）、`docs/reproduce.md`（15 步复现与故障排查）、`docs/data-availability.md`（10 个数据集的 URL/许可/仓库内副本）、`scripts/checksums.py` 与 `data/reference/CHECKSUMS.sha256`（61 个文件）。
7. **PDF 编译**：生成器只写 `main.tex`；PDF 需另跑两次 XeLaTeX（`docs/reproduce.md` 已写明该步骤与 MiKTeX 字体回退告警为无害噪声）。

## Consequences

- 论文的每一处数字都对应一个可离线复现的产物；`python -m course_eco_service.reproduce` 之后接 `--with-exports` 可重建 LaTeX、幻灯片与投稿自检报告。
- 数据侧的可变部分被压缩到「平台合约结构是否变化」：若无结构变化，数值结论不随刷新漂移；若出现更细档位，需要按第三期门槛重算。
- 政策档位的锚定不再依赖任何需付费的数据源。
