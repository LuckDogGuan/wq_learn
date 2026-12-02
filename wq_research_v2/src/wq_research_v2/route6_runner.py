"""Run explicit Route 6 manifests or watch a dedicated inbox on the shared RA ledger."""
from __future__ import annotations

import argparse
import datetime
import json
import sqlite3
import threading
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from functools import partial
from itertools import chain
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from wq_research_v2.auth_session import BrainAuthSession
from wq_research_v2.blacklist_registry import BlacklistRegistry
from wq_research_v2.daemon_ra_runner import load_normal_spec
from wq_research_v2.expr_validator import ExprValidator, compute_payload_fingerprint
from wq_research_v2.ledger_store import LedgerStore
from wq_research_v2.quota_tracker import NY_TZ, QuotaTracker, current_est_platform_date
from wq_research_v2.route6 import build_route6_plan
from wq_research_v2.sim_runner import SimRunner, max_threads_for_region


REGION = "EUR"
UNIVERSE = "TOP2500"
MAX_BATCHES = 16
NORMAL_DAILY_BUDGET = 4200
QUOTA_RESERVE = 80
INBOX_POLL_SECONDS = 5
INBOX_IDLE_LOG_SECONDS = 60
EARLY_STOP_SAMPLE = 48
EARLY_STOP_SHARPE = 0.80


def load_wave(paths: list[Path]) -> list[dict[str, Any]]:
    if not 1 <= len(paths) <= MAX_BATCHES:
        raise ValueError(f"Choose 1–{MAX_BATCHES} explicit manifests")
    if len({path.stem for path in paths}) != len(paths):
        raise ValueError("A batch ID appears more than once in this wave")

    validator = ExprValidator()
    fingerprints: set[str] = set()
    specs = []
    for path in paths:
        spec = load_normal_spec(path, [REGION], batch_size=8)
        mode = spec["simulation_mode"]
        is_opt_full = mode == "FULL" and path.stem.startswith("S3-R6-OPT-")
        prefix = "S3-R6-" if mode == "FULL" else "RA-R6-PILOT-"
        if spec["universe"] != UNIVERSE or not path.stem.startswith(prefix):
            raise ValueError(f"{path.name}: expected {REGION}/{UNIVERSE} {mode}, batch prefix {prefix}")
        settings = spec["settings"]
        if settings.get("simulationMode") != mode:
            raise ValueError(f"{path.name}: settings.simulationMode must be {mode}")
        if type(settings["delay"]) is not int:
            raise ValueError(f"{path.name}: delay must be the integer 1")

        for item in spec["items"]:
            effective = {**settings, **item.get("settings_override", {})}
            if effective.get("simulationMode") != mode or effective.get("visualization", False) is not False:
                raise ValueError(f"{path.name}: each item must use {mode} with visualization off")
            if type(effective["delay"]) is not int:
                raise ValueError(f"{path.name}: delay must be the integer 1")
            if item.get("dataset_id", spec["dataset_id"]) != spec["dataset_id"]:
                raise ValueError(f"{path.name}: item dataset_id must match the batch")
            if item.get("source_side", "ADMIN_ORIGINAL") not in ("ADMIN_ORIGINAL", "TOP100_2026Q4"):
                raise ValueError(f"{path.name}: invalid item source_side")
            parent_id = item.get("parent_quick_task_id")
            if is_opt_full:
                base_alpha = item.get("parent_baseline_alpha_id")
                changed_axis = item.get("single_changed_axis")
                if not isinstance(base_alpha, str) or not base_alpha.strip():
                    raise ValueError(f"{path.name}: FULL refinement requires parent_baseline_alpha_id")
                if not isinstance(changed_axis, str) or not changed_axis.strip():
                    raise ValueError(f"{path.name}: FULL refinement requires single_changed_axis")
            elif mode == "FULL" and (not isinstance(parent_id, str) or not parent_id.strip()):
                raise ValueError(f"{path.name}: FULL promotion requires parent_quick_task_id")
            if mode == "QUICK" and parent_id is not None:
                raise ValueError(f"{path.name}: QUICK pilots cannot carry a promotion parent")
            effective["visualization"] = False
            report = validator.validate(item["expression"], effective, queue_type="NORMAL")
            if not report.valid:
                raise ValueError(f"{path.name}: {' | '.join(report.errors)}")
            if report.payload_fingerprint in fingerprints:
                raise ValueError(f"{path.name}: duplicate payload in this wave")
            fingerprints.add(report.payload_fingerprint)
        specs.append(spec)
    return specs


