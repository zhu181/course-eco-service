"""Phase 5: integrate the carbon-price cross-check into the paper.

Adds section 4.8(3), a limitation, a conclusion point, the data-availability
bullet, two references and the unverified-item notes. No published number
changes: the cross-check is explicitly an upper-bound / consistency role.
"""

from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DRAFT = REPO / "paper" / "draft.md"

SECTION_48_3 = """**（3）公开碳价交叉核查：π 带应读作「覆盖既有观测的上界区间」。** 用免认证、免付费许可的公开接口（ICAP Allowance Price Explorer 公开 API[15]，汇率用 ECB 日均汇率的公开镜像[16]）取各碳市场 2025 年的名义价格（USD/tCO₂），与本文的 π 带 73.08–168.48 比较：

| 碳市场体系 | 口径 | 2025 年均值（USD/tCO₂） | 相对 π 带（73.08–168.48） |
| --- | --- | --- | --- |
| 欧盟 EU ETS | 二级市场价 | 83.83 | 带内（下沿 +10.75） |
| 欧盟 EU ETS | 一级拍卖 | 93.56 | 带内（下沿 +20.48） |
| 英国 ETS | 二级市场价 | 65.26 | 低于下沿 7.82 |
| 英国 ETS | 一级拍卖 | 83.63 | 带内（下沿 +10.55） |
| 瑞士 ETS | 一级拍卖（4 次） | 103.78 | 带内（下沿 +30.70） |
| 德国国家 ETS | 一级拍卖（54 次） | 72.12 | 略低于下沿 0.96 |
| RGGI | 二级市场价 | 24.78 | 远低于下沿 |
| 加州 | 二级市场价 | 29.88 | 远低于下沿 |
| 中国全国 ETS | 二级市场价 | 10.01 | 远低于下沿 |
| 韩国 ETS | 二级市场价 | 6.61 | 远低于下沿 |

观测到的碳价**绝大多数落在 π 带之内或之下**，连最高的一级拍卖价（瑞士 103.78）也远低于带的上沿 168.48。因此本文的 π 带应读作**覆盖既有碳价观测的上界区间**（upper-bound / consistency role），而不是「可实现的碳价水平」。这一交叉核查**不改变** NGFS/ICAP 政策层级的结构化锚定，也不改变任何已发布数字（E[π] = 120.78 USD/tCO₂、比值 4.026）。作为气候侧一致性参照的 NOAA GML 全球 CO₂ 浓度序列（2025 年均值 425.83 ppm）**不换算为价格**，不参与比较。取数与逐体系统计见 `research/carbon-price-crosscheck.md`。

"""

CONCLUSION = """8. **第五期的三项检验都没有改变任何已发布数字**：把情景权重的油价序列换成 WTI 现货或 Brent 现货，E[π] 的跨指数极差只有 0.249%（120.48–120.78），说明价值水平来自政策档位而非切分点；用公开免鉴权接口重新抓取的快照重跑全链条，论文引用的每个数字逐位一致；免许可的公开碳价观测显示，π 带（73.08–168.48 USD/tCO₂）覆盖了既有碳价市场观测、但远高于其中最高的一级拍卖价（103.78），因此它应被读作**上界区间**而非可实现的碳价水平。
"""

LIMITATION = """17. **π 带的角色是上界区间而非可实现水平**：免许可的公开碳价观测（ICAP 公开接口，2025 年均值）显示，多数碳价落在 π 带之内或之下，最高的一级拍卖价（瑞士 ETS 103.78 USD/tCO₂）也远低于带的上沿 168.48；因此第二期的价值区间宽度应被理解为政策档位锚定的上界，而不是任何碳市场的出清价格。
"""

APPENDIX_D = """- **公开碳价交叉核查（第五期）**：ICAP Allowance Price Explorer 的公开接口（`https://allowancepriceexplorer.icapcarbonaction.com/api/systems`，无需登录或密钥）与 ECB 日均汇率的公开镜像，仅用于 §4.8(3) 的一致性比较，不进入任何已发布数字的链路；NOAA GML 全球 CO₂ 浓度序列同样只作气候侧参照，不换算为价格。
"""

