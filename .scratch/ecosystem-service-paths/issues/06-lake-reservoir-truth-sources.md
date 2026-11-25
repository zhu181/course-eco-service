# 湖库水位族：结算源可达性排查（路径 D 的唯一阻塞）

Type: research
Status: open

## Question

湖库水位阶梯在概念上是与生态系统服务最直接的一族（水量就是服务流量本身：供给服务的供水与灌溉、支持服务的生态基流），但六个结算源实测都不可机器复核。请逐个排查是否还有可用路径：

1. **Lake Powell 最低水位阶梯**（档位如 "Above 3,510 ft"、"3,500–3,510 ft"，成交 64,243 / 45,743，结算源 `data.usbr.gov/catalog/2362/item/508`）：实测该域名连接被关闭。可尝试的替代：USBR 的数据 API（`https://data.usbr.gov/api/` 下的 item 端点）、`waterdata.usgs.gov` 的站点替代、EnergyStream / USBR 站点页的 CSV、或 R 包的 `rNWMP` 类数据通道。需确认每档的**观测口径**（库水位测量点、水位基准面）。
2. **Great Salt Lake 2026 最低水位**（档 "4,189.3 or 4,189.4 ft"，成交 21,486，结算源 `waterservices.usgs.gov/nwis/dv/?sites=10010000&parameterCd=626`）：实测该参数组合返回 400。需确认正确的站点 ID 与参数（湖面高程 vs 湖水位是不同参数，且 USGS 对湖泊站点常需特定的 `siteType=lk` / `parameterCd`）。
3. **莱茵河 Pegelonline**（`pegelonline.wsv.de/gast/stammdaten?pegelnr=25700100`，成交 84,445 / 76,532）：实测为自签证书，校验失败。绕过证书校验是否可以接受（需记录为方法学限制）？还是有 ELW/DEW 的官方镜像？
4. **多瑙河**（`danubehis.org/results/HU442027_HYDRO`）：实测 200 但是 JS 前端。需要找出它背后的 XHR/JSON 端点。
5. 每个源都要回答同一个问题：**该源的发布节奏与修订规则是什么**（首个发布值是否即定稿）？这决定它能否像 USDM 一样被当成「每周首次发布」口径。

## Notes

* 本族共 10 个事件 / 51 腿 / 874,651 USD，是四个可测族里成交额第三高的；若真值可达，值得投入。
* 同类阻塞已有先例：中国登陆阶梯结算源 `tcdata.typhoon.org.cn` 实测 HTTP 468，见 `.scratch/disaster-contract-startpoint/issues/02-china-landfall-resolution-source.md`。处理方式一致：**先解决真值可达性，再谈价格**；未解决前该族不得进入评分链路。
* 相关可参照的成功案例：USDM 的 JSON 端点（`ReturnTabularDMAreaPercent_state`）与 agindrought 的 `ReturnCropData2020`，都是靠「带 `X-Requested-With: XMLHttpRequest` 头 + FIPS/精确字符串参数」才拿到 JSON——排查时先试这个模式，再放弃。

## Answer

（待填）
