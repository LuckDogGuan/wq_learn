#!/usr/bin/env python3
"""Inspect and control the JobOS queue locally or through SSH."""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import sqlite3
import subprocess
import sys
import time
from collections import Counter
from dataclasses import asdict, replace
from datetime import date, datetime, time as clock_time, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "wq_research_v2" / "src"))

from wq_research_v2.config_loader import DATA_DIR, LEDGER_DB_PATH
from wq_research_v2.job_os_daily_acceptance import (
    BIG4_REGIONS, build_daily_acceptance_report, summarize_region_supply,
)
from wq_research_v2.job_os_manager import PRIORITY_HANDOFF_MODES, JobOSManager
from wq_research_v2.quota_tracker import current_est_platform_date
from wq_research_v2.runtime_control import (
    ALLOWED_BATCH_SIZES, DEFAULT_CONTROL_PATH, FIXED_BATCH_SIZE_BY_REGION, MAX_BATCH_SIZE_BY_REGION,
    PLATFORM_LOCK_FILENAME, RuntimeControl, exclusive_platform_worker, platform_drain_audit,
    platform_drain_blockers, platform_worker_lock,
)
from wq_research_v2.sim_runner import JOB_OS_COMPLETION_UNCONFIRMED, JOB_OS_GLB_MAX_THREADS

DEFAULT_PROGRESS_PATH = DATA_DIR / "job_os" / "progress.json"
REMOTE_ENTRY = ["/root/miniconda3/bin/python", "scripts/ops/wq_os_ctl.py"]


def _pair(value: str) -> tuple[int, int]:
    try:
        low, high = value.split(":")
        return int(low), int(high)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected MIN:MAX integers") from exc


