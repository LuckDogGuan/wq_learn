"""Offline unit tests for low-memory RA-Only D1 multi-market campaign builder & auto early-stop."""
from __future__ import annotations

import json
from types import SimpleNamespace

from test_sim_runner_and_ledger import _MockClient
from wq_research_v2 import daemon_ra_runner as daemon
from wq_research_v2.daemon_ra_runner import (
    ADMIN_WL13229_KH94146_CANDIDATE_TEMPLATES,
    CURATED_RA_D1_CAMPAIGNS,
    DIVERSE_STAGE12_TEMPLATE_PACKS,
    HIGH_BASE_MULTI_MARKET_ORDER,
    build_normal_reserve_specs,
    build_ra_campaign_specs,
    collect_region_runnable_window,
    interleave_specs_by_campaign_waves,
    load_normal_spec,
    resolve_quota_queue_policy,
    select_stage12_templates,
    should_early_stop_dataset,
    should_shelve_stalled_seed,
    should_stop_rolling_window,
)
import pytest
from wq_research_v2.expr_validator import ExprValidator
from wq_research_v2.ledger_store import LedgerStore
from wq_research_v2.quota_tracker import current_est_platform_date


def test_daemon_dispatches_normal_spec_published_while_idle(tmp_path, monkeypatch):
    ledger_path = tmp_path / "ledger.db"
    ledger_factory = lambda: LedgerStore(ledger_path)
    client = _MockClient()
    client.authenticate = client.start_background_monitors = client.close = lambda: None
    monkeypatch.setattr(daemon, "LedgerStore", ledger_factory)
    monkeypatch.setattr(daemon, "BrainAuthSession", lambda **kwargs: client)
    monkeypatch.setattr(daemon, "CURATED_RA_D1_CAMPAIGNS", [])
    monkeypatch.setattr(daemon, "NORMAL_RESERVE_CAMPAIGNS", [])
    monkeypatch.setattr(daemon, "export_funnel_snapshot", lambda *args, **kwargs: None)
    path = tmp_path / "RA-v4-EUR-SAMPLE.json"
    spec = {
        "batch_id": path.stem, "queue_type": "NORMAL", "simulation_mode": "QUICK",
        "region": "EUR", "universe": "TOP2500", "dataset_id": "model77",
        "settings": {"region": "EUR", "universe": "TOP2500", "delay": 1},
        "items": [{"expression": "rank(close)"}, {"expression": "rank(open)"}],
    }

    def publish_then_stop(seconds):
        assert seconds == 300
        if not path.exists():
            path.write_text(json.dumps(spec), encoding="utf-8")
        else:
            raise KeyboardInterrupt

    monkeypatch.setattr(daemon, "time", SimpleNamespace(sleep=publish_then_stop))
    with pytest.raises(KeyboardInterrupt):
        daemon.run_ra_production_loop(
            regions=["EUR"], include_stage23_refiner=False,
            sleep_between_batches_sec=0, normal_spec_dir=tmp_path,
        )
    assert client.post_calls == 1
    ledger = ledger_factory()
    try:
        assert ledger.get_task_status(f"{path.stem}-000") == "COMPLETED_QUICK"
        assert ledger.get_task_status(f"{path.stem}-001") == "COMPLETED_QUICK"
    finally:
        ledger.close()

    spec["items"][0]["settings_override"] = {"region": "GLB"}
    path.write_text(json.dumps(spec), encoding="utf-8")
    with pytest.raises(ValueError, match="changes the batch coordinates"):
        load_normal_spec(path, ["EUR"], 8)


def test_normal_reserve_is_region_scoped_quick_and_valid():
    assert build_normal_reserve_specs(["KOR", "EUR"], "5:5") == []
    specs = build_normal_reserve_specs(["USA", "ASI", "KOR"], "5:5")
    assert len(specs) == 64
    assert len({spec["batch_id"] for spec in specs}) == len(specs)
    assert {spec["region"] for spec in specs} == {"USA", "ASI"}
    validator = ExprValidator()
    for spec in specs:
        assert spec["queue_type"] == "NORMAL"
        assert spec["stage12_mode"] == "QUICK"
        assert spec["settings"]["delay"] == 1
        assert len(spec["items"]) == 8
        for item in spec["items"]:
            result = validator.validate(item["expression"], spec["settings"], queue_type="NORMAL")
            assert result.valid, result.errors


