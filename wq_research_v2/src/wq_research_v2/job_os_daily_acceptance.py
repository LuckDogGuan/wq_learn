"""Read-only Big-4 region supply diagnostics and daily 4,800 + independent delivery acceptance."""
from __future__ import annotations

import sqlite3
from collections import defaultdict
from contextlib import closing
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from wq_research_v2.alpha_screen_rules import PC_LIMIT, SC_LIMIT, number
from wq_research_v2.alpha_screen_store import read_database, read_json
from wq_research_v2.job_os_daily_final import OPEN_STATES
from wq_research_v2.job_os_manager import JobOSManager
from wq_research_v2.quota_tracker import NY_TZ, current_est_platform_date
from wq_research_v2.runtime_control import DRAIN_CONFIRMED_PREFIX, platform_drain_audit

BIG4_REGIONS = ("USA", "GLB", "EUR", "ASI")
BIG4_REGION_SET = frozenset(BIG4_REGIONS)
CST_TZ = ZoneInfo("Asia/Shanghai")
FAILED_SIM_STATUSES = ("SYNTAX_ERROR", "RATE_LIMITED_429", "FAILED_TECH")
REVIEW_NON_READY_STATES = frozenset((*OPEN_STATES, "PC_RESCUE", "PC_REVIEW"))


def _normalize_utc(dt: datetime | None) -> datetime:
    current = dt or datetime.now(timezone.utc)
    if current.tzinfo is None:
        return current.replace(tzinfo=timezone.utc)
    return current.astimezone(timezone.utc)


def _parse_utc(value: Any) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    raw = value.strip()
    if not raw:
        return None
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(raw)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _ny_day_window(ny_day: str) -> tuple[datetime, datetime, datetime, datetime]:
    day = date.fromisoformat(ny_day)
    start_ny = datetime.combine(day, time.min, NY_TZ)
    end_ny = datetime.combine(day + timedelta(days=1), time.min, NY_TZ)
    return start_ny, end_ny, start_ny.astimezone(timezone.utc), end_ny.astimezone(timezone.utc)


def _table_exists(db: sqlite3.Connection, name: str) -> bool:
    return (
        db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone()
        is not None
    )


def _table_columns(db: sqlite3.Connection, name: str) -> set[str]:
    if not _table_exists(db, name):
        return set()
    return {row[1] for row in db.execute(f"PRAGMA table_info({name})").fetchall()}


def _valid_corr(value: Any) -> float | None:
    parsed = number(value)
    return parsed if parsed is not None and -1.0 <= parsed <= 1.0 else None


def _active_jobs_and_remaining_readonly(
    db: sqlite3.Connection,
) -> list[tuple[str, str, str, int]]:
    """Return (region, stage_band, state, remaining_items) directly from a read-only SQLite connection."""
    if not _table_exists(db, "managed_jobs"):
        return []
    has_sim = _table_exists(db, "sim_tasks")
    terminal_by_job: dict[str, int] = {}
    if has_sim:
        rows = db.execute(
            """
            SELECT j.job_id, (
                SELECT COUNT(*) FROM sim_tasks AS t
                WHERE length(j.batch_prefix) > 0
                  AND t.batch_id >= j.batch_prefix
                  AND t.batch_id < substr(j.batch_prefix, 1, length(j.batch_prefix) - 1)
                                    || char(unicode(substr(j.batch_prefix, -1)) + 1)
                  AND t.status NOT IN ('QUEUED', 'SUBMITTED', 'PENDING_RECONCILE')
            ) AS terminal
            FROM managed_jobs AS j
            WHERE j.state IN ('PENDING', 'RUNNING', 'SUSPENDED', 'FROZEN')
              AND j.stage_band != 'EXCLUSIVE_PC'
              AND j.sim_mode != 'PC'
            """
        ).fetchall()
        terminal_by_job = {row[0]: int(row[1]) for row in rows}
    jobs = db.execute(
        """
        SELECT job_id, region, stage_band, state, planned_items
        FROM managed_jobs
        WHERE state IN ('PENDING', 'RUNNING', 'SUSPENDED', 'FROZEN')
          AND stage_band != 'EXCLUSIVE_PC'
          AND sim_mode != 'PC'
        """
    ).fetchall()
    result: list[tuple[str, str, str, int]] = []
    for job_id, region, stage_band, state, planned_items in jobs:
        left = max(0, int(planned_items) - terminal_by_job.get(job_id, 0))
        result.append((str(region).upper(), str(stage_band).upper(), str(state).upper(), left))
    return result


