"""Unit tests for Route 2 ASI/MINVOL1M/D1 WDS multi-dataset rotation UNUSED_ALPHA0 FULL runner."""
from __future__ import annotations

import ast
import importlib.util
import sqlite3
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
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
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


def test_rotation_specs_exclude_weak_and_blacklisted_datasets():
    from wq_research_v2.field_screener import FieldScreener

    mod = _load_module()
    fs = FieldScreener()
    ids = [sp["dataset_id"] for sp in mod.ROTATION_DATASET_SPECS]
    assert len(ids) >= 12
    assert len(ids) == len(set(ids))
    assert "predictive_starmine" not in ids
    assert "other496" in ids
    assert "multifactor_return_pred" in ids
    for did in ids:
        assert did not in mod.EXCLUDED_DATASETS
        bl, reason = fs.is_dataset_blacklisted("ASI", did)
        assert not bl, f"{did} blacklisted: {reason}"


def test_interleave_dataset_batches_round_robin():
    mod = _load_module()
    grouped = [
        ("ds_a", [{"batch_id": "A1"}, {"batch_id": "A2"}, {"batch_id": "A3"}]),
        ("ds_b", [{"batch_id": "B1"}, {"batch_id": "B2"}]),
        ("ds_c", [{"batch_id": "C1"}]),
    ]
    out = mod.interleave_dataset_batches(grouped, per_round=1)
    assert [b["batch_id"] for b in out] == ["A1", "B1", "C1", "A2", "B2", "A3"]


def test_should_early_stop_dataset_demotes_weak():
    mod = _load_module()
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE sim_tasks (dataset_id TEXT, status TEXT, sharpe REAL)")
    for _ in range(24):
        conn.execute("INSERT INTO sim_tasks VALUES ('weak_ds', 'COMPLETED_FULL', 0.61)")
    for _ in range(24):
        conn.execute("INSERT INTO sim_tasks VALUES ('strong_ds', 'COMPLETED_FULL', 1.45)")
    stop_w, _ = mod.should_early_stop_dataset(conn, "weak_ds")
    stop_s, _ = mod.should_early_stop_dataset(conn, "strong_ds")
    assert stop_w is True
    assert stop_s is False


def test_expansion_vector_wds_neuts_and_rescue_pass_expr_validator():
    from wq_research_v2.expr_validator import ExprValidator

    mod = _load_module()
    validator = ExprValidator()

    # MATRIX with WDS neutralizations
    exp_m = mod.build_dataset_expansion_batches(
        "other496",
        ["oth496_returns100_t"],
        field_type="MATRIX",
        preferred_neuts=["FAST", "REVERSION_AND_MOMENTUM", "STATISTICAL", "COUNTRY"],
    )
    assert len(exp_m) == 1
    assert len(exp_m[0]["items"]) == 8
    assert exp_m[0]["items"][0]["settings_override"]["neutralization"] == "FAST"
    for it in exp_m[0]["items"]:
        s = it["settings_override"]
        assert s["region"] == "ASI"
        assert s["universe"] == "MINVOL1M"
        assert s["delay"] == 1
        assert s["simulationMode"] == "FULL"
        assert s["maxTrade"] == "ON"
        assert s["decay"] in (5, 10, 20)
        rep = validator.validate(it["expression"], s, queue_type="UNUSED_ALPHA0", field_alpha_counts={"oth496_returns100_t": 0})
        assert rep.valid, rep.errors

    # VECTOR strictly wrapped in vec_avg(...)
    exp_v = mod.build_dataset_expansion_batches(
        "ai_equity_alpha",
        ["analyst_sentiment_score_8"],
        field_type="VECTOR",
        preferred_neuts=["SLOW_AND_FAST", "FAST", "COUNTRY", "REVERSION_AND_MOMENTUM"],
    )
    assert len(exp_v) == 1
    for it in exp_v[0]["items"]:
        assert "vec_avg(analyst_sentiment_score_8)" in it["expression"]
        rep = validator.validate(
            it["expression"],
            it["settings_override"],
            queue_type="UNUSED_ALPHA0",
            field_alpha_counts={"analyst_sentiment_score_8": 0},
        )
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
