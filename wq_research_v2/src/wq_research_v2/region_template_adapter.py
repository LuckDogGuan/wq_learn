"""Region-adapted physical template filtering & injection for WorldQuant BRAIN D1.

Adapts Stage 1-2 templates to each region's physical market microstructure:
- GLB (TOPDIV3000/TOP3000): 3,000 stocks across 40+ countries -> reject country*industry/subindustry cell explosion
  and heavy nesting; prioritize lightweight country/sector/industry normalization.
- USA (TOP3000): deep single-country 3,000-stock universe -> reject redundant `country` grouping; prioritize
  fine-grained `subindustry`/`industry` & rank/scale/winsorize transforms.
- EUR (TOP1200/TOP2500): multi-country Europe (~15 countries) -> reject sparse country*subindustry; prioritize
  country*industry (`ci`), country, and industry winners.
- GBR (TOP700): compact single-country UK market -> reject `country` grouping & raw un-winsorized subindustry z-score;
  prioritize `industry`/`sector` with outlier control.
- IND (TOP500): compact single-country emerging market with fat tails -> reject `country` grouping & raw subindustry
  z-score; prioritize `sector`/`industry` with winsorize/tail & smoothing.
- ASI (MINVOL1M): multi-country Asia -> forbid `hump(` & sparse country*subindustry; prioritize `country` and
  `group_cartesian_product(country, sector)`.
"""
from __future__ import annotations

import re
from typing import Any

REGION_PHYSICAL_PROFILES: dict[str, dict[str, Any]] = {
    "GLB": {
        "multi_country": True,
        "max_parens": 4,
        "forbidden_substrings": (
            "group_cartesian_product(country, subindustry)",
            "group_cartesian_product(country, industry)",
        ),
        "rationale": "Global 3,000-stock multi-country pool: avoid country*industry/subindustry cell explosion & deep nesting; use lightweight country/sector/industry.",
    },
    "USA": {
        "multi_country": False,
        "max_parens": 6,
        "forbidden_substrings": ("country",),
        "rationale": "Single-country 3,000-stock deep market: country grouping is constant overhead; subindustry/industry granularity dominates.",
    },
    "EUR": {
        "multi_country": True,
        "max_parens": 6,
        "forbidden_substrings": ("group_cartesian_product(country, subindustry)",),
        "rationale": "Multi-country Europe (~15 countries, 1,200 stocks): country*industry shines while country*subindustry is too sparse.",
    },
    "GBR": {
        "multi_country": False,
        "max_parens": 6,
        "forbidden_substrings": ("country",),
        "forbid_raw_subindustry_zscore": True,
        "rationale": "Single-country 700-stock UK market: country is constant and subindustry buckets are narrow; prefer industry/sector + winsorize/rank.",
    },
    "IND": {
        "multi_country": False,
        "max_parens": 6,
        "forbidden_substrings": ("country",),
        "forbid_raw_subindustry_zscore": True,
        "rationale": "Single-country 500-stock emerging market with fat tails: avoid country & narrow raw subindustry z-score; prefer sector/industry + winsorize/tail.",
    },
    "ASI": {
        "multi_country": True,
        "max_parens": 6,
        "forbidden_substrings": (
            "hump(",
            "group_cartesian_product(country, subindustry)",
        ),
        "rationale": "Multi-country Asia (JP/KR/TW/HK/AU/SG): country/FX regimes dominate; forbid hump() on MINVOL1M and sparse country*subindustry.",
    },
}

