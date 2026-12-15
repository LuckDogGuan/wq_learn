from contextlib import closing
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import runpy
import shlex
import subprocess
import sys
from types import SimpleNamespace

import pytest

from wq_research_v2.alpha_screen_rules import QUALITY_REQUIRED
from wq_research_v2.alpha_screen_store import ScreenStore, encode
from wq_research_v2.job_os_daily_final import enable_daily_final_capture
from wq_research_v2.job_os_manager import JobOSManager
from wq_research_v2.ledger_store import LedgerStore
from wq_research_v2.runtime_control import (
    DRAIN_CONFIRMED_PREFIX, PLATFORM_LOCK_FILENAME, RuntimeControl, WorkerPoolBusyError, platform_worker_lock,
)
from wq_research_v2.sim_runner import JOB_OS_COMPLETION_UNCONFIRMED


def test_runtime_defaults_roundtrip_and_caps(tmp_path):
    path = tmp_path / "control.json"
    control = RuntimeControl(path)
    default = control.load()
    assert not default.paused
    updated = replace(default, paused=True, max_slots=2, region_caps={"glb": 4, "eur": 9})
    control.save(updated)
    assert control.load() == updated
    assert control.load().region_caps == {"GLB": 3, "EUR": 4}
    assert list(tmp_path.iterdir()) == [path]
    path.write_text('{"region_caps":{"glb":2},"region_batch_sizes":{"glb":8}}', encoding="utf-8")
    assert control.load().region_caps == {"GLB": 3}
    assert control.load().region_batch_sizes == {"GLB": 6}
    path.write_text('{"paused":"false"}', encoding="utf-8")
    with pytest.raises(ValueError, match="boolean"):
        control.load()


def test_cli_pause_status_and_remote_shell_quoting(tmp_path):
    script = Path(__file__).resolve().parents[2] / "scripts" / "ops" / "wq_os_ctl.py"
    control = tmp_path / "runtime control.json"
    progress = tmp_path / "progress.json"
    progress.write_text('{"six_hour":30}', encoding="utf-8")
    cmd = [sys.executable, str(script), "--db", str(tmp_path / "queue.db"),
           "--control", str(control), "--progress", str(progress)]
    subprocess.run([*cmd, "pause-all"], check=True, capture_output=True)
    result = subprocess.run([*cmd, "status"], check=True, capture_output=True, text=True)
    status = json.loads(result.stdout)
    assert status["runtime"]["paused"] is True
    assert status["progress"]["six_hour"] == 30

    ssh_command = runpy.run_path(str(script))["_ssh_command"]
    reason = "operator's hold; $(whoami)"
    remote = ssh_command("guangzhou", ["--ssh=guangzhou", "freeze", "JOB1", "--reason", reason])
    assert remote[:2] == ["ssh", "guangzhou"]
    assert shlex.split(remote[2])[-4:] == ["freeze", "JOB1", "--reason", reason]
    assert "WorkingDirectory" in remote[2]
    with pytest.raises(ValueError, match="invalid SSH host"):
        ssh_command("-oProxyCommand=other", [])


def test_scheduled_live_status_requires_service_and_fresh_progress():
    script = Path(__file__).resolve().parents[2] / "scripts" / "ops" / "wq_os_ctl.py"
    cli = runpy.run_path(str(script))
    remote = cli["_ssh_command"]("guangzhou", ["--ssh", "guangzhou", "status", "--summary", "--require-live"],
                                 require_service=True)[-1]
    assert remote.startswith("systemctl is-active --quiet worldquant-route1-eur.service")
    assert shlex.split(remote)[-2:] == ["status", "--summary"]
    check = cli["_require_live_progress"]
    now = datetime.now(timezone.utc)
    check({"progress": {"observed_at_cst": now.isoformat()}})
    with pytest.raises(ValueError, match="heartbeat is stale"):
        check({"progress": {"observed_at_cst": (now - timedelta(minutes=17)).isoformat()}})


