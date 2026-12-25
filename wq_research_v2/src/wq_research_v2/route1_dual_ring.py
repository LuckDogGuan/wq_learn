"""Route 1 (EUR/TOP1200/D1) 8x4 Dual-Ring Template Rotation with Blacklist & Stage-3 Separation.

Design rules (user-mandated 2026-12-02):
1. One group = 8 * 4 = 32 expressions on the SAME dataset/field/settings:
   - Front 2 * 8 = 16 (batches 1G01, 2G02): 8 VERIFIED HIGH-PROBABILITY Stage-1/2 GOOD skeletons x pos/neg,
     rotating continuously via `good_cursor`.
   - Back  2 * 8 = 16 (batches 3U01, 4U02): 8 UNVERIFIED Stage-1/2 skeletons x pos/neg,
     rotating continuously via `unv_cursor` toward 100 blind Stage-1/2 samples each.
   - Verified GOOD batches sort strictly ahead of UNVERIFIED batches so verified templates ALWAYS run first.
2. Strict Stage-1/2 vs Stage-3 separation (zero survivorship bias):
   - Secondary refinement templates applied on already-winning seeds (`S2-*`, `S3-*`, `OPT-*`, `FULL`
     refinements, liquidity gates, multi-field fusions) are tracked under `STAGE3_REFINER_ONLY_IDS` and
     MUST NEVER be counted into Stage-1/2 hit statistics or admitted into the blind Stage-1/2 GOOD ring.
3. Hard template blacklisting:
   - Stage-1/2 templates that reach >= 100 blind samples with 0 hits >= 1.25 and <= 1.5% hits >= 0.80
     are permanently recorded in `BLACKLISTED_STAGE12_TEMPLATES` and hard-blocked from generation.
   - Operators are NEVER blacklisted (per AGENTS.md); only specific failing template skeletons are.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from wq_research_v2.expr_validator import ExprValidator
from wq_research_v2.region_template_adapter import (
    ALL_SPC_TEMPLATES,
    REGION_ADAPTED_TEMPLATES,
)

# Stage-3 secondary-refinement-only templates (NEVER count into blind Stage-1/2 stats or GOOD ring!)
STAGE3_REFINER_ONLY_IDS: frozenset[str] = frozenset({
    "R1-cd84caf02799",
    "R1-285438d5906e",
    "R1-462951b8c23c",
    "R1-c0fe427f1e2d",
    "R1-daf7304d2735",
    "R1-e3c703139ce6",
    "R1-1d8b73e68e28",
    "R1-416c47bee94b",
    "R1-4890154d931b",
    "R1-173bbd0c1768",
    "R1-eb698cb3c54d",
    "R1-73a4e345a07f",
    "R1-881728c66027",
    "R1-db76ee68253f",
    "R1-72c59993e681",
    "R1-c00ae679768b",
    "R1-b3fc3e420327",
    "R1-23126552bb56",
    "R1-44c16cffcf37",
    "R1-f3da6d849c9a",
    "R1-5a963bf4c474",
    "R1-4ce354725619",
    "ZQAG-POSTNEUT-TAIL20",
})

# Permanently blacklisted Stage-1/2 skeletons (proven poor in >= 100 blind Stage-1/2 samples or defective)
BLACKLISTED_STAGE12_TEMPLATES: dict[str, dict[str, Any]] = {
    "R6-PD-ADM-03-volscale": {
        "skeleton": "group_rank(divide(ts_mean({x}, 10), ts_std_dev(returns, 22)), industry)",
        "stage12_samples": 126,
        "hits_ge_080": 0,
        "hits_ge_125": 0,
        "max_sharpe": 0.77,
        "reason": "0/126 >= 0.80 in blind EUR Stage-1/2 QUICK (INEFF-49)",
        "blacklisted_at": "2026-12-02",
    },
    "R6-PB-ADM-03-adv20-hardcut": {
        "skeleton": "if_else(rank(adv20) > 0.40, group_rank(ts_decay_linear({x}, 10), subindustry), 0)",
        "stage12_samples": 250,
        "hits_ge_080": 1,
        "hits_ge_125": 0,
        "max_sharpe": 0.92,
        "reason": "0/250 >= 1.25 in blind EUR Stage-1/2 QUICK; adv20 hard-cut belongs only to Stage-3 (INEFF-48)",
        "blacklisted_at": "2026-12-02",
    },
    "R6-PD-TOP-01-tvr12-ci-gz": {
        "skeleton": "ts_target_tvr_decay(group_zscore({x}, group_cartesian_product(country, industry)), target_tvr=0.12)",
        "stage12_samples": 126,
        "hits_ge_080": 4,
        "hits_ge_125": 0,
        "max_sharpe": 1.11,
        "reason": "0/126 >= 1.25 in blind EUR Stage-1/2 QUICK (rev side 0/63 >= 0.80)",
        "blacklisted_at": "2026-12-02",
    },
    "R6-PC-TOP-01-sub-gz-d22": {
        "skeleton": "group_zscore(ts_delta(ts_mean({x}, 5), 22), subindustry)",
        "stage12_samples": 190,
        "hits_ge_080": 1,
        "hits_ge_125": 0,
        "max_sharpe": 0.83,
        "reason": "0/190 >= 1.25 and 0.5% >= 0.80 in blind EUR Stage-1/2 QUICK",
        "blacklisted_at": "2026-12-02",
    },
    "R1-00c73524bb41": {
        "skeleton": "group_rank(ts_av_diff({x}, 22), industry)",
        "stage12_samples": 100,
        "hits_ge_080": 1,
        "hits_ge_125": 0,
        "max_sharpe": 0.83,
        "reason": "0/100 >= 1.25 and 1.0% >= 0.80 in blind EUR/TOP1200 Stage-1/2 QUICK",
        "blacklisted_at": "2026-12-02",
    },
    "R1-09a8ea74c1ad": {
        "skeleton": "group_rank(ts_scale(ts_mean({x}, 5), 126), subindustry)",
        "stage12_samples": 100,
        "hits_ge_080": 1,
        "hits_ge_125": 0,
        "max_sharpe": 0.89,
        "reason": "0/100 >= 1.25 and 1.0% >= 0.80 in blind EUR/TOP1200 Stage-1/2 QUICK",
        "blacklisted_at": "2026-12-02",
    },
    "R6-PE-ADM-04-rev-adv20-bug": {
        "skeleton": "if_else(rank(adv20) > 0.20, reverse(group_rank(ts_zscore(ts_decay_linear({x}, 10), 126), group_cartesian_product(country, subindustry))), 0.5)",
        "stage12_samples": 70,
        "hits_ge_080": 0,
        "hits_ge_125": 0,
        "max_sharpe": 0.77,
        "reason": "0/70 >= 0.80 due to [-1,0] reverse center vs else=0.5 mismatch (INEFF-50)",
        "blacklisted_at": "2026-12-02",
    },
    "R1-eur-z126-cs-d10": {
        "skeleton": "group_rank(ts_zscore(ts_decay_linear({x}, 10), 126), group_cartesian_product(country, subindustry))",
        "stage12_samples": 100,
        "hits_ge_080": 0,
        "hits_ge_125": 0,
        "max_sharpe": 0.68,
        "reason": "0/100 >= 0.80 in blind EUR/TOP1200 Stage-1/2 QUICK (same skeleton as R6-PD-TOP-03)",
        "blacklisted_at": "2026-12-02",
    },
    "R1-unv-avdiff126-ci": {
        "skeleton": "group_zscore(ts_av_diff({x}, 126), group_cartesian_product(country, industry))",
        "stage12_samples": 184,
        "hits_ge_080": 2,
        "hits_ge_125": 0,
        "max_sharpe": 0.89,
        "reason": "2/184 (1.09% <= 1.5%) >= 0.80 and 0 >= 1.25 in blind EUR/TOP1200 Stage-1/2 QUICK",
        "blacklisted_at": "2026-12-02",
    },
    "R1-eur-z66-ci-d5": {
        "skeleton": "group_rank(ts_zscore(ts_decay_linear({x}, 5), 66), group_cartesian_product(country, industry))",
        "stage12_samples": 149,
        "hits_ge_080": 2,
        "hits_ge_125": 0,
        "max_sharpe": 1.06,
        "reason": "2/149 (1.34% <= 1.5%) >= 0.80 and 0 >= 1.25 in blind EUR/TOP1200 Stage-1/2 QUICK (same skeleton as R6-PE-TOP-01)",
        "blacklisted_at": "2026-12-02",
    },
    "R1-ac2aaf89c616": {
        "skeleton": "group_rank(ts_decay_linear({x}, 10), group_cartesian_product(country, subindustry))",
        "stage12_samples": 222,
        "hits_ge_080": 3,
        "hits_ge_125": 0,
        "max_sharpe": 0.86,
        "reason": "3/222 (1.35% <= 1.5%) >= 0.80 and 0 >= 1.25 in blind EUR/TOP1200 Stage-1/2 QUICK",
        "blacklisted_at": "2026-12-02",
    },
    "R1-unv-tsir252-ci": {
        "skeleton": "group_rank(ts_ir({x}, 252), group_cartesian_product(country, industry))",
        "stage12_samples": 230,
        "hits_ge_080": 1,
        "hits_ge_125": 0,
        "max_sharpe": 0.90,
        "reason": "0/230 >= 1.25 and 0.43% >= 0.80 across multi-region blind Stage-1/2 QUICK",
        "blacklisted_at": "2026-12-07",
    },
    "R1-unv-dlt22-dec10-ci": {
        "skeleton": "group_rank(ts_delta(ts_decay_linear({x}, 10), 22), group_cartesian_product(country, industry))",
        "stage12_samples": 344,
        "hits_ge_080": 6,
        "hits_ge_125": 0,
        "max_sharpe": 0.93,
        "reason": "0/344 >= 1.25 and 1.74% >= 0.80 across multi-region blind Stage-1/2 QUICK",
        "blacklisted_at": "2026-12-07",
    },
    "R1-unv-dlt66-gz-ci": {
        "skeleton": "group_zscore(ts_delta(ts_mean({x}, 10), 66), group_cartesian_product(country, industry))",
        "stage12_samples": 241,
        "hits_ge_080": 4,
        "hits_ge_125": 0,
        "max_sharpe": 1.16,
        "reason": "0/241 >= 1.25, 1.66% >= 0.80, and 35% GLB resource errors",
        "blacklisted_at": "2026-12-07",
    },
    "R1-unv-tsir126-ci": {
        "skeleton": "group_rank(ts_ir({x}, 126), group_cartesian_product(country, industry))",
        "stage12_samples": 252,
        "hits_ge_080": 9,
        "hits_ge_125": 0,
        "max_sharpe": 1.22,
        "reason": "0/252 >= 1.25 across multi-region blind Stage-1/2 QUICK",
        "blacklisted_at": "2026-12-07",
    },
    "R1-unv-tsstd-ratio-sub": {
        "skeleton": "group_rank(ts_zscore(ts_decay_linear({x}, 20), 252), subindustry)",
        "stage12_samples": 239,
        "hits_ge_080": 7,
        "hits_ge_125": 0,
        "max_sharpe": 1.16,
        "reason": "0/239 >= 1.25 and 35% GLB resource errors",
        "blacklisted_at": "2026-12-07",
    },
    "R1-unv-tsir66-sub": {
        "skeleton": "group_zscore(ts_ir({x}, 66), subindustry)",
        "stage12_samples": 248,
        "hits_ge_080": 4,
        "hits_ge_125": 1,
        "max_sharpe": 1.37,
        "reason": "1.61% >= 0.80 and 0.40% >= 1.25 across 248 blind Stage-1/2 QUICK samples",
        "blacklisted_at": "2026-12-07",
    },
    "R1-unv-tssum22-gz-sub": {
        "skeleton": "group_zscore(ts_sum({x}, 22), subindustry)",
        "stage12_samples": 256,
        "hits_ge_080": 14,
        "hits_ge_125": 1,
        "max_sharpe": 1.51,
        "reason": "0.39% >= 1.25 (EUR 0/100) and 35% GLB resource errors",
        "blacklisted_at": "2026-12-07",
    },
    "R1-unv-tail25-m22-ci": {
        "skeleton": "tail(group_rank(ts_mean({x}, 22), group_cartesian_product(country, industry)), lower=0.25, upper=0.75, newval=0.5)",
        "stage12_samples": 242,
        "hits_ge_080": 7,
        "hits_ge_125": 1,
        "max_sharpe": 1.54,
        "reason": "2.89% >= 0.80 and 0.41% >= 1.25 across 242 blind samples; high GLB error",
        "blacklisted_at": "2026-12-07",
    },
    "R1-031ae307d101": {
        "skeleton": "group_rank(ts_sum(ts_zscore({x}, 22), 10), subindustry)",
        "stage12_samples": 360,
        "hits_ge_080": 15,
        "hits_ge_125": 2,
        "max_sharpe": 15.5,
        "reason": "0.56% >= 1.25 across 360 samples (EUR 0/206), anomalous outlier and 32% GLB error",
        "blacklisted_at": "2026-12-07",
    },
    "R6-PB-TOP-03": {
        "skeleton": "winsorize(group_zscore(ts_mean({x}, 10), group_cartesian_product(country, subindustry)), std=3)",
        "stage12_samples": 331,
        "hits_ge_080": 11,
        "hits_ge_125": 1,
        "max_sharpe": 1.63,
        "reason": "0.30% >= 1.25 (EUR 0/123), sparse country*subindustry cells, 35% GLB error",
        "blacklisted_at": "2026-12-07",
    },
    "R1-2c69f8a9bfcc": {
        "skeleton": "group_rank(ts_decay_linear({x}, 10), subindustry)",
        "stage12_samples": 335,
        "hits_ge_080": 19,
        "hits_ge_125": 1,
        "max_sharpe": 1.84,
        "reason": "Demoted from GOOD_RING: only 0.30% >= 1.25 across 335 blind samples (EUR 0/127)",
        "blacklisted_at": "2026-12-07",
    },
    "R1-e094ac0913a7": {
        "skeleton": "tail(group_rank(ts_decay_linear({x}, 10), subindustry), lower=0.20, upper=0.80, newval=0.5)",
        "stage12_samples": 322,
        "hits_ge_080": 18,
        "hits_ge_125": 1,
        "max_sharpe": 1.82,
        "reason": "Demoted from GOOD_RING: only 0.31% >= 1.25 across 322 blind samples (EUR 0/113)",
        "blacklisted_at": "2026-12-07",
    },
    "R6-PB-TOP-01": {
        "skeleton": "group_rank(ts_rank(ts_mean({x}, 10), 126), subindustry)",
        "stage12_samples": 321,
        "hits_ge_080": 21,
        "hits_ge_125": 1,
        "max_sharpe": 1.26,
        "reason": "Demoted from GOOD_RING: only 0.31% >= 1.25 across 321 blind samples (EUR 0/113)",
        "blacklisted_at": "2026-12-07",
    },
    "R1-unv-tsr252-d10-ci": {
        "skeleton": "group_rank(ts_rank(ts_decay_linear({x}, 10), 252), group_cartesian_product(country, industry))",
        "stage12_samples": 448,
        "hits_ge_080": 20,
        "hits_ge_125": 2,
        "max_sharpe": 1.38,
        "reason": "Demoted from GOOD_RING: only 0.45% >= 1.25 across 448 blind samples",
        "blacklisted_at": "2026-12-07",
    },
    "R1-00755cf191e1": {
        "skeleton": "signed_power(group_zscore(ts_mean({x}, 10), group_cartesian_product(country, industry)), 1.5)",
        "stage12_samples": 649,
        "hits_ge_080": 24,
        "hits_ge_125": 4,
        "max_sharpe": 1.75,
        "reason": "Demoted from GOOD_RING: 0.62% >= 1.25 and 3.70% >= 0.80 across 649 blind samples",
        "blacklisted_at": "2026-12-07",
    },
    "SPC-IMP-03": {
        "skeleton": "group_neutralize(ts_zscore(ts_delta({x}, 20), 20), sector)",
        "stage12_samples": 1359,
        "hits_ge_080": 0,
        "hits_ge_125": 0,
        "max_sharpe": 0.95,
        "reason": "0/1359 (0.00%) >= 1.25 with avgS=-0.065 and 159 unobserved in Guangzhou live D1 ledger",
        "blacklisted_at": "2026-12-14",
    },
    "SPC-NEW-GLB-01": {
        "skeleton": "group_neutralize(winsorize(ts_zscore(ts_delta({x}, 5), 20), std=3), country)",
        "stage12_samples": 953,
        "hits_ge_080": 0,
        "hits_ge_125": 0,
        "max_sharpe": 0.85,
        "reason": "0/953 (0.00%) >= 1.25 with avgS=-0.235 and 163 unobserved (4-layer over-nested)",
        "blacklisted_at": "2026-12-14",
    },
    "SPC-NEW-EUR-01": {
        "skeleton": "group_scale(winsorize(ts_zscore(ts_decay_linear({x}, 10), 20), std=3), sector)",
        "stage12_samples": 219,
        "hits_ge_080": 0,
        "hits_ge_125": 0,
        "max_sharpe": 0.72,
        "reason": "0/219 (0.00%) >= 1.25 with avgS=-0.020 (redundant winsorize before group_scale)",
        "blacklisted_at": "2026-12-14",
    },
    "REG-EUR-01": {
        "skeleton": "group_rank(ts_av_diff(ts_decay_linear({x}, 10), 66), group_cartesian_product(country, industry))",
        "stage12_samples": 218,
        "hits_ge_080": 0,
        "hits_ge_125": 0,
        "max_sharpe": 0.80,
        "reason": "0/218 (0.00%) >= 1.25 (double-smoothed lag in EUR blind Stage-1/2)",
        "blacklisted_at": "2026-12-14",
    },
    "REG-EUR-03": {
        "skeleton": "winsorize(group_zscore(ts_rank({x}, 126), group_cartesian_product(country, industry)), std=3)",
        "stage12_samples": 220,
        "hits_ge_080": 0,
        "hits_ge_125": 0,
        "max_sharpe": 0.75,
        "reason": "0/220 (0.00%) >= 1.25 (redundant winsorize on bounded ts_rank)",
        "blacklisted_at": "2026-12-14",
    },
}

# Global decay policy: Stage 1-2 strictly decay=0; Stage 3+ picks from {5, 10, 20};
# decay operators (e.g. ts_decay_linear) also default to windows in {5, 10, 20}.
ALLOWED_DECAY_VALUES: tuple[int, ...] = (0, 5, 10, 20)
STAGE12_DECAY: int = 0
STAGE3PLUS_DECAY_VALUES: tuple[int, ...] = (5, 10, 20)
DEFAULT_DECAY_OPERATOR_WINDOWS: tuple[int, ...] = (5, 10, 20)

# Verified Stage-1/2 GOOD skeletons (refreshed 2026-12-09 from Guangzhou SQLite blind Stage-1/2 stats:
# 22 retained + 3 promoted >=100-sample UNV winners = 25, re-ranked with post-refresh top hit-rates first)
# Zero Stage-3 secondary-refinement templates included!
GOOD_STAGE12_RING: list[dict[str, str]] = [
    {"id": "R1-671ffc575acd", "side": "ADMIN_ORIGINAL", "fmt": "group_zscore(ts_mean({x}, 22), subindustry)"},
    {"id": "R1-7b66bd1fc394", "side": "ADMIN_ORIGINAL", "fmt": "group_neutralize(ts_decay_linear({x}, 10), subindustry)"},
    {"id": "R1-unv-tsm5-gz-sub", "side": "TOP100_2026Q4", "fmt": "group_zscore(ts_mean({x}, 5), subindustry)"},
    {"id": "R1-30d0f2820363", "side": "TOP100_2026Q4", "fmt": "group_zscore({x}, industry)"},
    {"id": "R1-87deda3f768e", "side": "TOP100_2026Q4", "fmt": "signed_power(group_zscore({x}, industry), 1.5)"},
    {"id": "R1-unv-sp05-dec10-sub", "side": "TOP100_2026Q4", "fmt": "signed_power(group_zscore(ts_decay_linear({x}, 10), subindustry), 0.5)"},
    {"id": "R1-unv-winz66-ci", "side": "ADMIN_ORIGINAL", "fmt": "winsorize(group_zscore(ts_zscore({x}, 66), group_cartesian_product(country, industry)), std=3)"},
    {"id": "R1-unv-gscale-z66-sub", "side": "TOP100_2026Q4", "fmt": "group_scale(ts_zscore({x}, 66), subindustry)"},
    {"id": "R1-0254eecbb6c2", "side": "ADMIN_ORIGINAL", "fmt": "rank(ts_zscore({x}, 66))"},
    {"id": "R1-unv-tsr66-m5-ci", "side": "TOP100_2026Q4", "fmt": "group_rank(ts_rank(ts_mean({x}, 5), 66), group_cartesian_product(country, industry))"},
    {"id": "R1-unv-gscale-dec10-ci", "side": "ADMIN_ORIGINAL", "fmt": "group_scale(ts_decay_linear({x}, 10), group_cartesian_product(country, industry))"},
    {"id": "R1-unv-avdiff252-sub", "side": "ADMIN_ORIGINAL", "fmt": "group_rank(ts_av_diff({x}, 252), subindustry)"},
    {"id": "R1-unv-gneut-z66-ind", "side": "ADMIN_ORIGINAL", "fmt": "group_neutralize(ts_zscore({x}, 66), industry)"},
    {"id": "R1-unv-sp05-gz-ci", "side": "ADMIN_ORIGINAL", "fmt": "signed_power(group_zscore({x}, group_cartesian_product(country, industry)), 0.5)"},
    {"id": "R1-unv-dec5-gneut-ci", "side": "TOP100_2026Q4", "fmt": "group_neutralize(ts_decay_linear({x}, 5), group_cartesian_product(country, industry))"},
    {"id": "R1-unv-tail25-z66-sub", "side": "ADMIN_ORIGINAL", "fmt": "tail(group_rank(ts_zscore({x}, 66), subindustry), lower=0.25, upper=0.75, newval=0.5)"},
    {"id": "R1-unv-tsr66-sub", "side": "ADMIN_ORIGINAL", "fmt": "group_rank(ts_rank({x}, 66), subindustry)"},
    {"id": "R1-unv-winz126-sub", "side": "ADMIN_ORIGINAL", "fmt": "winsorize(group_zscore(ts_zscore({x}, 126), subindustry), std=3)"},
    {"id": "R6-PB-ADM-01", "side": "ADMIN_ORIGINAL", "fmt": "group_zscore(ts_decay_linear({x}, 20), group_cartesian_product(country, industry))"},
    {"id": "R1-6f14bfbb61ee", "side": "TOP100_2026Q4", "fmt": "group_rank(ts_zscore({x}, 120), industry)"},
    {"id": "R1-43dff8d9cd31", "side": "TOP100_2026Q4", "fmt": "group_rank(ts_zscore(ts_mean({x}, 5), 66), subindustry)"},
    {"id": "R1-4ac476ab662b", "side": "TOP100_2026Q4", "fmt": "group_zscore(ts_delta({x}, 22), subindustry)"},
    {"id": "R1-7de0cbb25b20", "side": "ADMIN_ORIGINAL", "fmt": "group_rank(ts_av_diff({x}, 66), subindustry)"},
    {"id": "R1-0211769e031b", "side": "ADMIN_ORIGINAL", "fmt": "group_rank(ts_rank({x}, 252), subindustry)"},
    {"id": "R1-cf85c9c0a40e", "side": "ADMIN_ORIGINAL", "fmt": "group_zscore(ts_av_diff({x}, 66), subindustry)"},
]

# Unverified Stage-1/2 skeletons (2 retained + 6 new 2026-12-09 low-lag rotation + 2 new 2026-12-14 subtract + 26 regional + 15 SPC = 51)
UNVERIFIED_STAGE12_RING: list[dict[str, Any]] = [
    {"id": "R1-rot261209-glb-dec5-sec", "side": "ROTATION_20261209", "regions": ["GLB", "EUR", "GBR", "IND", "ASI"], "fmt": "group_zscore(ts_decay_linear({x}, 5), sector)"},
    {"id": "R1-rot261209-glb-winz-dec10-sec", "side": "ROTATION_20261209", "regions": ["GLB", "GBR", "IND", "ASI"], "fmt": "group_zscore(winsorize(ts_decay_linear({x}, 10), std=3), sector)"},
    {"id": "R1-rot261209-glb-gscale-dec10-sec", "side": "ROTATION_20261209", "regions": ["GLB", "GBR", "IND", "ASI"], "fmt": "group_scale(ts_decay_linear({x}, 10), sector)"},
    {"id": "R1-rot261209-glb-winz-m5-cty", "side": "ROTATION_20261209", "regions": ["GLB", "EUR", "ASI"], "fmt": "group_neutralize(winsorize(ts_mean({x}, 5), std=3), country)"},
    {"id": "R1-rot261209-usa-winz-dec10-sub", "side": "ROTATION_20261209", "regions": ["USA"], "fmt": "group_scale(winsorize(ts_decay_linear({x}, 10), std=3), subindustry)"},
    {"id": "R1-rot261209-eur-winz-dec10-ci", "side": "ROTATION_20261209", "regions": ["EUR", "ASI"], "fmt": "group_neutralize(winsorize(ts_decay_linear({x}, 10), std=3), group_cartesian_product(country, industry))"},
    {"id": "R1-unv-qnorm-m10-sub", "side": "ADMIN_ORIGINAL", "fmt": "quantile(group_rank(ts_mean({x}, 10), subindustry), driver=gaussian)"},
    {"id": "R1-unv-qnorm-z66-ci", "side": "TOP100_2026Q4", "fmt": "quantile(group_rank(ts_zscore({x}, 66), group_cartesian_product(country, industry)), driver=gaussian)"},
    {"id": "R1-sub261214-rank-dec10", "side": "SUBTRACT_20261214", "fmt": "rank(ts_decay_linear({x}, 10))"},
    {"id": "R1-sub261214-grank-cty", "side": "SUBTRACT_20261214", "regions": ["GLB", "EUR", "ASI"], "fmt": "group_rank({x}, country)"},
    *[dict(row) for rows in REGION_ADAPTED_TEMPLATES.values() for row in rows],
    *[dict(row) for row in ALL_SPC_TEMPLATES],
]

_STAGE3_BATCH_RE = re.compile(r"(^S[23]-|^000_S[23]-|^000_RA-R1-S2|OPT|PROBE)", re.IGNORECASE)


def normalize_skeleton(expr_fmt: str) -> str:
    return re.sub(r"\s+", "", expr_fmt.strip().lower())


def is_blind_stage12_task(batch_id: str, simulation_mode: str, expression: str) -> bool:
    """Return True ONLY for blind Stage-1/2 QUICK screening tasks (never Stage-3 secondary refinements)."""
    if str(simulation_mode).upper() != "QUICK":
        return False
    if _STAGE3_BATCH_RE.search(str(batch_id or "")):
        return False
    low = str(expression or "").lower()
    if "min(rank(" in low or "vector_neut(" in low or "if_else(" in low:
        return False
    return True


def evaluate_stage12_template_status(
    *,
    template_id: str,
    blind_samples: int,
    hits_ge_080: int,
    hits_ge_125: int,
    is_stage3_refiner: bool = False,
) -> str:
    """Classify a template strictly using unbiased blind Stage-1/2 QUICK samples."""
    if is_stage3_refiner or template_id in STAGE3_REFINER_ONLY_IDS:
        return "STAGE3_REFINER_ONLY_EXCLUDED"
    if template_id in BLACKLISTED_STAGE12_TEMPLATES:
        return "BLACKLISTED_STAGE12"
    if blind_samples < 100:
        return "IN_PROGRESS"
    rate_08 = hits_ge_080 / float(blind_samples)
    if hits_ge_125 == 0 and rate_08 <= 0.015:
        return "BLACKLIST_STAGE12"
    if hits_ge_125 >= 2 or (hits_ge_125 >= 1 and rate_08 >= 0.03) or rate_08 >= 0.04:
        return "PROMOTE_TO_GOOD"
    return "KEEP_WATCH"


def _assert_not_blacklisted_or_stage3(tmpl: dict[str, str], blacklisted: dict[str, dict[str, Any]]) -> None:
    tid = tmpl["id"]
    if tid in STAGE3_REFINER_ONLY_IDS:
        raise ValueError(f"Template {tid} is STAGE3_REFINER_ONLY and forbidden in Stage-1/2 dual-ring")
    if tid in blacklisted:
        raise ValueError(f"Template {tid} is BLACKLISTED for Stage-1/2")
    norm = normalize_skeleton(tmpl["fmt"])
    for b_id, meta in blacklisted.items():
        if normalize_skeleton(str(meta.get("skeleton", ""))) == norm:
            raise ValueError(f"Template {tid} matches blacklisted skeleton {b_id}")


def build_8x4_group(
    *,
    group_index: int,
    wave_prefix: str,
    category_id: str,
    dataset_id: str,
    field_id: str,
    field_type: str,
    backfill_days: int = 21,
    neutralization: str = "SUBINDUSTRY",
    good_cursor: int = 0,
    unv_cursor: int = 0,
    good_ring: list[dict[str, str]] | None = None,
    unv_ring: list[dict[str, str]] | None = None,
    blacklisted: dict[str, dict[str, Any]] | None = None,
    validator: ExprValidator | None = None,
) -> tuple[list[dict[str, Any]], int, int]:
    """Build one 8*4=32 group: 2*8 verified GOOD (1G01, 2G02) FIRST, then 2*8 UNVERIFIED (3U01, 4U02)."""
    g_ring = list(GOOD_STAGE12_RING if good_ring is None else good_ring)
    u_ring = list(UNVERIFIED_STAGE12_RING if unv_ring is None else unv_ring)
    bl = BLACKLISTED_STAGE12_TEMPLATES if blacklisted is None else blacklisted
    ev = validator or ExprValidator()

    if len(g_ring) < 8:
        raise ValueError(f"GOOD ring must have >= 8 skeletons for 2*8 group, got {len(g_ring)}")
    if len(u_ring) < 8:
        raise ValueError(f"UNVERIFIED ring must have >= 8 skeletons for 2*8 group, got {len(u_ring)}")

    picked_good = [g_ring[(good_cursor + i) % len(g_ring)] for i in range(8)]
    picked_unv = [u_ring[(unv_cursor + i) % len(u_ring)] for i in range(8)]
    next_good_cursor = (good_cursor + 8) % len(g_ring)
    next_unv_cursor = (unv_cursor + 8) % len(u_ring)

    for tmpl in picked_good + picked_unv:
        _assert_not_blacklisted_or_stage3(tmpl, bl)

    x_expr = f"ts_backfill(vec_avg({field_id}), {backfill_days})" if field_type.upper() == "VECTOR" else f"ts_backfill({field_id}, {backfill_days})"
    neut_tag = {"SUBINDUSTRY": "SUB", "COUNTRY": "CTY", "REVERSION_AND_MOMENTUM": "RAM", "CROWDING": "CRD"}.get(neutralization, neutralization[:3])
    settings = {
        "region": "EUR",
        "universe": "TOP1200",
        "delay": 1,
        "neutralization": neutralization,
        "decay": 0,
        "truncation": 0.04,
        "pasteurization": "ON",
        "unitHandling": "VERIFY",
        "nanHandling": "ON",
        "maxTrade": "OFF",
        "visualization": False,
        "simulationMode": "QUICK",
    }

    batch_slices = [
        ("1G01", "GOOD", picked_good[0:4]),
        ("2G02", "GOOD", picked_good[4:8]),
        ("3U01", "UNVERIFIED", picked_unv[0:4]),
        ("4U02", "UNVERIFIED", picked_unv[4:8]),
    ]
    specs: list[dict[str, Any]] = []
    for slot_code, pool_name, slice_tmpls in batch_slices:
        items: list[dict[str, Any]] = []
        for tmpl in slice_tmpls:
            pos_expr = tmpl["fmt"].format(x=x_expr)
            neg_expr = f"reverse({pos_expr})"
            for expr in (pos_expr, neg_expr):
                rep = ev.validate(expr, settings=settings, queue_type="NORMAL")
                if not rep.valid:
                    raise ValueError(f"Invalid expr for {tmpl['id']}: {rep.errors} | {expr}")
                items.append({
                    "expression": expr,
                    "source_side": tmpl["side"],
                    "template_id": tmpl["id"],
                    "primary_field_id": field_id,
                    "rotation_pool": pool_name,
                    "rotation_stage": "BLIND_STAGE12",
                    "category_id": category_id,
                })
        bid = f"{wave_prefix}-G{group_index:03d}-{slot_code}-{neut_tag}-{dataset_id.upper()}"
        specs.append({
            "batch_id": bid,
            "campaign_id": f"R1-EUR-TOP1200-8X4-{category_id}-{dataset_id}",
            "hypothesis_id": f"HYP-R1-UNLIT-{category_id.upper()}-{dataset_id.upper()}",
            "queue_type": "NORMAL",
            "source_side": "MIXED_4_4",
            "region": "EUR",
            "universe": "TOP1200",
            "dataset_id": dataset_id,
            "category_id": category_id,
            "rotation_group": group_index,
            "rotation_pool": pool_name,
            "rotation_slot": slot_code,
            "simulation_mode": "QUICK",
            "settings": settings,
            "items": items,
        })
    return specs, next_good_cursor, next_unv_cursor


def export_dual_ring_registry(path: Path, *, good_cursor: int, unv_cursor: int, updated_at: str) -> None:
    payload = {
        "schema_version": "route1_dual_ring_8x4_v1",
        "updated_at": updated_at,
        "format": "8x4 = 32 per group (1G01+2G02 = 16 verified GOOD first, 3U01+4U02 = 16 UNVERIFIED second)",
        "stage3_separation_rule": "Stage-3 secondary-refinement templates NEVER count into blind Stage-1/2 stats or GOOD ring.",
        "blacklist_rule": "Blind Stage-1/2 >= 100 samples with 0 >= 1.25 and <= 1.5% >= 0.80 -> permanently BLACKLISTED.",
        "cursors": {"good_cursor": good_cursor, "unv_cursor": unv_cursor},
        "good_ring_count": len(GOOD_STAGE12_RING),
        "unverified_ring_count": len(UNVERIFIED_STAGE12_RING),
        "blacklisted_count": len(BLACKLISTED_STAGE12_TEMPLATES),
        "stage3_excluded_count": len(STAGE3_REFINER_ONLY_IDS),
        "good_ring": GOOD_STAGE12_RING,
        "unverified_ring": UNVERIFIED_STAGE12_RING,
        "blacklisted_templates": BLACKLISTED_STAGE12_TEMPLATES,
        "stage3_refiner_only_ids": sorted(STAGE3_REFINER_ONLY_IDS),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
