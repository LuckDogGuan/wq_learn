#!/usr/bin/env python3
"""Build a controlled-variable Stage-3 FULL optimization sprint for 5.1x GLB/TOPDIV3000 global_seasonal_model seeds.

Strictly single-dataset (global_seasonal_model -> preserves 3.0x Theme + 1.3x Model Pyramid = 5.1x MATCHES_THEMES),
delay=1, maxTrade=ON, Gold-81 validated, Decision #3 compliant (no + / * / trade_when).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "wq_research_v2" / "src"))

from wq_research_v2.expr_validator import ExprValidator

REGION = "GLB"
UNIVERSE = "TOPDIV3000"
DATASET = "global_seasonal_model"
JOB_ID = "THEME-S3-GSM-OPT-R1"

F_MQ60_P2 = "analyst_monthquarter_60d_5bucket_prob_label_2"         # 6XZ19OqY (Sh 1.53, Fit 1.24, 2Y 1.68)
F_MQ120_P3 = "analyst_monthquarter_120d_5bucket_prob_label_3"       # 783QXXW8 (Sh 1.46, Fit 1.16, 2Y 1.60)
F_MQ120_S3 = "analyst_monthquarter_120d_return_quantile5_score3"    # e7NKrb1l (Sh 1.46, Fit 1.16, 2Y 1.62)
F_MQ60_S2 = "analyst_monthquarter_60d_return_quantile5_score2"      # 9q8KVpmK (Sh 1.54 QUICK)
F_CAL60_S1 = "analyst_calendar_60d_return_quantile5_score1"         # qMOkvzO2 (Sh 1.51 QUICK)


def _base_settings(**overrides) -> dict:
    cfg = {
        "instrumentType": "EQUITY",
        "region": REGION,
        "universe": UNIVERSE,
        "delay": 1,
        "neutralization": "SUBINDUSTRY",
        "decay": 5,
        "maxTrade": "ON",
        "truncation": 0.06,
        "pasteurization": "ON",
        "unitHandling": "VERIFY",
        "nanHandling": "OFF",
        "language": "FASTEXPR",
        "visualization": False,
        "simulationMode": "FULL",
        "testPeriod": "P0Y0M",
    }
    cfg.update(overrides)
    return cfg


def build_gsm_s3_variants() -> list[tuple[str, dict, dict]]:
    """Return 32 controlled-variable FULL variants grouped by settings (4 per batch = 8 batches)."""
    base_e = f"group_neutralize(ts_decay_linear(ts_backfill({F_MQ60_P2}, 21), 10), subindustry)"
    e_120p3 = f"group_neutralize(ts_decay_linear(ts_backfill({F_MQ120_P3}, 21), 10), subindustry)"
    e_120s3 = f"group_zscore(ts_decay_linear(ts_backfill({F_MQ120_S3}, 21), 10), sector)"
    e_60s2 = f"group_neutralize(ts_decay_linear(ts_backfill({F_MQ60_S2}, 21), 10), subindustry)"
    e_cal60 = f"group_neutralize(ts_decay_linear(ts_backfill({F_CAL60_S1}, 21), 10), subindustry)"

    variants: list[tuple[str, dict, dict]] = []

    # Batch 0 (4 items): Neutralization sweep on 6XZ19OqY (COUNTRY, SECTOR, INDUSTRY, MARKET)
    for neut in ("COUNTRY", "SECTOR", "INDUSTRY", "MARKET"):
        variants.append((
            base_e,
            _base_settings(neutralization=neut, decay=5),
            {"primary_field_id": F_MQ60_P2, "parent_baseline_alpha_id": "6XZ19OqY",
             "single_changed_axis": f"neutralization={neut}", "template_id": f"GSM_S3_NEUT_{neut}"},
        ))

    # Batch 1 (4 items): Risk-factor neutralizations + COUNTRY on top siblings (783QXXW8, e7NKrb1l)
    variants.append((
        base_e, _base_settings(neutralization="CROWDING", decay=5),
        {"primary_field_id": F_MQ60_P2, "parent_baseline_alpha_id": "6XZ19OqY",
         "single_changed_axis": "neutralization=CROWDING", "template_id": "GSM_S3_NEUT_CROWDING"},
    ))
    variants.append((
        base_e, _base_settings(neutralization="SLOW", decay=5),
        {"primary_field_id": F_MQ60_P2, "parent_baseline_alpha_id": "6XZ19OqY",
         "single_changed_axis": "neutralization=SLOW", "template_id": "GSM_S3_NEUT_SLOW"},
    ))
    variants.append((
        e_120p3, _base_settings(neutralization="COUNTRY", decay=5),
        {"primary_field_id": F_MQ120_P3, "parent_baseline_alpha_id": "783QXXW8",
         "single_changed_axis": "neutralization=COUNTRY", "template_id": "GSM_S3_120P3_COUNTRY"},
    ))
    variants.append((
        e_120s3, _base_settings(neutralization="COUNTRY", decay=5),
        {"primary_field_id": F_MQ120_S3, "parent_baseline_alpha_id": "e7NKrb1l",
         "single_changed_axis": "neutralization=COUNTRY", "template_id": "GSM_S3_120S3_COUNTRY"},
    ))

    # Batch 2 (4 items): Decay & truncation axis on 6XZ19OqY
    for decay_v, trunc_v, tag in (
        (0, 0.06, "DEC0_T06"),
        (10, 0.06, "DEC10_T06"),
        (5, 0.04, "DEC5_T04"),
        (5, 0.08, "DEC5_T08"),
    ):
        variants.append((
            base_e, _base_settings(neutralization="SUBINDUSTRY", decay=decay_v, truncation=trunc_v),
            {"primary_field_id": F_MQ60_P2, "parent_baseline_alpha_id": "6XZ19OqY",
             "single_changed_axis": f"decay={decay_v},trunc={trunc_v}", "template_id": f"GSM_S3_{tag}"},
        ))

    # Batch 3 (4 items): Country-level & rank cross-sectional transforms on F_MQ60_P2 (targets GLB_EMEA + sub-universe)
    for expr, axis, tag in (
        (f"group_zscore(ts_decay_linear(ts_backfill({F_MQ60_P2}, 21), 10), country)", "group=country_zscore", "GSM_S3_GZ_CTRY"),
        (f"group_rank(ts_decay_linear(ts_backfill({F_MQ60_P2}, 21), 10), country)", "group=country_rank", "GSM_S3_GR_CTRY"),
        (f"group_rank(ts_decay_linear(ts_backfill({F_MQ60_P2}, 21), 10), subindustry)", "op=group_rank_sub", "GSM_S3_GR_SUB"),
        (f"rank(ts_decay_linear(ts_backfill({F_MQ60_P2}, 21), 10))", "op=global_rank", "GSM_S3_RANK"),
    ):
        variants.append((
            expr, _base_settings(neutralization="SUBINDUSTRY", decay=5),
            {"primary_field_id": F_MQ60_P2, "parent_baseline_alpha_id": "6XZ19OqY",
             "single_changed_axis": axis, "template_id": tag},
        ))

    # Batch 4 (4 items): Window & tail/winsorize transforms on F_MQ60_P2
    for expr, axis, tag in (
        (f"group_neutralize(ts_decay_linear(ts_backfill({F_MQ60_P2}, 21), 5), subindustry)", "ts_decay=5", "GSM_S3_TD5"),
        (f"group_neutralize(ts_decay_linear(ts_backfill({F_MQ60_P2}, 21), 20), subindustry)", "ts_decay=20", "GSM_S3_TD20"),
        (f"winsorize(group_neutralize(ts_decay_linear(ts_backfill({F_MQ60_P2}, 21), 10), subindustry), std=3)", "winsorize=3", "GSM_S3_WIN3"),
        (f"signed_power(group_neutralize(ts_decay_linear(ts_backfill({F_MQ60_P2}, 21), 10), subindustry), 0.5)", "signed_power=0.5", "GSM_S3_SP05"),
    ):
        variants.append((
            expr, _base_settings(neutralization="SUBINDUSTRY", decay=5),
            {"primary_field_id": F_MQ60_P2, "parent_baseline_alpha_id": "6XZ19OqY",
             "single_changed_axis": axis, "template_id": tag},
        ))

    # Batch 5 (4 items): Intra-dataset min(rank(A), rank(B)) fusion (100% global_seasonal_model -> keeps 5.1x!)
    for other_expr, other_tag in (
        (e_120p3, "120P3"),
        (e_120s3, "120S3"),
        (e_60s2, "60S2"),
        (e_cal60, "CAL60"),
    ):
        variants.append((
            f"min(rank({base_e}), rank({other_expr}))",
            _base_settings(neutralization="SUBINDUSTRY", decay=5),
            {"primary_field_id": F_MQ60_P2, "parent_baseline_alpha_id": "6XZ19OqY",
             "single_changed_axis": f"intra_min_fusion={other_tag}", "template_id": f"GSM_S3_MIN_{other_tag}"},
        ))

    # Batch 6 (4 items): Same intra-dataset min-fusion under COUNTRY neutralization (targets GLB_EMEA!)
    for other_expr, other_tag in (
        (e_120p3, "120P3"),
        (e_120s3, "120S3"),
        (e_60s2, "60S2"),
        (e_cal60, "CAL60"),
    ):
        variants.append((
            f"min(rank({base_e}), rank({other_expr}))",
            _base_settings(neutralization="COUNTRY", decay=5),
            {"primary_field_id": F_MQ60_P2, "parent_baseline_alpha_id": "6XZ19OqY",
             "single_changed_axis": f"intra_min_fusion={other_tag}+COUNTRY", "template_id": f"GSM_S3_MINC_{other_tag}"},
        ))

    # Batch 7 (4 items): Upper-tail confirmation reverse(min(rank(reverse(A)), rank(reverse(B)))) + SECTOR neut
    for other_expr, other_tag, neut in (
        (e_120p3, "120P3_SUB", "SUBINDUSTRY"),
        (e_120s3, "120S3_SUB", "SUBINDUSTRY"),
        (e_120p3, "120P3_SEC", "SECTOR"),
        (e_120s3, "120S3_CTRY", "COUNTRY"),
    ):
        variants.append((
            f"reverse(min(rank(reverse({base_e})), rank(reverse({other_expr}))))",
            _base_settings(neutralization=neut, decay=5),
            {"primary_field_id": F_MQ60_P2, "parent_baseline_alpha_id": "6XZ19OqY",
             "single_changed_axis": f"intra_max_fusion={other_tag}", "template_id": f"GSM_S3_MAX_{other_tag}"},
        ))

    return variants


def write_batches(out_dir: Path, job_id: str = JOB_ID) -> list[Path]:
    validator = ExprValidator()
    variants = build_gsm_s3_variants()
    out_dir.mkdir(parents=True, exist_ok=True)
    # Note: batches of 4 items sharing identical settings? Sim runner supports per-item settings_override!
    paths: list[Path] = []
    for idx in range(0, len(variants), 4):
        chunk = variants[idx:idx + 4]
        batch_id = f"{job_id}-{idx // 4:03d}"
        base_settings = chunk[0][1]
        items = []
        for expr, settings, meta in chunk:
            report = validator.validate(expr, settings)
            if not report.valid:
                raise ValueError(f"Invalid expression {expr}: {report.errors}")
            override = {k: v for k, v in settings.items() if base_settings.get(k) != v}
            item = {
                "expression": expr,
                "dataset_id": DATASET,
                "primary_field_id": meta["primary_field_id"],
                "template_id": meta["template_id"],
                "parent_baseline_alpha_id": meta["parent_baseline_alpha_id"],
                "single_changed_axis": meta["single_changed_axis"],
                "categories": ["model"],
                "category_count": 1,
                "expected_merged_multiplier": 5.1,
            }
            if override:
                item["settings_override"] = override
            items.append(item)
        path = out_dir / f"{batch_id}.json"
        payload = {
            "batch_id": batch_id,
            "queue_type": "NORMAL",
            "region": REGION,
            "universe": UNIVERSE,
            "delay": 1,
            "dataset_id": DATASET,
            "simulation_mode": "FULL",
            "settings": base_settings,
            "items": items,
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        paths.append(path)
    return paths


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=REPO_ROOT / "data" / "job_os" / "gsm_s3_sprint_r1")
    parser.add_argument("--job-id", default=JOB_ID)
    args = parser.parse_args(argv)
    paths = write_batches(args.out_dir, args.job_id)
    print(json.dumps({"job_id": args.job_id, "batches": len(paths), "items": len(paths) * 4, "out_dir": str(args.out_dir)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