REGION_ADAPTED_TEMPLATES: dict[str, list[dict[str, Any]]] = {
    "GLB": [
        {"id": "REG-GLB-01", "side": "REGION_ADAPTED", "regions": ["GLB"], "fmt": "group_rank(ts_zscore({x}, 66), sector)", "rationale": "GLB轻量行业大类66日zscore，消除跨国重算力爆炸"},
        {"id": "REG-GLB-02", "side": "REGION_ADAPTED", "regions": ["GLB"], "fmt": "group_rank(ts_av_diff({x}, 66), sector)", "rationale": "GLB轻量行业大类66日均值偏离，捕捉中期截面漂移"},
        {"id": "REG-GLB-03", "side": "REGION_ADAPTED", "regions": ["GLB"], "fmt": "group_zscore(ts_decay_linear({x}, 10), sector)", "rationale": "GLB 10日线性衰减行业大类标准化，低换手低负载"},
        {"id": "REG-GLB-04", "side": "REGION_ADAPTED", "regions": ["GLB"], "fmt": "group_neutralize(ts_zscore({x}, 66), sector)", "rationale": "GLB剥离全球行业大类暴露，保留个股特质信号"},
        {"id": "REG-GLB-05", "side": "REGION_ADAPTED", "regions": ["GLB"], "fmt": "group_neutralize(ts_zscore({x}, 66), country)", "rationale": "GLB剥离40+国别宏观与汇率偏移，纯同国比较"},
        {"id": "REG-GLB-06", "side": "REGION_ADAPTED", "regions": ["GLB"], "fmt": "group_rank(ts_zscore({x}, 66), country)", "rationale": "GLB国别内66日相对排序，无稀疏网格负载"},
    ],
    "USA": [
        {"id": "REG-USA-01", "side": "REGION_ADAPTED", "regions": ["USA"], "fmt": "group_scale(ts_rank({x}, 126), subindustry)", "rationale": "USA深度3000股细分行业半年分位缩放，延续gscale冠军基因"},
        {"id": "REG-USA-02", "side": "REGION_ADAPTED", "regions": ["USA"], "fmt": "group_neutralize(ts_rank({x}, 66), industry)", "rationale": "USA单国行业中性化中期排序，无冗余country开销"},
        {"id": "REG-USA-03", "side": "REGION_ADAPTED", "regions": ["USA"], "fmt": "winsorize(group_zscore(ts_rank({x}, 126), industry), std=3)", "rationale": "USA行业半年分位截尾标准化，抑极值保动量"},
        {"id": "REG-USA-04", "side": "REGION_ADAPTED", "regions": ["USA"], "fmt": "tail(group_rank(ts_delta({x}, 22), subindustry), lower=0.20, upper=0.80, newval=0.5)", "rationale": "USA细分行业月度变化去尾，钝化高流动股过度反转"},
    ],
    "EUR": [
        {"id": "REG-EUR-05", "side": "REGION_ADAPTED", "regions": ["EUR"], "fmt": "group_zscore(ts_decay_linear({x}, 10), country)", "rationale": "2026-12-14减法替换REG-EUR-01(0/218)：去双平滑与ci稀疏噪声，保留纯国别10日衰减标准化"},
        {"id": "REG-EUR-02", "side": "REGION_ADAPTED", "regions": ["EUR"], "fmt": "group_neutralize(ts_rank({x}, 66), group_cartesian_product(country, industry))", "rationale": "EUR国别×行业剥离中期分位漂移"},
        {"id": "REG-EUR-06", "side": "REGION_ADAPTED", "regions": ["EUR"], "fmt": "group_zscore(ts_rank({x}, 126), group_cartesian_product(country, industry))", "rationale": "2026-12-15经A/B实测修正：保留126日ts_rank与ci组内zscore幅值优势，仅剥离冗余winsorize(std=3)"},
        {"id": "REG-EUR-04", "side": "REGION_ADAPTED", "regions": ["EUR"], "fmt": "signed_power(group_zscore(ts_zscore({x}, 66), group_cartesian_product(country, industry)), 0.5)", "rationale": "修复原group_scale非负[0,1]导致signed_power(0.5)退化为单侧sqrt的语义失配"},
    ],
    "GBR": [
        {"id": "REG-GBR-01", "side": "REGION_ADAPTED", "regions": ["GBR"], "fmt": "winsorize(group_zscore(ts_rank({x}, 66), sector), std=3)", "rationale": "GBR 700股紧凑单国市场，用大类sector截尾替代稀疏subindustry"},
        {"id": "REG-GBR-02", "side": "REGION_ADAPTED", "regions": ["GBR"], "fmt": "signed_power(group_zscore(ts_decay_linear({x}, 10), industry), 0.5)", "rationale": "GBR行业10日衰减压缩尾部，适配英国高股息/金融集中结构"},
        {"id": "REG-GBR-03", "side": "REGION_ADAPTED", "regions": ["GBR"], "fmt": "group_neutralize(ts_rank({x}, 126), sector)", "rationale": "GBR半年分位大类行业中性化，稳定截面宽度"},
        {"id": "REG-GBR-04", "side": "REGION_ADAPTED", "regions": ["GBR"], "fmt": "tail(group_rank(ts_zscore({x}, 66), industry), lower=0.25, upper=0.75, newval=0.5)", "rationale": "GBR行业66日zscore聚焦头部25%高确信度区间"},
    ],
    "IND": [
        {"id": "REG-IND-01", "side": "REGION_ADAPTED", "regions": ["IND"], "fmt": "winsorize(group_zscore(ts_mean({x}, 10), sector), std=3)", "rationale": "IND 500股单国新兴市场，大类sector+10日均值+3std截尾抑制散户肥尾"},
        {"id": "REG-IND-02", "side": "REGION_ADAPTED", "regions": ["IND"], "fmt": "tail(group_rank(ts_decay_linear({x}, 10), industry), lower=0.20, upper=0.80, newval=0.5)", "rationale": "IND行业10日衰减去尾，过滤中段噪声"},
        {"id": "REG-IND-03", "side": "REGION_ADAPTED", "regions": ["IND"], "fmt": "signed_power(group_zscore(ts_mean({x}, 22), sector), 1.5)", "rationale": "IND月度平滑大类行业放大强动量趋势"},
        {"id": "REG-IND-04", "side": "REGION_ADAPTED", "regions": ["IND"], "fmt": "group_rank(ts_zscore(ts_mean({x}, 10), 66), industry)", "rationale": "IND先平滑再66日标准化并在行业内排序，抗跳空噪声"},
    ],
    "ASI": [
        {"id": "REG-ASI-01", "side": "REGION_ADAPTED", "regions": ["ASI"], "fmt": "group_neutralize(ts_decay_linear({x}, 10), country)", "rationale": "ASI亚太多国市场纯国别剥离，消除日韩台港澳汇率与制度差"},
        {"id": "REG-ASI-02", "side": "REGION_ADAPTED", "regions": ["ASI"], "fmt": "group_rank(ts_zscore({x}, 66), group_cartesian_product(country, sector))", "rationale": "ASI国别×行业大类66日相对排序，兼顾国别隔离与桶容量"},
        {"id": "REG-ASI-03", "side": "REGION_ADAPTED", "regions": ["ASI"], "fmt": "winsorize(group_zscore(ts_decay_linear({x}, 10), country), std=3)", "rationale": "ASI国别内10日衰减截尾标准化，无hump禁忌算子"},
        {"id": "REG-ASI-04", "side": "REGION_ADAPTED", "regions": ["ASI"], "fmt": "group_rank(ts_av_diff({x}, 66), group_cartesian_product(country, sector))", "rationale": "ASI国别×行业大类66日均值偏离，稳健捕捉跨市场漂移"},
    ],
}