def test_all_curated_ra_d1_campaign_specs_pass_static_validator() -> None:
    specs = build_ra_campaign_specs(include_dual_branch=True, include_alt_neut=True)
    assert len(specs) > 250

    # Zero batch_id collisions (prevents SQLite INSERT OR REPLACE overwriting sibling fields!)
    batch_ids = [s["batch_id"] for s in specs]
    assert len(batch_ids) == len(set(batch_ids)), "Duplicate batch_id detected!"

    covered_regions = {s["region"] for s in specs}
    assert set(HIGH_BASE_MULTI_MARKET_ORDER).issubset(covered_regions)

    # Build alpha0 field map for UNUSED_ALPHA0 specs
    alpha0_map: dict[str, int] = {}
    for camp in CURATED_RA_D1_CAMPAIGNS:
        if camp["queue_type"] == "UNUSED_ALPHA0":
            for f in camp.get("fields") or []:
                alpha0_map[f] = 0
            for _, expr in camp.get("custom_base_exprs") or []:
                for tok in expr.replace("(", " ").replace(")", " ").replace(",", " ").split():
                    if tok.startswith((
                        "oth496_",
                        "raw_volume_indicator_",
                        "normalized_volume_indicator_",
                        "put_call_",
                        "implied_volatility_",
                        "mean_revisioncluster_",
                        "analyst_count_lowering_",
                        "analyst_recommendation_",
                    )):
                        alpha0_map[tok] = 0

    validator = ExprValidator()
    total_exprs = 0
    admin_cnt = 0
    top_cnt = 0
    for spec in specs:
        assert spec["settings"]["delay"] == 1
        assert spec["settings"]["visualization"] is False
        if spec["region"] in ("ASI", "HKG", "KOR"):
            assert spec["settings"]["maxTrade"] == "ON"
        for item in spec["items"]:
            rep = validator.validate(
                item["expression"],
                spec["settings"],
                queue_type=spec["queue_type"],
                field_alpha_counts=alpha0_map if spec["queue_type"] == "UNUSED_ALPHA0" else None,
            )
            assert rep.valid, f"Failed {spec['batch_id']} -> {item['expression']}: {rep.errors}"
            total_exprs += 1
            if item["source_side"] == "ADMIN_ORIGINAL":
                admin_cnt += 1
            elif item["source_side"] == "TOP100_2026Q4":
                top_cnt += 1

    assert total_exprs >= 2500
    assert admin_cnt == top_cnt


def test_country_neutralization_blocked_on_single_country_regions() -> None:
    validator = ExprValidator()
    for reg, uni in [("USA", "TOP3000"), ("CHN", "TOP2000U"), ("DEU", "TOP500"), ("HKG", "TOP800")]:
        rep = validator.validate(
            "rank(ts_mean(close, 22))",
            {"region": reg, "universe": uni, "delay": 1, "neutralization": "COUNTRY", "visualization": False},
        )
        assert not rep.valid
        assert any("Invalid neutralization 'COUNTRY'" in e for e in rep.errors)

    for reg, uni in [("EUR", "TOP2500"), ("GLB", "TOP3000"), ("ASI", "MINVOL1M"), ("AMR", "TOP600")]:
        rep = validator.validate(
            "rank(ts_mean(close, 22))",
            {"region": reg, "universe": uni, "delay": 1, "neutralization": "COUNTRY", "visualization": False},
        )
        assert rep.valid, rep.errors


def test_round_robin_interleave_preserves_all_specs_and_rotates_markets() -> None:
    specs = build_ra_campaign_specs(include_dual_branch=False, include_alt_neut=False)
    rr = interleave_specs_by_campaign_waves(specs, max_slots=4, waves_per_turn=1)
    assert len(rr) == len(specs)
    # First 18 specs (USA 4 + ASI 4 + EUR 4 + GLB 2 + HKG 4) must already hit all Tier-1 High-Base winners!
    early_regions = {s["region"] for s in rr[:18]}
    assert {"USA", "ASI", "EUR", "GLB"}.issubset(early_regions)


