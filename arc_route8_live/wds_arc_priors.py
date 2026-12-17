"""Huazige WebDataScope (D1-only) prior extraction for Route 8 ARC snapshots."""
from __future__ import annotations

from collections import defaultdict
import json
from pathlib import Path
from typing import Any

from wq_research_v2.config_loader import WDS_DATA_DIR, load_operators_config
from wq_research_v2.wds_adapter import build_d1_wds_ledger, compute_region_d1_gaps

ARC_REGIONS = ("USA", "EUR", "GLB", "ASI")
EXCLUDED_PILOT_DATASETS = frozenset({"techindi_model", "finnews_nlp_scores"})
RIC_BBID_MAPPING_DATASETS = frozenset({
    "other321",
    "other10",
    "news90",
    "model218",
    "shortinterest21",
    "analyst11",
    "analyst16",
    "fundamental88",
    "analyst95",
    "model255",
})
CROWDED_BENCHMARK_DATASETS = frozenset({"pv1"})
ALLOWED_ALL_WDS_NEUTS = frozenset({"STATISTICAL", "REVERSION_AND_MOMENTUM"})
REJECT_RISK_FLAGS = frozenset({"DISCRETE", "CONSTANT", "LOW_COVERAGE"})

ANCHOR_DATASETS = (
    "other635",
    "analyst10",
    "fundamental44",
    "model307",
    "model140",
    "model110",
    "news36",
    "model239",
    "risk60",
    "fundamental94",
    "model243",
    "other571",
    "fundamental86",
    "model252",
    "news59",
    "model38",
    "analyst69",
    "news17",
    "other296",
    "other696",
    "model257",
    "model244",
    "model242",
    "model36",
    "model31",
    "risk70",
    "institutions6",
    "analyst44",
    "news54",
    "pv106",
    "model26",
)


def _base_constraints() -> dict[str, Any]:
    ops_cfg: dict[str, Any] = {}
    try:
        ops_cfg = load_operators_config()
    except Exception:
        ops_cfg = {}

    bl = ops_cfg.get("blacklisted_datasets") or {}
    excluded: set[str] = set(EXCLUDED_PILOT_DATASETS) | set(RIC_BBID_MAPPING_DATASETS) | set(CROWDED_BENCHMARK_DATASETS)
    excluded.update(bl.get("global_jx79797") or [])
    for reg_list in (bl.get("recent_2y_missing_jx14975") or {}).values():
        excluded.update(reg_list or [])

    return {
        "excluded_datasets": sorted(excluded),
        "trap_field_patterns": list(ops_cfg.get("trap_field_patterns") or []),
        "known_fake_vector_datasets": sorted(ops_cfg.get("known_fake_vector_datasets") or []),
    }


def _recommend_all_neut(region_rows: dict[str, dict[str, Any]]) -> str:
    scores: dict[str, float] = {}
    for row in region_rows.values():
        for entry in (row.get("recommended_neutralizations") or []):
            neut = str(entry.get("neutralization") or "").upper()
            if neut in ALLOWED_ALL_WDS_NEUTS:
                scores[neut] = scores.get(neut, 0.0) + float(entry.get("sharpe_ratio") or 0.0)
    if not scores:
        return "STATISTICAL"
    return max(sorted(scores), key=lambda k: scores[k])


