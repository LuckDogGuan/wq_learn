"""Unit tests for OS priority preemption, instant PC monetization, and Region x ATOM/RA discrimination."""
from __future__ import annotations

import json
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from wq_research_v2 import daemon_ra_runner as daemon
from wq_research_v2 import job_os_daily_final as daily_final
from wq_research_v2.alpha_screen_rules import (
    ATOM_CLASS,
    QUALITY_REQUIRED,
    get_d1_profile,
    infer_alpha_type,
    ra_hard,
)
from wq_research_v2.job_callback_engine import JobCallbackEngine
from wq_research_v2.job_os_daily_final import is_safe_check_window
from wq_research_v2.job_os_manager import DailyStageBudget, JobOSManager
from wq_research_v2.job_os_refinement import next_refinement
from wq_research_v2.ledger_store import LedgerStore
from wq_research_v2.ra_evaluator import D1RAEvaluator
from wq_research_v2.runtime_control import RuntimeControl, RuntimeSnapshot


def _make_spec(directory: Path, batch_id: str, region: str, universe: str, mode: str = "FULL",
               expr: str = "rank(field_a)") -> Path:
    path = directory / f"{batch_id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    settings = {
        "region": region, "universe": universe, "delay": 1, "decay": 0,
        "neutralization": "SUBINDUSTRY", "maxTrade": "ON", "simulationMode": mode, "visualization": False,
    }
    path.write_text(json.dumps({
        "batch_id": batch_id, "region": region, "universe": universe, "delay": 1,
        "dataset_id": "ds1", "queue_type": "NORMAL", "simulation_mode": mode,
        "settings": settings, "items": [{"expression": expr}],
    }), encoding="utf-8")
    return path


def _live_checks(*, region: str = "EUR", atom: bool = False, overrides: dict[str, str] | None = None) -> list[dict]:
    """Build realistic live BRAIN is.checks including DATA_DIVERSITY=PENDING and advisory/HT_* rows."""
    overrides = overrides or {}
    rows = [{"name": name, "result": overrides.get(name, "PASS")} for name in sorted(QUALITY_REQUIRED)]
    stability = "LOW_2Y_SHARPE" if atom else "IS_LADDER_SHARPE"
    rows.append({"name": stability, "result": overrides.get(stability, "PASS"), "value": 2.1, "limit": 1.58})
    if region == "ASI":
        rows.extend([
            {"name": "LOW_ASI_JPN_SHARPE", "result": overrides.get("LOW_ASI_JPN_SHARPE", "PASS"), "value": 1.15, "limit": 1.0},
            {"name": "LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO", "result": overrides.get("LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO", "PASS"), "value": 1.80, "limit": 1.65},
            {"name": "LOW_ROBUST_UNIVERSE_RETURNS", "result": overrides.get("LOW_ROBUST_UNIVERSE_RETURNS", "PASS"), "value": 0.05, "limit": 0.04},
        ])
    elif region == "GLB":
        rows.extend([
            {"name": "LOW_GLB_AMER_SHARPE", "result": overrides.get("LOW_GLB_AMER_SHARPE", "PASS"), "value": 1.6, "limit": 1.0},
            {"name": "LOW_GLB_APAC_SHARPE", "result": overrides.get("LOW_GLB_APAC_SHARPE", "PASS"), "value": 1.4, "limit": 1.0},
            {"name": "LOW_GLB_EMEA_SHARPE", "result": overrides.get("LOW_GLB_EMEA_SHARPE", "PASS"), "value": 1.2, "limit": 1.0},
            {"name": "HT_TURNOVER", "result": "WARNING", "value": 0.14, "limit": 0.2},
            {"name": "HT_HIGH_TURNOVER_RETURNS_RATIO", "result": "WARNING", "value": 0.15, "limit": 0.75},
        ])
    elif region == "CHN":
        rows.extend([
            {"name": "LOW_RETURNS", "result": overrides.get("LOW_RETURNS", "PASS"), "value": 0.10, "limit": 0.08},
            {"name": "LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO", "result": overrides.get("LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO", "PASS"), "value": 1.5, "limit": 1.0},
            {"name": "LOW_ROBUST_UNIVERSE_RETURNS", "result": overrides.get("LOW_ROBUST_UNIVERSE_RETURNS", "PASS"), "value": 0.06, "limit": 0.04},
        ])
    rows.extend([
        {"name": "CLUSTER_TEST", "result": "WARNING", "value": 1.1, "limit": 1.58},
        {"name": "DATA_DIVERSITY", "result": "PENDING"},
        {"name": "MATCHES_PYRAMID", "result": "PASS", "effective": 1},
        {"name": "SELF_CORRELATION", "result": "PENDING"},
        {"name": "PROD_CORRELATION", "result": "PENDING"},
        {"name": "REGULAR_SUBMISSION", "result": "PENDING"},
    ])
    return rows


def test_infer_alpha_type_and_region_profiles() -> None:
    assert infer_alpha_type(_live_checks(atom=True)) == "ATOM"
    assert infer_alpha_type(_live_checks(atom=False)) == "RA"
    assert infer_alpha_type([], detail={"classifications": [{"id": ATOM_CLASS}]}) == "ATOM"
    assert infer_alpha_type([], datasets={"f1": "ds1", "f2": "ds1"}, fields=["f1", "f2", "sector"]) == "ATOM"
    assert infer_alpha_type([], datasets={"f1": "ds1", "f2": "ds2"}, fields=["f1", "f2"]) == "RA"
    assert infer_alpha_type([], datasets={"f1": "ds1"}, operators=["inst_pnl"], fields=["f1"]) == "RA"

    glb_atom = get_d1_profile("GLB", "ATOM", "TOPDIV3000")
    assert glb_atom["is_atom"] is True
    assert glb_atom["stability_check"] == "LOW_2Y_SHARPE"
    assert glb_atom["max_batch_size"] == 4
    assert {"LOW_GLB_AMER_SHARPE", "LOW_GLB_APAC_SHARPE", "LOW_GLB_EMEA_SHARPE"} <= glb_atom["required_checks"]
    assert "STATISTICAL" in glb_atom["forbidden_neutralizations"]

    chn_ra = get_d1_profile("CHN", "RA", "TOP2000U")
    assert chn_ra["sharpe_min"] == 2.08
    assert chn_ra["stage2_quick_sharpe_min"] == 1.60
    assert chn_ra["allow_blind_sign_flip"] is False
    assert "LOW_RETURNS" in chn_ra["required_checks"]