def test_auto_early_stop_demotes_weak_and_chn_double_negative_mirage(tmp_path) -> None:
    ledger = LedgerStore(tmp_path / "early_stop.db")
    try:
        est = current_est_platform_date()
        ledger.create_batch(
            "B-WEAK", hypothesis_id="H1", queue_type="UNUSED_ALPHA0", source_side="MIXED_4_4",
            region="CHN", universe="TOP2000U", delay=1, simulation_mode="FULL", slots_required=1,
        )
        for i in range(50):
            tid = f"T-WEAK-{i}"
            ledger.upsert_sim_task({
                "task_id": tid,
                "batch_id": "B-WEAK",
                "payload_fingerprint": f"fp-w-{i}",
                "canonical_dedup_key": f"dk-w-{i}",
                "source_side": "ADMIN_ORIGINAL",
                "queue_type": "UNUSED_ALPHA0",
                "region": "CHN",
                "universe": "TOP2000U",
                "delay": 1,
                "dataset_id": "other496",
                "primary_field_id": "f1",
                "simulation_mode": "FULL",
                "expression": f"rank(f_{i})",
                "settings_json": '{"region":"CHN","delay":1}',
                "status": "SUBMITTED",
                "est_platform_date": est,
            })
            # Even huge negative Sharpe (-2.26 from CHN borrow cost drag) MUST early stop if 0 positive hits!
            ledger.mark_task_completed(
                tid, simulation_mode="FULL", alpha_id=f"A{i}",
                sharpe=-2.26, fitness=-1.53, turnover=0.07, margin=-0.0016,
            )

        stop_weak, stats_weak = should_early_stop_dataset(
            ledger, region="CHN", universe="TOP2000U", dataset_id="other496", min_completed=48,
        )
        assert stop_weak is True
        assert stats_weak["completed"] == 50
        assert stats_weak["hits_08"] == 0
        stop_other_pool, stats_other_pool = should_early_stop_dataset(
            ledger, region="CHN", universe="OTHER_POOL", dataset_id="other496", min_completed=48,
        )
        assert not stop_other_pool
        assert stats_other_pool["completed"] == 0

        # Add one strong POSITIVE hit -> must NOT early stop
        ledger.mark_task_completed(
            "T-WEAK-0", simulation_mode="FULL", alpha_id="A0",
            sharpe=1.45, fitness=0.95, turnover=0.10, margin=0.0015,
        )
        stop_strong, stats_strong = should_early_stop_dataset(
            ledger, region="CHN", universe="TOP2000U", dataset_id="other496", min_completed=48,
        )
        assert stop_strong is False
        assert stats_strong["hits_strong"] == 1
    finally:
        ledger.close()


def test_daily_summary_keys_and_funnel_export(tmp_path) -> None:
    ledger = LedgerStore(tmp_path / "test_ledger.db")
    try:
        stats = ledger.compute_daily_summary(current_est_platform_date())
        assert "full_valid_completed_count" in stats
        assert "quick_screened_count" in stats
    finally:
        ledger.close()


def test_admin_template_ratio_5_5_to_8_2_and_stalled_seed_stop_loss() -> None:
    t_55 = select_stage12_templates("5:5")
    assert len(t_55) == 8
    assert sum(1 for t in t_55 if t["side"] == "ADMIN_ORIGINAL") == 4
    assert sum(1 for t in t_55 if t["side"] == "TOP100_2026Q4") == 4

    t_82 = select_stage12_templates("8:2")
    assert len(t_82) == 8
    assert sum(1 for t in t_82 if t["side"] == "ADMIN_ORIGINAL") == 6
    assert sum(1 for t in t_82 if t["side"] == "TOP100_2026Q4") == 2

    validator = ExprValidator()
    for t in ADMIN_WL13229_KH94146_CANDIDATE_TEMPLATES:
        rep = validator.validate(
            t["fmt"].format(x="ts_backfill(mdl31_ab1_ass_tvr_last_qtr, 21)"),
            {"region": "USA", "universe": "TOP3000", "delay": 1, "neutralization": "SUBINDUSTRY", "decay": 0, "truncation": 0.04},
        )
        assert rep.valid, f"Admin candidate template invalid: {t['id']} -> {rep.errors}"

    shelve1, tag1 = should_shelve_stalled_seed(2, False, max_opt_rounds=3)
    assert not shelve1 and tag1 == "ACTIVE_ELIGIBLE"
    shelve2, tag2 = should_shelve_stalled_seed(3, False, max_opt_rounds=3)
    assert shelve2 and tag2 == "STALLED_DORMANT_AFTER_3_ROUNDS"
    shelve3, tag3 = should_shelve_stalled_seed(3, True, max_opt_rounds=3)
    assert not shelve3 and tag3 == "ACTIVE_ELIGIBLE"


