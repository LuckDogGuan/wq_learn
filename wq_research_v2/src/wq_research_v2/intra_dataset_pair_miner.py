"""Intra-dataset economic field-pair pattern miner & <=2-category signal planner.

Generates 100% Decision #3 compliant (NO +, *, trade_when) and Redline #8 compliant
(1 or 2 data categories max -> MATCHES_PYRAMID.effective >= 1) alpha expressions:
  - MODE_A_INTRA_PAIR       (1 category, effective=1): economic field-pair spreads/ratios inside one dataset
  - MODE_B_INTRA_CAT_MULTI  (1 category, effective=1): multi-leg min(rank(A), rank(B)) within one category
  - MODE_C_STRICT_2CAT      (2 categories, effective=2): proven min(rank(...), rank(...)) 2-3 leg fusion locked to <=2 categories
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from wq_research_v2.expr_validator import ExprValidator

# Token-bounded economic pair templates: (family, token_a, token_b, rationale)
ECONOMIC_PAIR_RULES: tuple[tuple[str, str, str, str], ...] = (
    # 1) Polarity / directional spread (多空/情绪剪刀差)
    ("POLARITY_SPREAD", "positive", "negative", "正负情绪/观点剪刀差"),
    ("POLARITY_SPREAD", "pos", "neg", "正负信号不对称差"),
    ("POLARITY_SPREAD", "bullish", "bearish", "多空情绪差"),
    ("POLARITY_SPREAD", "bull", "bear", "多空力量差"),
    ("POLARITY_SPREAD", "buy", "sell", "买卖净流向"),
    ("POLARITY_SPREAD", "buyers", "sellers", "买方机构/主体数减卖方数"),
    ("POLARITY_SPREAD", "acquired", "disposed", "增持/买入减减持/卖出净变动"),
    ("POLARITY_SPREAD", "bid", "ask", "盘口/报价买卖差"),
    ("POLARITY_SPREAD", "up", "down", "上行/下行不对称"),
    ("POLARITY_SPREAD", "increase", "decrease", "增持/减持或上调/下调净额"),
    ("POLARITY_SPREAD", "upgrade", "downgrade", "评级上调减下调净动量"),
    ("POLARITY_SPREAD", "optimistic", "pessimistic", "乐观减悲观净情绪"),
    ("POLARITY_SPREAD", "good", "bad", "正面减负面差"),
    ("POLARITY_SPREAD", "gain", "loss", "盈利减亏损差"),
    ("POLARITY_SPREAD", "inflow", "outflow", "资金净流入"),
    ("POLARITY_SPREAD", "add", "drop", "新增减剔除净变化"),
    ("POLARITY_SPREAD", "call", "put", "看涨减看跌情绪差"),
    ("POLARITY_SPREAD", "long", "short", "多头减空头仓位/信号差"),
    # 2) Start/stop & term-structure spread (起止/期限结构差)
    ("TERM_OR_WINDOW", "start", "stop", "起止区间变化"),
    ("TERM_OR_WINDOW", "active", "closed", "在招/活跃周期减关闭周期"),
    ("TERM_OR_WINDOW", "begin", "end", "首尾区间变化"),
    ("TERM_OR_WINDOW", "open", "close", "开收区间变化"),
    ("TERM_OR_WINDOW", "first", "last", "首末观测变化"),
    ("TERM_OR_WINDOW", "short_term", "long_term", "短期相对长期动量加速"),
    ("TERM_OR_WINDOW", "near", "far", "近端相对远端期限结构"),
    ("TERM_OR_WINDOW", "curr", "prev", "当期相对上期环比变化"),
    ("TERM_OR_WINDOW", "current", "previous", "当期相对上期环比变化"),
    ("TERM_OR_WINDOW", "method1", "method2", "同源双加权口径分歧"),
    # 3) Dispersion / SNR / ratio (预期实际/极值离散/信噪比)
    ("DISPERSION_OR_SNR", "high", "low", "高低极值振幅/区间"),
    ("DISPERSION_OR_SNR", "highest", "lowest", "最高分减最低分极差"),
    ("DISPERSION_OR_SNR", "max", "min", "最大最小极差"),
    ("DISPERSION_OR_SNR", "mean", "std", "均值/标准差信噪比"),
    ("DISPERSION_OR_SNR", "avg", "std", "均值/标准差信噪比"),
    ("DISPERSION_OR_SNR", "actual", "est", "实际相对预期超预期差"),
    ("DISPERSION_OR_SNR", "actual", "consensus", "实际相对一致预期差"),
    ("DISPERSION_OR_SNR", "active", "total", "活跃占比/集中度"),
    ("DISPERSION_OR_SNR", "active", "passive", "主动相对被动资金差"),
    ("DISPERSION_OR_SNR", "raw", "norm", "原始与标准化偏差"),
    ("DISPERSION_OR_SNR", "value", "count", "单均价值/强度"),
    # 4) Cross-benchmark relative alpha (跨基准相对超额)
    ("BENCHMARK_RELATIVE", "global", "industry", "全球相对行业超额"),
    ("BENCHMARK_RELATIVE", "region", "industry", "区域相对行业超额"),
    ("BENCHMARK_RELATIVE", "country", "industry", "国家相对行业超额"),
    ("BENCHMARK_RELATIVE", "global", "country", "全球相对国家超额"),
    ("BENCHMARK_RELATIVE", "institutions", "all_owners", "机构持股占全体股东比例"),
)

METADATA_TRAP_RE = re.compile(
    r"(?:^|_)(?:cik|cusip|isin|sedol|ticker|entity_id|company_id|record_id|filing_id|uuid|currency)(?:$|_)",
    re.IGNORECASE,
)
NUMERIC_SUFFIX_RE = re.compile(r"^(.+?)(?:_)?(\d+)$")


@dataclass(frozen=True)
class FieldMeta:
    field_id: str
    dataset_id: str
    category_id: str
    field_type: str  # MATRIX | VECTOR
    coverage: float
    date_coverage: float
    alpha_count: int = 0
    description: str = ""

    def wrapped_expr(self) -> str:
        if self.field_type.upper() == "VECTOR":
            return f"vec_avg({self.field_id})"
        return self.field_id


@dataclass(frozen=True)
class EconomicFieldPair:
    dataset_id: str
    category_id: str
    family: str
    rule_label: str
    rationale: str
    field_a: str
    field_b: str
    type_a: str
    type_b: str
    cov_a: float
    cov_b: float


@dataclass(frozen=True)
class CandidateExpr:
    mode: str  # MODE_A_INTRA_PAIR | MODE_B_INTRA_CAT_MULTI | MODE_C_STRICT_2CAT
    categories: tuple[str, ...]
    category_count: int
    datasets: tuple[str, ...]
    fields: tuple[str, ...]
    family: str
    rationale: str
    expression: str


def _replace_token(field_id: str, token_a: str, token_b: str) -> str | None:
    """Replace token_a with token_b only at underscore/start/end boundaries."""
    pattern = re.compile(rf"(^|_){re.escape(token_a)}($|_)", re.IGNORECASE)
    if not pattern.search(field_id):
        return None
    replaced = pattern.sub(rf"\g<1>{token_b}\g<2>", field_id, count=1)
    return replaced if replaced != field_id else None


def normalize_field_meta(raw: dict[str, Any]) -> FieldMeta | None:
    fid = str(raw.get("id") or "").strip()
    if not fid or METADATA_TRAP_RE.search(fid):
        return None
    ds = raw.get("dataset")
    ds_id = str(ds.get("id") if isinstance(ds, dict) else (raw.get("dataset_id") or "")).strip()
    cat = raw.get("category")
    cat_id = str(cat.get("id") if isinstance(cat, dict) else (raw.get("category_id") or "")).strip().lower()
    ftype = str(raw.get("type") or "MATRIX").upper()
    if ftype not in ("MATRIX", "VECTOR"):
        return None
    cov = float(raw.get("coverage") or 0.0)
    dcov = float(raw.get("dateCoverage") if raw.get("dateCoverage") is not None else raw.get("date_coverage") or 0.0)
    acnt = int(raw.get("alphaCount") if raw.get("alphaCount") is not None else raw.get("alpha_count") or 0)
    desc = str(raw.get("description") or "").strip()
    return FieldMeta(fid, ds_id, cat_id, ftype, cov, dcov, acnt, desc)


def find_intra_dataset_pairs(
    raw_fields: list[dict[str, Any]],
    *,
    min_coverage: float = 0.75,
    min_date_coverage: float = 0.60,
    include_numeric_stem_pairs: bool = True,
) -> list[EconomicFieldPair]:
    """Match economically meaningful field pairs strictly inside the same dataset."""
    by_ds: dict[str, dict[str, FieldMeta]] = {}
    for rf in raw_fields:
        fm = normalize_field_meta(rf)
        if fm is None:
            continue
        if fm.coverage < min_coverage or fm.date_coverage < min_date_coverage:
            continue
        by_ds.setdefault(fm.dataset_id, {})[fm.field_id] = fm

    pairs: list[EconomicFieldPair] = []
    seen_pairs: set[tuple[str, str, str]] = set()

    for ds_id, fmap in sorted(by_ds.items()):
        lower_lookup = {fid.lower(): fid for fid in fmap}
        # 1) Token-bounded economic rules
        for fid in sorted(fmap):
            fa = fmap[fid]
            for family, tok_a, tok_b, rationale in ECONOMIC_PAIR_RULES:
                cand = _replace_token(fid, tok_a, tok_b)
                if not cand:
                    continue
                mate_id = lower_lookup.get(cand.lower())
                if not mate_id or mate_id == fid:
                    continue
                key = (ds_id, min(fid, mate_id), max(fid, mate_id))
                if key in seen_pairs:
                    continue
                seen_pairs.add(key)
                fb = fmap[mate_id]
                pairs.append(
                    EconomicFieldPair(
                        dataset_id=ds_id,
                        category_id=fa.category_id,
                        family=family,
                        rule_label=f"{tok_a}/{tok_b}",
                        rationale=rationale,
                        field_a=fa.field_id,
                        field_b=fb.field_id,
                        type_a=fa.field_type,
                        type_b=fb.field_type,
                        cov_a=round(fa.coverage, 4),
                        cov_b=round(fb.coverage, 4),
                    )
                )

        # 2) Same-stem numeric horizon/variant pairs (e.g. method1/method2, prob_1/prob_3, relpopularity08/relpopularity1)
        if include_numeric_stem_pairs:
            by_stem: dict[str, list[tuple[int, FieldMeta]]] = {}
            for fid, fm in fmap.items():
                m = NUMERIC_SUFFIX_RE.match(fid)
                if m:
                    stem, num_s = m.group(1), m.group(2)
                    if len(stem) >= 4:
                        by_stem.setdefault(stem.lower(), []).append((int(num_s), fm))
            for stem, group in sorted(by_stem.items()):
                if len(group) < 2:
                    continue
                group.sort(key=lambda x: (x[0], x[1].field_id))
                # Pair shortest/smallest numeric suffix with largest (and adjacent if <=3)
                fa = group[0][1]
                fb = group[-1][1]
                key = (ds_id, min(fa.field_id, fb.field_id), max(fa.field_id, fb.field_id))
                if key in seen_pairs or fa.field_id == fb.field_id:
                    continue
                seen_pairs.add(key)
                pairs.append(
                    EconomicFieldPair(
                        dataset_id=ds_id,
                        category_id=fa.category_id,
                        family="STEM_HORIZON_DIFF",
                        rule_label=f"{stem}:{group[0][0]}_vs_{group[-1][0]}",
                        rationale="同词干跨窗口/跨档位结构差",
                        field_a=fa.field_id,
                        field_b=fb.field_id,
                        type_a=fa.field_type,
                        type_b=fb.field_type,
                        cov_a=round(fa.coverage, 4),
                        cov_b=round(fb.coverage, 4),
                    )
                )

    return pairs


DEFAULT_VALIDATION_SETTINGS: dict[str, Any] = {
    "instrumentType": "EQUITY",
    "region": "EUR",
    "universe": "TOP1200",
    "delay": 1,
    "neutralization": "SUBINDUSTRY",
    "decay": 0,
    "truncation": 0.06,
}


def build_mode_a_expressions(pair: EconomicFieldPair, validator: ExprValidator | None = None) -> list[CandidateExpr]:
    """Build Decision #3 compliant single-category (effective=1) expressions for an economic pair."""
    val = validator or ExprValidator()
    wa = f"vec_avg({pair.field_a})" if pair.type_a == "VECTOR" else pair.field_a
    wb = f"vec_avg({pair.field_b})" if pair.type_b == "VECTOR" else pair.field_b
    ba = f"ts_backfill({wa}, 21)"
    bb = f"ts_backfill({wb}, 21)"

    raw_exprs: list[tuple[str, str]] = []
    if pair.family in ("POLARITY_SPREAD", "TERM_OR_WINDOW", "BENCHMARK_RELATIVE", "STEM_HORIZON_DIFF"):
        raw_exprs.append((
            f"group_zscore(subtract(rank({ba}), rank({bb})), subindustry)",
            f"{pair.rationale} · 排序剪刀差",
        ))
        raw_exprs.append((
            f"min(rank(group_zscore({ba}, industry)), rank(reverse(group_zscore({bb}, industry))))",
            f"{pair.rationale} · 保守AND双腿门控",
        ))
        raw_exprs.append((
            f"group_zscore(ts_decay_linear(subtract({ba}, {bb}), 10), industry)",
            f"{pair.rationale} · 线性衰减净差值",
        ))
    else:  # DISPERSION_OR_SNR
        raw_exprs.append((
            f"group_zscore(divide({ba}, max(abs({bb}), 0.0001)), subindustry)",
            f"{pair.rationale} · 稳健比值/信噪比",
        ))
        raw_exprs.append((
            f"group_zscore(subtract(rank({ba}), rank({bb})), industry)",
            f"{pair.rationale} · 排序差",
        ))

    out: list[CandidateExpr] = []
    for expr, note in raw_exprs:
        chk = val.validate(expr, DEFAULT_VALIDATION_SETTINGS)
        if not chk.valid:
            continue
        out.append(
            CandidateExpr(
                mode="MODE_A_INTRA_PAIR",
                categories=(pair.category_id,),
                category_count=1,
                datasets=(pair.dataset_id,),
                fields=(pair.field_a, pair.field_b),
                family=pair.family,
                rationale=note,
                expression=expr,
            )
        )
    return out