def test_ra_hard_live_asi_glb_atom_vs_ra_and_data_diversity_pending() -> None:
    # ASI live check uses LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO + DATA_DIVERSITY=PENDING
    assert ra_hard(_live_checks(region="ASI", atom=True), atom=True, region="ASI").state == "PASS"
    assert ra_hard(
        _live_checks(region="ASI", atom=True, overrides={"LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO": "FAIL"}),
        atom=True, region="ASI",
    ).state == "FAIL"

    # GLB live check must pass all 3 sub-regions; WARNING on LOW_GLB_EMEA_SHARPE is blocking FAIL
    assert ra_hard(_live_checks(region="GLB", atom=True), atom=True, region="GLB").state == "PASS"
    emea_warn = ra_hard(
        _live_checks(region="GLB", atom=True, overrides={"LOW_GLB_EMEA_SHARPE": "WARNING"}),
        atom=True, region="GLB",
    )
    assert emea_warn.state == "FAIL"
    assert "LOW_GLB_EMEA_SHARPE" in emea_warn.reason

    # ATOM requires LOW_2Y_SHARPE, skips IS_LADDER_SHARPE; RA requires IS_LADDER_SHARPE, skips LOW_2Y_SHARPE
    assert ra_hard(_live_checks(region="EUR", atom=True), atom=True, region="EUR").state == "PASS"
    assert ra_hard(_live_checks(region="EUR", atom=True), atom=False, region="EUR").state == "PENDING"
    assert ra_hard(_live_checks(region="EUR", atom=False), atom=False, region="EUR").state == "PASS"
    assert ra_hard(_live_checks(region="EUR", atom=False), atom=True, region="EUR").state == "PENDING"

    # Evaluator auto-infers ATOM vs RA and ignores HT_* / DATA_DIVERSITY=PENDING
    ev = D1RAEvaluator()
    res = ev.evaluate(
        "GLB_ATOM_OK", region="GLB", delay=1, sharpe=2.1, fitness=2.1, turnover=0.14, margin=0.0018,
        is_checks=_live_checks(region="GLB", atom=True),
    )
    assert res.alpha_type == "ATOM"
    assert res.tier1_passed is True


def test_callback_engine_recognizes_live_atom_and_asi_and_auto_enqueues_pc(tmp_path: Path) -> None:
    db_path = tmp_path / "ledger.db"
    ledger = LedgerStore(db_path)
    mgr = JobOSManager(db_path)
    spec = _make_spec(tmp_path, "S3-ASI-ATOM-001", "ASI", "MINVOL1M", mode="FULL")
    job = mgr.enqueue_job(
        "S3-ASI-ATOM", "ASI ATOM", "ASI", "MINVOL1M", "S34", "FULL", "S3-ASI-ATOM-", 1,
        priority=1, spec_paths=[spec], handoff="NEXT_BATCH",
    )
    ledger.create_batch("S3-ASI-ATOM-001", hypothesis_id=None, queue_type="NORMAL", source_side="ADMIN_ORIGINAL",
                        region="ASI", universe="MINVOL1M", delay=1, simulation_mode="FULL", slots_required=1)
    ledger.upsert_sim_task({
        "task_id": "S3-ASI-ATOM-001-000", "batch_id": "S3-ASI-ATOM-001", "region": "ASI", "universe": "MINVOL1M",
        "delay": 1, "queue_type": "NORMAL", "source_side": "ADMIN_ORIGINAL", "simulation_mode": "FULL",
        "payload_fingerprint": "fp1", "canonical_dedup_key": "ck1", "expression": "rank(field_a)",
        "settings_json": json.dumps({"region": "ASI", "universe": "MINVOL1M", "delay": 1, "maxTrade": "ON", "simulationMode": "FULL"}),
        "dataset_id": "risk60", "primary_field_id": "field_a", "alpha_id": "ASIAtom01",
        "sharpe": 2.4, "fitness": 1.6, "turnover": 0.12, "margin": 0.0035,
        "status": "COMPLETED_FULL", "checks_json": json.dumps(_live_checks(region="ASI", atom=True)),
        "submitted_at_utc": "2026-12-10T01:00:00+00:00", "completed_at_utc": "2026-12-10T01:10:00+00:00",
    })
    ledger.close()

    engine = JobCallbackEngine(mgr, tmp_path / "reports", field_categories=lambda _r, _u: {"field_a": "risk"})
    report = engine.on_job_completed(job)
    assert report["stage3"]["count"] == 1
    assert report["stage3"]["candidates"][0]["alpha_type"] == "ATOM"
    pc_jobs = [j for j in mgr.list_jobs() if j.stage_band == "EXCLUSIVE_PC"]
    assert len(pc_jobs) == 1
    assert pc_jobs[0].alpha_ids == ("ASIAtom01",)
    assert pc_jobs[0].priority == 1 and pc_jobs[0].handoff == "NEXT_BATCH" and pc_jobs[0].auto_pc is True