def test_cli_rejects_glb_slot_override(tmp_path):
    script = Path(__file__).resolve().parents[2] / "scripts" / "ops" / "wq_os_ctl.py"
    control = tmp_path / "runtime.json"
    cmd = [sys.executable, str(script), "--control", str(control), "--db", str(tmp_path / "queue.db")]

    result = subprocess.run([*cmd, "set-slots", "--slots", "4", "--cap", "glb:2"],
                            capture_output=True, text=True)

    assert result.returncode != 0
    assert "GLB slots are locked to 3" in result.stderr
    assert not control.exists()


def test_cli_status_summary_omits_job_details_and_counts_rows(tmp_path, capsys):
    script = Path(__file__).resolve().parents[2] / "scripts" / "ops" / "wq_os_ctl.py"
    main = runpy.run_path(str(script))["main"]
    db_path = tmp_path / "queue.db"
    progress = tmp_path / "progress.json"
    progress.write_text(json.dumps({"runway_days": 0.1, "jobs": [{"job_id": "roll"}],
                                   "daily_final": {"platform_drain_blockers": list(range(12)),
                                                   "batches": list(range(15))}}), encoding="utf-8")
    batch = tmp_path / "roll-01.json"
    batch.write_text(json.dumps({"batch_id": batch.stem, "region": "EUR", "universe": "TOP1200",
                                 "simulation_mode": "QUICK", "items": [{"expression": "rank(close)"}]}), encoding="utf-8")
    JobOSManager(db_path).enqueue_job("roll", "roll", "EUR", "TOP1200", "S12", "QUICK", "roll-", 1, spec_paths=[batch])
    main(["--db", str(db_path), "--control", str(tmp_path / "runtime.json"), "--progress", str(progress), "status", "--summary"])
    status = json.loads(capsys.readouterr().out)
    assert status["job_groups"] == [{"state": "PENDING", "region": "EUR", "universe": "TOP1200",
                                     "stage_band": "S12", "job_count": 1, "remaining_items": 1}]
    assert status["platform_drain_blocker_count"] == 0
    assert status["progress"]["daily_final"]["platform_drain_blocker_count"] == 12
    assert len(status["progress"]["daily_final"]["platform_drain_blockers"]) == 10
    assert status["progress"]["daily_final"]["batches_count"] == 15
    assert status["progress"]["daily_final"]["batches"] == list(range(10))
    assert status["progress"]["runway_days"] == 0.1
    assert "jobs" not in status and "jobs" not in status["progress"]


def test_rotation_cli_reloads_rule_changes_without_restarting(tmp_path, capsys):
    script = Path(__file__).resolve().parents[2] / "scripts" / "ops" / "wq_os_ctl.py"
    main = runpy.run_path(str(script))["main"]
    path = tmp_path / "control.json"
    base = ["--control", str(path), "rotation"]
    main([*base, "set", "USA/TOP3000", "--good", "24", "--unverified", "8"])
    main([*base, "pause", "USA/TOP3000", "template", "T1", "--reason", "verify"])
    control = RuntimeControl(path)
    rules = control.load().rotation.for_scope("USA", "TOP3000")
    assert (rules.good, rules.unverified, rules.revision) == (24, 8, 2)
    assert rules.blocked("ds", "field", "T1")
    main([*base, "refresh-pending", "USA/TOP3000"])
    main([*base, "resume", "USA/TOP3000", "template", "T1"])
    capsys.readouterr()
    main([*base, "status", "USA/TOP3000"])
    report = json.loads(capsys.readouterr().out)
    assert report["rules"]["refresh_revision"] == 3 and not report["rules"]["paused"]


