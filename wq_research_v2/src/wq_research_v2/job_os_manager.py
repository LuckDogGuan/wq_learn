"""Durable JobOS queue and daily stage budgets."""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from wq_research_v2.config_loader import LEDGER_DB_PATH
from wq_research_v2.sim_runner import JOB_OS_GLB_BATCH_SIZE

SIM_BANDS = ("S12", "S34")
RUNNABLE = ("PENDING", "RUNNING")
ACTIVE = (*RUNNABLE, "SUSPENDED", "FROZEN")
DEFAULT_REGION_ORDER = ("EUR", "USA", "GBR", "IND", "ASI")
MAX_QUEUE_DAYS = 10
PRIORITY_HANDOFF_MODES = ("AUTO", "NEXT_JOB", "NEXT_BATCH")


class QueueCapacityError(ValueError):
    """The managed simulation queue would exceed ten days."""


def job_os_batch_size(region: str, universe: str) -> int:
    return JOB_OS_GLB_BATCH_SIZE if region.upper() == "GLB" else 8


SCHEMA = """
CREATE TABLE IF NOT EXISTS managed_jobs (
    job_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    region TEXT NOT NULL,
    universe TEXT NOT NULL,
    stage_band TEXT NOT NULL CHECK (stage_band IN ('S12','S34','EXCLUSIVE_PC')),
    sim_mode TEXT NOT NULL CHECK (sim_mode IN ('QUICK','FULL','PC')),
    batch_prefix TEXT NOT NULL UNIQUE,
    planned_items INTEGER NOT NULL CHECK (planned_items > 0),
    priority INTEGER NOT NULL,
    parent_job_id TEXT REFERENCES managed_jobs(job_id),
    auto_derive_s3 INTEGER NOT NULL,
    spec_paths TEXT NOT NULL,
    spec_hashes TEXT NOT NULL,
    alpha_ids TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('PENDING','RUNNING','SUSPENDED','FROZEN','COMPLETED','DELETED')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT,
    handoff TEXT NOT NULL DEFAULT 'AUTO' CHECK (handoff IN ('AUTO','NEXT_JOB','NEXT_BATCH')),
    auto_pc INTEGER NOT NULL DEFAULT 0 CHECK (auto_pc IN (0,1))
);
CREATE TABLE IF NOT EXISTS job_events (
    event_id INTEGER PRIMARY KEY,
    job_id TEXT NOT NULL REFERENCES managed_jobs(job_id),
    event TEXT NOT NULL,
    from_state TEXT,
    to_state TEXT NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_job_events_job ON job_events(job_id, event_id);
"""


@dataclass(frozen=True)
class ManagedJob:
    job_id: str
    name: str
    region: str
    universe: str
    stage_band: str
    sim_mode: str
    batch_prefix: str
    planned_items: int
    priority: int
    parent_job_id: str | None
    auto_derive_s3: bool
    spec_paths: tuple[str, ...]
    spec_hashes: tuple[str, ...]
    alpha_ids: tuple[str, ...]
    state: str
    created_at: str
    updated_at: str
    started_at: str | None
    finished_at: str | None
    handoff: str = "AUTO"
    auto_pc: bool = False

    def resolved_handoff(self, usage: dict) -> str:
        if self.handoff != "AUTO":
            return self.handoff
        used = max(usage.get("total", 0), usage.get("official_activity") or 0)
        return "NEXT_BATCH" if self.auto_pc or used > 3000 else "NEXT_JOB"


