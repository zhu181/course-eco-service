# Phase 5 map — 终稿交付 / 公开数据刷新 / 稳健性补强 / 打包归档

## 目的

把第四期的「可投稿形态」推进到「可交付、可复现、可分发」：终稿与数据/代码可用性说明到位；平台公开数据刷新并核对已发布数字；三项稳健性检验；仓库打包。

## 本期范围（四项，用户全选；附注「不使用 word，只使用 latex 作为终稿」）

| 项 | 内容 | 状态 |
| --- | --- | --- |
| A | LaTeX 终稿 + 数据与代码可用性声明（不导出 Word） | done |
| B | 公开免鉴权数据刷新与逐键差异报告 | done |
| C | 稳健性补强：油价指数映射 + 公开碳价交叉核查 | done |
| D | 打包归档：README / 复现手册 / 数据可用性 / 校验和 | done |

## 决策（详见 ADR 0005）

1. Markdown 是唯一真源，PDF 为终稿；不导出 Word。
2. 数据来源边界 = 公开 + 免鉴权 + 免付费许可；排除 CME 结算文件与实时行情（方法边界，非待办）。
3. 刷新只作为证据留档，已发布产物不变。
4. 跨油价指数 E[π] 极差 0.249% → 价值水平来自政策档位。
5. π 带被读作覆盖既有碳价观测的上界区间。
6. `scripts/checksums.py` + `data/reference/CHECKSUMS.sha256` 固化产物指纹。

## 产物

- `paper/latex/main.pdf`（25 页终稿）、`paper/slides/index.html`（16 页）、`paper/submission-check.md`（ERROR=0 / WARN=0 / INFO=19）
- `research/oil-index-mapping-robustness.md`、`research/carbon-price-crosscheck.md`、`research/refresh-2026-11-15.md`
- `README.md`、`docs/reproduce.md`、`docs/data-availability.md`、`scripts/checksums.py`
- 新快照 `data/raw/20261115T095546Z`（刷新证据）

## 明确不做

- 不导出 Word / 期刊模板；不做英文版。
- 不使用需付费或授权的数据源，不追取 CME 一手结算文件。
- 不改变任何已发布数字（校准 0.296 / 0.662 / 25-of-30；四臂对比；四个方法工具；§4.4 数字）。

## 剩余工作（下一期候选）

- 若平台出现更细档位，按第三期门槛重算 §4.7。
- 可选：用碳市场专用的价格指数替代/补充 A12 的美国 GDP 平减指数（需免许可公开序列）。
- 可选：把 `docs/reproduce.md` 的 15 步打包成一条 Docker/Make 入口。
