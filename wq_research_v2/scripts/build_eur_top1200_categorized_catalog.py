#!/usr/bin/env python3
"""Merge EUR/TOP1200 0-FAIL + SC + PC + Near-Miss factors into categorized local catalogs."""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(r"c:\Wq\WorldQuant Brain")
OUT_DIR = ROOT / "data" / "route1_eur_top1200"
MD_OUT = ROOT / "docs" / "整理与研究" / "records" / "experiments" / "EUR_TOP1200_0FAIL_AND_NEARMISS_CATALOG_20261204.md"
JSON_OUT = OUT_DIR / "eur_top1200_categorized_pool_20261204.json"

PYR_PATTERNS = {
    "news": re.compile(r"\bmws59_|\bmws54_|\bnws|\bnews"),
    "sentiment": re.compile(r"\bsnt27_|\bsnt"),
    "socialmedia": re.compile(r"\bentity_total_revenue\b|\bentity_employee_count\b|\bscl12_"),
    "earnings": re.compile(r"\bsentiment_weighting_method|\bearn"),
    "macro": re.compile(r"\bmcr27_|\bmacro|\bavg_days_job_posting_active\b"),
    "institutions": re.compile(
        r"\bholding_value_distribution_score\b|\bposition_count_score\b|"
        r"\btransaction_account_total_active\b|\bherfindahl_index_holdings\b|\bins6_"
    ),
    "insiders": re.compile(r"\bsignificant_value_|\binsider_"),
    "imbalance": re.compile(r"\bimb5_"),
}

# All platform categories (including already-submitted categories) for strict Redline #8 (<= 2 categories)
EXTRA_CATEGORY_PATTERNS = {
    "model": re.compile(r"\bmdl\d+_|\bmodel\d+"),
    "risk": re.compile(r"\brsk\d+_|\brisk\d+"),
    "pv": re.compile(r"\bpv\d+_|\bclose\b|\bopen\b|\bhigh\b|\blow\b|\bvolume\b|\badv20\b|\breturns\b|\bvwap\b"),
    "fundamental": re.compile(r"\bfnd\d+_|\bcashflow_op\b|\bassets\b|\bsales\b|\bebitda\b"),
    "analyst": re.compile(r"\banl\d+_|\best_"),
    "other": re.compile(r"\bother\d+_|\bsrt\d+_|\bopt\d+_"),
}

PYR_ORDER = ["institutions", "socialmedia", "macro", "insiders", "news", "sentiment", "earnings", "imbalance"]
ALL_CATEGORY_ORDER = PYR_ORDER + list(EXTRA_CATEGORY_PATTERNS.keys())


def detect_pyramids(expr: str) -> list[str]:
    found = [p for p in PYR_ORDER if PYR_PATTERNS[p].search(expr or "")]
    return found or ["other_eur"]


def detect_all_categories(expr: str) -> list[str]:
    """Return ALL distinct data categories referenced in expr (for Redline #8: max 2 categories)."""
    text = expr or ""
    found = [p for p in PYR_ORDER if PYR_PATTERNS[p].search(text)]
    for cat, pat in EXTRA_CATEGORY_PATTERNS.items():
        if pat.search(text):
            found.append(cat)
    return found


def primary_pyramid(dataset_id: str, pyrs: list[str]) -> str:
    ds = (dataset_id or "").lower()
    for p in PYR_ORDER:
        if p in ds or (p == "imbalance" and "imb" in ds) or (p == "earnings" and "earn" in ds) or (p == "socialmedia" and "social" in ds):
            return p
    return pyrs[0]