# SPC Rank #6 (<60d short-horizon) rehabilitated weak templates (SPC-IMP-*) and newly developed templates (SPC-NEW-*)
SPC_REHABILITATED_TEMPLATES: list[dict[str, Any]] = [
    {"id": "SPC-IMP-01", "side": "SPC_REHABILITATED", "from_weak_id": "R1-unv-tsir252-ci", "spc_ref": "AM112", "regions": ["GLB", "GBR", "IND", "ASI"], "fmt": "group_neutralize(ts_ir({x}, 20), sector)", "rationale": "252d缩至20d短窗IR并将ci改广域sector中性化，消GLB报错并贴合SPC<60d规律"},
    {"id": "SPC-IMP-02", "side": "SPC_REHABILITATED", "from_weak_id": "R1-unv-dlt22-dec10-ci", "spc_ref": "AM113", "regions": ["GLB", "EUR", "GBR", "IND", "ASI"], "fmt": "group_neutralize(ts_zscore(ts_delta({x}, 5), 20), sector)", "rationale": "去除双滞后与ci重网格，改5日波动率标准化速度+sector中性化保幅值"},
    {"id": "SPC-IMP-03-SUB", "side": "SPC_REHABILITATED", "from_weak_id": "SPC-IMP-03", "spc_ref": "AM308", "regions": ["GLB", "EUR", "ASI"], "fmt": "group_rank(ts_decay_linear({x}, 10), country)", "rationale": "2026-12-14减法替换SPC-IMP-03(0/1359)：剥离ts_delta+ts_zscore噪声，极简国别10日衰减排序"},
    {"id": "SPC-IMP-04", "side": "SPC_REHABILITATED", "from_weak_id": "R1-unv-tsstd-ratio-sub", "spc_ref": "AM112", "regions": ["USA"], "fmt": "group_scale(ts_zscore(ts_decay_linear({x}, 10), 20), subindustry)", "rationale": "2026-12-14减法去噪：剥离group_scale前冗余的winsorize(std=3)，保留10d衰减+20d zscore幅值"},
    {"id": "SPC-IMP-05", "side": "SPC_REHABILITATED", "from_weak_id": "R1-unv-tail25-m22-ci", "spc_ref": "AM307", "regions": ["GLB", "GBR", "IND", "ASI"], "fmt": "group_neutralize(ts_zscore(ts_mean({x}, 10), 20), sector)", "rationale": "移除破坏性tail硬截断与ci网格，改10d均值20d zscore+sector剥离"},
    {"id": "SPC-IMP-06", "side": "SPC_REHABILITATED", "from_weak_id": "R6-PB-TOP-03", "spc_ref": "AM304", "regions": ["GLB", "GBR", "IND", "ASI"], "fmt": "group_zscore(winsorize(ts_mean({x}, 10), std=3), sector)", "rationale": "以sector+前置3std截尾替代稀疏country*subindustry，彻底消除35% GLB超时"},
    {"id": "SPC-IMP-07", "side": "SPC_REHABILITATED", "from_weak_id": "R1-2c69f8a9bfcc", "spc_ref": "AM113", "regions": ["USA"], "fmt": "group_scale(ts_decay_linear({x}, 10), subindustry)", "rationale": "以group_scale替代平权rank保留强信号幅值，适配USA 3000股细分行业"},
    {"id": "SPC-IMP-08", "side": "SPC_REHABILITATED", "from_weak_id": "R1-unv-tssum22-gz-sub", "spc_ref": "AM309", "regions": ["GLB", "ASI", "EUR"], "fmt": "group_scale(winsorize(ts_sum({x}, 20), std=3), country)", "rationale": "20日累计幅值经3std截尾后国别内group_scale，消除未截尾subindustry异常并避免ts_zscore抵消ts_sum"},
]

