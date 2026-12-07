"""Unit tests for fetch_glb_topdiv_theme_metadata.py."""
from __future__ import annotations

import importlib.util
from pathlib import Path

SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "fetch_glb_topdiv_theme_metadata.py"
SPEC = importlib.util.spec_from_file_location("fetch_glb_topdiv_theme_metadata", SCRIPT_PATH)
assert SPEC and SPEC.loader
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


def test_filter_and_enrich_excludes_blocked_and_orders_by_anchor_and_multiplier() -> None:
    rows = [
        {
            "id": "tech_blocked",
            "dataset": {"id": "techindi_model"},
            "category": {"id": "model"},
            "region": "GLB",
            "universe": "TOPDIV3000",
            "delay": 1,
            "type": "MATRIX",
            "coverage": 0.99,
            "dateCoverage": 0.99,
            "pyramidMultiplier": 1.5,
        },
        {
            "id": "finnews_low",
            "dataset": {"id": "finnews_nlp_scores"},
            "category": {"id": "news"},
            "region": "GLB",
            "universe": "TOPDIV3000",
            "delay": 1,
            "type": "MATRIX",
            "coverage": 0.90,
            "dateCoverage": 0.95,
            "pyramidMultiplier": 1.4,
        },
        {
            "id": "ordinary_2x",
            "dataset": {"id": "other635"},
            "category": {"id": "other"},
            "region": "GLB",
            "universe": "TOPDIV3000",
            "delay": 1,
            "type": "VECTOR",
            "coverage": 0.85,
            "dateCoverage": 0.95,
            "pyramidMultiplier": 1.2,
            "alphaCount": 5,
        },
        {
            "id": "official_3x_high",
            "dataset": {"id": "news36"},
            "category": {"id": "news"},
            "region": "GLB",
            "universe": "TOPDIV3000",
            "delay": 1,
            "type": "MATRIX",
            "coverage": 0.92,
            "dateCoverage": 0.96,
            "pyramidMultiplier": 1.3,
            "alphaCount": 1,
        },
        {
            "id": "anl10_cpsfy2_pred_surps_v1_6286",
            "dataset": {"id": "analyst10"},
            "category": {"id": "analyst"},
            "region": "GLB",
            "universe": "TOPDIV3000",
            "delay": 1,
            "type": "MATRIX",
            "coverage": 1.0,
            "dateCoverage": 1.0,
            "pyramidMultiplier": 1.4,
            "alphaCount": 4,
        },
    ]
    out = MOD.filter_and_enrich_theme_rows(rows, official_3x_ids={"official_3x_high"})
    assert [r["id"] for r in out] == [
        "anl10_cpsfy2_pred_surps_v1_6286",
        "official_3x_high",
        "ordinary_2x",
    ]
    assert out[0]["expectedMergedMultiplier"] == 2.4
    assert out[1]["expectedMergedMultiplier"] == 3.3
    assert out[2]["expectedMergedMultiplier"] == 2.2