def _cap(value: str) -> tuple[str, int]:
    try:
        region, count = value.split(":")
        return region, int(count)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected REGION:COUNT") from exc


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--ssh", metavar="HOST", help="run the same command on the deployed SSH host")
    parser.add_argument("--db", type=Path, default=LEDGER_DB_PATH)
    parser.add_argument("--control", type=Path, default=DEFAULT_CONTROL_PATH)
    parser.add_argument("--progress", type=Path, default=DEFAULT_PROGRESS_PATH)
    commands = parser.add_subparsers(dest="action", required=True)
    status = commands.add_parser("status")
    status.add_argument("--summary", action="store_true", help="aggregate queue and limit drain blocker details")
    status.add_argument("--require-live", action="store_true", help="reject a stopped Guangzhou service or a stale heartbeat")
    inventory = commands.add_parser("inventory", help="list recorded D1 evidence by region and candidate state")
    inventory.add_argument("--category", choices=("all", "ready", "improve", "pc-review", "tower", "hold"), default="all")
    inventory.add_argument("--region", type=str.upper)
    inventory.add_argument("--universe", type=str.upper)
    inventory.add_argument("--limit", type=int, default=20)
    inventory.add_argument("--days", type=int, default=30, help="age limit for historical candidate suggestions")
    inventory.add_argument("--big4-only", action="store_true",
                           help="restrict inventory output to Big-4 regions (USA, GLB, EUR, ASI)")
    acceptance = commands.add_parser(
        "daily-acceptance",
        help="read-only daily 4,800 backtest and independent delivery acceptance report",
    )
    acceptance.add_argument("--ny-day", help="target New York platform day (YYYY-MM-DD)")
    acceptance.add_argument("--daily-target", type=int, default=4800)
    acceptance.add_argument("--target-alphas", type=int, default=2)
    planned = commands.add_parser("submission-plan", help="Manage explicitly scheduled Alpha submissions")
    operations = planned.add_subparsers(dest="plan_action", required=True)
    schedule = operations.add_parser("schedule")
    schedule.add_argument("cst_day", type=date.fromisoformat)
    schedule.add_argument("--at", type=clock_time.fromisoformat, default=clock_time(20, 0))
    schedule.add_argument("alpha_ids", nargs="+")
    operations.add_parser("status").add_argument("--date", type=date.fromisoformat)
    operations.add_parser("cancel").add_argument("alpha_id")
    commands.add_parser("pause-all")
    commands.add_parser("resume-all")
    final = commands.add_parser("set-final", help="Enable or suspend automatic daily RA finalization")
    final.add_argument("state", choices=("on", "off"))
    rollout = commands.add_parser("set-rollout", help="Select quota, rotation or full production phase")
    rollout.add_argument("phase", choices=("quota", "rotation", "full"))
    comparison = commands.add_parser("set-comparison", help="Enable or suspend the matched refinement cohorts")
    comparison.add_argument("state", choices=("on", "off"))
    mix = commands.add_parser("set-mix", help="Enable or disable multi-region concurrent mixing in JobOS")
    mix.add_argument("state", choices=("on", "off"))
    drained = commands.add_parser("confirm-drained", help="Record external terminal evidence for one paused JobOS batch")
    drained.add_argument("batch_id")
    drained.add_argument("--evidence", required=True)
    pc = commands.add_parser("run-pc", help="run one queued PC job while the platform workers are drained")
    pc.add_argument("job_id")
    pc.add_argument(
        "--confirm-workers-stopped", required=True, action="store_true",
        help="confirm unmanaged simulation, screening, PC and submission workers and timers are stopped on all hosts",
    )

    enqueue = commands.add_parser("enqueue")
    enqueue.add_argument("job_id")
    enqueue.add_argument("--name")
    enqueue.add_argument("--region", required=True)
    enqueue.add_argument("--universe", required=True)
    enqueue.add_argument("--stage-band", choices=("S12", "S34", "EXCLUSIVE_PC"), required=True)
    enqueue.add_argument("--sim-mode", choices=("QUICK", "FULL", "PC"), required=True)
    enqueue.add_argument("--batch-prefix", required=True)
    enqueue.add_argument("--planned-items", type=int, required=True)
    enqueue.add_argument("--spec", action="append", default=[])
    enqueue.add_argument("--alpha-id", action="append", default=[])
    enqueue.add_argument("--priority", type=int, default=100)
    enqueue.add_argument("--handoff", type=str.upper, choices=PRIORITY_HANDOFF_MODES, default="AUTO",
                         help="priority=1 handoff: finish the active job or drain the batches already sent")
    enqueue.add_argument("--confirm-workers-stopped", action="store_true",
                         help="authorize automatic EXCLUSIVE_PC when unmanaged workers are stopped until refresh ends")
    enqueue.add_argument("--parent")
    enqueue.add_argument("--no-auto-derive-s3", action="store_true")

    for action in ("suspend", "freeze", "resume", "unfreeze", "delete", "reprioritize"):
        command = commands.add_parser(action)
        command.add_argument("job_id")
        if action in ("suspend", "freeze"):
            command.add_argument("--reason", default="")
        if action == "reprioritize":
            command.add_argument("--prio", type=int, required=True)
            command.add_argument("--handoff", type=str.upper, choices=PRIORITY_HANDOFF_MODES)

    slots = commands.add_parser("set-slots")
    slots.add_argument("--slots", type=int, required=True)
    slots.add_argument("--cap", type=_cap, action="append", default=[])
    batch = commands.add_parser("set-batch", help="Hot-adjust inner Multi-Sim batch size (4/6/8) globally or per region")
    batch.add_argument("--size", type=int, choices=ALLOWED_BATCH_SIZES, help="Default inner batch size (4, 6, or 8)")
    batch.add_argument("--region", type=_cap, action="append", default=[], help="Per-region override REGION:4|6|8")
    batch.add_argument("--clear-region", action="append", default=[], help="Remove a per-region override")
    budget = commands.add_parser("set-budget")
    budget.add_argument("--s12", type=_pair)
    budget.add_argument("--s34", type=_pair)
    budget.add_argument("--reserve", type=int)
    budget.add_argument("--daily-hard-cap", type=int)
    rotation = commands.add_parser("rotation")
    sub = rotation.add_subparsers(dest="rotation_action", required=True)
    for action in ("status", "set", "pause", "resume", "refresh-pending"):
        operation = sub.add_parser(action)
        operation.add_argument("scope", help="REGION/UNIVERSE")
        if action == "set":
            operation.add_argument("--good", type=int, required=True)
            operation.add_argument("--unverified", type=int, required=True)
        if action in ("pause", "resume"):
            operation.add_argument("kind", choices=("dataset", "field", "template"))
            operation.add_argument("identifier")
        if action == "pause":
            operation.add_argument("--reason", required=True)
        elif action != "status":
            operation.add_argument("--reason", default=action)
    return parser


