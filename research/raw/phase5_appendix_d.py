"""Phase 5, part A: extend the paper's data-availability appendix (Appendix D).

Adds the data-source policy (public and licence-free only), the frozen
snapshot list, the offline cache list, the one-command replay and the
deliverable formats. It changes no published number.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DRAFT = REPO / "paper" / "draft.md"

NEW_BULLETS = """- **数据来源政策（2026-11-15 作者决定）**：本文只使用**公开、免鉴权、无需付费账户或再分发许可**的数据；需要许可的来源（CME 一手结算文件与实时行情、需要鉴权与层级许可的 Metaculus 聚合历史）不纳入。Polymarket 的 `gamma-api` 与 CLOB 公开行情端点属于前者，继续使用；批量抓取前仍须人工核实平台服务条款。
- **冻结快照清单**：`data/raw/20261113T100627Z`（温度主案例，31 个事件 / 181 条腿，论文数字的唯一来源）、`data/raw/20261113T115602Z`（风暴计数扩展案例）、`data/raw/20261115T025554Z`（2026-11-15 刷新快照，仅作结构性复核证据，未覆盖已发布数字）。每个快照含 `events.json`、`histories.json` 与 `manifest.json`（抓取时间戳、端点、参数、腿数）。
- **离线缓存与校验**：`data/reference/GLB.Ts+dSST.txt`（GISTEMP 首发表）、`data/reference/fred_gdpdef_quarterly.csv`（FRED GDPDEF 平减指数）、`data/reference/eia_rclc1_monthly.csv`（EIA 近月 CL 月度序列）使完整复现无需联网；`data/reference/CHECKSUMS.sha256` 给出入库数据与产物的 SHA-256 清单，脚本 `scripts/checksums.py` 可重算与校验。
- **复现与交付**：一条命令完成全链条（`python -m course_eco_service.reproduce --with-exports`），随后由 `paper/draft.md` 这一唯一真源生成 LaTeX 稿件（XeLaTeX + ctex，`paper/latex/main.pdf`）与 reveal.js 幻灯片（`paper/slides/index.html`）；`python -m course_eco_service.export.check` 对稿件做图号/表号/公式/引用与「数字—产物」一致性检查（当前 ERROR=0、WARN=0）。逐步说明见 `docs/reproduce.md`，逐数据集说明见 `docs/data-availability.md`。
"""


def main() -> int:
    text = DRAFT.read_text(encoding="utf-8")
    anchor = "### D. 数据可得性声明\n\n"
    if anchor not in text:
        raise SystemExit("appendix D anchor not found")
    if "数据来源政策（2026-11-15 作者决定）" in text:
        print("already applied")
        return 0
    text = text.replace(anchor, anchor + NEW_BULLETS, 1)
    DRAFT.write_text(text, encoding="utf-8")
    print("appendix D extended")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
