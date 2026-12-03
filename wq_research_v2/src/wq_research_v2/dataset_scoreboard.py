"""Region x Category Dataset Scoreboard & 200-Simulation Blacklist Gate.

User-mandated rule (2026-12-02):
- Track GOOD datasets and BAD datasets separately by `(region, category, universe, dataset_id)`.
- Use unbiased blind Stage-1/2 QUICK samples only (Stage-3 secondary refinements counted separately).
- If a dataset fails to produce valid signal after >= 200 blind Stage-1/2 simulations
  (`hits_ge_125 == 0` and `hits_ge_080 / blind_samples < 0.02`), permanently BLACKLIST it
  for that `(region, category, universe)` coordinate.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable

from wq_research_v2.route1_dual_ring import is_blind_stage12_task

BLACKLIST_MIN_SAMPLES = 200
EARLY_STOP_MIN_SAMPLES = 48


def classify_dataset(
    *,
    blind_samples: int,
    hits_ge_080: int,
    hits_ge_125: int,
    max_sharpe: float | None,
    blacklist_min_samples: int = BLACKLIST_MIN_SAMPLES,
    early_stop_min_samples: int = EARLY_STOP_MIN_SAMPLES,
) -> str:
    """Classify a dataset at a specific (region, category, universe) coordinate."""
    rate_08 = (hits_ge_080 / float(blind_samples)) if blind_samples > 0 else 0.0
    max_sh = float(max_sharpe) if max_sharpe is not None else -99.0

    if hits_ge_125 >= 1 or (blind_samples >= early_stop_min_samples and rate_08 >= 0.05 and max_sh >= 0.90):
        return "GOOD_DATASET"
    if blind_samples >= blacklist_min_samples and hits_ge_125 == 0 and rate_08 < 0.02:
        return "BLACKLISTED_DATASET"
    if blind_samples >= early_stop_min_samples and hits_ge_125 == 0 and rate_08 < 0.02:
        return "WEAK_EARLY_STOPPED"
    return "EXPLORING"


def build_dataset_scoreboard(
    task_rows: Iterable[dict[str, Any]],
    dataset_category_map: dict[tuple[str, str], str] | dict[str, str],
    *,
    updated_at: str = "",
    blacklist_min_samples: int = BLACKLIST_MIN_SAMPLES,
) -> dict[str, Any]:
    """Aggregate SQLite task rows into a Region -> Category -> Status dataset scoreboard."""
    agg: dict[tuple[str, str, str, str], dict[str, Any]] = {}

    for row in task_rows:
        reg = str(row.get("region") or "").upper()
        uni = str(row.get("universe") or "").upper()
        ds = str(row.get("dataset_id") or "").strip()
        if not reg or not ds:
            continue
        cat = (
            dataset_category_map.get((reg, ds))
            if isinstance(next(iter(dataset_category_map.keys()), None), tuple)
            else None
        ) or dataset_category_map.get(ds) or str(row.get("category_id") or "unknown").lower()

        key = (reg, cat, uni, ds)
        rec = agg.setdefault(
            key,
            {
                "region": reg,
                "category": cat,
                "universe": uni,
                "dataset_id": ds,
                "blind_samples": 0,
                "hits_ge_080": 0,
                "hits_ge_125": 0,
                "hits_both": 0,
                "max_sharpe": None,
                "max_2y": None,
                "stage3_full_samples": 0,
            },
        )

        status = str(row.get("status") or "")
        mode = str(row.get("simulation_mode") or "")
        bid = str(row.get("batch_id") or "")
        expr = str(row.get("expression") or "")
        sh = row.get("sharpe")
        fit = row.get("fitness")
        sh2y = row.get("sharpe_2y")

        if status == "COMPLETED_QUICK" and is_blind_stage12_task(bid, mode, expr):
            rec["blind_samples"] += 1
            if sh is not None:
                sh_f = float(sh)
                if sh_f >= 0.80:
                    rec["hits_ge_080"] += 1
                if sh_f >= 1.25:
                    rec["hits_ge_125"] += 1
                    if fit is not None and float(fit) >= 0.75:
                        rec["hits_both"] += 1
                if rec["max_sharpe"] is None or sh_f > rec["max_sharpe"]:
                    rec["max_sharpe"] = round(sh_f, 2)
            if sh2y is not None:
                y2_f = float(sh2y)
                if rec["max_2y"] is None or y2_f > rec["max_2y"]:
                    rec["max_2y"] = round(y2_f, 2)
        elif status == "COMPLETED_FULL":
            rec["stage3_full_samples"] += 1

    by_region: dict[str, dict[str, dict[str, list[dict[str, Any]]]]] = {}
    totals = {"GOOD_DATASET": 0, "BLACKLISTED_DATASET": 0, "WEAK_EARLY_STOPPED": 0, "EXPLORING": 0}

    for rec in agg.values():
        if rec["blind_samples"] == 0 and rec["stage3_full_samples"] == 0:
            continue
        verdict = classify_dataset(
            blind_samples=rec["blind_samples"],
            hits_ge_080=rec["hits_ge_080"],
            hits_ge_125=rec["hits_ge_125"],
            max_sharpe=rec["max_sharpe"],
            blacklist_min_samples=blacklist_min_samples,
        )
        rec["status"] = verdict
        rec["hit_rate_080_pct"] = round(100.0 * rec["hits_ge_080"] / rec["blind_samples"], 2) if rec["blind_samples"] else 0.0
        rec["hit_rate_125_pct"] = round(100.0 * rec["hits_ge_125"] / rec["blind_samples"], 2) if rec["blind_samples"] else 0.0
        totals[verdict] += 1

        reg_bucket = by_region.setdefault(rec["region"], {})
        cat_bucket = reg_bucket.setdefault(
            rec["category"],
            {"GOOD_DATASET": [], "BLACKLISTED_DATASET": [], "WEAK_EARLY_STOPPED": [], "EXPLORING": []},
        )
        cat_bucket[verdict].append(rec)

    # Sort entries cleanly
    for reg_bucket in by_region.values():
        for cat_bucket in reg_bucket.values():
            cat_bucket["GOOD_DATASET"].sort(key=lambda r: (-r["hits_ge_125"], -r["hit_rate_080_pct"], -(r["max_sharpe"] or -9)))
            cat_bucket["BLACKLISTED_DATASET"].sort(key=lambda r: (-r["blind_samples"], r["dataset_id"]))
            cat_bucket["WEAK_EARLY_STOPPED"].sort(key=lambda r: (-r["blind_samples"], r["dataset_id"]))
            cat_bucket["EXPLORING"].sort(key=lambda r: (-(r["max_sharpe"] or -9), -r["blind_samples"]))

    return {
        "schema_version": "dataset_scoreboard_by_region_category_v1",
        "updated_at": updated_at,
        "rules": {
            "granularity": "(region, category, universe, dataset_id)",
            "blind_stage12_only": True,
            "blacklist_min_samples": blacklist_min_samples,
            "blacklist_condition": f"blind_samples >= {blacklist_min_samples} AND hits_ge_125 == 0 AND (hits_ge_080 / blind_samples) < 2%",
            "good_condition": "hits_ge_125 >= 1 OR (blind_samples >= 48 AND hit_rate_080 >= 5% AND max_sharpe >= 0.90)",
            "weak_early_stop_condition": f"48 <= blind_samples < {blacklist_min_samples} AND hits_ge_125 == 0 AND hit_rate_080 < 2%",
        },
        "summary_counts": totals,
        "regions": dict(sorted(by_region.items())),
    }


def is_dataset_blacklisted(
    scoreboard: dict[str, Any],
    *,
    region: str,
    category: str | None,
    dataset_id: str,
    universe: str | None = None,
) -> bool:
    """Return True if dataset is permanently blacklisted at this (region, category[, universe])."""
    reg_bucket = (scoreboard.get("regions") or {}).get(region.upper(), {})
    cats_to_check = [category.lower()] if category else list(reg_bucket.keys())
    for cat in cats_to_check:
        for entry in (reg_bucket.get(cat) or {}).get("BLACKLISTED_DATASET", []):
            if entry.get("dataset_id") != dataset_id:
                continue
            if universe is None or entry.get("universe") == universe.upper():
                return True
    return False


def render_dataset_scoreboard_markdown(scoreboard: dict[str, Any]) -> str:
    lines: list[str] = [
        "# 分地区 × 分品类 数据集好坏统计与 200 次拉黑榜单",
        "",
        f"- 更新时间：`{scoreboard.get('updated_at', '')}`",
        f"- 统计口径：仅计**纯一二阶段盲筛 `QUICK`**（严禁混入 Stage-3 二次精修）；按 `(region, category, universe, dataset_id)` 严格隔离。",
        f"- **拉黑铁律**：同 `(地区, 类别, Universe)` 下盲筛满 **`{scoreboard['rules']['blacklist_min_samples']}` 次**仍 `0` 条 `≥1.25` 且 `≥0.80` 命中率 `< 2%` → 永久标 **`BLACKLISTED_DATASET`** 拉黑禁发。",
        f"- **全库汇总**：好数据集 `{scoreboard['summary_counts']['GOOD_DATASET']}` ｜ **已永久拉黑（≥200次）`{scoreboard['summary_counts']['BLACKLISTED_DATASET']}`** ｜ 弱集早停观察（48–199次）`{scoreboard['summary_counts']['WEAK_EARLY_STOPPED']}` ｜ 探索中 `{scoreboard['summary_counts']['EXPLORING']}`",
        "",
    ]
    for reg, cats in (scoreboard.get("regions") or {}).items():
        lines.append(f"## 地区：{reg}")
        lines.append("")
        for cat in sorted(cats.keys()):
            bucket = cats[cat]
            g_n = len(bucket["GOOD_DATASET"])
            b_n = len(bucket["BLACKLISTED_DATASET"])
            w_n = len(bucket["WEAK_EARLY_STOPPED"])
            e_n = len(bucket["EXPLORING"])
            lines.append(f"### `{reg} / {cat}`（好 `{g_n}` · 拉黑 `{b_n}` · 早停弱集 `{w_n}` · 探索中 `{e_n}`）")
            lines.append("")
            lines.append("| 状态 | 数据集 | Universe | 盲筛样本 | ≥0.80 (率) | ≥1.25 (率) | 最高 Sh | 最高 2Y | Stage3 FULL |")
            lines.append("| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |")
            for status_key, badge in [
                ("GOOD_DATASET", "🟢 GOOD"),
                ("BLACKLISTED_DATASET", "⛔ BLACKLISTED"),
                ("WEAK_EARLY_STOPPED", "🟡 WEAK(<200)"),
                ("EXPLORING", "⚪ EXPLORING"),
            ]:
                for r in bucket[status_key]:
                    lines.append(
                        f"| {badge} | `{r['dataset_id']}` | `{r['universe']}` | {r['blind_samples']} | "
                        f"{r['hits_ge_080']} ({r['hit_rate_080_pct']:.1f}%) | "
                        f"{r['hits_ge_125']} ({r['hit_rate_125_pct']:.1f}%) | "
                        f"{r['max_sharpe'] if r['max_sharpe'] is not None else '-'} | "
                        f"{r['max_2y'] if r['max_2y'] is not None else '-'} | {r['stage3_full_samples']} |"
                    )
            lines.append("")
    return "\n".join(lines)


def save_dataset_scoreboard(scoreboard: dict[str, Any], json_path: Path, md_path: Path) -> None:
    json_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(scoreboard, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    md_path.write_text(render_dataset_scoreboard_markdown(scoreboard), encoding="utf-8")
