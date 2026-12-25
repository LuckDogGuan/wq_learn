#!/usr/bin/env python3
"""Out-of-process bidirectional safe handoff orchestrator between Route 8 (ARC) and Route 7 (JobOS).

Strictly enforces ADR-0004 & ADR-0005:
- Never modifies Route 7 engine code or database schema; inspects SQLite strictly read-only (`?mode=ro`).
- Never auto-starts Route 7 if Route 8 is UNCERTAIN, HALTED, or has any in-flight batch.
- Never force-kills an active Route 7 collector; drains in-flight sims and POST_STARTED/ACCEPTED plans first.
- On handback to Route 7, resumes runtime_control.json via wq_os_ctl.py resume-all and starts ONLY
  worldquant-route1-eur.service (never worldquant-alpha-screen.service or Q4 review timers).
- Persists idempotent state in route_switch_state.json and append-only audit in route_switch_audit.jsonl.
"""
from __future__ import annotations

import argparse
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import time
from typing import Any, Callable
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

NY_TZ = ZoneInfo("America/New_York")
CST_TZ = ZoneInfo("Asia/Shanghai")

DEFAULT_STATE_DIR = ROOT / "data" / "route_switch"
STATE_FILENAME = "route_switch_state.json"
AUDIT_FILENAME = "route_switch_audit.jsonl"
LOCK_FILENAME = "route_switch.lock.db"

ROUTE8_SERVICE = "worldquant-arc-route8.service"
ROUTE7_SERVICE = "worldquant-route1-eur.service"
FORBIDDEN_HANDBACK_UNITS = frozenset({
    "worldquant-alpha-screen.service",
    "worldquant-q4-ready-review.timer",
    "worldquant-q4-ready-review.service",
})
ROUTE7_CHECK_UNITS = (
    "worldquant-route1-eur.service",
    "worldquant-alpha-screen.service",
    "worldquant-q4-ready-review.timer",
    "worldquant-q4-ready-review.service",
)
ROUTE7_AUX_STOP_UNITS = (
    "worldquant-alpha-screen.service",
    "worldquant-q4-ready-review.timer",
)

DEFAULT_R7_DB = Path("/root/worldquont/data/wq_v2_ledger.db")
DEFAULT_R7_CONTROL = Path("/root/worldquont/data/job_os/runtime_control.json")
DEFAULT_R7_PROGRESS = Path("/root/worldquont/data/job_os/progress.json")
DEFAULT_R7_RELEASE = Path("/root/worldquont/releases/jobos_dynbatch_20261208")
DEFAULT_R8_RUNTIME = Path("/root/worldquont/arc_route8_pilot/arc_route8_live/runtime")
DEFAULT_R8_LEDGER_DIR = Path("/root/worldquont/arc_route8_pilot/arc_route8/runtime")


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ny_day(now: datetime | None = None) -> str:
    return (now or _utc_now()).astimezone(NY_TZ).date().isoformat()


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)
    return path


def _append_audit(audit_path: Path, event: dict[str, Any]) -> None:
    audit_path.parent.mkdir(parents=True, exist_ok=True)
    now = _utc_now()
    rec = {
        "at_utc": now.isoformat(),
        "at_cst": now.astimezone(CST_TZ).isoformat(),
        "ny_day": _ny_day(now),
        **event,
    }
    with audit_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


@contextmanager
def _exclusive_switch_lock(lock_path: Path):
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(lock_path, timeout=0)) as conn:
        try:
            conn.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as exc:
            raise RuntimeError(f"route switch lock is busy: {lock_path}") from exc
        try:
            yield
        finally:
            conn.rollback()


def _read_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def _ro_connect(db_path: Path) -> sqlite3.Connection:
    return sqlite3.connect(Path(db_path).resolve().as_uri() + "?mode=ro", uri=True, timeout=10)


def load_switch_state(state_path: Path) -> dict[str, Any]:
    data = _read_json(state_path)
    if data is None:
        return {
            "active_route": None,
            "phase": "UNKNOWN",
            "last_handback_ny_day": None,
            "last_switch_to_route8_ny_day": None,
            "updated_at_utc": None,
        }
    return data


def save_switch_state(state_path: Path, state: dict[str, Any]) -> dict[str, Any]:
    payload = {**state, "updated_at_utc": _utc_now().isoformat()}
    _atomic_write_json(state_path, payload)
    return payload


