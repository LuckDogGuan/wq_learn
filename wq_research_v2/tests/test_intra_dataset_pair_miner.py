"""Unit tests for intra_dataset_pair_miner (<=2-category & Decision #3 compliance)."""
from __future__ import annotations

import pytest

from wq_research_v2.intra_dataset_pair_miner import (
    build_mode_a_expressions,
    build_strict_2cat_multileg_expr,
    find_intra_dataset_pairs,
)


def _field(fid: str, ds: str, cat: str, ftype: str = "MATRIX", cov: float = 0.85, dcov: float = 0.90):
    return {
        "id": fid,
        "dataset": {"id": ds},
        "category": {"id": cat},
        "type": ftype,
        "coverage": cov,
        "dateCoverage": dcov,
        "alphaCount": 0,
    }


def test_find_intra_dataset_pairs_matches_economic_rules_and_skips_traps():
    raw = [
        _field("positive_sentiment_score", "earnings_sent_matrix", "earnings"),
        _field("negative_sentiment_score", "earnings_sent_matrix", "earnings"),
        _field("event_start_days", "news59", "news", ftype="VECTOR"),
        _field("event_stop_days", "news59", "news", ftype="VECTOR"),
        _field("active_accounts", "institutions6", "institutions", ftype="VECTOR"),
        _field("total_accounts", "institutions6", "institutions", ftype="VECTOR"),
        _field("sentiment_weighting_method1", "earnings_sent_matrix", "earnings"),
        _field("sentiment_weighting_method2", "earnings_sent_matrix", "earnings"),
        # Low coverage should be excluded
        _field("buy_volume", "imbalance5", "imbalance", cov=0.40),
        _field("sell_volume", "imbalance5", "imbalance", cov=0.90),
        # Substring trap: 'pos' inside 'posting' must NOT match 'neg'
        _field("avg_days_job_posting_active", "macro27", "macro"),
        _field("avg_days_job_negting_active", "macro27", "macro"),
    ]
    pairs = find_intra_dataset_pairs(raw, min_coverage=0.75, min_date_coverage=0.60)
    labels = {(p.dataset_id, p.field_a, p.field_b, p.family) for p in pairs}
    assert ("earnings_sent_matrix", "positive_sentiment_score", "negative_sentiment_score", "POLARITY_SPREAD") in labels
    assert ("news59", "event_start_days", "event_stop_days", "TERM_OR_WINDOW") in labels
    assert ("institutions6", "active_accounts", "total_accounts", "DISPERSION_OR_SNR") in labels
    assert ("earnings_sent_matrix", "sentiment_weighting_method1", "sentiment_weighting_method2", "TERM_OR_WINDOW") in labels
    assert all(p.dataset_id != "imbalance5" for p in pairs)
    assert all(p.dataset_id != "macro27" for p in pairs)

    # All Mode A expressions must be valid Gold-81, 1 category, zero +/*/trade_when
    for p in pairs:
        cands = build_mode_a_expressions(p)
        assert len(cands) >= 2
        for c in cands:
            assert c.category_count == 1
            assert "+" not in c.expression and "*" not in c.expression and "trade_when" not in c.expression


def test_strict_2cat_multileg_enforces_redline_8():
    leg_m = ("model", "model39", "mdl39_d1_val_mo_region_rank", "group_zscore(ts_backfill(mdl39_d1_val_mo_region_rank, 21), industry)")
    leg_e1 = ("earnings", "earnings_sent_matrix", "sentiment_weighting_method2", "reverse(group_zscore(ts_backfill(sentiment_weighting_method2, 66), industry))")
    leg_e2 = ("earnings", "earnings_sent_matrix", "positive_sentiment_score", "group_zscore(ts_backfill(positive_sentiment_score, 21), subindustry)")
    leg_r = ("risk", "risk70", "rsk70_mfm2_euetrd_shortint", "reverse(group_zscore(ts_backfill(rsk70_mfm2_euetrd_shortint, 21), industry))")

    # 3 legs across ONLY 2 categories (model + earnings + earnings) -> ALLOWED (effective=2)!
    c_ok = build_strict_2cat_multileg_expr(leg_m, leg_e1, leg_e2)
    assert c_ok is not None
    assert c_ok.category_count == 2
    assert c_ok.mode == "MODE_C_STRICT_2CAT"

    # 2 legs in 1 category (earnings + earnings) -> MODE_B_INTRA_CAT_MULTI (effective=1)!
    c_1cat = build_strict_2cat_multileg_expr(leg_e1, leg_e2)
    assert c_1cat is not None
    assert c_1cat.category_count == 1
    assert c_1cat.mode == "MODE_B_INTRA_CAT_MULTI"

    # 3 categories (model + earnings + risk) -> HARD BLOCKED!
    with pytest.raises(ValueError, match="Redline #8"):
        build_strict_2cat_multileg_expr(leg_m, leg_e1, leg_r)
