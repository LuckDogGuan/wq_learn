"""Build region/category navigation from the factor audit tables (offline)."""
from __future__ import annotations

import collections
import csv
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2] / "docs/整理与研究/因子研究经验"
DATA = ROOT / "全局覆盖"
CATALOG = ROOT / "数据目录"

MECHANISMS = {
    "analyst": "预期修正、预测期限滚动、向量分歧及意见覆盖变化",
    "fundamental": "同行相对估值、应计质量、现金流与盈利一致性、报告更新时间",
    "model": "分值背后的经济定义、模型更新与尺度、残差及模型间同质性",
    "earnings": "预期与实际偏差、公布时效、事件后反应及跨财季对齐",
    "news": "新信息冲击、新闻数量与情绪分歧、信息衰减、覆盖偏差",
    "sentiment": "方向一致性、事件密度、情绪异常和短期反转/延续",
    "socialmedia": "关注度与方向分离、异常传播速度、向量分歧及覆盖稀疏",
    "institutions": "机构持仓变化、流量与持仓总量之比、机构意见异质性",
    "insiders": "内部人交易方向、首次发生与时间距离、交易量和金额尺度",
    "macro": "宏观数据更新、国家内相对差异、地区共同暴露及状态切换",
    "pv": "价格动量与反转、量价协同、流动性、波动和交易成本",
    "risk": "风险暴露剥离、残差、市场状态、持仓集中度与风险收益权衡",
    "option": "隐含波动率偏斜、期限结构、看涨看跌差及隐含和实现波动差",
    "imbalance": "方向与订单不平衡强度、规模归一、流动性依赖与均值回归",
    "shortinterest": "借券/做空成本、拥挤度、可借额度变动、非线性挤压风险",
    "broker": "经纪报价差异、事件新鲜度及真实字段语义",
    "other": "先从数据集说明识别机制，分别验证数值、覆盖及与现有因子独立性",
}

SMALL_REGION_CASES = {
    "GBR": {"pv", "institutions", "analyst", "imbalance", "earnings", "news", "insiders", "shortinterest"},
    "IND": {"imbalance", "shortinterest", "analyst", "fundamental", "earnings", "news", "pv", "institutions", "risk", "sentiment"},
    "KOR": {"other", "model", "fundamental"},
    "CHN": {"other", "analyst"},
    "HKG": {"other"},
    "DEU": {"fundamental", "model", "analyst", "other"},
    "AMR": {"model"},
}


def read(directory, filename):
    with (directory / filename).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def n(row, key):
    return int(row.get(key) or 0)


def write(path, lines):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def group(rows, *keys):
    result = collections.defaultdict(list)
    for row in rows:
        result[tuple(row[k] for k in keys)].append(row)
    return result