def inspect_route8_ledger(ledger_path: Path | None) -> dict[str, Any]:
    """Read-only verification of Route 8 ledger state (must be READY with 0 in-flight)."""
    if ledger_path is None or not Path(ledger_path).is_file():
        return {"ok": False, "reason": "ROUTE8_LEDGER_MISSING", "ledger_state": "MISSING", "open_batches": []}
    with closing(_ro_connect(Path(ledger_path))) as conn:
        conn.row_factory = sqlite3.Row
        has_batches = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='batches'"
        ).fetchone()
        if not has_batches:
            return {"ok": True, "reason": "EMPTY_LEDGER", "ledger_state": "READY", "open_batches": [], "last_batch": None}
        open_rows = [
            {"id": int(r["id"]), "state": str(r["state"]), "size": int(r["size"]), "reconciled": int(r["reconciled"])}
            for r in conn.execute(
                "SELECT id, state, size, reconciled FROM batches WHERE state NOT IN ('COMPLETED_FULL', 'REJECTED') ORDER BY id"
            ).fetchall()
        ]
        last_row = conn.execute(
            "SELECT id, state, size, day, stalled, actual, reserved, reconciled FROM batches ORDER BY id DESC LIMIT 1"
        ).fetchone()
    if open_rows:
        states = {r["state"] for r in open_rows}
        if "UNCERTAIN" in states or "RESULTS_UNOBSERVED" in states:
            return {"ok": False, "reason": "ROUTE8_UNCERTAIN", "ledger_state": "UNCERTAIN", "open_batches": open_rows, "last_batch": dict(last_row) if last_row else None}
        return {"ok": False, "reason": "ROUTE8_INFLIGHT", "ledger_state": open_rows[-1]["state"], "open_batches": open_rows, "last_batch": dict(last_row) if last_row else None}
    if last_row and int(last_row["stalled"] or 0) == 1 and int(last_row["size"] or 0) == 6:
        return {"ok": False, "reason": "ROUTE8_HALTED", "ledger_state": "HALTED", "open_batches": [], "last_batch": dict(last_row)}
    return {"ok": True, "reason": "READY", "ledger_state": "READY", "open_batches": [], "last_batch": dict(last_row) if last_row else None}


def inspect_route8_ready(
    *,
    control_path: Path,
    heartbeat_path: Path,
    ledger_path: Path | None,
    require_paused: bool = True,
) -> dict[str, Any]:
    """Combined read-only readiness check for Route 8 before handback or resume."""
    ctrl = _read_json(control_path)
    if require_paused:
        if ctrl is None or ctrl.get("paused") is not True:
            return {"ok": False, "reason": "ROUTE8_NOT_PAUSED", "control": ctrl}
    hb = _read_json(heartbeat_path) or {}
    hb_status = str(hb.get("status") or "").upper()
    hb_ledger_state = str(hb.get("ledger_state") or "").upper()
    if hb_status.startswith("HALTED_") or (hb_ledger_state and hb_ledger_state != "READY"):
        return {"ok": False, "reason": "ROUTE8_HEARTBEAT_UNCERTAIN", "control": ctrl, "heartbeat_status": hb_status, "heartbeat_ledger_state": hb_ledger_state}
    led = inspect_route8_ledger(ledger_path)
    if not led["ok"]:
        return {"ok": False, "reason": led["reason"], "control": ctrl, "ledger": led}
    return {"ok": True, "reason": "OK", "control": ctrl, "heartbeat_status": hb_status, "ledger": led}


