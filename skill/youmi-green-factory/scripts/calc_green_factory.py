# -*- coding: utf-8 -*-
"""
悠米一下·绿色工厂申报技能｜14项评价指标计算与预评分  v1.1
用法：python calc_green_factory.py 数据/data.json 数据/计算结果.md（不带参数时运行内置示例）
  data.json 字段见 references/A3_数据格式说明.md 或本文件末尾 SAMPLE_JSON
依据：GB/T 36132—2025 附录B计算口径、附录C示例指标与示例分值；折标系数参考GB/T 2589；
      电网排放因子为生态环境部2026年1月发布的2023年全国电力平均因子0.5306 kgCO2/kWh。
说明：只用Python标准库；预评分仅供参考，以主管部门审核和管理平台赋分为准。
"""
import json
import math


# 折标系数：吨标准煤 / 单位
COEF_TCE = {
    "electricity_kwh": 0.1229e-3,   # 电力当量值 0.1229 kgce/kWh
    "natural_gas_m3": 1.2143e-3,    # 天然气 1.2143 kgce/m3（有实测热值按实测）
    "lng_t": 1.7572,
    "coal_t": 0.7143,
    "diesel_t": 1.4571,
    "gasoline_t": 1.4714,
    "lpg_t": 1.7143,
    "heat_gj": 0.03412,             # 热力（含蒸汽）按GJ
}
# 二氧化碳缺省因子：吨CO2 / 单位（预评分估算用）
EF_TCO2 = {
    "electricity_kwh": 0.5306e-3,
    "natural_gas_m3": 2.162e-3,
    "lng_t": 2.86,
    "coal_t": 1.90,
    "diesel_t": 3.096,
    "gasoline_t": 2.925,
    "lpg_t": 3.101,
    "heat_gj": 0.11,
}
ENERGY_CN = {"electricity_kwh": "电力(kWh)", "natural_gas_m3": "天然气(m³)", "lng_t": "液化天然气(t)",
             "coal_t": "原煤(t)", "diesel_t": "柴油(t)", "gasoline_t": "汽油(t)", "lpg_t": "液化石油气(t)",
             "heat_gj": "外购热力(GJ)"}

# 国标附录C示例：序号, key, 一级指标, 二级指标, 方向(pos/neg/qual), 示例分值
INDICATORS = [
    (1, "energy_intensity", "能源低碳化", "能源消耗强度", "neg", 8),
    (2, "carbon_intensity", "能源低碳化", "碳排放强度", "neg", 8),
    (3, "renewable_rate", "能源低碳化", "可再生能源利用率", "pos", 8),
    (4, "ecm_functions", "能源低碳化", "能碳管理系统平台功能符合数量", "pos", 6),
    (5, "material_intensity", "资源高效化", "原材料消耗强度", "neg", 8),
    (6, "water_intensity", "资源高效化", "取水强度", "neg", 8),
    (7, "water_reuse_rate", "资源高效化", "工业用水重复利用率", "pos", 8),
    (8, "sw_util_rate", "资源高效化", "一般工业固体废物综合利用率", "pos", 6),
    (9, "process_advanced", "生产洁净化", "生产工艺和设备先进性", "qual", 6),
    (10, "retrofit_share", "生产洁净化", "绿色低碳改造升级项目投资额占比", "pos", 4),
    (11, "pollutant_intensity", "生产洁净化", "主要污染物产生或排放强度", "neg", 6),
    (12, "green_design", "产品绿色化", "绿色设计", "qual", 8),
    (13, "carbon_footprint", "产品绿色化", "产品碳足迹", "qual", 8),
    (14, "land_output", "用地集约化", "土地产出率", "pos", 8),
]
QUAL_MAP = {"full": 1.0, "partial": 0.5, "none": 0.0, "满分": 1.0, "满足": 1.0, "完全": 1.0, "已开展": 1.0,
            "部分": 0.5, "一半": 0.5, "初步": 0.5, "自算": 0.5, "无": 0.0, "没有": 0.0, "未开展": 0.0}


