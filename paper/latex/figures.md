# Figure sidecar for the LaTeX export.
#
# Format:  label | image path (relative to the repo root) | caption | anchor
# The anchor is the text of the paragraph after which the figure float is
# inserted.  Figures whose anchor never matches are appended in a trailing
# "附图" section.
#
# The generator prefers .pdf, then .svg, then .png renditions; graphicx can
# only embed .pdf/.png, so .svg is skipped for LaTeX.

图 1 | figures/fig1_ladder_structure | 阶梯结构：左—各结算月的阶梯上下界；中—2026 年 10 月阶梯各腿价格演化；右—结算前的 overround（腿价之和减 1）。 | after:图 1 左
图 2 | figures/fig2_calibration | 校准：左—市场给实际落档的隐含概率（30 个月均值 0.662）；右—四个臂的多类 Brier 分数（越低越好）。 | after:30 个已结算月
图 3 | figures/fig3_power | 功效：左—按日历月聚合的落档平均隐含概率；右—达到给定检验功效所需的月份数（可用样本仅 30 个月）。 | after:独立单位是「月」
图 4 | figures/fig4_value | 价值：左—逐月的服务流现值（市场隐含情景 vs 无市场信息）；右—风险中性现值对隐含温度异常位移的散点。 | after:口径说明
图 5 | figures/fig5_variance | 单因子方差分解：影子价格 99.2%、β（传递函数）0.9%、市场信念约 0。 | after:价值区间的不确定性几乎全部来自外部
