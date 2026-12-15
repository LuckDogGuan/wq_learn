"""Unit tests for Route ⑦ AGY CLI autopilot and JobOS multi-region concurrent mixing."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from wq_research_v2.agy_autopilot import (
    BUSINESS_STATUSES,
    AutopilotConfig,
    AutopilotState,
    DesktopLaunchBlockedError,
    build_business_receipt,
    build_generation_prompt,
    classify_business_status,
    enforce_agy_cli_only,
    evaluate_template_tower_sprint_due,
    inspect_cli_transcript,
    is_antigravity_desktop_env,
    record_template_tower_sprint_completed,
    run_autopilot,
    write_scheduled_receipt,
)
from wq_research_v2.job_os_manager import DailyStageBudget, JobOSManager
from wq_research_v2.runtime_control import RuntimeControl, RuntimeSnapshot


def _make_spec(specs_dir: Path, batch_prefix: str, region: str, universe: str, idx: int, mode: str = "QUICK") -> Path:
    batch_id = f"{batch_prefix}{idx:03d}"
    path = specs_dir / f"{batch_id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "batch_id": batch_id,
                "region": region,
                "universe": universe,
                "simulation_mode": mode,
                "delay": 1,
                "items": [{"expression": f"rank(close_{idx})", "dataset_id": "ds1", "primary_field_id": "f1"}],
            }
        ),
        encoding="utf-8",
    )
    return path


def test_runtime_control_persists_multi_region_mix(tmp_path: Path) -> None:
    ctrl = RuntimeControl(tmp_path / "control.json")
    assert ctrl.load().multi_region_mix is False
    ctrl.save(RuntimeSnapshot(max_slots=4, multi_region_mix=True, region_caps={"GLB": 5, "EUR": 6}))
    loaded = ctrl.load()
    assert loaded.multi_region_mix is True
    assert loaded.max_slots == 4
    assert loaded.region_caps == {"GLB": 3, "EUR": 4}
    with pytest.raises(ValueError, match="1 to 4"):
        RuntimeSnapshot(max_slots=5)


def test_urgent_two_region_sprint_shares_four_outer_slots(tmp_path: Path) -> None:
    mgr = JobOSManager(tmp_path / "ledger.db")
    specs = tmp_path / "specs"
    mgr.enqueue_job(
        job_id="TOWER-EUR", name="EUR Tower", region="EUR", universe="TOP1200",
        stage_band="S34", sim_mode="FULL", batch_prefix="TOWER-EUR-", planned_items=1, priority=1,
        spec_paths=[_make_spec(specs, "TOWER-EUR-", "EUR", "TOP1200", 1, mode="FULL")],
    )
    mgr.enqueue_job(
        job_id="TOWER-GBR", name="GBR Tower", region="GBR", universe="TOP700",
        stage_band="S34", sim_mode="FULL", batch_prefix="TOWER-GBR-", planned_items=1, priority=1,
        spec_paths=[_make_spec(specs, "TOWER-GBR-", "GBR", "TOP700", 1, mode="FULL")],
    )
    mgr.enqueue_job(
        job_id="THEME-GLB", name="GLB Theme", region="GLB", universe="TOPDIV3000",
        stage_band="S12", sim_mode="QUICK", batch_prefix="THEME-GLB-", planned_items=1, priority=10,
        spec_paths=[_make_spec(specs, "THEME-GLB-", "GLB", "TOPDIV3000", 1, mode="QUICK")],
    )
    picked = mgr.pick_runnable_jobs_for_mix(
        {"stage12": 0, "stage34": 0, "total": 0},
        DailyStageBudget(daily_hard_cap=4800),
        region_order=("EUR", "USA", "GLB", "GBR", "IND", "ASI"),
        max_slots=4,
    )
    assert [j.job_id for j in picked] == ["TOWER-EUR", "TOWER-GBR"]


def test_job_os_manager_picks_glb_plus_fast_companion_regions(tmp_path: Path) -> None:
    mgr = JobOSManager(tmp_path / "ledger.db")
    specs = tmp_path / "specs"
    mgr.enqueue_job(
        job_id="glb-theme",
        name="GLB Theme",
        region="GLB",
        universe="TOPDIV3000",
        stage_band="S12",
        sim_mode="QUICK",
        batch_prefix="THEME-GLB-",
        planned_items=1,
        priority=1,
        spec_paths=[_make_spec(specs, "THEME-GLB-", "GLB", "TOPDIV3000", 1)],
    )
    mgr.enqueue_job(
        job_id="eur-fast",
        name="EUR Fast",
        region="EUR",
        universe="TOP1200",
        stage_band="S12",
        sim_mode="QUICK",
        batch_prefix="ROLL-EUR-",
        planned_items=1,
        priority=10,
        spec_paths=[_make_spec(specs, "ROLL-EUR-", "EUR", "TOP1200", 1)],
    )
    mgr.enqueue_job(
        job_id="usa-fast",
        name="USA Fast",
        region="USA",
        universe="TOP3000",
        stage_band="S12",
        sim_mode="QUICK",
        batch_prefix="ROLL-USA-",
        planned_items=1,
        priority=20,
        spec_paths=[_make_spec(specs, "ROLL-USA-", "USA", "TOP3000", 1)],
    )
    mgr.enqueue_job(
        job_id="gbr-fast",
        name="GBR Fast",
        region="GBR",
        universe="TOP700",
        stage_band="S12",
        sim_mode="QUICK",
        batch_prefix="ROLL-GBR-",
        planned_items=1,
        priority=30,
        spec_paths=[_make_spec(specs, "ROLL-GBR-", "GBR", "TOP700", 1)],
    )

    budget = DailyStageBudget(daily_hard_cap=4800)
    picked = mgr.pick_runnable_jobs_for_mix(
        {"stage12": 0, "stage34": 0, "total": 0},
        budget,
        region_order=("GLB", "EUR", "USA", "GBR", "IND", "ASI"),
        max_slots=4,
    )
    # GLB runs solo and never mixes with other regions.
    assert [j.region for j in picked] == ["GLB"]

    # When fast regions lead (GLB excluded or lower priority), fast regions mix without pulling GLB in.
    picked_fast = mgr.pick_runnable_jobs_for_mix(
        {"stage12": 0, "stage34": 0, "total": 0},
        budget,
        region_order=("EUR", "USA", "GBR", "GLB", "IND", "ASI"),
        max_slots=4,
        excluded=("glb-theme",),
    )
    assert [j.region for j in picked_fast] == ["EUR", "USA", "GBR"]


def test_wq_os_ctl_set_mix_cli(tmp_path: Path, capsys) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(repo_root / "scripts" / "ops"))
    import wq_os_ctl  # type: ignore

    ctrl_path = tmp_path / "control.json"
    db_path = tmp_path / "ledger.db"
    rc = wq_os_ctl.main(["--db", str(db_path), "--control", str(ctrl_path), "set-mix", "on"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["multi_region_mix"] is True


def test_agy_autopilot_rolls_over_at_30pct_runs_learn_and_continues_gen2(tmp_path: Path) -> None:
    cli_brain = tmp_path / "cli_brain"
    runs_root = tmp_path / "runs"
    handoffs_root = tmp_path / "handoffs"
    calls: list[dict] = []

    def fake_runner(prompt: str, *, conversation_id=None, **kwargs):
        calls.append({"prompt": prompt, "cid": conversation_id})
        if conversation_id is None:
            gen_idx = 1 if len(calls) == 1 else 2
            cid = f"cid-gen-{gen_idx:02d}"
            # Create synthetic transcript crossing 31% in gen1, 8% in gen2
            tp = cli_brain / cid / ".system_generated" / "logs" / "transcript.jsonl"
            tp.parent.mkdir(parents=True, exist_ok=True)
            tokens = 315_000 if gen_idx == 1 else 80_000
            tp.write_text(
                json.dumps(
                    {
                        "type": "PLANNER_RESPONSE",
                        "model": "gemini-4-neon-high",
                        "input_tokens": 5_000,
                        "cache_read_tokens": tokens - 5_000,
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            resp = "Gen 1 work complete" if gen_idx == 1 else "Gen 2 resumed from handoff\nAUTOPILOT_GOAL_REACHED"
            return {
                "returncode": 0,
                "conversation_id": cid,
                "status": "SUCCESS",
                "response": resp,
                "duration_seconds": 1.2,
                "usage": {"input_tokens": 5_000, "cache_read_tokens": tokens - 5_000},
            }

        if prompt.startswith("/learn"):
            prop = cli_brain / conversation_id / "learning_proposal.md"
            prop.parent.mkdir(parents=True, exist_ok=True)
            prop.write_text("# Learning Proposal\nMix GLB + EUR concurrently.\n", encoding="utf-8")
            return {
                "returncode": 0,
                "conversation_id": conversation_id,
                "status": "SUCCESS",
                "response": "Created learning_proposal.md",
                "duration_seconds": 0.8,
                "usage": {"input_tokens": 2000, "cache_read_tokens": 315_000},
            }

        # Handoff turn
        return {
            "returncode": 0,
            "conversation_id": conversation_id,
            "status": "SUCCESS",
            "response": "HANDOFF_WRITTEN_OK",
            "duration_seconds": 0.9,
            "usage": {"input_tokens": 2000, "cache_read_tokens": 315_000},
        }

    cfg = AutopilotConfig(
        direction="测试 GLB+EUR 混跑与双2优化闭环",
        mode="continuous",
        max_generations=3,
        max_turns_per_session=4,
        context_threshold_ratio=0.30,
        enable_learn=True,
        agy_bin="agy.exe",
        run_id="unit_test_run",
        runs_root=runs_root,
        handoffs_root=handoffs_root,
        cli_brain_root=cli_brain,
    )
    state = run_autopilot(cfg, turn_runner=fake_runner, sleep_fn=lambda _: None)

    assert state.status == "COMPLETED_GOAL_REACHED"
    assert len(state.generations) == 2
    assert state.generations[0].rollover_reason.startswith("CONTEXT_THRESHOLD_31.5")
    assert Path(state.generations[0].handoff_path).is_file()
    assert Path(state.generations[0].learn_proposal_path).is_file()
    # Verify Generation 2 prompt explicitly referenced Generation 1's handoff file with @
    gen2_work_call = [c for c in calls if c["cid"] is None][1]
    assert "@handoffs/HANDOFF_unit_test_run_gen01.md" in gen2_work_call["prompt"] or "HANDOFF_unit_test_run_gen01.md" in gen2_work_call["prompt"]
    assert (runs_root / "unit_test_run" / "TIMELINE.md").is_file()
    assert (runs_root / "unit_test_run" / "state.json").is_file()


def test_agy_autopilot_retries_transient_429(tmp_path: Path) -> None:
    attempts = {"n": 0}
    sleeps: list[float] = []

    def flaky_runner(prompt: str, *, conversation_id=None, **kwargs):
        attempts["n"] += 1
        if attempts["n"] == 1:
            return {"returncode": 1, "status": "ERROR", "error": "HTTP 429 rate limit", "response": "", "usage": {}}
        return {
            "returncode": 0,
            "conversation_id": conversation_id or "cid-retry-ok",
            "status": "SUCCESS",
            "response": "Recovered\nAUTOPILOT_GOAL_REACHED",
            "duration_seconds": 0.5,
            "usage": {"input_tokens": 10_000, "cache_read_tokens": 0},
        }

    cfg = AutopilotConfig(
        direction="retry check",
        mode="once",
        read_only_verify=True,
        enable_learn=False,
        agy_bin="agy.exe",
        run_id="retry_test",
        runs_root=tmp_path / "runs",
        handoffs_root=tmp_path / "handoffs",
        cli_brain_root=tmp_path / "cli_brain",
    )
    state = run_autopilot(cfg, turn_runner=flaky_runner, sleep_fn=sleeps.append)
    assert state.status == "COMPLETED_GOAL_REACHED"
    assert sleeps == [10.0]
    assert attempts["n"] >= 2


def test_inspect_cli_transcript_handles_checkpoint_reset(tmp_path: Path) -> None:
    tp = tmp_path / "cid-1" / ".system_generated" / "logs" / "transcript.jsonl"
    tp.parent.mkdir(parents=True)
    tp.write_text(
        "\n".join(
            [
                json.dumps({"type": "PLANNER_RESPONSE", "model": "gemini-4-neon-high", "input_tokens": 400_000, "cache_read_tokens": 0}),
                json.dumps({"type": "CHECKPOINT"}),
                json.dumps({"type": "PLANNER_RESPONSE", "model": "gemini-4-neon-high", "input_tokens": 30_000, "cache_read_tokens": 5_000}),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    info = inspect_cli_transcript("cid-1", tmp_path)
    assert info["exists"] is True
    assert info["compaction_count"] == 1
    assert info["active_tokens"] == 35_000


def test_desktop_env_blocks_route7_launch() -> None:
    desktop_env = {
        "ANTIGRAVITY_AGENT": "1",
        "ANTIGRAVITY_APP_DATA_DIR": "C:/Users/31186/.gemini/antigravity",
    }
    cli_env = {
        "ANTIGRAVITY_AGENT": "1",
        "ANTIGRAVITY_APP_DATA_DIR": "C:/Users/31186/.gemini/antigravity-cli",
    }
    clean_env: dict[str, str] = {}

    assert is_antigravity_desktop_env(desktop_env) is True
    assert is_antigravity_desktop_env(cli_env) is False
    assert is_antigravity_desktop_env(clean_env) is False

    import pytest
    with pytest.raises(DesktopLaunchBlockedError, match="无法在 Antigravity 桌面版启动"):
        enforce_agy_cli_only(env=desktop_env)

    # CLI & scheduled-task clean env pass without raising
    enforce_agy_cli_only(env=cli_env)
    enforce_agy_cli_only(env=clean_env)


def test_template_tower_sprint_cadence_due_and_reset(tmp_path: Path) -> None:
    from datetime import datetime, timedelta, timezone

    cadence = tmp_path / "cadence_state.json"
    now = datetime(2026, 12, 8, 5, 30, 0, tzinfo=timezone.utc)
    record_template_tower_sprint_completed("run-old", cadence, now_utc=now - timedelta(hours=40))

    due = evaluate_template_tower_sprint_due(cadence, interval_hours=36.0, now_utc=now)
    assert due["due"] is True
    assert due["priority_mode"] == "TOP_PRIORITY_TEMPLATE_SUMMARY_AND_TOWER_SPRINT"

    cfg = AutopilotConfig(direction="auto sprint test", cadence_path=cadence, sprint_interval_hours=36.0)
    prompt = build_generation_prompt(cfg, generation=1)
    assert "最高优先级强制任务" in prompt
    assert "模板总结与强制轮动" in prompt
    assert "每日可交候选精修" in prompt
    assert "最多 1 个外槽、每批 6 或 8 条父表达式" in prompt

    record_template_tower_sprint_completed("run-new", cadence, now_utc=now)
    fresh = evaluate_template_tower_sprint_due(cadence, interval_hours=36.0, now_utc=now + timedelta(hours=2))
    assert fresh["due"] is False
    assert fresh["priority_mode"] == "STANDARD_AUTONOMOUS_OPTIMIZATION"


def test_runtime_control_dynamic_inner_batch_sizes_and_legacy_load(tmp_path: Path) -> None:
    ctrl_path = tmp_path / "control.json"
    ctrl = RuntimeControl(ctrl_path)
    default = ctrl.load()
    assert default.batch_size == 8
    assert default.region_batch_sizes == {"GLB": 6}
    assert default.effective_batch_size("GLB") == 6
    assert default.effective_batch_size("eur") == 8

    ctrl_path.write_text(json.dumps({"paused": False, "max_slots": 4, "multi_region_mix": True, "region_batch_sizes": {"GLB": 8}}), encoding="utf-8")
    legacy = ctrl.load()
    assert legacy.batch_size == 8
    assert legacy.region_batch_sizes == {"GLB": 6}

    ctrl.save(RuntimeSnapshot(max_slots=4, batch_size=6, region_batch_sizes={"glb": 4, "eur": 8}))
    loaded = ctrl.load()
    assert loaded.batch_size == 6
    assert loaded.region_batch_sizes == {"GLB": 6, "EUR": 8}
    assert loaded.effective_batch_size("USA") == 6
    assert loaded.effective_batch_size("EUR") == 8
    assert loaded.effective_batch_size("GLB") == 6

    for bad in (2, 3, 5, 7, 10):
        with pytest.raises(ValueError, match="batch_size"):
            RuntimeSnapshot(batch_size=bad)
        with pytest.raises(ValueError, match="region_batch_sizes"):
            RuntimeSnapshot(region_batch_sizes={"GLB": bad})


def test_wq_os_ctl_set_batch_cli_roundtrip(tmp_path: Path, capsys) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(repo_root / "scripts" / "ops"))
    import wq_os_ctl  # type: ignore

    ctrl_path = tmp_path / "control.json"
    db_path = tmp_path / "ledger.db"
    rc = wq_os_ctl.main([
        "--db", str(db_path), "--control", str(ctrl_path),
        "set-batch", "--size", "6", "--region", "GLB:6", "--region", "USA:8",
    ])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["batch_size"] == 6
    assert payload["region_batch_sizes"] == {"GLB": 6, "USA": 8}

    rc2 = wq_os_ctl.main([
        "--db", str(db_path), "--control", str(ctrl_path),
        "set-batch", "--clear-region", "USA",
    ])
    assert rc2 == 0
    payload2 = json.loads(capsys.readouterr().out)
    assert payload2["batch_size"] == 6
    assert payload2["region_batch_sizes"] == {"GLB": 6}

    with pytest.raises(SystemExit) as exc:
        wq_os_ctl.main(["--db", str(db_path), "--control", str(ctrl_path), "set-batch"])
    assert exc.value.code == 2

    with pytest.raises(SystemExit) as exc2:
        wq_os_ctl.main(["--db", str(db_path), "--control", str(ctrl_path), "set-batch", "--region", "GLB:5"])
    assert exc2.value.code == 2

    # GLB keeps fixed six-item batches even when the other regions' size changes.
    with pytest.raises(SystemExit) as exc3:
        wq_os_ctl.main(["--db", str(db_path), "--control", str(ctrl_path), "set-batch", "--region", "GLB:8"])
    assert exc3.value.code == 2
    with pytest.raises(SystemExit) as exc4:
        wq_os_ctl.main(["--db", str(db_path), "--control", str(ctrl_path), "set-batch", "--clear-region", "GLB"])
    assert exc4.value.code == 2
    assert RuntimeSnapshot(region_batch_sizes={"GLB": 8}).effective_batch_size("GLB") == 6


def test_sim_runner_repacks_existing_8_item_spec_and_serializes_same_batch_id(tmp_path: Path) -> None:
    import threading
    import time
    from wq_research_v2.ledger_store import LedgerStore
    from wq_research_v2.quota_tracker import QuotaTracker
    from wq_research_v2.sim_runner import SimRunner

    ledger = LedgerStore(tmp_path / "ledger.db")
    quota = QuotaTracker(ledger)
    runner = SimRunner(None, ledger, quota, max_slots=4, max_per_region=4, post_stagger_sec=0)

    chunk_sizes: list[tuple[str, int]] = []
    in_flight_bids: set[str] = set()
    overlap_detected = False
    lock = threading.Lock()

    def fake_run_chunk(bid, chunk, weight, **kwargs):
        nonlocal overlap_detected
        try:
            with lock:
                if bid in in_flight_bids:
                    overlap_detected = True
                in_flight_bids.add(bid)
                chunk_sizes.append((bid, len(chunk)))
            time.sleep(0.05)
            return {"completed": len(chunk), "unobserved": 0, "errors": 0}
        finally:
            with lock:
                in_flight_bids.discard(bid)
            runner.semaphore.release(weight=weight, region=chunk[0]["region"])

    runner._run_chunk = fake_run_chunk  # type: ignore[method-assign]
    eur_tasks = [{"task_id": f"EUR-B1-{i:03d}", "region": "EUR"} for i in range(8)]
    glb_tasks = [{"task_id": f"GLB-B1-{i:03d}", "region": "GLB"} for i in range(6)]
    summary = runner.run_continuous_rolling_batches(
        [
            {"batch_id": "EUR-B1", "region": "EUR", "tasks": eur_tasks},
            {"batch_id": "GLB-B1", "region": "GLB", "tasks": glb_tasks},
        ],
        batch_size=8,
        region_batch_sizes={"EUR": 4, "GLB": 6},
    )
    assert summary["completed"] == 14
    assert summary["batches_done"] == 3
    assert overlap_detected is False
    assert sorted(chunk_sizes) == [("EUR-B1", 4), ("EUR-B1", 4), ("GLB-B1", 6)]
    ledger.close()


def test_refill_queue_honors_custom_batch_size_fn(tmp_path: Path) -> None:
    from wq_research_v2.ledger_store import LedgerStore
    from wq_research_v2.multiday_queue import refill_queue

    root = tmp_path / "job_os"
    meta_dir = root / "metadata"
    meta_dir.mkdir(parents=True)
    fields = [
        {
            "id": f"fnd_test_{i}",
            "dataset": {"id": "fundamental44"},
            "category": {"id": "fundamental"},
            "type": "MATRIX",
            "coverage": 0.95,
            "dateCoverage": 0.95,
            "description": f"Test field {i}",
        }
        for i in range(12)
    ]
    (meta_dir / "EUR.json").write_text(
        json.dumps({"region": "EUR", "universe": "TOP1200", "delay": 1, "source": "unit_test", "fields": fields}),
        encoding="utf-8",
    )
    db_path = tmp_path / "ledger.db"
    ledger = LedgerStore(db_path)
    mgr = JobOSManager(db_path)
    res = refill_queue(
        mgr,
        root,
        ("EUR", "USA", "GBR", "IND", "ASI"),
        ledger,
        daily_hard_cap=64,
        target_days=1.0,
        low_waterline_days=0.5,
        max_runway_days=2.0,
        theme_first=False,
        batch_size_fn=lambda reg, _uni: 6 if reg == "EUR" else 4,
    )
    assert res["queued"] > 0
    jobs = mgr.list_jobs()
    assert jobs
    first_spec = json.loads(Path(jobs[0].spec_paths[0]).read_text(encoding="utf-8"))
    assert len(first_spec["items"]) == 6
    ledger.close()


def test_agy_autopilot_persists_compact_latest_status_at_start_and_done(tmp_path: Path) -> None:
    runs_root = tmp_path / "runs"
    handoffs_root = tmp_path / "handoffs"
    latest_md = tmp_path / "LATEST_STATUS.md"
    seen_running_card: list[str] = []

    def fake_runner(prompt: str, *, conversation_id=None, **kwargs):
        if conversation_id is None:
            # Must already exist BEFORE Turn 1 returns so users can inspect live status
            assert latest_md.is_file()
            seen_running_card.append(latest_md.read_text(encoding="utf-8"))
            return {
                "returncode": 0,
                "conversation_id": "cid-live-1600",
                "status": "SUCCESS",
                "response": "巡检完成：4 槽混跑正常。\nAUTOPILOT_GOAL_REACHED",
                "duration_seconds": 3.5,
                "usage": {"input_tokens": 2000, "cache_read_tokens": 10000},
            }
        return {
            "returncode": 0,
            "conversation_id": conversation_id,
            "status": "SUCCESS",
            "response": "HANDOFF_WRITTEN_OK",
            "duration_seconds": 0.5,
            "usage": {"input_tokens": 1000, "cache_read_tokens": 10000},
        }

    cfg = AutopilotConfig(
        direction="16:00 定时巡检验证",
        mode="once",
        max_generations=1,
        max_turns_per_session=2,
        enable_learn=False,
        agy_bin="agy.exe",
        run_id="unit_latest_status",
        runs_root=runs_root,
        handoffs_root=handoffs_root,
        latest_status_path=latest_md,
    )
    state = run_autopilot(cfg, turn_runner=fake_runner, sleep_fn=lambda _: None)
    assert state.status == "COMPLETED_GOAL_REACHED"
    assert len(seen_running_card) == 1
    assert "RUNNING" in seen_running_card[0]
    assert "执行中" in seen_running_card[0]

    final_card = latest_md.read_text(encoding="utf-8")
    assert "COMPLETED_GOAL_REACHED" in final_card
    assert "巡检完成" in final_card
    assert len(final_card.splitlines()) <= 30
    assert len(final_card.encode("utf-8")) <= 2500


def test_agy_autopilot_does_not_blind_retry_timeout(tmp_path: Path) -> None:
    calls: list[dict] = []
    sleeps: list[float] = []

    def timeout_runner(prompt: str, *, conversation_id=None, **kwargs):
        calls.append({"cid": conversation_id})
        return {
            "returncode": 124,
            "conversation_id": "cid-timed-out-01",
            "status": "TIMEOUT",
            "response": "",
            "error": "agy turn exceeded 1230s wall timeout",
            "duration_seconds": 1200.0,
            "usage": {},
        }

    latest_md = tmp_path / "LATEST_STATUS.md"
    cfg = AutopilotConfig(
        direction="防超时重复起新会话测试",
        mode="once",
        max_generations=1,
        max_turns_per_session=2,
        enable_learn=False,
        agy_bin="agy.exe",
        run_id="unit_no_timeout_retry",
        runs_root=tmp_path / "runs",
        handoffs_root=tmp_path / "handoffs",
        latest_status_path=latest_md,
    )
    state = run_autopilot(cfg, turn_runner=timeout_runner, sleep_fn=sleeps.append)
    assert len(calls) == 1
    assert sleeps == []
    assert state.status == "FAILED_TIMEOUT"
    assert state.generations[0].conversation_id == "cid-timed-out-01"
    card = latest_md.read_text(encoding="utf-8")
    assert "FAILED_TIMEOUT" in card
    assert "cid-time" in card


@pytest.mark.parametrize(
    ("reset_in", "had_usage", "had_receipt", "should_retry"),
    [("49m4s", False, False, True), ("36h", False, False, False),
     ("49m4s", True, False, False), ("49m4s", False, True, False)],
)
def test_agy_autopilot_recovers_initial_quota_rejection(
    tmp_path, monkeypatch, reset_in, had_usage, had_receipt, should_retry,
):
    calls = []
    waits = []
    state_path = tmp_path / "quota" / "state.json"

    def fake_cli(cmd, *, env, **kwargs):
        calls.append(cmd)
        if len(calls) == 1:
            if had_receipt:
                Path(env["WQ_AGY_QUEUE_RECEIPTS"]).write_text('{"job_id":"existing"}\n', encoding="utf-8")
            error = f"Individual quota reached. Please upgrade your subscription to increase your limits. Resets in {reset_in}."
            result = {"conversation_id": "rejected", "status": "ERROR", "response": "", "error": error,
                      "usage": {"input_tokens": 10 if had_usage else 0}}
            return subprocess.CompletedProcess(cmd, 1, json.dumps(result), "")
        result = {"conversation_id": "recovered", "status": "SUCCESS", "response": "AUTOPILOT_WAIT_NEXT_WINDOW"}
        return subprocess.CompletedProcess(cmd, 0, json.dumps(result), "")

    def wait(seconds):
        waits.append(seconds)
        assert json.loads(state_path.read_text(encoding="utf-8"))["status"] == "WAITING_AGY_QUOTA"

    monkeypatch.delenv("ANTIGRAVITY_AGENT", raising=False)
    monkeypatch.setattr(subprocess, "run", fake_cli)
    cfg = AutopilotConfig(direction="恢复额度拒绝", agy_bin="agy.exe", mode="continuous", max_generations=1,
                         max_hours=2.5, runs_root=tmp_path, run_id="quota", latest_status_path=tmp_path / "latest.md")
    state = run_autopilot(cfg, sleep_fn=wait)

    assert state.status == ("COMPLETED_WAIT_NEXT_WINDOW" if should_retry else "FAILED_ERROR")
    assert waits == ([2945] if should_retry else [])
    assert len(calls) == (2 if should_retry else 1)
    assert all("--conversation" not in cmd for cmd in calls)


@pytest.mark.parametrize("write_receipt", [False, True])
def test_agy_print_timeout_keeps_queue_receipt_and_does_not_retry(tmp_path, monkeypatch, write_receipt):
    calls = []

    def fake_cli(cmd, *, env, **kwargs):
        calls.append(cmd)
        assert env["CONTEXT_GUARD_AUTOPILOT"] == "1"
        if write_receipt:
            Path(env["WQ_AGY_QUEUE_RECEIPTS"]).write_text('{"job_id":"EUR-FULL-1","state":"PENDING"}\n', encoding="utf-8")
        failure = {"conversation_id": "cli-test", "status": "ERROR", "response": "partial",
                   "error": "print timeout after 20m0s with the turn still in progress; connection interrupted"}
        return subprocess.CompletedProcess(cmd, 1, json.dumps(failure), "")

    monkeypatch.delenv("ANTIGRAVITY_AGENT", raising=False)
    monkeypatch.setattr(subprocess, "run", fake_cli)
    cfg = AutopilotConfig(direction="真实 CLI 超时格式", agy_bin="agy.exe", mode="continuous",
                         runs_root=tmp_path, run_id="timeout", latest_status_path=tmp_path / "latest.md")
    state = run_autopilot(cfg, sleep_fn=lambda _: pytest.fail("should not retry"))
    assert len(calls) == 1
    assert state.status == "FAILED_TIMEOUT"
    assert state.generations[0].conversation_id == "cli-test"
    assert (tmp_path / "timeout" / "JOBOS_RECEIPTS.jsonl").exists() is write_receipt


def test_agy_queue_receipt_ends_run_before_handoff_or_learn(tmp_path):
    def runner(prompt, *, queue_receipt_path=None, **kwargs):
        assert queue_receipt_path is not None
        assert "pause-all" in prompt and "收到回执后立即" in prompt
        queue_receipt_path.write_text('{"job_id":"EUR-FULL-1","state":"PENDING"}\n', encoding="utf-8")
        return {"status": "SUCCESS", "conversation_id": "cli-test", "response": "EUR-FULL-1 PENDING"}

    cfg = AutopilotConfig(direction="队列交接", agy_bin="agy.exe", mode="continuous", max_generations=3,
                         enable_learn=True, runs_root=tmp_path, run_id="handoff", latest_status_path=tmp_path / "latest.md")
    state = run_autopilot(cfg, turn_runner=runner)
    assert state.status == "COMPLETED_QUEUE_HANDOFF"
    assert [turn.kind for turn in state.turns] == ["work"]
    assert "JOBOS_RECEIPTS.jsonl" in cfg.latest_status_path.read_text(encoding="utf-8")


def test_agy_leaves_uncertain_ssh_write_for_next_inspection(tmp_path):
    def runner(prompt, **kwargs):
        return {"status": "ERROR", "error": "connection lost while waiting for queue receipt"}

    cfg = AutopilotConfig(direction="入队回执未确认", agy_bin="agy.exe", mode="continuous",
                         runs_root=tmp_path, run_id="lost-reply", latest_status_path=tmp_path / "latest.md")
    state = run_autopilot(cfg, turn_runner=runner, sleep_fn=lambda _: pytest.fail("write turn must not be retried"))
    assert state.status == "FAILED_ERROR"
    assert len(state.turns) == 1


@pytest.mark.parametrize("args", [
    ["pause-all"], ["resume-all"], ["run-pc", "test", "--confirm-workers-stopped"],
    ["enqueue", "test", "--region", "EUR", "--universe", "TOP1200", "--stage-band", "EXCLUSIVE_PC",
     "--sim-mode", "PC", "--batch-prefix", "test-", "--planned-items", "1", "--alpha-id", "abc"],
])
def test_agy_queue_guard_blocks_before_ssh(args, tmp_path, monkeypatch, capsys):
    monkeypatch.syspath_prepend("scripts/ops")
    import wq_os_ctl

    monkeypatch.setenv("CONTEXT_GUARD_AUTOPILOT", "1")
    monkeypatch.setenv("WQ_AGY_QUEUE_RECEIPTS", str(tmp_path / "receipts.jsonl"))
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: pytest.fail("blocked command reached SSH"))
    with pytest.raises(SystemExit) as exc:
        wq_os_ctl.main(["--ssh", "guangzhou", *args])
    assert exc.value.code == 2
    assert "Route 7" in capsys.readouterr().err


def test_classify_business_status_covers_all_five_states() -> None:
    assert BUSINESS_STATUSES == ("SUCCESS", "PARTIAL", "BLOCKED", "FAILED", "NO_ACTION_REQUIRED")

    # SUCCESS
    assert classify_business_status("COMPLETED_QUEUE_HANDOFF", has_queue_receipt=True) == "SUCCESS"
    assert classify_business_status("COMPLETED_GOAL_REACHED") == "SUCCESS"
    assert classify_business_status("COMPLETED") == "SUCCESS"

    # NO_ACTION_REQUIRED
    assert classify_business_status("RUNNING", lock_skipped=True) == "NO_ACTION_REQUIRED"
    assert classify_business_status("FAILED_ERROR", lock_skipped=True, preflight_ok=False) == "NO_ACTION_REQUIRED"
    assert classify_business_status("COMPLETED_WAIT_NEXT_WINDOW") == "NO_ACTION_REQUIRED"

    # BLOCKED
    assert classify_business_status("RUNNING", blocked_reason="WAITING_JOBOS: heartbeat stale") == "BLOCKED"
    assert classify_business_status("WAITING_AGY_QUOTA") == "BLOCKED"

    # PARTIAL (max hours, AI quota/timeout after deterministic preflight, or failed after queue receipt)
    assert classify_business_status("STOPPED_MAX_HOURS") == "PARTIAL"
    assert classify_business_status("FAILED_ERROR", preflight_ok=True, has_queue_receipt=False) == "PARTIAL"
    assert classify_business_status("FAILED_TIMEOUT", preflight_ok=False, has_queue_receipt=True) == "PARTIAL"
    assert classify_business_status("RUNNING") == "PARTIAL"

    # FAILED (hard failure with neither deterministic preflight nor queue receipt)
    assert classify_business_status("FAILED_ERROR", preflight_ok=False, has_queue_receipt=False) == "FAILED"
    assert classify_business_status("FAILED_TIMEOUT", preflight_ok=False, has_queue_receipt=False) == "FAILED"


def test_run_autopilot_writes_business_receipt_and_keeps_latest_status_compact(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("ANTIGRAVITY_AGENT", raising=False)
    runs_root = tmp_path / "runs"
    latest_md = tmp_path / "LATEST_STATUS.md"

    def runner(prompt: str, *, queue_receipt_path=None, **kwargs):
        assert queue_receipt_path is not None
        queue_receipt_path.write_text(
            json.dumps(
                {
                    "job_id": "EUR-FULL-20261214",
                    "region": "EUR",
                    "universe": "TOP1200",
                    "stage_band": "S34",
                    "state": "PENDING",
                    "planned_items": 8,
                }
            )
            + "\n",
            encoding="utf-8",
        )
        return {
            "returncode": 0,
            "conversation_id": "cid-receipt-01",
            "status": "SUCCESS",
            "response": "EUR-FULL-20261214 queued (8 items).",
            "duration_seconds": 1.1,
            "usage": {"input_tokens": 3000, "cache_read_tokens": 5000},
        }

    cfg = AutopilotConfig(
        direction="四区可交因子精修入队测试",
        mode="continuous",
        max_generations=2,
        enable_learn=False,
        agy_bin="agy.exe",
        run_id="receipt_handoff_run",
        runs_root=runs_root,
        handoffs_root=tmp_path / "handoffs",
        latest_status_path=latest_md,
    )
    state = run_autopilot(cfg, turn_runner=runner, sleep_fn=lambda _: None)
    assert state.status == "COMPLETED_QUEUE_HANDOFF"

    receipt_file = runs_root / "receipt_handoff_run" / "RECEIPT.json"
    assert receipt_file.is_file()
    receipt = json.loads(receipt_file.read_text(encoding="utf-8"))
    expected_keys = {
        "slot",
        "run_id",
        "track_id",
        "business_status",
        "internal_status",
        "lock_state",
        "started_at_utc",
        "finished_at_utc",
        "exit_reason",
        "last_completed_step",
        "job_ids",
        "accepted_items",
        "conversation_ids",
        "preflight_summary",
        "next_action",
    }
    assert expected_keys.issubset(receipt.keys())
    assert receipt["run_id"] == "receipt_handoff_run"
    assert receipt["internal_status"] == "COMPLETED_QUEUE_HANDOFF"
    assert receipt["business_status"] == "SUCCESS"
    assert receipt["job_ids"] == ["EUR-FULL-20261214"]
    assert receipt["accepted_items"] == 8
    assert receipt["conversation_ids"] == ["cid-receipt-01"]
    assert receipt["last_completed_step"] == "JOBOS_QUEUE_HANDOFF"

    card = latest_md.read_text(encoding="utf-8")
    assert len(card.splitlines()) <= 30
    assert len(card.encode("utf-8")) <= 2500


def test_write_scheduled_receipt_atomic_append_and_validation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("ANTIGRAVITY_AGENT", raising=False)
    log_dir = tmp_path / "sched_runs"

    r1 = {
        "slot": "0810",
        "run_id": "",
        "track_id": "agy_os_autopilot_v1",
        "business_status": "BLOCKED",
        "internal_status": "WAITING_JOBOS",
        "lock_state": "ACQUIRED",
        "started_at_utc": "2026-12-14T00:10:00+00:00",
        "finished_at_utc": "2026-12-14T00:10:05+00:00",
        "exit_reason": "WAITING_JOBOS",
        "last_completed_step": "02_JOBOS_LIVE_CHECK",
        "job_ids": [],
        "accepted_items": 0,
        "conversation_ids": [],
        "preflight_summary": {"preflight_ok": False, "jobos_live_ok": False},
        "next_action": "Check Guangzhou JobOS service manually.",
    }
    out1 = write_scheduled_receipt(log_dir, r1)
    assert out1 == log_dir / "LAST_RECEIPT_0810.json"
    assert json.loads(out1.read_text(encoding="utf-8"))["business_status"] == "BLOCKED"

    # Second write to same slot replaces LAST_RECEIPT_0810.json atomically and appends JSONL history
    r2 = {
        **r1,
        "run_id": "run_quota_partial",
        "business_status": "PARTIAL",
        "internal_status": "FAILED_ERROR",
        "exit_reason": "Individual quota reached",
        "last_completed_step": "03_DETERMINISTIC_PREFLIGHT",
        "preflight_summary": {"preflight_ok": True, "big4_completed_total": 3200, "big4_gap_to_target": 1600},
    }
    out2 = write_scheduled_receipt(log_dir, r2)
    assert out2 == out1
    assert json.loads(out2.read_text(encoding="utf-8"))["business_status"] == "PARTIAL"
    assert not list(log_dir.glob(".LAST_RECEIPT_*.tmp"))

    jsonl_lines = (log_dir / "SCHEDULER_RECEIPTS.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(jsonl_lines) == 2
    assert [json.loads(line)["business_status"] for line in jsonl_lines] == ["BLOCKED", "PARTIAL"]

    with pytest.raises(ValueError, match="Invalid business_status"):
        write_scheduled_receipt(log_dir, {**r2, "business_status": "NOT_A_VALID_STATE"})


def test_agy_autopilot_cli_write_receipt_preserves_preflight_on_ai_quota_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("ANTIGRAVITY_AGENT", raising=False)
    from wq_research_v2.agy_autopilot import _cli_main

    log_dir = tmp_path / "runs"
    run_dir = log_dir / "run_ai_quota_01"
    run_dir.mkdir(parents=True)
    # Simulate run_autopilot having persisted a FAILED_ERROR receipt after AI quota exhaustion
    failed_state = AutopilotState(
        run_id="run_ai_quota_01",
        status="FAILED_ERROR",
        started_at_utc="2026-12-14T00:10:02+00:00",
        updated_at_utc="2026-12-14T00:10:15+00:00",
    )
    run_receipt = build_business_receipt(
        failed_state,
        run_dir,
        exit_reason="FAILED_ERROR: Individual quota reached.",
    )
    assert run_receipt["business_status"] == "FAILED"
    (run_dir / "RECEIPT.json").write_text(json.dumps(run_receipt, ensure_ascii=False), encoding="utf-8")

    # Scheduler invokes --write-receipt with deterministic preflight_summary + preflight_ok=True
    payload_file = tmp_path / "payload.json"
    payload_file.write_text(
        json.dumps(
            {
                "slot": "0810",
                "run_id": "run_ai_quota_01",
                "lock_state": "ACQUIRED",
                "preflight_ok": True,
                "exit_code": 1,
                "started_at_utc": "2026-12-14T00:10:00+00:00",
                "finished_at_utc": "2026-12-14T00:10:16+00:00",
                "preflight_summary": {
                    "preflight_ok": True,
                    "daily_acceptance_ok": True,
                    "big4_completed_total": 4100,
                    "big4_gap_to_target": 700,
                    "independent_delivered_count": 1,
                    "independent_gap": 1,
                    "zero_supply_regions": ["ASI"],
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8-sig",
    )
    rc = _cli_main(["--write-receipt", "--log-dir", str(log_dir), "--input", str(payload_file)])
    assert rc == 0

    last_receipt = json.loads((log_dir / "LAST_RECEIPT_0810.json").read_text(encoding="utf-8"))
    assert last_receipt["business_status"] == "PARTIAL"
    assert last_receipt["internal_status"] == "FAILED_ERROR"
    assert last_receipt["last_completed_step"] == "03_DETERMINISTIC_PREFLIGHT"
    assert last_receipt["preflight_summary"]["big4_gap_to_target"] == 700
    assert last_receipt["preflight_summary"]["zero_supply_regions"] == ["ASI"]
