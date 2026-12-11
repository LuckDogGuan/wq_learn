"""Slot-weighted concurrent Multi-Simulation engine (D1-Only, native QUICK/FULL, reconcile-once).

Key invariants:
- Hard asserts settings["delay"] == 1 and visualization == False
- JobOS GLB batches acquire one slot per fixed inner batch size. The standalone runner still charges GLB two.
- Packs 2..10 items per multi-sim batch (auto-rebalances trailing singleton batch)
- Pre-flight ExprValidator (10 hard gates) + Ledger dedup + Blacklist check
- Reconcile-once-never-resend on network/timeout/429/missing-ID -> RESULTS_UNOBSERVED
"""
from __future__ import annotations

import datetime
import json
import re
import threading
import time
import uuid
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, as_completed, wait
from typing import Any, Callable, Optional

from wq_research_v2.expr_validator import ExprValidator
from wq_research_v2.ledger_store import LedgerStore
from wq_research_v2.quota_tracker import QuotaTracker, current_est_platform_date, retry_after_seconds


MAX_THREADS_GLB = 2
JOB_OS_GLB_MAX_THREADS = 3
JOB_OS_GLB_BATCH_SIZE = 6
MAX_THREADS_OTHER_REGION = 4
JOB_OS_COMPLETION_UNCONFIRMED = "JobOS: platform completion unconfirmed"
TERMINAL_SIMULATION_STATUSES = {"COMPLETE", "WARNING", "ERROR", "FAIL"}


def max_threads_for_region(region: Optional[str], *, glb_max_threads: int = MAX_THREADS_GLB) -> int:
    if str(region or "").strip().upper() == "GLB":
        return glb_max_threads
    return MAX_THREADS_OTHER_REGION


class WeightedSlotSemaphore:
    """Thread-safe global + per-region weighted semaphore.

    Enforces:
    - Global capacity and each region's concurrent batch cap
    - Optional tighter per-region caps (`max_per_region` / `region_caps`)
    """

    def __init__(
        self,
        max_slots: int = 8,
        *,
        max_per_region: Optional[int] = None,
        region_caps: Optional[dict[str, int]] = None,
        glb_max_threads: int = MAX_THREADS_GLB,
    ) -> None:
        if max_slots < 2:
            raise ValueError("max_slots must be >= 2 to support GLB 2-slot batches")
        self.max_slots = int(max_slots)
        self.glb_max_threads = glb_max_threads
        self.max_per_region = int(max_per_region) if max_per_region is not None and max_per_region > 0 else self.max_slots
        self.region_caps: dict[str, int] = {
            str(k).upper(): min(max_threads_for_region(str(k), glb_max_threads=glb_max_threads), max(1, int(v)))
            for k, v in (region_caps or {}).items()
            if int(v) > 0
        }
        self._available = int(max_slots)
        self._region_in_flight: dict[str, int] = {}
        self._region_threads_in_flight: dict[str, int] = {}
        self._cond = threading.Condition()

    def set_limits(
        self,
        max_slots: int,
        max_per_region: int | None = None,
        region_caps: dict[str, int] | None = None,
    ) -> None:
        if not 1 <= max_slots <= MAX_THREADS_OTHER_REGION:
            raise ValueError("Runtime slots must be in 1..4")
        with self._cond:
            self._available += max_slots - self.max_slots
            self.max_slots = max_slots
            self.max_per_region = max_slots if max_per_region is None else max(1, min(max_per_region, max_slots))
            if region_caps is not None:
                self.region_caps = {
                    region.upper(): max(1, min(cap, max_threads_for_region(region, glb_max_threads=self.glb_max_threads)))
                    for region, cap in region_caps.items()
                }
            self._cond.notify_all()

    @property
    def available(self) -> int:
        with self._cond:
            return self._available

    def region_in_flight(self, region: str) -> int:
        with self._cond:
            return int(self._region_in_flight.get(str(region).upper(), 0))

    def region_threads_in_flight(self, region: str) -> int:
        with self._cond:
            return int(self._region_threads_in_flight.get(str(region).upper(), 0))

    def _can_acquire_locked(self, weight: int, region: Optional[str]) -> bool:
        if self._available < weight:
            return False
        if region:
            reg = str(region).upper()
            hard_thread_cap = max_threads_for_region(reg, glb_max_threads=self.glb_max_threads)
            cfg_thread_cap = self.region_caps.get(reg, self.max_per_region)
            eff_thread_cap = max(1, min(int(cfg_thread_cap), hard_thread_cap))
            if self._region_threads_in_flight.get(reg, 0) + 1 > eff_thread_cap:
                return False
        return True

    def acquire(self, weight: int = 1, timeout: Optional[float] = None, *, region: Optional[str] = None) -> bool:
        w = int(weight)
        if w < 1:
            raise ValueError(f"Invalid slot weight {w}")
        deadline = (time.monotonic() + timeout) if timeout is not None else None
        reg = str(region).upper() if region else None
        with self._cond:
            while not self._can_acquire_locked(w, reg):
                if deadline is not None:
                    rem = deadline - time.monotonic()
                    if rem <= 0:
                        return False
                    self._cond.wait(timeout=rem)
                else:
                    self._cond.wait()
            self._available -= w
            if reg:
                self._region_in_flight[reg] = self._region_in_flight.get(reg, 0) + w
                self._region_threads_in_flight[reg] = self._region_threads_in_flight.get(reg, 0) + 1
            return True

    def try_acquire(self, weight: int = 1, *, region: Optional[str] = None) -> bool:
        w = int(weight)
        if w < 1:
            raise ValueError(f"Invalid slot weight {w}")
        reg = str(region).upper() if region else None
        with self._cond:
            if not self._can_acquire_locked(w, reg):
                return False
            self._available -= w
            if reg:
                self._region_in_flight[reg] = self._region_in_flight.get(reg, 0) + w
                self._region_threads_in_flight[reg] = self._region_threads_in_flight.get(reg, 0) + 1
            return True

    def release(self, weight: int = 1, *, region: Optional[str] = None) -> None:
        w = int(weight)
        reg = str(region).upper() if region else None
        with self._cond:
            self._available = min(self.max_slots, self._available + w)
            if reg:
                cur = self._region_in_flight.get(reg, 0) - w
                if cur <= 0:
                    self._region_in_flight.pop(reg, None)
                else:
                    self._region_in_flight[reg] = cur
                tcur = self._region_threads_in_flight.get(reg, 0) - 1
                if tcur <= 0:
                    self._region_threads_in_flight.pop(reg, None)
                else:
                    self._region_threads_in_flight[reg] = tcur
            self._cond.notify_all()


