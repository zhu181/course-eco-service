# 湖库水位族：结算源可达性排查（路径 D 的唯一阻塞）

Type: research
Status: resolved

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

**结论：四族两类。Great Salt Lake 与莱茵河可以机器复核（后者只有 30 天保留窗），多瑙河与 Lake Powell 仍然不可复核。** 本族因此从「整族阻塞」降级为「口径样板」，不进入评分链路。

### 1. Great Salt Lake 2026 最低水位 —— 可达且可重建 ✅

- 先前 400 的原因找到了：`parameterCd=626` 是**截断码**，USGS 对它直接报错；契约结算源自己给出的 URL 用的是 **`parameterCd=62614`**（= 湖面高程，基准面 NGVD 1929，单位 ft）。用 `sites=10010000&parameterCd=62614&startDT=2026-01-01&endDT=2026-12-31&format=rdb` 直接 200。
- 解析要点：RDB 前 30 行是注释与格式说明（`agency_cd / site_no / datetime / value / qualifier` 表头在第 30 行，`5s 15s 20d 14n 10s` 是类型行），**数据行的第 4 列才是数值，第 5 列是限定符（`A`）**——先前把第 5 列当数值会导致一行都解析不出来。
- 2026 年共 **328 个发布日**，最低值 **4189.4 ft（2026-10-10）**，落在市场最看好的档「4,189.3 or 4,189.4 ft」（Yes 0.9805）。事件到 2027-01-02 才结束，因此这是「迄今最低」的**暂定真值**。腿价和 **1.0185**（自洽）。
- 发布节奏：日更（每日一行）；USGS 标注 provisional，会事后修订——与 ADR-0001「以结算落档为真值、当前目录只作交叉核对」同构。

### 2. 莱茵河 Pegelonline —— 可达但只有 30 天保留 ⚠️

- 不用 `pegelonline.wsv.de/gast/stammdaten`（HTML 汇总页），而用 REST API：`https://pegelonline.wsv.de/webservices/rest-api/v2/stations/25700100/W/measurements.json`（15 分钟一个读数，JSON，时间戳自带柏林时区偏移；`?start=`、`?end=` 可用；`/W.json` 给单位 cm 与 15 分钟采样间隔；`/stations/25700100.json` 给站名 KAUB/RHEIN）。
- **保留期约 30 天**：给 `start=2026-01-01&end=2026-06-01` 返回空数组；给更早的 `start` 也只回最近 30 天。`/W/measurements/mean.json` 404。
- 首次读到 **≥ 77 cm** 的穿越发生在 **2026-11-17T23:00（柏林）**。因此：
  - 2026-10-30 创建、11-18 结算的第三组事件：**5 腿全部一致**（保留窗覆盖了整段判定区间）；
  - 2026-08-11 创建、8-29 结算的第二组事件：5 腿**完全不可核**（判定区间整体早于保留窗）；
  - 2026-09-06 创建、11-01 结算的第一组事件：3 腿不可核 + 2 腿部分可核。
- 证书：站点为自签证书，`http://` 与关闭校验均可取数 → 结果里必须标 `tls_unverified`，并把「保留期有限」写进方法学限制。
- 可用性分级：`reachable=True`，但 `reconstructable` 仅对保留窗内的事件为真。

### 3. 多瑙河 danubehis —— 仍不可达 ❌

- 页面 762KB 是 JS 外壳；对 14 个 script grep `url:` / `/api/` / `.json` 未发现请求路径；`/api/results/...`、`/api/v1/stations/...`、`/api/v1/hydro/...` 猜测全部 404；ICPDR 页 403；DanubeWatch（自签证书）`/`、`/api/`、`/hydro/level/HU442027/` 全 404。**结论：我方环境无法机器复核该族**（不是「源不存在」）。

### 4. Lake Powell —— 仍不可达 ❌

- `data.usbr.gov` 与 `www.usbr.gov` 全路径被 F5 ASM 拦截（188 字节「Request Rejected」页；加 Referer / 浏览器头重试无效）。
- 契约自己写明备用源 `https://lakepowell.water-data.com/`：实测是 JS 应用（`/` 返回 0 字节、`/index.html` 300、`/data/` 403）。
- USGS 替代源也不存在：科罗拉多河各站（09280000 / 09295000 / 09380000 / 09263500 / 09285500 / 09280500 / 09285000 / 09289500 / 09429000）均无 62614 湖泊高程序列，只有流量 00060。

### 5. 由此得到的方法学结论（可进论文）

1. **真值可达性必须拆成两个性质**：`reachability`（今天能不能取到）与 `reconstructability`（结算当时可见的真值今天能不能重建）。莱茵两者都满足，但只对最近 30 天；GSL 两者都满足；多瑙与鲍威尔两者都不满足。
2. **有限保留的源不是不可用，而是必须降级**：判定要分 `consistent` / `consistent_but_partial` / `unverifiable`，不能笼统写「不可复核」。
3. **契约文本本身是最精确的说明书**：站点 ID、参数码、基准面、阈值、时区、是否需持续、截止时刻、首次发布是否定稿——四族里水位族的口径写得最清楚，是「规则 → 可执行真值查询」的最佳样板。
4. **价格自洽顺带得到**：GSL 1.0185、Powell 1.0035，两个水位事件腿价和都自洽（与干旱族 3/36 自洽形成对照）。

### 6. 剩下的口子

Lake Powell 与多瑙河若要启用，需要找到绕开 F5 ASM 的 USBR 点数据服务（如 EnergyStream 或单站 CSV），以及 ICPDR 的官方数据门户；这与「中国登陆阶梯结算源 HTTP 468」是同类阻塞，处理方式相同：**先解决真值可达性，再谈价格**。

**复现**：`python research/raw/water_level_truth_replay.py`（脚本 `water_level_probe.py` / `water_level_truth_probe.py` / `water_level_contracts.py` 为前置普查与抓取）。
