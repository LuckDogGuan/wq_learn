"""Atomic JSON settings shared by the JobOS daemon and operator CLI."""
from __future__ import annotations

import json
import os
import sqlite3
import tempfile
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass, field
from pathlib import Path

from wq_research_v2.config_loader import DATA_DIR, LEDGER_DB_PATH
from wq_research_v2.job_os_manager import DailyStageBudget
from wq_research_v2.sim_runner import (
    JOB_OS_COMPLETION_UNCONFIRMED, JOB_OS_GLB_BATCH_SIZE, JOB_OS_GLB_MAX_THREADS, max_threads_for_region,
)

DEFAULT_CONTROL_PATH = DATA_DIR / "job_os" / "runtime_control.json"
PLATFORM_LOCK_FILENAME = "platform_worker.lock.db"
DRAIN_CONFIRMED_PREFIX = "JobOS drain confirmed at "
ALLOWED_BATCH_SIZES = (4, 6, 8)
FIXED_BATCH_SIZE_BY_REGION: dict[str, int] = {"GLB": JOB_OS_GLB_BATCH_SIZE}
MAX_BATCH_SIZE_BY_REGION: dict[str, int] = dict(FIXED_BATCH_SIZE_BY_REGION)


class WorkerPoolBusyError(ValueError):
    """A managed simulation or PC worker owns this host's worker lock."""


@dataclass(frozen=True)
class RotationRules:
    good: int = 16
    unverified: int = 16
    revision: int = 0
    refresh_revision: int = 0
    paused: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if any(type(value) is not int or value < 0 for value in
               (self.good, self.unverified, self.revision, self.refresh_revision)) or self.good + self.unverified != 32:
            raise ValueError("rotation requires non-negative integer rules and a 32-item group")
        if self.refresh_revision > self.revision or not isinstance(self.paused, dict) or any(
            not isinstance(key, str) or key.partition(":")[0] not in ("dataset", "field", "template")
            or not key.partition(":")[2] or not isinstance(reason, str) or not reason.strip()
            for key, reason in self.paused.items()
        ):
            raise ValueError("invalid scoped rotation pause or refresh")

    def blocked(self, dataset: str, field: str, template: str) -> bool:
        return any(f"{kind}:{value}" in self.paused for kind, value in
                   (("dataset", dataset), ("field", field), ("template", template)))


@dataclass(frozen=True)
class RotationControl:
    scopes: dict[str, RotationRules] = field(default_factory=dict)

    def for_scope(self, region: str, universe: str) -> RotationRules:
        return self.scopes.get(f"{region}/{universe}", RotationRules())


@contextmanager
def platform_worker_lock(path: Path | str):
    lock_path = Path(path)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(lock_path, timeout=0)) as connection:
        try:
            connection.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as exc:
            if exc.sqlite_errorcode != sqlite3.SQLITE_BUSY:
                raise
            raise WorkerPoolBusyError("the JobOS platform worker lock is occupied") from exc
        yield


def platform_drain_blockers(db: sqlite3.Connection) -> list[tuple[str, str]]:
    if db.execute("SELECT COUNT(*) FROM sqlite_master WHERE name IN ('managed_jobs', 'sim_tasks')").fetchone()[0] != 2:
        return []
    return [tuple(row) for row in db.execute("""
        SELECT DISTINCT t.batch_id, t.status FROM managed_jobs j JOIN sim_tasks t
          ON t.batch_id >= j.batch_prefix
         AND t.batch_id < substr(j.batch_prefix, 1, length(j.batch_prefix) - 1)
                         || char(unicode(substr(j.batch_prefix, -1)) + 1)
        WHERE t.status IN ('SUBMITTED','PENDING_RECONCILE')
           OR (t.status='RESULTS_UNOBSERVED' AND (t.error_reason LIKE ? OR t.error_reason=?))
        ORDER BY t.batch_id, t.status
    """, (JOB_OS_COMPLETION_UNCONFIRMED + '%', 'JobOS restart: platform completion unconfirmed'))]


