"""Unit tests for Route 1 8x4 dual-ring template rotation, blacklist gate, and Stage-3 separation."""
from __future__ import annotations

import json
import re

import pytest

from wq_research_v2.daemon_ra_runner import load_normal_spec
from wq_research_v2.route1_dual_ring import (
    ALLOWED_DECAY_VALUES,
    BLACKLISTED_STAGE12_TEMPLATES,
    DEFAULT_DECAY_OPERATOR_WINDOWS,
    GOOD_STAGE12_RING,
    STAGE12_DECAY,
    STAGE3_REFINER_ONLY_IDS,
    STAGE3PLUS_DECAY_VALUES,
    UNVERIFIED_STAGE12_RING,
    build_8x4_group,
    evaluate_stage12_template_status,
    is_blind_stage12_task,
)


def test_8x4_group_puts_16_good_before_16_unverified_and_rotates_both_rings(tmp_path) -> None:
    specs1, gc1, uc1 = build_8x4_group(
        group_index=0,
        wave_prefix="010_RA-R1-W4-20261202",
        category_id="sentiment",
        dataset_id="sentiment27",
        field_id="snt27_relpopularity1",
        field_type="VECTOR",
        good_cursor=0,
        unv_cursor=0,
    )
    assert len(specs1) == 4
    assert [s["rotation_slot"] for s in specs1] == ["1G01", "2G02", "3U01", "4U02"]
    assert [s["rotation_pool"] for s in specs1] == ["GOOD", "GOOD", "UNVERIFIED", "UNVERIFIED"]
    # Batch IDs sort strictly GOOD (1G01, 2G02) BEFORE UNVERIFIED (3U01, 4U02)
    bids = [s["batch_id"] for s in specs1]
    assert bids == sorted(bids)
    assert sum(len(s["items"]) for s in specs1) == 32
    assert gc1 == 8 and uc1 == 8

    # Every batch passes load_normal_spec
    for sp in specs1:
        p = tmp_path / f"{sp['batch_id']}.json"
        p.write_text(json.dumps(sp), encoding="utf-8")
        loaded = load_normal_spec(p, ["EUR"], 8)
        assert loaded["universe"] == "TOP1200"
        assert loaded["settings"]["delay"] == 1

    specs2, gc2, uc2 = build_8x4_group(
        group_index=1,
        wave_prefix="010_RA-R1-W4-20261202",
        category_id="macro",
        dataset_id="macro27",
        field_id="avg_days_job_posting_active",
        field_type="VECTOR",
        good_cursor=gc1,
        unv_cursor=uc1,
    )
    g_ids_1 = {it["template_id"] for sp in specs1[:2] for it in sp["items"]}
    g_ids_2 = {it["template_id"] for sp in specs2[:2] for it in sp["items"]}
    assert g_ids_1.isdisjoint(g_ids_2)
    assert gc2 == 16 and uc2 == 16

    _, gc3, uc3 = build_8x4_group(
        group_index=2,
        wave_prefix="010_RA-R1-W4-20261202",
        category_id="earnings",
        dataset_id="earnings_sent_matrix",
        field_id="sentiment_weighting_method2",
        field_type="MATRIX",
        good_cursor=gc2,
        unv_cursor=uc2,
    )
    assert gc3 == (gc2 + 8) % len(GOOD_STAGE12_RING)
    assert uc3 == (uc2 + 8) % len(UNVERIFIED_STAGE12_RING)


def test_blacklist_and_stage3_separation_hard_gates() -> None:
    assert evaluate_stage12_template_status(
        template_id="R1-test-poor", blind_samples=100, hits_ge_080=1, hits_ge_125=0
    ) == "BLACKLIST_STAGE12"
    assert evaluate_stage12_template_status(
        template_id="R1-test-strong", blind_samples=100, hits_ge_080=5, hits_ge_125=2
    ) == "PROMOTE_TO_GOOD"
    assert evaluate_stage12_template_status(
        template_id="R1-cd84caf02799", blind_samples=150, hits_ge_080=50, hits_ge_125=30
    ) == "STAGE3_REFINER_ONLY_EXCLUDED"
    assert evaluate_stage12_template_status(
        template_id="any-id", blind_samples=150, hits_ge_080=50, hits_ge_125=30, is_stage3_refiner=True
    ) == "STAGE3_REFINER_ONLY_EXCLUDED"

    assert is_blind_stage12_task("010_RA-R1-W4-G000-1G01-SUB-MACRO27", "QUICK", "group_zscore(ts_backfill(x, 21), industry)")
    assert not is_blind_stage12_task("000_S3-R1-20261202-08-GRQX", "FULL", "min(rank(a), rank(b))")
    assert not is_blind_stage12_task("S3-r1-EUR-M25", "QUICK", "group_zscore(ts_backfill(x, 21), industry)")
    assert not is_blind_stage12_task("RA-R1-NORM-001", "QUICK", "if_else(rank(adv20)>0.45, x, 0)")

    # Injecting a blacklisted or Stage-3 template into ring must raise ValueError!
    bad_ring = [{"id": "R1-00c73524bb41", "side": "ADMIN_ORIGINAL", "fmt": "group_rank(ts_av_diff({x}, 22), industry)"}] + GOOD_STAGE12_RING[:7]
    with pytest.raises(ValueError, match="BLACKLISTED"):
        build_8x4_group(
            group_index=0, wave_prefix="010_TEST", category_id="macro", dataset_id="macro27",
            field_id="avg_days_job_posting_active", field_type="VECTOR", good_ring=bad_ring,
        )

    s3_id = next(iter(STAGE3_REFINER_ONLY_IDS))
    s3_ring = [{"id": s3_id, "side": "ADMIN_ORIGINAL", "fmt": "group_zscore({x}, industry)"}] + GOOD_STAGE12_RING[:7]
    with pytest.raises(ValueError, match="STAGE3_REFINER_ONLY"):
        build_8x4_group(
            group_index=0, wave_prefix="010_TEST", category_id="macro", dataset_id="macro27",
            field_id="avg_days_job_posting_active", field_type="VECTOR", good_ring=s3_ring,
        )

    assert len(BLACKLISTED_STAGE12_TEMPLATES) >= 7


def test_decay_policy_locked_to_0_5_10_20_and_stage12_zero() -> None:
    assert ALLOWED_DECAY_VALUES == (0, 5, 10, 20)
    assert STAGE12_DECAY == 0
    assert STAGE3PLUS_DECAY_VALUES == (5, 10, 20)
    assert DEFAULT_DECAY_OPERATOR_WINDOWS == (5, 10, 20)

    specs, _, _ = build_8x4_group(
        group_index=0,
        wave_prefix="010_DECAY_TEST",
        category_id="macro",
        dataset_id="macro27",
        field_id="avg_days_job_posting_active",
        field_type="VECTOR",
    )
    for sp in specs:
        assert sp["settings"]["decay"] == 0

    decay_op_re = re.compile(r"ts_decay_linear\([^,]+,\s*(\d+)\)")
    for row in GOOD_STAGE12_RING + UNVERIFIED_STAGE12_RING:
        for m in decay_op_re.finditer(row["fmt"]):
            assert int(m.group(1)) in DEFAULT_DECAY_OPERATOR_WINDOWS, row
