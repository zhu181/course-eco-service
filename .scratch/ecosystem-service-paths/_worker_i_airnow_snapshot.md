# Worker I 任务书：AirNow 日表纳入 `data/raw/` 冻结快照体系（票 15 遗留）

## 背景

仓库 `course-eco-service`。路径 G（空气质量嵌套阶梯）的服务侧毛值由 `research/raw/aqi_gross_value.py` 计算，合计 **USD 63,487,258,188.52**（NYC 9,827,045,678.81 / Chicago 46,414,125,160.84 / Columbus 1,311,272,565.22 / Philadelphia 5,934,814,783.91≈783.65），结论已进 `paper/draft.md` §4.6.3。它的输入是 AirNow 的逐日 AQI 档案（`https://files.airnowtech.org/airnow/<年>/<YYYYMMDD>/daily_data_v2.dat`，AQI 第 8 列，区域取站内最大值），目前只缓存在 **git-ignored** 的 `research/_cache/aqi_daily/`，所以这个数字**不能从 `data/raw/` 自举复现**——这是票 15 的遗留项。

## 工作目录

你被派到的 Orca 子工作树（不是 `D:/sources/course-eco-service`）。**只在你自己的工作树里改，不要碰主仓库目录**；不要 `git commit` / `git push`。

## 要做的事

1. **设计并登记一个新的快照类型**（非 Gamma 事件体）：
   - 目录：`data/raw/<UTC stamp>_airnow/`（建议命名与既有 `<stamp>` 风格一致，带 `_airnow` 后缀以免与 CLOB 快照混淆）；
   - 文件：`daily_data_v2.dat`（或按日分文件，你判断哪种更可复现；若分文件，命名 `<YYYYMMDD>_daily_data_v2.dat`）+ `manifest.json`；
   - `manifest.json` 字段至少：`family: "airnow_daily"`、`source_base`、`fetched_at_utc`、覆盖的日期集合与站点清单、每文件的 SHA-256、`notes`（AQI 列号、区域最大口径）。
2. **`pipeline/snapshot.py` 加读取入口**（如 `airnow_daily_path(snapshot)` / `read_airnow_daily(...)`），与现有 `read_events()` 的风格一致（先文档说明，再实现；不破坏现有接口）。
3. **让重放脚本优先读登记快照**：`research/raw/aqi_gross_value.py` 改为优先从 `data/raw/<stamp>_airnow/` 读，找不到才回退 `research/_cache/aqi_daily/`；重跑必须复现 **63,487,258,188.52**（允许分位小数舍入一致；输出 `summary.json` 的四个城值逐项相等）。把 `--snapshot` 参数加上。
4. **checksums**：`scripts/checksums.py` 的 `data/raw` 清单条目按文件原始字节加入这些新文件（当前 77 行 → 增加对应行数），`python scripts/checksums.py --check` 必须 OK。
5. **文档**：`docs/data-sources.md` 加一条 AirNow 的取数条目（URL 模板、列号、区域最大口径、缓存即快照）；`issues/15-aqi-family-nesting-and-pipeline.md` 的遗留项改为"AirNow 已入 data/raw 快照体系"并写验收数字。

## 纪律（红线）

- 不改任何已发布数字（主案例四个数字、族级数字、路径 G 的 63,487,258,188.52）。
- 纯标准库；不新增依赖。
- 写盘统一 LF；二进制原样保存（`.dat` 按原始字节存，不要重新序列化）。
- `research/_cache/` 仍 git-ignored，不要把它提交进去。

## 验收命令（在你的工作树里跑，报告输出尾部）

- `uv run python research/raw/aqi_gross_value.py --snapshot data/raw/<stamp>_airnow`（或你定的参数名）→ 四个城值 + 合计逐项打印
- `uv run python scripts/check_all.py`
- `uv run python scripts/checksums.py --check`
- `uv run python scripts/regress.py --check`
- `uv run python -m course_eco_service.export.check`

## 交付

`.scratch/ecosystem-service-paths/_worker_i_delivery_report.md`：快照目录设计、manifest 字段、代码改动清单、重放对照数字、检查输出、遗留问题。