def platform_drain_audit(db: sqlite3.Connection) -> dict:
    """Read-only batch-level drain audit separating blocking vs confirmed-drained unobserved batches."""
    empty = {
        "can_enter_final": True,
        "inflight_batch_count": 0,
        "unconfirmed_unobserved_batch_count": 0,
        "drain_confirmed_unobserved_batch_count": 0,
        "inflight_batches": [],
        "unconfirmed_unobserved_batches": [],
        "drain_confirmed_unobserved_batches": [],
    }
    if db.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name IN ('managed_jobs', 'sim_tasks')"
    ).fetchone()[0] != 2:
        return empty
    has_batches = (
        db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='experiment_batches'").fetchone()
        is not None
    )
    batch_join = "LEFT JOIN experiment_batches b ON b.batch_id = t.batch_id" if has_batches else ""
    progress_col = "b.progress_url" if has_batches else "NULL"
    rows = db.execute(
        f"""
        SELECT t.batch_id, t.status, t.reconcile_attempts, t.submitted_at_utc, t.error_reason, {progress_col}
        FROM sim_tasks t
        {batch_join}
        WHERE EXISTS (
            SELECT 1 FROM managed_jobs j
            WHERE length(j.batch_prefix) > 0
              AND t.batch_id >= j.batch_prefix
              AND t.batch_id < substr(j.batch_prefix, 1, length(j.batch_prefix) - 1)
                               || char(unicode(substr(j.batch_prefix, -1)) + 1)
        )
          AND (
              t.status IN ('SUBMITTED', 'PENDING_RECONCILE')
              OR (t.status = 'RESULTS_UNOBSERVED' AND (
                  t.error_reason LIKE ?
                  OR t.error_reason = ?
                  OR t.error_reason LIKE ?
              ))
          )
        ORDER BY t.batch_id, t.status
        """,
        (
            JOB_OS_COMPLETION_UNCONFIRMED + "%",
            "JobOS restart: platform completion unconfirmed",
            DRAIN_CONFIRMED_PREFIX + "%",
        ),
    ).fetchall()

    inflight_acc: dict[str, dict] = {}
    unconfirmed_acc: dict[str, dict] = {}
    confirmed_acc: dict[str, dict] = {}

    for row in rows:
        batch_id, status, reconcile_attempts, submitted_at_utc, error_reason, progress_url = (
            row[0], row[1], row[2], row[3], row[4], row[5],
        )
        attempts = int(reconcile_attempts) if reconcile_attempts is not None else 0
        has_url = bool(progress_url and str(progress_url).strip())
        sub_ts = str(submitted_at_utc) if submitted_at_utc else None
        err_text = str(error_reason) if error_reason else None

        if status in ("SUBMITTED", "PENDING_RECONCILE"):
            bucket = inflight_acc.setdefault(
                batch_id,
                {
                    "batch_id": batch_id,
                    "statuses": set(),
                    "task_count": 0,
                    "max_reconcile_attempts": 0,
                    "has_progress_url": False,
                    "last_submitted_at_utc": None,
                },
            )
            bucket["statuses"].add(status)
            bucket["task_count"] += 1
            bucket["max_reconcile_attempts"] = max(bucket["max_reconcile_attempts"], attempts)
            bucket["has_progress_url"] = bucket["has_progress_url"] or has_url
            if sub_ts and (bucket["last_submitted_at_utc"] is None or sub_ts > bucket["last_submitted_at_utc"]):
                bucket["last_submitted_at_utc"] = sub_ts
        elif status == "RESULTS_UNOBSERVED" and err_text is not None:
            if err_text.startswith(DRAIN_CONFIRMED_PREFIX):
                target_acc = confirmed_acc
            elif (
                err_text.startswith(JOB_OS_COMPLETION_UNCONFIRMED)
                or err_text == "JobOS restart: platform completion unconfirmed"
            ):
                target_acc = unconfirmed_acc
            else:
                continue
            bucket = target_acc.setdefault(
                batch_id,
                {
                    "batch_id": batch_id,
                    "task_count": 0,
                    "max_reconcile_attempts": 0,
                    "has_progress_url": False,
                    "last_submitted_at_utc": None,
                    "error_reason": None,
                },
            )
            bucket["task_count"] += 1
            bucket["max_reconcile_attempts"] = max(bucket["max_reconcile_attempts"], attempts)
            bucket["has_progress_url"] = bucket["has_progress_url"] or has_url
            if sub_ts and (bucket["last_submitted_at_utc"] is None or sub_ts > bucket["last_submitted_at_utc"]):
                bucket["last_submitted_at_utc"] = sub_ts
            if bucket["error_reason"] is None:
                bucket["error_reason"] = err_text

    inflight_batches = [
        {
            "batch_id": b["batch_id"],
            "statuses": sorted(b["statuses"]),
            "task_count": b["task_count"],
            "max_reconcile_attempts": b["max_reconcile_attempts"],
            "has_progress_url": b["has_progress_url"],
            "last_submitted_at_utc": b["last_submitted_at_utc"],
            "drain_confirmed": False,
            "strategy_result_recovered": False,
            "blocks_final": True,
        }
        for b in (inflight_acc[k] for k in sorted(inflight_acc))
    ]
    unconfirmed_unobserved_batches = [
        {
            "batch_id": b["batch_id"],
            "task_count": b["task_count"],
            "max_reconcile_attempts": b["max_reconcile_attempts"],
            "has_progress_url": b["has_progress_url"],
            "last_submitted_at_utc": b["last_submitted_at_utc"],
            "error_reason": b["error_reason"],
            "drain_confirmed": False,
            "strategy_result_recovered": False,
            "blocks_final": True,
        }
        for b in (unconfirmed_acc[k] for k in sorted(unconfirmed_acc))
    ]
    drain_confirmed_unobserved_batches = [
        {
            "batch_id": b["batch_id"],
            "task_count": b["task_count"],
            "max_reconcile_attempts": b["max_reconcile_attempts"],
            "has_progress_url": b["has_progress_url"],
            "last_submitted_at_utc": b["last_submitted_at_utc"],
            "error_reason": b["error_reason"],
            "drain_confirmed": True,
            "strategy_result_recovered": False,
            "counted_as_strategy_failure": False,
            "do_not_recheck_or_resend": True,
            "blocks_final": False,
        }
        for b in (confirmed_acc[k] for k in sorted(confirmed_acc))
    ]
    return {
        "can_enter_final": not inflight_batches and not unconfirmed_unobserved_batches,
        "inflight_batch_count": len(inflight_batches),
        "unconfirmed_unobserved_batch_count": len(unconfirmed_unobserved_batches),
        "drain_confirmed_unobserved_batch_count": len(drain_confirmed_unobserved_batches),
        "inflight_batches": inflight_batches,
        "unconfirmed_unobserved_batches": unconfirmed_unobserved_batches,
        "drain_confirmed_unobserved_batches": drain_confirmed_unobserved_batches,
    }