def build_strict_2cat_multileg_expr(
    anchor_leg: tuple[str, str, str, str],  # (category, dataset, field_id, expr_fragment)
    target_leg1: tuple[str, str, str, str],
    target_leg2: tuple[str, str, str, str] | None = None,
    *,
    validator: ExprValidator | None = None,
) -> CandidateExpr | None:
    """Build proven min(rank(...), rank(...)) 2-3 leg fusion STRICTLY enforcing <=2 distinct categories."""
    legs = [anchor_leg, target_leg1] + ([target_leg2] if target_leg2 is not None else [])
    cats = tuple(dict.fromkeys(leg[0].lower() for leg in legs))
    if len(cats) > 2:
        raise ValueError(f"Redline #8 violation: {len(cats)} categories ({cats}) > 2")
    datasets = tuple(dict.fromkeys(leg[1] for leg in legs))
    fields = tuple(dict.fromkeys(leg[2] for leg in legs))

    if target_leg2 is None:
        expr = f"min(rank({anchor_leg[3]}), rank({target_leg1[3]}))"
    else:
        expr = f"min(rank(min(rank({anchor_leg[3]}), rank({target_leg1[3]}))), rank({target_leg2[3]}))"

    val = validator or ExprValidator()
    if not val.validate(expr, DEFAULT_VALIDATION_SETTINGS).valid:
        return None
    mode = "MODE_B_INTRA_CAT_MULTI" if len(cats) == 1 else "MODE_C_STRICT_2CAT"
    return CandidateExpr(
        mode=mode,
        categories=cats,
        category_count=len(cats),
        datasets=datasets,
        fields=fields,
        family="MIN_RANK_CONSERVATIVE_AND",
        rationale=f"保守AND门控 ({len(legs)}腿/{len(cats)}类 -> effective={len(cats)})",
        expression=expr,
    )