def test_pc_handoff_requires_pause_and_lock_and_uses_existing_explicit_results(tmp_path):
    script = Path(__file__).resolve().parents[2] / "scripts" / "ops" / "wq_os_ctl.py"
    run_pc = runpy.run_path(str(script))["_run_exclusive_pc"]
    manager = JobOSManager(tmp_path / "queue.db")
    control = RuntimeControl(tmp_path / "runtime_control.json")
    progress = tmp_path / "progress.json"
    args = SimpleNamespace(job_id="PC1", progress=progress)
    manager.enqueue_job(
        "PC1", "example", "EUR", "TOP1200", "EXCLUSIVE_PC", "PC", "PC1-", 1, alpha_ids=["ALPHA1"],
    )
    progress.write_text('{"state":"RUNNING"}', encoding="utf-8")
    with pytest.raises(ValueError, match="fresh PAUSED"):
        run_pc(manager, control, args)

    control.save(replace(control.load(), paused=True))
    progress.write_text('{"state":"PAUSED","startup_reconciliation_pending":true}', encoding="utf-8")
    with pytest.raises(ValueError, match="reconcile outstanding"):
        run_pc(manager, control, args)
    progress.write_text('{"state":"PAUSED"}', encoding="utf-8")
    with platform_worker_lock(tmp_path / PLATFORM_LOCK_FILENAME):
        with pytest.raises(WorkerPoolBusyError):
            run_pc(manager, control, args)
    assert manager.get_job("PC1").state == "PENDING"

    prior_results = tmp_path / "exclusive_pc" / "PC1" / "pc_results.json"
    prior_results.parent.mkdir(parents=True)
    prior_results.write_text('{"ALPHA1":{"pc":0.22}}', encoding="utf-8")
    manager.start_job("PC1")
    assert manager.recover_running_jobs() == []
    result = run_pc(manager, control, args)
    assert result["unresolved"] == []
    assert manager.get_job("PC1").state == "COMPLETED"


def _write_test_spec(path: Path, region: str, universe: str, mode: str, count: int) -> Path:
    path.write_text(
        json.dumps(
            {
                "batch_id": path.stem,
                "region": region,
                "universe": universe,
                "simulation_mode": mode,
                "items": [{"expression": f"rank(close_{i})"} for i in range(count)],
            }
        ),
        encoding="utf-8",
    )
    return path