SPC_NEW_TEMPLATES: list[dict[str, Any]] = [
    {"id": "SPC-NEW-GLB-03", "side": "SPC_NEW", "spc_ref": "AM301", "regions": ["GLB"], "fmt": "rank(ts_decay_linear({x}, 10))", "rationale": "2026-12-14减法替换SPC-NEW-GLB-01(0/953)：彻底剥离4层嵌套噪声，极简2算子10日衰减全局排序"},
    {"id": "SPC-NEW-GLB-02", "side": "SPC_NEW", "spc_ref": "AM308", "regions": ["GLB"], "fmt": "group_scale(ts_zscore(ts_decay_linear({x}, 10), 20), sector)", "rationale": "GLB 10日衰减+20日zscore+sector缩放，捕捉预期收敛与业绩日漂移"},
    {"id": "SPC-NEW-USA-01", "side": "SPC_NEW", "spc_ref": "AM112", "regions": ["USA"], "fmt": "group_scale(ts_zscore(ts_delta({x}, 5), 20), subindustry)", "rationale": "2026-12-14减法去噪：去掉group_scale前冗余的winsorize(std=3)，降低4层过拟合"},
    {"id": "SPC-NEW-EUR-02", "side": "SPC_NEW", "spc_ref": "AM207", "regions": ["EUR"], "fmt": "group_rank(ts_decay_linear({x}, 5), group_cartesian_product(country, industry))", "rationale": "2026-12-14减法替换SPC-NEW-EUR-01(0/219)：剥离winsorize+ts_zscore+group_scale三层叠压，回归5日衰减国别×行业排序"},
    {"id": "SPC-NEW-GBR-01", "side": "SPC_NEW", "spc_ref": "AM407", "regions": ["GBR"], "fmt": "group_neutralize(ts_zscore(ts_decay_linear({x}, 20), 20), industry)", "rationale": "2026-12-14减法去噪：去掉ts_zscore外冗余winsorize(std=3)，保持行业中性化稳健结构"},
    {"id": "SPC-NEW-IND-01", "side": "SPC_NEW", "spc_ref": "AM506", "regions": ["IND"], "fmt": "group_scale(ts_zscore(ts_mean({x}, 10), 20), sector)", "rationale": "2026-12-14减法去噪：去掉group_scale前冗余winsorize(std=3)，避免三层压缩"},
    {"id": "SPC-NEW-ASI-01", "side": "SPC_NEW", "spc_ref": "AM506", "regions": ["ASI"], "fmt": "group_scale(ts_zscore(ts_delta({x}, 5), 20), sector)", "rationale": "2026-12-14减法去噪：去掉group_scale前冗余winsorize(std=3)，严格不含hump"},
]

ALL_SPC_TEMPLATES: list[dict[str, Any]] = SPC_REHABILITATED_TEMPLATES + SPC_NEW_TEMPLATES