def _ssh_command(host: str, arguments: list[str], *, require_service: bool = False) -> list[str]:
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.@-]*", host):
        raise ValueError("invalid SSH host")
    forwarded = list(arguments)
    for index, argument in enumerate(forwarded):
        if argument == "--ssh":
            del forwarded[index:index + 2]
            break
        if argument.startswith("--ssh="):
            del forwarded[index]
            break
    if "--require-live" in forwarded:
        forwarded.remove("--require-live")
    command = ('release=$(systemctl show worldquant-route1-eur.service -p WorkingDirectory --value) && '
               'test -n "$release" && cd "$release" && exec ' + shlex.join([*REMOTE_ENTRY, *forwarded]))
    if require_service:
        command = ('systemctl is-active --quiet worldquant-route1-eur.service || '
                   '{ echo "Guangzhou JobOS service is not active" >&2; exit 2; }; ' + command)
    ssh = ["ssh"]
    if require_service or os.environ.get("CONTEXT_GUARD_AUTOPILOT") == "1":
        ssh.extend(["-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8"])
        if config := os.environ.get("WQ_AGY_SSH_CONFIG"):
            ssh.extend(["-F", config])
    return [*ssh, host, command]


def _require_live_progress(status: dict) -> None:
    observed_at = (status.get("progress") or {}).get("observed_at_cst")
    if not observed_at:
        raise ValueError("Guangzhou JobOS has not published a heartbeat")
    age = (datetime.now(timezone.utc) - datetime.fromisoformat(observed_at)).total_seconds()
    # JobOS can wait 15 minutes for a synchronous simulation poll.
    if age > 16 * 60:
        raise ValueError(f"Guangzhou JobOS heartbeat is stale: {observed_at}")


def _set_runtime(control, args) -> dict:
    current = control.load()
    action = args.action
    if action in ("pause-all", "resume-all"):
        updated = replace(current, paused=(action == "pause-all"))
    elif action == "set-final":
        updated = replace(current, daily_final_enabled=args.state == "on")
    elif action == "set-rollout":
        updated = replace(current, rollout_phase={"quota": 1, "rotation": 2, "full": 3}[args.phase])
    elif action == "set-comparison":
        updated = replace(current, comparison_enabled=args.state == "on")
    elif action == "set-mix":
        updated = replace(current, multi_region_mix=args.state == "on")
    elif action == "set-slots":
        if any(region.strip().upper() == "GLB" and cap != JOB_OS_GLB_MAX_THREADS for region, cap in args.cap):
            raise ValueError(f"GLB slots are locked to {JOB_OS_GLB_MAX_THREADS}")
        updated = replace(
            current,
            max_slots=args.slots,
            region_caps={**current.region_caps, **dict(args.cap)},
        )
    elif action == "set-batch":
        if args.size is None and not args.region and not args.clear_region:
            raise ValueError("set-batch requires at least one of --size, --region, or --clear-region")
        reg_batches = dict(current.region_batch_sizes)
        for reg in args.clear_region:
            reg_u = str(reg).strip().upper()
            fixed_sz = FIXED_BATCH_SIZE_BY_REGION.get(reg_u)
            if fixed_sz is not None:
                raise ValueError(f"region {reg_u} batch_size is locked to {fixed_sz} and cannot be cleared")
            reg_batches.pop(reg_u, None)
        for reg, sz in args.region:
            reg_u = str(reg).strip().upper()
            fixed_sz = FIXED_BATCH_SIZE_BY_REGION.get(reg_u)
            if fixed_sz is not None and sz != fixed_sz:
                raise ValueError(f"region {reg_u} batch_size is locked to {fixed_sz} (got {sz})")
            max_sz = MAX_BATCH_SIZE_BY_REGION.get(reg_u)
            if max_sz is not None and sz > max_sz:
                raise ValueError(f"region {reg_u} batch_size={sz} exceeds hard cap {max_sz}")
            reg_batches[reg_u] = sz
        updated = replace(
            current,
            batch_size=current.batch_size if args.size is None else args.size,
            region_batch_sizes=reg_batches,
        )
    else:
        old = current.budget
        lower12, upper12 = args.s12 or (old.stage12_min, old.stage12_max)
        lower34, upper34 = args.s34 or (old.stage34_min, old.stage34_max)
        budget = replace(
            old, stage12_min=lower12, stage12_max=upper12, stage34_min=lower34, stage34_max=upper34,
            daily_reserve=old.daily_reserve if args.reserve is None else args.reserve,
            daily_hard_cap=old.daily_hard_cap if args.daily_hard_cap is None else args.daily_hard_cap,
        )
        updated = replace(current, budget=budget)
    control.save(updated)
    return asdict(updated)