def num(x):
    """把各种写法的数字转成float；空值返回None。"""
    if x is None or isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).strip().replace(",", "").replace("，", "").replace(" ", "")
    if s in ("", "-", "—", "无", "null", "None", "待补充"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def div(a, b):
    if a is None or b is None or b == 0:
        return None
    return a / b


def pct(x):
    return None if x is None else x * 100.0


def fmt(v, kind="num"):
    if v is None:
        return "—"
    if kind == "pct":
        return "%.2f%%" % v
    a = abs(v)
    if a == 0:
        return "0"
    if a >= 100:
        return "%.2f" % v
    if a >= 1:
        return "%.3f" % v
    d = 3 - int(math.floor(math.log10(a)))
    return ("%." + str(d) + "f") % v


def calc_year(y, coef, ef):
    e = y.get("energy") or {}
    r = y.get("renewable")
    res = {"warnings": []}
    parts = {}
    for k, c in coef.items():
        q = num(e.get(k))
        if q is not None:
            parts[k] = q * c
    other_tce = num(e.get("other_tce"))
    tce = (sum(parts.values()) + (other_tce or 0.0)) if (parts or other_tce) else None
    elec = num(e.get("electricity_kwh"))
    pv = gt = gec = 0.0
    if isinstance(r, dict):
        pv = num(r.get("pv_self_kwh")) or 0.0
        gt = num(r.get("green_trade_kwh")) or 0.0
        gec = num(r.get("gec_kwh")) or 0.0
    ren_kwh = pv + gt + gec
    ren_tce = ren_kwh * coef["electricity_kwh"] if isinstance(r, dict) else None
    if elec is not None and ren_kwh > elec:
        res["warnings"].append("可再生电量大于总用电量，请核对（总用电量应包含光伏自发自用电量）")
    co2, has = 0.0, False
    for k, f in ef.items():
        q = num(e.get(k))
        if q is None:
            continue
        has = True
        co2 += (max(q - pv, 0.0) if k == "electricity_kwh" else q) * f
    other_co2 = num(e.get("other_tco2"))
    if other_co2:
        co2 += other_co2
        has = True
    co2 = co2 if has else None
    co2_ded = None
    if co2 is not None and elec is not None:
        co2_ded = co2 - min(gt + gec, max(elec - pv, 0.0)) * ef["electricity_kwh"]
    q = num(y.get("output_qty"))
    g = num(y.get("output_value_wan"))
    mat = num(y.get("material_qty"))
    wi, wr = num(y.get("water_intake_m3")), num(y.get("water_reuse_m3"))
    sg, su, ss = num(y.get("sw_generated_t")), num(y.get("sw_utilized_t")), num(y.get("sw_stock_utilized_t"))
    wwg, wwd = num(y.get("ww_generated_t")), num(y.get("ww_discharged_t"))
    pol = {}
    for name, v in (y.get("pollutants") or {}).items():
        v = num(v)
        if v is not None:
            pol[name] = {"t": v, "kg_per_product": div(v * 1000.0, q), "kg_per_wan": div(v * 1000.0, g)}
    res.update({
        "output_qty": q, "output_value_wan": g, "tce": tce, "tce_parts": parts,
        "elec_tce": parts.get("electricity_kwh"), "ren_kwh": ren_kwh, "ren_tce": ren_tce,
        "co2": co2, "co2_green_deducted": co2_ded,
        "energy_per_product": div(tce, q), "energy_per_value": div(tce, g),
        "co2_per_product": div(co2, q), "co2_per_value": div(co2, g),
        "renewable_rate": pct(div(ren_tce, tce)) if ren_tce is not None else None,
        "material_per_product": div(mat, q), "material_per_value": div(mat, g),
        "water_per_product": div(wi, q), "water_per_value": div(wi, g),
        "water_reuse_rate": pct(div(wr, wi + wr)) if (wi is not None and wr is not None) else None,
        "sw_util_rate": pct(div(su, sg + (ss or 0.0))) if (su is not None and sg is not None) else None,
        "ww_gen_per_product": div(wwg, q), "ww_dis_per_product": div(wwd, q), "ww_dis_per_value": div(wwd, g),
        "pollutants": pol, "retrofit_invest_wan": num(y.get("retrofit_invest_wan")),
    })
    if q is None:
        res["warnings"].append("缺合格产品产量，按产品计算的强度指标无法计算")
    if g is None:
        res["warnings"].append("缺工业总产值，按产值计算的指标无法计算")
    if res["water_reuse_rate"] is not None and res["water_reuse_rate"] > 98:
        res["warnings"].append("工业用水重复利用率超过98%，请核对循环水量的统计口径")
    if res["sw_util_rate"] is not None and res["sw_util_rate"] > 100:
        res["warnings"].append("固废综合利用率超过100%，请核对利用量是否含外购或往年贮存")
    return res


def score(v, lead, base, w, direction):
    if v is None or lead is None or base is None:
        return None
    if direction == "pos":
        if v >= lead:
            return float(w)
        if v < base:
            return 0.0
        return float(w) if lead == base else w * (v - base) / (lead - base)
    if v <= lead:
        return float(w)
    if v > base:
        return 0.0
    return float(w) if lead == base else w * (base - v) / (base - lead)


def compute(data):
    coef = dict(COEF_TCE)
    coef.update({k: float(v) for k, v in (data.get("coef_override") or {}).items()})
    ef = dict(EF_TCO2)
    ef.update({k: float(v) for k, v in (data.get("ef_override") or {}).items()})
    years = data.get("years") or {}
    ys = sorted(str(k) for k in years.keys())
    per = {yy: calc_year(years.get(yy) or years.get(int(yy)) or {}, coef, ef) for yy in ys}
    ey = str(data.get("eval_year") or (ys[-1] if ys else ""))
    ev = per.get(ey, {})
    unit = data.get("product_unit") or "产品单位"
    munit = data.get("material_unit") or (years.get(ey, {}) or {}).get("material_unit") or "原材料单位"
    bm = data.get("benchmarks") or {}
    weights = {k: w for (_, k, _, _, _, w) in INDICATORS}
    weights.update({k: float(v) for k, v in (data.get("weights") or {}).items()})
    qual = data.get("qualitative") or {}
    land = data.get("land") or {}
    warnings = []
    for yy in ys:
        for w in per[yy]["warnings"]:
            warnings.append("%s年：%s" % (yy, w))

    # 近三年改造投资占比
    inv_years = [yy for yy in ys if per[yy]["retrofit_invest_wan"] is not None]
    inv = sum(per[yy]["retrofit_invest_wan"] for yy in inv_years) if inv_years else None
    val = sum(per[yy]["output_value_wan"] for yy in inv_years if per[yy]["output_value_wan"] is not None) if inv_years else None
    retrofit_share = pct(div(inv, val))
    if data.get("retrofit_invest_3y_wan") is not None and data.get("output_value_3y_wan") is not None:
        retrofit_share = pct(div(num(data["retrofit_invest_3y_wan"]), num(data["output_value_3y_wan"])))
    # 用地
    A = num(land.get("land_area_m2"))
    B = num(land.get("building_area_m2"))
    B8 = num(land.get("building_area_over8m_m2")) or 0.0
    fp = [num(land.get(k)) for k in ("building_footprint_m2", "structure_footprint_m2", "yard_area_m2")]
    land_value = div(ev.get("output_value_wan"), A)
    land_cap = div(num(land.get("capacity_qty")), A)
    far = div(B + B8, A) if B is not None else None
    bcoef = pct(div(sum(x for x in fp if x is not None), A)) if any(x is not None for x in fp) else None
    if A is None:
        warnings.append("缺总用地面积，土地产出率、容积率无法计算")

    def pick(key, prod_key, val_key, default_basis="product"):
        basis = (bm.get(key) or {}).get("basis") or default_basis
        if basis == "value" or ev.get(prod_key) is None:
            return ev.get(val_key), "value"
        return ev.get(prod_key), "product"

    rows = []
    for no, key, cat, name, direction, _w in INDICATORS:
        w = weights.get(key, _w)
        b = bm.get(key) or {}
        lead, base = num(b.get("lead")), num(b.get("base"))
        v, u, note = None, "", ""
        if key == "energy_intensity":
            v, bs = pick(key, "energy_per_product", "energy_per_value")
            u = "tce/%s" % unit if bs == "product" else "tce/万元"
        elif key == "carbon_intensity":
            v, bs = pick(key, "co2_per_product", "co2_per_value")
            u = "tCO2/%s" % unit if bs == "product" else "tCO2/万元"
            note = "按缺省因子估算；光伏自用电不计排放，绿电绿证未扣减"
        elif key == "renewable_rate":
            v, u = ev.get("renewable_rate"), "%"
            if v is None:
                note = "未提供可再生能源数据"
        elif key == "ecm_functions":
            v, u = num(data.get("ecm_functions")), "项"
            if lead is None and base is None:
                lead, base, note = 8.0, 0.0, "对标值采用国标示例（8项满分、0项基准）"
        elif key == "material_intensity":
            v, bs = pick(key, "material_per_product", "material_per_value")
            u = "%s/%s" % (munit, unit) if bs == "product" else "%s/万元" % munit
        elif key == "water_intensity":
            v, bs = pick(key, "water_per_product", "water_per_value")
            u = "m³/%s" % unit if bs == "product" else "m³/万元"
        elif key == "water_reuse_rate":
            v, u = ev.get("water_reuse_rate"), "%"
        elif key == "sw_util_rate":
            v, u = ev.get("sw_util_rate"), "%"
        elif key == "retrofit_share":
            v, u = retrofit_share, "%"
            note = "近%d年合计投资÷同期总产值" % len(inv_years) if inv_years else "未提供改造投资"
        elif key == "pollutant_intensity":
            p = b.get("pollutant")
            bs = b.get("basis") or "product"
            if p in ("wastewater", "废水"):
                v = ev.get("ww_dis_per_product") if bs == "product" else ev.get("ww_dis_per_value")
                u = "t废水/%s" % unit if bs == "product" else "t废水/万元"
            elif p and p in ev.get("pollutants", {}):
                d = ev["pollutants"][p]
                v = d["kg_per_product"] if bs == "product" else d["kg_per_wan"]
                u = "kg%s/%s" % (p, unit) if bs == "product" else "kg%s/万元" % p
            else:
                ps = ev.get("pollutants", {})
                note = "；".join("%s %s kg/%s" % (k, fmt(d["kg_per_product"]), unit) for k, d in ps.items()) or "未提供污染物数据"
                u = "见说明"
        elif key == "land_output":
            bs = b.get("basis") or "value"
            if bs == "capacity" and land_cap is not None:
                v, u = land_cap, "%s/m²" % unit
            else:
                v, u = land_value, "万元/m²"
                if land_value is not None:
                    note = "折合亩均产值 %s 万元/亩" % fmt(land_value * 666.67)
        if direction == "qual":
            s_raw = qual.get(key)
            frac = QUAL_MAP.get(str(s_raw).strip().lower()) if s_raw is not None else None
            if frac is None and s_raw is not None:
                frac = QUAL_MAP.get(str(s_raw).strip())
            sc = None if frac is None else w * frac
            v_disp = {1.0: "满足", 0.5: "部分满足", 0.0: "未开展"}.get(frac, "待补充")
            note = note or "定性指标，按本工具内部参考规则评分"
            rows.append({"no": no, "key": key, "cat": cat, "name": name, "value": v_disp, "unit": "—",
                         "lead": "—", "base": "—", "weight": w, "score": sc, "note": note})
            continue
        if lead is not None and base is not None:
            if (direction == "pos" and lead < base) or (direction == "neg" and lead > base):
                warnings.append("%s的引领值和基准值方向可能填反了，请核对" % name)
        sc = score(v, lead, base, w, direction)
        if sc is None and v is not None and (lead is None or base is None):
            note = (note + "；" if note else "") + "待对标"
        rows.append({"no": no, "key": key, "cat": cat, "name": name, "value": v, "unit": u,
                     "lead": lead, "base": base, "weight": w, "score": sc, "note": note})

    avail = sum(r["weight"] for r in rows if r["score"] is not None)
    total = sum(r["score"] for r in rows if r["score"] is not None)
    cats = {}
    for r in rows:
        c = cats.setdefault(r["cat"], {"weight": 0.0, "avail": 0.0, "score": 0.0})
        c["weight"] += r["weight"]
        if r["score"] is not None:
            c["avail"] += r["weight"]
            c["score"] += r["score"]
    trend = {}
    if len(ys) >= 2:
        first = per[ys[0]]
        for k in ("energy_per_product", "co2_per_product", "water_per_product", "material_per_product"):
            a, b2 = first.get(k), ev.get(k)
            trend[k] = pct(div(b2 - a, a)) if (a is not None and b2 is not None) else None
        for i in range(1, len(ys)):
            a, b2 = per[ys[i - 1]].get("energy_per_product"), per[ys[i]].get("energy_per_product")
            ch = div(b2 - a, a) if (a is not None and b2 is not None) else None
            if ch is not None and abs(ch) > 0.3:
                warnings.append("%s年单位产品综合能耗比上年变化超过30%%，请核对数据或说明原因" % ys[i])
    return {
        "eval_year": ey, "years": ys, "per_year": per, "indicators": rows,
        "total_score": total, "available_weight": avail,
        "normalized_score": (total / avail * 100.0) if avail >= 50 else None,
        "categories": cats, "trend_pct": trend,
        "land_aux": {"floor_area_ratio": far, "building_coef_pct": bcoef,
                     "value_per_mu": land_value * 666.67 if land_value is not None else None},
        "warnings": warnings, "factors": {"coef_tce": coef, "ef_tco2": ef},
        "disclaimer": "预评分仅供参考，以主管部门审核和管理平台赋分为准；碳排放为缺省因子估算。",
    }


def to_markdown(res):
    L = []
    ys, per = res["years"], res["per_year"]
    L.append("### 一、能源与碳排放汇总")
    L.append("| 年份 | 综合能耗(tce) | 其中电力(tce) | 可再生能源(tce) | 二氧化碳(tCO2) | 扣减绿电绿证后(tCO2) |")
    L.append("|---|---|---|---|---|---|")
    for yy in ys:
        p = per[yy]
        L.append("| %s | %s | %s | %s | %s | %s |" % (yy, fmt(p["tce"]), fmt(p["elec_tce"]), fmt(p["ren_tce"]),
                                                    fmt(p["co2"]), fmt(p["co2_green_deducted"])))
    L.append("")
    L.append("### 二、14项评价指标（评价年：%s）" % res["eval_year"])
    L.append("| 序号 | 一级指标 | 二级指标 | 实际值 | 单位 | 引领值 | 基准值 | 分值 | 预评分 | 说明 |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for r in res["indicators"]:
        isp = r["unit"] == "%"
        kind = "pct" if isp else "num"
        if r["unit"] == "项" and isinstance(r["value"], float):
            val = "%g" % r["value"]
        else:
            val = r["value"] if isinstance(r["value"], str) else fmt(r["value"], kind)
        lead = r["lead"] if isinstance(r["lead"], str) else (("%g" % r["lead"]) if r["unit"] == "项" and r["lead"] is not None else fmt(r["lead"], kind))
        base = r["base"] if isinstance(r["base"], str) else (("%g" % r["base"]) if r["unit"] == "项" and r["base"] is not None else fmt(r["base"], kind))
        sc = "—" if r["score"] is None else "%.2f" % r["score"]
        L.append("| %d | %s | %s | %s | %s | %s | %s | %g | %s | %s |" % (
            r["no"], r["cat"], r["name"], val, r["unit"], lead, base, r["weight"], sc, r["note"] or ""))
    ns = res["normalized_score"]
    L.append("")
    if res["available_weight"] < 50:
        L.append("**合计**：可评分指标分值 %g / 100，预评分 %.2f；可评分分值不足50，暂不折算总分，请先补充本行业的引领值和基准值。" % (
            res["available_weight"], res["total_score"]))
    else:
        L.append("**合计**：可评分指标分值 %g / 100，预评分 %.2f；按可评分部分折算百分制 %s。" % (
            res["available_weight"], res["total_score"], "—" if ns is None else "%.2f" % ns))
    L.append("")
    L.append("| 一级指标 | 示例权重 | 可评分分值 | 预评分 | 得分率 |")
    L.append("|---|---|---|---|---|")
    for c, d in res["categories"].items():
        rate = "—" if not d["avail"] else "%.1f%%" % (d["score"] / d["avail"] * 100)
        L.append("| %s | %g | %g | %.2f | %s |" % (c, d["weight"], d["avail"], d["score"], rate))
    if len(ys) >= 2:
        L.append("")
        L.append("### 三、近年变化")
        L.append("| 指标 | " + " | ".join(ys) + " | 变化（首年→评价年） |")
        L.append("|---|" + "---|" * len(ys) + "---|")
        names = [("energy_per_product", "单位产品综合能耗"), ("co2_per_product", "单位产品二氧化碳排放"),
                 ("water_per_product", "单位产品取水量"), ("material_per_product", "单位产品原材料消耗"),
                 ("water_reuse_rate", "工业用水重复利用率(%)"), ("sw_util_rate", "固废综合利用率(%)"),
                 ("renewable_rate", "可再生能源利用率(%)")]
        for k, n in names:
            ch = res["trend_pct"].get(k)
            L.append("| %s | %s | %s |" % (n, " | ".join(fmt(per[yy].get(k)) for yy in ys),
                                         "—" if ch is None else "%+.2f%%" % ch))
    la = res["land_aux"]
    L.append("")
    L.append("### 四、用地辅助指标")
    L.append("容积率 %s；建筑系数 %s；亩均产值 %s 万元/亩。" % (
        fmt(la["floor_area_ratio"]), fmt(la["building_coef_pct"], "pct") if la["building_coef_pct"] is not None else "—",
        fmt(la["value_per_mu"])))
    if res["warnings"]:
        L.append("")
        L.append("### 五、需要核实的问题")
        for w in res["warnings"]:
            L.append("- " + w)
    L.append("")
    L.append("说明：" + res["disclaimer"])
    return "\n".join(L)


def run(raw):
    """raw：data.json 的文字内容；返回 Markdown 结果（出错时返回可读的错误说明）。"""
    try:
        data = json.loads(raw) if isinstance(raw, str) else (raw or {})
        return to_markdown(compute(data))
    except Exception as ex:
        return "计算失败：%s。请检查data.json格式（见A3_数据格式说明）。" % ex


SAMPLE_JSON = """{
 "eval_year": 2025, "product_unit": "吨", "material_unit": "吨钢材",
 "years": {
  "2023": {"output_qty": 10500, "output_value_wan": 30500,
           "energy": {"electricity_kwh": 8200000, "natural_gas_m3": 650000, "diesel_t": 22},
           "renewable": {"pv_self_kwh": 0, "green_trade_kwh": 0, "gec_kwh": 0},
           "water_intake_m3": 52000, "water_reuse_m3": 380000, "material_qty": 11800,
           "sw_generated_t": 760, "sw_utilized_t": 700, "sw_stock_utilized_t": 0,
           "ww_generated_t": 32000, "ww_discharged_t": 27000,
           "pollutants": {"COD": 1.8, "氨氮": 0.12, "颗粒物": 0.9, "VOCs": 0.65}, "retrofit_invest_wan": 300},
  "2024": {"output_qty": 11200, "output_value_wan": 33200,
           "energy": {"electricity_kwh": 8350000, "natural_gas_m3": 620000, "diesel_t": 21},
           "renewable": {"pv_self_kwh": 600000, "green_trade_kwh": 0, "gec_kwh": 0},
           "water_intake_m3": 51000, "water_reuse_m3": 395000, "material_qty": 12400,
           "sw_generated_t": 780, "sw_utilized_t": 735, "sw_stock_utilized_t": 0,
           "ww_generated_t": 31000, "ww_discharged_t": 26000,
           "pollutants": {"COD": 1.6, "氨氮": 0.11, "颗粒物": 0.85, "VOCs": 0.55}, "retrofit_invest_wan": 650},
  "2025": {"output_qty": 12000, "output_value_wan": 36000,
           "energy": {"electricity_kwh": 8500000, "natural_gas_m3": 600000, "diesel_t": 20},
           "renewable": {"pv_self_kwh": 900000, "green_trade_kwh": 0, "gec_kwh": 0},
           "water_intake_m3": 50000, "water_reuse_m3": 400000, "material_qty": 13000,
           "sw_generated_t": 800, "sw_utilized_t": 760, "sw_stock_utilized_t": 0,
           "ww_generated_t": 30000, "ww_discharged_t": 25000,
           "pollutants": {"COD": 1.5, "氨氮": 0.10, "颗粒物": 0.80, "VOCs": 0.50}, "retrofit_invest_wan": 250}
 },
 "ecm_functions": 6,
 "land": {"land_area_m2": 50000, "building_area_m2": 45000, "building_area_over8m_m2": 10000,
          "building_footprint_m2": 25000, "structure_footprint_m2": 2000, "yard_area_m2": 1000},
 "qualitative": {"process_advanced": "partial", "green_design": "none", "carbon_footprint": "partial"},
 "benchmarks": {
  "energy_intensity": {"lead": 0.12, "base": 0.18, "basis": "product"},
  "renewable_rate": {"lead": 15, "base": 3},
  "water_intensity": {"lead": 3.5, "base": 5.0, "basis": "product"},
  "water_reuse_rate": {"lead": 95, "base": 85},
  "sw_util_rate": {"lead": 98, "base": 90},
  "land_output": {"lead": 0.8, "base": 0.5, "basis": "value"}
 },
 "_说明": "以上为虚构演示数据；benchmarks中的对标值也是虚构的，实际请用行业评价要求中的引领值和基准值。"
}"""

if __name__ == "__main__":  # 用法：python3 calc_green_factory.py [数据.json] [输出.md]；不带参数时运行内置示例
    import sys
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    raw = open(sys.argv[1], encoding="utf-8-sig").read() if len(sys.argv) > 1 else SAMPLE_JSON
    md = run(raw)
    if len(sys.argv) > 2:
        with open(sys.argv[2], "w", encoding="utf-8") as f:
            f.write(md)
        print("计算完成，结果已写入：" + sys.argv[2])
    else:
        print(md)
