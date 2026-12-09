#!/usr/bin/env python3
"""Fetch EUR/TOP1200/D1 unlit-category datasets & build ready-to-switch <=2-category + intra-pair plan."""
from __future__ import annotations

import json
import sys
import time
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "wq_research_v2" / "src"))

from wq_research_v2.auth_session import BrainAuthSession
from wq_research_v2.expr_validator import ExprValidator
from wq_research_v2.intra_dataset_pair_miner import (
    CandidateExpr,
    build_mode_a_expressions,
    build_strict_2cat_multileg_expr,
    fetch_dataset_fields_via_api,
    find_intra_dataset_pairs,
    normalize_field_meta,
)

UNLIT_CATEGORIES = [
    "news",
    "sentiment",
    "earnings",
    "socialmedia",
    "macro",
    "institutions",
    "insiders",
    "imbalance",
]

# Known proven strong datasets in EUR/TOP1200/D1 (always included first)
PRIORITY_DATASETS = [
    "earnings_sent_matrix",
    "sentiment27",
    "sentiment26",
    "news59",
    "news85",
    "news84",
    "news76",
    "institutions6",
    "fund_holdings_panel",
    "insider_agg_matrix",
    "socialmedia12",
    "macro27",
    "macro10",
    "imbalance5",
]

# Proven single-leg EUR anchors (category, dataset, field, expr_fragment)
PROVEN_ANCHORS = [
    ("model", "model39", "mdl39_d1_val_mo_region_rank", "group_zscore(ts_backfill(mdl39_d1_val_mo_region_rank, 21), industry)"),
    ("risk", "risk70", "rsk70_mfm2_euetrd_shortint", "reverse(group_zscore(ts_backfill(rsk70_mfm2_euetrd_shortint, 21), industry))"),
    ("imbalance", "imbalance5", "imb5_score", "group_zscore(ts_backfill(imb5_score, 21), industry)"),
    ("earnings", "earnings_sent_matrix", "sentiment_weighting_method2", "reverse(group_zscore(ts_backfill(sentiment_weighting_method2, 66), industry))"),
]

OUT_JSON = REPO_ROOT / "data" / "route1_eur_top1200" / "eur_top1200_le2cat_pair_plan_20261204.json"
OUT_MD = REPO_ROOT / "docs" / "整理与研究" / "workflow" / "ROUTE1_LE2CAT_AND_INTRA_PAIR_PLAN_20261204.md"
RAW_FIELDS_CACHE = REPO_ROOT / "data" / "route1_eur_top1200" / "eur_top1200_unlit_all_fields_20261204.json"


def discover_unlit_datasets(bs: BrainAuthSession) -> list[dict]:
    by_cat: dict[str, list[dict]] = defaultdict(list)
    for offset in range(0, 500, 50):
        ep = f"/data-sets?region=EUR&universe=TOP1200&delay=1&instrumentType=EQUITY&limit=50&offset={offset}"
        r = bs.request("GET", ep, timeout=25)
        if r.status_code == 429:
            time.sleep(5.0)
            r = bs.request("GET", ep, timeout=25)
        if r.status_code != 200 or not (r.text or "").strip():
            break
        rows = r.json().get("results") or []
        if not rows:
            break
        for row in rows:
            cat_id = str(((row.get("category") or {}).get("id")) or "").lower()
            ds_id = row.get("id")
            if cat_id in UNLIT_CATEGORIES and ds_id and (row.get("fieldCount") or 0) >= 2:
                by_cat[cat_id].append({
                    "id": ds_id,
                    "name": row.get("name"),
                    "category": cat_id,
                    "fieldCount": row.get("fieldCount"),
                    "coverage": row.get("coverage"),
                    "valueScore": row.get("valueScore"),
                })
        if len(rows) < 50:
            break
        time.sleep(0.2)

    selected: dict[str, dict] = {}
    for cat in UNLIT_CATEGORIES:
        rows = by_cat.get(cat, [])
        rows.sort(key=lambda x: (x["id"] not in PRIORITY_DATASETS, -(x.get("coverage") or 0), -(x.get("fieldCount") or 0)))
        for row in rows[:10]:
            selected[row["id"]] = row
    for ds_id in PRIORITY_DATASETS:
        selected.setdefault(ds_id, {"id": ds_id, "name": ds_id, "category": "priority", "fieldCount": None})
    return list(selected.values())