def main():
    dest = ROOT / "地区研究"
    raw = read(DATA, "地区漏斗.csv")
    scores = read(DATA, "地区类别统计.csv")
    operators = read(DATA, "地区类别算子.csv")
    skeletons = read(DATA, "地区类别骨架.csv")
    failures = read(DATA, "地区类别失败项.csv")
    fields = read(DATA, "字段使用.csv")
    union_fields = read(DATA, "全历史字段使用.csv")
    datasets = read(DATA, "数据集覆盖.csv")
    pairs = read(DATA, "类别组合.csv")
    candidates = read(DATA, "候选改善线索.csv")
    catrows = read(CATALOG, "数据集完整目录.csv")
    index = {k: group(v, "region", "category") for k,v in [("scores",scores),("operators",operators), ("skeletons",skeletons), ("failures",failures),("fields",fields),("union_fields",union_fields),("datasets",datasets),("catalog",catrows)]}
    region_index = group(catrows, "region")
    root_lines = ["# 地区 × Category 研究索引", "", "基于广州主台账、隔离库、旧服务器库和 Route 8 回执。历史 Alpha 覆盖以广州数据为准。平台目录在本次收窄前已查取得到，用于当前可见数据集的对照。", "", "- [覆盖统计与机器可读表](../全局覆盖/README.md)", "- [跨地区成败经验和反例](../成败经验与反例库.md)", "- [新骨架及 Idea](../全新骨架与Idea库.md)", "- [待验证实验](../待验证实验清单.md)", "", "| Region | 当前目录 Universe | Category 文件 | 主库已观测 |", "|---|---|---:|---:|"]
    for (region,), rows in sorted(region_index.items()):
        categories = sorted({r["category"] for r in rows})
        universes = sorted({r["universe"] for r in rows})
        region_main = [r for r in scores if r["region"] == region]
        total = sum(n(r,"parsed") for r in region_main)
        root_lines.append(f"| [{region}]({region}/README.md) | {', '.join(universes)} | {len(categories)} | {total:,} |")
        lines = [f"# {region} 地区研究", "", "按当前目录中的 Universe 分开记录。QUICK 与 FULL 有独立统计；状态缺失、历史字段无法映射和跨类别表达式保留在相应证据表。", "", "| Universe | 主库总任务 | 已完成 QUICK | 已完成 FULL | 未观测 | 跳过（黑榜/重复） |", "|---|---:|---:|---:|---:|---:|"]
        for u in universes:
            c=collections.Counter({r['status']:n(r,'raw_rows') for r in raw if r['region']==region and r['universe']==u})
            lines.append(f"| {u} | {sum(c.values()):,} | {c['COMPLETED_QUICK']:,} | {c['COMPLETED_FULL']:,} | {c['RESULTS_UNOBSERVED']:,} | {c['BLACKLIST_SKIPPED']+c['DEDUP_SKIPPED']:,} |")
        lines.extend(["", "## 类别目录", "", "| Category | 当前数据集数 | 主库可解析主类别 Alpha | FULL 有检查且零记录 FAIL | Double-2 |", "|---|---:|---:|---:|---:|"])
        for category in categories:
            key=(region,category)
            hist=index['scores'].get(key,[])
            live=index['catalog'].get(key,[])
            lines.append(f"| [{category}]({category}.md) | {len(live):,} | {sum(n(r,'parsed') for r in hist):,} | {sum(n(r,'full_no_recorded_fail') for r in hist):,} | {sum(n(r,'double2') for r in hist):,} |")
            page=[f"# {region} / {category}", "", f"**研究机制**　{MECHANISMS.get(category, '根据数据字段经济含义建立对照假设')}。", "", "## 当前覆盖", "", "当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。", "", "| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
            for u in sorted({r['universe'] for r in live}):
                ld=[r for r in live if r['universe']==u]; ds=[r for r in index['datasets'].get(key,[]) if r['universe']==u and r['live_dataset_visible']=='True']; du=[r for r in ds if n(r,'historical_unique_alpha')>0]; uf={r['field'] for r in index['union_fields'].get(key,[]) if r['universe']==u}; hh=[r for r in hist if r['universe']==u];tot=lambda col:sum(n(r,col) for r in hh)
                page.append(f"| {u} | {len(ld)} | {len(du)} | {len(ld)-len(du)} | {sum(n(r,'fieldCount') for r in ld):,} | {len(uf)} | {tot('quick')} / {tot('full')} | {tot('sh08')} / {tot('sh125')} | {tot('double2')} |")
            page.extend(["", "## 已观测证据", "", "按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。", "", "| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |", "|---|---|---:|---:|"])
            used=sorted([r for r in index['datasets'].get(key,[]) if n(r,'historical_unique_alpha')],key=lambda r:(-n(r,'main_observed'), -n(r,'historical_unique_alpha')))[:8]
            page.extend(f"| {r['universe']} | `{r['dataset']}` | {n(r,'main_observed'):,} | {n(r,'historical_unique_alpha'):,} |" for r in used)
            if not used:
                page.append("| — | 当前可映射历史集未见观测 | 0 | 0 |")
            frows=sorted(index['fields'].get(key,[]),key=lambda r:(-n(r,'sh125'),-n(r,'observed')))[:5]
            if frows:
                page.extend(["", "| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |", "|---|---|---|---:|---:|"])
                page.extend(f"| {r['universe']} | `{r['field']}` | {r['field_type'] or '待核'} | {n(r,'observed')} | {n(r,'sh125')} |" for r in frows)
            ops=collections.Counter();fchecks=collections.Counter();sk=collections.Counter()
            for r in index['operators'].get(key,[]):ops[r['operator']]+=n(r,'main_observed')
            for r in index['failures'].get(key,[]):fchecks[r['failure']]+=n(r,'full_fail_count')
            for r in index['skeletons'].get(key,[]):sk[r['skeleton']]+=n(r,'main_observed')
            page.extend(["", f"- 常用算子（主类别关联频次）　{'、'.join(f'`{k}` {v:,}' for k,v in ops.most_common(6)) or '未记录'}。", f"- FULL 失败项　{'、'.join(f'`{k}` {v:,}' for k,v in fchecks.most_common(5)) or '未记录'}。", f"- 骨架数　{len(sk):,}。最高频结构 {'`'+sk.most_common(1)[0][0]+'`' if sk else '无可解析记录'}。", ""])
            applicable=[]
            for r in candidates:
                if r['region']!=region or category not in r.get('pyramid_categories','').split('+') or r.get('category_state')!='PYRAMID_EVIDENCE':continue
                if len(applicable)>=3:break
                applicable.append(r)
            if applicable:
                page.extend(["## 历史改善线索", "", "以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。", "", "| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |", "|---|---|---|---:|---|"])
                for r in applicable:
                    margin=float(r['margin'] or 0)*10000
                    page.append(f"| `{r['alpha_id']}` | {r['universe']} | {r['sharpe']} / {r['fitness']} | {margin:.2f} bp | {r['recorded_failures'].replace('|','、') or '零记录 FAIL'} |")
            gaps=[]
            current_hits={(r['universe'],r['dataset']) for r in index['datasets'].get(key,[]) if n(r,'historical_unique_alpha')>0}
            for u in sorted({r['universe'] for r in live}):
                ranked=sorted((r for r in live if r['universe']==u and (u,r['id']) not in current_hits),key=lambda r:(-(float(r['coverage'] or 0)*float(r['dateCoverage'] or 0)),int(r['alphaCount'] or 0)))[:2]
                gaps.extend(ranked)
            page.extend(["", "## 待验证方向", "", f"- 围绕{MECHANISMS.get(category, '数据经济定义')}选取可解释基线；独立对照数据质量、顺序和设置。", "- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。", "- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。", "", "| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |", "|---|---|---:|---|"])
            page.extend(f"| {r['universe']} | `{r['id']}` | {r['fieldCount']} | {r['coverage']} / {r['dateCoverage']} |" for r in gaps)
            page.extend(["", "## 详细证据", "", "- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)", "- [字段历史使用](../../全局覆盖/全历史字段使用.csv)", "- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)", "- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)"])
            if region in SMALL_REGION_CASES and category in SMALL_REGION_CASES[region]:
                page.append("- [该地区及低覆盖类别的 Guangzhou Alpha 实证与探索缺口](../../对话审计/小区与低覆盖类别复盘.md)")
            write(dest/region/(category+'.md'),page)
        unknown=sum(n(r,'parsed') for r in region_main if r['category']=='UNKNOWN')
        multi=collections.Counter()
        for r in pairs:
            if r['region']==region and '+' in r['categories']:
                multi[(r['categories'],r['mapping_state'])]+=n(r,'main_observed')
        lines.extend(["", "## 跨类别及未映射", "", f"主类别无法确定的已观测表达式 {unknown:,} 条。以下为表达式级类别证据，平台 Pyramid 和字段元数据推断口径分别记录。", "", "| Category 组合 | 证据 | 观测数 |", "|---|---|---:|"])
        lines.extend(f"| {c} | {s} | {v:,} |" for (c,s),v in multi.most_common(15))
        lines.extend(["", "完整组合见[类别组合表](../../全局覆盖/类别组合.csv)。三类及以上只供复盘或降维重写。"])
        if region in SMALL_REGION_CASES:
            lines.extend(["", "该区真实个案、正反方向和门槛变化的进一步证据见[小区与低覆盖类别复盘](../../对话审计/小区与低覆盖类别复盘.md)。"])
        write(dest/region/'README.md',lines)
    write(dest/'README.md',root_lines)


if __name__ == "__main__":
    main()