@dataclass(frozen=True)
class DailyStageBudget:
    daily_hard_cap: int = 4800
    daily_reserve: int = 200
    stage12_min: int = 2000
    stage12_max: int = 2500
    stage34_min: int = 1500
    stage34_max: int = 2000

    def __post_init__(self) -> None:
        if any(type(value) is not int or value < 0 for value in vars(self).values()):
            raise ValueError("budget requires non-negative integers")
        if not 0 <= self.daily_reserve < self.daily_hard_cap:
            raise ValueError("reserve must be below daily hard cap")
        if not (
            0 <= self.stage12_min <= self.stage12_max <= self.daily_hard_cap
            and 0 <= self.stage34_min <= self.stage34_max <= self.daily_hard_cap
            and self.stage12_min + self.stage34_min <= self.daily_hard_cap
        ):
            raise ValueError("stage targets must fit inside the daily hard cap")

    def dispatch_allowance(
        self, stage_band: str, usage: dict, runnable_bands: set[str] | frozenset[str],
    ) -> int:
        if stage_band not in SIM_BANDS:
            return 0
        s12, s34 = usage.get("stage12", 0), usage.get("stage34", 0)
        reconciled = usage.get("dispatch_remaining")
        remaining = self.daily_hard_cap - max(s12 + s34, usage.get("total", 0))
        if reconciled is not None:
            remaining = max(remaining, reconciled)
        api_remaining = usage.get("api_remaining")
        if stage_band == "S12" and "S34" in runnable_bands:
            remaining -= max(0, self.stage34_min - s34)
            if s34 < self.stage34_max:
                remaining = min(remaining, self.stage12_max - s12)
        elif stage_band == "S34" and "S12" in runnable_bands:
            remaining -= max(0, self.stage12_min - s12)
            if s12 < self.stage12_max:
                remaining = min(remaining, self.stage34_max - s34)
        if reconciled is not None:
            remaining = min(remaining, reconciled)
        elif api_remaining is not None:
            remaining = min(remaining, api_remaining - self.daily_reserve)
        return max(0, remaining)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _job(row: sqlite3.Row) -> ManagedJob:
    fields = dict(row)
    for name in ("spec_paths", "spec_hashes", "alpha_ids"):
        fields[name] = tuple(json.loads(fields[name]))
    fields["auto_derive_s3"] = bool(fields["auto_derive_s3"])
    fields["auto_pc"] = bool(fields.get("auto_pc", False))
    return ManagedJob(**fields)


def literal_sql_prefix(prefix: str) -> str:
    """Return a LIKE pattern to bind with ESCAPE '\'."""
    return prefix.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def read_job_spec(job: ManagedJob, path: Path | str) -> dict:
    resolved = Path(path).resolve()
    name = str(resolved)
    if name not in job.spec_paths:
        raise ValueError(f"{resolved.name} is not registered for {job.job_id}")
    content = resolved.read_bytes()
    if hashlib.sha256(content).hexdigest() != job.spec_hashes[job.spec_paths.index(name)]:
        raise ValueError(f"registered job spec changed: {resolved.name}")
    return json.loads(content)


def _bind_specs(spec_paths, batch_prefix: str, region: str, universe: str, mode: str):
    paths, hashes, batch_ids = [], [], set()
    item_count = 0
    for path in spec_paths:
        resolved = Path(path).resolve()
        if resolved.suffix != ".json" or not resolved.stem.startswith(batch_prefix) or resolved.stem in batch_ids:
            raise ValueError(f"job spec does not match job binding: {resolved.name}")
        content = resolved.read_bytes()
        spec = json.loads(content)
        expected = {"batch_id": resolved.stem, "region": region, "universe": universe, "simulation_mode": mode}
        if (
            not isinstance(spec, dict)
            or any(spec.get(key) != value for key, value in expected.items())
            or not isinstance(spec.get("items"), list) or not spec["items"]
        ):
            raise ValueError(f"job spec does not match job binding: {resolved.name}")
        paths.append(str(resolved))
        hashes.append(hashlib.sha256(content).hexdigest())
        batch_ids.add(resolved.stem)
        item_count += len(spec["items"])
    return tuple(paths), tuple(hashes), item_count


def job_schedule_key(jobs: list[ManagedJob], region_order: tuple[str, ...]):
    """Build a sort key matching JobOS dispatch order: priority=1, then rolling cycle, then region."""
    rolling_cycles = {}
    for job in jobs:
        match = re.match(r"ROLL-([0-9]+)-", job.job_id)
        if match:
            rolling_cycles[job.job_id] = int(match[1])
    oldest = min(rolling_cycles.values(), default=0)
    return lambda job: (job.priority != 1, rolling_cycles.get(job.job_id, oldest), region_order.index(job.region))