def main() -> None:
    use_cache = "--from-cache" in sys.argv
    if use_cache and RAW_FIELDS_CACHE.exists():
        raw_fields = json.loads(RAW_FIELDS_CACHE.read_text(encoding="utf-8"))
        seen_ds: dict[str, dict] = {}
        for rf in raw_fields:
            ds = rf.get("dataset") or {}
            cat = rf.get("category") or {}
            ds_id = ds.get("id")
            if ds_id and ds_id not in seen_ds:
                seen_ds[ds_id] = {"id": ds_id, "name": ds.get("name"), "category": str(cat.get("id") or "").lower()}
        datasets = list(seen_ds.values())
        print(f"Loaded {len(raw_fields)} cached fields across {len(datasets)} datasets", flush=True)
    else:
        bs = BrainAuthSession()
        bs.authenticate()

        datasets = discover_unlit_datasets(bs)
        ds_ids = [d["id"] for d in datasets]
        print(f"Discovered {len(ds_ids)} EUR/TOP1200/D1 unlit datasets", flush=True)

        raw_fields = fetch_dataset_fields_via_api(bs, ds_ids, region="EUR", universe="TOP1200", delay=1, max_pages_per_dataset=6)
        RAW_FIELDS_CACHE.parent.mkdir(parents=True, exist_ok=True)
        RAW_FIELDS_CACHE.write_text(json.dumps(raw_fields, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Fetched & cached {len(raw_fields)} raw fields -> {RAW_FIELDS_CACHE}", flush=True)

    val = ExprValidator()
    # 1) Mode A: Intra-dataset economic field pairs (100% effective=1; allow cov>=0.40 for sparse event alt-data with dateCov>=0.60)
    pairs = find_intra_dataset_pairs(raw_fields, min_coverage=0.40, min_date_coverage=0.60)
    pairs.sort(key=lambda p: (-min(p.cov_a, p.cov_b), p.category_id, p.dataset_id, p.field_a))
    mode_a_cands: list[CandidateExpr] = []
    for p in pairs:
        mode_a_cands.extend(build_mode_a_expressions(p, validator=val))

    # Organize top clean fields per category for Mode B (same-category multi-leg) & Mode C (strict 2-category)
    by_cat_fields: dict[str, list] = defaultdict(list)
    seen_fids: set[str] = set()
    for rf in raw_fields:
        fm = normalize_field_meta(rf)
        if fm is None or fm.field_id in seen_fids:
            continue
        if fm.coverage >= 0.42 and fm.date_coverage >= 0.60 and fm.category_id in UNLIT_CATEGORIES:
            seen_fids.add(fm.field_id)
            by_cat_fields[fm.category_id].append(fm)

    for cat in by_cat_fields:
        # Prefer high coverage >=0.75 first, MATRIX, low alphaCount
        by_cat_fields[cat].sort(key=lambda f: (f.coverage < 0.75, f.field_type != "MATRIX", f.alpha_count, -f.coverage))

    def _leg_fragment(fm, rev: bool = False) -> str:
        core = f"group_zscore(ts_av_diff(ts_backfill({fm.wrapped_expr()}, 21), 66), subindustry)"
        return f"reverse({core})" if rev else core

    # 2) Mode B: Same-category multi-leg (effective=1, conservative AND across 2 distinct fields / same-cat datasets)
    mode_b_cands: list[CandidateExpr] = []
    for cat in UNLIT_CATEGORIES:
        fms = by_cat_fields.get(cat, [])[:12]
        # Prefer pairing fields from different datasets in same category first, then distinct fields in same dataset
        built_for_cat = 0
        for i in range(len(fms)):
            for j in range(i + 1, len(fms)):
                if built_for_cat >= 8:
                    break
                f1, f2 = fms[i], fms[j]
                if f1.field_id == f2.field_id:
                    continue
                l1 = (cat, f1.dataset_id, f1.field_id, _leg_fragment(f1, False))
                l2 = (cat, f2.dataset_id, f2.field_id, _leg_fragment(f2, False))
                c = build_strict_2cat_multileg_expr(l1, l2, validator=val)
                if c is not None:
                    mode_b_cands.append(c)
                    built_for_cat += 1
            if built_for_cat >= 8:
                break

    # 3) Mode C: Strict 2-category 2-leg & 3-leg (effective=2, anchor Cat1 + 1..2 legs from target Cat2)
    mode_c_cands: list[CandidateExpr] = []
    for cat in UNLIT_CATEGORIES:
        fms = by_cat_fields.get(cat, [])[:6]
        if not fms:
            continue
        for anchor in PROVEN_ANCHORS:
            if anchor[0] == cat:
                continue  # Same category belongs to Mode B
            f1 = fms[0]
            l_t1 = (cat, f1.dataset_id, f1.field_id, _leg_fragment(f1, False))
            c2 = build_strict_2cat_multileg_expr(anchor, l_t1, validator=val)
            if c2 is not None:
                mode_c_cands.append(c2)
            if len(fms) >= 2:
                f2 = fms[1]
                l_t2 = (cat, f2.dataset_id, f2.field_id, _leg_fragment(f2, True))
                c3 = build_strict_2cat_multileg_expr(anchor, l_t1, l_t2, validator=val)
                if c3 is not None:
                    mode_c_cands.append(c3)

    all_cands = mode_a_cands + mode_b_cands + mode_c_cands
    assert all(c.category_count <= 2 for c in all_cands)

    plan_payload = {
        "generated_at_cst": "2026-12-04",
        "region": "EUR",
        "universe": "TOP1200",
        "delay": 1,
        "datasets_scanned": len(datasets),
        "raw_fields_fetched": len(raw_fields),
        "clean_fields_by_category": {cat: len(by_cat_fields.get(cat, [])) for cat in UNLIT_CATEGORIES},
        "summary": {
            "intra_pairs_matched": len(pairs),
            "intra_pairs_by_category": dict(Counter(p.category_id for p in pairs)),
            "intra_pairs_by_family": dict(Counter(p.family for p in pairs)),
            "mode_a_intra_pair_exprs": len(mode_a_cands),
            "mode_b_intra_cat_multi_exprs": len(mode_b_cands),
            "mode_c_strict_2cat_exprs": len(mode_c_cands),
            "total_ready_exprs": len(all_cands),
        },
        "datasets": datasets,
        "pairs": [asdict(p) for p in pairs],
        "candidates": [asdict(c) for c in all_cands],
    }
    OUT_JSON.write_text(json.dumps(plan_payload, indent=2, ensure_ascii=False), encoding="utf-8")

    # Build concise Markdown switching plan
    md = [
        "# 路线①（`EUR/TOP1200/D1`）≤2 类别合规点塔 & 同数据集经济学成对字段切换计划（2026-12-04）",
        "",
        f"- **机器可读总计划（已筛选就绪，恢复回测直接切换读取）**：`data/route1_eur_top1200/eur_top1200_le2cat_pair_plan_20261204.json`",
        f"- **全量原始字段缓存**：`data/route1_eur_top1200/eur_top1200_unlit_all_fields_20261204.json`（覆盖 `{len(datasets)}` 个未点亮数据集、共 `{len(raw_fields)}` 个原始字段）",
        f"- **合规红线**：100% 满足 `delay=1`、Gold-81、Decision #3（零 `+`/`*`/`trade_when`）、红线 #8（严格 `1–2` 个类别 -> `MATCHES_PYRAMID.effective >= 1`）。",
        "",
        "## 一、三种方式实验编排与配额分配（等 SC/PC 验证收口后切换）",
        "",
        "| 方式 | 类别数（`effective`） | 已预筛就绪表达式数 | 覆盖空白塔 | 核心思路 | 建议首轮配额分配 |",
        "|---|---:|---:|---|---|---|",
        f"| **方式 A · 同数据集经济学成对字段** (`MODE_A_INTRA_PAIR`) | **1 类 (`effective=1`)** | **{len(mode_a_cands)}**（来自 **{len(pairs)}** 对配对） | 全 8 塔按命中分布 | 同集内 `pos/neg`、`start/stop`、`high/low`、`active/total`、`method1/method2` 等剪刀差/比值 | 40%（先跑 QUICK 初筛，命中 ≥1.25 立刻切同参 FULL） |",
        f"| **方式 B · 同类别多腿保守 AND** (`MODE_B_INTRA_CAT_MULTI`) | **1 类 (`effective=1`)** | **{len(mode_b_cands)}** | 全 8 空白塔 | 复用原 `min(rank(A), rank(B))` 高产骨架，但两条腿锁定在**同一类别**内不同字段/不同数据集 | 25%（单塔纯倍率冲刺，优先 `institutions / socialmedia / news / sentiment`） |",
        f"| **方式 C · 严控双类 2–3 腿门控** (`MODE_C_STRICT_2CAT`) | **2 类 (`effective=2`)** | **{len(mode_c_cands)}** | 全 8 空白塔 × 4 强锚点 | 复刻 `059_HYFIN` 胜出骨架，**硬锁最多 2 类**（即使 3 腿，第 3 腿也只复用这 2 类之一） | 35%（最快出 `0-FAIL` 与高 Ladder，直接对照验证 2 类 vs 原 3 类） |",
        "",
        "## 二、8 个未点亮类别字段与经济学配对命中统计",
        "",
        "| 空白类别 | 达门槛干净字段数（`cov>=0.42, dCov>=0.60`） | 命中经济学字段对数 | 方式 A 表达式 | 方式 B 表达式 | 方式 C 表达式 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for cat in UNLIT_CATEGORIES:
        n_clean = len(by_cat_fields.get(cat, []))
        n_pairs = sum(1 for p in pairs if p.category_id == cat)
        n_a = sum(1 for c in mode_a_cands if cat in c.categories)
        n_b = sum(1 for c in mode_b_cands if cat in c.categories)
        n_c = sum(1 for c in mode_c_cands if cat in c.categories)
        md.append(f"| **{cat}** | {n_clean} | {n_pairs} | {n_a} | {n_b} | {n_c} |")

    md.extend(["", "## 三、代表性同数据集经济学成对字段样本（方式 A · `effective=1`）", ""])
    md.append("| 类别 | 数据集 | 模式族 | 规则 | 字段 A | 字段 B | 覆盖率 (A/B) | 经济学含义 |")
    md.append("|---|---|---|---|---|---|---:|---|")
    shown = 0
    by_cat_shown = Counter()
    for p in pairs:
        if by_cat_shown[p.category_id] >= 5:
            continue
        by_cat_shown[p.category_id] += 1
        md.append(
            f"| {p.category_id} | `{p.dataset_id}` | `{p.family}` | `{p.rule_label}` | `{p.field_a}` | `{p.field_b}` | {p.cov_a:.2f}/{p.cov_b:.2f} | {p.rationale} |"
        )
        shown += 1
        if shown >= 35:
            break

    md.extend([
        "",
        "## 四、后续切换执行步骤（零改造一键切换）",
        "",
        "1. **当前阶段（等待 SC/PC 验证收口）**：保持广州回测暂停，不抢占 worker 池；",
        "2. **恢复广州前必备动作**：因账号已修改密码，恢复广州前务必先同步新密码到广州 `/root/worldquont/Password/config.yaml`；",
        "3. **一键切换队列**：从 `eur_top1200_le2cat_pair_plan_20261204.json` 导出 8 条/批的 `EUR/TOP1200/D1` JSON 投递至广州 `normal_inbox/`（Stage 1–2 `QUICK, decay=0, SUBINDUSTRY / COUNTRY / FAST`，Stage 3 命中 `Sh>=1.25` 同参转 `FULL + maxTrade=ON + decay∈{5,10}`）；",
        "4. **终检红线**：全程经过已修复的 `build_eur_top1200_categorized_catalog.py`（硬拦 `>2` 类）与 `autopatch_eur_0fail_tags_20261204.py`（实盘核验 `MATCHES_PYRAMID.effective >= 1`），提交走新版 `scripts/ops/提交因子/submit_alphas_v2.py`。",
    ])
    OUT_MD.write_text("\n".join(md), encoding="utf-8")
    print(f"Wrote {OUT_JSON} and {OUT_MD}", flush=True)
    print("Summary:", json.dumps(plan_payload["summary"], ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