def test_refinement_handles_atom_glb_emea_and_skips_forbidden_glb_neuts() -> None:
    # GLB/TOPDIV3000 ATOM failing only LOW_GLB_EMEA_SHARPE -> tries COUNTRY first
    glb_row = {
        "region": "GLB", "universe": "TOPDIV3000", "alpha_type": "ATOM",
        "settings": {"region": "GLB", "universe": "TOPDIV3000", "decay": 0, "neutralization": "SUBINDUSTRY"},
        "checks": _live_checks(region="GLB", atom=True, overrides={"LOW_GLB_EMEA_SHARPE": "WARNING"}),
    }
    plan, reason = next_refinement(glb_row, {"round": 1, "seed_task_id": "seed1"})
    assert reason == "ENQUEUED"
    assert plan["target"] == "LOW_GLB_EMEA_SHARPE"
    assert plan["setting"] == "neutralization" and plan["value"] == "COUNTRY"
    assert plan["alpha_type"] == "ATOM"

    # GLB/TOPDIV3000 PC rescue must skip forbidden CROWDING & STATISTICAL and pick REVERSION_AND_MOMENTUM
    glb_pc_row = {
        "region": "GLB", "universe": "TOPDIV3000", "alpha_type": "ATOM",
        "settings": {"region": "GLB", "universe": "TOPDIV3000", "decay": 0, "neutralization": "SUBINDUSTRY"},
        "checks": _live_checks(region="GLB", atom=True),
    }
    pc_plan, pc_reason = next_refinement(
        glb_pc_row, {"round": 1, "seed_task_id": "seed2"},
        pc_rescue={"pc": 0.74, "rescue_eligible": True},
    )
    assert pc_reason == "ENQUEUED"
    assert pc_plan["target"] == "PROD_CORRELATION"
    assert pc_plan["value"] == "REVERSION_AND_MOMENTUM"


def test_os_priority_isolation_and_auto_resume_without_freezing(tmp_path: Path) -> None:
    mgr = JobOSManager(tmp_path / "ledger.db")
    specs = tmp_path / "specs"
    # Low-priority S12 jobs across EUR & USA
    eur_s12 = mgr.enqueue_job("ROLL-EUR", "EUR S12", "EUR", "TOP1200", "S12", "QUICK", "ROLL-EUR-", 1,
                              priority=100, spec_paths=[_make_spec(specs, "ROLL-EUR-01", "EUR", "TOP1200", "QUICK")])
    usa_s12 = mgr.enqueue_job("ROLL-USA", "USA S12", "USA", "TOP3000", "S12", "QUICK", "ROLL-USA-", 1,
                              priority=100, spec_paths=[_make_spec(specs, "ROLL-USA-01", "USA", "TOP3000", "QUICK")])
    # Urgent priority=1 S34 jobs across GLB + ASI + GBR
    glb_s34 = mgr.enqueue_job("S3-GLB", "GLB S34", "GLB", "TOPDIV3000", "S34", "FULL", "S3-GLB-", 1,
                              priority=1, handoff="NEXT_BATCH", spec_paths=[_make_spec(specs, "S3-GLB-01", "GLB", "TOPDIV3000", "FULL")])
    asi_s34 = mgr.enqueue_job("S3-ASI", "ASI S34", "ASI", "MINVOL1M", "S34", "FULL", "S3-ASI-", 1,
                              priority=1, handoff="NEXT_BATCH", spec_paths=[_make_spec(specs, "S3-ASI-01", "ASI", "MINVOL1M", "FULL")])
    gbr_s34 = mgr.enqueue_job("S3-GBR", "GBR S34", "GBR", "TOP700", "S34", "FULL", "S3-GBR-", 1,
                              priority=1, handoff="NEXT_BATCH", spec_paths=[_make_spec(specs, "S3-GBR-01", "GBR", "TOP700", "FULL")])

    budget = DailyStageBudget(daily_hard_cap=4800)
    order = ("EUR", "USA", "GLB", "GBR", "IND", "ASI")
    usage = {"stage12": 0, "stage34": 0, "total": 0}

    # While urgent S34 jobs exist, priority_focus_group returns ALL urgent S34 jobs and isolates S12
    _, urgent_group, pc = mgr.priority_focus_group(usage, budget, order, (), max_slots=4)
    assert pc is None
    assert {j.job_id for j in urgent_group} == {"S3-GLB", "S3-ASI", "S3-GBR"}
    picked = mgr.pick_runnable_jobs_for_mix(usage, budget, order, max_slots=4, only=tuple(j.job_id for j in urgent_group))
    # GLB runs solo (never mixed with fast regions); zero low-priority S12 mixed in
    assert [j.job_id for j in picked] == ["S3-GLB"]

    # Once GLB completes, the remaining fast urgent S34 jobs (GBR + ASI) mix together cleanly without low-priority S12
    mgr.start_job(glb_s34.job_id)
    mgr.complete_job(glb_s34.job_id)
    _, urgent_fast, _ = mgr.priority_focus_group(usage, budget, order, (), max_slots=4)
    picked_fast = mgr.pick_runnable_jobs_for_mix(usage, budget, order, max_slots=4, only=tuple(j.job_id for j in urgent_fast))
    assert {j.job_id for j in picked_fast} == {"S3-GBR", "S3-ASI"}

    # Complete remaining urgent S34 jobs -> low-priority S12 jobs were NEVER frozen and automatically resume!
    for j in (asi_s34, gbr_s34):
        mgr.start_job(j.job_id)
        mgr.complete_job(j.job_id)
    assert mgr.get_job(eur_s12.job_id).state == "PENDING"
    assert mgr.get_job(usa_s12.job_id).state == "PENDING"
    _, urgent_after, _ = mgr.priority_focus_group(usage, budget, order, (), max_slots=4)
    assert urgent_after == ()
    resumed = mgr.pick_runnable_jobs_for_mix(usage, budget, order, max_slots=4)
    assert [j.job_id for j in resumed] == ["ROLL-EUR", "ROLL-USA"]


