"""Reconcile JobOS attempt reservations with the BRAIN account daily activity."""
from __future__ import annotations

from datetime import date, datetime, time as day_time, timedelta, timezone
import time
from typing import Any, Callable

import requests

from wq_research_v2.job_os_manager import DailyStageBudget
from wq_research_v2.ledger_store import LedgerStore
from wq_research_v2.quota_tracker import NY_TZ, current_est_platform_date

ACTIVITY_ENDPOINT = "/users/self/activities/simulations"
ACTIVITY_REFRESH_SECONDS = 300
PLATFORM_DAILY_RESERVE = 200
# A final POST 429 has no simulation receipt. Keep the ledger row for audit only.
QUOTA_RESERVATION_SQL = "(status <> 'RESULTS_UNOBSERVED' OR COALESCE(error_reason, '') <> 'Unobserved after 1 reconcile: POST HTTP 429')"


def _day_bounds(day: str) -> tuple[str, str]:
    start = date.fromisoformat(day)
    end = start + timedelta(days=1)
    return (
        datetime.combine(start, day_time.min, NY_TZ).astimezone(timezone.utc).isoformat(),
        datetime.combine(end, day_time.min, NY_TZ).astimezone(timezone.utc).isoformat(),
    )


def daily_activity_count(payload: Any, day: str) -> int | None:
    if not isinstance(payload, dict) or payload.get("type") != "DAILY":
        return None
    recordset = payload.get("records")
    records = recordset.get("records") if isinstance(recordset, dict) else None
    if not isinstance(records, list):
        return None
    counts = [
        row[1] for row in records
        if isinstance(row, list) and len(row) == 2 and row[0] == day
    ]
    if len(counts) != 1 or type(counts[0]) is not int or counts[0] < 0:
        return None
    return counts[0]


def _read_activity(client: Any, day: str) -> int | None:
    try:
        response = client.get(ACTIVITY_ENDPOINT, params={"date>": day}, timeout=15)
        return daily_activity_count(response.json(), day) if response.status_code == 200 else None
    except (requests.RequestException, ValueError):
        return None