def inspect_route7_drain(
    db_path: Path,
    progress_path: Path | None = None,
    *,
    now_utc: datetime | None = None,
    stale_in_flight_sec: float = 7200.0,
) -> dict[str, Any]:
    """Read-only inspection of Route 7 in-flight simulations and open submission plans.

    Historical orphaned SUBMITTED/PENDING_RECONCILE rows older than ``stale_in_flight_sec``
    (default 2h) are reported separately as ``stale_in_flight`` so dead rows from prior days
    cannot permanently block the daily 13:00 CST switch back to Route 8.
    """
    if not Path(db_path).is_file():
        return {"ok": False, "reason": "ROUTE7_DB_MISSING", "in_flight": None, "open_plans": None}
    ref_now = now_utc or _utc_now()
    cutoff_dt = ref_now - timedelta(seconds=float(stale_in_flight_sec))
    with closing(_ro_connect(Path(db_path))) as conn:
        tables = {
            str(r[0])
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        in_flight = 0
        stale_in_flight = 0
        unobserved = 0
        if "sim_tasks" in tables:
            cols = {str(r[1]) for r in conn.execute("PRAGMA table_info(sim_tasks)").fetchall()}
            if "submitted_at_utc" in cols and stale_in_flight_sec > 0:
                rows = conn.execute(
                    "SELECT submitted_at_utc FROM sim_tasks WHERE status IN ('SUBMITTED', 'PENDING_RECONCILE')"
                ).fetchall()
                for (sub_ts,) in rows:
                    if not sub_ts:
                        in_flight += 1
                        continue
                    try:
                        ts = datetime.fromisoformat(str(sub_ts).replace("Z", "+00:00"))
                        if ts.tzinfo is None:
                            ts = ts.replace(tzinfo=timezone.utc)
                        if ts >= cutoff_dt:
                            in_flight += 1
                        else:
                            stale_in_flight += 1
                    except Exception:
                        in_flight += 1
            else:
                in_flight = int(
                    conn.execute(
                        "SELECT COUNT(*) FROM sim_tasks WHERE status IN ('SUBMITTED', 'PENDING_RECONCILE')"
                    ).fetchone()[0]
                    or 0
                )
            unobserved = int(
                conn.execute(
                    "SELECT COUNT(*) FROM sim_tasks WHERE status = 'RESULTS_UNOBSERVED'"
                ).fetchone()[0]
                or 0
            )
        open_plans = 0
        if "job_os_submission_plan" in tables:
            open_plans = int(
                conn.execute(
                    "SELECT COUNT(*) FROM job_os_submission_plan WHERE state IN ('POST_STARTED', 'ACCEPTED')"
                ).fetchone()[0]
                or 0
            )
    progress = _read_json(progress_path) if progress_path else None
    startup_pending = bool((progress or {}).get("startup_reconciliation_pending"))
    drained = (in_flight == 0) and (open_plans == 0) and (not startup_pending)
    return {
        "ok": drained,
        "reason": "DRAINED" if drained else "DRAINING",
        "in_flight": in_flight,
        "stale_in_flight": stale_in_flight,
        "open_plans": open_plans,
        "unobserved_count": unobserved,
        "startup_reconciliation_pending": startup_pending,
    }


def _default_systemctl_is_active(units: tuple[str, ...]) -> tuple[bool, list[str]]:
    if shutil.which("systemctl") is None:
        return False, ["systemctl_unavailable"]
    try:
        proc = subprocess.run(
            ["systemctl", "is-active", *units],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except Exception:
        return False, ["systemctl_error"]
    lines = [ln.strip().lower() for ln in (proc.stdout or "").splitlines() if ln.strip()]
    if len(lines) < len(units):
        lines.extend(["unknown"] * (len(units) - len(lines)))
    active = [unit for unit, state in zip(units, lines) if state not in ("inactive", "dead", "unknown")]
    return len(active) == 0, active


def _default_systemctl_action(action: str, unit: str) -> tuple[bool, str]:
    if shutil.which("systemctl") is None:
        return False, "systemctl_unavailable"
    try:
        proc = subprocess.run(
            ["systemctl", action, unit],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"
    if proc.returncode == 0:
        return True, "ok"
    return False, (proc.stderr or proc.stdout or f"rc={proc.returncode}").strip()[:200]


def _default_query_platform_activity(ny_day: str) -> int:
    from arc_route8_live.client import ArcBrainClient
    from arc_route8_live.snapshot_builder import query_daily_activity

    client = ArcBrainClient()
    return int(query_daily_activity(client, ny_day))


def _default_wq_os_ctl(
    action: str,
    *,
    ctl_script: Path,
    python_bin: str,
    r7_db: Path,
    r7_control: Path,
    r7_progress: Path,
) -> tuple[bool, str]:
    if not ctl_script.is_file():
        return False, f"wq_os_ctl_missing:{ctl_script}"
    cmd = [
        python_bin,
        str(ctl_script),
        "--db", str(r7_db),
        "--control", str(r7_control),
        "--progress", str(r7_progress),
        action,
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"
    if proc.returncode == 0:
        return True, "ok"
    return False, (proc.stderr or proc.stdout or f"rc={proc.returncode}").strip()[:300]


def _resolve_latest_route8_ledger(explicit: Path | None, ledger_dir: Path) -> Path | None:
    if explicit is not None:
        return Path(explicit)
    if not ledger_dir.is_dir():
        return None
    candidates = sorted(ledger_dir.glob("arc_daemon_v*.sqlite3"), key=lambda p: p.stat().st_mtime, reverse=True)
    return candidates[0] if candidates else None


def _verify_quota(
    ny_day: str,
    *,
    daily_cap: int,
    verify_quota: bool,
    skip_quota_check: bool,
    quota_snapshot: Path | None,
    quota_fn: Callable[[str], int] | None,
) -> tuple[bool, dict[str, Any]]:
    if skip_quota_check:
        return True, {"status": "SKIPPED", "ny_day": ny_day, "activity_count": None, "remaining_est": None}
    if quota_fn is not None:
        try:
            count = int(quota_fn(ny_day))
        except Exception as exc:
            return False, {"status": "ERROR", "ny_day": ny_day, "error": f"{type(exc).__name__}: {exc}"}
        if count < 0:
            return False, {"status": "INVALID", "ny_day": ny_day, "activity_count": count}
        return True, {"status": "VERIFIED", "ny_day": ny_day, "activity_count": count, "remaining_est": max(0, int(daily_cap) - count)}
    if quota_snapshot is not None:
        snap = _read_json(quota_snapshot)
        if not snap or snap.get("ny_day") != ny_day or not isinstance(snap.get("activity_count"), int):
            return False, {"status": "SNAPSHOT_STALE_OR_INVALID", "ny_day": ny_day, "snapshot": str(quota_snapshot)}
        count = int(snap["activity_count"])
        return True, {"status": "VERIFIED_SNAPSHOT", "ny_day": ny_day, "activity_count": count, "remaining_est": max(0, int(daily_cap) - count)}
    if verify_quota:
        try:
            count = _default_query_platform_activity(ny_day)
        except Exception as exc:
            return False, {"status": "ERROR", "ny_day": ny_day, "error": f"{type(exc).__name__}: {exc}"}
        return True, {"status": "VERIFIED", "ny_day": ny_day, "activity_count": count, "remaining_est": max(0, int(daily_cap) - count)}
    return False, {"status": "UNVERIFIED", "ny_day": ny_day}


def handback_to_route7_cmd(
    *,
    ny_day: str | None = None,
    state_dir: Path = DEFAULT_STATE_DIR,
    route8_control: Path = DEFAULT_R8_RUNTIME / "daemon_control.json",
    route8_heartbeat: Path = DEFAULT_R8_RUNTIME / "daemon_heartbeat.json",
    route8_ledger: Path | None = None,
    route8_ledger_dir: Path = DEFAULT_R8_LEDGER_DIR,
    route8_service: str = ROUTE8_SERVICE,
    route7_service: str = ROUTE7_SERVICE,
    route7_ctl: Path = DEFAULT_R7_RELEASE / "scripts" / "ops" / "wq_os_ctl.py",
    route7_db: Path = DEFAULT_R7_DB,
    route7_control: Path = DEFAULT_R7_CONTROL,
    route7_progress: Path = DEFAULT_R7_PROGRESS,
    python_bin: str = sys.executable,
    daily_cap: int = 4800,
    verify_quota: bool = False,
    skip_quota_check: bool = False,
    quota_snapshot: Path | None = None,
    called_from_route8: bool = False,
    stop_route8: bool = False,
    dry_run: bool = False,
    force: bool = False,
    ctl_fn: Callable[[str], tuple[bool, str]] | None = None,
    systemctl_action_fn: Callable[[str, str], tuple[bool, str]] = _default_systemctl_action,
    systemctl_inactive_fn: Callable[[tuple[str, ...]], tuple[bool, list[str]]] = _default_systemctl_is_active,
    quota_fn: Callable[[str], int] | None = None,
) -> tuple[int, dict[str, Any]]:
    """Safely hand back execution from paused, drained Route 8 to Route 7 simulation service ONLY."""
    if route7_service in FORBIDDEN_HANDBACK_UNITS:
        return 2, {"status": "FORBIDDEN_TARGET_UNIT", "route7_service": route7_service}
    target_ny_day = ny_day or _ny_day()
    state_path = Path(state_dir) / STATE_FILENAME
    audit_path = Path(state_dir) / AUDIT_FILENAME
    lock_path = Path(state_dir) / LOCK_FILENAME
    resolved_ledger = _resolve_latest_route8_ledger(route8_ledger, route8_ledger_dir)

    with _exclusive_switch_lock(lock_path):
        state = load_switch_state(state_path)
        if (
            not force
            and state.get("active_route") == 7
            and state.get("last_handback_ny_day") == target_ny_day
            and not dry_run
        ):
            r7_inactive, _ = systemctl_inactive_fn((route7_service,))
            if not r7_inactive:
                payload = {"action": "handback-to-route7", "status": "ALREADY_HANDED_BACK", "ny_day": target_ny_day, "route7_service": route7_service}
                _append_audit(audit_path, payload)
                return 0, payload

        r8_check = inspect_route8_ready(
            control_path=route8_control,
            heartbeat_path=route8_heartbeat,
            ledger_path=resolved_ledger,
            require_paused=True,
        )
        if not r8_check["ok"]:
            payload = {"action": "handback-to-route7", "status": f"BLOCKED_{r8_check['reason']}", "ny_day": target_ny_day, "route8": r8_check}
            _append_audit(audit_path, payload)
            return 2, payload

        q_ok, q_info = _verify_quota(
            target_ny_day,
            daily_cap=daily_cap,
            verify_quota=verify_quota,
            skip_quota_check=skip_quota_check,
            quota_snapshot=quota_snapshot,
            quota_fn=quota_fn,
        )
        if not q_ok:
            payload = {"action": "handback-to-route7", "status": "BLOCKED_QUOTA_UNVERIFIED", "ny_day": target_ny_day, "quota": q_info}
            _append_audit(audit_path, payload)
            return 2, payload

        if stop_route8 and not called_from_route8 and not dry_run:
            ok_stop, stop_msg = systemctl_action_fn("stop", route8_service)
            if not ok_stop:
                payload = {"action": "handback-to-route7", "status": "BLOCKED_ROUTE8_STOP_FAILED", "error": stop_msg}
                _append_audit(audit_path, payload)
                return 2, payload

        if dry_run:
            payload = {
                "action": "handback-to-route7",
                "status": "DRY_RUN_READY",
                "ny_day": target_ny_day,
                "route8": r8_check,
                "quota": q_info,
                "planned_actions": ["wq_os_ctl.py resume-all", f"systemctl start {route7_service}"],
                "not_started_units": sorted(FORBIDDEN_HANDBACK_UNITS),
            }
            _append_audit(audit_path, payload)
            return 0, payload

        run_ctl = ctl_fn or (
            lambda act: _default_wq_os_ctl(
                act, ctl_script=route7_ctl, python_bin=python_bin,
                r7_db=route7_db, r7_control=route7_control, r7_progress=route7_progress,
            )
        )
        ok_res, res_msg = run_ctl("resume-all")
        if not ok_res:
            payload = {"action": "handback-to-route7", "status": "FAILED_RESUME_ALL", "ny_day": target_ny_day, "error": res_msg}
            _append_audit(audit_path, payload)
            return 2, payload

        r7_ctrl_after = _read_json(route7_control)
        if r7_ctrl_after is not None and r7_ctrl_after.get("paused") is True:
            payload = {"action": "handback-to-route7", "status": "FAILED_ROUTE7_STILL_PAUSED", "ny_day": target_ny_day, "route7_control": str(route7_control)}
            _append_audit(audit_path, payload)
            return 2, payload

        ok_start, start_msg = systemctl_action_fn("start", route7_service)
        if not ok_start:
            payload = {"action": "handback-to-route7", "status": "FAILED_START_ROUTE7", "ny_day": target_ny_day, "route7_service": route7_service, "error": start_msg}
            _append_audit(audit_path, payload)
            return 2, payload

        new_state = save_switch_state(state_path, {
            **state,
            "active_route": 7,
            "phase": "ROUTE7_ACTIVE",
            "last_handback_ny_day": target_ny_day,
            "last_started_units": [route7_service],
            "quota_observed": q_info,
        })
        payload = {
            "action": "handback-to-route7",
            "status": "HANDED_BACK_TO_ROUTE7",
            "ny_day": target_ny_day,
            "started_units": [route7_service],
            "not_started_units": sorted(FORBIDDEN_HANDBACK_UNITS),
            "quota": q_info,
            "state": new_state,
        }
        _append_audit(audit_path, payload)
        return 0, payload


def switch_to_route8_cmd(
    *,
    state_dir: Path = DEFAULT_STATE_DIR,
    route8_control: Path = DEFAULT_R8_RUNTIME / "daemon_control.json",
    route8_heartbeat: Path = DEFAULT_R8_RUNTIME / "daemon_heartbeat.json",
    route8_ledger: Path | None = None,
    route8_ledger_dir: Path = DEFAULT_R8_LEDGER_DIR,
    route8_service: str = ROUTE8_SERVICE,
    route7_service: str = ROUTE7_SERVICE,
    route7_check_units: tuple[str, ...] = ROUTE7_CHECK_UNITS,
    route7_ctl: Path = DEFAULT_R7_RELEASE / "scripts" / "ops" / "wq_os_ctl.py",
    route7_db: Path = DEFAULT_R7_DB,
    route7_control: Path = DEFAULT_R7_CONTROL,
    route7_progress: Path = DEFAULT_R7_PROGRESS,
    python_bin: str = sys.executable,
    daily_cap: int = 4800,
    drain_timeout_sec: float = 900.0,
    poll_interval_sec: float = 10.0,
    wait_ny_rollover: bool = False,
    rollover_wait_sec: float = 900.0,
    verify_quota: bool = False,
    skip_quota_check: bool = False,
    quota_snapshot: Path | None = None,
    dry_run: bool = False,
    ctl_fn: Callable[[str], tuple[bool, str]] | None = None,
    systemctl_action_fn: Callable[[str, str], tuple[bool, str]] = _default_systemctl_action,
    systemctl_inactive_fn: Callable[[tuple[str, ...]], tuple[bool, list[str]]] = _default_systemctl_is_active,
    quota_fn: Callable[[str], int] | None = None,
    now_fn: Callable[[], datetime] = _utc_now,
    sleep_fn: Callable[[float], None] = time.sleep,
    clock_fn: Callable[[], float] = time.monotonic,
) -> tuple[int, dict[str, Any]]:
    """Safely pause & drain Route 7, wait for NY rollover, and resume Route 8."""
    state_path = Path(state_dir) / STATE_FILENAME
    audit_path = Path(state_dir) / AUDIT_FILENAME
    lock_path = Path(state_dir) / LOCK_FILENAME
    start_ny_day = _ny_day(now_fn())
    resolved_ledger = _resolve_latest_route8_ledger(route8_ledger, route8_ledger_dir)

    with _exclusive_switch_lock(lock_path):
        state = load_switch_state(state_path)

        if dry_run:
            drain = inspect_route7_drain(route7_db, route7_progress)
            r8_check = inspect_route8_ready(
                control_path=route8_control,
                heartbeat_path=route8_heartbeat,
                ledger_path=resolved_ledger,
                require_paused=False,
            )
            payload = {
                "action": "switch-to-route8",
                "status": "DRY_RUN",
                "start_ny_day": start_ny_day,
                "route7_drain": drain,
                "route8_ready": r8_check,
                "planned_actions": [
                    "wq_os_ctl.py pause-all",
                    "wait route7 in_flight==0 & POST_STARTED/ACCEPTED==0",
                    f"systemctl stop {route7_service}",
                    "verify check_route7_inactive()",
                    "wait NY rollover & verify fresh quota",
                    "write route8 daemon_control.json paused=false",
                    f"systemctl start {route8_service}",
                ],
            }
            _append_audit(audit_path, payload)
            return 0, payload

        run_ctl = ctl_fn or (
            lambda act: _default_wq_os_ctl(
                act, ctl_script=route7_ctl, python_bin=python_bin,
                r7_db=route7_db, r7_control=route7_control, r7_progress=route7_progress,
            )
        )
        ok_pause, pause_msg = run_ctl("pause-all")
        if not ok_pause:
            payload = {"action": "switch-to-route8", "status": "FAILED_PAUSE_ROUTE7", "error": pause_msg}
            _append_audit(audit_path, payload)
            return 2, payload

        # Wait for in-flight simulations and open POST_STARTED/ACCEPTED submission plans to drain
        drain_deadline = clock_fn() + float(drain_timeout_sec)
        drain: dict[str, Any] = {}
        while True:
            drain = inspect_route7_drain(route7_db, route7_progress)
            if drain.get("reason") == "ROUTE7_DB_MISSING":
                payload = {"action": "switch-to-route8", "status": "ABORTED_ROUTE7_DB_MISSING", "route7_drain": drain}
                _append_audit(audit_path, payload)
                return 3, payload
            if drain["ok"]:
                break
            if clock_fn() >= drain_deadline:
                payload = {"action": "switch-to-route8", "status": "ABORTED_DRAIN_TIMEOUT", "route7_drain": drain}
                _append_audit(audit_path, payload)
                return 3, payload
            sleep_fn(min(float(poll_interval_sec), max(0.0, drain_deadline - clock_fn())))

        # Stop Route 7 units cleanly (never force-kill oneshot; wait if active)
        ok_stop_r7, stop_msg = systemctl_action_fn("stop", route7_service)
        if not ok_stop_r7:
            payload = {"action": "switch-to-route8", "status": "FAILED_STOP_ROUTE7", "error": stop_msg}
            _append_audit(audit_path, payload)
            return 4, payload
        for aux in ROUTE7_AUX_STOP_UNITS:
            if aux in route7_check_units:
                aux_inactive, _ = systemctl_inactive_fn((aux,))
                if not aux_inactive:
                    systemctl_action_fn("stop", aux)

        ok_inactive, active_units = systemctl_inactive_fn(route7_check_units)
        if not ok_inactive:
            payload = {"action": "switch-to-route8", "status": "BLOCKED_ROUTE7_STILL_ACTIVE", "active_units": active_units}
            _append_audit(audit_path, payload)
            return 4, payload

        # Wait for NY rollover when invoked ahead of midnight (e.g. 12:50 CST -> 13:00 CST EST)
        target_ny_day = _ny_day(now_fn())
        if wait_ny_rollover and target_ny_day == start_ny_day:
            roll_deadline = clock_fn() + float(rollover_wait_sec)
            while _ny_day(now_fn()) == start_ny_day:
                if clock_fn() >= roll_deadline:
                    payload = {"action": "switch-to-route8", "status": "ABORTED_NY_ROLLOVER_TIMEOUT", "start_ny_day": start_ny_day}
                    _append_audit(audit_path, payload)
                    return 5, payload
                sleep_fn(min(float(poll_interval_sec), max(0.0, roll_deadline - clock_fn())))
            target_ny_day = _ny_day(now_fn())

        q_ok, q_info = _verify_quota(
            target_ny_day,
            daily_cap=daily_cap,
            verify_quota=verify_quota,
            skip_quota_check=skip_quota_check,
            quota_snapshot=quota_snapshot,
            quota_fn=quota_fn,
        )
        if not q_ok:
            payload = {"action": "switch-to-route8", "status": "ABORTED_QUOTA_UNVERIFIED", "ny_day": target_ny_day, "quota": q_info}
            _append_audit(audit_path, payload)
            return 5, payload

        r8_check = inspect_route8_ready(
            control_path=route8_control,
            heartbeat_path=route8_heartbeat,
            ledger_path=resolved_ledger,
            require_paused=False,
        )
        if not r8_check["ok"]:
            payload = {"action": "switch-to-route8", "status": f"BLOCKED_{r8_check['reason']}", "ny_day": target_ny_day, "route8": r8_check}
            _append_audit(audit_path, payload)
            return 6, payload

        _atomic_write_json(route8_control, {
            "paused": False,
            "reason": "daily_switch_to_route8",
            "ny_day": target_ny_day,
            "updated_at_utc": now_fn().isoformat(),
        })
        ok_start_r8, start_r8_msg = systemctl_action_fn("start", route8_service)
        if not ok_start_r8:
            payload = {"action": "switch-to-route8", "status": "FAILED_START_ROUTE8", "ny_day": target_ny_day, "error": start_r8_msg}
            _append_audit(audit_path, payload)
            return 6, payload

        new_state = save_switch_state(state_path, {
            **state,
            "active_route": 8,
            "phase": "ROUTE8_ACTIVE",
            "last_switch_to_route8_ny_day": target_ny_day,
            "quota_observed": q_info,
        })
        payload = {
            "action": "switch-to-route8",
            "status": "SWITCHED_TO_ROUTE8",
            "ny_day": target_ny_day,
            "route7_drain": drain,
            "quota": q_info,
            "state": new_state,
        }
        _append_audit(audit_path, payload)
        return 0, payload


def status_cmd(
    *,
    state_dir: Path = DEFAULT_STATE_DIR,
    route8_control: Path = DEFAULT_R8_RUNTIME / "daemon_control.json",
    route8_heartbeat: Path = DEFAULT_R8_RUNTIME / "daemon_heartbeat.json",
    route8_ledger: Path | None = None,
    route8_ledger_dir: Path = DEFAULT_R8_LEDGER_DIR,
    route7_db: Path = DEFAULT_R7_DB,
    route7_control: Path = DEFAULT_R7_CONTROL,
    route7_progress: Path = DEFAULT_R7_PROGRESS,
) -> dict[str, Any]:
    resolved_ledger = _resolve_latest_route8_ledger(route8_ledger, route8_ledger_dir)
    return {
        "ny_day": _ny_day(),
        "switch_state": load_switch_state(Path(state_dir) / STATE_FILENAME),
        "route8": {
            "control": _read_json(route8_control),
            "heartbeat": _read_json(route8_heartbeat),
            "ledger_path": str(resolved_ledger) if resolved_ledger else None,
            "ledger": inspect_route8_ledger(resolved_ledger),
        },
        "route7": {
            "control": _read_json(route7_control),
            "drain": inspect_route7_drain(route7_db, route7_progress),
        },
    }


def _add_common_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--state-dir", type=Path, default=DEFAULT_STATE_DIR)
    p.add_argument("--route8-runtime", type=Path, default=DEFAULT_R8_RUNTIME)
    p.add_argument("--route8-ledger", type=Path, default=None)
    p.add_argument("--route8-ledger-dir", type=Path, default=DEFAULT_R8_LEDGER_DIR)
    p.add_argument("--route8-control", type=Path, default=None)
    p.add_argument("--route8-heartbeat", type=Path, default=None)
    p.add_argument("--route8-service", default=ROUTE8_SERVICE)
    p.add_argument("--route7-service", default=ROUTE7_SERVICE)
    p.add_argument("--route7-release-dir", type=Path, default=DEFAULT_R7_RELEASE)
    p.add_argument("--route7-ctl", type=Path, default=None)
    p.add_argument("--route7-db", type=Path, default=DEFAULT_R7_DB)
    p.add_argument("--route7-control", type=Path, default=DEFAULT_R7_CONTROL)
    p.add_argument("--route7-progress", type=Path, default=DEFAULT_R7_PROGRESS)
    p.add_argument("--python", dest="python_bin", default=sys.executable)
    p.add_argument("--daily-cap", type=int, default=4800)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest="cmd", required=True)

    hb = sub.add_parser("handback-to-route7", help="Hand back from paused, drained Route 8 to Route 7 sim service only")
    _add_common_args(hb)
    hb.add_argument("--ny-day", default=None)
    hb.add_argument("--verify-quota", action="store_true")
    hb.add_argument("--skip-quota-check", action="store_true")
    hb.add_argument("--quota-snapshot", type=Path, default=None)
    hb.add_argument("--called-from-route8", action="store_true")
    hb.add_argument("--stop-route8", action="store_true")
    hb.add_argument("--dry-run", action="store_true")
    hb.add_argument("--force", action="store_true")

    sw = sub.add_parser("switch-to-route8", help="Pause & drain Route 7, wait NY rollover, and resume Route 8")
    _add_common_args(sw)
    sw.add_argument("--drain-timeout-sec", type=float, default=900.0)
    sw.add_argument("--poll-interval-sec", type=float, default=10.0)
    sw.add_argument("--wait-ny-rollover", action="store_true")
    sw.add_argument("--rollover-wait-sec", type=float, default=900.0)
    sw.add_argument("--verify-quota", action="store_true")
    sw.add_argument("--skip-quota-check", action="store_true")
    sw.add_argument("--quota-snapshot", type=Path, default=None)
    sw.add_argument("--dry-run", action="store_true")

    st = sub.add_parser("status", help="Read-only combined Route 8/7 switch & drain status")
    _add_common_args(st)

    args = parser.parse_args(argv)
    r8_ctrl = args.route8_control or (args.route8_runtime / "daemon_control.json")
    r8_hb = args.route8_heartbeat or (args.route8_runtime / "daemon_heartbeat.json")
    r7_ctl = args.route7_ctl or (args.route7_release_dir / "scripts" / "ops" / "wq_os_ctl.py")

    if args.cmd == "status":
        print(json.dumps(status_cmd(
            state_dir=args.state_dir,
            route8_control=r8_ctrl,
            route8_heartbeat=r8_hb,
            route8_ledger=args.route8_ledger,
            route8_ledger_dir=args.route8_ledger_dir,
            route7_db=args.route7_db,
            route7_control=args.route7_control,
            route7_progress=args.route7_progress,
        ), ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "handback-to-route7":
        rc, payload = handback_to_route7_cmd(
            ny_day=args.ny_day,
            state_dir=args.state_dir,
            route8_control=r8_ctrl,
            route8_heartbeat=r8_hb,
            route8_ledger=args.route8_ledger,
            route8_ledger_dir=args.route8_ledger_dir,
            route8_service=args.route8_service,
            route7_service=args.route7_service,
            route7_ctl=r7_ctl,
            route7_db=args.route7_db,
            route7_control=args.route7_control,
            route7_progress=args.route7_progress,
            python_bin=args.python_bin,
            daily_cap=args.daily_cap,
            verify_quota=args.verify_quota,
            skip_quota_check=args.skip_quota_check,
            quota_snapshot=args.quota_snapshot,
            called_from_route8=args.called_from_route8,
            stop_route8=args.stop_route8,
            dry_run=args.dry_run,
            force=args.force,
        )
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return rc

    if args.cmd == "switch-to-route8":
        rc, payload = switch_to_route8_cmd(
            state_dir=args.state_dir,
            route8_control=r8_ctrl,
            route8_heartbeat=r8_hb,
            route8_ledger=args.route8_ledger,
            route8_ledger_dir=args.route8_ledger_dir,
            route8_service=args.route8_service,
            route7_service=args.route7_service,
            route7_ctl=r7_ctl,
            route7_db=args.route7_db,
            route7_control=args.route7_control,
            route7_progress=args.route7_progress,
            python_bin=args.python_bin,
            daily_cap=args.daily_cap,
            drain_timeout_sec=args.drain_timeout_sec,
            poll_interval_sec=args.poll_interval_sec,
            wait_ny_rollover=args.wait_ny_rollover,
            rollover_wait_sec=args.rollover_wait_sec,
            verify_quota=args.verify_quota,
            skip_quota_check=args.skip_quota_check,
            quota_snapshot=args.quota_snapshot,
            dry_run=args.dry_run,
        )
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return rc

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