def test_safe_check_window_cst_boundaries() -> None:
    cst = ZoneInfo("Asia/Shanghai")
    assert is_safe_check_window(datetime(2026, 12, 10, 20, 0, tzinfo=cst)) is True
    assert is_safe_check_window(datetime(2026, 12, 10, 2, 30, tzinfo=cst)) is True
    assert is_safe_check_window(datetime(2026, 12, 10, 12, 44, tzinfo=cst)) is True
    assert is_safe_check_window(datetime(2026, 12, 10, 12, 45, tzinfo=cst)) is False
    assert is_safe_check_window(datetime(2026, 12, 10, 15, 0, tzinfo=cst)) is False
    assert is_safe_check_window(datetime(2026, 12, 10, 19, 59, tzinfo=cst)) is False


def test_per_batch_auto_pc_enqueues_all_zero_fail_without_four_item_cap(tmp_path: Path) -> None:
    db = tmp_path / "ledger.db"
    ledger = LedgerStore(db)
    mgr = JobOSManager(db)
    batch_id = "S3-ASI-BATCH-001"
    spec_path = tmp_path / f"{batch_id}.json"
    spec_path.write_text(json.dumps({
        "batch_id": batch_id, "region": "ASI", "universe": "MINVOL1M", "simulation_mode": "FULL",
        "items": [{"expression": f"rank(f{i})"} for i in range(7)],
    }), encoding="utf-8")
    job = mgr.enqueue_job(
        "S3-ASI-BATCH", "ASI S3", "ASI", "MINVOL1M", "S34", "FULL", "S3-ASI-BATCH-", 7,
        priority=1, spec_paths=[spec_path], auto_derive_s3=False,
    )
    ledger.create_batch(
        batch_id=batch_id, hypothesis_id="h1", queue_type="NORMAL", source_side="ADMIN_ORIGINAL",
        region="ASI", universe="MINVOL1M", delay=1, simulation_mode="FULL", slots_required=1,
    )
    good_checks = json.dumps([
        {"name": "LOW_SHARPE", "result": "PASS", "value": 2.4},
        {"name": "LOW_FITNESS", "result": "PASS", "value": 1.3},
        {"name": "LOW_TURNOVER", "result": "PASS", "value": 0.12},
        {"name": "HIGH_TURNOVER", "result": "PASS", "value": 0.12},
        {"name": "CONCENTRATED_WEIGHT", "result": "PASS"},
        {"name": "LOW_SUB_UNIVERSE_SHARPE", "result": "PASS", "value": 1.5},
        {"name": "LOW_2Y_SHARPE", "result": "PASS", "value": 2.0},
        {"name": "LOW_ASI_JPN_SHARPE", "result": "PASS", "value": 1.2},
        {"name": "LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO", "result": "PASS", "value": 2.2},
        {"name": "LOW_ROBUST_UNIVERSE_RETURNS", "result": "PASS", "value": 0.04},
        {"name": "SINGLE_DATA_SET", "result": "PASS"},
        {"name": "MATCHES_PYRAMID", "result": "PASS", "effective": 1.0},
    ])
    ppa_fake_checks = json.dumps([
        {"name": "LOW_SHARPE", "result": "WARNING", "value": 1.1},
        {"name": "LOW_FITNESS", "result": "WARNING", "value": 0.6},
        {"name": "MATCHES_PYRAMID", "result": "PASS", "effective": 1.0},
    ])
    for i in range(6):
        ledger.upsert_sim_task({
            "task_id": f"{batch_id}-00{i}", "batch_id": batch_id, "payload_fingerprint": f"fp{i}",
            "canonical_dedup_key": f"dk{i}", "source_side": "ADMIN_ORIGINAL", "queue_type": "NORMAL",
            "region": "ASI", "universe": "MINVOL1M", "delay": 1, "simulation_mode": "FULL",
            "expression": f"rank(f{i})", "settings_json": "{}", "status": "COMPLETED_FULL",
            "alpha_id": f"AtomPass{i}", "sharpe": 2.4, "fitness": 1.3, "margin": 0.0005 + i * 0.0001,
            "checks_json": good_checks,
        })
    ledger.upsert_sim_task({
        "task_id": f"{batch_id}-006", "batch_id": batch_id, "payload_fingerprint": "fp6",
        "canonical_dedup_key": "dk6", "source_side": "ADMIN_ORIGINAL", "queue_type": "NORMAL",
        "region": "ASI", "universe": "MINVOL1M", "delay": 1, "simulation_mode": "FULL",
        "expression": "rank(f6)", "settings_json": "{}", "status": "COMPLETED_FULL",
        "alpha_id": "PpaFake0", "sharpe": 1.1, "fitness": 0.6, "margin": 0.001,
        "checks_json": ppa_fake_checks,
    })
    ledger.close()

    engine = JobCallbackEngine(mgr, tmp_path / "reports")
    enqueued = engine.enqueue_auto_pc_for_batch(job, batch_id)
    assert len(enqueued) == 1
    pc_job = mgr.get_job(enqueued[0])
    assert pc_job.auto_pc is True and pc_job.priority == 1 and pc_job.handoff == "NEXT_BATCH"
    assert len(pc_job.alpha_ids) == 6
    assert "PpaFake0" not in pc_job.alpha_ids
    assert pc_job.alpha_ids[0] == "AtomPass5"  # highest margin first


