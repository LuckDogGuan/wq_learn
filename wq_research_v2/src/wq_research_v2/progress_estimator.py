"""Offline JobOS estimates from the last hour of actual completions."""
from __future__ import annotations

import math
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from wq_research_v2.quota_tracker import NY_TZ

SHANGHAI = ZoneInfo("Asia/Shanghai")
INSPECTIONS = (time(8, 10), time(13, 10), time(19, 10))


def next_ny_rollover(now: datetime) -> datetime:
    tomorrow = now.astimezone(NY_TZ).date() + timedelta(days=1)
    return datetime.combine(tomorrow, time(), NY_TZ).astimezone(SHANGHAI)


def estimate_progress(jobs, remaining_by_id, rates_per_slot, slots, daily_used, daily_cap=4800, *,
                      low_waterline_days: float = 3.0, now=None) -> dict:
    now = (now or datetime.now(timezone.utc)).astimezone(SHANGHAI)
    rollover = next_ny_rollover(now)
    checks = [datetime.combine(now.date() + timedelta(days=offset), hour, SHANGHAI)
              for offset in (0, 1) for hour in INSPECTIONS]
    inspection = next(at for at in checks if at > now)
    day_left = max(0, daily_cap - daily_used)
    view = []
    cursor = now if day_left else rollover
    available = day_left or daily_cap
    quota_full_at = now if not day_left else None
    remaining = before_inspection = next_six = 0

    for job in jobs:
        left = remaining_by_id.get(job.job_id, 0)
        if not left or job.state not in {"RUNNING", "PENDING"} or job.sim_mode not in {"QUICK", "FULL"}:
            continue
        remaining += left
        concurrency = min(1, slots // 2) if job.region == "GLB" else slots
        rate = rates_per_slot.get(job.sim_mode, 0) * concurrency
        before = six = 0
        if cursor is not None and not available:
            cursor, available = next_ny_rollover(cursor), daily_cap
        started = cursor
        if cursor is None or rate < 1 / 23:
            cursor = None
        else:
            pending = left
            while pending:
                limit = next_ny_rollover(cursor)
                chunk = min(pending, available, math.floor((limit - cursor).total_seconds() * rate / 3600))
                if chunk:
                    before += min(chunk, max(0, math.floor((inspection - cursor).total_seconds() * rate / 3600)))
                    six += min(chunk, max(0, math.floor((now + timedelta(hours=6) - cursor).total_seconds() * rate / 3600)))
                    cursor += timedelta(hours=chunk / rate)
                    pending -= chunk
                    available -= chunk
                if not available and cursor < rollover and quota_full_at is None:
                    quota_full_at = cursor
                if pending and (not available or not chunk or cursor >= limit):
                    cursor, available = limit, daily_cap
        before_inspection += before
        next_six += six
        view.append({"job_id": job.job_id, "remaining": left, "hourly": rate or None,
                     "start_cst": started.isoformat() if started and rate else None,
                     "estimated_finish_cst": cursor.isoformat() if cursor else None,
                     "before_next_inspection": before})

    return {"observed_at_cst": now.isoformat(), "remaining_items": remaining, "runway_days": remaining / daily_cap,
            "refill_needed": remaining < low_waterline_days * daily_cap, "next_inspection_cst": inspection.isoformat(),
            "next_rollover_cst": rollover.isoformat(), "before_next_inspection": before_inspection,
            "next_six_hours": next_six, "daily_used": daily_used,
            "estimated_quota_full_cst": quota_full_at.isoformat() if quota_full_at else None,
            "exclusive_window_minutes": round((rollover - quota_full_at).total_seconds() / 60)
            if quota_full_at else None, "jobs": view}