def verify_parents(db: sqlite3.Connection, specs: list[dict[str, Any]]) -> None:
    for spec in specs:
        if spec["simulation_mode"] != "FULL":
            continue
        is_opt_full = spec["batch_id"].startswith("S3-R6-OPT-")
        for item in spec["items"]:
            if is_opt_full:
                base_alpha = item["parent_baseline_alpha_id"]
                row = db.execute(
                    """SELECT alpha_id FROM sim_tasks
                       WHERE alpha_id=? AND region=? AND universe=? AND delay=1
                       AND status IN ('COMPLETED_QUICK', 'COMPLETED_FULL') LIMIT 1""",
                    (base_alpha, REGION, UNIVERSE),
                ).fetchone()
                if row is None:
                    raise ValueError(f"{spec['batch_id']}: {base_alpha} is not a completed {REGION}/{UNIVERSE} parent")
                continue
            parent_id = item["parent_quick_task_id"]
            row = db.execute(
                """SELECT canonical_dedup_key, alpha_id, dataset_id FROM sim_tasks
                   WHERE task_id=? AND region=? AND universe=? AND delay=1
                   AND queue_type='NORMAL' AND simulation_mode='QUICK' AND status='COMPLETED_QUICK'""",
                (parent_id, REGION, UNIVERSE),
            ).fetchone()
            effective = {**spec["settings"], **item.get("settings_override", {})}
            _, canonical = compute_payload_fingerprint(item["expression"], effective)
            if row is None or not row[1] or row[0] != canonical or row[2] != spec["dataset_id"]:
                raise ValueError(f"{spec['batch_id']}: {parent_id} is not a matching completed QUICK parent")
            if item.get("parent_baseline_alpha_id", row[1]) != row[1]:
                raise ValueError(f"{spec['batch_id']}: alpha ID disagrees with {parent_id}")


def check_quota(db: sqlite3.Connection, day: str, item_count: int) -> None:
    start = datetime.datetime.fromisoformat(day).replace(tzinfo=NY_TZ)
    end = start + datetime.timedelta(days=1)
    # Completed tasks can be assigned to a later platform day by the ledger.
    bounds = tuple(bound.astimezone(datetime.timezone.utc).isoformat() for bound in (start, end))
    used, = db.execute(
        """SELECT COUNT(*) FROM sim_tasks WHERE queue_type='NORMAL'
           AND submitted_at_utc>=? AND submitted_at_utc<?""",
        bounds,
    ).fetchone()
    if used + item_count > NORMAL_DAILY_BUDGET:
        raise ValueError(f"NORMAL budget exceeded on {day}: {used}+{item_count}>{NORMAL_DAILY_BUDGET}")
    balance = db.execute(
        """SELECT remaining_val FROM ratelimit_events WHERE est_platform_date=? AND endpoint='/simulations'
           AND remaining_val IS NOT NULL ORDER BY id DESC LIMIT 1""",
        (day,),
    ).fetchone()
    if balance is not None and balance[0] - item_count < QUOTA_RESERVE:
        raise ValueError(f"Simulation quota reserve on {day}: {balance[0]} remaining for {item_count} items")


def should_stop_quick_campaign(db: sqlite3.Connection, hypothesis_id: str, dataset_id: str) -> bool:
    completed, hits = db.execute(
        """SELECT COUNT(*), COUNT(CASE WHEN sharpe>=? THEN 1 END)
           FROM (
               SELECT t.sharpe FROM sim_tasks AS t
               JOIN experiment_batches AS b ON b.batch_id=t.batch_id
               WHERE b.hypothesis_id=? AND t.batch_id GLOB 'RA-R6-PILOT-*'
                 AND t.region=? AND t.universe=? AND t.delay=1 AND t.dataset_id=?
                 AND t.status='COMPLETED_QUICK' AND t.sharpe IS NOT NULL
               ORDER BY t.submitted_at_utc, t.task_id LIMIT ?
           )""",
        (EARLY_STOP_SHARPE, hypothesis_id, REGION, UNIVERSE, dataset_id, EARLY_STOP_SAMPLE),
    ).fetchone()
    return completed == EARLY_STOP_SAMPLE and hits == 0