def test_cli_status_summary_includes_drain_audit_and_region_supply(tmp_path, capsys):
    script = Path(__file__).resolve().parents[2] / "scripts" / "ops" / "wq_os_ctl.py"
    main = runpy.run_path(str(script))["main"]
    db_path = tmp_path / "queue.db"
    progress = tmp_path / "progress.json"
    now_utc = datetime.now(timezone.utc)
    progress.write_text(
        json.dumps({"observed_at_cst": now_utc.isoformat(), "jobs": [{"job_id": "eur_pending"}]}),
        encoding="utf-8",
    )

    with closing(LedgerStore(db_path)) as ledger:
        ledger.create_batch(
            "DRAINED-01",
            hypothesis_id="h-drain",
            queue_type="NORMAL",
            source_side="ADMIN_ORIGINAL",
            region="EUR",
            universe="TOP1200",
            delay=1,
            simulation_mode="QUICK",
            slots_required=1,
            est_platform_date="2026-12-14",
        )
        ledger.upsert_sim_task(
            {
                "task_id": "DRAINED-01-000",
                "batch_id": "DRAINED-01",
                "payload_fingerprint": "fp-drain-0",
                "canonical_dedup_key": "dk-drain-0",
                "source_side": "ADMIN_ORIGINAL",
                "queue_type": "NORMAL",
                "region": "EUR",
                "universe": "TOP1200",
                "delay": 1,
                "simulation_mode": "QUICK",
                "expression": "rank(close_0)",
                "settings_json": json.dumps({"region": "EUR", "universe": "TOP1200", "delay": 1}),
                "status": "RESULTS_UNOBSERVED",
                "reconcile_attempts": 1,
                "error_reason": (
                    f"{DRAIN_CONFIRMED_PREFIX}2026-12-14T01:00:00+00:00: confirmed terminal | "
                    f"{JOB_OS_COMPLETION_UNCONFIRMED}: poll timeout"
                ),
                "submitted_at_utc": "2026-12-14T00:30:00+00:00",
                "est_platform_date": "2026-12-14",
            }
        )
        ledger.upsert_sim_task(
            {
                "task_id": "DRAINED-01-001",
                "batch_id": "DRAINED-01",
                "payload_fingerprint": "fp-drain-1",
                "canonical_dedup_key": "dk-drain-1",
                "source_side": "ADMIN_ORIGINAL",
                "queue_type": "NORMAL",
                "region": "EUR",
                "universe": "TOP1200",
                "delay": 1,
                "simulation_mode": "QUICK",
                "expression": "rank(close_1)",
                "settings_json": json.dumps({"region": "EUR", "universe": "TOP1200", "delay": 1}),
                "status": "COMPLETED_QUICK",
                "submitted_at_utc": "2026-12-14T00:40:00+00:00",
                "completed_at_utc": "2026-12-14T00:45:00+00:00",
                "est_platform_date": "2026-12-14",
            }
        )

    manager = JobOSManager(db_path)
    eur_spec = _write_test_spec(tmp_path / "EURP-01.json", "EUR", "TOP1200", "QUICK", 480)
    usa_spec = _write_test_spec(tmp_path / "USAS-01.json", "USA", "TOP3000", "QUICK", 960)
    asi_spec = _write_test_spec(tmp_path / "ASIF-01.json", "ASI", "MINVOL1M", "QUICK", 480)
    drained_spec = _write_test_spec(tmp_path / "DRAINED-01.json", "EUR", "TOP1200", "QUICK", 2)

    manager.enqueue_job("eur_pending", "eur_pending", "EUR", "TOP1200", "S12", "QUICK", "EURP-", 480, spec_paths=[eur_spec])
    manager.enqueue_job("usa_susp", "usa_susp", "USA", "TOP3000", "S12", "QUICK", "USAS-", 960, spec_paths=[usa_spec])
    manager.suspend_job("usa_susp", "paused for test")
    manager.enqueue_job("asi_frz", "asi_frz", "ASI", "MINVOL1M", "S12", "QUICK", "ASIF-", 480, spec_paths=[asi_spec])
    manager.freeze_job("asi_frz", "frozen for test")
    manager.enqueue_job("eur_drained", "eur_drained", "EUR", "TOP1200", "S12", "QUICK", "DRAINED-", 2, spec_paths=[drained_spec])

    main(["--db", str(db_path), "--control", str(tmp_path / "runtime.json"), "--progress", str(progress), "status", "--summary"])
    status = json.loads(capsys.readouterr().out)

    assert status["drain_audit"]["can_enter_final"] is True
    assert status["drain_audit"]["inflight_batch_count"] == 0
    assert status["drain_audit"]["unconfirmed_unobserved_batch_count"] == 0
    assert status["drain_audit"]["drain_confirmed_unobserved_batch_count"] == 1
    assert status["platform_drain_blocker_count"] == 0

    assert status["region_supply"]["suspended_total"] == 960
    assert status["region_supply"]["frozen_total"] == 480
    assert status["region_supply"]["big4_executable_total"] == 480
    assert status["big4_executable_remaining_days"] == 0.1
    assert status["executable_remaining_days"] == 0.1
    assert status["remaining_days"] > status["big4_executable_remaining_days"]

    assert status["ledger_activity"]["last_submitted_at_utc"] == "2026-12-14T00:40:00+00:00"
    assert status["ledger_activity"]["last_completed_at_utc"] == "2026-12-14T00:45:00+00:00"
    assert status["ledger_activity"]["heartbeat_stale"] is False
    assert isinstance(status["ledger_activity"]["heartbeat_age_sec"], (int, float))


