"""Unit tests for Stage 2-4 maxTrade=ON and Stage 3-4 ts_target_tvr_decay fixed workflow."""
from __future__ import annotations

from wq_research_v2.ra_evaluator import evaluate_turnover_action
from wq_research_v2.route1_dual_ring import build_8x4_group
from wq_research_v2.stage23_refiner import _make_settings as make_s23_settings


def test_stage1_allows_maxtrade_off_and_stage23_defaults_maxtrade_on() -> None:
    specs, _, _ = build_8x4_group(
        group_index=0,
        wave_prefix="015_TEST",
        category_id="news",
        dataset_id="news85",
        field_id="sentiment_overall_average",
        field_type="MATRIX",
    )
    assert all(sp["settings"]["maxTrade"] == "OFF" for sp in specs)
    assert all(sp["settings"]["decay"] == 0 for sp in specs)

    s23 = make_s23_settings("EUR", "TOP1200", "SUBINDUSTRY")
    assert s23["maxTrade"] == "ON"
    assert s23["delay"] == 1


def test_evaluate_turnover_action_includes_maxtrade_and_ts_target_tvr_decay() -> None:
    high = evaluate_turnover_action(0.24, expression="group_zscore(x, industry)", region="EUR")
    assert high["action"] == "REDUCE_HIGH_TURNOVER"
    assert len(high["recommended_steps"]) == 9
    joined = " | ".join(high["recommended_steps"])
    assert "maxTrade='ON'" in joined
    assert "ts_target_tvr_decay(alpha, lambda_min=0, lambda_max=1, target_tvr=0.02)" in joined
    assert "ts_target_tvr_hump" in joined
    assert "ts_decay_linear(x, 5/10/20)" in joined
    assert "ts_backfill" in joined
    assert "if_else(rank(adv20)>0.5" in joined
    assert "bucket(" in joined
    assert "hump(x, hump=0.01)" in joined
    assert "decay ∈ {0, 5, 10, 20}" in joined
    assert "trade_when" in high["forbidden_ops"]
    assert "ts_target_tvr_decay(lambda_max>1)" in high["forbidden_ops"]
    assert "ts_target_tvr_delta_limit(missing_at_gold)" in high["forbidden_ops"]

    low = evaluate_turnover_action(0.05, expression="group_zscore(x, industry)", region="EUR")
    assert low["action"] == "SKIP_LOW_TURNOVER"
    assert low["recommended_steps"] == []