def classify_near_miss(fails: list[str]) -> tuple[str, str]:
    s = set(fails or [])
    if not s:
        return "TIER_G_PPA_PASSING_RA_NEAR", "3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0"
    if s == {"IS_LADDER_SHARPE"}:
        return "TIER_D_1FAIL_IS_LADDER", "group_zscore/rank(subindustry) + ts_mean(22) + FAST/SNF/CTY neut"
    if s == {"LOW_FITNESS"}:
        return "TIER_E_1FAIL_LOW_FITNESS", "single-layer decay=5/10 or ts_target_tvr_decay(target_tvr=0.08..0.10)"
    if s == {"IS_LADDER_SHARPE", "LOW_FITNESS"}:
        return "TIER_F_2FAIL_LADDER_AND_FIT", "3-way orthogonal boost + single-layer decay=5/10 + FAST/CTY"
    if "LOW_SUB_UNIVERSE_SHARPE" in s:
        return "TIER_H_SUB_UNIVERSE", "adv20 liquidity gating or group_neutralize(..., industry)"
    return "TIER_I_OTHER_NEAR", "targeted single-axis Stage 3-4 refinement"


def main() -> None:
    inv = json.load(open(OUT_DIR / "eur_top1200_full_inventory_20261204.json", encoding="utf-8"))
    master = json.load(open(OUT_DIR / "stage4_master_pending_pc_20261204_0815.json", encoding="utf-8"))
    old_sc = json.load(open(OUT_DIR / "est_20261202_0fail_sc.json", encoding="utf-8"))

    pc_path = OUT_DIR / "pc_results_all_133_0fail_20261204.json"
    pc_map = json.load(open(pc_path, encoding="utf-8")) if pc_path.exists() else {}

    patch_path = OUT_DIR / "patch_results_20261204.json"
    patch_map = json.load(open(patch_path, encoding="utf-8")) if patch_path.exists() else {}

    sc_map: dict[str, float] = {}
    for c in master.get("all_sc_passed", []):
        if c.get("local_sc") is not None:
            sc_map[c["alpha_id"]] = float(c["local_sc"])
    for r in old_sc:
        if r.get("local_sc") is not None:
            sc_map[r["alpha_id"]] = float(r["local_sc"])

    ortho_ids = {c["alpha_id"] for c in master.get("orthogonal_champions", [])}

    # Build 0-FAIL enriched list
    zero_fail_rows = []
    seen_zf = set()
    for r in sorted(inv["all_0fail"], key=lambda x: (-x["margin_bp"], -x["sharpe"])):
        aid = r["alpha_id"]
        if aid in seen_zf:
            continue
        seen_zf.add(aid)
        pyrs = detect_pyramids(r["expression"])
        all_cats = detect_all_categories(r["expression"])
        cat_count = len(all_cats)
        exceeds_2_cats = cat_count > 2
        ppyr = primary_pyramid(r["dataset_id"], pyrs)
        lsc = sc_map.get(aid)
        pc_rec = pc_map.get(aid, {})
        pc_val = pc_rec.get("pc")
        brain_sc = pc_rec.get("brain_sc")
        eff_sc = brain_sc if brain_sc is not None else lsc
        other_fails = pc_rec.get("other_fails") or []

        if exceeds_2_cats:
            tier = "TIER_X_OVER_2_CATEGORIES"
        elif other_fails:
            tier = "TIER_C2_CHECK_REVEALED_FAIL"
        elif eff_sc is not None and eff_sc < 0.65:
            if pc_val is not None and pc_val < 0.70:
                tier = "TIER_A_USEFUL_READY"
            elif pc_val is not None and pc_val <= 0.78:
                tier = "TIER_B1_SC_PASS_PC_RESCUE"
            elif pc_val is not None:
                tier = "TIER_B2_SC_PASS_PC_HIGH"
            else:
                tier = "TIER_C_0FAIL_SC_PASS_PENDING_PC"
        else:
            tier = "TIER_C3_0FAIL_SC_GE65"

        patch_info = patch_map.get(aid, {})
        zero_fail_rows.append({
            **r,
            "pyramids_lit": pyrs,
            "all_categories": all_cats,
            "category_count": cat_count,
            "pyramid_effective_eligible": 1 <= cat_count <= 2,
            "primary_pyramid": ppyr,
            "local_sc": lsc,
            "brain_sc": brain_sc,
            "effective_sc": eff_sc,
            "pc": pc_val,
            "pc_src": pc_rec.get("src"),
            "check_other_fails": other_fails,
            "is_margin_first_ortho": aid in ortho_ids,
            "tier": tier,
            "patched_tag": patch_info.get("tag"),
            "patched_alias": patch_info.get("alias"),
            "patch_status": patch_info.get("status"),
        })

    # Build categorized near-miss list
    near_miss_rows = []
    seen_nm = set()
    for r in sorted(inv["near_miss"], key=lambda x: (x["fail_count"], -x["sharpe"], -x["margin_bp"])):
        aid = r["alpha_id"]
        if aid in seen_nm or aid in seen_zf:
            continue
        seen_nm.add(aid)
        pyrs = detect_pyramids(r["expression"])
        all_cats = detect_all_categories(r["expression"])
        ppyr = primary_pyramid(r["dataset_id"], pyrs)
        tier, recipe = classify_near_miss(r.get("fails") or [])
        near_miss_rows.append({
            **r,
            "pyramids_lit": pyrs,
            "all_categories": all_cats,
            "category_count": len(all_cats),
            "pyramid_effective_eligible": 1 <= len(all_cats) <= 2,
            "primary_pyramid": ppyr,
            "tier": tier,
            "next_round_recipe": recipe,
        })

    # Group by pyramid for easy next-round replay
    by_pyramid = {}
    for p in PYR_ORDER + ["other_eur"]:
        zf_p = [r for r in zero_fail_rows if r["primary_pyramid"] == p]
        nm_p = [r for r in near_miss_rows if r["primary_pyramid"] == p]
        if zf_p or nm_p:
            by_pyramid[p] = {
                "zero_fail_count": len(zf_p),
                "near_miss_count": len(nm_p),
                "zero_fail_by_tier": dict(Counter(r["tier"] for r in zf_p)),
                "near_miss_by_tier": dict(Counter(r["tier"] for r in nm_p)),
                "zero_fail": zf_p,
                "near_miss": nm_p,
            }

    payload = {
        "generated_at_cst": "2026-12-04",
        "region": "EUR",
        "universe": "TOP1200",
        "delay": 1,
        "summary": {
            "total_0fail": len(zero_fail_rows),
            "le2_cat_0fail": sum(1 for r in zero_fail_rows if r["pyramid_effective_eligible"]),
            "over_2_cat_0fail": sum(1 for r in zero_fail_rows if not r["pyramid_effective_eligible"]),
            "zero_fail_by_tier": dict(Counter(r["tier"] for r in zero_fail_rows)),
            "total_near_miss": len(near_miss_rows),
            "near_miss_by_tier": dict(Counter(r["tier"] for r in near_miss_rows)),
            "patched_useful": sum(1 for r in zero_fail_rows if r.get("patched_tag") == "Useful"),
            "patched_sc_pass": sum(1 for r in zero_fail_rows if r.get("patched_tag") == "SC_PASS"),
        },
        "by_pyramid": by_pyramid,
    }
    JSON_OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    # Write concise human-readable Markdown catalog
    lines = [
        "# EUR/TOP1200/D1 全量 0-FAIL 因子（含 SC/PC 与打标）及可优化近线因子分类总表（2026-12-04）",
        "",
        f"- **机器可读总表（供下次 Stage 3–4 批量回测直接读取）**：`data/route1_eur_top1200/eur_top1200_categorized_pool_20261204.json`",
        f"- **真 RA `0-FAIL` 总计**：`{len(zero_fail_rows)}` 条 ｜ 分层统计：`{dict(Counter(r['tier'] for r in zero_fail_rows))}`",
        f"- **可优化近线因子总计**：`{len(near_miss_rows)}` 条（均保留不弃，按金字塔与失败项归类，待下轮 Stage 3–4 精修）｜ 分层统计：`{dict(Counter(r['tier'] for r in near_miss_rows))}`",
        f"- **自动 PATCH 统计**：`Useful = {payload['summary']['patched_useful']}` 条，`SC_PASS = {payload['summary']['patched_sc_pass']}` 条（严守红线，未调用 `/submit`）。",
        "",
        "## 1. 全 8 金字塔分类汇总",
        "",
        "| 金字塔分类 | `0-FAIL` 总数 | `Useful` (`PC<0.70`) | `PC 救援 [0.70,0.78]` | `待补 PC` | 可优化近线因子数 | 代表高 Margin 冠军 |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for p in PYR_ORDER:
        grp = by_pyramid.get(p)
        if not grp:
            continue
        zf_p = grp["zero_fail"]
        nm_p = grp["near_miss"]
        n_use = sum(1 for r in zf_p if r["tier"] == "TIER_A_USEFUL_READY")
        n_res = sum(1 for r in zf_p if r["tier"] == "TIER_B1_SC_PASS_PC_RESCUE")
        n_pen = sum(1 for r in zf_p if r["tier"] == "TIER_C_0FAIL_SC_PASS_PENDING_PC")
        top = zf_p[0] if zf_p else None
        top_str = (
            f"`{top['alpha_id']}` {top['margin_bp']:.2f}bp (Sh={top['sharpe']:.2f}, SC={top['effective_sc']}, PC={top['pc']})"
            if top else "-"
        )
        lines.append(f"| **{p}** | {len(zf_p)} | {n_use} | {n_res} | {n_pen} | {len(nm_p)} | {top_str} |")

    lines.extend(["", "## 2. 已获取真实 PC 的 `0-FAIL` 因子清单（按 Margin 降序）", ""])
    lines.append("| Alpha ID | 金字塔 | Margin | Sh / Fit | TO | SC | PC | 标签 / 别名 | 分层 |")
    lines.append("|---|---|---:|---|---:|---:|---:|---|---|")
    for r in zero_fail_rows:
        if r["pc"] is not None:
            sc_s = f"{r['effective_sc']:.3f}" if r["effective_sc"] is not None else "-"
            tag_s = f"`{r['patched_tag']}` / `{r['patched_alias']}`" if r.get("patched_tag") else "-"
            lines.append(
                f"| `{r['alpha_id']}` | {r['primary_pyramid']} | {r['margin_bp']:.2f}bp | "
                f"{r['sharpe']:.2f} / {r['fitness']:.2f} | {r['turnover_pct']:.1f}% | {sc_s} | {r['pc']:.4f} | {tag_s} | {r['tier']} |"
            )

    lines.extend(["", "## 3. 各类别 Top 可优化近线因子（下轮 Stage 3–4 优先精修池，全量 499 条见 JSON）", ""])
    for p in PYR_ORDER:
        grp = by_pyramid.get(p)
        if not grp or not grp["near_miss"]:
            continue
        lines.append(f"### {p}（近线 `{len(grp['near_miss'])}` 条）")
        lines.append("| Alpha ID | Sh / Fit | Margin | TO | 失败项 | 设置 | 建议下轮优化动作 |")
        lines.append("|---|---|---:|---:|---|---|---|")
        for r in grp["near_miss"][:8]:
            fl = ",".join(r["fails"]) if r["fails"] else "PPA_ONLY"
            st = f"{str(r['neutralization'])[:4]} d={r['decay']} mt={r['maxTrade']}"
            lines.append(
                f"| `{r['alpha_id']}` | {r['sharpe']:.2f} / {r['fitness']:.2f} | {r['margin_bp']:.2f}bp | "
                f"{r['turnover_pct']:.1f}% | `{fl}` | `{st}` | {r['next_round_recipe']} |"
            )
        lines.append("")

    MD_OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {JSON_OUT} and {MD_OUT}")
    print("Summary:", json.dumps(payload["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