def test_diverse_template_packs_and_quota_4000_alpha0_switch() -> None:
    validator = ExprValidator()
    for pack_name in ("admin_ts_regime", "nonlinear_tail_group"):
        assert pack_name in DIVERSE_STAGE12_TEMPLATE_PACKS
        tpls = select_stage12_templates("5:5", template_pack=pack_name)
        assert len(tpls) == 8
        assert sum(1 for t in tpls if t["side"] == "ADMIN_ORIGINAL") == 4
        assert sum(1 for t in tpls if t["side"] == "TOP100_2026Q4") == 4
        for t in tpls:
            rep = validator.validate(
                t["fmt"].format(x="ts_backfill(mdl110_value, 21)"),
                {"region": "EUR", "universe": "TOP2500", "delay": 1, "neutralization": "SUBINDUSTRY", "decay": 0, "truncation": 0.04},
            )
            assert rep.valid, f"Diverse template invalid: {pack_name}/{t['id']} -> {rep.errors}"

    # Strictly sequential: below 4500 normal -> NORMAL_ONLY (NO concurrent mixing with Alphas=0!)
    m1, _ = resolve_quota_queue_policy(1500, normal_done=950, alpha0_switch_threshold=4500, daily_target=4500, has_pending_normal=True, has_pending_alpha0=True)
    assert m1 == "NORMAL_ONLY"
    # Even if total day_done >= 4500 (due to prior alpha0), if normal_done < 4500 -> still NORMAL_ONLY!
    m1b, _ = resolve_quota_queue_policy(4600, normal_done=4450, alpha0_switch_threshold=4500, daily_target=4500, has_pending_normal=True, has_pending_alpha0=True)
    assert m1b == "NORMAL_ONLY"
    # If normal queue is temporarily exhausted below 4500, must NOT prematurely fallback to ALPHA0_EXEMPT_ONLY!
    m1c, _ = resolve_quota_queue_policy(3384, normal_done=3384, alpha0_switch_threshold=4500, daily_target=4500, has_pending_normal=False, has_pending_alpha0=True)
    assert m1c == "SLEEP_CAP_REACHED"
    # Once normal_done >= 4500 (or slight overshoot like 4520) with pending Alphas=0 -> switch to ALPHA0_EXEMPT_ONLY!
    m2, _ = resolve_quota_queue_policy(4550, normal_done=4500, alpha0_switch_threshold=4500, daily_target=4500, has_pending_normal=True, has_pending_alpha0=True)
    assert m2 == "ALPHA0_EXEMPT_ONLY"
    m2b, _ = resolve_quota_queue_policy(4580, normal_done=4520, alpha0_switch_threshold=4500, daily_target=4500, has_pending_normal=True, has_pending_alpha0=True)
    assert m2b == "ALPHA0_EXEMPT_ONLY"
    # API remaining <= 80 -> safety sleep (default)
    m3, _ = resolve_quota_queue_policy(4550, normal_done=4500, alpha0_switch_threshold=4500, daily_target=4500, api_remaining=60, has_pending_normal=True, has_pending_alpha0=True)
    assert m3 == "SLEEP_CAP_REACHED"
    # With allow_alpha0_below_floor=True (5,000 full burn -> switch to FREE Alphas=0 Stage 1-2!)
    m3b, _ = resolve_quota_queue_policy(
        4840, normal_done=4840, alpha0_switch_threshold=5000, daily_target=5000,
        api_remaining=12, has_pending_normal=True, has_pending_alpha0=True,
        api_remaining_floor=16, allow_alpha0_below_floor=True,
    )
    assert m3b == "ALPHA0_EXEMPT_ONLY"
    assert not should_stop_rolling_window(
        window_est_day="2026-12-02", live_est_day="2026-12-02",
        q_mode="ALPHA0_EXEMPT_ONLY", normal_done=4840, completed_in_win=64,
        alpha0_switch_threshold=5000, daily_target=5000, has_pending_alpha0=True,
        api_remaining=12, api_remaining_floor=16, allow_alpha0_below_floor=True,
    )
    # Above daily_target and NO pending Alphas=0 -> sleep
    m4, _ = resolve_quota_queue_policy(4500, normal_done=4500, alpha0_switch_threshold=4500, daily_target=4500, has_pending_normal=True, has_pending_alpha0=False)
    assert m4 == "SLEEP_CAP_REACHED"


