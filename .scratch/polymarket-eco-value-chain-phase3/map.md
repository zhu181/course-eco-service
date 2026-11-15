# 第三期地图（已收口）

Label: wayfinder:map

## Destination

第三期 = **门槛化**（把第二期预先承诺的「市场通道份额 >5% 则改写」规则变成可计算门槛）+ **传播型交付**（整篇 LaTeX 稿 + 中文 reveal.js 幻灯片，脚本生成，Markdown 为唯一真源）。目的地已达成：§4.7 写入「结构性上限 + 两个反事实例外」；`paper/latex/main.pdf`（21 页）与 `paper/slides/index.html`（14 页）由脚本生成并可离线复现。

## Notes

- **前两期为已定资产**：`paper/draft.md`、`figures/`、`tables/`、`data/processed/`、`src/course_eco_service/pipeline/`（含第二期新增的 `oil_reference.py`、`scenario_map.py`、`carbon_chain_scenarios.py`、`phase2_sensitivity.py`、`us_deflator.py`）、`research/`、`docs/adr/0002`。
- **只做加法**：第三期不替换任何已交付数字；新结果写成独立小节与敏感性附录。
- **新增外部假设必须显式标注**（沿用 A11/A12 的规矩，列入 §3.6 假设表与 §5.3 局限）。
- **写代码与注释用英文**；票、地图、论文正文可用中文。
- **每个会话应调用的技能**：需要决策时 `grilling` + `domain-modeling`；需要外部事实时 `research`。
- **数据环境**：gamma-api / clob 需 Warp VPN 才稳定可达；EIA / FRED 直连可达；CME 一手结算文件需付费/授权。
- **本地图是规划性的**：每张票解决一个决策；执行在决策定案后进行。

## Decisions so far

- [下一轮任务与存档形式](issues/00-next-round-scope.md)（grilling，2026-11-15 收口）：第三期主任务 = **门槛化**（§4.7，把「市场通道 >5% 则改写」变成可计算门槛，主张为「结构性上限 + 两个反事实例外」）；并行执行项 = **传播型交付**（脚本生成整篇 LaTeX 稿 + 中文 reveal.js 幻灯片，SVG/PDF 矢量图）；新增假设 **A13**；归档沿用第二期全套（ADR 0003、GLOSSARY、交接文档、一键复现、提交）；网络离线优先，缺网络时通知用户。
- 执行结果（2026-11-15 收口）：门槛化落地为 `pipeline/threshold.py` + `tables/table6_market_channel_threshold.md`；结构性上限 3.77e-04（比 5% 低约 133 倍）、σ\* = 0.3847 °C、f\* = 0.01505；传播型交付落地为 `src/course_eco_service/export/`（LaTeX 21 页 PDF + reveal.js 14 页，Markdown 为唯一真源）；ADR 0003 accepted；交接文档 `handoff-phase3-2026-11-15.md`。第一、二期已交付数字逐字节不变。

## Not yet specified

- 第三期的**执行切分**已定（见上票），执行完成后补记结果。
- 门槛结论随**合约结构**变化：若平台出现更细档位或连续报价，§4.7 的上限与门槛需重算（写入 §5.3 局限 15）。

## Out of scope

- 修改第一期或第二期已交付的结论与数字。
- 在 Polymarket 上创建合约或拉取他人建设的政策市场。
- `china_landfall` 除非被选为第三期主任务。
- Metaculus 数值入库（API 鉴权与 ToS 未解）。