def iter_inbox(
    directory: Path, ledger: LedgerStore, db: sqlite3.Connection, day: str,
) -> Iterator[dict[str, Any]]:
    ignored: set[Path] = set()
    stopped: set[tuple[str, str]] = set()
    next_idle_log = 0.0
    while current_est_platform_date() == day:
        paths = sorted(directory.glob("S3-R6-*.json")) + sorted(directory.glob("RA-R6-PILOT-*.json"))
        for path in paths:
            if path in ignored or ledger.has_batch(path.stem):
                continue
            try:
                wave = load_wave([path])
                verify_parents(db, wave)
            except (OSError, ValueError) as exc:
                ignored.add(path)
                print(json.dumps({"event": "manifest_rejected", "manifest": path.name, "error": str(exc)}), flush=True)
                continue
            spec = wave[0]
            hypothesis = spec.get("hypothesis_id")
            if spec["simulation_mode"] == "QUICK" and isinstance(hypothesis, str) and hypothesis.strip():
                campaign = (hypothesis, spec["dataset_id"])
                if campaign not in stopped and should_stop_quick_campaign(db, *campaign):
                    stopped.add(campaign)
                    print(json.dumps({
                        "event": "quick_campaign_early_stop", "hypothesis_id": hypothesis, "dataset_id": campaign[1],
                        "completed": EARLY_STOP_SAMPLE, "sharpe_threshold": EARLY_STOP_SHARPE, "hits": 0,
                    }), flush=True)
                if campaign in stopped:
                    ignored.add(path)
                    continue
            yield spec
            break
        else:
            if time.monotonic() >= next_idle_log:
                print(json.dumps({"event": "inbox_idle", "platform_day": day}), flush=True)
                next_idle_log = time.monotonic() + INBOX_IDLE_LOG_SECONDS
            time.sleep(INBOX_POLL_SECONDS)
    print(json.dumps({"event": "platform_day_changed", "platform_day": day}), flush=True)


def clamp_slots(slots: int) -> int:
    return max(1, min(int(slots), max_threads_for_region(REGION)))


def promote_ready_quick_to_inbox(db_path: Path, inbox: Path, day: str) -> list[Path]:
    """Immediately materialize verified same-param FULL manifests from today's qualifying QUICK hits."""
    created: list[Path] = []
    tmp_dir = inbox / ".tmp_promote"
    uri = db_path.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True, timeout=15)) as ro_db:
        plan = build_route6_plan(ro_db, day)
        specs = plan.get("specs") or []
        if not specs:
            return created
        tmp_dir.mkdir(parents=True, exist_ok=True)
        for spec in specs:
            target = inbox / f"{spec['batch_id']}.json"
            if target.exists():
                continue
            tmp_path = tmp_dir / f"{spec['batch_id']}.json"
            tmp_path.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
            try:
                wave = load_wave([tmp_path])
                verify_parents(ro_db, wave)
                tmp_path.replace(target)
                created.append(target)
                print(json.dumps({
                    "event": "auto_promoted_full",
                    "batch_id": spec["batch_id"],
                    "dataset_id": spec["dataset_id"],
                    "items": len(spec["items"]),
                }), flush=True)
            except (OSError, ValueError) as exc:
                tmp_path.unlink(missing_ok=True)
                print(json.dumps({
                    "event": "auto_promote_skipped",
                    "batch_id": spec["batch_id"],
                    "error": str(exc),
                }), flush=True)
    return created