def test_region_window_drains_one_region_and_keeps_campaigns_independent() -> None:
    from collections import deque

    eur_model = {"region": "EUR", "dataset_id": "model25", "runnable": True}
    eur_analyst = {"region": "EUR", "dataset_id": "analyst11", "runnable": True}
    usa = {"region": "USA", "dataset_id": "model31", "runnable": True}
    queues = {
        "EUR": deque([{"region": "EUR", "runnable": False}, eur_model, eur_analyst, eur_model]),
        "USA": deque([usa]),
    }
    def prepare(spec):
        return spec if spec["runnable"] else None

    assert collect_region_runnable_window(queues, ["EUR", "USA"], window_size=2, prepare_fn=prepare) == [
        eur_model, eur_analyst,
    ]
    assert collect_region_runnable_window(queues, ["EUR", "USA"], window_size=2, prepare_fn=prepare) == [eur_model]
    assert collect_region_runnable_window(queues, ["EUR", "USA"], window_size=2, prepare_fn=prepare) == [usa]


def test_should_stop_rolling_window_halts_alpha0_immediately_on_est_day_rollover() -> None:
    # Same EST day in ALPHA0_EXEMPT_ONLY -> continue window
    assert not should_stop_rolling_window(
        window_est_day="2026-11-27",
        live_est_day="2026-11-27",
        q_mode="ALPHA0_EXEMPT_ONLY",
        normal_done=4504,
        completed_in_win=64,
        alpha0_switch_threshold=4500,
        daily_target=4500,
        has_pending_alpha0=True,
        api_remaining=520,
    )
    # EST midnight rollover (13:00 CST) -> MUST halt ALPHA0_EXEMPT_ONLY immediately (INEFF-40 fix!)
    assert should_stop_rolling_window(
        window_est_day="2026-11-27",
        live_est_day="2026-11-28",
        q_mode="ALPHA0_EXEMPT_ONLY",
        normal_done=4504,
        completed_in_win=8,
        alpha0_switch_threshold=4500,
        daily_target=4500,
        has_pending_alpha0=True,
        api_remaining=5000,
    )
    # NORMAL_ONLY reaching alpha0_switch_threshold -> stop window to trigger Phase-2 switch
    assert should_stop_rolling_window(
        window_est_day="2026-11-28",
        live_est_day="2026-11-28",
        q_mode="NORMAL_ONLY",
        normal_done=4488,
        completed_in_win=16,
        alpha0_switch_threshold=4500,
        daily_target=4500,
        has_pending_alpha0=True,
        api_remaining=496,
    )


def test_load_alpha0_spec_validates_d1_purity_and_rejects_invalid(tmp_path) -> None:
    import json
    import pytest
    from wq_research_v2.daemon_ra_runner import load_alpha0_spec

    valid_spec = {
        "batch_id": "RA-R1-ALPHA0-20261202-EUR-TOP1200-001-NEWS20",
        "queue_type": "UNUSED_ALPHA0",
        "source_side": "MIXED_4_4",
        "region": "EUR",
        "universe": "TOP1200",
        "dataset_id": "news20",
        "simulation_mode": "QUICK",
        "field_alpha_counts": {"nws20_multiple_comp_d1_qep": 0},
        "settings": {
            "region": "EUR",
            "universe": "TOP1200",
            "delay": 1,
            "neutralization": "SUBINDUSTRY",
            "decay": 0,
            "truncation": 0.04,
            "visualization": False,
        },
        "items": [
            {"expression": "group_rank(ts_decay_linear(ts_backfill(vec_avg(nws20_multiple_comp_d1_qep), 21), 10), subindustry)"}
        ],
    }
    p = tmp_path / f"{valid_spec['batch_id']}.json"
    p.write_text(json.dumps(valid_spec), encoding="utf-8")
    loaded = load_alpha0_spec(p, ["EUR"], 8)
    assert loaded["queue_type"] == "UNUSED_ALPHA0"
    assert loaded["field_alpha_counts"]["nws20_multiple_comp_d1_qep"] == 0

    bad = dict(valid_spec, field_alpha_counts={"nws20_multiple_comp_d1_qep": 3})
    p.write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(ValueError):
        load_alpha0_spec(p, ["EUR"], 8)

    bad_delay = dict(valid_spec, settings={**valid_spec["settings"], "delay": 0})
    p.write_text(json.dumps(bad_delay), encoding="utf-8")
    with pytest.raises(ValueError):
        load_alpha0_spec(p, ["EUR"], 8)