@contextmanager
def exclusive_platform_worker(path: Path | str, ledger_path: Path = LEDGER_DB_PATH):
    with platform_worker_lock(path):
        if not ledger_path.is_file():
            raise WorkerPoolBusyError(f"JobOS ledger is unavailable at {ledger_path}")
        with closing(sqlite3.connect(ledger_path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
            blockers = platform_drain_blockers(db)
        if blockers:
            raise WorkerPoolBusyError(f"platform completion is not confirmed for {blockers[0][0]}")
        yield


@dataclass(frozen=True)
class RuntimeSnapshot:
    paused: bool = False
    max_slots: int = 4
    region_caps: dict[str, int] = field(default_factory=dict)
    budget: DailyStageBudget = field(default_factory=DailyStageBudget)
    rotation: RotationControl = field(default_factory=RotationControl)
    daily_final_enabled: bool = True
    comparison_enabled: bool = False
    rollout_phase: int = 3
    multi_region_mix: bool = False
    batch_size: int = 8
    region_batch_sizes: dict[str, int] = field(default_factory=lambda: dict(FIXED_BATCH_SIZE_BY_REGION))
    pc_skip_hours_cst: tuple[int, int] = (13, 15)

    def __post_init__(self) -> None:
        if (type(self.paused) is not bool or type(self.daily_final_enabled) is not bool
                or type(self.comparison_enabled) is not bool or type(self.multi_region_mix) is not bool
                or type(self.rollout_phase) is not int
                or self.rollout_phase not in (1, 2, 3)
                or type(self.max_slots) is not int or not 1 <= self.max_slots <= 4):
            raise ValueError("runtime pause must be boolean and max_slots must be an integer from 1 to 4")
        if type(self.batch_size) is not int or self.batch_size not in ALLOWED_BATCH_SIZES:
            raise ValueError(f"batch_size must be one of {ALLOWED_BATCH_SIZES}")
        if not isinstance(self.region_caps, dict):
            raise ValueError("region_caps must be an object")
        caps = {}
        for region, cap in self.region_caps.items():
            if not isinstance(region, str) or not region.strip() or type(cap) is not int or cap < 1:
                raise ValueError("region caps require a region and a positive integer")
            region = region.strip().upper()
            if region != "GLB":
                caps[region] = min(cap, max_threads_for_region(region))
        caps["GLB"] = JOB_OS_GLB_MAX_THREADS
        object.__setattr__(self, "region_caps", caps)
        if not isinstance(self.region_batch_sizes, dict):
            raise ValueError("region_batch_sizes must be an object")
        rbs = {}
        for region, size in self.region_batch_sizes.items():
            if not isinstance(region, str) or not region.strip() or type(size) is not int or size not in ALLOWED_BATCH_SIZES:
                raise ValueError(f"region_batch_sizes require a region and size in {ALLOWED_BATCH_SIZES}")
            reg = region.strip().upper()
            cap = MAX_BATCH_SIZE_BY_REGION.get(reg)
            rbs[reg] = min(size, cap) if cap is not None else size
        for reg, fixed in FIXED_BATCH_SIZE_BY_REGION.items():
            rbs[reg] = fixed
        object.__setattr__(self, "region_batch_sizes", rbs)
        raw_skip = self.pc_skip_hours_cst
        if (
            not isinstance(raw_skip, (list, tuple))
            or len(raw_skip) != 2
            or any(type(v) is not int for v in raw_skip)
            or not (0 <= raw_skip[0] <= 23 and 0 <= raw_skip[1] <= 24)
        ):
            raise ValueError("pc_skip_hours_cst must be a 2-int range [start_hour, end_hour] in CST")
        object.__setattr__(self, "pc_skip_hours_cst", (int(raw_skip[0]), int(raw_skip[1])))

    def effective_batch_size(self, region: str) -> int:
        reg = str(region or "").strip().upper()
        fixed = FIXED_BATCH_SIZE_BY_REGION.get(reg)
        if fixed is not None:
            return fixed
        size = self.region_batch_sizes.get(reg, self.batch_size)
        cap = MAX_BATCH_SIZE_BY_REGION.get(reg)
        return min(size, cap) if cap is not None else size


class RuntimeControl:
    def __init__(self, path: Path | str = DEFAULT_CONTROL_PATH) -> None:
        self.path = Path(path)

    def load(self) -> RuntimeSnapshot:
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8-sig"))
        except FileNotFoundError:
            return RuntimeSnapshot()
        if not isinstance(payload, dict):
            raise ValueError("runtime control file must contain an object")
        budget = payload.pop("budget", {})
        if not isinstance(budget, dict):
            raise ValueError("runtime budget must contain an object")
        rotation = payload.pop("rotation", {})
        if not isinstance(rotation, dict) or not isinstance(rotation.get("scopes", {}), dict):
            raise ValueError("runtime rotation must contain a scopes object")
        return RuntimeSnapshot(**payload, budget=DailyStageBudget(**budget),
                               rotation=RotationControl({scope: RotationRules(**rules) for scope, rules in rotation.get("scopes", {}).items()}))

    def save(self, snapshot: RuntimeSnapshot) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=self.path.parent, prefix=self.path.name + ".", delete=False,
        ) as temp:
            staged = Path(temp.name)
            try:
                json.dump(asdict(snapshot), temp, indent=2)
                temp.write("\n")
                temp.flush()
                os.fsync(temp.fileno())
                temp.close()
                staged.replace(self.path)
            finally:
                if not temp.closed:
                    temp.close()
                staged.unlink(missing_ok=True)
