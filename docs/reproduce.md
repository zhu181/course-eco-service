# 复现指南（离线优先）

本指南给出从全新克隆到字节一致产物的完整步骤。默认路径**不需要联网**：`data/raw/` 下的 Polymarket 冻结快照与
`data/reference/` 下的外部参考缓存均已入库。

逐数据集的来源、许可状态与存放位置见 `docs/data-availability.md`；论文正文的数据可得性声明见
`paper/draft.md` 的「D. 数据可得性声明」。

## 1. 获取代码

```powershell
git clone <仓库地址> course-eco-service
cd course-eco-service
git rev-parse HEAD        # 记录用于比对的提交号
```

仓库无远程依赖时可跳过克隆，直接在本地副本上操作。全部已发布数字由冻结快照
`data/raw/20261113T100627Z` 产生；该快照路径记录在 `data/processed/panel_summary.json` 的 `snapshot` 字段。

## 2. 建立环境

要求 Python ≥ 3.14（见 `pyproject.toml` 的 `requires-python`），包管理器 `uv`（本仓库锁定 0.13.8）。

```powershell
uv sync
.venv\Scripts\python.exe -V        # 期望 3.14.x
```

`uv sync` 会创建 `.venv` 并以可编辑方式安装本包（`site-packages` 内生成 `course_eco_service.pth`），
因此 `python -m course_eco_service.*` 可直接运行。

若改用仓库外的解释器（例如系统 Python）直接运行脚本，需自行把 `src` 加入模块搜索路径：

```powershell
$env:PYTHONPATH = "src"
```

依赖：`pandas`、`numpy`、`matplotlib`、`altair`、`xarray`、`netcdf4`、`cdsapi`、`marimo`。
只有 `--with-c3s` 分支真正需要 `cdsapi`/`netcdf4`/`xarray`。

## 3. 离线重放（推荐路径）

```powershell
.venv\Scripts\python.exe -m course_eco_service.reproduce --with-exports
```

该命令按以下顺序调用各阶段（每阶段都是 `python -m course_eco_service.pipeline.<stage>` 子进程）：

| 顺序 | 阶段 | 主要产物 |
|---|---|---|
| 1 | `panel` | `data/processed/ladder_panel.csv`、`panel_summary.json` |
| 2 | `implied` | `data/processed/implied_scores.csv` |
| 3 | `persistence` | `data/processed/persistence_scores.csv`、`persistence_summary.json` |
| 4 | `calibration` | `data/processed/calibration_tests.json` |
| 5 | `sensitivity` | `data/processed/sensitivity_matrix.csv`、`sensitivity_summary.json` |
| 6 | `carbon_chain` | `data/processed/carbon_chain.csv`、`carbon_chain_summary.json` |
| 7 | `oil_reference` | 读取 `data/reference/eia_rclc1_monthly.csv` |
| 8 | `scenario_map` | `data/processed/scenario_price_map.json` |
| 9 | `carbon_chain_scenarios` | `data/processed/carbon_chain_scenarios.csv`、`carbon_chain_scenarios_summary.json` |
| 10 | `phase2_sensitivity` | `data/processed/phase2_sensitivity.csv` |
| 11 | `threshold` | `data/processed/threshold_summary.json`、`threshold_sweep.csv` |
| 12 | `exports` | `figures/*.png|pdf|svg`、`tables/*.csv|md` |
| 13 | `export.latex` | `paper/latex/main.tex` |
| 14 | `export.slides` | `paper/slides/index.html` |
| 15 | `export.check` | `paper/submission-check.md` |

第 13–15 步由 `--with-exports` 触发，均为离线操作。**注意**：`export.latex` 只生成 `main.tex`，
不会调用 TeX 引擎；编译 PDF 需另行执行（见 §6）。

命令末尾会回读 `data/processed/*_summary.json` 打印头条数字（Brier、命中率、NPV、方差份额、门槛等），
并列出全部产物。这段输出来自已提交产物，因此可用来核对本次重放是否与论文数字一致。

常用变体：

```powershell
# 显式指定快照（默认读 panel_summary.json 中记录的冻结快照）
.venv\Scripts\python.exe -m course_eco_service.reproduce --snapshot data/raw/20261113T100627Z

# 只跑第一期
.venv\Scripts\python.exe -m course_eco_service.reproduce --without-phase2 --without-phase3

# 附加风暴计数扩展案例（使用 data/raw/20261113T115602Z 快照）
.venv\Scripts\python.exe -m course_eco_service.reproduce --with-storm
```

