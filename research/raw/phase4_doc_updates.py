"""Phase-4 documentation updates (wording checklist, ADR, ticket, map, handoff).

All prose edits go through this script: PowerShell here-strings garble CJK, so
every write happens in Python with explicit UTF-8.
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PHASE = REPO / ".scratch" / "polymarket-eco-value-chain-phase4"


def append(path: Path, text: str) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(text)


def main() -> int:
    # 1. wording checklist -------------------------------------------------
    wording = REPO / "paper" / "wording-check.md"
    append(
        wording,
        "\n## 七、第四期（投稿形态精修）新增措辞与标注自查\n\n"
        "| # | 位置 | 变更 | 依据 |\n|---|---|---|---|\n"
        "| 1 | §3.4 / §4.2 / §4.4(1) / §4.6(3) | 正文新增「图 3」「图 2」「图 4」「图 5」的引用句 | "
        "图注已进入 `paper/draft.md`（`![图 N：…](…) {#fig:…}`），LaTeX 侧图号与图注可交叉引用 |\n"
        "| 2 | §3.5.1 | 新增「符号表」（16 行） | ADR 0004：符号表随源文件维护，避免正文符号定义漂移 |\n"
        "| 3 | §5.1–§5.4 | 段内粗体导语改为三级标题 | ADR 0004：只改层级，不改句子内容 |\n"
        "| 4 | 全文 | 公式改为标准 LaTeX 写法（`$…$` 与 `$$…$$ {#eq:…}`），4 个关键公式编号 | "
        "ADR 0004：逐条核对数值与含义，未改任何数 |\n"
        "| 5 | 文末 | 新增「参考文献」14 条（GB/T 7714-2015 数字制），正文首次提及处加 `[n]` | "
        "ADR 0004：仅文献标注，不改任何结论 |\n"
        "| 6 | §3.2 第 1 条 | 删除内部占位标记 `@@n` | 排印残留清理 |\n\n"
        "复核方式：`python -m course_eco_service.export.check` → ERROR=0、WARN=0；"
        "组 H「数字—产物一致性」13 项全部通过。\n",
    )

    # 2. ADR 0004 amendment ------------------------------------------------
    adr = REPO / "docs" / "adr" / "0004-manuscript-single-source-standard-math-and-submission-check.md"
    append(
        adr,
        "\n## 补充（2026-11-15，执行记录）\n\n"
        "- **图号来源**：图号取自图件文件名（`fig1`…`fig5`），不再按出现顺序编号，"
        "以保证 LaTeX 稿、幻灯片与 `figures/` 产物三者一致。\n"
        "- **校验接入**：类型检查脚本 `course_eco_service.export.check` 已接入 "
        "`course_eco_service.export.build` 与 `course_eco_service.reproduce --with-exports`；"
        "有 ERROR 时命令返回非零。\n"
        "- **检查器三处误报修正**：① 参考文献段内的 DOI 下划线不再按「未排印下标」报告；"
        "② 正文中的有序列表项不再被误判为参考文献条目；③ 图号改按文件名匹配。\n"
        "- **本次结果**：`ERROR=0`、`WARN=0`；`paper/latex/main.pdf` 23 页，编译日志 0 错误、"
        "0 缺字、0 未定义引用、0 LaTeX 警告。\n",
    )

    # 3. ticket answer -----------------------------------------------------
    ticket = PHASE / "issues" / "00-next-round-scope.md"
    append(
        ticket,
        "\n## 执行结果（2026-11-15）\n\n"
        "13 条决策全部落地：\n\n"
        "1. `paper/draft.md` 改写为投稿形态：4 个编号公式（`{#eq:implied-norm}`、`{#eq:power}`、"
        "`{#eq:damage}`、`{#eq:npv}`）、59 处行内公式、17 条 `表：` 题注、5 个带 `{#fig:…}` 的图行、"
        "§3.5.1 符号表、§5.1–§5.4 独立成标题、文末 14 条 GB/T 7714 参考文献与正文 `[n]` 标注。\n"
        "2. `src/course_eco_service/export/latex.py` 重写（1114 行）：确定性行内数学、编号公式与"
        "交叉引用、题注驱动的表/图、`equation/align/equation*` 分流、修复「相邻段落被合并」的旧缺陷。\n"
        "3. 新增 `src/course_eco_service/export/check.py`（A–H 八组检查，含「数字—产物一致性」13 项"
        "运行时核对）与生成物 `paper/submission-check.md`。\n"
        "4. 幻灯片同步为 15 页（新增「交付形态与守门」页）。\n"
        "5. 校验接入 `export.build` 与 `reproduce --with-exports`。\n"
        "6. 验证：`python -m course_eco_service.reproduce --with-exports` 全链通过，"
        "第一、二期产物逐字节不变，`git status` 干净。\n",
    )

    # 4. map.md pointer ----------------------------------------------------
    map_path = PHASE / "map.md"
    append(
        map_path,
        "\n## 2026-11-15 执行结果\n\n"
        "- 第四期（投稿形态精修）已完成并提交；ADR 0004 状态 accepted。\n"
        "- 交付物：`paper/latex/main.pdf`（23 页）、`paper/slides/index.html`（15 页）、"
        "`paper/submission-check.md`（ERROR=0 / WARN=0）。\n"
        "- 剩余工作（下一期，按用户确认的顺序）：① 第一方 CME 结算文件（付费/授权）到位后"
        "重做能源腿核对；② 平台数据变化时重算 §4.7 门槛。\n",
    )

    # 5. handoff -----------------------------------------------------------
    handoff = PHASE / "handoff-phase4-2026-11-15.md"
    handoff.write_text(
        "# 第四期交接文档（2026-11-15）\n\n"
        "## 0. 本期一句话\n\n"
        "把论文从「可读的 Markdown」升级为「可提交的终稿」：单一真源 + 标准数学排版 + "
        "内嵌图注表注 + 参考文献 + 脚本化排印校验，并让校验脚本进入一键复现链。\n\n"
        "## 1. 交付物\n\n"
        "| 文件 | 说明 |\n|---|---|\n"
        "| `paper/draft.md` | 唯一真源（643 行） |\n"
        "| `paper/latex/main.tex` / `main.pdf` | XeLaTeX + ctex 生成物，23 页，编译 0 错误 |\n"
        "| `paper/slides/slides.md` / `index.html` | reveal.js 4.6.1，15 页 |\n"
        "| `paper/submission-check.md` | 排印与一致性校验报告（A–H 八组） |\n"
        "| `src/course_eco_service/export/check.py` | 校验脚本（stdlib only） |\n"
        "| `docs/adr/0004-...md` | 本期决策（accepted） |\n\n"
        "## 2. 命令\n\n"
        "```powershell\n"
        ".\\.venv\\Scripts\\python.exe -m course_eco_service.reproduce --with-exports\n"
        ".\\.venv\\Scripts\\python.exe -m course_eco_service.export.check --strict\n"
        "cd paper\\latex; xelatex -interaction=nonstopmode -halt-on-error main.tex\n"
        "```\n\n"
        "## 3. 本期数字（与产物一致，校验组 H 逐项核对）\n\n"
        "- 校准：Brier 0.295878 / 概率 0.661906 / 25-of-30；\n"
        "- 价值：NPV 5.7842e12 USD，市场/无市场 1.5064；\n"
        "- 第二期：E[π] 120.78 USD/tCO₂，倍数 4.026；\n"
        "- 第三期：结构性上限 3.7729e-04（≈0.04%），σ* 0.38467 °C，f* 0.015046。\n\n"
        "## 4. 边界\n\n"
        "- 第一期结论红线未动：0.296 / 0.662 / 25-of-30、四臂对照、四件方法工具、§4.4 数值全部保持。\n"
        "- 期刊模板与英文版明确不在本期范围（ADR 0004）。\n"
        "- 平台能源腿仍不达准入（R3/R5/R6/R7 不通过），结论不变、理由已由 2026-11-15 复核更新。\n\n"
        "## 5. 下一期（用户已确认顺序）\n\n"
        "1. 第一方 CME 结算文件（付费/授权）到位后，重做 2025–2026 能源腿核对；\n"
        "2. 平台数据发生实质变化时重算 §4.7 门槛；\n"
        "3. 可选：碳市场专用平减指数对照（A12 现为美国 GDP 平减指数）。\n",
        encoding="utf-8",
    )

    temp = Path(tempfile.gettempdir()) / "handoff-course-eco-service-phase4-2026-11-15.md"
    shutil.copyfile(handoff, temp)
    print("handoff ->", handoff)
    print("handoff ->", temp)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
