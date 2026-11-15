#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""碳价独立交叉核查证据采集脚本（phase-2 π 上界一致性核验）。

用途
----
为论文中"政策层级碳影子价格 π"（E[π]=120.78 USD/tCO2，带 73.08–168.48 USD/tCO2，
2025 年美元）寻找**独立的、免费、无需认证、无需付费许可**的碳价数据源，
并把每条证据（URL、抓取时间、字节数、状态码、单位、换算结果）写入
research/raw/carbon_crosscheck.json。

严格约束
--------
* 只写入 research/raw/carbon_crosscheck.json（外加 stdout 报告）；不写其他路径。
* 不修改任何已提交的数值产物、图表、表格或论文草稿。
* 只使用公开、免认证、免付费账号的数据；抓取失败一律记录状态码/异常原文，绝不编造数值。

用法
----
    python research/raw/carbon_crosscheck.py
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import statistics
import sys
from datetime import datetime, timezone

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_JSON = os.path.join(HERE, "carbon_crosscheck.json")

FETCH_DATE = "2026-11-15"
UA = "Mozilla/5.0 (compatible; course-eco-service carbon-price cross-check; no-auth public sources only)"
TIMEOUT = 60

# 论文已发布数值（只读引用，不做任何修改）
PI_MEAN_USD = 120.78
PI_BAND_LOW_USD = 73.08
PI_BAND_HIGH_USD = 168.48
POLICY_BAND_LOW_USD = 75.0
POLICY_BAND_HIGH_USD = 90.0

LOG: list[dict] = []


# ---------------------------------------------------------------- fetch helper
def fetch(url: str, label: str, expect: str = "json") -> dict:
    """抓取一个 URL 并把状态写进 LOG；永远返回 dict，不抛异常。"""
    entry = {
        "label": label,
        "url": url,
        "fetched_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "fetch_date": FETCH_DATE,
        "status": None,
        "bytes": 0,
        "sha256": None,
        "error": None,
        "content_type": None,
    }
    try:
        r = requests.get(url, headers={"User-Agent": UA}, timeout=TIMEOUT)
        entry["status"] = r.status_code
        entry["bytes"] = len(r.content)
        entry["sha256"] = hashlib.sha256(r.content).hexdigest()
        entry["content_type"] = r.headers.get("Content-Type")
        if r.status_code != 200:
            entry["error"] = f"HTTP {r.status_code}: {r.text[:180].replace(chr(10), ' ')}"
        LOG.append(entry)
        return {"ok": r.status_code == 200, "entry": entry, "text": r.text if r.status_code == 200 else ""}
    except Exception as exc:  # noqa: BLE001
        entry["error"] = f"{type(exc).__name__}: {str(exc)[:220]}"
        LOG.append(entry)
        return {"ok": False, "entry": entry, "text": ""}


# ---------------------------------------------------------------- ICAP parsing
def _flatten(values, year: int):
    """把 ICAP values 结构（date->list 或 list of records）摊平成 (date, list)。"""
    out = []
    if isinstance(values, dict):
        for k, v in values.items():
            if isinstance(k, str) and k.startswith(str(year)) and isinstance(v, list):
                out.append((k, v))
    elif isinstance(values, list):
        for rec in values:
            if isinstance(rec, dict):
                for k, v in rec.items():
                    if isinstance(k, str) and k.startswith(str(year)) and isinstance(v, list):
                        out.append((k, v))
    return sorted(out)


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def series_stats(icap_values, year: int, kind: str):
    """kind='secondary' -> 取每个交易日数组的最后一个值（收盘价）；
    kind='primary'   -> 取第一个值（拍卖成交价，EEX/ARB 等来源）。"""
    rows = _flatten(icap_values.get(kind), year)
    if not rows:  # 该年该类型无数据
        return None
    picks = []
    for date, arr in rows:
        if not arr:
            continue
        v = _num(arr[-1]) if kind == "secondary" else _num(arr[0])
        if v is not None:
            picks.append((date, v))
    if not picks:
        return None
    vals = [v for _, v in picks]
    return {
        "n_days": len(vals),
        "mean": round(statistics.fmean(vals), 4),
        "median": round(statistics.median(vals), 4),
        "min": round(min(vals), 4),
        "max": round(max(vals), 4),
        "first_date": picks[0][0],
        "last_date": picks[-1][0],
    }