def _claim_next_inbox_spec(
    inbox: Path,
    ledger: LedgerStore,
    db: sqlite3.Connection,
    day: str,
    ignored: set[Path],
    stopped: set[tuple[str, str]],
    in_flight_batches: set[str],
    reserved_items: int,
) -> dict[str, Any] | None:
    paths = sorted(inbox.glob("S3-R6-*.json")) + sorted(inbox.glob("RA-R6-PILOT-*.json"))
    for path in paths:
        if path in ignored or path.stem in in_flight_batches or ledger.has_batch(path.stem):
            continue
        try:
            wave = load_wave([path])
            verify_parents(db, wave)
        except (OSError, ValueError) as exc:
            ignored.add(path)
            print(json.dumps({"event": "manifest_rejected", "manifest": path.name, "error": str(exc)}), flush=True)
            continue
        spec = wave[0]
        hypothesis = spec.get("hypothesis_id")
        if spec["simulation_mode"] == "QUICK" and isinstance(hypothesis, str) and hypothesis.strip():
            campaign = (hypothesis, spec["dataset_id"])
            if campaign not in stopped and should_stop_quick_campaign(db, *campaign):
                stopped.add(campaign)
                print(json.dumps({
                    "event": "quick_campaign_early_stop", "hypothesis_id": hypothesis, "dataset_id": campaign[1],
                    "completed": EARLY_STOP_SAMPLE, "sharpe_threshold": EARLY_STOP_SHARPE, "hits": 0,
                }), flush=True)
            if campaign in stopped:
                ignored.add(path)
                continue
        check_quota(db, day, len(spec["items"]) + reserved_items)
        return spec
    return None


def _run_inbox_concurrent(
    inbox: Path,
    ledger: LedgerStore,
    db: sqlite3.Connection,
    day: str,
    runner: SimRunner,
    slots: int,
    auto_promote: bool,
) -> None:
    lock = threading.Lock()
    stop_event = threading.Event()
    ignored: set[Path] = set()
    stopped: set[tuple[str, str]] = set()
    in_flight_batches: set[str] = set()
    reserved = {"items": 0}
    idle_state = {"next_log": 0.0}
    errors: list[BaseException] = []

    def worker(worker_idx: int) -> None:
        while not stop_event.is_set():
            if current_est_platform_date() != day:
                with lock:
                    if not stop_event.is_set():
                        print(json.dumps({"event": "platform_day_changed", "platform_day": day}), flush=True)
                        stop_event.set()
                return
            spec: dict[str, Any] | None = None
            with lock:
                if stop_event.is_set():
                    return
                try:
                    spec = _claim_next_inbox_spec(
                        inbox, ledger, db, day, ignored, stopped, in_flight_batches, reserved["items"],
                    )
                except ValueError as exc:
                    print(json.dumps({"event": "quota_stop", "platform_day": day, "reason": str(exc)}), flush=True)
                    stop_event.set()
                    return
                if spec is not None:
                    in_flight_batches.add(spec["batch_id"])
                    reserved["items"] += len(spec["items"])
                else:
                    now = time.monotonic()
                    if now >= idle_state["next_log"] and not in_flight_batches:
                        print(json.dumps({"event": "inbox_idle", "platform_day": day, "slots": slots}), flush=True)
                        idle_state["next_log"] = now + INBOX_IDLE_LOG_SECONDS
            if spec is None:
                time.sleep(INBOX_POLL_SECONDS)
                continue
            try:
                mode = spec["simulation_mode"]
                batch_id, tasks, skipped = runner.prepare_batch_tasks(spec, simulation_mode=mode)
                summary = runner.run_prepared_tasks(batch_id, tasks)
                if not tasks:
                    ledger.update_batch_progress(batch_id, "DONE")
                with lock:
                    db.execute("PRAGMA wal_checkpoint(PASSIVE)").fetchone()
                    print(json.dumps({**summary, "mode": mode, "skipped": len(skipped), "worker": worker_idx}), flush=True)
                    if auto_promote and mode == "QUICK":
                        promote_ready_quick_to_inbox(ledger.db_path, inbox, day)
            except BaseException as exc:
                with lock:
                    errors.append(exc)
                    stop_event.set()
                return
            finally:
                with lock:
                    in_flight_batches.discard(spec["batch_id"])
                    reserved["items"] = max(0, reserved["items"] - len(spec["items"]))

    with ThreadPoolExecutor(max_workers=slots) as pool:
        futures = [pool.submit(worker, idx) for idx in range(slots)]
        for fut in futures:
            fut.result()
    if errors:
        raise errors[0]


