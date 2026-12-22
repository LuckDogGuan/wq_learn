#!/usr/bin/env python3
"""Read-only aggregator of historical backtest & run results by (Region, Category).

Produces compact per-region evidence packets under `.scratch/region_evidence/<REGION>.json`
for supplementing `docs/整理与研究/因子研究经验/地区研究/` (excluding CHN per hard policy).

Sources (all read-only):
1. `docs/整理与研究/因子研究经验/全局覆盖/*.csv` (地区类别统计, 地区类别失败项, 单轴父子证据,
   配置分布, 候选改善线索, 地区类别算子)
2. `docs/agents/OPTIMIZATION_LEDGER.json` (EFF / INEFF controlled cases)
3. `data/synced_guangzhou/screen_*.csv` & `field_scoreboard.json`
4. `docs/agy_os_autopilot/*.json` (wave/refinement results where region/metrics exist)
5. `data/alphaforge_v4_runs/*.json` / `*.jsonl` (real run results; excludes pytest fixtures)

Deduplication:
- Deduplicates alpha records by `alpha_id` (and fallback normalized `region|universe|expression`)
  so the same Alpha across multiple snapshots is counted ONCE.
- Permanently excludes `CHN` (`EXCLUDED_REGIONS = {"CHN"}`).
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
GLOBAL_COV_DIR = REPO_ROOT / "docs" / "整理与研究" / "因子研究经验" / "全局覆盖"
OPT_LEDGER_JSON = REPO_ROOT / "docs" / "agents" / "OPTIMIZATION_LEDGER.json"
SYNCED_GZ_DIR = REPO_ROOT / "data" / "synced_guangzhou"
AUTOPILOT_DIR = REPO_ROOT / "docs" / "agy_os_autopilot"
ALPHAFORGE_DIR = REPO_ROOT / "data" / "alphaforge_v4_runs"
DEFAULT_OUT_DIR = REPO_ROOT / ".scratch" / "region_evidence"

TARGET_REGIONS: tuple[str, ...] = (
    "EUR", "USA", "GLB", "GBR", "IND", "ASI", "DEU", "KOR", "HKG", "AMR",
)
EXCLUDED_REGIONS: frozenset[str] = frozenset({"CHN"})
REGION_TOKEN_RE = re.compile(r"\b(EUR|USA|GLB|GBR|IND|ASI|DEU|KOR|HKG|AMR|CHN)\b")
CATEGORY_TOKEN_RE = re.compile(
    r"\b(fundamental|analyst|earnings|model|news|sentiment|option|pv|price_volume|"
    r"risk|shortinterest|short_interest|insiders|institutions|imbalance|macro|"
    r"other|broker|socialmedia|esg)\b",
    re.I,
)
TEST_FIXTURE_RE = re.compile(r"(?:^|[/\\])(?:test_|arc-checkpoint-rerun|pytest)", re.I)


def _safe_float(val: Any) -> float | None:
    if val is None or val == "":
        return None
    try:
        return float(val)
    except (ValueError, TypeError):
        return None


def _norm_region(val: Any) -> str | None:
    s = str(val or "").strip().upper()
    if s in EXCLUDED_REGIONS:
        return None
    if s in TARGET_REGIONS:
        return s
    m = REGION_TOKEN_RE.search(s)
    if m and m.group(1) not in EXCLUDED_REGIONS:
        return m.group(1)
    return None


def _norm_category(val: Any) -> str:
    s = str(val or "").strip().lower()
    if not s:
        return "general"
    m = CATEGORY_TOKEN_RE.search(s)
    if m:
        tok = m.group(1).lower()
        if tok == "price_volume":
            return "pv"
        if tok == "short_interest":
            return "shortinterest"
        return tok
    return re.sub(r"[^a-z0-9_]+", "_", s).strip("_") or "general"


def _read_csv_rows(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def load_optimization_ledger(ledger_path: Path = OPT_LEDGER_JSON) -> dict[str, dict[str, list[dict[str, Any]]]]:
    """Return region -> {'eff': [...], 'ineff': [...]} excluding CHN."""
    out: dict[str, dict[str, list[dict[str, Any]]]] = {
        r: {"eff": [], "ineff": []} for r in TARGET_REGIONS
    }
    if not ledger_path.is_file():
        return out
    data = json.loads(ledger_path.read_text(encoding="utf-8"))
    for bucket, key, rule_field in (
        ("eff", "effective_cases", "reusable_rule"),
        ("ineff", "ineffective_cases", "root_cause_and_ban"),
    ):
        for case in data.get(key) or []:
            rd = str(case.get("region_dataset") or "")
            regions = [r for r in dict.fromkeys(REGION_TOKEN_RE.findall(rd.upper())) if r not in EXCLUDED_REGIONS]
            if not regions:
                continue
            cat = _norm_category(rd)
            compact = {
                "case_id": case.get("case_id", ""),
                "region_dataset": rd[:120],
                "category": cat,
                "controlled_change": str(case.get("controlled_change") or "")[:240],
                "metric_delta": str(case.get("metric_delta") or "")[:200],
                "takeaway": str(case.get(rule_field) or "")[:240],
            }
            for reg in regions:
                if reg in out:
                    out[reg][bucket].append(compact)
    return out


def aggregate_global_coverage(cov_dir: Path = GLOBAL_COV_DIR) -> dict[str, dict[str, Any]]:
    """Aggregate CSV tables under 全局覆盖/ by Region (excluding CHN)."""
    regions: dict[str, dict[str, Any]] = {
        r: {
            "category_stats": defaultdict(lambda: {"parsed": 0, "quick": 0, "full": 0, "sh08": 0, "sh125": 0, "double2": 0, "universes": set()}),
            "full_failures_by_cat": defaultdict(Counter),
            "full_failures_total": Counter(),
            "settings_dist": defaultdict(Counter),
            "single_axis_pairs": {"total": 0, "improved": 0, "worsened": 0, "by_axis": Counter(), "top_examples": []},
            "top_candidates": [],
        }
        for r in TARGET_REGIONS
    }

    # 1. 地区类别统计.csv
    for row in _read_csv_rows(cov_dir / "地区类别统计.csv"):
        reg = _norm_region(row.get("region"))
        if not reg:
            continue
        cat = _norm_category(row.get("category"))
        st = regions[reg]["category_stats"][cat]
        for k in ("parsed", "quick", "full", "sh08", "sh125", "double2"):
            st[k] += int(float(row.get(k) or 0))
        if row.get("universe"):
            st["universes"].add(row["universe"])

    # 2. 地区类别失败项.csv
    for row in _read_csv_rows(cov_dir / "地区类别失败项.csv"):
        reg = _norm_region(row.get("region"))
        if not reg:
            continue
        cat = _norm_category(row.get("category"))
        fail = str(row.get("failure") or "").strip()
        cnt = int(float(row.get("full_fail_count") or 0))
        if fail and cnt > 0:
            regions[reg]["full_failures_by_cat"][cat][fail] += cnt
            regions[reg]["full_failures_total"][fail] += cnt

    # 3. 配置分布.csv
    for row in _read_csv_rows(cov_dir / "配置分布.csv"):
        reg = _norm_region(row.get("region"))
        if not reg:
            continue
        setting = str(row.get("setting") or "").strip()
        val = str(row.get("value") or "").strip()
        cnt = int(float(row.get("main_observed") or 0))
        if setting and val and cnt > 0:
            regions[reg]["settings_dist"][setting][val] += cnt

    # 4. 单轴父子证据.csv
    for row in _read_csv_rows(cov_dir / "单轴父子证据.csv"):
        reg = _norm_region(row.get("region"))
        if not reg:
            continue
        sa = regions[reg]["single_axis_pairs"]
        sa["total"] += 1
        axis = str(row.get("declared_axis") or row.get("changed_settings") or "expression").strip()[:60]
        sa["by_axis"][axis] += 1
        sh_b = _safe_float(row.get("sharpe_before"))
        sh_a = _safe_float(row.get("sharpe_after"))
        if sh_b is not None and sh_a is not None:
            delta = sh_a - sh_b
            if delta >= 0.05:
                sa["improved"] += 1
            elif delta <= -0.05:
                sa["worsened"] += 1
            if abs(delta) >= 0.15 and len(sa["top_examples"]) < 25:
                sa["top_examples"].append({
                    "parent": row.get("parent", ""),
                    "child": row.get("child", ""),
                    "universe": row.get("universe", ""),
                    "axis": axis,
                    "sharpe_before": round(sh_b, 3),
                    "sharpe_after": round(sh_a, 3),
                    "delta": round(delta, 3),
                })

    # 5. 候选改善线索.csv (deduped by alpha_id)
    seen_alpha: set[str] = set()
    for row in _read_csv_rows(cov_dir / "候选改善线索.csv"):
        reg = _norm_region(row.get("region"))
        if not reg:
            continue
        aid = str(row.get("alpha_id") or "").strip()
        if not aid or aid in seen_alpha:
            continue
        seen_alpha.add(aid)
        sh = _safe_float(row.get("sharpe")) or 0.0
        fit = _safe_float(row.get("fitness")) or 0.0
        mgn = _safe_float(row.get("margin")) or 0.0
        tvr = _safe_float(row.get("turnover"))
        regions[reg]["top_candidates"].append({
            "alpha_id": aid,
            "universe": row.get("universe", ""),
            "dataset_id": row.get("dataset_id", ""),
            "category": _norm_category(row.get("dataset_id") or ""),
            "sharpe": round(sh, 3),
            "fitness": round(fit, 3),
            "margin": round(mgn, 6),
            "turnover": round(tvr, 4) if tvr is not None else None,
        })

    for reg in TARGET_REGIONS:
        regions[reg]["top_candidates"].sort(
            key=lambda x: (x["sharpe"] >= 2.0 and x["fitness"] >= 2.0, x["fitness"], x["sharpe"]),
            reverse=True,
        )
        regions[reg]["top_candidates"] = regions[reg]["top_candidates"][:30]

    return regions


def aggregate_extra_run_sources(
    synced_dir: Path = SYNCED_GZ_DIR,
    alphaforge_dir: Path = ALPHAFORGE_DIR,
) -> dict[str, dict[str, Any]]:
    """Mine deduped summary counts from synced_guangzhou & alphaforge_v4_runs (read-only)."""
    out: dict[str, dict[str, Any]] = {
        r: {"synced_screen_unique_alphas": 0, "synced_sh125": 0, "synced_double2": 0, "alphaforge_runs": 0, "alphaforge_sh125": 0}
        for r in TARGET_REGIONS
    }
    seen_screen_ids: set[str] = set()

    if synced_dir.is_dir():
        for csv_path in sorted(synced_dir.rglob("screen_*.csv")):
            if TEST_FIXTURE_RE.search(csv_path.relative_to(synced_dir).as_posix()):
                continue
            fname_reg = _norm_region(csv_path.stem.replace("screen_", ""))
            for row in _read_csv_rows(csv_path):
                reg = _norm_region(row.get("region") or fname_reg)
                if not reg:
                    continue
                aid = str(row.get("alpha_id") or row.get("id") or "").strip()
                expr = str(row.get("expression") or row.get("regular") or "").strip()
                dedup_key = aid or f"{reg}|{row.get('universe','')}|{expr}"
                if not dedup_key or dedup_key in seen_screen_ids:
                    continue
                seen_screen_ids.add(dedup_key)
                out[reg]["synced_screen_unique_alphas"] += 1
                sh = _safe_float(row.get("sharpe")) or 0.0
                fit = _safe_float(row.get("fitness")) or 0.0
                if sh >= 1.25:
                    out[reg]["synced_sh125"] += 1
                if sh >= 2.0 and fit >= 2.0:
                    out[reg]["synced_double2"] += 1

    seen_af_ids: set[str] = set()
    if alphaforge_dir.is_dir():
        for jp in sorted(alphaforge_dir.rglob("*.jsonl")):
            if TEST_FIXTURE_RE.search(jp.relative_to(alphaforge_dir).as_posix()):
                continue
            for line in jp.read_text(encoding="utf-8", errors="replace").splitlines():
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if not isinstance(obj, dict):
                    continue
                reg = _norm_region(obj.get("region") or (obj.get("settings") or {}).get("region") or jp.parent.name)
                if not reg:
                    continue
                aid = str(obj.get("alpha_id") or obj.get("id") or "").strip()
                key = aid or f"{jp.name}:{obj.get('expression','')[:80]}"
                if key in seen_af_ids:
                    continue
                seen_af_ids.add(key)
                out[reg]["alphaforge_runs"] += 1
                sh = _safe_float(obj.get("sharpe") or (obj.get("is") or {}).get("sharpe")) or 0.0
                if sh >= 1.25:
                    out[reg]["alphaforge_sh125"] += 1

    return out


def build_all_region_packets(
    *,
    out_dir: Path = DEFAULT_OUT_DIR,
    cov_dir: Path = GLOBAL_COV_DIR,
    ledger_path: Path = OPT_LEDGER_JSON,
    synced_dir: Path = SYNCED_GZ_DIR,
    alphaforge_dir: Path = ALPHAFORGE_DIR,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    ledger = load_optimization_ledger(ledger_path)
    cov = aggregate_global_coverage(cov_dir)
    extra = aggregate_extra_run_sources(synced_dir, alphaforge_dir)

    overview: dict[str, Any] = {"excluded_regions": sorted(EXCLUDED_REGIONS), "regions": {}}
    for reg in TARGET_REGIONS:
        c = cov[reg]
        cat_stats_clean: dict[str, Any] = {}
        for cat, st in sorted(c["category_stats"].items()):
            cat_stats_clean[cat] = {
                "parsed": st["parsed"],
                "quick": st["quick"],
                "full": st["full"],
                "sh08": st["sh08"],
                "sh125": st["sh125"],
                "double2": st["double2"],
                "universes": sorted(st["universes"]),
                "top_full_failures": dict(c["full_failures_by_cat"][cat].most_common(6)),
            }

        packet = {
            "region": reg,
            "sources": [
                "docs/整理与研究/因子研究经验/全局覆盖/*.csv",
                "docs/agents/OPTIMIZATION_LEDGER.json",
                "data/synced_guangzhou/screen_*.csv",
                "data/alphaforge_v4_runs/*.jsonl",
            ],
            "extra_run_summary": extra[reg],
            "full_failures_top12": dict(c["full_failures_total"].most_common(12)),
            "settings_distribution": {k: dict(v.most_common(8)) for k, v in sorted(c["settings_dist"].items())},
            "single_axis_pairs": {
                "total": c["single_axis_pairs"]["total"],
                "improved_ge_005": c["single_axis_pairs"]["improved"],
                "worsened_le_neg005": c["single_axis_pairs"]["worsened"],
                "top_axes": dict(c["single_axis_pairs"]["by_axis"].most_common(10)),
                "top_examples": c["single_axis_pairs"]["top_examples"][:15],
            },
            "optimization_ledger": {
                "eff_count": len(ledger[reg]["eff"]),
                "ineff_count": len(ledger[reg]["ineff"]),
                "eff_cases": ledger[reg]["eff"],
                "ineff_cases": ledger[reg]["ineff"],
            },
            "category_stats": cat_stats_clean,
            "top_candidates": c["top_candidates"][:20],
        }
        (out_dir / f"{reg}.json").write_text(json.dumps(packet, ensure_ascii=False, indent=2), encoding="utf-8")
        overview["regions"][reg] = {
            "categories": len(cat_stats_clean),
            "eff_cases": len(ledger[reg]["eff"]),
            "ineff_cases": len(ledger[reg]["ineff"]),
            "single_axis_pairs": c["single_axis_pairs"]["total"],
            "full_failure_events": sum(c["full_failures_total"].values()),
            "synced_unique_alphas": extra[reg]["synced_screen_unique_alphas"],
            "alphaforge_runs": extra[reg]["alphaforge_runs"],
        }

    (out_dir / "ALL_OVERVIEW.json").write_text(json.dumps(overview, ensure_ascii=False, indent=2), encoding="utf-8")
    return overview


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Aggregate historical backtest evidence by Region/Category (excluding CHN).")
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    args = ap.parse_args(argv)
    overview = build_all_region_packets(out_dir=args.out_dir)
    print(json.dumps(overview, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
