# 术语补齐：计数阶梯、强度阶梯、登陆集合、避免损失影子价格

Type: task
Status: open

## Question

`GLOSSARY.md` 缺少灾害合约侧必需的定义，且缺一处核算框架的区分说明。请起草并合入：

1. **计数阶梯 (count ladder)**：以计数型物理量为对象的互斥穷尽契约族（如大西洋命名风暴数、地震周计数）；与 **Bracket ladder** 的区别是档位为离散计数，需要「下界可为 0」的完备性检查。
2. **强度阶梯 (intensity ladder)**：以连续物理量为对象、档位按强度区间划分的 neg-risk 契约族（如年度最高震级）；与 **Bracket ladder** 结构同构，但物理量是事件强度而非气候状态。
3. **登陆集合 / 边际概率集合 (landing set)**：一组彼此独立、各自为二元事件的同场合约（如逐州「Will a hurricane make landfall in …?」）；**不是划分**，各腿边际概率之和编码的是期望登陆个数，不能用边界插值求分布。
4. **避免损失影子价格 (avoided-loss shadow price)**：生态系统服务作为防护基础设施时，其价值以「有/无该服务两种情景下损失的差额」计量，属 **Shadow price** 的一种；**与服务现值分属不同核算框架**，两者不可直接相加或并列成一个 NPV。

## Notes

* 依 `docs/agents/domain.md`：术语若不在 GLOSSARY 里，就是语言缺口，应补而不是绕开用词。
* 第 4 条同时是一条**冲突提示**：现有 **Ecosystem service value** 定义（生物物理流量 × 价格/影子价格的核算量）与避免损失口径不是一回事，正文若并列使用必须显式区分。

## Answer

（待填）
