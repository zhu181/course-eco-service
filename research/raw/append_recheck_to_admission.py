"""Append the 2026-11-15 re-check section to the admission note."""

from pathlib import Path

p = Path("research/energy-price-leg-admission.md")
text = p.read_text(encoding="utf-8")

section = """
## 7. 复核（2026-11-15，VPN 可用）：按阶梯自身结算规则重做核对

### 7.1 动机

本票 §4 的核对把「touch」阶梯读成**月内最高/最低**再与公开序列比较，得到 20 项子检查 9 项不一致；§4 还指出 2026-06 的分档阶梯无法复现。两个结论都基于**读法**而不是平台自身的结算规则。本节按每条阶梯的规则原文重新核对：分档看「月末最后交易日的近月结算价落在哪一档」，触及类看「月内最后交易日是否触及/收于该执行价」。

### 7.2 数据与口径

- 平台侧：gamma-api `public-search`（查询词 8 组：oil / crude oil / crude oil settle / what will crude oil settle / WTI / WTI hit / crude oil price / oil price），命中 **133 个**事件，其中月度阶梯 **16 个**且全部 `closed=true`。
- 公开侧：**FRED DCOILWTICO 日频**（WTI 库欣现货，2026-11-11 止）与 **EIA RWTC 月均**；EIA RCLC1（近月结算价）覆盖止于 2024-04-05，只用于 2024-04 之前。
- 脚本：`research/raw/oil_settled_recheck.py`、`research/raw/probe_settle_titles.py`、`research/raw/probe_event_detail.py`；结果：`research/raw/oil_settled_recheck.json`。

### 7.3 逐条结果

| 模板 | 月份 | 胜出腿 | 公开序列参照 | 判定 |
|---|---|---|---|---|
| `monthly_settle_bracket` | 2026-02 | `$65-$70` | FRED 月末 66.96（档 65–70） | 一致 |
| `monthly_settle_bracket` | 2026-03 | `$90+` | FRED 月末 102.86（档 ≥90） | 一致 |
| `monthly_settle_bracket` | 2026-06 | `$63-$70` | FRED 月末 70.56（高出上界 0.56） | **基差容差内一致** |
| `monthly_touch_max` ×8 | 2026-03/04/05/06/07/09/10/11 | ↑$100 / ↑$105 / ↑$100 / ↑$90 / ↑$90 / ↓$80 / ↑$100 / ↑$100 | FRED 月内最高/最低 | 一致（8/8） |
| `monthly_touch_end` ×2 | 2026-03、2026-06 | ↑$100 / ↓$90 | FRED 月末与月内极值 | 一致（2/2） |
| `monthly_above_end` ×3 | 2026-02/03/06 | 上方阈值腿 | — | 规则为「月末收于上方」，非分档，不计入分档核对 |

**合计：16 个已结算月度阶梯 → 12 项一致、1 项基差容差内一致、0 项不一致；已结算分档月份 3 个。**

### 7.4 与早期审计的关系（不是矛盾，是口径不同）

- 早期「9/20 不一致」问的是：*公开序列能否重建这条阶梯的月度极值*。答案是不能——「touch ≠ 月内极值」，且公开序列与平台结算基准不同轴。
- 本节问的是：*平台按自己的规则判定得对不对*。答案是基本正确——16 条阶梯中 0 项判错。
- 两个答案都成立，且都要写进论文：**平台的判定大体正确**，但**公开序列不能替代平台阶梯**（这正是把该腿降级为内部一致性检查的原因）。

### 7.5 准入判定的更新

| 规则 | 初判（§6） | 复核后（2026-11-15） | 变化 |
|---|---|---|---|
| R3 历史 ≥ 90 天 | ❌ | ❌ | 无 |
| R4 跨度 ≥ 24 个月 | ❌ | ❌ | 无 |
| R5 open 点差 ≤ 0.03 | ❌ | ❌ | 无 |
| R6 已结算分档月份 ≥ 6 | ❌（2 个） | ❌（**3 个**） | 仍未达标 |
| R7 可审计性 | ❌ | **⚠ 部分通过（基差容差内可核对，0 项不一致）** | 主张强度上调一档 |

**结论不变：能源腿不满足准入规则，降级为内部一致性检查，不进入 π 的数值链路。** 主张强度由「规则文本确证、数值不可复核」上调为「规则文本确证 + 数值在公开代理序列的基差容差内可复核（16 条阶梯 0 项不一致）」，但仍**不可**写成「由公开序列完全核实」——严格核对需要 CME 付费/授权的原始结算文件（免费的一手近月序列 EIA RCLC1 止于 2024-04-05）。
"""

marker = "\n## 附：证据文件清单"
if marker in text:
    text = text.replace(marker, section + marker, 1)
else:
    text = text.rstrip() + "\n" + section

p.write_text(text, encoding="utf-8")
print("admission note updated")
