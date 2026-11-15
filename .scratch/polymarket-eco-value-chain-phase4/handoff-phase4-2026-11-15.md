# 第四期交接文档（2026-11-15）

## 0. 本期一句话

把论文从「可读的 Markdown」升级为「可提交的终稿」：单一真源 + 标准数学排版 + 内嵌图注表注 + 参考文献 + 脚本化排印校验，并让校验脚本进入一键复现链。

## 1. 交付物

| 文件 | 说明 |
|---|---|
| `paper/draft.md` | 唯一真源（643 行） |
| `paper/latex/main.tex` / `main.pdf` | XeLaTeX + ctex 生成物，23 页，编译 0 错误 |
| `paper/slides/slides.md` / `index.html` | reveal.js 4.6.1，15 页 |
| `paper/submission-check.md` | 排印与一致性校验报告（A–H 八组） |
| `src/course_eco_service/export/check.py` | 校验脚本（stdlib only） |
| `docs/adr/0004-...md` | 本期决策（accepted） |

## 2. 命令

```powershell
.\.venv\Scripts\python.exe -m course_eco_service.reproduce --with-exports
.\.venv\Scripts\python.exe -m course_eco_service.export.check --strict
cd paper\latex; xelatex -interaction=nonstopmode -halt-on-error main.tex
```

## 3. 本期数字（与产物一致，校验组 H 逐项核对）

- 校准：Brier 0.295878 / 概率 0.661906 / 25-of-30；
- 价值：NPV 5.7842e12 USD，市场/无市场 1.5064；
- 第二期：E[π] 120.78 USD/tCO₂，倍数 4.026；
- 第三期：结构性上限 3.7729e-04（≈0.04%），σ* 0.38467 °C，f* 0.015046。

## 4. 边界

- 第一期结论红线未动：0.296 / 0.662 / 25-of-30、四臂对照、四件方法工具、§4.4 数值全部保持。
- 期刊模板与英文版明确不在本期范围（ADR 0004）。
- 平台能源腿仍不达准入（R3/R5/R6/R7 不通过），结论不变、理由已由 2026-11-15 复核更新。

## 4b. 本期附带修复

- 矢量图产物改为确定性输出（固定 SVG hashsalt、去掉嵌入日期），重跑后 `figures/*.svg`、`figures/*.pdf` 逐字节一致。

## 5. 下一期（用户已确认顺序）

> **2026-11-15 追加决定（经复核后修订）**：数据边界按**是否需要鉴权或许可**划分，而非按厂商名称。本项目**继续使用公开、免鉴权的数据**（Polymarket gamma-api 与 CLOB 公开行情端点、EIA/FRED/ICAP/NGFS 等公开序列），**不纳入需要付费账户或再分发许可的数据**（CME 一手结算文件与实时行情）。`collect.py` 的 CLOB 历史价下载因此**恢复默认开启**，可用 `--no-clob-history` 关闭；油价腿的一手结算核对不再追取，主张强度停在「规则文本确证 + 基差容差内可复核」。已冻结的第一期快照不受影响。

1. 第一方 CME 结算文件（付费/授权）到位后，重做 2025–2026 能源腿核对；
2. 平台数据发生实质变化时重算 §4.7 门槛；
3. 可选：碳市场专用平减指数对照（A12 现为美国 GDP 平减指数）。