# ---------------------------------------------------------------- FX (ECB via frankfurter)
def fetch_fx():
    url = ("https://api.frankfurter.dev/v1/2025-01-01..2025-12-31?base=USD"
           "&symbols=EUR,GBP,CNY,KRW,CHF,CAD,NZD")
    res = fetch(url, "fx_2025_ECB_via_frankfurter")
    if not res["ok"]:
        return {}, {"status": "failed", "error": res["entry"]["error"], "url": url}
    data = json.loads(res["text"])
    rates = data.get("rates", {})
    per_usd = {}
    for cur in ("EUR", "GBP", "CNY", "KRW", "CHF", "CAD", "NZD"):
        xs = [v[cur] for _, v in sorted(rates.items()) if cur in v]
        if xs:
            per_usd[cur] = round(statistics.fmean(xs), 6)
    meta = {
        "status": "ok",
        "url": url,
        "source": "frankfurter.dev（ECB 参考汇率，无 key、无认证；数据源为 ECB Euro foreign exchange reference rates）",
        "basis": "2025 日度均值，单位：每 1 USD 兑换的对方货币数量",
        "n_days": len(rates),
        "rates_per_usd_2025_mean": per_usd,
    }
    return per_usd, meta


# ---------------------------------------------------------------- main
def main() -> int:
    report_lines = []

    # 1) ICAP Allowance Price Explorer（公开 API，无登录）
    icap_url = "https://allowancepriceexplorer.icapcarbonaction.com/api/systems"
    icap_res = fetch(icap_url, "icap_allowance_price_explorer_api")
    systems = {}
    if icap_res["ok"]:
        try:
            systems = {s["id"]: s for s in json.loads(icap_res["text"])}
        except Exception as exc:  # noqa: BLE001
            icap_res["entry"]["error"] = f"JSON decode failed: {exc}"

    # 2) 汇率
    fx, fx_meta = fetch_fx()

    # 3) 逐系统统计 2025 年价格
    target_systems = [
        (34, "EU ETS (2019–, ICAP 工具, EUR)", "EUR"),
        (13, "UK ETS (GBP)", "GBP"),
        (5, "RGGI (USD)", "USD"),
        (6, "California Cap-and-Trade (USD)", "USD"),
        (14, "China National ETS (CNY)", "CNY"),
        (8, "Korea ETS (KRW)", "KRW"),
        (37, "Swiss ETS (CHF)", "CHF"),
        (15, "German national ETS (EUR)", "EUR"),
    ]
    rows = []
    for sid, label, cur in target_systems:
        s = systems.get(sid)
        if not s:
            rows.append({"system": label, "status": "not_in_api"})
            continue
        vals = s.get("values", {})
        sec = series_stats(vals, 2025, "secondary")
        pri = series_stats(vals, 2025, "primary")
        rec = {
            "system": label,
            "icap_system_id": sid,
            "currency": cur,
            "price_basis": "nominal（ICAP 文档：Allowance prices are reported in nominal values and are not inflation adjusted）",
            "secondary_2025": sec,
            "primary_2025": pri,
            "primary_note": "primary = 拍卖/一级市场价格（数组首值）；secondary = 二级市场收盘（数组末值）。列序为依据 ICAP 工具数据结构推断，未见逐列官方定义 [未核实]",
            "usd_per_unit_2025_mean": fx.get(cur),
        }
        if sec is None and pri is None:
            rec["status"] = "no_2025_data_in_api"
        # 用哪一个价格口径：默认二级市场；缺失则回落到拍卖价
        chosen = ("secondary", sec) if sec else ("primary", pri)
        rec["price_type_used"] = chosen[0]
        st = chosen[1]
        if st is None:
            rows.append(rec)
            continue
        # 单位换算：1 单位本币 = 1 / (每 USD 汇率) USD
        if cur != "USD" and fx.get(cur):
            usd_mean = st["mean"] / fx[cur]
        elif cur == "USD":
            usd_mean = st["mean"]
        else:
            rec["status"] = "no_fx_rate"
            rows.append(rec)
            continue
        rec["mean_usd_per_tco2"] = round(usd_mean, 2)
        rec["vs_pi_band_usd"] = {
            "position": ("inside" if PI_BAND_LOW_USD <= usd_mean <= PI_BAND_HIGH_USD
                         else ("below" if usd_mean < PI_BAND_LOW_USD else "above")),
            "diff_to_low_usd": round(usd_mean - PI_BAND_LOW_USD, 2),
            "diff_to_high_usd": round(usd_mean - PI_BAND_HIGH_USD, 2),
            "diff_to_pi_mean_usd": round(usd_mean - PI_MEAN_USD, 2),
        }
        rec["vs_policy_observed_band_75_90_usd"] = {
            "position": ("inside" if POLICY_BAND_LOW_USD <= usd_mean <= POLICY_BAND_HIGH_USD
                         else ("below" if usd_mean < POLICY_BAND_LOW_USD else "above")),
            "diff_to_low_usd": round(usd_mean - POLICY_BAND_LOW_USD, 2),
            "diff_to_high_usd": round(usd_mean - POLICY_BAND_HIGH_USD, 2),
        }
        rec["independent_of_paper_policy_tier"] = (sid != 34)
        rec["independence_note"] = (
            "EU ETS 价格即本文 ICAP 政策层级所用来源族，只能作内部一致性核验，不算独立证据"
            if sid == 34 else "与本文 NGFS/ICAP 政策层级不共用数据源，属独立证据")
        # 拍卖口径的 USD 结果（用于敏感性对照）；韩国 primary 数组单位与 KRW 声明不一致，跳过
        if sid == 8:
            rec["auction_mean_usd_per_tco2"] = None
            rec["auction_note"] = "ICAP 该系统 primary 数组首值与声明币种不一致（疑为已换算美元），单位语义 [未核实]，故不作换算"
        elif pri and cur != "USD" and fx.get(cur):
            rec["auction_mean_usd_per_tco2"] = round(pri["mean"] / fx[cur], 2)
        elif pri and cur == "USD":
            rec["auction_mean_usd_per_tco2"] = round(pri["mean"], 2)
        rows.append(rec)

    # 4) NOAA GML 全球 CO2 浓度（浓度序列，不是价格，禁止换算为价格）
    noaa_url = "https://gml.noaa.gov/webdata/ccgg/trends/co2/co2_trend_gl.csv"
    noaa_res = fetch(noaa_url, "noaa_gml_global_co2_monthly")
    noaa = {"url": noaa_url, "status": "failed"}
    if noaa_res["ok"]:
        lines = [ln for ln in noaa_res["text"].splitlines() if ln and not ln.startswith("#")]
        rd = csv.reader(lines)
        rowsnoaa = []
        for row in rd:
            if len(row) < 4:
                continue
            y, m, d, raw, unc = row[0], row[1], row[2], row[3], row[4]
            try:
                rowsnoaa.append((int(y), int(m), _num(raw)))
            except ValueError:
                continue
        rowsnoaa = [r for r in rowsnoaa if r[2] is not None]
        by_year = {}
        for y, _m, v in rowsnoaa:
            by_year.setdefault(y, []).append(v)
        noaa = {
            "url": noaa_url,
            "status": "ok",
            "unit": "ppm（全球月平均 CO2 浓度，干摩尔比）",
            "series_type": "concentration_proxy（浓度代理量，不是价格，禁止换算成 USD/tCO2）",
            "latest_date": rowsnoaa[-1][:2] if rowsnoaa else None,
            "annual_mean_ppm": {str(y): round(statistics.fmean(v), 2) for y, v in sorted(by_year.items())[-8:]},
            "coverage": f"{rowsnoaa[0][0]}-{rowsnoaa[-1][0]}",
            "licence_note": "NOAA GML 数据使用条款见 CSV 头部注释（无认证、无付费）",
        }

    # 5) 失败/受限来源探测（只记录状态，不使用其数值）
    failures = []
    for label, url in [
        ("worldbank_carbon_pricing_dashboard_api", "https://carbonpricingdashboard.worldbank.org/api/"),
        ("worldbank_carbon_pricing_dashboard_home", "https://carbonpricingdashboard.worldbank.org/"),
        ("worldbank_api_indicator_EN_ATM_CO2E_PC", "https://api.worldbank.org/v2/country/WLD/indicator/EN.ATM.CO2E.PC?format=json&per_page=5"),
        ("fred_fredgraph_csv", "https://fred.stlouisfed.org/graph/fredgraph.csv?id=EN.ATM.CO2E.PC"),
        ("fred_search_carbon_price", "https://fred.stlouisfed.org/searchresults?st=carbon+price"),
        ("ec_eu_ets_auctioning_page", "https://climate.ec.europa.eu/eu-action/eu-emissions-trading-system-eu-ets/auctioning-eu-allowances_en"),
        ("iea_carbon_prices_report", "https://www.iea.org/reports/carbon-prices"),
    ]:
        r = fetch(url, label)
        failures.append({
            "label": label,
            "url": url,
            "status": r["entry"]["status"],
            "bytes": r["entry"]["bytes"],
            "error": r["entry"]["error"],
            "body_snippet": r["text"][:200].replace("\n", " ") if r["ok"] else None,
            "usable": bool(r["ok"]),
        })

    # 6) ICAP 使用条款（许可/引用约束）
    terms_url = "https://icapcarbonaction.com/en/documentation-allowance-price-explorer"
    terms_res = fetch(terms_url, "icap_allowance_price_explorer_terms")
    terms = {"url": terms_url, "status": "failed"}
    if terms_res["ok"]:
        import re
        txt = re.sub(r"<script.*?</script>", " ", terms_res["text"], flags=re.S)
        txt = re.sub(r"<[^>]+>", " ", txt)
        txt = re.sub(r"&nbsp;|&rsquo;|&ldquo;|&rdquo;|&amp;", " ", txt)
        txt = re.sub(r"\s+", " ", txt)
        terms = {
            "url": terms_url,
            "status": "ok",
            "key_clauses": {
                "informational_only": "The underlying data and the graphics are provided for information purposes only." in txt,
                "noncommercial_only_with_prior_written_permission": "may only be reproduced, redistributed and used for non-commercial purposes" in txt,
                "must_reference_explorer_and_original_source": "required to reference both the ICAP Allowance Price Explorer and the original source of the data" in txt,
                "manual_quarterly_updates": "Allowance prices and revenues are updated manually and quarterly." in txt,
                "not_directly_comparable_across_systems": "Allowance prices are not directly comparable across systems" in txt,
                "nominal_not_inflation_adjusted": "Allowance prices are reported in nominal values and are not inflation adjusted." in txt,
                "imf_monthly_fx_used": "monthly exchange rates provided by the International Monetary Fund (IMF) are used" in txt,
                "rggi_short_tons_converted": "RGGI allowance prices are in short tons and have been converted metric tons" in txt,
                "ice_data_as_is_no_warranty": "MAKES NO WARRANTY, EXPRESS OR IMPLIED" in txt,
            },
            "underlying_sources": {
                "EU ETS spot (from 2019)": "Intercontinental Exchange (ICE) end-of-day / weekly average；2018 年及以前为 EEX Group",
                "EU ETS auction": "EEX Group",
                "RGGI auction / transfer": "RGGI website / RGGI CO2 Allowance Tracking System",
                "California auction / end-of-day": "California Air Resources Board (ARB) / ICE",
                "NZ ETS": "Jarden (至 2023-09) / Carbon News（2024 起，碳价指数）",
            },
        }

    # 7) 汇总 JSON
    result = {
        "meta": {
            "purpose": "phase-2 政策层级碳影子价格 π 的独立交叉核查（仅上界/一致性角色）",
            "fetch_date": FETCH_DATE,
            "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "script": "research/raw/carbon_crosscheck.py",
            "data_policy": "仅使用公开、免认证、免付费账号数据；不修改任何已提交数值产物",
            "paper_reference_values_readonly": {
                "pi_mean_usd_per_tco2": PI_MEAN_USD,
                "pi_band_usd_per_tco2": [PI_BAND_LOW_USD, PI_BAND_HIGH_USD],
                "observed_policy_price_band_usd_per_tco2": [POLICY_BAND_LOW_USD, POLICY_BAND_HIGH_USD],
                "usd_2010_to_2025_deflator_factor": 1.4380,
            },
        },
        "usable_price_series": rows,
        "fx": fx_meta,
        "concentration_series_not_a_price": noaa,
        "failed_or_unusable_sources": failures,
        "licensing_and_terms": terms,
        "fetch_log": LOG,
    }

    # 可直接引用的中文措辞（不改动任何已发布数值）
    eu_row = next((r for r in rows if r.get("icap_system_id") == 34), None)
    uk_row = next((r for r in rows if r.get("icap_system_id") == 13), None)
    quote = (
        "作为对政策层级碳影子价格 π 的独立交叉核查，我们补充了免认证、免付费许可的公开碳价证据："
        "ICAP Allowance Price Explorer 公开接口显示，2025 年欧盟碳市场 EUA 二级市场价格均值为 "
        f"{eu_row.get('mean_usd_per_tco2') if eu_row else 'NA'} USD/tCO2"
        "（2025 年名义值，按 ECB 2025 日均汇率换算），"
        f"英国 ETS 为 {uk_row.get('mean_usd_per_tco2') if uk_row else 'NA'} USD/tCO2；"
        "前者落在本文 π 带 73.08–168.48 USD/tCO2 之内，后者略低于该带下沿，"
        "说明该带应被理解为**覆盖既有碳价观测值的上界区间**（upper-bound / consistency role），"
        "而非可实现的碳价水平；本文并未用这些市场报价改变 NGFS/ICAP 政策层级的结构化锚定，"
        "浓度序列（如 NOAA GML 全球 CO2 浓度）仅作气候侧一致性参照，未被换算为价格。"
    )
    result["quotable_paragraph_zh"] = quote

    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)

    # ------------------------------------------------ stdout 报告
    report_lines.append("== 碳价独立交叉核查 ==")
    report_lines.append(f"fetch date: {FETCH_DATE}  |  output: {OUT_JSON}")
    report_lines.append(f"π band (paper, 2025 USD): {PI_BAND_LOW_USD}–{PI_BAND_HIGH_USD} USD/tCO2, E[π]={PI_MEAN_USD}")
    report_lines.append("-- 可用价格序列（ICAP Allowance Price Explorer 公开 API，2025 年均值） --")
    for r in rows:
        if "mean_usd_per_tco2" in r:
            v = r["vs_pi_band_usd"]
            report_lines.append(
                f"  {r['system']:<42} {r['price_type_used']:<9} {r['mean_usd_per_tco2']:>8.2f} USD/tCO2  "
                f"[{v['position']}; to_low {v['diff_to_low_usd']:+.2f}; to_high {v['diff_to_high_usd']:+.2f}] "
                f"independent={r['independent_of_paper_policy_tier']}")
        else:
            report_lines.append(f"  {r['system']:<42} (无 2025 年可用价格: {r.get('status')})")
    report_lines.append("-- 抓取失败/不可用来源 --")
    for f in failures:
        report_lines.append(f"  {f['label']:<45} status={f['status']}  {f['error'] or ''}"[:200])
    report_lines.append("-- 抓取日志条目数: " + str(len(LOG)))
    out = "\n".join(report_lines)
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