class JobOSManager:
    read_job_spec = staticmethod(read_job_spec)

    def __init__(self, db_path: Path | str = LEDGER_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(SCHEMA)
        with self._connection(write=True) as db:
            columns = {row[1] for row in db.execute("PRAGMA table_info(managed_jobs)")}
            if "handoff" not in columns:
                db.execute("ALTER TABLE managed_jobs ADD COLUMN handoff TEXT NOT NULL DEFAULT 'AUTO' "
                           "CHECK (handoff IN ('AUTO','NEXT_JOB','NEXT_BATCH'))")
            if "auto_pc" not in columns:
                db.execute("ALTER TABLE managed_jobs ADD COLUMN auto_pc INTEGER NOT NULL DEFAULT 0 "
                           "CHECK (auto_pc IN (0,1))")
            if self._has_sim_tasks(db):
                db.execute("CREATE INDEX IF NOT EXISTS idx_job_os_batch_status ON sim_tasks(batch_id,status)")

    @contextmanager
    def _connection(self, *, write: bool = False):
        with closing(sqlite3.connect(self.db_path, timeout=15)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db

    @staticmethod
    def _find(db, job_id: str) -> ManagedJob:
        row = db.execute("SELECT * FROM managed_jobs WHERE job_id=?", (job_id,)).fetchone()
        if row is None:
            raise KeyError(f"unknown job {job_id}")
        return _job(row)

    @staticmethod
    def _event(db, job_id, event, previous, state, reason, now) -> None:
        db.execute(
            "INSERT INTO job_events(job_id,event,from_state,to_state,reason,created_at) VALUES (?,?,?,?,?,?)",
            (job_id, event, previous, state, reason, now),
        )

    def get_job(self, job_id: str) -> ManagedJob:
        with self._connection() as db:
            return self._find(db, job_id)

    def list_jobs(self) -> list[ManagedJob]:
        with self._connection() as db:
            return [_job(row) for row in db.execute("SELECT * FROM managed_jobs ORDER BY priority, created_at, job_id")]

    def list_events(self, job_id: str) -> list[dict]:
        with self._connection() as db:
            return [dict(row) for row in db.execute("SELECT * FROM job_events WHERE job_id=? ORDER BY event_id", (job_id,))]

    def checkpoint(self) -> None:
        with self._connection() as db:
            db.execute("PRAGMA wal_checkpoint(PASSIVE)").fetchone()

    @staticmethod
    def _has_sim_tasks(db) -> bool:
        return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sim_tasks'").fetchone() is not None

    @classmethod
    def _terminal_counts(cls, db) -> dict[str, int]:
        if not cls._has_sim_tasks(db):
            return {}
        # Job prefixes are ASCII. Incrementing the final character gives an exclusive index bound.
        rows = db.execute(
            """
            SELECT j.job_id, (
                SELECT COUNT(*) FROM sim_tasks AS t
                WHERE t.batch_id >= j.batch_prefix
                  AND t.batch_id < substr(j.batch_prefix, 1, length(j.batch_prefix) - 1)
                                    || char(unicode(substr(j.batch_prefix, -1)) + 1)
                  AND t.status NOT IN ('QUEUED','SUBMITTED','PENDING_RECONCILE')
            ) AS terminal
            FROM managed_jobs AS j
            WHERE j.state IN ('PENDING','RUNNING','SUSPENDED','FROZEN')
              AND j.stage_band != 'EXCLUSIVE_PC'
            """
        )
        return {row["job_id"]: row["terminal"] for row in rows}

    def remaining_items(self, job: ManagedJob | None = None) -> int:
        counts = self.remaining_by_job()
        return sum(counts.values()) if job is None else counts.get(job.job_id, 0)

    def remaining_by_job(self) -> dict[str, int]:
        with self._connection() as db:
            counts = self._terminal_counts(db)
            rows = db.execute(
                """
                SELECT job_id, planned_items FROM managed_jobs
                WHERE state IN ('PENDING','RUNNING','SUSPENDED','FROZEN') AND stage_band != 'EXCLUSIVE_PC'
                """
            )
            return {
                row["job_id"]: max(0, row["planned_items"] - counts.get(row["job_id"], 0))
                for row in rows
            }

    @staticmethod
    def _queue_remaining(db, counts: dict[str, int]) -> int:
        rows = db.execute(
            """
            SELECT job_id, planned_items FROM managed_jobs
            WHERE state IN ('PENDING','RUNNING','SUSPENDED','FROZEN') AND stage_band != 'EXCLUSIVE_PC'
            """
        )
        return sum(max(0, row["planned_items"] - counts.get(row["job_id"], 0)) for row in rows)

    def enqueue_job(
        self, job_id: str, name: str, region: str, universe: str, stage_band: str, sim_mode: str,
        batch_prefix: str, planned_items: int, priority: int = 100, parent_job_id: str | None = None,
        auto_derive_s3: bool = True, *, spec_paths=(), alpha_ids=(), daily_hard_cap: int = 4800,
        max_runway_days: float = MAX_QUEUE_DAYS, handoff: str = "AUTO", auto_pc: bool = False,
    ) -> ManagedJob:
        if any(not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9_.%-]+", token)
               or token in (".", "..") for token in (job_id, batch_prefix)):
            raise ValueError("invalid job ID or batch prefix")
        region, universe, stage_band, sim_mode = region.upper(), universe.upper(), stage_band.upper(), sim_mode.upper()
        modes = {"S12": ("QUICK",), "S34": ("FULL",), "EXCLUSIVE_PC": ("PC",)}
        if sim_mode not in modes.get(stage_band, ()) or not name or not region or not universe:
            raise ValueError("invalid stage band, simulation mode or job coordinates")
        if type(planned_items) is not int or planned_items < 1 or type(priority) is not int or priority < 1:
            raise ValueError("planned items and priority must be positive integers")
        if handoff not in PRIORITY_HANDOFF_MODES or (handoff != "AUTO" and priority != 1):
            raise ValueError("explicit handoff requires priority 1 and NEXT_JOB or NEXT_BATCH")
        if type(auto_pc) is not bool or (auto_pc and (stage_band != "EXCLUSIVE_PC" or priority != 1)):
            raise ValueError("automatic PC requires an EXCLUSIVE_PC priority-1 job")
        if type(daily_hard_cap) is not int or daily_hard_cap < 1:
            raise ValueError("daily hard cap must be a positive integer")
        alpha_ids = tuple(alpha_ids)
        paths, hashes, bound_items = _bind_specs(spec_paths, batch_prefix, region, universe, sim_mode)
        if stage_band == "EXCLUSIVE_PC":
            if paths or len(set(alpha_ids)) != planned_items or len(alpha_ids) != planned_items:
                raise ValueError("PC jobs require one unique alpha ID per planned item and no specs")
            if any(not isinstance(value, str) or not re.fullmatch("[A-Za-z0-9]+", value) for value in alpha_ids):
                raise ValueError("invalid PC alpha ID")
        elif alpha_ids or planned_items != bound_items:
            raise ValueError("simulation job planned item count must match the registered specs")
        immutable = dict(
            name=name, region=region, universe=universe, stage_band=stage_band, sim_mode=sim_mode,
            batch_prefix=batch_prefix, planned_items=planned_items, parent_job_id=parent_job_id,
            auto_derive_s3=auto_derive_s3, spec_paths=paths, spec_hashes=hashes, alpha_ids=alpha_ids,
        )
        with self._connection(write=True) as db:
            row = db.execute("SELECT * FROM managed_jobs WHERE job_id=?", (job_id,)).fetchone()
            if row is not None:
                existing = _job(row)
                if any(getattr(existing, key) != value for key, value in immutable.items()):
                    raise ValueError(f"job ID is already bound to a different payload: {job_id}")
                if existing.auto_pc != auto_pc or (handoff != "AUTO" and existing.handoff != handoff):
                    raise ValueError(f"job ID already has a different dispatch policy: {job_id}")
                return existing
            for row in db.execute("SELECT batch_prefix FROM managed_jobs"):
                prefix = row["batch_prefix"]
                if batch_prefix.startswith(prefix) or prefix.startswith(batch_prefix):
                    raise ValueError(f"overlapping batch prefix: {prefix}")
            if stage_band != "EXCLUSIVE_PC":
                remaining = self._queue_remaining(db, self._terminal_counts(db))
                if remaining + planned_items > int(max_runway_days * daily_hard_cap):
                    raise QueueCapacityError("queue admission would exceed ten days")
            now = _now()
            db.execute(
                """
                INSERT INTO managed_jobs(
                    job_id,name,region,universe,stage_band,sim_mode,batch_prefix,planned_items,priority,
                    parent_job_id,auto_derive_s3,spec_paths,spec_hashes,alpha_ids,state,created_at,updated_at,handoff,auto_pc
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,'PENDING',?,?,?,?)
                """,
                (job_id, name, region, universe, stage_band, sim_mode, batch_prefix, planned_items, priority,
                 parent_job_id, auto_derive_s3, json.dumps(paths), json.dumps(hashes), json.dumps(alpha_ids), now, now,
                 handoff, auto_pc),
            )
            self._event(db, job_id, "ENQUEUE", None, "PENDING", parent_job_id or "", now)
            return self._find(db, job_id)

    def _change(self, db, job: ManagedJob, event: str, state: str, reason: str) -> ManagedJob:
        now = _now()
        started = job.started_at or (now if state == "RUNNING" else None)
        finished = now if state == "COMPLETED" else job.finished_at
        db.execute(
            "UPDATE managed_jobs SET state=?, updated_at=?, started_at=?, finished_at=? WHERE job_id=?",
            (state, now, started, finished, job.job_id),
        )
        self._event(db, job.job_id, event, job.state, state, reason, now)
        return self._find(db, job.job_id)

    def _transition(self, job_id, event, state, allowed, reason="") -> ManagedJob:
        with self._connection(write=True) as db:
            job = self._find(db, job_id)
            if job.state == state:
                return job
            if job.state not in allowed:
                raise ValueError(f"{event} is invalid for {job_id} in {job.state}")
            return self._change(db, job, event, state, reason)

    def start_job(self, job_id: str) -> ManagedJob:
        return self._transition(job_id, "START", "RUNNING", ("PENDING",))

    def yield_job(self, job_id: str, reason: str = "") -> ManagedJob:
        return self._transition(job_id, "YIELD", "PENDING", ("RUNNING",), reason)

    def suspend_job(self, job_id: str, reason: str = "") -> ManagedJob:
        return self._transition(job_id, "SUSPEND", "SUSPENDED", RUNNABLE, reason)

    def freeze_job(self, job_id: str, reason: str = "") -> ManagedJob:
        return self._transition(job_id, "FREEZE", "FROZEN", (*RUNNABLE, "SUSPENDED"), reason)

    def resume_job(self, job_id: str) -> ManagedJob:
        return self._transition(job_id, "RESUME", "PENDING", ("SUSPENDED",))

    def unfreeze_job(self, job_id: str) -> ManagedJob:
        return self._transition(job_id, "UNFREEZE", "PENDING", ("FROZEN",))

    def complete_job(self, job_id: str, reason: str = "") -> ManagedJob:
        return self._transition(job_id, "COMPLETE", "COMPLETED", ("RUNNING",), reason)

    def delete_job(self, job_id: str) -> ManagedJob:
        return self._transition(job_id, "DELETE", "DELETED", ("PENDING", "SUSPENDED", "FROZEN", "COMPLETED"))

    def recover_running_jobs(self) -> list[ManagedJob]:
        with self._connection(write=True) as db:
            rows = db.execute(
                "SELECT * FROM managed_jobs WHERE state='RUNNING' AND stage_band!='EXCLUSIVE_PC'"
            ).fetchall()
            return [self._change(db, _job(row), "RECOVER", "PENDING", "daemon restart") for row in rows]

    def set_priority(self, job_id: str, new_priority: int, *, handoff: str | None = None) -> ManagedJob:
        if type(new_priority) is not int or new_priority < 1:
            raise ValueError("priority must be a positive integer")
        with self._connection(write=True) as db:
            job = self._find(db, job_id)
            if job.state not in ACTIVE:
                raise ValueError(f"cannot reprioritize {job_id} in {job.state}")
            mode = handoff if handoff is not None else job.handoff if new_priority == 1 else "AUTO"
            if mode not in PRIORITY_HANDOFF_MODES or (mode != "AUTO" and new_priority != 1):
                raise ValueError("explicit handoff requires priority 1 and NEXT_JOB or NEXT_BATCH")
            if job.auto_pc and new_priority != 1:
                raise ValueError("automatic PC jobs require priority 1")
            if (job.priority, job.handoff) != (new_priority, mode):
                now = _now()
                db.execute("UPDATE managed_jobs SET priority=?, handoff=?, updated_at=? WHERE job_id=?",
                           (new_priority, mode, now, job_id))
                note = f"{job.priority} -> {new_priority}"
                if job.handoff != mode:
                    note += f"; {job.handoff} -> {mode}"
                self._event(db, job_id, "REPRIORITIZE", job.state, job.state, note, now)
            return self._find(db, job_id)

    def priority_focus_group(
        self, usage: dict, budget: DailyStageBudget, region_order: tuple[str, ...], active_job_ids: tuple[str, ...],
        *, excluded=(), max_slots: int = 4,
    ) -> tuple[tuple[str, ...], tuple[ManagedJob, ...], ManagedJob | None]:
        """Return (active_running_ids, urgent_group, exclusive_pc) for OS-style tier preemption.

        - Tier 0: ``EXCLUSIVE_PC`` with ``auto_pc=True`` and ``priority=1``.
        - Tier 1: All eligible ``priority=1`` urgent jobs in the highest active band
          (``S34`` ahead of ``S12``, excluding background ``THEME-*`` S12 ``AUTO`` waves).
        - Lower-priority jobs are never frozen; they stay ``PENDING`` (or ``YIELD`` back to
          ``PENDING`` at batch boundary) and automatically resume once Tier 0/1 finish.
        """
        with self._connection() as db:
            jobs = [_job(row) for row in db.execute("""
                SELECT * FROM managed_jobs WHERE state='RUNNING' OR (state='PENDING' AND priority=1)
                ORDER BY created_at, job_id
            """)]
        pc = next((job for job in jobs if job.auto_pc and job.stage_band == "EXCLUSIVE_PC"), None)
        jobs = [job for job in jobs if job.stage_band in SIM_BANDS and job.region in region_order
                and job.job_id not in excluded and (2 if job.region == "GLB" else 1) <= max_slots]
        eligible = [job for job in jobs if budget.dispatch_allowance(job.stage_band, usage, {job.stage_band})]
        active = tuple(job.job_id for job in eligible if job.state == "RUNNING" and job.job_id in active_job_ids)
        # Generated themes keep their queue priority without requesting a handoff.
        urgent_jobs = [
            job for job in eligible if job.priority == 1
            and not (job.stage_band == "S12" and job.handoff == "AUTO" and job.job_id.startswith("THEME-"))
        ]
        if not urgent_jobs:
            return active, (), pc
        urgent_s34 = [job for job in urgent_jobs if job.stage_band == "S34"]
        tier_jobs = urgent_s34 if urgent_s34 else urgent_jobs
        # Keep any already-running urgent job first, then preserve region-order / creation order
        tier_ordered = tuple(sorted(
            tier_jobs,
            key=lambda job: (job.job_id not in active, region_order.index(job.region), job.created_at, job.job_id),
        ))
        return active, tier_ordered, pc

    def priority_candidates(
        self, usage: dict, budget: DailyStageBudget, region_order: tuple[str, ...], active_job_ids: tuple[str, ...],
        *, excluded=(), max_slots: int = 4,
    ) -> tuple[tuple[str, ...], ManagedJob | None, ManagedJob | None]:
        """Read the current wave and the next eligible priority requests without scanning completed jobs."""
        active, urgent_group, pc = self.priority_focus_group(
            usage, budget, region_order, active_job_ids, excluded=excluded, max_slots=max_slots,
        )
        urgent = urgent_group[0] if urgent_group else None
        return active, urgent, pc

    def _runnable_jobs(self, region_order, active_region, excluded=(), only=None) -> list[ManagedJob]:
        jobs = [job for job in self.list_jobs() if job.state in RUNNABLE and job.stage_band in SIM_BANDS
                and job.region in region_order and job.job_id not in excluded and (only is None or job.job_id in only)]
        urgent = [job for job in jobs if job.priority == 1]
        if urgent:
            same_region = [job for job in urgent if job.region == urgent[0].region]
            return sorted(same_region, key=lambda job: (job.stage_band != "S34", job.created_at, job.job_id))
        # Keep later cycles visible to the daily stage budget and use them if the earlier stage is capped.
        return sorted(jobs, key=job_schedule_key(jobs, region_order))

    def runnable_bands(self, region_order=DEFAULT_REGION_ORDER, active_region=None, *, excluded=(), only=None) -> frozenset[str]:
        return frozenset(job.stage_band for job in self._runnable_jobs(region_order, active_region, excluded, only))

    def pick_next_runnable_job(
        self, daily_usage: dict, budget_cfg: DailyStageBudget,
        region_order=DEFAULT_REGION_ORDER, active_region: str | None = None, *, excluded=(), only=None,
    ) -> ManagedJob | None:
        jobs = self._runnable_jobs(region_order, active_region, excluded, only)
        bands = frozenset(job.stage_band for job in jobs)
        return next((job for job in jobs if budget_cfg.dispatch_allowance(job.stage_band, daily_usage, bands)), None)

    def pick_runnable_jobs_for_mix(
        self, daily_usage: dict, budget_cfg: DailyStageBudget,
        region_order=DEFAULT_REGION_ORDER, *, max_slots: int = 4, excluded=(), only=None,
    ) -> list[ManagedJob]:
        """Select up to `max_slots` distinct-region runnable jobs for concurrent mixing.

        GLB always runs solo.
        When GLB is top-priority/next scheduled, returns `[glb_job]` so the daemon runs it solo.
        When a non-GLB region leads, returns up to `max_slots` non-GLB regions strictly excluding GLB.
        """
        all_jobs = [
            job for job in self.list_jobs()
            if job.state in RUNNABLE and job.stage_band in SIM_BANDS
            and job.region in region_order and job.job_id not in excluded and (only is None or job.job_id in only)
        ]
        if not all_jobs:
            return []
        ordered = sorted(all_jobs, key=job_schedule_key(all_jobs, region_order))
        bands = frozenset(job.stage_band for job in ordered)
        eligible = [
            job for job in ordered
            if budget_cfg.dispatch_allowance(job.stage_band, daily_usage, bands) > 0
        ]
        if not eligible:
            return []

        selected: list[ManagedJob] = []
        used_regions: set[str] = set()
        used_weight = 0
        urgent_jobs = [job for job in eligible if job.priority == 1]
        if urgent_jobs:
            # Prefer urgent S34 over urgent S12; if any urgent job is S34 or has explicit handoff,
            # isolate urgent tier cleanly so low-priority jobs wait in PENDING and auto-resume after.
            urgent_s34 = [job for job in urgent_jobs if job.stage_band == "S34"]
            urgent_explicit = [job for job in urgent_jobs if job.stage_band == "S34" or job.handoff != "AUTO"]
            urgent_pool = urgent_s34 if urgent_s34 else (urgent_explicit if urgent_explicit else urgent_jobs)
            if urgent_pool[0].region == "GLB":
                return [urgent_pool[0]]
            for job in urgent_pool:
                if job.region == "GLB":
                    continue
                if job.region in used_regions or used_weight + 1 > max_slots:
                    continue
                selected.append(job)
                used_regions.add(job.region)
                used_weight += 1
                if used_weight >= max_slots:
                    return selected
            if urgent_explicit and selected:
                return selected
            if len(selected) >= 2:
                return selected
        if not selected and eligible[0].region == "GLB":
            return [eligible[0]]
        for job in eligible:
            if job.region == "GLB":
                continue
            if job.region in used_regions:
                continue
            if used_weight + 1 > max_slots:
                continue
            selected.append(job)
            used_regions.add(job.region)
            used_weight += 1
            if used_weight >= max_slots:
                break
        return selected