def _run_exclusive_pc(manager: JobOSManager, control: RuntimeControl, args) -> dict:
    from wq_research_v2.pc_batch_harvester import PCHarvesterConfig, run_harvester

    job = manager.get_job(args.job_id)
    if job.stage_band != "EXCLUSIVE_PC" or job.state not in ("PENDING", "RUNNING"):
        raise ValueError("run-pc requires a pending or interrupted EXCLUSIVE_PC job")
    root = control.path.parent
    with exclusive_platform_worker(root / PLATFORM_LOCK_FILENAME, manager.db_path):
        progress = json.loads(args.progress.read_text(encoding="utf-8"))
        runtime = control.load()
        written_at = args.progress.stat().st_mtime
        age = time.time() - written_at
        state = progress.get("state")
        if progress.get("startup_reconciliation_pending"):
            raise ValueError("wait for JobOS to reconcile outstanding simulations before running PC")
        paused = state == "PAUSED" and runtime.paused
        sleeping = (
            state == "SLEEP_UNTIL_NY_ROLLOVER"
            and current_est_platform_date(datetime.fromtimestamp(written_at, timezone.utc)) == current_est_platform_date()
            and runtime.budget.dispatch_allowance("S12", progress.get("usage", {}), set()) == 0
        )
        if not 0 <= age <= 180 or not (paused or sleeping):
            raise ValueError("wait for a fresh PAUSED or quota-sleep JobOS status before running PC")
        output = root / "exclusive_pc" / job.job_id
        cfg = PCHarvesterConfig(
            max_slots=1, check_fallback_interval_sec=0, verify_check_on_pass=False,
            max_count=job.planned_items, auto_patch_on_pass=False,
            data_dir=str(output.resolve()), cache_filename="pc_results.json",
        )
        manager.start_job(job.job_id)
        try:
            summary = run_harvester(cfg, alpha_ids=job.alpha_ids)
            cache_file = output / cfg.cache_filename
            results = json.loads(cache_file.read_text(encoding="utf-8")) if cache_file.is_file() else {}
            unresolved = [alpha_id for alpha_id in job.alpha_ids if results.get(alpha_id, {}).get("pc") is None]
            if not unresolved and manager.get_job(job.job_id).state == "RUNNING":
                manager.complete_job(job.job_id, "all managed PC results observed")
            return {"job_id": job.job_id, "unresolved": unresolved, "summary": summary, "results": str(cache_file)}
        finally:
            if manager.get_job(job.job_id).state == "RUNNING":
                manager.yield_job(job.job_id, "managed PC results incomplete")


def _confirm_drained(manager, control, args) -> dict:
    evidence = args.evidence.strip()
    if not evidence:
        raise ValueError("provide the BRAIN terminal state or support reference")
    with platform_worker_lock(control.path.parent / PLATFORM_LOCK_FILENAME), manager._connection(write=True) as db:
        if not control.load().paused:
            raise ValueError("pause JobOS before recording terminal evidence")
        blockers = platform_drain_blockers(db)
        if any(status != 'RESULTS_UNOBSERVED' for _, status in blockers):
            raise ValueError("wait for dispatched simulations to leave the in-flight queue")
        if (args.batch_id, 'RESULTS_UNOBSERVED') not in blockers:
            raise ValueError("no unconfirmed results for this managed batch")
        rows = db.execute("""
            UPDATE sim_tasks SET error_reason= 'JobOS drain confirmed at ' || ? || ': ' || ? || ' | ' || error_reason
            WHERE batch_id=? AND status='RESULTS_UNOBSERVED'
              AND (error_reason LIKE ? OR error_reason='JobOS restart: platform completion unconfirmed')
        """, (datetime.now(timezone.utc).isoformat(), evidence, args.batch_id,
              JOB_OS_COMPLETION_UNCONFIRMED + '%')).rowcount
    return {"batch_id": args.batch_id, "rows_confirmed": rows}