### 读法约定（读数窗口）

`implied` 阶段默认按 `at_end_date`（合约截止时刻读价）计算，这是论文正文的口径。除该默认口径外，
`pipeline/implied.py` 支持三种读法枚举（`pre_publication` / `at_end_date` / `post_publication`）：

```powershell
# 只换读法、另存产物，不覆盖冻结产物
.venv\Scripts\python.exe -m course_eco_service.pipeline.implied --reading-convention post_publication
```

非默认读法**禁止**覆盖 `data/processed/implied_scores.csv`（冻结产物），只写到另存路径，
并在产物里带上 `reading_convention` / `release_proxy` / `window_offset_days` / `echo_upper_bound` 四列。
`post_publication` 只作**回声上限**报告，不是市场表现陈述；其读法与发布时刻代理偏差的量化见
`research/gistemp-release-proxy-bias.md`，读法约定的纪律见论文附录 F 与 `research/raw/reading_convention/`。

完整重放的耗时尚未在本次整理中实测，按既往记录约 90–150 秒。

## 4. 需要联网的步骤（可选）

默认全部关闭；只有显式加参数才会触网。

| 参数 | 网络依赖 | 说明 |
|---|---|---|
| `--with-collect` | `gamma-api.polymarket.com`、`clob.polymarket.com` | 重新抓取温度/风暴快照，写入 `data/raw/<新时间戳>/`。抓取成功**不**改变已发布数字：默认快照仍是冻结快照，需要用新快照重算时显式传 `--snapshot` |
| `--with-c3s` | CDS API（需凭据） | 重跑 C3S 季节预报臂；原始 NetCDF 缓存于 `data/raw/c3s/`，入库的是派生量 |
| `--with-storm` | 无 | 重放风暴计数扩展案例（数据已在库） |

政策：本项目只使用公开、免鉴权、无需付费账户或再分发许可的数据源；不纳入需要许可的来源
（CME 一手结算文件与实时行情、需要鉴权与层级许可的 Metaculus 聚合历史）。

## 5. 验证产物与提交逐位一致

```powershell
git status --porcelain          # 期望：无输出（工作树干净）
git diff --stat                 # 期望：无输出
```

若 `git status` 非空，说明本次重放产生了与提交不一致的产物，常见原因与处理：

- 只重放了部分阶段 → 用完整命令（含 `--with-exports`）重跑一次；
- 传了 `--snapshot` 指向新快照 → 去掉该参数，用默认冻结快照重跑；
- 使用了不同版本的依赖 → 检查 `uv.lock` 是否被改动，用 `uv sync` 恢复锁定版本。

产物哈希可用清单逐项核对：

```powershell
.venv\Scripts\python.exe scripts\checksums.py --check   # 期望：OK，且返回码为 0
```

`scripts/checksums.py` 覆盖 `data/raw/**`、`data/reference/**`（不含清单自身）、`figures/**`、`tables/**`
与 `data/processed/` 中的已提交 summary JSON；重新计算清单用同一脚本不带 `--check`。

主案例的**冻结回归**另有一层：`data/reference/regression_baseline.sha256` 记录 58 个已提交产物
（`data/processed/`、`figures/`、`tables/`）的哈希，`scripts/regress.py --check` 逐个核对，任何差异都返回码 1：

```powershell
.venv\Scripts\python.exe scripts\regress.py --check   # 期望：OK: 58/58 artefacts match the baseline
```

文本产物按 LF 归一后哈希（Windows 上 pipeline 写出 CRLF，而仓库存 LF），二进制产物（PDF/PNG）按原字节哈希。
路径 J 新族的产物**不在**这份基线里（它们对着研究侧核验，见 `scripts/verify_family_alignment.py`）。
日高温族模块 `course_eco_service.pipeline.temp_daily_family` 支持窗口选择：`--window wu|ts|aw|all`（预设
三结算窗口）或 `--date-window START:END`（可重复，含端点的本地日期），在全量快照
（`data/raw/20261201T100900Z`）上切出对应窗口的事件；不带窗口参数时行为与未过滤完全一致。
基线只在**有意**改动产物时才用 `--write` 重录。

### 5.1 一条命令跑完四项检查

```powershell
.venv\Scripts\python.exe scripts\check_all.py   # 期望：OK: 4 checks passed
```