def pack_multisim_batches(items: list[dict[str, Any]], batch_size: int = 8) -> list[list[dict[str, Any]]]:
    """Pack items into batches of 2..8 (Gold multi-sim ceiling), rebalancing a trailing 1-item tail when possible."""
    bs = max(2, min(8, int(batch_size)))
    if not items:
        return []
    if len(items) <= bs:
        return [list(items)]
    batches = [items[i : i + bs] for i in range(0, len(items), bs)]
    if len(batches) >= 2 and len(batches[-1]) == 1 and len(batches[-2]) > 2:
        moved = batches[-2].pop()
        batches[-1].insert(0, moved)
    return batches


def build_sim_payload(
    expression: str,
    settings: dict[str, Any],
    *,
    simulation_mode: str = "FULL",
) -> dict[str, Any]:
    """Build native BRAIN REGULAR simulation payload preserving QUICK/FULL and maxPosition."""
    s = dict(settings)
    if s.get("delay") != 1:
        raise ValueError(f"D1-Only violation: delay={s.get('delay')!r}")
    mode = simulation_mode.upper()
    if mode not in ("QUICK", "FULL"):
        raise ValueError(f"Invalid simulationMode: {mode!r}")
    s["instrumentType"] = s.get("instrumentType", "EQUITY")
    s["language"] = s.get("language", "FASTEXPR")
    s["visualization"] = False
    s["simulationMode"] = mode
    return {
        "type": "REGULAR",
        "settings": s,
        "regular": expression.strip(),
    }


def extract_sharpe_2y_from_checks(checks: Optional[list[dict[str, Any]]]) -> Optional[float]:
    """Extract ONLY LOW_2Y_SHARPE from BRAIN IS checks (never conflate IS_LADDER_SHARPE with 2Y Sharpe)."""
    for chk in checks or []:
        if isinstance(chk, dict) and chk.get("name") == "LOW_2Y_SHARPE" and chk.get("value") is not None:
            return float(chk["value"])
    return None


