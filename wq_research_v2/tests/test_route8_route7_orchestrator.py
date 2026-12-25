"""Unit tests for out-of-process scripts/ops/route8_route7_orchestrator.py and systemd units."""
from __future__ import annotations

import ast
from contextlib import closing
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
import sqlite3
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
ORCH_PATH = REPO_ROOT / "scripts" / "ops" / "route8_route7_orchestrator.py"
SPEC = importlib.util.spec_from_file_location("route8_route7_orchestrator", ORCH_PATH)
assert SPEC and SPEC.loader
orch = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = orch
SPEC.loader.exec_module(orch)


def _create_r8_ledger(path: Path, *, state: str = "COMPLETED_FULL", stalled: int = 0, size: int = 8) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS batches(
                id INTEGER PRIMARY KEY, state TEXT NOT NULL, size INTEGER NOT NULL,
                day TEXT NOT NULL, started TEXT NOT NULL, progress TEXT NOT NULL,
                location TEXT, reserved INTEGER NOT NULL, actual INTEGER,
                stalled INTEGER NOT NULL DEFAULT 0, reconciled INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        conn.execute(
            "INSERT INTO batches(id,state,size,day,started,progress,reserved,actual,stalled,reconciled) VALUES(1,?,?,'2026-12-21','t','t',32,?, ?,0)",
            (state, size, 32 if state == "COMPLETED_FULL" else None, stalled),
        )
        conn.commit()
    return path


def _create_r7_db(path: Path, *, in_flight: int = 0, open_plans: int = 0, unobserved: int = 0) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS sim_tasks (task_id TEXT PRIMARY KEY, status TEXT)")
        conn.execute("CREATE TABLE IF NOT EXISTS job_os_submission_plan (plan_id INTEGER PRIMARY KEY, state TEXT)")
        for i in range(in_flight):
            conn.execute("INSERT INTO sim_tasks VALUES (?, 'SUBMITTED')", (f"inf_{i}",))
        for i in range(unobserved):
            conn.execute("INSERT INTO sim_tasks VALUES (?, 'RESULTS_UNOBSERVED')", (f"uno_{i}",))
        for i in range(open_plans):
            conn.execute("INSERT INTO job_os_submission_plan VALUES (?, 'POST_STARTED')", (i + 1,))
        conn.commit()
    return path


def test_handback_to_route7_happy_path_and_only_starts_sim_service(tmp_path: Path):
    r8_ctrl = tmp_path / "r8" / "daemon_control.json"
    r8_hb = tmp_path / "r8" / "daemon_heartbeat.json"
    r8_ctrl.parent.mkdir(parents=True)
    r8_ctrl.write_text(json.dumps({"paused": True, "reason": "daily_budget_1000_handback_route7"}), encoding="utf-8")
    r8_hb.write_text(json.dumps({"status": "PAUSED", "ledger_state": "READY"}), encoding="utf-8")
    r8_led = _create_r8_ledger(tmp_path / "arc_daemon_v4.sqlite3", state="COMPLETED_FULL")

    r7_ctrl = tmp_path / "r7" / "runtime_control.json"
    r7_ctrl.parent.mkdir(parents=True)
    r7_ctrl.write_text(json.dumps({"paused": True}), encoding="utf-8")
    r7_db = _create_r7_db(tmp_path / "wq_v2_ledger.db")

    calls: list[tuple[str, str]] = []

    def fake_ctl(act: str) -> tuple[bool, str]:
        calls.append(("ctl", act))
        if act == "resume-all":
            r7_ctrl.write_text(json.dumps({"paused": False}), encoding="utf-8")
        return True, "ok"

    def fake_sys(act: str, unit: str) -> tuple[bool, str]:
        calls.append((act, unit))
        return True, "ok"

    rc, res = orch.handback_to_route7_cmd(
        ny_day="2026-12-21",
        state_dir=tmp_path / "sw",
        route8_control=r8_ctrl,
        route8_heartbeat=r8_hb,
        route8_ledger=r8_led,
        route7_db=r7_db,
        route7_control=r7_ctrl,
        route7_progress=tmp_path / "r7" / "progress.json",
        ctl_fn=fake_ctl,
        systemctl_action_fn=fake_sys,
        systemctl_inactive_fn=lambda units: (False, list(units)),
        quota_fn=lambda d: 1004,
    )
    assert rc == 0
    assert res["status"] == "HANDED_BACK_TO_ROUTE7"
    assert calls == [("ctl", "resume-all"), ("start", "worldquant-route1-eur.service")]
    assert "worldquant-alpha-screen.service" in res["not_started_units"]
    assert json.loads(r7_ctrl.read_text(encoding="utf-8"))["paused"] is False
    state = json.loads((tmp_path / "sw" / orch.STATE_FILENAME).read_text(encoding="utf-8"))
    assert state["active_route"] == 7 and state["last_handback_ny_day"] == "2026-12-21"

    # Idempotent rerun when Route 7 is already active
    rc2, res2 = orch.handback_to_route7_cmd(
        ny_day="2026-12-21",
        state_dir=tmp_path / "sw",
        route8_control=r8_ctrl,
        route8_heartbeat=r8_hb,
        route8_ledger=r8_led,
        route7_db=r7_db,
        route7_control=r7_ctrl,
        route7_progress=tmp_path / "r7" / "progress.json",
        ctl_fn=fake_ctl,
        systemctl_action_fn=fake_sys,
        systemctl_inactive_fn=lambda units: (False, list(units)),
        quota_fn=lambda d: 1004,
    )
    assert rc2 == 0 and res2["status"] == "ALREADY_HANDED_BACK"


@pytest.mark.parametrize("bad_case", ["not_paused", "uncertain_ledger", "inflight_ledger", "halted_hb", "quota_fail", "forbidden_unit"])
def test_handback_blocks_unsafe_conditions(tmp_path: Path, bad_case: str):
    r8_ctrl = tmp_path / "r8" / "daemon_control.json"
    r8_hb = tmp_path / "r8" / "daemon_heartbeat.json"
    r8_ctrl.parent.mkdir(parents=True)
    r8_ctrl.write_text(json.dumps({"paused": bad_case != "not_paused"}), encoding="utf-8")
    r8_hb.write_text(json.dumps({
        "status": "HALTED_UNCERTAIN" if bad_case == "halted_hb" else "PAUSED",
        "ledger_state": "UNCERTAIN" if bad_case == "halted_hb" else "READY",
    }), encoding="utf-8")
    led_state = "UNCERTAIN" if bad_case == "uncertain_ledger" else ("ACCEPTED" if bad_case == "inflight_ledger" else "COMPLETED_FULL")
    r8_led = _create_r8_ledger(tmp_path / "arc_daemon_v4.sqlite3", state=led_state)
    r7_ctrl = tmp_path / "r7" / "runtime_control.json"
    r7_ctrl.parent.mkdir(parents=True)
    r7_ctrl.write_text(json.dumps({"paused": True}), encoding="utf-8")
    r7_db = _create_r7_db(tmp_path / "wq_v2_ledger.db")

    started: list[str] = []

    def boom_quota(_: str) -> int:
        raise RuntimeError("platform unreachable")

    rc, res = orch.handback_to_route7_cmd(
        ny_day="2026-12-21",
        state_dir=tmp_path / "sw",
        route8_control=r8_ctrl,
        route8_heartbeat=r8_hb,
        route8_ledger=r8_led,
        route7_service="worldquant-alpha-screen.service" if bad_case == "forbidden_unit" else orch.ROUTE7_SERVICE,
        route7_db=r7_db,
        route7_control=r7_ctrl,
        route7_progress=tmp_path / "r7" / "progress.json",
        ctl_fn=lambda a: (started.append(f"ctl:{a}") or True, "ok"),
        systemctl_action_fn=lambda a, u: (started.append(f"{a}:{u}") or True, "ok"),
        quota_fn=boom_quota if bad_case == "quota_fail" else (lambda _: 1000),
    )
    assert rc == 2
    assert started == []
    assert res["status"].startswith(("BLOCKED_", "FORBIDDEN_"))


def test_switch_to_route8_drains_waits_rollover_and_resumes(tmp_path: Path):
    r8_ctrl = tmp_path / "r8" / "daemon_control.json"
    r8_hb = tmp_path / "r8" / "daemon_heartbeat.json"
    r8_ctrl.parent.mkdir(parents=True)
    r8_ctrl.write_text(json.dumps({"paused": True}), encoding="utf-8")
    r8_hb.write_text(json.dumps({"status": "PAUSED", "ledger_state": "READY"}), encoding="utf-8")
    r8_led = _create_r8_ledger(tmp_path / "arc_daemon_v4.sqlite3")
    r7_ctrl = tmp_path / "r7" / "runtime_control.json"
    r7_ctrl.parent.mkdir(parents=True)
    r7_ctrl.write_text(json.dumps({"paused": False}), encoding="utf-8")
    r7_db = _create_r7_db(tmp_path / "wq_v2_ledger.db", in_flight=1, open_plans=1)

    events: list[str] = []
    # 2026-12-21 04:50 UTC = 2026-12-20 23:50 EST -> rolls over to 2026-12-21 after 2 ticks
    times = [
        datetime(2026, 12, 21, 4, 50, tzinfo=timezone.utc),
        datetime(2026, 12, 21, 4, 55, tzinfo=timezone.utc),
        datetime(2026, 12, 21, 5, 1, tzinfo=timezone.utc),
    ]
    t_idx = {"i": 0}
    mono = {"t": 0.0}

    def fake_now() -> datetime:
        return times[min(t_idx["i"], len(times) - 1)]

    def fake_sleep(sec: float) -> None:
        mono["t"] += sec
        t_idx["i"] += 1
        # Simulate R7 finishing in-flight + submission plan on first sleep
        with closing(sqlite3.connect(r7_db)) as conn:
            conn.execute("UPDATE sim_tasks SET status='COMPLETED_FULL'")
            conn.execute("UPDATE job_os_submission_plan SET state='SUBMITTED'")
            conn.commit()

    def fake_ctl(act: str) -> tuple[bool, str]:
        events.append(f"ctl:{act}")
        r7_ctrl.write_text(json.dumps({"paused": act == "pause-all"}), encoding="utf-8")
        return True, "ok"

    rc, res = orch.switch_to_route8_cmd(
        state_dir=tmp_path / "sw",
        route8_control=r8_ctrl,
        route8_heartbeat=r8_hb,
        route8_ledger=r8_led,
        route7_db=r7_db,
        route7_control=r7_ctrl,
        route7_progress=tmp_path / "r7" / "progress.json",
        wait_ny_rollover=True,
        drain_timeout_sec=900,
        rollover_wait_sec=900,
        poll_interval_sec=10,
        ctl_fn=fake_ctl,
        systemctl_action_fn=lambda a, u: (events.append(f"{a}:{u}") or True, "ok"),
        systemctl_inactive_fn=lambda units: (True, []),
        quota_fn=lambda d: 0,
        now_fn=fake_now,
        sleep_fn=fake_sleep,
        clock_fn=lambda: mono["t"],
    )
    assert rc == 0
    assert res["status"] == "SWITCHED_TO_ROUTE8"
    assert res["ny_day"] == "2026-12-21"
    assert events == ["ctl:pause-all", "stop:worldquant-route1-eur.service", "start:worldquant-arc-route8.service"]
    assert json.loads(r8_ctrl.read_text(encoding="utf-8"))["paused"] is False
    audit_lines = (tmp_path / "sw" / orch.AUDIT_FILENAME).read_text(encoding="utf-8").splitlines()
    assert len(audit_lines) == 1


def test_switch_to_route8_aborts_on_drain_timeout_and_active_r7(tmp_path: Path):
    r8_ctrl = tmp_path / "r8" / "daemon_control.json"
    r8_hb = tmp_path / "r8" / "daemon_heartbeat.json"
    r8_ctrl.parent.mkdir(parents=True)
    r8_ctrl.write_text(json.dumps({"paused": True}), encoding="utf-8")
    r8_hb.write_text(json.dumps({"status": "PAUSED", "ledger_state": "READY"}), encoding="utf-8")
    r8_led = _create_r8_ledger(tmp_path / "arc_daemon_v4.sqlite3")
    r7_ctrl = tmp_path / "r7" / "runtime_control.json"
    r7_ctrl.parent.mkdir(parents=True)
    r7_db = _create_r7_db(tmp_path / "wq_v2_ledger.db", open_plans=1)

    mono = {"t": 0.0}
    actions: list[str] = []
    rc1, res1 = orch.switch_to_route8_cmd(
        state_dir=tmp_path / "sw",
        route8_control=r8_ctrl,
        route8_heartbeat=r8_hb,
        route8_ledger=r8_led,
        route7_db=r7_db,
        route7_control=r7_ctrl,
        drain_timeout_sec=30,
        poll_interval_sec=10,
        ctl_fn=lambda a: (actions.append(f"ctl:{a}") or True, "ok"),
        systemctl_action_fn=lambda a, u: (actions.append(f"{a}:{u}") or True, "ok"),
        systemctl_inactive_fn=lambda units: (True, []),
        quota_fn=lambda _: 0,
        sleep_fn=lambda s: mono.__setitem__("t", mono["t"] + s),
        clock_fn=lambda: mono["t"],
    )
    assert rc1 == 3 and res1["status"] == "ABORTED_DRAIN_TIMEOUT"
    assert actions == ["ctl:pause-all"]  # Must NOT stop collector or start Route 8
    assert json.loads(r8_ctrl.read_text(encoding="utf-8"))["paused"] is True

    # If drained but Route 7 unit refuses to become inactive -> abort before touching Route 8
    r7_db_clean = _create_r7_db(tmp_path / "wq_v2_clean.db")
    actions.clear()
    rc2, res2 = orch.switch_to_route8_cmd(
        state_dir=tmp_path / "sw",
        route8_control=r8_ctrl,
        route8_heartbeat=r8_hb,
        route8_ledger=r8_led,
        route7_db=r7_db_clean,
        route7_control=r7_ctrl,
        ctl_fn=lambda a: (actions.append(f"ctl:{a}") or True, "ok"),
        systemctl_action_fn=lambda a, u: (actions.append(f"{a}:{u}") or True, "ok"),
        systemctl_inactive_fn=lambda units: (False, ["worldquant-route1-eur.service"]),
        quota_fn=lambda _: 0,
    )
    assert rc2 == 4 and res2["status"] == "BLOCKED_ROUTE7_STILL_ACTIVE"
    assert "start:worldquant-arc-route8.service" not in actions


def test_systemd_templates_and_orchestrator_guardrails():
    svc = (REPO_ROOT / "scripts" / "ops" / "systemd" / "worldquant-daily-route-switch.service").read_text(encoding="utf-8")
    tmr = (REPO_ROOT / "scripts" / "ops" / "systemd" / "worldquant-daily-route-switch.timer").read_text(encoding="utf-8")
    assert "switch-to-route8" in svc
    assert "OnCalendar=*-*-* 12:50:00 Asia/Shanghai" in tmr
    assert "Persistent=false" in tmr
    assert "Unit=worldquant-daily-route-switch.service" in tmr

    src = ORCH_PATH.read_text(encoding="utf-8")
    assert "verify=False" not in src and "127.0.0.1:7897" not in src
    for node in ast.walk(ast.parse(src, filename=str(ORCH_PATH))):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            assert not any(x in node.value.lower() for x in ("/submit", "/check", "password/config.yaml"))
        if isinstance(node, ast.Call):
            name = getattr(node.func, "id", getattr(node.func, "attr", ""))
            assert name not in {"patch", "submit_alpha", "_post_planned_alpha_once"}


def test_inspect_route7_drain_ignores_stale_historical_submitted_rows(tmp_path: Path):
    db_path = tmp_path / "wq_v2_stale.db"
    with sqlite3.connect(db_path) as conn:
        conn.execute("CREATE TABLE sim_tasks (task_id TEXT PRIMARY KEY, status TEXT, submitted_at_utc TEXT)")
        # 2 ancient orphaned rows (19 days old) + 1 fresh row (5 min old)
        conn.execute("INSERT INTO sim_tasks VALUES ('old_1', 'SUBMITTED', '2026-12-03T06:51:57+00:00')")
        conn.execute("INSERT INTO sim_tasks VALUES ('old_2', 'PENDING_RECONCILE', '2026-12-04T06:51:57+00:00')")
        conn.execute("INSERT INTO sim_tasks VALUES ('fresh_1', 'SUBMITTED', '2026-12-22T04:55:00+00:00')")
        conn.commit()
    now_ref = datetime(2026, 12, 22, 5, 0, 0, tzinfo=timezone.utc)
    r1 = orch.inspect_route7_drain(db_path, now_utc=now_ref, stale_in_flight_sec=7200)
    assert r1["ok"] is False
    assert r1["in_flight"] == 1
    assert r1["stale_in_flight"] == 2

    # Once the fresh row completes, ancient rows do NOT block drain
    with sqlite3.connect(db_path) as conn:
        conn.execute("UPDATE sim_tasks SET status='COMPLETED_FULL' WHERE task_id='fresh_1'")
        conn.commit()
    r2 = orch.inspect_route7_drain(db_path, now_utc=now_ref, stale_in_flight_sec=7200)
    assert r2["ok"] is True
    assert r2["in_flight"] == 0
    assert r2["stale_in_flight"] == 2