def test_cli_daily_acceptance_and_route7_readonly_whitelist(tmp_path, monkeypatch, capsys):
    script = Path(__file__).resolve().parents[2] / "scripts" / "ops" / "wq_os_ctl.py"
    main = runpy.run_path(str(script))["main"]
    db_path = tmp_path / "ledger.db"
    ny_day = "2026-12-14"
    completed_ts = "2026-12-14T15:00:00+00:00"

    with closing(LedgerStore(db_path)) as ledger:
        enable_daily_final_capture(ledger, ny_day)
        for aid, region, universe in (("ALPHA_EUR_1", "EUR", "TOP1200"), ("ALPHA_USA_1", "USA", "TOP3000")):
            ledger.create_batch(
                aid,
                hypothesis_id="h-accept",
                queue_type="NORMAL",
                source_side="ADMIN_ORIGINAL",
                region=region,
                universe=universe,
                delay=1,
                simulation_mode="FULL",
                slots_required=1,
                est_platform_date=ny_day,
            )
            ledger.upsert_sim_task(
                {
                    "task_id": aid,
                    "batch_id": aid,
                    "payload_fingerprint": f"fp-{aid}",
                    "canonical_dedup_key": f"dk-{aid}",
                    "source_side": "ADMIN_ORIGINAL",
                    "queue_type": "NORMAL",
                    "region": region,
                    "universe": universe,
                    "delay": 1,
                    "simulation_mode": "FULL",
                    "expression": "rank(close)",
                    "settings_json": json.dumps({"region": region, "universe": universe, "delay": 1}),
                    "status": "COMPLETED_FULL",
                    "alpha_id": aid,
                    "sharpe": 1.9,
                    "fitness": 1.4,
                    "turnover": 0.12,
                    "margin": 0.002,
                    "submitted_at_utc": "2026-12-14T14:00:00+00:00",
                    "completed_at_utc": completed_ts,
                    "est_platform_date": ny_day,
                }
            )
    with closing(ScreenStore(db_path)) as store, store.db:
        for aid, region, universe in (("ALPHA_EUR_1", "EUR", "TOP1200"), ("ALPHA_USA_1", "USA", "TOP3000")):
            store.db.execute(
                "INSERT INTO job_os_daily_final VALUES (?,?,?,?,?,?)",
                (
                    ny_day,
                    aid,
                    aid,
                    "READY",
                    encode({"region": region, "universe": universe, "sc": 0.31, "pc": 0.42, "margin": 0.002}),
                    completed_ts,
                ),
            )

    rc = main(
        [
            "--db", str(db_path),
            "daily-acceptance",
            "--ny-day", ny_day,
            "--daily-target", "2",
            "--target-alphas", "2",
        ]
    )
    assert rc == 0
    report = json.loads(capsys.readouterr().out)
    assert report["ny_day"] == ny_day
    assert report["big4"]["completed_total"] == 2
    assert report["independent_delivered_count"] == 2
    assert report["target_backtest_met"] is True
    assert report["target_independent_met"] is True
    assert report["both_targets_met"] is True

    monkeypatch.setenv("CONTEXT_GUARD_AUTOPILOT", "1")
    recorded_cmds = []

    def fake_run(cmd, **kwargs):
        recorded_cmds.append((cmd, kwargs))
        return SimpleNamespace(returncode=0, stdout="{}\n")

    monkeypatch.setattr(subprocess, "run", fake_run)
    rc_ssh = main(["--ssh", "guangzhou", "daily-acceptance", "--ny-day", ny_day, "--target-alphas", "2"])
    assert rc_ssh == 0
    assert len(recorded_cmds) == 1
    ssh_cmd = recorded_cmds[0][0]
    assert "guangzhou" in ssh_cmd
    assert "daily-acceptance" in ssh_cmd[-1]
    assert ny_day in ssh_cmd[-1]

    with pytest.raises(SystemExit) as exc_info:
        main(["--ssh", "guangzhou", "pause-all"])
    assert exc_info.value.code != 0