def run_wave(
    specs: list[dict[str, Any]],
    *,
    inbox: Path | None = None,
    slots: int = 1,
    auto_promote: bool = False,
) -> None:
    effective_slots = clamp_slots(slots)
    with closing(LedgerStore()) as ledger, closing(sqlite3.connect(ledger.db_path, timeout=15, check_same_thread=False)) as db:
        day = current_est_platform_date()
        if inbox is not None and auto_promote:
            promote_ready_quick_to_inbox(ledger.db_path, inbox, day)
        if inbox is not None and effective_slots > 1:
            quota = QuotaTracker(ledger)
            with closing(BrainAuthSession(quota_observer=quota.observe_response)) as auth:
                auth.authenticate()
                auth.start_background_monitors()
                # SimRunner may cancel stalled jobs when its client exposes DELETE. Route 6 reconciles read-only.
                client = SimpleNamespace(get=auth.get, post=partial(auth.post, allow_reauth=False))
                runner = SimRunner(
                    client, ledger, quota, blacklist_registry=BlacklistRegistry(ledger),
                    max_slots=effective_slots, max_per_region=effective_slots,
                    region_caps={REGION: effective_slots}, post_stagger_sec=2.0,
                    max_post_429_retries=0, poll_timeout_sec=720, stall_timeout_sec=360,
                )
                _run_inbox_concurrent(inbox, ledger, db, day, runner, effective_slots, auto_promote)
            return
        if inbox is None:
            for spec in specs:
                if ledger.has_batch(spec["batch_id"]):
                    raise ValueError(f"{spec['batch_id']} already exists in the ledger; reconcile before resuming")
            verify_parents(db, specs)
            queued = iter(specs)
        else:
            queued = iter_inbox(inbox, ledger, db, day)
        first = next(queued, None)
        if first is None:
            return
        check_quota(db, day, len(first["items"]))
        quota = QuotaTracker(ledger)
        with closing(BrainAuthSession(quota_observer=quota.observe_response)) as auth:
            auth.authenticate()
            auth.start_background_monitors()
            # SimRunner may cancel stalled jobs when its client exposes DELETE. Route 6 reconciles read-only.
            client = SimpleNamespace(get=auth.get, post=partial(auth.post, allow_reauth=False))
            runner = SimRunner(
                client, ledger, quota, blacklist_registry=BlacklistRegistry(ledger),
                max_slots=1, max_per_region=1, max_post_429_retries=0,
                poll_timeout_sec=720, stall_timeout_sec=360,
            )
            for spec in chain((first,), queued):
                if current_est_platform_date() != day:
                    raise ValueError("Platform day changed; check the ledger before continuing")
                check_quota(db, day, len(spec["items"]))
                mode = spec["simulation_mode"]
                batch_id, tasks, skipped = runner.prepare_batch_tasks(spec, simulation_mode=mode)
                summary = runner.run_prepared_tasks(batch_id, tasks)
                if not tasks:
                    ledger.update_batch_progress(batch_id, "DONE")
                db.execute("PRAGMA wal_checkpoint(PASSIVE)").fetchone()
                print(json.dumps({**summary, "mode": mode, "skipped": len(skipped)}), flush=True)
                if inbox is not None and auto_promote and mode == "QUICK":
                    promote_ready_quick_to_inbox(ledger.db_path, inbox, day)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifests", type=Path, nargs="*")
    parser.add_argument("--inbox", type=Path, help="Watch a dedicated directory of published Route 6 manifests")
    parser.add_argument("--slots", type=int, default=1, help="Concurrent EUR slots (clamped to 1..4 per AGENTS.md)")
    parser.add_argument("--auto-promote", action="store_true", help="Auto-promote qualifying QUICK hits to same-param FULL in inbox")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify-only", action="store_true", help="Verify manifests offline (default)")
    mode.add_argument("--execute", action="store_true", help="Run the wave on BRAIN")
    args = parser.parse_args(argv)
    try:
        if args.inbox is not None:
            if not args.execute or args.manifests:
                parser.error("--inbox requires --execute and no explicit manifests")
            if not args.inbox.is_dir():
                parser.error("--inbox must be an existing directory")
            run_wave([], inbox=args.inbox, slots=args.slots, auto_promote=args.auto_promote)
            return 0
        specs = load_wave(args.manifests)
        if args.execute:
            run_wave(specs, slots=args.slots)
        else:
            print(json.dumps({
                "verified_batches": len(specs),
                "verified_items": sum(len(spec["items"]) for spec in specs),
            }))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
