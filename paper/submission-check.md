# 稿件提交前一致性检查报告

- 稿件：`D:/sources/course-eco-service/paper/draft.md`
- 图：5 个；表：20 个；标题：40 个

## 一、严重度统计

| 严重度 | 数量 |
|---|---|
| ERROR | 0 |
| WARN | 0 |
| INFO | 20 |

## 图编号一致性（检查组 A）

（无发现）

## 表编号一致性（检查组 B）

| 严重度 | 位置 | 问题 | 建议 |
|---|---|---|---|
| INFO | D:/sources/course-eco-service/paper/draft.md:120 | 表 3 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:153 | 表 4 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:189 | 表 5 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:212 | 表 6 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:240 | 表 7 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:255 | 表 8 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:288 | 表 9 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:300 | 表 10 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:310 | 表 11 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:342 | 表 12 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:371 | 表 13 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:383 | 表 14 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:396 | 表 15 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:408 | 表 16 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:424 | 表 17 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:46 | 表 1 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:462 | 表 18 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:476 | 表 19 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:68 | 表 2 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |
| INFO | D:/sources/course-eco-service/paper/draft.md:686 | 表 20 在正文中从未被引用。 | 在正文中引用该表，或删除它。 |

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
| data/processed/calibration_tests.json | `months_scored` | 已评分月份数 | 30.0 | 29.88 | ✓ 一致 |
| data/processed/calibration_tests.json | `top_bucket_accuracy.hits` | 众数档命中数 | 25.0 | 25 | ✓ 一致 |
| data/processed/carbon_chain_summary.json | `mean_npv_risk_neutral_usd` | 风险中性 NPV 均值（30 个月） | 5784245369064.7 | 5.7842*10^12 | ✓ 一致 |
| data/processed/carbon_chain_summary.json | `mean_npv_risk_neutral_usd/mean_npv_no_market_usd` | 市场 / 无市场 NPV 比值 | 1.5067819706864989 | 1.5064 | ✓ 一致 |
| data/processed/carbon_chain_scenarios_summary.json | `mean_npv_market_over_no_market` | 市场 / 无市场 NPV 比值（第二期口径） | 1.5064 | 1.5064 | ✓ 一致 |
| data/processed/carbon_chain_scenarios_summary.json | `scenario_price_summary.expected_pi_usd_per_tco2` | 情景加权影子价格 E[π] | 120.78 | 120.78 | ✓ 一致 |
| data/processed/carbon_chain_scenarios_summary.json | `mean_npv_ratio_scenario_over_phase1` | 第二期 / 第一期现值倍数 | 4.026 | 4.0160 | ✓ 一致 |
| data/processed/threshold_summary.json | `structural_ceiling.max_mean_share_physical` | 市场通道结构性份额上限 | 0.00037729464669664987 | 3.7729*10^-4 | ✓ 一致 |
| data/processed/threshold_summary.json | `knob_mispricing_sigma.sigma_star_mean_share` | 市场误价门槛 σ* | 0.384674072265625 | 0.3855 | ✓ 一致 |
| data/processed/threshold_summary.json | `knob_pi_dispersion.f_star_mean_share` | 影子价格离散压缩门槛 f* | 0.015046150970458985 | 0.01505 | ✓ 一致 |
| data/processed/scenario_price_map.json | `price_vintage.factor` | 价格年份换算因子（A12） | 1.438 | 1.4380 | ✓ 一致 |