def _job_command(manager, control, args) -> dict:
    action = args.action
    if action == "status":
        runtime = asdict(control.load())
        jobs = manager.list_jobs()
        progress = json.loads(args.progress.read_text(encoding="utf-8")) if args.progress.is_file() else None
        remaining = manager.remaining_by_job()
        with manager._connection() as db:
            blockers = platform_drain_blockers(db)
            drain_audit = platform_drain_audit(db)
            region_supply = summarize_region_supply(
                db, manager, daily_hard_cap=runtime["budget"]["daily_hard_cap"],
            )
            last_submitted_at_utc = None
            last_completed_at_utc = None
            if db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='sim_tasks'"
            ).fetchone():
                activity_row = db.execute(
                    "SELECT MAX(submitted_at_utc), MAX(completed_at_utc) FROM sim_tasks"
                ).fetchone()
                if activity_row:
                    last_submitted_at_utc, last_completed_at_utc = activity_row[0], activity_row[1]
        observed_at_cst = (progress or {}).get("observed_at_cst")
        heartbeat_age_sec: float | None = None
        heartbeat_stale: bool | None = None
        if observed_at_cst:
            try:
                observed_dt = datetime.fromisoformat(str(observed_at_cst))
                if observed_dt.tzinfo is None:
                    observed_dt = observed_dt.replace(tzinfo=timezone.utc)
                heartbeat_age_sec = round(
                    (datetime.now(timezone.utc) - observed_dt.astimezone(timezone.utc)).total_seconds(), 2
                )
                heartbeat_stale = heartbeat_age_sec > 16 * 60
            except ValueError:
                heartbeat_age_sec = None
                heartbeat_stale = None
        ledger_activity = {
            "last_submitted_at_utc": last_submitted_at_utc,
            "last_completed_at_utc": last_completed_at_utc,
            "heartbeat_observed_at_cst": observed_at_cst,
            "heartbeat_age_sec": heartbeat_age_sec,
            "heartbeat_stale": heartbeat_stale,
        }
        result = {
            "runtime": runtime,
            "remaining_days": sum(remaining.get(job.job_id, 0) for job in jobs if job.stage_band != "EXCLUSIVE_PC")
            / runtime["budget"]["daily_hard_cap"],
            "executable_remaining_days": region_supply["all_executable_days"],
            "big4_executable_remaining_days": region_supply["big4_executable_days"],
            "region_supply": region_supply,
            "drain_audit": drain_audit,
            "ledger_activity": ledger_activity,
            "progress": progress,
            "platform_drain_blockers": blockers,
        }
        if args.summary:
            counts = Counter()
            items = Counter()
            for job in jobs:
                scope = job.state, job.region, job.universe, job.stage_band
                counts[scope] += 1
                items[scope] += remaining.get(job.job_id, 0)
            result["job_groups"] = [
                {"state": state, "region": region, "universe": universe, "stage_band": band,
                 "job_count": count, "remaining_items": items[state, region, universe, band]}
                for (state, region, universe, band), count in sorted(counts.items())
            ]
            result["platform_drain_blocker_count"] = len(blockers)
            result["platform_drain_blockers"] = blockers[:10]
            for batch_list_key in (
                "inflight_batches",
                "unconfirmed_unobserved_batches",
                "drain_confirmed_unobserved_batches",
            ):
                if batch_list_key in drain_audit:
                    drain_audit[batch_list_key] = drain_audit[batch_list_key][:10]
            if progress is not None:
                progress.pop("jobs", None)
                daily_final = progress.get("daily_final")
                if daily_final:
                    for key, count_key in (("platform_drain_blockers", "platform_drain_blocker_count"),
                                           ("batches", "batches_count")):
                        if key in daily_final:
                            daily_final[count_key] = len(daily_final[key])
                            daily_final[key] = daily_final[key][:10]
        else:
            result["jobs"] = [
                {**asdict(job), "remaining_items": 0 if job.state in ("COMPLETED", "DELETED") else remaining.get(job.job_id)}
                for job in jobs
            ]
        return result
    if action == "confirm-drained":
        return _confirm_drained(manager, control, args)
    if action == "run-pc":
        return _run_exclusive_pc(manager, control, args)
    if action == "enqueue":
        job = manager.enqueue_job(
            args.job_id, args.name or args.job_id, args.region, args.universe, args.stage_band, args.sim_mode,
            args.batch_prefix, args.planned_items, args.priority, args.parent, not args.no_auto_derive_s3,
            spec_paths=args.spec, alpha_ids=args.alpha_id, daily_hard_cap=control.load().budget.daily_hard_cap,
            handoff=args.handoff, auto_pc=args.confirm_workers_stopped,
        )
    elif action == "reprioritize":
        job = manager.set_priority(args.job_id, args.prio, handoff=args.handoff)
    elif action in ("suspend", "freeze"):
        handler = manager.suspend_job if action == "suspend" else manager.freeze_job
        job = handler(args.job_id, args.reason)
    else:
        handler = {"resume": manager.resume_job, "unfreeze": manager.unfreeze_job, "delete": manager.delete_job}
        job = handler[action](args.job_id)
    return asdict(job)