def build_wds_arc_priors(wds_data_dir: Path | None = None) -> dict[str, Any]:
    """Compile Huazige D1 multi-region dataset & field priors from WebDataScope-1.0.6/data."""
    src_dir = Path(wds_data_dir) if wds_data_dir is not None else Path(WDS_DATA_DIR)
    base = _base_constraints()
    excluded = set(base["excluded_datasets"])

    by_ds: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for reg in ARC_REGIONS:
        gap_report = compute_region_d1_gaps(reg, source_dir=src_dir)
        if gap_report.get("status") != "OK":
            continue
        for row in (gap_report.get("datasets") or []):
            ds_id = str(row.get("dataset_id") or "").strip()
            if not ds_id or ds_id in excluded:
                continue
            by_ds[ds_id][reg] = row

    sortable: list[tuple[Any, str, dict[str, Any]]] = []
    dataset_meta: dict[str, dict[str, Any]] = {}
    for ds_id, rmap in by_ds.items():
        if len(rmap) < 2:
            continue
        n_reg = len(rmap)
        greens = sum(1 for v in rmap.values() if v.get("dataset_grade") == "GREEN")
        blue_regs = sorted(r for r, v in rmap.items() if v.get("is_blue_ocean"))
        sweet_regs = sorted(r for r, v in rmap.items() if v.get("is_sweet_spot"))
        avg_sh = round(sum(float(v.get("sharpe_ratio") or 0.0) for v in rmap.values()) / n_reg, 4)
        avg_gap = round(sum(float(v.get("sharpe_gap_vs_mean") or 0.0) for v in rmap.values()) / n_reg, 4)
        avg_pr = round(sum(float(v.get("production_rate") or 0.0) for v in rmap.values()) / n_reg, 4)
        bs_count = sum(
            1 for v in rmap.values() if v.get("is_blue_ocean") or v.get("is_sweet_spot")
        )
        meta = {
            "regions": sorted(rmap.keys()),
            "green_regions": greens,
            "avg_sharpe": avg_sh,
            "avg_sharpe_gap": avg_gap,
            "avg_production_rate": avg_pr,
            "blue_ocean_regions": blue_regs,
            "sweet_spot_regions": sweet_regs,
            "recommended_all_neut": _recommend_all_neut(rmap),
        }
        dataset_meta[ds_id] = meta
        sort_key = (
            greens >= 2 and n_reg >= 3,
            avg_gap,
            bs_count,
            round(1.0 - avg_pr, 4),
            ds_id,
        )
        sortable.append((sort_key, ds_id, meta))

    sortable.sort(key=lambda item: item[0], reverse=True)
    ranked_datasets: list[str] = [ds_id for _, ds_id, _ in sortable]
    seen_ds = set(ranked_datasets)
    for ds_id in ANCHOR_DATASETS:
        if ds_id not in excluded and ds_id not in seen_ds:
            ranked_datasets.append(ds_id)
            seen_ds.add(ds_id)

    ledger = build_d1_wds_ledger(source_dir=src_dir, regions=list(ARC_REGIONS))
    by_field: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for entry in (ledger.get("exact_fields") or []):
        fid = str(entry.get("field") or "").strip()
        ds_id = str(entry.get("dataset") or "").strip()
        if not fid or ds_id in excluded:
            continue
        by_field[fid].append(entry)

    field_priors: dict[str, dict[str, Any]] = {}
    for fid, entries in by_field.items():
        tiers = [str(e.get("field_tier") or "T3") for e in entries]
        best_tier = min(tiers)
        flags = sorted({str(fl) for e in entries for fl in (e.get("risk_flags") or [])})
        reject = best_tier == "T4" or bool(set(flags) & REJECT_RISK_FLAGS)
        if best_tier not in ("T1", "T2") and not reject:
            continue
        shs = [float(e["sharpe"]) for e in entries if isinstance(e.get("sharpe"), (int, float))]
        covs = [
            float(e["coverage_recent_mean"])
            for e in entries
            if isinstance(e.get("coverage_recent_mean"), (int, float))
        ]
        field_priors[fid] = {
            "dataset": str(entries[0].get("dataset") or ""),
            "best_tier": best_tier,
            "wds_regions": sorted({str(e.get("region") or "") for e in entries if e.get("region")}),
            "avg_sharpe": round(sum(shs) / len(shs), 4) if shs else 0.0,
            "min_coverage_recent": round(min(covs), 4) if covs else 0.0,
            "risk_flags": flags,
            "reject": reject,
        }

    return {
        "source": "WebDataScope-1.0.6/data",
        "regions": list(ARC_REGIONS),
        "ranked_datasets": ranked_datasets,
        "dataset_meta": dataset_meta,
        "field_priors": field_priors,
        "trap_field_patterns": base["trap_field_patterns"],
        "known_fake_vector_datasets": base["known_fake_vector_datasets"],
        "excluded_datasets": base["excluded_datasets"],
    }


def write_wds_arc_priors(priors: dict[str, Any], output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(priors, ensure_ascii=False, indent=2), encoding="utf-8")
    return output_path


def load_wds_arc_priors(path: Path | None = None) -> dict[str, Any]:
    """Load precompiled WDS priors JSON, or return safe fallback constraints if absent."""
    if path is not None and Path(path).is_file():
        return json.loads(Path(path).read_text(encoding="utf-8"))
    base = _base_constraints()
    return {
        "source": "fallback",
        "regions": list(ARC_REGIONS),
        "ranked_datasets": [],
        "dataset_meta": {},
        "field_priors": {},
        "trap_field_patterns": base["trap_field_patterns"],
        "known_fake_vector_datasets": base["known_fake_vector_datasets"],
        "excluded_datasets": base["excluded_datasets"],
    }
