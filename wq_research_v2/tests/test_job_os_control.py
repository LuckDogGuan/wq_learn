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

from wq_research_v2.job_os_manager import JobOSManager
from wq_research_v2.runtime_control import (
    PLATFORM_LOCK_FILENAME, RuntimeControl, WorkerPoolBusyError, platform_worker_lock,
)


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