def _rotation_command(control, args) -> dict:
    from wq_research_v2.multiday_queue import REGION_UNIVERSES, rotation_status

    region, _, universe = args.scope.upper().partition("/")
    if REGION_UNIVERSES.get(region) != universe:
        raise ValueError("expected a supported REGION/UNIVERSE rotation scope")
    scope = f"{region}/{universe}"
    snapshot = control.load()
    current = snapshot.rotation.for_scope(region, universe)
    action = args.rotation_action
    if action == "status":
        report = {"scope": scope, "rules": asdict(current), **rotation_status(control.path.parent, scope),
                  "recent_dispatch": []}
        if args.db.is_file():
            from contextlib import closing

            with closing(sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)) as db:
                db.row_factory = sqlite3.Row
                if db.execute("SELECT 1 FROM sqlite_master WHERE name='sim_tasks'").fetchone():
                    report["recent_dispatch"] = [dict(row) for row in db.execute("""
                        SELECT dataset_id, primary_field_id, template_id, submitted_at_utc FROM sim_tasks
                        WHERE region=? AND universe=? AND delay=1 AND submitted_at_utc IS NOT NULL AND batch_id LIKE 'ROLL-%'
                        ORDER BY submitted_at_utc DESC, task_id DESC LIMIT 8
                    """, (region, universe))]
        return report
    revision = current.revision + 1
    if action == "set":
        next_rules = replace(current, revision=revision, good=args.good, unverified=args.unverified)
    elif action == "refresh-pending":
        next_rules = replace(current, revision=revision, refresh_revision=revision)
    else:
        paused = dict(current.paused)
        key = f"{args.kind}:{args.identifier}"
        if action == "pause":
            paused[key] = args.reason
        else:
            paused.pop(key, None)
        next_rules = replace(current, revision=revision, paused=paused)
    updated = replace(snapshot.rotation, scopes={**snapshot.rotation.scopes, scope: next_rules})
    control.save(replace(snapshot, rotation=updated))
    with (control.path.parent / "rotation_events.jsonl").open("a", encoding="utf-8") as audit:
        audit.write(json.dumps({"scope": scope, "action": action, "reason": args.reason,
                               "at": datetime.now(timezone.utc).isoformat(), "rules": asdict(next_rules)}) + "\n")
    return {"scope": scope, "rules": asdict(next_rules)}


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    parser = _parser()
    args = parser.parse_args(arguments)
    require_live = args.action == "status" and args.require_live
    if require_live and args.ssh != "guangzhou":
        parser.error("--require-live requires --ssh guangzhou")
    receipt = None
    if os.environ.get("CONTEXT_GUARD_AUTOPILOT") == "1":
        read_only = args.action in ("status", "inventory", "daily-acceptance") or (
            args.action == "rotation" and args.rotation_action == "status"
        ) or (
            args.action == "submission-plan" and args.plan_action == "status"
        )
        if not read_only:
            receipt_file = os.environ.get("WQ_AGY_QUEUE_RECEIPTS")
            if not (args.ssh == "guangzhou" and args.action == "enqueue"
                    and args.stage_band in ("S12", "S34") and receipt_file):
                parser.error("Route 7: use read-only status or enqueue QUICK/FULL via --ssh guangzhou during a work turn")
            receipt = Path(receipt_file)
            if receipt.exists():
                parser.error("Route 7: JobOS already returned a receipt for this run")
    try:
        if args.ssh:
            command = _ssh_command(args.ssh, arguments, require_service=require_live or receipt is not None)
            timeout = 30 if require_live or os.environ.get("CONTEXT_GUARD_AUTOPILOT") == "1" else None
            if receipt is None and not require_live:
                return subprocess.run(command, check=False, timeout=timeout).returncode
            completed = subprocess.run(command, stdout=subprocess.PIPE, encoding="utf-8", check=False, timeout=timeout)
            if completed.returncode == 0 and require_live:
                _require_live_progress(json.loads(completed.stdout))
            if completed.returncode == 0 and receipt is not None:
                job = json.loads(completed.stdout)
                fields = ("job_id", "region", "universe", "stage_band", "state", "batch_prefix", "planned_items")
                record = {key: job[key] for key in fields}
                record["received_at_utc"] = datetime.now(timezone.utc).isoformat()
                with receipt.open("a", encoding="utf-8") as audit:
                    audit.write(json.dumps(record, ensure_ascii=False) + "\n")
            print(completed.stdout, end="")
            return completed.returncode
        control = RuntimeControl(args.control)
        if args.action == "submission-plan":
            from wq_research_v2.job_os_submission_plan import SubmissionPlan

            plan = SubmissionPlan(args.db)
            if args.plan_action == "schedule":
                result = plan.schedule(args.cst_day, args.at, args.alpha_ids)
            elif args.plan_action == "cancel":
                result = plan.cancel(args.alpha_id)
            else:
                result = plan.status(args.date)
        elif args.action == "daily-acceptance":
            result = build_daily_acceptance_report(
                args.db,
                ny_day=args.ny_day,
                daily_target=args.daily_target,
                independent_target=args.target_alphas,
            )
        elif args.action == "inventory":
            from wq_research_v2.job_os_inventory import read_inventory

            fetch_limit = (
                max(args.limit, 100000)
                if (args.big4_only and not args.region and args.limit >= 1)
                else args.limit
            )
            result = read_inventory(args.db, category=args.category, region=args.region, universe=args.universe,
                                    limit=fetch_limit, days=args.days, job_root=control.path.parent)
            if args.big4_only:
                big4_set = set(BIG4_REGIONS)
                filtered_items = [
                    row for row in result.get("items", [])
                    if str(row.get("region") or "").upper() in big4_set
                ]
                scope_counts: dict[tuple[str, str], Counter] = {}
                for row in filtered_items:
                    scope_key = (row["region"], row["universe"])
                    bucket = scope_counts.setdefault(scope_key, Counter())
                    bucket[row["category"]] += 1
                    if (row.get("tower") or {}).get("eligible"):
                        bucket["tower_eligible_at_observation"] += 1
                priority = tuple(result.get("priority_regions") or BIG4_REGIONS)
                result["counts"] = dict(Counter(row["category"] for row in filtered_items))
                result["matched"] = len(filtered_items)
                result["scopes"] = [
                    {"region": r, "universe": u, **counts}
                    for (r, u), counts in sorted(
                        scope_counts.items(),
                        key=lambda entry: (entry[0][0] not in priority, entry[0]),
                    )
                ]
                result["items"] = filtered_items[:args.limit]
                result["big4_only"] = True
        elif args.action in (
            "pause-all", "resume-all", "set-slots", "set-batch", "set-budget",
            "set-final", "set-rollout", "set-comparison", "set-mix",
        ):
            result = _set_runtime(control, args)
        elif args.action == "rotation":
            result = _rotation_command(control, args)
        else:
            result = _job_command(JobOSManager(args.db), control, args)
    except subprocess.TimeoutExpired:
        if args.action == "status":
            parser.exit(2, "JobOS SSH status request timed out.\n")
        parser.exit(2, "JobOS SSH request timed out; check the original job ID before sending anything again.\n")
    except (KeyError, OSError, ValueError, TypeError, sqlite3.IntegrityError) as exc:
        parser.exit(2, f"{exc}\n")
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