class SimRunner:
    """Concurrent slot-mapped simulation runner backed by SQLite Checkpoint ledger."""

    def __init__(
        self,
        client: Any,
        ledger: LedgerStore,
        quota: QuotaTracker,
        *,
        validator: Optional[ExprValidator] = None,
        blacklist_registry: Any = None,
        max_slots: int = 4,
        max_per_region: Optional[int] = 2,
        region_caps: Optional[dict[str, int]] = None,
        post_stagger_sec: float = 2.0,
        max_post_429_retries: int = 4,
        poll_interval_sec: float = 5.0,
        poll_timeout_sec: float = 720.0,
        stall_timeout_sec: float = 240.0,
        glb_slot_weight: int = 2,
    ) -> None:
        self.client = client
        self.ledger = ledger
        self.quota = quota
        self.validator = validator or ExprValidator()
        self.blacklist = blacklist_registry
        self.max_slots = max(2, min(8, int(max_slots)))
        self.max_per_region = int(max_per_region) if max_per_region is not None and max_per_region > 0 else self.max_slots
        self.glb_slot_weight = glb_slot_weight
        self.region_caps = {str(k).upper(): max(1, int(v)) for k, v in (region_caps or {}).items() if int(v) > 0}
        self.post_stagger_sec = max(0.0, float(post_stagger_sec))
        self.max_post_429_retries = max(0, int(max_post_429_retries))
        self.semaphore = WeightedSlotSemaphore(
            self.max_slots,
            max_per_region=self.max_per_region,
            region_caps=self.region_caps,
            glb_max_threads=JOB_OS_GLB_MAX_THREADS if glb_slot_weight == 1 else MAX_THREADS_GLB,
        )
        self._post_lock = threading.Lock()
        self._last_post_monotonic = 0.0
        self.poll_interval_sec = float(poll_interval_sec)
        self.poll_timeout_sec = float(poll_timeout_sec)
        self.stall_timeout_sec = max(0.0, float(stall_timeout_sec))

    def slot_weight_for_region(self, region: str) -> int:
        return self.glb_slot_weight if str(region).upper() == "GLB" else 1

    def prepare_batch_tasks(
        self,
        spec: dict[str, Any],
        *,
        simulation_mode: str = "FULL",
        field_alpha_counts: Optional[dict[str, int]] = None,
        resume_queued: bool = False,
    ) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
        """Validate, deduplicate, blacklist-filter, and persist QUEUED tasks to SQLite."""
        batch_id = spec.get("batch_id") or f"EXP-{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}"
        region = str(spec["region"]).upper()
        universe = str(spec["universe"]).upper()
        queue_type = str(spec.get("queue_type", "NORMAL")).upper()
        mode = simulation_mode.upper()
        base_settings = dict(spec.get("settings") or {})
        base_settings.setdefault("region", region)
        base_settings.setdefault("universe", universe)
        base_settings.setdefault("delay", 1)
        base_settings["visualization"] = False
        base_settings["simulationMode"] = mode

        if not resume_queued or not self.ledger.has_batch(batch_id):
            self.ledger.create_batch(
                batch_id=batch_id,
                hypothesis_id=spec.get("hypothesis_id"),
                queue_type=queue_type,
                source_side=str(spec.get("source_side", "MIXED_4_4")),
                region=region,
                universe=universe,
                delay=int(base_settings["delay"]),
                simulation_mode=mode,
                slots_required=self.slot_weight_for_region(region),
                status="QUEUED",
            )

        runnable: list[dict[str, Any]] = []
        skipped: list[dict[str, Any]] = []
        est_day = current_est_platform_date()

        for idx, item in enumerate(spec.get("items") or []):
            task_id = f"{batch_id}-{idx:03d}"
            if resume_queued and self.ledger.get_task_status(task_id) not in (None, "QUEUED"):
                continue
            expr = str(item["expression"]).strip()
            item_settings = dict(base_settings)
            item_settings.update(item.get("settings_override") or {})
            item_settings["visualization"] = False
            item_settings["simulationMode"] = mode

            rep = self.validator.validate(
                expr,
                item_settings,
                queue_type=queue_type,
                field_alpha_counts=field_alpha_counts,
                is_ppa=bool(item.get("is_ppa", False)),
            )
            task_row = {
                "task_id": task_id,
                "batch_id": batch_id,
                "payload_fingerprint": rep.payload_fingerprint,
                "canonical_dedup_key": rep.canonical_dedup_key,
                "parent_baseline_alpha_id": item.get("parent_baseline_alpha_id"),
                "parent_quick_task_id": item.get("parent_quick_task_id"),
                "parent_family_id": item.get("parent_family_id") or batch_id,
                "single_changed_axis": item.get("single_changed_axis"),
                "atlas_layer": item.get("atlas_layer"),
                "template_id": item.get("template_id"),
                "source_side": item.get("source_side", "ADMIN_ORIGINAL"),
                "author_id": item.get("author_id"),
                "canonical_post_id": item.get("canonical_post_id"),
                "queue_type": queue_type,
                "region": region,
                "universe": universe,
                "delay": 1,
                "dataset_id": item.get("dataset_id") or spec.get("dataset_id"),
                "primary_field_id": item.get("primary_field_id") or (rep.fields_used[0] if rep.fields_used else None),
                "simulation_mode": mode,
                "expression": expr,
                "settings_json": json.dumps(item_settings, sort_keys=True),
                "status": "QUEUED",
                "est_platform_date": est_day,
            }

            if not rep.valid:
                task_row["status"] = "SYNTAX_ERROR"
                task_row["error_reason"] = "; ".join(rep.errors)
                self.ledger.upsert_sim_task(task_row)
                skipped.append(task_row)
                continue

            if self.ledger.get_task_status(task_id) in ("COMPLETED_FULL", "COMPLETED_QUICK"):
                task_row["status"] = "DEDUP_SKIPPED"
                task_row["error_reason"] = "Task already completed in ledger (preserved immutable)"
                skipped.append(task_row)
                continue

            if self.ledger.has_completed_fingerprint(rep.payload_fingerprint):
                task_row["status"] = "DEDUP_SKIPPED"
                task_row["error_reason"] = "Duplicate payload_fingerprint in ledger"
                self.ledger.upsert_sim_task(task_row)
                skipped.append(task_row)
                continue

            if self.blacklist is not None:
                blocked, bl_rec = self.blacklist.is_blocked(
                    region=region,
                    universe=universe,
                    delay=1,
                    dataset_id=task_row["dataset_id"],
                    field_id=task_row["primary_field_id"],
                    method_id=task_row["template_id"],
                )
                if blocked:
                    task_row["status"] = "BLACKLIST_SKIPPED"
                    task_row["error_reason"] = f"Blocked by {bl_rec['record_id']}: {bl_rec['why_unusable']}"
                    self.ledger.upsert_sim_task(task_row)
                    skipped.append(task_row)
                    continue

            self.ledger.upsert_sim_task(task_row)
            runnable.append(task_row)

        return batch_id, runnable, skipped

    def run_prepared_tasks(
        self,
        batch_id: str,
        tasks: list[dict[str, Any]],
        *,
        batch_size: int = 8,
    ) -> dict[str, Any]:
        """Dispatch packed multi-sim chunks concurrently using weighted slot semaphore."""
        if not tasks:
            return {"batch_id": batch_id, "completed": 0, "unobserved": 0, "errors": 0}
        chunks = pack_multisim_batches(tasks, batch_size=batch_size)
        region = tasks[0]["region"]
        weight = self.slot_weight_for_region(region)
        max_workers = max(1, self.max_slots // weight)

        summary = {"batch_id": batch_id, "completed": 0, "unobserved": 0, "errors": 0}
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futs = [pool.submit(self._run_chunk, batch_id, chunk, weight) for chunk in chunks]
            for fut in as_completed(futs):
                res = fut.result()
                summary["completed"] += res["completed"]
                summary["unobserved"] += res["unobserved"]
                summary["errors"] += res["errors"]

        self.ledger.update_batch_progress(batch_id, "DONE")
        return summary

    def _pace_post_submission(self, should_stop: Callable[[], bool] | None = None) -> bool:
        """Apply the latest backoff at the shared POST submission gate."""
        with self._post_lock:
            self.quota.wait_if_circuit_open(should_stop=should_stop)
            if should_stop is not None and should_stop():
                return False
            now = time.monotonic()
            wait = (self._last_post_monotonic + self.post_stagger_sec) - now
            if wait > 0:
                time.sleep(wait)
            self._last_post_monotonic = time.monotonic()
            return True

    def _run_chunk(
        self,
        batch_id: str,
        chunk: list[dict[str, Any]],
        weight: int,
        *,
        already_acquired: bool = False,
        pre_post_guard: Callable[[str, list[dict[str, Any]]], bool] | None = None,
        should_stop: Callable[[], bool] | None = None,
    ) -> dict[str, int] | None:
        region = str(chunk[0]["region"]).upper() if chunk else ""
        managed = pre_post_guard is not None
        if not already_acquired:
            self.semaphore.acquire(weight=weight, region=region)
        slot_released = False

        def _release_slot_once() -> None:
            nonlocal slot_released
            if not slot_released:
                self.semaphore.release(weight=weight, region=region)
                slot_released = True

        try:
            payloads = [
                build_sim_payload(
                    t["expression"],
                    json.loads(t["settings_json"]),
                    simulation_mode=t["simulation_mode"],
                )
                for t in chunk
            ]
            body: Any = payloads if len(payloads) > 1 else payloads[0]

            resp = None
            for attempt in range(self.max_post_429_retries + 1):
                if not self._pace_post_submission(should_stop):
                    return None
                if pre_post_guard is not None and not pre_post_guard(batch_id, chunk):
                    return None
                if pre_post_guard is not None:
                    self.ledger.update_batch_progress(batch_id, "RUNNING", progress_url="")
                now_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()
                for t in chunk:
                    t["status"] = "SUBMITTED"
                    t["submitted_at_utc"] = now_utc
                    self.ledger.upsert_sim_task(t)

                try:
                    resp = self.client.post("/simulations", json=body, timeout=45)
                except Exception as exc:
                    _release_slot_once()
                    return self._reconcile_once_chunk(
                        chunk, None, f"POST exception: {type(exc).__name__}",
                        platform_completion_unconfirmed=managed,
                    )

                if resp.status_code == 429 and attempt < self.max_post_429_retries:
                    # HTTP 429 on POST /simulations rejects BEFORE creation (zero quota spent, no Location).
                    # Release slot temporarily during cooldown so other regions/finishing polls stay smooth.
                    _release_slot_once()
                    retry_hdr = resp.headers.get("Retry-After") or resp.headers.get("retry-after")
                    try:
                        backoff = float(retry_hdr) if retry_hdr else (15.0 * (attempt + 1))
                    except ValueError:
                        backoff = 15.0 * (attempt + 1)
                    time.sleep(max(3.0, min(backoff, 60.0)))
                    self.semaphore.acquire(weight=weight, region=region)
                    slot_released = False
                    continue
                break

            if resp is None or resp.status_code not in (200, 201):
                code = resp.status_code if resp is not None else "NONE"
                if managed and code == 429:
                    try:
                        response_body = resp.json()
                    except ValueError:
                        response_body = {}
                    detail = response_body.get("detail") if isinstance(response_body, dict) else None
                    if isinstance(detail, str) and re.fullmatch(r"[A-Za-z_ .-]{1,96}", detail):
                        print(f"[JOB-OS] POST /simulations HTTP 429 region={region} detail={detail}", flush=True)
                _release_slot_once()
                rejected = resp is not None and 400 <= resp.status_code < 500 and resp.status_code != 408
                return self._reconcile_once_chunk(
                    chunk, None, f"POST HTTP {code}", platform_completion_unconfirmed=managed and not rejected,
                )

            progress_url = resp.headers.get("Location") or resp.headers.get("location")
            self.ledger.update_batch_progress(batch_id, "RUNNING", progress_url=progress_url)
            if not progress_url:
                _release_slot_once()
                return self._reconcile_once_chunk(
                    chunk, None, "Missing Location header", platform_completion_unconfirmed=managed,
                )

            # Poll simulation until server finishes, then IMMEDIATELY release the simulation slot
            # BEFORE fetching 8x2 child alpha metadata payloads -> maximizes slot utilization!
            poll_res = self._poll_progress_raw(chunk, progress_url)
            if poll_res["kind"] == "DONE":
                _release_slot_once()
                return self._ingest_completed_progress(chunk, poll_res["data"])
            # On stall/timeout, reconcile-once + DELETE zombie BEFORE releasing slot so next POST won't hit 429!
            res = self._reconcile_once_chunk(
                chunk,
                progress_url,
                poll_res["reason"],
                cancel_zombie=not managed and bool(poll_res.get("cancel_zombie", False)),
                platform_completion_unconfirmed=managed,
            )
            _release_slot_once()
            return res
        finally:
            _release_slot_once()

    def _poll_progress_raw(self, chunk: list[dict[str, Any]], progress_url: str) -> dict[str, Any]:
        now = time.monotonic()
        deadline = now + self.poll_timeout_sec
        last_progress: Optional[float] = None
        last_progress_change_ts = now
        while time.monotonic() < deadline:
            try:
                resp = self.client.get(progress_url, timeout=30)
            except Exception as exc:
                return {"kind": "FAIL", "reason": f"Poll exception: {type(exc).__name__}"}

            retry_after = retry_after_seconds(resp.headers.get("Retry-After") or resp.headers.get("retry-after"))
            if resp.status_code == 429:
                waited = self.quota.wait_if_circuit_open(
                    simulation_post=False,
                    should_stop=lambda: time.monotonic() >= deadline,
                )
                remaining = min(deadline - time.monotonic(), max(self.poll_interval_sec, retry_after or 0.0) - waited)
                if remaining > 0:
                    time.sleep(remaining)
                continue
            if resp.status_code >= 500:
                return {"kind": "FAIL", "reason": f"Poll HTTP {resp.status_code}"}

            data = {}
            if (resp.text or "").strip():
                try:
                    data = resp.json()
                except Exception:
                    data = {}

            status = str(data.get("status", "")).upper()

            # Track progress movement to detect BRAIN server-side stuck zombies (e.g. progress=0.15 forever)
            prog = data.get("progress")
            if isinstance(prog, (int, float)):
                prog_f = float(prog)
                if last_progress is None or prog_f != last_progress:
                    last_progress = prog_f
                    last_progress_change_ts = time.monotonic()
                elif self.stall_timeout_sec > 0 and (time.monotonic() - last_progress_change_ts) >= self.stall_timeout_sec:
                    return {
                        "kind": "FAIL",
                        "reason": f"Poll stalled at progress={last_progress:.2f} for {int(self.stall_timeout_sec)}s",
                        "cancel_zombie": True,
                    }

            if retry_after is not None:
                remaining = deadline - time.monotonic()
                if remaining > 0:
                    time.sleep(min(remaining, max(self.poll_interval_sec, retry_after)))
                continue

            if status in TERMINAL_SIMULATION_STATUSES or data.get("alpha") or data.get("children"):
                return {"kind": "DONE", "data": data}
            time.sleep(self.poll_interval_sec)

        return {"kind": "FAIL", "reason": "Poll timeout", "cancel_zombie": True}

    def _poll_progress(self, chunk: list[dict[str, Any]], progress_url: str) -> dict[str, int]:
        poll_res = self._poll_progress_raw(chunk, progress_url)
        if poll_res["kind"] == "DONE":
            return self._ingest_completed_progress(chunk, poll_res["data"])
        return self._reconcile_once_chunk(
            chunk,
            progress_url,
            poll_res["reason"],
            cancel_zombie=bool(poll_res.get("cancel_zombie", False)),
        )

    def _fetch_child_result(self, child_id: str) -> tuple[Optional[str], Optional[str]]:
        """Fetch child simulation result with 429/transient retry; returns (alpha_id, error_msg)."""
        last_err: Optional[str] = None
        for attempt in range(3):
            try:
                cresp = self.client.get(f"/simulations/{child_id}", timeout=30)
                if cresp.status_code == 429:
                    retry_hdr = cresp.headers.get("Retry-After") or cresp.headers.get("retry-after")
                    try:
                        wait = float(retry_hdr) if retry_hdr else (3.0 * (attempt + 1))
                    except ValueError:
                        wait = 3.0 * (attempt + 1)
                    time.sleep(max(1.0, min(wait, 15.0)))
                    last_err = "Child GET HTTP 429"
                    continue
                if cresp.status_code == 200 and (cresp.text or "").strip():
                    cdata = cresp.json()
                    aid = cdata.get("alpha")
                    if aid:
                        return str(aid), None
                    st = str(cdata.get("status", "")).upper()
                    msg = str(cdata.get("message") or "").strip()
                    if st == "ERROR":
                        return None, f"Sim ERROR: {msg[:120]}" if msg else "Sim ERROR"
                    last_err = f"Missing child alpha_id (status={st or 'UNKNOWN'})"
                    if attempt < 2:
                        time.sleep(1.5)
                        continue
                    return None, last_err
                last_err = f"Child GET HTTP {cresp.status_code}"
                if attempt < 2:
                    time.sleep(1.5)
            except Exception as exc:
                last_err = f"Child GET exception: {type(exc).__name__}"
                if attempt < 2:
                    time.sleep(1.5)
        return None, last_err or "Missing child alpha_id"

    def _fetch_child_alpha_id(self, child_id: str) -> Optional[str]:
        aid, _ = self._fetch_child_result(child_id)
        return aid

    def _fetch_alpha_payload(self, aid: str) -> Optional[dict[str, Any]]:
        for attempt in range(3):
            try:
                aresp = self.client.get(f"/alphas/{aid}", timeout=30)
                if aresp.status_code == 429:
                    retry_hdr = aresp.headers.get("Retry-After") or aresp.headers.get("retry-after")
                    try:
                        wait = float(retry_hdr) if retry_hdr else (3.0 * (attempt + 1))
                    except ValueError:
                        wait = 3.0 * (attempt + 1)
                    time.sleep(max(1.0, min(wait, 15.0)))
                    continue
                if aresp.status_code == 200 and (aresp.text or "").strip():
                    return aresp.json()
                if attempt < 2:
                    time.sleep(1.5)
            except Exception:
                if attempt < 2:
                    time.sleep(1.5)
        return None

    def _ingest_completed_progress(self, chunk: list[dict[str, Any]], data: dict[str, Any]) -> dict[str, int]:
        completed = unobserved = errors = 0
        children = data.get("children")
        settled = {"COMPLETED_FULL", "COMPLETED_QUICK", "RESULTS_UNOBSERVED"}
        child_results: list[tuple[Optional[str], Optional[str]]] = []

        if isinstance(children, list) and len(chunk) > 1:
            with ThreadPoolExecutor(max_workers=min(4, max(1, len(children)))) as fetch_pool:
                child_results = [(None, None)] * len(children)
                pending = {fetch_pool.submit(self._fetch_child_result, child): idx
                           for idx, child in enumerate(children[:len(chunk)]) if chunk[idx]["status"] not in settled}
                for future in as_completed(pending):
                    child_results[pending[future]] = future.result()
        else:
            aid_single = data.get("alpha")
            status = str(data.get("status", "")).upper()
            if aid_single:
                err_single = None
            elif status in {"ERROR", "FAIL"}:
                message = str(data.get("message") or "No alpha ID")[:120]
                err_single = f"Sim {status}: {message}"
            else:
                err_single = "Missing child alpha_id"
            child_results.append((str(aid_single) if aid_single else None, err_single))

        alpha_ids = [r[0] for r in child_results]
        child_errs = [r[1] for r in child_results]

        valid_pairs = [(idx, alpha_ids[idx]) for idx in range(len(chunk)) if idx < len(alpha_ids) and alpha_ids[idx]]
        alpha_payloads: dict[int, Optional[dict[str, Any]]] = {}
        if valid_pairs:
            with ThreadPoolExecutor(max_workers=min(4, len(valid_pairs))) as meta_pool:
                futs = {meta_pool.submit(self._fetch_alpha_payload, aid): idx for idx, aid in valid_pairs}
                for fut in as_completed(futs):
                    alpha_payloads[futs[fut]] = fut.result()

        for idx, t in enumerate(chunk):
            if t["status"] in settled:
                continue
            aid = alpha_ids[idx] if idx < len(alpha_ids) else None
            if not aid:
                err_msg = (child_errs[idx] if idx < len(child_errs) and child_errs[idx] else "Missing child alpha_id")
                self.ledger.mark_reconcile_failed_unobserved(t["task_id"], err_msg)
                unobserved += 1
                continue
            adata = alpha_payloads.get(idx)
            if adata is None:
                self.ledger.mark_reconcile_failed_unobserved(t["task_id"], "Alpha fetch error")
                unobserved += 1
                continue

            ism = adata.get("is") or {}
            checks = ism.get("checks") or []
            rn = ism.get("riskNeutralized") or {}
            sh_2y = extract_sharpe_2y_from_checks(checks)
            self.ledger.mark_task_completed(
                t["task_id"],
                simulation_mode=t["simulation_mode"],
                alpha_id=aid,
                sharpe=ism.get("sharpe"),
                fitness=ism.get("fitness"),
                turnover=ism.get("turnover"),
                margin=ism.get("margin"),
                returns=ism.get("returns"),
                sharpe_2y=sh_2y,
                rn_sharpe=rn.get("sharpe"),
                rn_fitness=rn.get("fitness"),
                checks_json=json.dumps(checks, ensure_ascii=False),
            )
            completed += 1

        return {"completed": completed, "unobserved": unobserved, "errors": errors}

    def run_continuous_rolling_batches(
        self,
        prepared_batches: list[dict[str, Any]],
        *,
        batch_size: int = 8,
        region_batch_sizes: Optional[dict[str, int]] = None,
        should_stop: Optional[Any] = None,
        on_batch_complete: Optional[Any] = None,
        pre_post_guard: Callable[[str, list[dict[str, Any]]], bool] | None = None,
    ) -> dict[str, int]:
        """Zero-barrier continuous rolling multi-region pipeline.

        Instead of waiting for all 4 slots in a wave to finish before launching the next wave,
        keeps all `max_slots` (up to `max_per_region` per region) continuously saturated across
        mixed regions (e.g. 2 EUR + 2 USA = 4 concurrent 8-alpha Multi-Sims).
        """
        norm_region_bs = {str(k).upper(): int(v) for k, v in (region_batch_sizes or {}).items()}
        pending_queue: list[tuple[str, str, int, list[dict[str, Any]]]] = []
        for pb in prepared_batches:
            bid = str(pb["batch_id"])
            reg = str(pb["region"]).upper()
            w = self.slot_weight_for_region(reg)
            eff_bs = pb.get("batch_size")
            if eff_bs is None:
                eff_bs = norm_region_bs.get(reg, batch_size)
            for chunk in pack_multisim_batches(pb["tasks"], batch_size=int(eff_bs)):
                pending_queue.append((bid, reg, w, chunk))

        summary = {"batches_done": 0, "completed": 0, "unobserved": 0, "errors": 0}
        if not pending_queue:
            return summary

        active_futs: dict[Any, tuple[str, str, int, float]] = {}
        with ThreadPoolExecutor(max_workers=self.max_slots) as pool:
            while pending_queue or active_futs:
                # 1. Fill every available global + per-region slot without waiting for slow stragglers!
                # Never run two sub-chunks of the same batch_id concurrently so experiment_batches.progress_url stays 1:1.
                if pending_queue:
                    dispatched = True
                    while dispatched and pending_queue and not (should_stop and should_stop()):
                        dispatched = False
                        active_batch_ids = {meta[0] for meta in active_futs.values()}
                        for i, (bid, reg, w, chunk) in enumerate(pending_queue):
                            if bid in active_batch_ids:
                                continue
                            if self.semaphore.try_acquire(weight=w, region=reg):
                                pending_queue.pop(i)
                                kwargs = {"already_acquired": True}
                                if pre_post_guard is not None:
                                    kwargs["pre_post_guard"] = pre_post_guard
                                    kwargs["should_stop"] = should_stop
                                fut = pool.submit(self._run_chunk, bid, chunk, w, **kwargs)
                                active_futs[fut] = (bid, reg, len(chunk), time.monotonic())
                                dispatched = True
                                break

                if not active_futs:
                    if should_stop and should_stop():
                        break
                    # Avoid spin if remaining items exceed capacity (shouldn't happen)
                    time.sleep(0.5)
                    continue

                # 2. Wait only until the FIRST active simulation finishes, then immediately refill!
                done_set, _ = wait(active_futs, timeout=15 if pre_post_guard is not None else None,
                                   return_when=FIRST_COMPLETED)

                for fut in done_set:
                    bid, reg, n_items, t0 = active_futs.pop(fut)
                    elapsed = round(time.monotonic() - t0, 1)
                    try:
                        res = fut.result()
                    except Exception:
                        res = {"completed": 0, "unobserved": n_items, "errors": 1}
                    if res is None:
                        continue
                    self.ledger.update_batch_progress(bid, "DONE")
                    summary["batches_done"] += 1
                    summary["completed"] += res["completed"]
                    summary["unobserved"] += res["unobserved"]
                    summary["errors"] += res["errors"]
                    if on_batch_complete is not None:
                        on_batch_complete(bid, reg, n_items, res, elapsed)

        return summary

    def _reconcile_once_chunk(
        self,
        chunk: list[dict[str, Any]],
        progress_url: Optional[str],
        reason: str,
        *,
        cancel_zombie: bool = False,
        platform_completion_unconfirmed: bool = False,
    ) -> dict[str, int]:
        """Reconcile-once-never-resend protocol: read-only check once, cancel confirmed stuck zombie, else RESULTS_UNOBSERVED."""
        for t in chunk:
            self.ledger.mark_task_pending_reconcile(t["task_id"], reason)

        zombie_canceled = False
        if progress_url:
            self.ledger.reserve_reconcile([t["task_id"] for t in chunk])
            try:
                resp = self.client.get(progress_url, timeout=30)
                if resp.status_code == 200 and (resp.text or "").strip():
                    data = resp.json()
                    if (data.get("alpha") or data.get("children") or (
                        platform_completion_unconfirmed
                        and str(data.get("status", "")).upper() in TERMINAL_SIMULATION_STATUSES
                    )):
                        return self._ingest_completed_progress(chunk, data)
                # Even if GET returned HTTP 200 with empty body + Retry-After, cancel confirmed stalled zombie!
                if cancel_zombie and resp.status_code == 200 and hasattr(self.client, "delete_simulation"):
                    try:
                        dresp = self.client.delete_simulation(progress_url, timeout=20)
                        if dresp.status_code in (200, 204):
                            zombie_canceled = True
                    except Exception:
                        pass
            except Exception:
                pass

        suffix = " [zombie DELETE OK]" if zombie_canceled else ""
        still_unconfirmed = platform_completion_unconfirmed and not zombie_canceled
        prefix = JOB_OS_COMPLETION_UNCONFIRMED if still_unconfirmed else "Unobserved after 1 reconcile"
        for t in chunk:
            self.ledger.mark_reconcile_failed_unobserved(t["task_id"], f"{prefix}: {reason}{suffix}")
        return {"completed": 0, "unobserved": len(chunk), "errors": 0}