def test_cli_inventory_big4_only_filter(tmp_path, capsys):
    script = Path(__file__).resolve().parents[2] / "scripts" / "ops" / "wq_os_ctl.py"
    main = runpy.run_path(str(script))["main"]
    db_path = tmp_path / "ledger.db"
    job_root = tmp_path / "job_os"
    control_path = job_root / "runtime_control.json"
    now_iso = datetime.now(timezone.utc).isoformat()
    today_day = datetime.now(timezone.utc).date().isoformat()
    checks = [{"name": name, "result": "PASS"} for name in sorted(QUALITY_REQUIRED | {"LOW_2Y_SHARPE", "IS_LADDER_SHARPE"})]
    pyramid = {"name": "MATCHES_PYRAMID", "result": "PASS", "effective": 1, "pyramids": [{"name": "fundamental"}]}

    for region, universe, filename in (("EUR", "TOP1200", "EUR.json"), ("JPN", "TOP500", "JPN-TOP500.json")):
        meta_path = job_root / "metadata" / filename
        meta_path.parent.mkdir(parents=True, exist_ok=True)
        meta_path.write_text(
            encode(
                {
                    "source": "fixture",
                    "region": region,
                    "universe": universe,
                    "delay": 1,
                    "fields": [{"id": "field_one", "type": "MATRIX", "dataset_id": "ds_one", "category_id": "fundamental"}],
                }
            ),
            encoding="utf-8",
        )

    with closing(LedgerStore(db_path)) as ledger:
        enable_daily_final_capture(ledger, today_day)
        for aid, region, universe in (("EUR_READY_1", "EUR", "TOP1200"), ("JPN_READY_1", "JPN", "TOP500")):
            ledger.create_batch(
                aid,
                hypothesis_id=None,
                queue_type="NORMAL",
                source_side="ADMIN_ORIGINAL",
                region=region,
                universe=universe,
                delay=1,
                simulation_mode="FULL",
                slots_required=1,
            )
            settings = {"region": region, "universe": universe, "delay": 1, "maxTrade": "ON", "simulationMode": "FULL"}
            ledger.upsert_sim_task(
                {
                    "task_id": aid,
                    "batch_id": aid,
                    "region": region,
                    "universe": universe,
                    "delay": 1,
                    "queue_type": "NORMAL",
                    "source_side": "ADMIN_ORIGINAL",
                    "simulation_mode": "FULL",
                    "status": "COMPLETED_FULL",
                    "payload_fingerprint": aid,
                    "canonical_dedup_key": aid,
                    "expression": "rank(field_one)",
                    "settings_json": encode(settings),
                    "checks_json": encode([*checks, pyramid]),
                    "alpha_id": aid,
                    "sharpe": 1.85,
                    "fitness": 1.25,
                    "margin": 0.003,
                    "completed_at_utc": now_iso,
                }
            )
    with closing(ScreenStore(db_path)) as store, store.db:
        for aid in ("EUR_READY_1", "JPN_READY_1"):
            store.db.execute(
                "INSERT INTO job_os_daily_final VALUES (?,?,?,?,?,?)",
                (
                    today_day,
                    aid,
                    aid,
                    "READY",
                    encode({"sc": 0.35, "pc": 0.45, "categories": ["fundamental"], "pyramid_effective": 1}),
                    now_iso,
                ),
            )

    main(["--db", str(db_path), "--control", str(control_path), "inventory", "--category", "ready"])
    unfiltered = json.loads(capsys.readouterr().out)
    assert unfiltered["matched"] == 2
    assert {row["region"] for row in unfiltered["items"]} == {"EUR", "JPN"}

    main(["--db", str(db_path), "--control", str(control_path), "inventory", "--category", "ready", "--big4-only"])
    filtered = json.loads(capsys.readouterr().out)
    assert filtered["big4_only"] is True
    assert filtered["matched"] == 1
    assert filtered["counts"] == {"READY": 1}
    assert [row["alpha_id"] for row in filtered["items"]] == ["EUR_READY_1"]
    assert filtered["scopes"] == [
        {"region": "EUR", "universe": "TOP1200", "READY": 1, "tower_eligible_at_observation": 1}
    ]
