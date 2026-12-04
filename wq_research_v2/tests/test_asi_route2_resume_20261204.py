"""Unit tests for Route 2 ASI/MINVOL1M/D1 UNUSED_ALPHA0 FULL resume script."""
from __future__ import annotations

import ast
import importlib.util
from pathlib import Path

SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "asi_route2_resume_20261204.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("asi_route2_resume_20261204", SCRIPT_PATH)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def test_ast_clean_and_no_submit_call():
    src = SCRIPT_PATH.read_text(encoding="utf-8")
    tree = ast.parse(src)
    # Ensure no string literal in executable code contains "/submit"
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            # skip module docstring
            if node is tree.body[0].value:
                continue
            assert "/submit" not in node.value


def test_build_unrun_manifest_batches_skips_pilot_and_done():
    mod = _load_module()
    manifest = {
        "batches": [
            {"batch_id": "ASI-A0-PPA-20261203-01", "items": [1, 2]},
            {"batch_id": "ASI-A0-PPA-20261203-02", "items": [1, 2]},
            {"batch_id": "ASI-A0-PPA-20261203-08", "items": [1, 2]},
            {"batch_id": "ASI-A0-PPA-20261203-09", "items": [1, 2]},
        ]
    }
    res = mod.build_unrun_manifest_batches(manifest, {"ASI-A0-PPA-20261203-02"})
    assert [b["batch_id"] for b in res] == ["ASI-A0-PPA-20261203-08", "ASI-A0-PPA-20261203-09"]


def test_expansion_and_rescue_batches_pass_expr_validator():
    from wq_research_v2.expr_validator import ExprValidator

    mod = _load_module()
    validator = ExprValidator()
    exp = mod.build_dataset_expansion_batches("multifactor_return_pred", ["dummy_field_alpha0_a"])
    assert len(exp) == 1
    assert len(exp[0]["items"]) == 8
    for it in exp[0]["items"]:
        s = it["settings_override"]
        assert s["region"] == "ASI"
        assert s["universe"] == "MINVOL1M"
        assert s["delay"] == 1
        assert s["simulationMode"] == "FULL"
        assert s["maxTrade"] == "ON"
        assert s["decay"] in (5, 10, 20)
        rep = validator.validate(it["expression"], s, queue_type="UNUSED_ALPHA0", field_alpha_counts={"dummy_field_alpha0_a": 0})
        assert rep.valid, rep.errors

    nearline = [{
        "alpha_id": "YPlY3Aow",
        "expression": "tail(group_rank(ts_decay_linear(min(rank(ts_backfill(analyst_signal_120d_quantile5, 21)), rank(ts_backfill(short_term_regime2_60d_single_quantile_pred, 21))), 22), subindustry), lower=0.25, upper=0.75, newval=0.5)",
        "settings": {"neutralization": "REVERSION_AND_MOMENTUM", "decay": 8},
        "primary_field_id": "analyst_signal_120d_quantile5",
    }]
    resc = mod.build_nearline_rescue_batches(
        nearline,
        {"analyst_signal_120d_quantile5": 0, "short_term_regime2_60d_single_quantile_pred": 0},
    )
    assert len(resc) >= 1
    for b in resc:
        for it in b["items"]:
            rep = validator.validate(
                it["expression"],
                it["settings_override"],
                queue_type="UNUSED_ALPHA0",
                field_alpha_counts=b["field_alpha_counts"],
            )
            assert rep.valid, rep.errors
