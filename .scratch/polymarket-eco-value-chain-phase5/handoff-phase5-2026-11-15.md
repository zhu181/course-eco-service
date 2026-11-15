# Phase 5 handoff — 终稿交付 / 公开数据刷新 / 稳健性补强 / 打包归档

- 日期：2026-11-15
- 目标：把第四期的「可投稿形态」推进到「可交付、可复现、可分发」。
- 红线：已发布数字一律不变（校准 0.296 / 0.662 / 25-of-30；四臂对比；四个方法工具；§4.4 数字；§4.6/§4.7 门槛值）。

## 1. 本期完成项

| 项 | 内容 | 状态 |
| --- | --- | --- |
| A | LaTeX 终稿（25 页）+ 数据与代码可用性声明 | done |
| B | 公开免鉴权数据刷新 + 逐键差异报告 | done |
| C | 稳健性：油价指数映射 + 公开碳价交叉核查 | done |
| D | 打包：README / 复现手册 / 数据可用性 / 校验和 | done |

用户选择四项全做，并附注「不使用 word，只使用 latex 作为终稿」。

## 2. 关键数字（第五期，不改动既有结论）

- 跨油价指数（RCLC1 / RWTC / RBRTE）：E[π] = 120.78 / 120.78 / 120.48 USD/tCO₂（极差 **0.249%**）；比值 4.0260 / 4.0260 / 4.0160；市场/无市场 1.5064 恒定；切分点移动 +10.3% / +17.4%。
- 刷新（快照 `data/raw/20261115T095546Z`，31 事件 / 181 腿，含 CLOB 历史）：除记录的快照路径字符串外**逐位一致**。
- 公开碳价（ICAP 公开接口，2025 年均值，USD/tCO₂）：EU ETS 二级 83.83、EU ETS 拍卖 93.56、英国二级 65.26、英国拍卖 83.63、瑞士拍卖 103.78、德国拍卖 72.12、RGGI 24.78、加州 29.88、中国 10.01、韩国 6.61；π 带 73.08–168.48 → **π 带是覆盖既有观测的上界区间**，最高一级拍卖价也远低于上沿。

## 3. 交付物

- 终稿：`paper/latex/main.pdf`（25 页；`paper/latex/main.tex` 由 `paper/draft.md` 生成）
- 幻灯片：`paper/slides/index.html`（16 页，reveal.js 4.6.1；源 `paper/slides/slides.md`）
- 投稿自检：`paper/submission-check.md`（ERROR=0、WARN=0、INFO=19）
- 复现手册：`docs/reproduce.md`（15 步 + 故障排查）
- 数据可用性：`docs/data-availability.md`（10 个数据集）
- 校验和：`data/reference/CHECKSUMS.sha256` + `scripts/checksums.py`
- 新增研究笔记：`research/oil-index-mapping-robustness.md`、`research/carbon-price-crosscheck.md`、`research/refresh-2026-11-15.md`

## 4. 一键复现

```powershell
# 全链条 + 导出（LaTeX 源、幻灯片、自检报告）
.\.venv\Scripts\python.exe -m course_eco_service.reproduce --with-exports

# 终稿 PDF 需另跑两遍 XeLaTeX（生成器不调用 TeX）
cd paper\latex
xelatex -interaction=nonstopmode -halt-on-error main.tex
xelatex -interaction=nonstopmode -halt-on-error main.tex
```

PDF 编译告警（MiKTeX 找不到 DejaVu/Liberation 的 `.cfg`）为无害噪声；`xelatex` 输出 `Output written on main.pdf (25 pages)` 即为成功。

## 5. 网络状态

- Warp VPN 开启后：`gamma-api.polymarket.com` 200、`clob.polymarket.com/markets` 200、`fred.stlouisfed.org` 超时。
- 免鉴权可用：Gamma 公开搜索、CLOB 公开行情端点（`/prices-history`、`/markets`）、EIA、FRED、ICAP Allowance Price Explorer 公开 API、NOAA GML、NGFS、ECB 汇率公开镜像（frankfurter.dev）。
- 不可用：World Bank 碳定价看板（403 Cloudflare）、欧委会拍卖页与 IEA 页面（404）、CME 结算文件（需付费/授权，按作者决定不使用）。

## 6. 数据来源边界（作者决定）

只使用**公开、免鉴权、免付费许可**的数据；不使用需付费或授权的数据（CME 结算文件、实时行情）。第一期快照内的 CLOB 历史冻结在仓库中，可离线复现。

## 7. 剩余工作（下一期候选）

1. 平台若出现更细档位 → 按第三期门槛重算 §4.7。
2. 可选：用碳市场专用价格指数补充 A12（现用美国 GDP 平减指数 1.4380）。
3. 可选：把 `docs/reproduce.md` 的 15 步收敛成单条 Docker/Make 入口。
4. Word / 期刊模板 / 英文版：按作者决定暂不做。