def summarize_region_supply(
    db: sqlite3.Connection,
    manager: JobOSManager | None = None,
    *,
    daily_hard_cap: int = 4800,
    lookback_days: int = 7,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Summarize Big-4 and non-Big-4 executable queue supply and recent daily consumption."""
    if daily_hard_cap <= 0:
        raise ValueError("daily_hard_cap must be positive")
    if lookback_days < 1:
        raise ValueError("lookback_days must be >= 1")

    now = _normalize_utc(now_utc)
    today_ny = date.fromisoformat(current_est_platform_date(now))
    lookback_ny_days = [
        (today_ny - timedelta(days=offset)).isoformat()
        for offset in range(lookback_days, 0, -1)
    ]
    lookback_set = set(lookback_ny_days)
    _, _, lb_start_utc, _ = _ny_day_window(lookback_ny_days[0])
    _, _, lb_end_utc, _ = _ny_day_window(today_ny.isoformat())

    s12_runnable: dict[str, int] = defaultdict(int)
    s34_runnable: dict[str, int] = defaultdict(int)
    suspended: dict[str, int] = defaultdict(int)
    frozen: dict[str, int] = defaultdict(int)
    runnable_job_regions: set[str] = set()
    observed_regions: set[str] = set()

    if manager is not None:
        progress = manager.remaining_by_job()
        active_rows = [
            (
                job.region.upper(),
                job.stage_band.upper(),
                job.state.upper(),
                int(progress.get(job.job_id, 0)),
            )
            for job in manager.list_jobs()
            if job.state in {"PENDING", "RUNNING", "SUSPENDED", "FROZEN"}
            and job.stage_band != "EXCLUSIVE_PC"
            and job.sim_mode != "PC"
        ]
    else:
        active_rows = _active_jobs_and_remaining_readonly(db)

    for region, stage_band, state, left in active_rows:
        observed_regions.add(region)
        if state in {"PENDING", "RUNNING"}:
            runnable_job_regions.add(region)
            if stage_band == "S12":
                s12_runnable[region] += left
            elif stage_band == "S34":
                s34_runnable[region] += left
        elif state == "SUSPENDED":
            suspended[region] += left
        elif state == "FROZEN":
            frozen[region] += left

    inflight: dict[str, int] = defaultdict(int)
    region_day_counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))

    if _table_exists(db, "sim_tasks"):
        for reg, cnt in db.execute(
            """
            SELECT UPPER(region), COUNT(*)
            FROM sim_tasks
            WHERE delay = 1 AND status IN ('SUBMITTED', 'PENDING_RECONCILE')
            GROUP BY UPPER(region)
            """
        ).fetchall():
            if reg:
                inflight[str(reg)] = int(cnt)
                observed_regions.add(str(reg))

        sql_low = (lb_start_utc - timedelta(days=1)).date().isoformat()
        sql_high = (lb_end_utc + timedelta(days=2)).date().isoformat()
        for region_raw, completed_at in db.execute(
            """
            SELECT UPPER(region), completed_at_utc
            FROM sim_tasks
            WHERE delay = 1
              AND status IN ('COMPLETED_QUICK', 'COMPLETED_FULL')
              AND completed_at_utc IS NOT NULL
              AND completed_at_utc >= ?
              AND completed_at_utc < ?
            """,
            (sql_low, sql_high),
        ).fetchall():
            comp_dt = _parse_utc(completed_at)
            if comp_dt is None or not (lb_start_utc <= comp_dt < lb_end_utc):
                continue
            ny_date = current_est_platform_date(comp_dt)
            if ny_date in lookback_set and region_raw:
                reg = str(region_raw)
                region_day_counts[reg][ny_date] += 1
                observed_regions.add(reg)

    def _build_region_entry(reg: str) -> dict[str, Any]:
        s12 = s12_runnable[reg]
        s34 = s34_runnable[reg]
        susp = suspended[reg]
        frz = frozen[reg]
        inf = inflight[reg]
        exec_total = s12 + s34
        zero_supply = exec_total == 0
        active_day_counts = [cnt for cnt in region_day_counts[reg].values() if cnt > 0]
        if active_day_counts:
            consumption: float | None = round(sum(active_day_counts) / len(active_day_counts), 2)
        else:
            consumption = None

        if zero_supply:
            est_days: float | None = 0.0
            runway_status = "ZERO_SUPPLY"
        elif consumption is None or consumption <= 0:
            est_days = None
            runway_status = "PENDING_ESTIMATE"
        else:
            est_days = round(exec_total / consumption, 2)
            runway_status = "LOW_RUNWAY" if est_days < 3.0 else "OK"

        return {
            "s12_runnable": s12,
            "s34_runnable": s34,
            "suspended": susp,
            "frozen": frz,
            "inflight": inf,
            "executable_total": exec_total,
            "zero_supply": zero_supply,
            "recent_daily_consumption": consumption,
            "consumption_active_days": len(active_day_counts),
            "estimated_runway_days": est_days,
            "runway_status": runway_status,
        }

    big4_summary = {reg: _build_region_entry(reg) for reg in BIG4_REGIONS}
    other_regions = {
        reg: _build_region_entry(reg)
        for reg in sorted(observed_regions - BIG4_REGION_SET)
    }

    big4_executable_total = sum(entry["executable_total"] for entry in big4_summary.values())
    big4_executable_days = round(big4_executable_total / daily_hard_cap, 2)
    other_executable_total = sum(entry["executable_total"] for entry in other_regions.values())
    all_executable_total = big4_executable_total + other_executable_total
    all_executable_days = round(all_executable_total / daily_hard_cap, 2)
    suspended_total = sum(suspended.values())
    frozen_total = sum(frozen.values())
    non_big4_runnable_regions = sorted(
        reg
        for reg in (observed_regions - BIG4_REGION_SET)
        if other_regions[reg]["executable_total"] > 0 or reg in runnable_job_regions
    )

    return {
        "big4": big4_summary,
        "other_regions": other_regions,
        "big4_executable_total": big4_executable_total,
        "big4_executable_days": big4_executable_days,
        "refill_recommended": big4_executable_days < 3.0,
        "all_executable_total": all_executable_total,
        "all_executable_days": all_executable_days,
        "suspended_total": suspended_total,
        "frozen_total": frozen_total,
        "non_big4_runnable_regions": non_big4_runnable_regions,
        "daily_hard_cap": daily_hard_cap,
        "lookback_days": lookback_days,
        "lookback_ny_days": lookback_ny_days,
    }


def _latest_platform_quota(db: sqlite3.Connection, ny_day: str) -> dict[str, Any]:
    empty: dict[str, Any] = {
        "observed": False,
        "est_platform_date": ny_day,
        "endpoint": "/simulations",
        "observed_at_utc": None,
        "http_status": None,
        "limit_val": None,
        "remaining_val": None,
        "reset_val": None,
        "daily_limit_header": None,
        "daily_remaining_header": None,
    }
    if not _table_exists(db, "ratelimit_events"):
        return empty
    row = db.execute(
        """
        SELECT observed_at_utc, http_status, limit_val, remaining_val, reset_val, raw_headers_json
        FROM ratelimit_events
        WHERE est_platform_date = ? AND endpoint = '/simulations'
        ORDER BY observed_at_utc DESC, id DESC
        LIMIT 1
        """,
        (ny_day,),
    ).fetchone()
    if row is None:
        return empty
    raw_headers = read_json(row["raw_headers_json"], {})
    lower_headers = {str(k).lower(): v for k, v in raw_headers.items()}
    daily_lim = number(lower_headers.get("x-ratelimit-limit-day"))
    daily_rem = number(lower_headers.get("x-ratelimit-remaining-day"))
    return {
        "observed": True,
        "est_platform_date": ny_day,
        "endpoint": "/simulations",
        "observed_at_utc": row["observed_at_utc"],
        "http_status": row["http_status"],
        "limit_val": row["limit_val"],
        "remaining_val": row["remaining_val"],
        "reset_val": row["reset_val"],
        "daily_limit_header": int(daily_lim) if daily_lim is not None else None,
        "daily_remaining_header": int(daily_rem) if daily_rem is not None else None,
    }


def build_daily_acceptance_report(
    db_path: Path | str,
    *,
    ny_day: str | None = None,
    daily_target: int = 4800,
    independent_target: int = 2,
    as_of: datetime | None = None,
) -> dict[str, Any]:
    """Build a strictly read-only daily 4,800 backtest & independent delivery acceptance report."""
    if daily_target < 1:
        raise ValueError("daily_target must be >= 1")
    if independent_target < 1:
        raise ValueError("independent_target must be >= 1")

    now = _normalize_utc(as_of)
    target_ny_day = (
        date.fromisoformat(ny_day).isoformat()
        if ny_day is not None
        else current_est_platform_date(now)
    )
    start_ny, end_ny, start_utc_dt, end_utc_dt = _ny_day_window(target_ny_day)
    start_utc = start_utc_dt.isoformat()
    end_utc = end_utc_dt.isoformat()

    is_dst = bool(start_ny.dst() and start_ny.dst() != timedelta(0))
    end_is_dst = bool(end_ny.dst() and end_ny.dst() != timedelta(0))
    end_cst = end_ny.astimezone(CST_TZ)
    ny_rollover_cst = "12:00 CST" if end_is_dst else "13:00 CST"
    closing_deadline_cst = (end_cst - timedelta(minutes=10)).strftime("%H:%M CST")
    if end_is_dst:
        dst_reminder = (
            f"EDT summer time active (is_dst={is_dst}); NY rollover is at {ny_rollover_cst}. "
            f"Close daily final before {closing_deadline_cst} (12:00 CST check only reviews prior NY day)."
        )
    else:
        dst_reminder = (
            f"EST winter time active (is_dst={is_dst}); NY rollover is at {ny_rollover_cst}. "
            f"Close daily final before {closing_deadline_cst} (safe /check window ends 12:45 CST)."
        )

    big4_by_region: dict[str, dict[str, int]] = {
        reg: {"completed_quick": 0, "completed_full": 0, "completed_total": 0}
        for reg in BIG4_REGIONS
    }
    other_by_region: dict[str, dict[str, int]] = {}
    big4_completed_full_task_ids: set[str] = set()
    cross_day_recovery_count = 0
    dispatched_on_ny_day = 0
    inflight_count = 0
    failed_count = 0
    unobserved_drain_confirmed = 0
    unobserved_unconfirmed = 0

    new_deliveries: list[dict[str, Any]] = []
    replacements: list[dict[str, Any]] = []
    existing_deliveries: list[dict[str, Any]] = []
    other_region_ready: list[dict[str, Any]] = []
    pending_review: list[dict[str, Any]] = []

    with closing(read_database(Path(db_path))) as db:
        db.row_factory = sqlite3.Row
        tables = {
            row[0]
            for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }

        if "sim_tasks" in tables:
            sim_cols = _table_columns(db, "sim_tasks")
            has_task_updated = "updated_at_utc" in sim_cols
            has_batches = "experiment_batches" in tables
            sql_low = (start_utc_dt - timedelta(days=1)).date().isoformat()
            sql_high = (end_utc_dt + timedelta(days=2)).date().isoformat()

            # 1) Actual completed backtests in [start_utc, end_utc) by unique task_id
            seen_completed: set[str] = set()
            for row in db.execute(
                """
                SELECT task_id, UPPER(region) AS region, status, submitted_at_utc, completed_at_utc
                FROM sim_tasks
                WHERE delay = 1
                  AND status IN ('COMPLETED_QUICK', 'COMPLETED_FULL')
                  AND completed_at_utc IS NOT NULL
                  AND completed_at_utc >= ?
                  AND completed_at_utc < ?
                """,
                (sql_low, sql_high),
            ).fetchall():
                tid = str(row["task_id"])
                if tid in seen_completed:
                    continue
                comp_dt = _parse_utc(row["completed_at_utc"])
                if comp_dt is None or not (start_utc_dt <= comp_dt < end_utc_dt):
                    continue
                seen_completed.add(tid)
                reg = str(row["region"] or "").upper()
                is_full = row["status"] == "COMPLETED_FULL"
                if reg in BIG4_REGION_SET:
                    bucket = big4_by_region[reg]
                    if is_full:
                        big4_completed_full_task_ids.add(tid)
                else:
                    bucket = other_by_region.setdefault(
                        reg, {"completed_quick": 0, "completed_full": 0, "completed_total": 0}
                    )
                if is_full:
                    bucket["completed_full"] += 1
                else:
                    bucket["completed_quick"] += 1
                bucket["completed_total"] += 1

                sub_dt = _parse_utc(row["submitted_at_utc"])
                if sub_dt is not None and sub_dt < start_utc_dt:
                    cross_day_recovery_count += 1

            # 2) Dispatched on NY day reconciliation column
            seen_dispatched: set[str] = set()
            for row in db.execute(
                """
                SELECT task_id, submitted_at_utc
                FROM sim_tasks
                WHERE delay = 1
                  AND submitted_at_utc IS NOT NULL
                  AND submitted_at_utc >= ?
                  AND submitted_at_utc < ?
                """,
                (sql_low, sql_high),
            ).fetchall():
                tid = str(row["task_id"])
                if tid in seen_dispatched:
                    continue
                sub_dt = _parse_utc(row["submitted_at_utc"])
                if sub_dt is not None and start_utc_dt <= sub_dt < end_utc_dt:
                    seen_dispatched.add(tid)
            dispatched_on_ny_day = len(seen_dispatched)

            # 3) Live inflight count
            inflight_count = int(
                db.execute(
                    """
                    SELECT COUNT(DISTINCT task_id)
                    FROM sim_tasks
                    WHERE delay = 1 AND status IN ('SUBMITTED', 'PENDING_RECONCILE')
                    """
                ).fetchone()[0]
            )

            # 4) Failed tasks attributed to NY day (submitted_at_utc or updated_at_utc in window)
            updated_select = "t.updated_at_utc AS task_updated_at_utc" if has_task_updated else "NULL AS task_updated_at_utc"
            batch_updated_select = "b.updated_at_utc AS batch_updated_at_utc" if has_batches else "NULL AS batch_updated_at_utc"
            batch_join = "LEFT JOIN experiment_batches b ON b.batch_id = t.batch_id" if has_batches else ""
            seen_failed: set[str] = set()
            for row in db.execute(
                f"""
                SELECT t.task_id, t.submitted_at_utc, t.completed_at_utc, t.est_platform_date,
                       {updated_select}, {batch_updated_select}
                FROM sim_tasks t
                {batch_join}
                WHERE t.delay = 1
                  AND t.status IN ('SYNTAX_ERROR', 'RATE_LIMITED_429', 'FAILED_TECH')
                """
            ).fetchall():
                tid = str(row["task_id"])
                if tid in seen_failed:
                    continue
                sub_dt = _parse_utc(row["submitted_at_utc"])
                upd_dt = _parse_utc(row["task_updated_at_utc"])
                batch_upd_dt = _parse_utc(row["batch_updated_at_utc"]) if sub_dt is None and upd_dt is None else None
                in_day = (
                    (sub_dt is not None and start_utc_dt <= sub_dt < end_utc_dt)
                    or (upd_dt is not None and start_utc_dt <= upd_dt < end_utc_dt)
                    or (batch_upd_dt is not None and start_utc_dt <= batch_upd_dt < end_utc_dt)
                    or (
                        sub_dt is None
                        and upd_dt is None
                        and batch_upd_dt is None
                        and row["est_platform_date"] == target_ny_day
                    )
                )
                if in_day:
                    seen_failed.add(tid)
            failed_count = len(seen_failed)

            # 5) RESULTS_UNOBSERVED split into drain_confirmed vs unconfirmed
            for row in db.execute(
                """
                SELECT task_id, submitted_at_utc, est_platform_date, error_reason
                FROM sim_tasks
                WHERE delay = 1 AND status = 'RESULTS_UNOBSERVED'
                """
            ).fetchall():
                sub_dt = _parse_utc(row["submitted_at_utc"])
                in_day = (
                    (sub_dt is not None and start_utc_dt <= sub_dt < end_utc_dt)
                    or (sub_dt is None and row["est_platform_date"] == target_ny_day)
                )
                if not in_day:
                    continue
                err = str(row["error_reason"] or "")
                if err.startswith(DRAIN_CONFIRMED_PREFIX):
                    unobserved_drain_confirmed += 1
                else:
                    unobserved_unconfirmed += 1

        # 6) Daily newly delivered independent submittable alphas from job_os_daily_final
        if "job_os_daily_final" in tables:
            prior_ready_alphas = {
                str(row[0])
                for row in db.execute(
                    """
                    SELECT DISTINCT alpha_id
                    FROM job_os_daily_final
                    WHERE ny_day < ? AND state = 'READY'
                    """,
                    (target_ny_day,),
                ).fetchall()
            }
            if "sim_tasks" in tables:
                final_rows = db.execute(
                    """
                    SELECT f.ny_day, f.alpha_id, f.task_id, f.state, f.evidence_json, f.updated_at_utc,
                           t.region AS task_region, t.universe AS task_universe,
                           t.sharpe AS task_sharpe, t.fitness AS task_fitness,
                           t.turnover AS task_turnover, t.margin AS task_margin,
                           t.completed_at_utc AS task_completed_at_utc
                    FROM job_os_daily_final f
                    LEFT JOIN sim_tasks t ON t.task_id = f.task_id
                    WHERE f.ny_day = ?
                    ORDER BY f.alpha_id
                    """,
                    (target_ny_day,),
                ).fetchall()
            else:
                final_rows = db.execute(
                    """
                    SELECT f.ny_day, f.alpha_id, f.task_id, f.state, f.evidence_json, f.updated_at_utc,
                           NULL AS task_region, NULL AS task_universe,
                           NULL AS task_sharpe, NULL AS task_fitness,
                           NULL AS task_turnover, NULL AS task_margin,
                           NULL AS task_completed_at_utc
                    FROM job_os_daily_final f
                    WHERE f.ny_day = ?
                    ORDER BY f.alpha_id
                    """,
                    (target_ny_day,),
                ).fetchall()

            for row in final_rows:
                evidence = read_json(row["evidence_json"], {})
                aid = str(row["alpha_id"])
                tid = str(row["task_id"])
                state = str(row["state"] or "").upper()
                region = str(evidence.get("region") or row["task_region"] or "").upper()
                universe = str(evidence.get("universe") or row["task_universe"] or "").upper() or None
                sc_val = _valid_corr(evidence.get("sc"))
                pc_val = _valid_corr(evidence.get("pc"))
                raw_conflicts = evidence.get("conflicts")
                conflicts = raw_conflicts if isinstance(raw_conflicts, (dict, list)) else {}
                raw_supersedes = evidence.get("supersedes")
                supersedes = list(raw_supersedes) if isinstance(raw_supersedes, list) else []
                shipment = str(evidence.get("shipment") or "").upper()
                margin_val = number(evidence.get("margin"))
                if margin_val is None:
                    margin_val = number(row["task_margin"])

                entry = {
                    "alpha_id": aid,
                    "task_id": tid,
                    "region": region,
                    "universe": universe,
                    "state": state,
                    "shipment": shipment or None,
                    "sc": sc_val,
                    "pc": pc_val,
                    "margin": margin_val,
                    "sharpe": number(row["task_sharpe"]),
                    "fitness": number(row["task_fitness"]),
                    "turnover": number(row["task_turnover"]),
                    "conflicts": conflicts,
                    "supersedes": supersedes,
                    "reason": evidence.get("reason"),
                    "updated_at_utc": row["updated_at_utc"],
                    "task_completed_at_utc": row["task_completed_at_utc"],
                }

                if state != "READY":
                    if state in REVIEW_NON_READY_STATES:
                        pending_review.append(entry)
                    continue

                if region not in BIG4_REGION_SET:
                    other_region_ready.append(entry)
                    continue

                if shipment == "REPLACEMENT" or bool(supersedes):
                    replacements.append(entry)
                elif shipment == "EXISTING" or aid in prior_ready_alphas:
                    existing_deliveries.append(entry)
                else:
                    sc_ok = sc_val is not None and sc_val < SC_LIMIT
                    pc_ok = pc_val is not None and pc_val < PC_LIMIT
                    conflict_free = not bool(conflicts)
                    if sc_ok and pc_ok and conflict_free:
                        new_deliveries.append(entry)
                    else:
                        reasons = []
                        if not sc_ok:
                            reasons.append("SC_INVALID_OR_ABOVE_LIMIT")
                        if not pc_ok:
                            reasons.append("PC_INVALID_OR_ABOVE_LIMIT")
                        if not conflict_free:
                            reasons.append("POOL_CONFLICT")
                        pending_review.append({**entry, "review_reason": ",".join(reasons)})

        drain_audit = platform_drain_audit(db)
        region_supply = (
            summarize_region_supply(db, None, daily_hard_cap=daily_target, now_utc=now)
            if "managed_jobs" in tables
            else None
        )
        latest_platform_quota = _latest_platform_quota(db, target_ny_day)

    big4_quick = sum(v["completed_quick"] for v in big4_by_region.values())
    big4_full = sum(v["completed_full"] for v in big4_by_region.values())
    big4_total = big4_quick + big4_full
    other_quick = sum(v["completed_quick"] for v in other_by_region.values())
    other_full = sum(v["completed_full"] for v in other_by_region.values())
    other_total = other_quick + other_full

    independent_delivered_count = len(new_deliveries)
    independent_gap = max(0, independent_target - independent_delivered_count)
    target_backtest_met = big4_total >= daily_target
    target_independent_met = independent_delivered_count >= independent_target
    both_targets_met = target_backtest_met and target_independent_met

    attributable_new = sum(
        1 for item in new_deliveries if item["task_id"] in big4_completed_full_task_ids
    )
    if big4_full <= 0:
        per_100_rate: float | None = None
        conversion_status = "PENDING_ESTIMATE"
    else:
        per_100_rate = round(100.0 * attributable_new / big4_full, 2)
        conversion_status = "COMPUTED"

    return {
        "ny_day": target_ny_day,
        "as_of_utc": now.isoformat(),
        "start_utc": start_utc,
        "end_utc": end_utc,
        "is_dst": is_dst,
        "ny_rollover_cst": ny_rollover_cst,
        "closing_deadline_cst": closing_deadline_cst,
        "dst_reminder": dst_reminder,
        "daily_target": daily_target,
        "big4": {
            "completed_quick": big4_quick,
            "completed_full": big4_full,
            "completed_total": big4_total,
            "gap_to_target": max(0, daily_target - big4_total),
            "by_region": big4_by_region,
        },
        "other_regions_recovery": {
            "completed_quick": other_quick,
            "completed_full": other_full,
            "completed_total": other_total,
            "by_region": other_by_region,
        },
        "all_regions_completed_total": big4_total + other_total,
        "cross_day_recovery_count": cross_day_recovery_count,
        "dispatched_on_ny_day": dispatched_on_ny_day,
        "inflight_count": inflight_count,
        "failed_count": failed_count,
        "results_unobserved": {
            "total": unobserved_drain_confirmed + unobserved_unconfirmed,
            "drain_confirmed": unobserved_drain_confirmed,
            "unconfirmed": unobserved_unconfirmed,
        },
        "deliveries": {
            "new": new_deliveries,
            "replacement": replacements,
            "existing": existing_deliveries,
            "other_region_ready": other_region_ready,
            "pending_review": pending_review,
        },
        "independent_delivered_count": independent_delivered_count,
        "independent_target": independent_target,
        "independent_gap": independent_gap,
        "target_backtest_met": target_backtest_met,
        "target_independent_met": target_independent_met,
        "both_targets_met": both_targets_met,
        "per_100_full_independent_rate": per_100_rate,
        "conversion_rate_status": conversion_status,
        "cohort_conversion": {
            "completed_full_denominator": big4_full,
            "attributable_new_independent": attributable_new,
            "inventory_rescue_new_independent": independent_delivered_count - attributable_new,
            "per_100_full_independent_rate": per_100_rate,
            "status": conversion_status,
        },
        "drain_audit": drain_audit,
        "region_supply": region_supply,
        "latest_platform_quota": latest_platform_quota,
    }
