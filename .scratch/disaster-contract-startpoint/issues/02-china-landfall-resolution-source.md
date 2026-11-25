# 中国登陆阶梯的结算源不可达（HTTP 468）绕行

Type: research
Status: open

## Question

`How many tropical cyclones will make landfall in China during 2026?`（6 档：Fewer than 5 / 5 / 6 / 7 / 8 / Greater than 8；成交 250,760 USD；未平；`negRisk=True`；结算源 `https://tcdata.typhoon.org.cn/en/dlrdqx.html`）的官方结算源在 40000 与 7890 两个代理下均返回 **HTTP 468**（WAF）。需要：

1. 找出可自动重放的等价真值路径（CMA `data.cma.cn` 实测 200；是否存在镜像站或 CMA 台风业务产品页）。
2. 确定「登陆个数」的口径（CMA 登陆定义 vs 台风中心登陆定义），并记录与市场的**口径差**，像 HURDAT2 vs NHC 季节计数那样写进参考文件的 `caveat`。
3. 判断：在真值不可自动重建之前，该家族是否允许进入评分链路（当前判定：不允许）。

## Notes

* 这是把灾害合约当作研究起点时**最需要先解决**的一项：中国口径的官方结算源不可达，等于该家族的结算核对不可复现。
* 仓库内已有先例：HURDAT2 逐风暴计数比 NHC 季节总结高 1–2 个（2020: 31 vs 30，2022: 16 vs 14，2018: 16 vs 15），结算核对用 NHC 数字、气候学基准才用 HURDAT2。

## Answer

（待填）
