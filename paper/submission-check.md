# 稿件提交前一致性检查报告

- 稿件：`D:/sources/course-eco-service/paper/draft.md`
- 图：5 个；表：15 个；标题：43 个

## 一、严重度统计

| 严重度 | 数量 |
|---|---|
| ERROR | 0 |
| WARN | 0 |
| INFO | 14 |

## 图编号一致性（检查组 A）

（无发现）

## 表编号一致性（检查组 B）

| 严重度 | 位置 | 问题 | 建议 |
|---|---|---|---|
| INFO | D:/sources/course-eco-service/paper/draft.md:135 | 表 3 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:204 | 表 5 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:226 | 表 6 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:253 | 表 7 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:268 | 表 8 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:301 | 表 9 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:314 | 表 10 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:324 | 表 11 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:352 | 表 12 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:373 | 表 13 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:436 | 表 14 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:59 | 表 1 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:639 | 表 15 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:83 | 表 2 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |

## 货币与数学卫生（检查组 C）

（无发现）

## 残留排版缺陷（检查组 D）

（无发现）

## 数学卫生（检查组 E）

（无发现）

## 标题结构（检查组 F）

（无发现）

## 参考文献（检查组 G）

（无发现）

## 数字与产物一致性

读取 `data/processed/` 下的已入库产物，逐项核对正文是否仍然陈述该数值。

| 产物 | 键 | 说明 | 规范值 | 稿件中的写法 | 状态 |
|---|---|---|---|---|---|
| data/processed/calibration_tests.json | `mean_market_brier` | 市场臂平均 Brier 得分 | 0.29587830656618763 | 0.295878 | ✓ 一致 |
| data/processed/calibration_tests.json | `mean_probability_on_realised_bucket` | 市场给实际落档的平均概率 | 0.6619064026824037 | 0.661906 | ✓ 一致 |
| data/processed/calibration_tests.json | `months_scored` | 已评分月份数 | 30.0 | 30 | ✓ 一致 |
| data/processed/calibration_tests.json | `top_bucket_accuracy.hits` | 众数档命中数 | 25.0 | 25 | ✓ 一致 |
| data/processed/carbon_chain_summary.json | `mean_npv_risk_neutral_usd` | 风险中性 NPV 均值（30 个月） | 5784245369064.7 | 5.78*10^12 | ✓ 一致 |
| data/processed/carbon_chain_summary.json | `mean_npv_risk_neutral_usd/mean_npv_no_market_usd` | 市场 / 无市场 NPV 比值 | 1.5067819706864989 | 1.5068 | ✓ 一致 |
| data/processed/carbon_chain_summary.json | `mean_npv_increment_certainty_equivalent_usd/mean_npv_increment_risk_neutral_usd` | 增量现值 CE / 风险中性比值 | 0.9971272565321955 | 0.997 | ✓ 一致 |
| data/processed/carbon_chain_scenarios_summary.json | `mean_npv_market_over_no_market` | 市场 / 无市场 NPV 比值（第二期口径） | 1.5064 | 1.5068 | ✓ 一致 |
| data/processed/carbon_chain_scenarios_summary.json | `scenario_price_summary.expected_pi_usd_per_tco2` | 情景加权影子价格 E[π] | 120.78 | 120.78 | ✓ 一致 |
| data/processed/carbon_chain_scenarios_summary.json | `mean_npv_ratio_scenario_over_phase1` | 第二期 / 第一期现值倍数 | 4.026 | 4.026 | ✓ 一致 |
| data/processed/threshold_summary.json | `structural_ceiling.max_mean_share_physical` | 市场通道结构性份额上限 | 0.00037729464669664987 | 3.7729*10^-4 | ✓ 一致 |
| data/processed/threshold_summary.json | `knob_mispricing_sigma.sigma_star_mean_share` | 市场误价门槛 σ* | 0.384674072265625 | 0.385 | ✓ 一致 |
| data/processed/threshold_summary.json | `knob_pi_dispersion.f_star_mean_share` | 影子价格离散压缩门槛 f* | 0.015046150970458985 | 0.015 | ✓ 一致 |
| data/processed/scenario_price_map.json | `price_vintage.factor` | 价格年份换算因子（A12） | 1.438 | 1.4380 | ✓ 一致 |
| data/processed/precip_family_summary.json | `truth_in_winner_bucket` | 降水族真值落档数（路径 A） | 30.0 | 30 | ✓ 一致 |
| data/processed/precip_family_summary.json | `readings.month_end.coherent` | 降水族月末读法自洽阶梯数（路径 A） | 43.0 | 43 | ✓ 一致 |
| data/processed/precip_family_summary.json | `readings.month_end.mean_market_brier` | 降水族月末读法市场 Brier（路径 A） | 0.067538 | 0.067538 | ✓ 一致 |
| data/processed/precip_family_summary.json | `readings.month_end.mean_climatology_brier` | 降水族月末读法气候学 Brier（路径 A） | 0.764691 | 0.7647 | ✓ 一致 |
| data/processed/earthquake_family_summary.json | `truth_available` | 地震族真值可得阶梯数（路径 C） | 26.0 | 26 | ✓ 一致 |
| data/processed/earthquake_family_summary.json | `readings.window_end.mean_truth_brier` | 地震族窗口终点真值档 Brier（路径 C） | 0.427308 | 0.4273 | ✓ 一致 |
| data/processed/earthquake_family_summary.json | `readings.window_end.mean_climatology_truth_brier` | 地震族窗口终点真值档气候学 Brier（路径 C） | 1.6625 | 1.6625 | ✓ 一致 |
| data/processed/earthquake_family_summary.json | `readings.window_end.mean_market_brier` | 地震族窗口终点市场档 Brier（路径 C） | 0.276675 | 0.2767 | ✓ 一致 |
| data/processed/earthquake_family_summary.json | `readings.window_end.mean_climatology_brier` | 地震族窗口终点市场档气候学 Brier（路径 C） | 1.6875 | 1.6875 | ✓ 一致 |
| data/processed/temp_daily_family_summary.json | `family_readings.aw.day_open.coherent` | 日高温族 11 月窗口自洽事件数（路径 J） | 146.0 | 146 | ✓ 一致 |
| data/processed/temp_daily_family_summary.json | `family_readings.aw.day_open.mean_market_brier` | 日高温族 11 月窗口市场 Brier（路径 J） | 0.5910487525430259 | 0.5910 | ✓ 一致 |
| data/processed/temp_daily_family_summary.json | `family_readings.aw.day_open.mean_climatology_brier` | 日高温族 11 月窗口气候学 Brier（路径 J） | 1.1663752732367267 | 1.1664 | ✓ 一致 |
| data/processed/temp_daily_family_summary.json | `family_readings.aw.day_open.beats_climatology` | 日高温族 11 月窗口胜气候学事件数（路径 J） | 132.0 | 132 | ✓ 一致 |