def fetch_dataset_fields_via_api(
    bs: Any,
    dataset_ids: list[str],
    *,
    region: str = "EUR",
    universe: str = "TOP1200",
    delay: int = 1,
    page_limit: int = 50,
    max_pages_per_dataset: int = 8,
    stagger_sec: float = 0.6,
) -> list[dict[str, Any]]:
    """Read-only catalog fetch from GET /data-fields (does not touch sim/corr workers)."""
    import time

    all_fields: list[dict[str, Any]] = []
    for ds_id in dataset_ids:
        for page in range(max_pages_per_dataset):
            offset = page * page_limit
            ep = (
                f"/data-fields?dataset.id={ds_id}&delay={delay}&instrumentType=EQUITY"
                f"&region={region}&universe={universe}&limit={page_limit}&offset={offset}"
            )
            r = None
            for _ in range(3):
                r = bs.request("GET", ep, timeout=25)
                if r.status_code == 429:
                    ra = r.headers.get("Retry-After")
                    wait_s = max(5.0, float(ra)) if ra and str(ra).replace(".", "", 1).isdigit() else 5.0
                    time.sleep(wait_s)
                    continue
                break
            if r is None or r.status_code != 200 or not (r.text or "").strip():
                break
            rows = r.json().get("results") or []
            if not rows:
                break
            all_fields.extend(rows)
            if len(rows) < page_limit:
                break
            time.sleep(stagger_sec)
        time.sleep(stagger_sec)
    return all_fields


def serialize_plan(pairs: list[EconomicFieldPair], candidates: list[CandidateExpr]) -> dict[str, Any]:
    return {
        "pair_count": len(pairs),
        "candidate_count": len(candidates),
        "pairs": [asdict(p) for p in pairs],
        "candidates": [asdict(c) for c in candidates],
    }
