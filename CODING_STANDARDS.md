# 编码标准

审阅时看这份文件；细则与证据在各专项文档里，本文只放「机器查不了、只能靠人判断」的部分。

1. **口径与实现必须一致。** 改取数代码、阈值或观测集合定义，就要同步改三处：模块 docstring、
   `docs/data-sources.md`、`data/reference/resolution_sources.json`。
   注释里写「aw 只取 report_type=3」而代码取 3+4，是本仓库出现过的事故。
   机械兜底：`python scripts/check_convention_registry.py`。

2. **主案例零行为改动。** 温度月阶梯（`pipeline/implied.py`、`pipeline/implied_counts.py`、
   `buckets.parse_bucket`）是冻结回归的主体，改动必须显式说明并附
   `python scripts/regress.py --check` 的输出（期望 58/58）。

3. **新族数字不进论文正文，不进 `data/processed/` 的清单。** 这是票 02 的决定；
   快照进 `data/raw/**`，因此要进 `data/reference/CHECKSUMS.sha256`。

4. **提交前跑 `python scripts/check_all.py`**（清单 / 冻结回归 / 包内与研究侧对齐 / 口径登记表）。
   重算清单时先提交内容改动、再还原行尾、最后算清单——顺序反了会把未提交的改动冲掉。

5. **不要在注释里复述代码。** 注释写「为什么这么取」和「取错了会怎样」，不写「这里调用了某某函数」。
   口径类的注释要能被 `docs/data-sources.md` 指到。

6. **中文注释与文档语气照 `.scratch/ecosystem-service-paths/map.md` 既有写法**：
   结论句在前、理由在后，不写客套话。