UNVERIFIED = """；World Bank 碳定价看板的公开接口与首页在本机返回 403（Cloudflare 质询页），欧委会 EU ETS 拍卖页与 IEA 碳价页返回 404，故未取得该口径的公开聚合序列，已改用 ICAP 公开接口（§4.8(3)）
"""


def main() -> int:
    text = DRAFT.read_text(encoding="utf-8")
    if "### 4.8 第五期" in text and "（3）公开碳价交叉核查" in text:
        print("already applied")
        return 0

    # 1) heading + intro wording
    text = text.replace(
        "### 4.8 第五期：两项稳健性补强（油价指数映射与公开数据刷新）",
        "### 4.8 第五期：三项稳健性补强（油价指数映射、公开数据刷新、公开碳价交叉核查）",
        1,
    )
    text = text.replace(
        "本节各做一次检验，两者都不改动任何已发布数字。",
        "本节做三项检验：油价指数映射（切分点会不会动价值水平）、公开数据刷新（已发布数字是否逐位仍然成立）、"
        "以及免许可公开碳价序列的交叉核查（π 带该被读作什么）。三者都不改动任何已发布数字。",
        1,
    )

    # 2) section 4.8(3) before the section's closing separator
    marker = "\n---\n\n## 5. 讨论\n"
    if marker not in text:
        raise SystemExit("section 5 anchor not found")
    text = text.replace(marker, "\n" + SECTION_48_3 + "---\n\n## 5. 讨论\n", 1)

    # 3) limitation
    anchor_lim = "17. **π 带的角色是上界区间而非可实现水平**"
    if anchor_lim not in text:
        text = text.replace("\n## 6. 结论\n", "\n" + LIMITATION + "\n## 6. 结论\n", 1)

    # 4) conclusion point
    if "第五期的三项检验都没有改变任何已发布数字" not in text:
        text = text.replace("\n## 附录\n", "\n" + CONCLUSION + "\n## 附录\n", 1)

    # 5) appendix D bullet
    if "公开碳价交叉核查（第五期）" not in text:
        text = text.replace(
            "### E. 未核实项清单\n",
            APPENDIX_D + "\n### E. 未核实项清单\n",
            1,
        )

    # 6) unverified item
    if "World Bank 碳定价看板的公开接口与首页在本机返回 403" not in text:
        text = text.replace(
            "§4.7 的门槛在「合约结构不变」的条件下成立，若平台出现更细档位需重算。",
            "§4.7 的门槛在「合约结构不变」的条件下成立，若平台出现更细档位需重算" + UNVERIFIED,
            1,
        )

    # 7) references
    if "15. ICAP. Allowance Price Explorer" not in text:
        text = text.replace(
            "14. U.S. ENERGY INFORMATION ADMINISTRATION. Cushing, OK WTI spot price FOB (dollars per barrel)[EB/OL]. [2026-11-14]. https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=pet&s=rwtc&f=m.",
            "14. U.S. ENERGY INFORMATION ADMINISTRATION. Cushing, OK WTI spot price FOB (dollars per barrel)[EB/OL]. [2026-11-14]. https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=pet&s=rwtc&f=m.\n"
            "15. ICAP. Allowance Price Explorer: 2025 auction and secondary prices by system[EB/OL]. [2026-11-15]. https://allowancepriceexplorer.icapcarbonaction.com/api/systems.\n"
            "16. EUROPEAN CENTRAL BANK. Euro foreign exchange reference rates, 2025 daily averages[DB/OL]. [2026-11-15]. https://api.frankfurter.dev/v1/2025-01-01..2025-12-31?base=USD&symbols=EUR.",
            1,
        )

    DRAFT.write_text(text, encoding="utf-8")
    print("carbon cross-check integrated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