def test_auto_confirm_stale_unobserved_blockers_preserves_immutability(tmp_path: Path) -> None:
    from types import SimpleNamespace
    import requests
    from wq_research_v2.daemon_ra_runner import _auto_confirm_stale_unobserved_blockers
    from wq_research_v2.runtime_control import platform_drain_blockers
    from wq_research_v2.sim_runner import JOB_OS_COMPLETION_UNCONFIRMED

    db = tmp_path / "ledger.db"
    ledger = LedgerStore(db)
    mgr = JobOSManager(db)
    spec_path = tmp_path / "ROLL-STALE-001.json"
    spec_path.write_text(json.dumps({
        "batch_id": "ROLL-STALE-001", "region": "ASI", "universe": "MINVOL1M", "simulation_mode": "QUICK",
        "items": [{"expression": "rank(close)"}],
    }), encoding="utf-8")
    mgr.enqueue_job("ROLL-STALE", "Stale", "ASI", "MINVOL1M", "S12", "QUICK", "ROLL-STALE-", 1, spec_paths=[spec_path])
    ledger.create_batch(
        batch_id="ROLL-STALE-001", hypothesis_id="h1", queue_type="NORMAL", source_side="ADMIN_ORIGINAL",
        region="ASI", universe="MINVOL1M", delay=1, simulation_mode="QUICK", slots_required=1,
    )
    ledger.update_batch_progress("ROLL-STALE-001", "DONE", progress_url="/simulations/stale-1")
    ledger.upsert_sim_task({
        "task_id": "ROLL-STALE-001-000", "batch_id": "ROLL-STALE-001", "payload_fingerprint": "fp-stale",
        "canonical_dedup_key": "dk-stale", "source_side": "ADMIN_ORIGINAL", "queue_type": "NORMAL",
        "region": "ASI", "universe": "MINVOL1M", "delay": 1, "simulation_mode": "QUICK",
        "expression": "rank(close)", "settings_json": "{}", "status": "RESULTS_UNOBSERVED",
        "reconcile_attempts": 1, "submitted_at_utc": "2026-12-09T00:00:00+00:00",
        "error_reason": f"{JOB_OS_COMPLETION_UNCONFIRMED}: Poll stalled at progress=0.35 for 360s",
    })
    assert platform_drain_blockers(ledger._conn) == [("ROLL-STALE-001", "RESULTS_UNOBSERVED")]

    def fake_get(url: str, timeout: int = 30):
        resp = requests.Response()
        resp.status_code = 200
        resp._content = b'{"status": "COMPLETE", "alpha": "Done1"}'
        return resp

    runner = SimpleNamespace(client=SimpleNamespace(get=fake_get))
    confirmed = _auto_confirm_stale_unobserved_blockers(ledger, runner, lambda: None, min_age_sec=900)
    assert confirmed == ["ROLL-STALE-001"]
    assert platform_drain_blockers(ledger._conn) == []
    row = ledger._conn.execute("SELECT status, reconcile_attempts, error_reason FROM sim_tasks WHERE task_id='ROLL-STALE-001-000'").fetchone()
    assert row["status"] == "RESULTS_UNOBSERVED"
    assert row["reconcile_attempts"] == 1
    assert "JobOS drain confirmed at " in row["error_reason"]
    ledger.close()


def test_tag_observed_pc_alphas_writes_tags_and_alias_with_zero_check_calls(tmp_path: Path, monkeypatch) -> None:
    import requests
    from wq_research_v2.alpha_screen_store import ScreenStore
    from wq_research_v2.job_os_daily_final import tag_observed_pc_alphas
    from wq_research_v2.alpha_screen_rules import Decision

    db = tmp_path / "ledger.db"
    ledger = LedgerStore(db)
    ledger.create_batch(
        batch_id="B1", hypothesis_id="h1", queue_type="NORMAL", source_side="ADMIN_ORIGINAL",
        region="ASI", universe="MINVOL1M", delay=1, simulation_mode="FULL", slots_required=1,
    )
    atom_checks = json.dumps([
        {"name": "LOW_2Y_SHARPE", "result": "PASS", "value": 2.1},
        {"name": "MATCHES_PYRAMID", "result": "PASS", "effective": 1.0},
    ])
    ledger.upsert_sim_task({
        "task_id": "B1-000", "batch_id": "B1", "payload_fingerprint": "fp0", "canonical_dedup_key": "dk0",
        "source_side": "ADMIN_ORIGINAL", "queue_type": "NORMAL", "region": "ASI", "universe": "MINVOL1M",
        "delay": 1, "simulation_mode": "FULL", "expression": "rank(imb5_score)",
        "settings_json": json.dumps({"region": "ASI", "universe": "MINVOL1M", "delay": 1}),
        "status": "COMPLETED_FULL", "alpha_id": "AlphaGood1", "sharpe": 2.9, "fitness": 1.4,
        "margin": 0.0006, "checks_json": atom_checks,
    })
    ledger.close()
    store = ScreenStore(db)
    with store.db:
        store.db.execute(
            "INSERT OR REPLACE INTO screen_reads VALUES (?,?,?,?,?,?,?,?,?)",
            ("AlphaGood1", "pc", "OK", json.dumps({"max": 0.52, "records": []}),
             "jobos-pc:AUTO-PC-1", 1, 200, "2026-12-10T06:00:00+00:00", None),
        )
    store.close()

    calls = []
    alpha_state = {
        "id": "AlphaGood1", "status": "UNSUBMITTED", "type": "REGULAR", "tags": [], "name": None,
        "is": {"margin": 0.0006, "checks": json.loads(atom_checks)},
        "regular": {"code": "rank(imb5_score)"},
        "settings": {"region": "ASI", "universe": "MINVOL1M", "delay": 1},
    }

    class FakeClient:
        def get(self, path: str, *, timeout: int = 30, params=None):
            calls.append(("GET", path))
            assert not path.endswith("/check"), "Must NEVER call /check outside safe window!"
            resp = requests.Response()
            resp.status_code = 200
            if path == "/alphas/AlphaGood1":
                resp._content = json.dumps(alpha_state).encode("utf-8")
            elif path == "/users/self/alphas":
                resp._content = json.dumps({"results": [], "count": 0}).encode("utf-8")
            else:
                resp._content = b"{}"
            return resp

        def patch(self, path: str, *, json: dict, timeout: int = 30, **_kwargs):
            calls.append(("PATCH", path, json))
            if "tags" in json:
                alpha_state["tags"] = json["tags"]
            if "name" in json:
                alpha_state["name"] = json["name"]
            resp = requests.Response()
            resp.status_code = 200
            resp._content = b"{}"
            return resp

    from wq_research_v2 import alpha_screen_evidence as ase
    monkeypatch.setattr(ase.ScreenEvidence, "sc", lambda self, aid, reg, day: Decision("PASS", "OK", {"value": 0.035}))
    monkeypatch.setattr(ase.ScreenEvidence, "current_useful", lambda self: {"ASI": []})

    res = tag_observed_pc_alphas(FakeClient(), tmp_path, db, "2026-12-10", ("AlphaGood1",), sc_cache=tmp_path / "sc.db")
    assert res["state"] == "PRECHECK_TAGGED_OUTSIDE_CHECK_WINDOW"
    info = res["tagged"]["AlphaGood1"]
    assert info["classification"] == "PRECHECK_USEFUL"
    assert info["alias"] == "SC 0.035 PC 0.520"
    assert "Useful" in info["tags"] and "ATOM_Useful" in info["tags"]
    assert info["tag_sync"] == "SYNCED"
    assert not any(path.endswith("/check") for _, path, *_ in calls)


