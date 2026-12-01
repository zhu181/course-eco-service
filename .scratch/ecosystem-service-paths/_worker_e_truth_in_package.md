# Worker E — 票 12 第 1/5 问：真值侧与气候学基线搬进包内

## 背景

仓库 D:/sources/course-eco-service，分支基点 = main (d0b67ae)。论文 §4.6 已采用族级数字（路径 A/C/J），这些数字来自包内 `data/processed/*_family_summary.json`，但其**真值与气候学输入**仍由 `research/raw/` 的 CSV 经 `--truth` / `--climatology` 传入包内族模块（`src/course_eco_service/pipeline/precip_family.py`、`earthquake_family.py`、`temp_daily_family.py`）。本任务把它们搬进包内，使包内管线自足。

## 任务

1. **通读现状**：
   - `research/raw/precip_truth_table.py`（或生成 `precip_truth_table.csv` / `precip_climatology.csv` 的脚本）、`earthquake_truth_and_climatology.py`、`heat_daily_family_truth.py` + `heat_daily_truth.py` —— 摸清每个真值源的产品口径（见 `docs/data-sources.md` 五问与 `data/reference/resolution_sources.json` 的 11 条口径记录）。
   - 包内族模块如何消费 `--truth` / `--climatology` CSV（列名、键、`truth_bucket_index`）。
2. **新建包内真值模块**（建议 `src/course_eco_service/pipeline/truth_sources.py` 或按族拆分），要求：
   - 仅用标准库（urllib / csv / json / hashlib 等），不引入第三方依赖；**不得依赖 pytz/tzdata**（夏令时切换手写，参考 `contract_time.py` 与研究侧脚本的窗口规则：AWC 次日 + 30 小时、美东窗口跨 DST 等）。
   - 能重建（不要求逐字节相同，但数值与键完全一致）三族的真值表与气候学基线：降水（ACIS 区域产品 Xthr + Met Office Heathrow）、地震（USGS FDSN count，窗口边界 DST 感知）、日高温（IEM/AWC 例行观测 + 日极值口径，三窗口）。
   - 输出列保持与现有 `--truth` CSV 相同（含 `as_of` / `source_checked_at` 两列的 as-of 语义；`as_of` 描述观测窗口，`source_checked_at` 为取数时刻）。
   - 取数结果缓存（沿用 `docs/data-sources.md` 的缓存纪律：包内缓存目录不进 git，或落到 `data/raw/` 冻结快照并在 checksums 清单登记——二选一，记录理由）。
3. **接线 reproduce**：`src/course_eco_service/reproduce.py` 为三族增加「包内真值」来源开关；**默认路径仍是离线（消费 research/raw 的 CSV 或冻结缓存），不联网**。`--with-truth-sources`（或等价开关）打开时先取数/读缓存再跑族模块。
4. **验收（硬性）**：
   - 默认离线 reproduce：`python scripts/check_all.py` 4/4，`python scripts/checksums.py --check` 74/74，`python scripts/regress.py --check` 58/58，`python -m course_eco_service.export.check` ERROR=0，**所有已发布数字逐位不变**（0.295878 / 0.661906 / 30-of-30 / 1.946929 与 §4.6 族级数字）。
   - 包内真值模式跑出的 `*_summary.json` 与现有产物的**全部键值一致**（允许文件字节不同，但被 checksums/export.check 钉住的键必须一致）；对比报告写入交付说明。
   - 网络不可用时包内真值模式须报清晰错误并指向缓存/离线路径。
5. **记录**：更新 `.scratch/ecosystem-service-paths/issues/12-temp-daily-family-truth-side.md`（第 1/5 问 resolved，写明选型与理由）；若改了取数口径，同步 `docs/data-sources.md` 与 `data/reference/resolution_sources.json`。

## 红线

- 不改 `paper/draft.md`、`paper/slides/`、任何已发布数字。
- 不动 `research/` 下现有文件的语义（可新增文件）。
- **不要 git commit / git add**：把改动留在工作区，我统一审阅提交。
- 遵守 `CODING_STANDARDS.md` 与 `AGENTS.md`（改动前后跑 `python scripts/check_all.py`）。

## 交付报告

写到 `.scratch/ecosystem-service-paths/_worker_e_delivery_report.md`：实现文件清单、每个真值源的口径决策（含 DST 处理）、对比验证结果（包内真值 vs research CSV 的键值 diff）、check 结果、遗留问题。
