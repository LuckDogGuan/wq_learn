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
    # GLB(2) + GBR(1) + ASI(1) = 4 slots; zero low-priority S12 mixed in
    assert {j.job_id for j in picked} == {"S3-GLB", "S3-GBR", "S3-ASI"}

    # Complete all urgent S34 jobs -> low-priority S12 jobs were NEVER frozen and automatically resume!
    for j in (glb_s34, asi_s34, gbr_s34):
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