def test_pc_skip_window_13_to_17_cst_and_midnight_unfreeze(tmp_path: Path) -> None:
    from wq_research_v2.daemon_ra_runner import _unfreeze_frozen_pc_jobs_after_midnight
    from wq_research_v2.job_os_daily_final import is_pc_skip_window

    cst = ZoneInfo("Asia/Shanghai")
    # Default 13:00-15:00 CST (covers mandatory 13:00-14:00 rollover spike + 1h cooldown)
    assert is_pc_skip_window(datetime(2026, 12, 10, 12, 59, tzinfo=cst)) is False
    assert is_pc_skip_window(datetime(2026, 12, 10, 13, 0, tzinfo=cst)) is True
    assert is_pc_skip_window(datetime(2026, 12, 10, 14, 30, tzinfo=cst)) is True
    assert is_pc_skip_window(datetime(2026, 12, 10, 15, 0, tzinfo=cst)) is False
    assert is_pc_skip_window(datetime(2026, 12, 11, 0, 0, tzinfo=cst)) is False
    # Custom configurable 13:00-17:00 CST window
    assert is_pc_skip_window(datetime(2026, 12, 10, 16, 59, tzinfo=cst), hours=(13, 17)) is True
    assert is_pc_skip_window(datetime(2026, 12, 10, 17, 0, tzinfo=cst), hours=(13, 17)) is False

    mgr = JobOSManager(tmp_path / "queue.db")
    job = mgr.enqueue_job(
        "AUTO-PC-RETRY", "Retry PC", "ASI", "MINVOL1M", "EXCLUSIVE_PC", "PC", "AUTO-PC-RETRY-", 2,
        priority=1, alpha_ids=("A1", "A2"), handoff="NEXT_BATCH", auto_pc=True,
    )
    mgr.start_job(job.job_id)
    mgr.freeze_job(job.job_id, "PC refresh ended with unobserved results")
    # Simulate frozen at 2026-12-10 21:00 CST (= 13:00 UTC)
    with mgr._connection(write=True) as db:
        db.execute("UPDATE managed_jobs SET updated_at=? WHERE job_id=?",
                   ("2026-12-10T13:00:00+00:00", job.job_id))

    # Same CST day (23:59 CST) -> stays FROZEN
    assert _unfreeze_frozen_pc_jobs_after_midnight(
        mgr, now_utc=datetime(2026, 12, 10, 15, 59, tzinfo=ZoneInfo("UTC"))
    ) == []
    assert mgr.get_job(job.job_id).state == "FROZEN"

    # Next CST day during 13:00-17:00 skip window -> stays FROZEN
    assert _unfreeze_frozen_pc_jobs_after_midnight(
        mgr, now_utc=datetime(2026, 12, 11, 6, 0, tzinfo=ZoneInfo("UTC"))  # 14:00 CST
    ) == []
    assert mgr.get_job(job.job_id).state == "FROZEN"

    # Next CST day at 00:00 CST (2026-12-10 16:00 UTC) -> automatically unfrozen to PENDING!
    assert _unfreeze_frozen_pc_jobs_after_midnight(
        mgr, now_utc=datetime(2026, 12, 10, 16, 0, tzinfo=ZoneInfo("UTC"))
    ) == ["AUTO-PC-RETRY"]
    assert mgr.get_job(job.job_id).state == "PENDING"


def test_managed_pc_midnight_retry_reuses_observed_and_retries_unresolved(tmp_path: Path, monkeypatch) -> None:
    import requests
    from wq_research_v2 import job_os_exclusive_pc as refresh

    calls = []
    phase = {"pass": 1}

    class FakeSession:
        def get(self, path: str, *, timeout: int = 30):
            calls.append(path)
            resp = requests.Response()
            resp.status_code = 200
            if "/alphaA/" in path:
                resp._content = b'{"max": 0.55}'
            elif phase["pass"] == 1:
                resp._content = b""
            else:
                resp._content = b'{"max": 0.62}'
            return resp

        def close(self):
            pass

    mgr = JobOSManager(tmp_path / "ledger.db")
    job = mgr.enqueue_job(
        "AUTO-PC-MIDNIGHT", "Midnight retry", "EUR", "TOP1200", "EXCLUSIVE_PC", "PC", "AUTO-PC-MIDNIGHT-", 2,
        priority=1, alpha_ids=("alphaA", "alphaB"), handoff="NEXT_BATCH", auto_pc=True,
    )
    monkeypatch.setattr(refresh, "BrainAuthSession", FakeSession)
    monkeypatch.setattr(refresh, "MAX_REFRESH_SECONDS", 5)

    # Pass 1: alphaA observed, alphaB unresolved -> FROZEN (never deleted!)
    res1 = refresh.run_managed_pc(mgr, job, tmp_path)
    assert res1["state"] == "FROZEN"
    assert res1["observations"]["alphaA"]["pc"] == 0.55
    assert res1["unresolved"] == ["alphaB"]
    assert mgr.get_job(job.job_id).state == "FROZEN"

    # Midnight unfreeze + Pass 2: alphaA skipped (reused), alphaB retried & observed -> COMPLETED!
    mgr.unfreeze_job(job.job_id)
    calls.clear()
    phase["pass"] = 2
    res2 = refresh.run_managed_pc(mgr, mgr.get_job(job.job_id), tmp_path)
    assert calls == ["/alphas/alphaB/correlations/prod"]
    assert res2["state"] == "COMPLETED"
    assert res2["observations"]["alphaA"]["pc"] == 0.55
    assert res2["observations"]["alphaB"]["pc"] == 0.62
    assert mgr.get_job(job.job_id).state == "COMPLETED"


