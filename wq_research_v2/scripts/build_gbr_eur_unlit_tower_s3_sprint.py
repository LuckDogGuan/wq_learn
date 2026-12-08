#!/usr/bin/env python3
"""Build highest-priority Stage-3/4 FULL optimization sprints for UNLIT EUR & GBR D1 pyramid towers.

Strictly obeys AGENTS.md guardrails:
- D1-Only (delay == 1), RA/ATOM FULL (never PPA), maxTrade="ON"
- Decision #3: ZERO + / * / add / multiply / trade_when (only min(rank(A), rank(B)) / reverse(min(...)))
- lambda_max <= 1.0, <= 2 data categories per expression
- Gold-81 ExprValidator verified before writing any batch JSON
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "wq_research_v2" / "src"))

from wq_research_v2.expr_validator import ExprValidator

EUR_JOB_ID = "TOWER-S3-EUR-UNLIT-R1"
GBR_JOB_ID = "TOWER-S3-GBR-UNLIT-R1"


def _base_settings(region: str, universe: str, **overrides) -> dict:
    cfg = {
        "instrumentType": "EQUITY",
        "region": region,
        "universe": universe,
        "delay": 1,
        "neutralization": "REVERSION_AND_MOMENTUM",
        "decay": 3,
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


def build_eur_unlit_variants() -> list[tuple[str, dict, dict]]:
    """32 controlled-variable FULL variants targeting EUR/D1/EARNINGS (1.2x) & EUR/D1/IMBALANCE (1.0x)."""
    # Parent 1: WjYxmdWd (0-FAIL, SC=0.545, PC=0.7295 -> cut PC < 0.70!)
    m39 = "ts_backfill(mdl39_d1_val_mo_region_rank, 21)"
    sent2 = "ts_backfill(sentiment_weighting_method2, 66)"
    wj_ind = f"min(rank(group_zscore({m39}, industry)), rank(reverse(group_zscore({sent2}, industry))))"
    wj_sub = f"min(rank(group_zscore({m39}, subindustry)), rank(reverse(group_zscore({sent2}, subindustry))))"
    wj_sec = f"min(rank(group_zscore({m39}, sector)), rank(reverse(group_zscore({sent2}, sector))))"

    # Parent 2: P0PxAO0W / 3qG1KQLz (EUR/D1/IMBALANCE + EUR/D1/EARNINGS double unlit tower! Sh=2.07, Ladder=1.54/1.58)
    imb5 = "ts_backfill(imb5_score, 21)"
    p0_ind = f"min(rank(group_zscore({imb5}, industry)), rank(reverse(group_zscore({sent2}, industry))))"
    p0_imb_d5 = f"min(rank(group_zscore(ts_decay_linear({imb5}, 5), industry)), rank(reverse(group_zscore({sent2}, industry))))"
    p0_imb_d10 = f"min(rank(group_zscore(ts_decay_linear({imb5}, 10), industry)), rank(reverse(group_zscore({sent2}, industry))))"
    p0_sub = f"min(rank(group_zscore({imb5}, subindustry)), rank(reverse(group_zscore({sent2}, subindustry))))"
    p0_sec = f"min(rank(group_zscore({imb5}, sector)), rank(reverse(group_zscore({sent2}, sector))))"
    p0_qtl = f"min(rank(group_zscore(quantile({imb5}), industry)), rank(reverse(group_zscore({sent2}, industry))))"

    # Parent 3: KPVAr0Aj (rsk70_mfm2_euetrd_shortint x sentiment_weighting_method2, Sh=1.65 Fit=0.93 Mgn=13.79bp)
    rsk70 = "ts_backfill(rsk70_mfm2_euetrd_shortint, 21)"
    kpv_ind = f"min(rank(reverse(group_zscore({rsk70}, industry))), rank(reverse(group_zscore({sent2}, industry))))"

    v: list[tuple[str, dict, dict]] = []

    # --- Track 1A: WjYxmdWd PC-breaker (<0.70) [12 FULL] ---
    # Batch 0: EFF-02 tail(0.25, 0.75, 0.5) across decay={0,3,5} + tr=0.08 (RAM, maxTrade=ON)
    wj_tail = f"tail({wj_ind}, lower=0.25, upper=0.75, newval=0.5)"
    for dec, tr, tag in ((0, 0.06, "D0T06"), (3, 0.06, "D3T06"), (5, 0.06, "D5T06"), (3, 0.08, "D3T08")):
        v.append((
            wj_tail,
            _base_settings("EUR", "TOP1200", neutralization="REVERSION_AND_MOMENTUM", decay=dec, truncation=tr),
            {"dataset_id": "earnings_sent_matrix+model39", "primary_field_id": "sentiment_weighting_method2",
             "parent_baseline_alpha_id": "WjYxmdWd", "single_changed_axis": f"tail25_ram_{tag}",
             "template_id": f"EUR_WJ_TAIL_{tag}", "categories": ["earnings", "model"], "category_count": 2},
        ))

    # Batch 1: EFF-06 ts_target_tvr_decay (proven -0.054 PC!) + EFF-01 post-min ts_decay_linear(10/15)
    for expr, axis, tag in (
        (f"ts_target_tvr_decay({wj_ind}, lambda_min=0, lambda_max=0.9, target_tvr=0.08)", "tvr_decay_008", "EUR_WJ_TVR08"),
        (f"ts_target_tvr_decay({wj_tail}, lambda_min=0, lambda_max=0.9, target_tvr=0.08)", "tail25_tvr_008", "EUR_WJ_TTVR08"),
        (f"tail(ts_decay_linear({wj_ind}, 10), lower=0.25, upper=0.75, newval=0.5)", "post_d10_tail25", "EUR_WJ_PD10T"),
        (f"tail(ts_decay_linear({wj_ind}, 15), lower=0.25, upper=0.75, newval=0.5)", "post_d15_tail25", "EUR_WJ_PD15T"),
    ):
        v.append((
            expr,
            _base_settings("EUR", "TOP1200", neutralization="REVERSION_AND_MOMENTUM", decay=3, truncation=0.08),
            {"dataset_id": "earnings_sent_matrix+model39", "primary_field_id": "sentiment_weighting_method2",
             "parent_baseline_alpha_id": "WjYxmdWd", "single_changed_axis": axis,
             "template_id": tag, "categories": ["earnings", "model"], "category_count": 2},
        ))

    # Batch 2: Neutralization & group axis PC-breakers on WjYxmdWd
    for expr, neut, axis, tag in (
        (wj_tail, "CROWDING", "tail25_neut=CROWDING", "EUR_WJ_CROW"),
        (wj_tail, "FAST", "tail25_neut=FAST", "EUR_WJ_FAST"),
        (f"tail({wj_sub}, lower=0.25, upper=0.75, newval=0.5)", "REVERSION_AND_MOMENTUM", "group=subindustry+tail25", "EUR_WJ_SUB"),
        (f"tail({wj_sec}, lower=0.25, upper=0.75, newval=0.5)", "REVERSION_AND_MOMENTUM", "group=sector+tail25", "EUR_WJ_SEC"),
    ):
        v.append((
            expr,
            _base_settings("EUR", "TOP1200", neutralization=neut, decay=3, truncation=0.06),
            {"dataset_id": "earnings_sent_matrix+model39", "primary_field_id": "sentiment_weighting_method2",
             "parent_baseline_alpha_id": "WjYxmdWd", "single_changed_axis": axis,
             "template_id": tag, "categories": ["earnings", "model"], "category_count": 2},
        ))

    # --- Track 1B: P0PxAO0W / 3qG1KQLz Double-Unlit-Tower Ladder-Lift (1.54 -> >=1.58) & Double-2 [16 FULL] ---
    # Respects INEFF-52 & INEFF-55: NO heavy decay>=5 on fast imb5_score; keep decay in {0, 1, 2} with maxTrade=ON!
    # Batch 3: Light decay & truncation sweep with maxTrade=ON (CROWDING)
    for dec, tr, tag in ((0, 0.06, "D0T06"), (1, 0.06, "D1T06"), (2, 0.06, "D2T06"), (2, 0.08, "D2T08")):
        v.append((
            p0_ind,
            _base_settings("EUR", "TOP1200", neutralization="CROWDING", decay=dec, truncation=tr),
            {"dataset_id": "imbalance5+earnings_sent_matrix", "primary_field_id": "imb5_score",
             "parent_baseline_alpha_id": "P0PxAO0W", "single_changed_axis": f"mtON_{tag}",
             "template_id": f"EUR_P0_CROW_{tag}", "categories": ["imbalance", "earnings"], "category_count": 2},
        ))

    # Batch 4: Light temporal transform (ts_zscore 252 / d3) & target_tvr=0.10 (no over-damping per INEFF-52/55!)
    p0_z252 = f"min(rank(group_zscore(ts_zscore({imb5}, 252), industry)), rank(reverse(group_zscore({sent2}, industry))))"
    p0_imb_d3 = f"min(rank(group_zscore(ts_decay_linear({imb5}, 3), industry)), rank(reverse(group_zscore({sent2}, industry))))"
    for expr, axis, tag in (
        (p0_imb_d3, "imb5_ts_decay=3", "EUR_P0_IMBD3"),
        (p0_z252, "imb5_ts_zscore=252", "EUR_P0_IMBZ252"),
        (f"tail({p0_ind}, lower=0.25, upper=0.75, newval=0.5)", "post_tail25", "EUR_P0_TAIL25"),
        (f"ts_target_tvr_decay({p0_ind}, lambda_min=0, lambda_max=0.9, target_tvr=0.10)", "post_tvr_010", "EUR_P0_TVR10"),
    ):
        v.append((
            expr,
            _base_settings("EUR", "TOP1200", neutralization="CROWDING", decay=1, truncation=0.06),
            {"dataset_id": "imbalance5+earnings_sent_matrix", "primary_field_id": "imb5_score",
             "parent_baseline_alpha_id": "P0PxAO0W", "single_changed_axis": axis,
             "template_id": tag, "categories": ["imbalance", "earnings"], "category_count": 2},
        ))

    # Batch 5: Neutralization sweep on P0PxAO0W (RAM/FAST/SLOW_AND_FAST/COUNTRY, light decay=1)
    for neut, tag in (
        ("REVERSION_AND_MOMENTUM", "EUR_P0_RAM"),
        ("FAST", "EUR_P0_FAST"),
        ("SLOW_AND_FAST", "EUR_P0_SNF"),
        ("COUNTRY", "EUR_P0_CTRY"),
    ):
        v.append((
            p0_ind,
            _base_settings("EUR", "TOP1200", neutralization=neut, decay=1, truncation=0.06),
            {"dataset_id": "imbalance5+earnings_sent_matrix", "primary_field_id": "imb5_score",
             "parent_baseline_alpha_id": "P0PxAO0W", "single_changed_axis": f"neut={neut}",
             "template_id": tag, "categories": ["imbalance", "earnings"], "category_count": 2},
        ))

    # Batch 6: Group & quantile nonlinearity + tail25 (borrowing j23rkr8e Sh=3.71/Fit=2.76 quantile insight, light decay=1!)
    for expr, neut, axis, tag in (
        (p0_sub, "CROWDING", "group=subindustry", "EUR_P0_SUB"),
        (p0_sec, "CROWDING", "group=sector", "EUR_P0_SEC"),
        (p0_qtl, "CROWDING", "imb5_quantile", "EUR_P0_QTL_CROW"),
        (f"tail({p0_qtl}, lower=0.25, upper=0.75, newval=0.5)", "REVERSION_AND_MOMENTUM", "imb5_qtl+tail25+RAM", "EUR_P0_QTL_RAM"),
    ):
        v.append((
            expr,
            _base_settings("EUR", "TOP1200", neutralization=neut, decay=1, truncation=0.06),
            {"dataset_id": "imbalance5+earnings_sent_matrix", "primary_field_id": "imb5_score",
             "parent_baseline_alpha_id": "P0PxAO0W", "single_changed_axis": axis,
             "template_id": tag, "categories": ["imbalance", "earnings"], "category_count": 2},
        ))

    # --- Track 1C: KPVAr0Aj (EUR/D1/EARNINGS 1.2x + risk, 13.79bp, Fit=0.93 -> >=1.05) [4 FULL] ---
    for expr, neut, dec, axis, tag in (
        (kpv_ind, "FAST", 5, "mtON_FAST_d5", "EUR_KPV_FAST5"),
        (kpv_ind, "REVERSION_AND_MOMENTUM", 5, "neut=RAM_d5", "EUR_KPV_RAM5"),
        (f"tail({kpv_ind}, lower=0.25, upper=0.75, newval=0.5)", "FAST", 5, "tail25_FAST_d5", "EUR_KPV_TFAST5"),
        (f"tail({kpv_ind}, lower=0.25, upper=0.75, newval=0.5)", "CROWDING", 5, "tail25_CROW_d5", "EUR_KPV_TCROW5"),
    ):
        v.append((
            expr,
            _base_settings("EUR", "TOP1200", neutralization=neut, decay=dec, truncation=0.08),
            {"dataset_id": "risk70+earnings_sent_matrix", "primary_field_id": "sentiment_weighting_method2",
             "parent_baseline_alpha_id": "KPVAr0Aj", "single_changed_axis": axis,
             "template_id": tag, "categories": ["risk", "earnings"], "category_count": 2},
        ))

    return v


def build_gbr_unlit_variants() -> list[tuple[str, dict, dict]]:
    """20 controlled-variable FULL variants targeting GBR/D1/IMBALANCE (1.0x) & GBR/D1/EARNINGS (1.3x)."""
    imb5 = "ts_backfill(imb5_score, 21)"
    imb_z252 = f"ts_zscore({imb5}, 252)"
    dir_int = "ts_backfill(director_intensity_score, 21)"   # GBR other, 13 users!
    anl47 = "ts_backfill(anl47_indicator, 21)"              # GBR analyst breakout (Sh 1.78 QUICK)
    sent2 = "ts_backfill(sentiment_weighting_method2, 66)"  # GBR earnings UNLIT 1.3x!

    v: list[tuple[str, dict, dict]] = []

    # --- Track 2A: 2rG8ZR8Z (GBR/D1/IMBALANCE UNLIT, Sh=1.96 Fit=1.40 SC=0.1875 PC=0.826 -> smash PC<0.70!) [12 FULL] ---
    # Batch 0: Neutralization PC-breakers on 2rG8ZR8Z (EFF-11 RAM/CROWDING/FAST/SNF)
    base_2rg = f"rank({imb_z252})"
    for neut, tag in (
        ("REVERSION_AND_MOMENTUM", "GBR_2RG_RAM"),
        ("CROWDING", "GBR_2RG_CROW"),
        ("FAST", "GBR_2RG_FAST"),
        ("SLOW_AND_FAST", "GBR_2RG_SNF"),
    ):
        v.append((
            base_2rg,
            _base_settings("GBR", "TOP700", neutralization=neut, decay=4, truncation=0.06),
            {"dataset_id": "imbalance5", "primary_field_id": "imb5_score",
             "parent_baseline_alpha_id": "2rG8ZR8Z", "single_changed_axis": f"neut={neut}",
             "template_id": tag, "categories": ["imbalance"], "category_count": 1},
        ))

    # Batch 1: Tail + group_rank + ts_target_tvr_decay (targets PC<0.70 & Double-2 Sh>2/Fit>2!)
    gr_sub = f"group_rank({imb_z252}, subindustry)"
    gr_tail = f"tail({gr_sub}, lower=0.25, upper=0.75, newval=0.5)"
    for expr, neut, axis, tag in (
        (gr_tail, "REVERSION_AND_MOMENTUM", "gr_sub+tail25+RAM", "GBR_2RG_GRTRAM"),
        (gr_tail, "CROWDING", "gr_sub+tail25+CROW", "GBR_2RG_GRTCROW"),
        (f"ts_target_tvr_decay({gr_tail}, lambda_min=0, lambda_max=0.9, target_tvr=0.08)", "REVERSION_AND_MOMENTUM", "gr_tail+tvr08+RAM", "GBR_2RG_TVRRAM"),
        (f"ts_target_tvr_decay({gr_tail}, lambda_min=0, lambda_max=0.9, target_tvr=0.08)", "SUBINDUSTRY", "gr_tail+tvr08+SUB", "GBR_2RG_TVRSUB"),
    ):
        v.append((
            expr,
            _base_settings("GBR", "TOP700", neutralization=neut, decay=4, truncation=0.06),
            {"dataset_id": "imbalance5", "primary_field_id": "imb5_score",
             "parent_baseline_alpha_id": "2rG8ZR8Z", "single_changed_axis": axis,
             "template_id": tag, "categories": ["imbalance"], "category_count": 1},
        ))

    # Batch 2: Industry/sector zscore + temporal smoothing on imb5_score
    for expr, neut, axis, tag in (
        (f"group_zscore(ts_decay_linear({imb_z252}, 5), industry)", "REVERSION_AND_MOMENTUM", "gz_ind_d5+RAM", "GBR_2RG_GZD5RAM"),
        (f"group_zscore(ts_decay_linear({imb_z252}, 10), sector)", "REVERSION_AND_MOMENTUM", "gz_sec_d10+RAM", "GBR_2RG_GZD10RAM"),
        (f"tail(group_rank(ts_decay_linear({imb_z252}, 10), industry), lower=0.25, upper=0.75, newval=0.5)", "CROWDING", "gr_ind_d10_t25+CROW", "GBR_2RG_GRD10CROW"),
        (f"group_zscore(quantile({imb5}), industry)", "REVERSION_AND_MOMENTUM", "quantile_gz_ind+RAM", "GBR_2RG_QTLRAM"),
    ):
        v.append((
            expr,
            _base_settings("GBR", "TOP700", neutralization=neut, decay=4, truncation=0.06),
            {"dataset_id": "imbalance5", "primary_field_id": "imb5_score",
             "parent_baseline_alpha_id": "2rG8ZR8Z", "single_changed_axis": axis,
             "template_id": tag, "categories": ["imbalance"], "category_count": 1},
        ))

    # --- Track 2B: Cross-Category Low-Crowding GBR Unlit-Tower Fusions (<=2 categories!) [8 FULL] ---
    # Batch 3: imb5_score (UNLIT IMBALANCE) x director_intensity_score (13 users!) / anl47_indicator (breakout!)
    f_imb_dir = f"min(rank(group_zscore({imb_z252}, industry)), rank(group_zscore(ts_decay_linear({dir_int}, 10), industry)))"
    f_imb_anl = f"min(rank(group_zscore({imb_z252}, industry)), rank(group_zscore(ts_decay_linear({anl47}, 15), industry)))"
    for expr, ds, cats, neut, axis, tag in (
        (f_imb_dir, "imbalance5+insider_matrix", ["imbalance", "other"], "SUBINDUSTRY", "imb5_x_dirint_SUB", "GBR_FUSE_DIR_SUB"),
        (f_imb_dir, "imbalance5+insider_matrix", ["imbalance", "other"], "REVERSION_AND_MOMENTUM", "imb5_x_dirint_RAM", "GBR_FUSE_DIR_RAM"),
        (f_imb_anl, "imbalance5+analyst47", ["imbalance", "analyst"], "SUBINDUSTRY", "imb5_x_anl47d15_SUB", "GBR_FUSE_ANL_SUB"),
        (f_imb_anl, "imbalance5+analyst47", ["imbalance", "analyst"], "REVERSION_AND_MOMENTUM", "imb5_x_anl47d15_RAM", "GBR_FUSE_ANL_RAM"),
    ):
        v.append((
            expr,
            _base_settings("GBR", "TOP700", neutralization=neut, decay=4, truncation=0.06),
            {"dataset_id": ds, "primary_field_id": "imb5_score",
             "parent_baseline_alpha_id": "2rG8ZR8Z", "single_changed_axis": axis,
             "template_id": tag, "categories": cats, "category_count": 2},
        ))

    # Batch 4: Double-Unlit GBR (IMBALANCE + EARNINGS 1.3x) & anl47 x EARNINGS 1.3x!
    f_imb_sent = f"min(rank(group_zscore({imb5}, industry)), rank(reverse(group_zscore({sent2}, industry))))"
    f_anl_sent = f"min(rank(group_zscore(ts_decay_linear({anl47}, 15), industry)), rank(reverse(group_zscore({sent2}, industry))))"
    for expr, ds, cats, neut, axis, tag in (
        (f_imb_sent, "imbalance5+earnings_sent_matrix", ["imbalance", "earnings"], "CROWDING", "imb5_x_sent2_CROW", "GBR_DBL_IS_CROW"),
        (f_imb_sent, "imbalance5+earnings_sent_matrix", ["imbalance", "earnings"], "REVERSION_AND_MOMENTUM", "imb5_x_sent2_RAM", "GBR_DBL_IS_RAM"),
        (f_anl_sent, "analyst47+earnings_sent_matrix", ["analyst", "earnings"], "SUBINDUSTRY", "anl47d15_x_sent2_SUB", "GBR_EARN_AS_SUB"),
        (f_anl_sent, "analyst47+earnings_sent_matrix", ["analyst", "earnings"], "REVERSION_AND_MOMENTUM", "anl47d15_x_sent2_RAM", "GBR_EARN_AS_RAM"),
    ):
        v.append((
            expr,
            _base_settings("GBR", "TOP700", neutralization=neut, decay=4, truncation=0.06),
            {"dataset_id": ds, "primary_field_id": "sentiment_weighting_method2",
             "parent_baseline_alpha_id": "2rG8ZR8Z", "single_changed_axis": axis,
             "template_id": tag, "categories": cats, "category_count": 2},
        ))

    return v


def write_sprint_batches(
    variants: list[tuple[str, dict, dict]],
    *,
    out_dir: Path,
    job_id: str,
    region: str,
    universe: str,
) -> list[Path]:
    validator = ExprValidator()
    out_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for idx in range(0, len(variants), 4):
        chunk = variants[idx:idx + 4]
        batch_id = f"{job_id}-{idx // 4:03d}"
        base_settings = chunk[0][1]
        items = []
        for expr, settings, meta in chunk:
            report = validator.validate(expr, settings)
            if not report.valid:
                raise ValueError(f"Invalid expression [{meta['template_id']}] {expr}: {report.errors}")
            if meta["category_count"] > 2:
                raise ValueError(f"Exceeds <=2 categories: {meta}")
            override = {k: v for k, v in settings.items() if base_settings.get(k) != v}
            item = {
                "expression": expr,
                "dataset_id": meta["dataset_id"],
                "primary_field_id": meta["primary_field_id"],
                "template_id": meta["template_id"],
                "parent_baseline_alpha_id": meta["parent_baseline_alpha_id"],
                "single_changed_axis": meta["single_changed_axis"],
                "categories": meta["categories"],
                "category_count": meta["category_count"],
            }
            if override:
                item["settings_override"] = override
            items.append(item)
        path = out_dir / f"{batch_id}.json"
        payload = {
            "batch_id": batch_id,
            "queue_type": "NORMAL",
            "region": region,
            "universe": universe,
            "delay": 1,
            "dataset_id": chunk[0][2]["dataset_id"],
            "simulation_mode": "FULL",
            "settings": base_settings,
            "items": items,
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        paths.append(path)
    return paths


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-root", type=Path, default=REPO_ROOT / "data" / "job_os" / "tower_s3_gbr_eur_r1")
    args = parser.parse_args(argv)

    eur_paths = write_sprint_batches(
        build_eur_unlit_variants(),
        out_dir=args.out_root / "eur",
        job_id=EUR_JOB_ID,
        region="EUR",
        universe="TOP1200",
    )
    gbr_paths = write_sprint_batches(
        build_gbr_unlit_variants(),
        out_dir=args.out_root / "gbr",
        job_id=GBR_JOB_ID,
        region="GBR",
        universe="TOP700",
    )
    print(json.dumps({
        "eur": {"job_id": EUR_JOB_ID, "batches": len(eur_paths), "items": len(eur_paths) * 4, "dir": str(args.out_root / "eur")},
        "gbr": {"job_id": GBR_JOB_ID, "batches": len(gbr_paths), "items": len(gbr_paths) * 4, "dir": str(args.out_root / "gbr")},
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