_RAW_SUB_ZSCORE_RE = re.compile(r"^group_zscore\(.+,\s*subindustry\)$", re.IGNORECASE)


def _norm_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def is_template_physically_adapted(region: str, universe: str, template: dict[str, Any]) -> bool:
    """Return True if a template skeleton physically fits the target region's market microstructure."""
    reg = str(region or "").upper()
    allowed_regions = template.get("regions")
    if allowed_regions and reg not in {str(r).upper() for r in allowed_regions}:
        return False
    fmt = str(template.get("fmt") or "")
    norm = _norm_ws(fmt)
    profile = REGION_PHYSICAL_PROFILES.get(reg)
    if not profile:
        return True
    for bad in profile.get("forbidden_substrings", ()):
        if _norm_ws(bad) in norm:
            return False
    max_parens = profile.get("max_parens")
    if max_parens is not None and fmt.count("(") > int(max_parens):
        return False
    if profile.get("forbid_raw_subindustry_zscore") and _RAW_SUB_ZSCORE_RE.match(norm):
        return False
    return True


def adapt_rings_for_region(
    region: str,
    universe: str,
    good_ring: list[dict[str, Any]],
    unverified_ring: list[dict[str, Any]],
    *,
    blacklisted_ids: set[str] | frozenset[str] = frozenset(),
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Filter blacklisted/physically-mismatched templates and prepend region-adapted physical skeletons."""
    reg = str(region or "").upper()
    adapted_good = [
        row for row in good_ring
        if row.get("id") not in blacklisted_ids and is_template_physically_adapted(reg, universe, row)
    ]
    seen_ids = {row["id"] for row in adapted_good}
    adapted_unv = [
        row for row in unverified_ring
        if row.get("id") not in blacklisted_ids
        and row.get("id") not in seen_ids
        and is_template_physically_adapted(reg, universe, row)
    ]
    seen_ids.update(row["id"] for row in adapted_unv)

    # Ensure dedicated physical & SPC templates for this region always appear first (no duplicates)
    regional_all = [
        row for row in REGION_ADAPTED_TEMPLATES.get(reg, ())
        if row["id"] not in blacklisted_ids and is_template_physically_adapted(reg, universe, row)
    ]
    spc_for_region = [
        row for row in (SPC_NEW_TEMPLATES + SPC_REHABILITATED_TEMPLATES)
        if row["id"] not in blacklisted_ids and is_template_physically_adapted(reg, universe, row)
    ]
    dedicated_ids = {row["id"] for row in regional_all} | {row["id"] for row in spc_for_region}
    adapted_good = [row for row in adapted_good if row["id"] not in dedicated_ids]
    adapted_unv = [row for row in adapted_unv if row["id"] not in dedicated_ids]
    if regional_all or spc_for_region:
        if reg == "GLB":
            # 2026-12-09 live SQLite proof: promote REG-GLB-03 (21.5% >=1.25), SPC-IMP-06 (19.0%), SPC-IMP-08 (9.8%) + REG-GLB-05 (country)
            glb_pool = regional_all + spc_for_region
            priority_ids = ("REG-GLB-03", "SPC-IMP-06", "SPC-IMP-08", "REG-GLB-05")
            by_id = {r["id"]: r for r in glb_pool}
            front_good = [by_id[i] for i in priority_ids if i in by_id] or regional_all[:2]
            front_ids = {r["id"] for r in front_good}
            adapted_good = front_good + adapted_good
            adapted_unv = [r for r in regional_all if r["id"] not in front_ids] + [r for r in spc_for_region if r["id"] not in front_ids] + adapted_unv
        elif reg == "ASI":
            # 2026-12-09 live SQLite proof: promote REG-ASI-03 (14.3%) & REG-ASI-02 (11.8%) to ASI GOOD front
            by_id = {r["id"]: r for r in regional_all}
            front_good = [by_id[i] for i in ("REG-ASI-03", "REG-ASI-02") if i in by_id] or regional_all[:2]
            front_ids = {r["id"] for r in front_good}
            adapted_good = front_good + adapted_good
            adapted_unv = [r for r in regional_all if r["id"] not in front_ids] + spc_for_region + adapted_unv
        elif reg in {"IND", "GBR"}:
            front_good = regional_all[:2]
            front_ids = {r["id"] for r in front_good}
            adapted_good = front_good + adapted_good
            adapted_unv = [r for r in regional_all if r["id"] not in front_ids] + spc_for_region + adapted_unv
        else:
            adapted_unv = regional_all + spc_for_region + adapted_unv

    return adapted_good, adapted_unv