def test_auto_confirm_deletes_zombie_after_default_1200s(tmp_path: Path) -> None:
    from datetime import datetime, timedelta, timezone
    from types import SimpleNamespace
    import requests
    from wq_research_v2.daemon_ra_runner import _auto_confirm_stale_unobserved_blockers
    from wq_research_v2.runtime_control import platform_drain_blockers
    from wq_research_v2.sim_runner import JOB_OS_COMPLETION_UNCONFIRMED

    db = tmp_path / "ledger.db"
    ledger = LedgerStore(db)
    mgr = JobOSManager(db)
    spec_path = tmp_path / "ROLL-ZOMBIE-001.json"
    spec_path.write_text(json.dumps({
        "batch_id": "ROLL-ZOMBIE-001", "region": "GLB", "universe": "TOPDIV3000", "simulation_mode": "QUICK",
        "items": [{"expression": "rank(close)"}],
    }), encoding="utf-8")
    mgr.enqueue_job("ROLL-ZOMBIE", "Zombie", "GLB", "TOPDIV3000", "S12", "QUICK", "ROLL-ZOMBIE-", 1, spec_paths=[spec_path])
    ledger.create_batch(
        batch_id="ROLL-ZOMBIE-001", hypothesis_id="h1", queue_type="NORMAL", source_side="ADMIN_ORIGINAL",
        region="GLB", universe="TOPDIV3000", delay=1, simulation_mode="QUICK", slots_required=2,
    )
    ledger.update_batch_progress("ROLL-ZOMBIE-001", "DONE", progress_url="/simulations/zombie-25m")
    submitted_25m_ago = (datetime.now(timezone.utc) - timedelta(minutes=25)).isoformat()
    ledger.upsert_sim_task({
        "task_id": "ROLL-ZOMBIE-001-000", "batch_id": "ROLL-ZOMBIE-001", "payload_fingerprint": "fp-zmb",
        "canonical_dedup_key": "dk-zmb", "source_side": "ADMIN_ORIGINAL", "queue_type": "NORMAL",
        "region": "GLB", "universe": "TOPDIV3000", "delay": 1, "simulation_mode": "QUICK",
        "expression": "rank(close)", "settings_json": "{}", "status": "RESULTS_UNOBSERVED",
        "reconcile_attempts": 1, "submitted_at_utc": submitted_25m_ago,
        "error_reason": f"{JOB_OS_COMPLETION_UNCONFIRMED}: Poll stalled at progress=0.35 for 600s",
    })
    assert platform_drain_blockers(ledger._conn) == [("ROLL-ZOMBIE-001", "RESULTS_UNOBSERVED")]

    deleted: list[str] = []

    def fake_get(url: str, timeout: int = 30):
        resp = requests.Response()
        resp.status_code = 200
        resp._content = b'{"progress": 0.35}'
        return resp

    def fake_delete(url: str, timeout: int = 20):
        deleted.append(url)
        resp = requests.Response()
        resp.status_code = 204
        return resp

    runner = SimpleNamespace(client=SimpleNamespace(get=fake_get, delete_simulation=fake_delete))
    confirmed = _auto_confirm_stale_unobserved_blockers(ledger, runner, lambda: None)
    assert confirmed == ["ROLL-ZOMBIE-001"]
    assert deleted == ["/simulations/zombie-25m"]
    assert platform_drain_blockers(ledger._conn) == []
    row = ledger._conn.execute("SELECT status, reconcile_attempts, error_reason FROM sim_tasks WHERE task_id='ROLL-ZOMBIE-001-000'").fetchone()
    assert row["status"] == "RESULTS_UNOBSERVED"
    assert row["reconcile_attempts"] == 1
    assert "auto stale zombie DELETE HTTP 204" in row["error_reason"]
    ledger.close()


