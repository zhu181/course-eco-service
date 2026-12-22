# ADR 0006：presentation 冻结，后续只维护论文相关内容

- Status: accepted
- Date: 2026-12-22
- Deciders: 用户（grilling，三问全数确认）+ 主代理

## Context

`paper/presentation.md`、`paper/presentation.pdf` 与 `paper/slides/`（`slides.qmd`、`build.py`、`slides.pptx`）随 2026-12-15 的查新校验轮一起定稿：presentation.pdf 已按定稿口径交付，`slides.qmd` 是幻灯片唯一真源、`slides.pptx` 为其生成产物。

查新笔记（`research/innovation-prior-art.md`）§7.2 曾提示 presentation.md 存在措辞风险；本轮用户决策是冻结 presentation 侧、不再返工其措辞，把全部维护精力集中到论文稿（`paper/draft.md`，仓库唯一真源，见 ADR 0004）。

若不显式记录，后续会话很可能在同步论文改动时顺手更新幻灯片，导致：① 已交付的 presentation.pdf 与仓库状态漂移；② 与「draft.md 唯一真源」的维护方向冲突。

## Decision

1. **冻结范围**：以下六个文件冻结，今后既不更新内容，也不作为改动对象：
   - `paper/presentation.md`
   - `paper/presentation.pdf`
   - `paper/slides/slides.qmd`
   - `paper/slides/build.py`
   - `paper/slides/slides.pptx`
2. **后续维护范围**：只更新 `paper/draft.md` 及论文相关产物（`paper/latex/`、`figures/`、`tables/`、`data/`、`paper/submission-check.md`、`paper/wording-check.md` 等校验文件）。
3. **共享产物不冻结**：`figures/`、`tables/`、`data/` 同时服务论文与幻灯片，保持可动；幻灯片如未来需要新版，从冻结状态解除后按 slides.qmd 重新生成，不手改 pptx。

## Consequences

- presentation 与论文内容允许漂移：幻灯片反映 2026-12-15 时点口径，不再跟随 draft.md 演进。
- 后续代理以 AGENTS.md 中的冻结条款为直接依据，无需重读本 ADR。
- 解除冻结属于新的范围决策，需用户明示并另行记录。