四项检查都只用标准库、不联网：清单核对（`scripts/checksums.py --check`）、主案例冻结回归
（`scripts/regress.py --check`）、包内与研究侧逐位对齐（`scripts/verify_family_alignment.py`）、
口径登记表与源码一致（`scripts/check_convention_registry.py`）。
CI（`.github/workflows/checks.yml`）跑的就是这一条，任何一项失败都返回码 1。

### 5.2 改清单时的顺序（踩过的坑）

**先提交内容改动 → 再把行尾还原成 LF → 最后重算清单。**
还原行尾用的是 `git checkout-index -f -- <paths>`，它会把**未提交**的改动一起还原掉，
所以只对本次没改过的路径用；否则刚改好的 `data/reference/**` 会被冲掉。


## 6. 编译 PDF（可选，需 MiKTeX/TeX Live）

```powershell
cd paper\latex
xelatex -interaction=nonstopmode -halt-on-error main.tex
xelatex -interaction=nonstopmode -halt-on-error main.tex   # 第二遍解析 \ref/\label
```

需要 XeLaTeX + ctex，以及 `geometry`、`booktabs`、`longtable`、`graphicx`、`amsmath`、`caption`、
`enumitem`、`hyperref`。幻灯片 `paper/slides/index.html` 生成时离线，但页面运行时从
`cdn.jsdelivr.net` 加载 reveal.js 4.6.1，浏览需要联网。

## 7. 故障排查

| 症状 | 原因 | 处理 |
|---|---|---|
| `RuntimeError: failed to fetch https://gamma-api.polymarket.com/public-search?q=temperature+increase&limit_per_type=100: <urlopen error [WinError 10060] 连接尝试失败>` | 出口路由不可达（已知为网络出口问题，非接口或解析逻辑问题） | 用默认参数重跑（无需联网）；需要新快照时确认出口可用后再加 `--with-collect`。抓取失败不会留下半成品快照 |
| `clob.polymarket.com` 请求超时或 4xx | CLOB 价格历史端点当前默认不下载（本项目不依赖 CLOB API）；批量抓取前须人工核实平台服务条款 | 不加 `--with-collect`；用已入库的 `data/raw/<时间戳>/histories.json` |
| `ModuleNotFoundError: No module named 'course_eco_service'` | 包未安装或未加入模块路径 | `uv sync`；或 `$env:PYTHONPATH = "src"` |
| CDS 相关报错（`cdsapi` 认证失败、401） | `~/.cdsapirc` 缺失或凭据无效 | 写入 CDS API key 与 URL 后再运行 `--with-c3s`；注意该分支的原始 NetCDF 约 800 MB，不入库。默认重放不需要它 |
| XeLaTeX 报 `File 'ctex.sty' not found` | MiKTeX 未装 ctex 或包数据库未更新 | 用 MiKTeX Console 安装缺失包并更新包数据库 |
| XeLaTeX 控制台出现字体回退警告（`Font shape ... undefined` / `Missing character`） | 字体回退噪声，通常不影响 PDF 内容 | 用 `\IfFontExistsTF` 已内置的回退链（Times New Roman → DejaVu Serif → Liberation Serif）；若出现 `Missing character` 且影响排版，安装对应字体后重编 |
| `xelatex` 无法识别 | 未加入 `PATH` | 把 MiKTeX 的 `miktex\bin\x64` 加入 `PATH`（本机路径：`C:\Users\30922\AppData\Local\Programs\MiKTeX\miktex\bin\x64\`），或在终端里用完整路径调用 |
| `export.check` 报 ERROR/WARN 非零 | 手稿与产物不一致（图号/表号/公式/引用/数字） | 按 `paper/submission-check.md` 的定位逐条修正 `paper/draft.md`，不要直接改生成物 |
| `scripts/check_convention_registry.py` 报 `not named in data-sources.md` 或 `evidence path does not exist` | 口径登记表与 `docs/data-sources.md` 或源码对不上（多半是登记表改了、文档没改，或证据指向了被 gitignore 的临时目录） | 以源码为准改登记表，并同步 `docs/data-sources.md` 的第三节；证据只指向**入库**的文件 |
| `git status` 出现 `paper/latex/main.tex` 差异 | `export.latex` 输出与提交版本不一致 | 说明 `paper/draft.md` 已被修改而未重生成；重跑 `--with-exports` 后再提交（手稿本身是唯一真源） |