def test_mid_wave_drain_probe_preempts_for_pending_auto_pc(tmp_path: Path, monkeypatch) -> None:
    from datetime import datetime, timedelta, timezone
    from wq_research_v2 import daemon_ra_runner as daemon, job_os_exclusive_pc
    from wq_research_v2.multiday_queue import stage12_settings
    from wq_research_v2.runtime_control import RuntimeControl, RuntimeSnapshot
    from wq_research_v2.sim_runner import JOB_OS_COMPLETION_UNCONFIRMED
    import requests

    root = tmp_path / "job_os"
    db = tmp_path / "ledger.db"
    control = RuntimeControl(root / "runtime_control.json")
    # pc_skip_hours_cst=(13, 13) disables the real-clock afternoon PC skip window so the
    # mid-wave AUTO-PC preemption is deterministic whenever the suite runs.
    control.save(RuntimeSnapshot(max_slots=1, pc_skip_hours_cst=(13, 13)))
    metadata = root / "metadata"
    metadata.mkdir(parents=True)
    (metadata / "EUR.json").write_text(json.dumps({
        "region": "EUR", "universe": "TOP1200", "delay": 1, "source": "fixture",
        "fields": [{"id": f"field_{i}", "dataset_id": "fundamental42", "category_id": "fundamental",
                    "type": "MATRIX", "coverage": 0.9, "date_coverage": 0.8} for i in range(6)],
    }), encoding="utf-8")
    specs = []
    for i in range(3):
        p = root / f"FIX-{i}.json"
        p.write_text(json.dumps({
            "batch_id": f"FIX-{i}", "queue_type": "NORMAL", "region": "EUR", "universe": "TOP1200",
            "dataset_id": "fundamental42", "settings": stage12_settings("EUR", "TOP1200"),
            "simulation_mode": "QUICK",
            "items": [{"expression": f"rank(field_{i*2})"}, {"expression": f"rank(field_{i*2+1})"}],
        }), encoding="utf-8")
        specs.append(p)
    mgr = JobOSManager(db)
    mgr.enqueue_job("FIX", "EUR job", "EUR", "TOP1200", "S12", "QUICK", "FIX-", 6, spec_paths=specs, auto_derive_s3=False)
    old_spec = root / "OLD-0.json"
    old_spec.write_text(json.dumps({
        "batch_id": "OLD-0", "queue_type": "NORMAL", "region": "EUR", "universe": "TOP1200",
        "dataset_id": "fundamental42", "settings": stage12_settings("EUR", "TOP1200"),
        "simulation_mode": "QUICK",
        "items": [{"expression": "rank(field_0)"}],
    }), encoding="utf-8")
    ledger = LedgerStore(db)
    ledger.create_batch(
        batch_id="OLD-0", hypothesis_id="h", queue_type="NORMAL", source_side="ADMIN_ORIGINAL",
        region="EUR", universe="TOP1200", delay=1, simulation_mode="QUICK", slots_required=1,
    )
    ledger.update_batch_progress("OLD-0", "DONE", progress_url="/simulations/old-blocker")
    mgr.enqueue_job("OLD", "Old job", "EUR", "TOP1200", "S12", "QUICK", "OLD-", 1, spec_paths=[old_spec], auto_derive_s3=False)
    mgr.complete_job(mgr.start_job("OLD").job_id)
    old_sub = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
    ledger.upsert_sim_task({
        "task_id": "OLD-0-000", "batch_id": "OLD-0", "payload_fingerprint": "fp-old",
        "canonical_dedup_key": "dk-old", "source_side": "ADMIN_ORIGINAL", "queue_type": "NORMAL",
        "region": "EUR", "universe": "TOP1200", "delay": 1, "simulation_mode": "QUICK",
        "expression": "rank(field_0)", "settings_json": "{}", "status": "RESULTS_UNOBSERVED",
        "reconcile_attempts": 1, "submitted_at_utc": old_sub,
        "error_reason": f"{JOB_OS_COMPLETION_UNCONFIRMED}: restart",
    })
    ledger.close()
    mgr.enqueue_job("AUTO-PC-1", "Auto PC", "EUR", "TOP1200", "EXCLUSIVE_PC", "PC", "PC-", 1,
                    priority=1, handoff="NEXT_BATCH", alpha_ids=["Alpha1"], auto_pc=True)

    posts: list = []
    blocker_done = {"ready": False}
    events: list[str] = []

    class FakeSession:
        def __init__(self, *, quota_observer=None):
            self.quota_observer = quota_observer
        def authenticate(self): pass
        def start_background_monitors(self): pass
        def close(self, *, wait_for_monitors=False): pass
        def post(self, ep, *, json, **kw):
            posts.append(json)
            events.append(f"POST:{len(posts)}")
            blocker_done["ready"] = True  # blocker finishes right after first batch posts
            resp = requests.Response()
            resp.status_code = 201
            resp._content = b"{}"
            resp.headers["Location"] = f"/fixture/{len(posts)}"
            resp.headers["X-RateLimit-Remaining-Day"] = "1000"
            if self.quota_observer:
                self.quota_observer(ep, resp)
            return resp
        def get(self, ep, **kw):
            resp = requests.Response()
            resp.status_code = 200
            if ep == "/simulations/old-blocker":
                payload = {"status": "COMPLETE", "alpha": "OldAlpha"} if blocker_done["ready"] else {"progress": 0.35}
            elif ep.startswith("/fixture/"):
                payload = {"status": "COMPLETE", "children": ["C1", "C2"]}
            elif ep.startswith("/simulations/"):
                payload = {"alpha": ep.rsplit("/", 1)[-1] + "a"}
            elif ep.startswith("/alphas/"):
                payload = {"is": {"sharpe": 0.5, "fitness": 0.5, "checks": []}}
            else:
                resp.status_code = 404
                payload = {}
            resp._content = __import__("json").dumps(payload).encode("utf-8")
            return resp

    monkeypatch.setattr(daemon, "BrainAuthSession", FakeSession)
    monkeypatch.setattr(job_os_exclusive_pc, "run_managed_pc",
                        lambda q, j, r: (events.append(f"PC:{j.job_id}"), q.start_job(j.job_id), q.complete_job(j.job_id), {"state": "COMPLETED"})[-1])
    # Expire pc_retry immediately so single_dispatch_state probes once blocker_done is True
    orig_monotonic = daemon.time.monotonic
    tick = {"n": 0}
    def fast_monotonic():
        tick["n"] += 1
        return orig_monotonic() + tick["n"] * 40.0
    monkeypatch.setattr(daemon.time, "monotonic", fast_monotonic)

    daemon.run_job_os_loop(root, db, region_order=("EUR",), max_batches=2, post_stagger_sec=0)
    assert events == ["POST:1", "PC:AUTO-PC-1", "POST:2"]
    assert mgr.get_job("AUTO-PC-1").state == "COMPLETED"