class JobOSQuota:
    def __init__(
        self,
        ledger: LedgerStore,
        *,
        clock: Callable[[], float] = time.monotonic,
        utc_now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ) -> None:
        self.ledger = ledger
        self.clock = clock
        self.utc_now = utc_now
        self.day = ""
        self.last_read = float("-inf")
        self.current = False
        self.count: int | None = None
        self.observed_after = ""
        with ledger._lock, ledger._conn:
            ledger._conn.execute(
                """CREATE TABLE IF NOT EXISTS job_os_quota_activity (
                    platform_day TEXT PRIMARY KEY,
                    activity_count INTEGER NOT NULL,
                    observed_after_utc TEXT NOT NULL
                )"""
            )
            ledger._conn.execute(
                """CREATE TABLE IF NOT EXISTS job_os_quota_top_up (
                    platform_day TEXT PRIMARY KEY,
                    activity_count INTEGER NOT NULL,
                    local_total INTEGER NOT NULL,
                    unobserved INTEGER NOT NULL,
                    observed_after_utc TEXT NOT NULL
                )"""
            )

    def refresh(
        self, client: Any, day: str, *, force: bool = False,
        drained_local_total: int | None = None,
    ) -> int | None:
        now = self.clock()
        self._load_day(day)
        if not force and now - self.last_read < ACTIVITY_REFRESH_SECONDS:
            return self.count if self.current else None

        self.last_read = now
        self.current = False
        started = self.utc_now()
        if current_est_platform_date(started) != day:
            return None
        count = _read_activity(client, day)
        if (
            count is None or current_est_platform_date(self.utc_now()) != day
            or (self.count is not None and count < self.count)
        ):
            return None

        # A repeated counter has not acknowledged any newer attempts.
        if self.count != count:
            self.count = count
            self.observed_after = started.isoformat()
            self._save_activity(day, count, self.observed_after)
        self.current = True
        if drained_local_total is not None:
            ledger = self.ledger
            start, end = _day_bounds(day)
            with ledger._lock, ledger._conn:
                completed, unobserved = ledger._conn.execute(
                    """SELECT COUNT(*) FILTER (WHERE status IN ('COMPLETED_QUICK', 'COMPLETED_FULL')),
                              COUNT(*) FILTER (WHERE status IN ('SUBMITTED', 'PENDING_RECONCILE'))
                       FROM sim_tasks
                    WHERE ((submitted_at_utc >= ? AND submitted_at_utc < ?)
                        OR (submitted_at_utc IS NULL AND est_platform_date = ?))""",
                    (start, end, day),
                ).fetchone()
                if count >= completed:
                    ledger._conn.execute(
                        """INSERT INTO job_os_quota_top_up VALUES (?, ?, ?, ?, ?)
                        ON CONFLICT(platform_day) DO UPDATE SET
                            activity_count=excluded.activity_count, local_total=excluded.local_total,
                            unobserved=excluded.unobserved, observed_after_utc=excluded.observed_after_utc
                        WHERE excluded.activity_count > job_os_quota_top_up.activity_count""",
                        (day, count, drained_local_total, unobserved, started.isoformat()),
                    )
        return count

    def closing_activity(self, client: Any, day: str) -> dict[str, Any]:
        self._load_day(day)
        observed = self.utc_now().isoformat()
        count = _read_activity(client, day)
        if count is None or (self.count is not None and count < self.count):
            return {}
        self._save_activity(day, count, observed)
        return {"official_activity": count, "official_activity_fresh": True,
                "official_activity_observed_at_utc": observed, "quota_source": "platform_activity"}

    def _save_activity(self, day: str, count: int, observed: str) -> None:
        ledger = self.ledger
        with ledger._lock, ledger._conn:
            ledger._conn.execute("""INSERT INTO job_os_quota_activity VALUES (?, ?, ?)
                ON CONFLICT(platform_day) DO UPDATE SET activity_count=excluded.activity_count,
                    observed_after_utc=excluded.observed_after_utc""", (day, count, observed))

    def reconcile(
        self, day: str, usage: dict[str, Any], budget: DailyStageBudget, *, offered: int = 0,
    ) -> dict[str, Any]:
        ledger = self.ledger
        self._load_day(day)
        local_total = usage["total"] + offered
        local_room = budget.daily_hard_cap - local_total
        header = usage.get("api_remaining")
        fresh = (
            self.day == day and self.current
            and self.clock() - self.last_read < ACTIVITY_REFRESH_SECONDS
        )
        room = local_room
        source = "local_fallback"
        with ledger._lock:
            if self.count is not None:
                reserved = self._attempts_since(day, self.observed_after) + offered
                activity_room = budget.daily_hard_cap - self.count - reserved
                room = min(room, activity_room)
            if fresh:
                top_up = ledger._conn.execute(
                    "SELECT activity_count, local_total, unobserved, observed_after_utc "
                    "FROM job_os_quota_top_up WHERE platform_day=?",
                    (day,),
                ).fetchone()
                if top_up is not None and header is not None and local_total >= budget.daily_hard_cap:
                    baseline_count, baseline_total, unobserved, baseline_time = top_up
                    top_up_room = budget.daily_hard_cap - baseline_count - unobserved - (local_total - baseline_total)
                    after_read = self._attempts_since(day, max(baseline_time, self.observed_after))
                    current_room = budget.daily_hard_cap - self.count - unobserved - after_read - offered
                    room = min(top_up_room, current_room)
                source = "platform_activity"
            if header is not None:
                header_row = ledger._conn.execute(
                    """WITH daily_events AS (
                        SELECT observed_at_utc, limit_val, remaining_val,
                            CASE WHEN json_valid(raw_headers_json)
                                THEN trim(json_extract(raw_headers_json, '$."x-ratelimit-remaining-day"'))
                            END AS daily,
                            CASE WHEN json_valid(raw_headers_json)
                                THEN CAST(json_extract(raw_headers_json, '$."x-ratelimit-limit-day"') AS INTEGER)
                            END AS daily_limit
                        FROM ratelimit_events
                        WHERE est_platform_date=? AND endpoint='/simulations'
                          AND http_status IN (201, 429)
                    )
                    SELECT observed_at_utc, COALESCE(NULLIF(daily_limit, 0),
                        CASE WHEN limit_val >= 1000 THEN limit_val END)
                    FROM daily_events WHERE
                        CASE WHEN daily GLOB '[0-9]*' AND daily NOT GLOB '*[^0-9]*'
                            THEN CAST(daily AS INTEGER) WHEN limit_val >= 1000 THEN remaining_val END = ?
                    ORDER BY observed_at_utc DESC LIMIT 1""",
                    (day, header),
                ).fetchone()
                floor = max(budget.daily_reserve, PLATFORM_DAILY_RESERVE)
                if header_row is None:
                    room = min(room, header - floor - offered)
                else:
                    header_at, platform_limit = header_row
                    later = self._header_reservations(day, header_at)
                    if platform_limit is None:
                        room = min(room, header - floor - later - offered)
                    else:
                        # Activity includes quota-exempt simulations. Reserve against the billed balance.
                        floor = max(floor, platform_limit - budget.daily_hard_cap)
                        room = header - floor - later - offered
                        source = "platform_daily_remaining"
        return {
            **usage,
            "local_total": usage["total"],
            "total": local_total,
            "official_activity": self.count,
            "official_activity_fresh": fresh,
            "official_activity_observed_at_utc": self.observed_after or None,
            "quota_source": source,
            "dispatch_remaining": max(0, room),
        }

    def _load_day(self, day: str) -> None:
        if self.day == day:
            return
        self.day = day
        self.last_read = float("-inf")
        self.current = False
        ledger = self.ledger
        with ledger._lock:
            row = ledger._conn.execute(
                "SELECT activity_count, observed_after_utc FROM job_os_quota_activity WHERE platform_day=?",
                (day,),
            ).fetchone()
        self.count, self.observed_after = row if row is not None else (None, "")

    def _attempts_since(self, day: str, timestamp: str) -> int:
        start, end = _day_bounds(day)
        return self.ledger._conn.execute(
            "SELECT COUNT(*) FROM sim_tasks WHERE submitted_at_utc >= ? AND submitted_at_utc < ? "
            f"AND {QUOTA_RESERVATION_SQL}",
            (max(timestamp, start), end),
        ).fetchone()[0]

    def _header_reservations(self, day: str, header_at: str) -> int:
        start, end = _day_bounds(day)
        return self.ledger._conn.execute(
            f"""SELECT COUNT(*) FROM sim_tasks
            WHERE submitted_at_utc >= ? AND submitted_at_utc < ?
              AND {QUOTA_RESERVATION_SQL}
              AND (submitted_at_utc >= ? OR status IN ('SUBMITTED', 'PENDING_RECONCILE'))""",
            (start, end, header_at),
        ).fetchone()[0]
