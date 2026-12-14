from contextlib import closing
from datetime import datetime, timedelta, timezone
import json

import pytest
import requests

from wq_research_v2.daemon_ra_runner import _job_os_usage
from wq_research_v2.job_os_manager import DailyStageBudget
from wq_research_v2.job_os_quota import ACTIVITY_ENDPOINT, JobOSQuota, daily_activity_count
from wq_research_v2.ledger_store import LedgerStore
from wq_research_v2.sim_runner import SimRunner


DAY = "2026-12-04"
AT = datetime(2026, 12, 4, 23, 59, tzinfo=timezone.utc)
BUDGET = DailyStageBudget()


def activity(rows):
    return {
        "type": "DAILY",
        "current": {"start": "2026-12-01", "end": "2026-12-31", "value": 12000},
        "records": {
            "schema": {"name": "simulations", "properties": [
                {"name": "date", "type": "date"}, {"name": "value", "type": "integer"},
            ]},
            "records": rows,
        },
    }


class ActivityClient:
    def __init__(self, rows):
        self.rows = rows
        self.requests = []

    def get(self, endpoint, **kwargs):
        self.requests.append((endpoint, kwargs))
        response = requests.Response()
        response.status_code = 200
        response._content = json.dumps(activity(self.rows)).encode()
        return response


def quota_at(ledger, elapsed):
    return JobOSQuota(ledger, clock=lambda: elapsed[0], utc_now=lambda: AT + timedelta(seconds=elapsed[0]))


def test_rollover_receipt_reads_closed_day_without_feeding_todays_budget(tmp_path):
    with_client = ActivityClient([[DAY, 3999], ["2026-12-05", 15]])
    ledger = LedgerStore(tmp_path / "ledger.db")
    elapsed = [0]
    quota = quota_at(ledger, elapsed)
    assert quota.refresh(with_client, DAY) == 3999
    elapsed[0] = 6 * 3600
    with_client.rows[0][1] = 4001
    closed = quota.closing_activity(with_client, DAY)
    assert closed["official_activity_fresh"] and closed["official_activity"] == 4001
    assert quota.refresh(with_client, "2026-12-05") == 15
    assert quota.reconcile("2026-12-05", {"total": 15}, BUDGET)["official_activity"] == 15
    with_client.rows[0][1] = 4000
    assert quota.closing_activity(with_client, DAY) == {}
    ledger.close()


def submit_attempt(ledger, name, at, status="COMPLETED_QUICK", reason=None):
    runner = SimRunner(None, ledger, None)
    _, tasks, _ = runner.prepare_batch_tasks(
        {"batch_id": name, "region": "USA", "universe": "TOP3000",
         "items": [{"expression": f"rank({name})", "source_side": "ADMIN_ORIGINAL"}]},
        simulation_mode="QUICK",
    )
    ledger.upsert_sim_task({
        **tasks[0], "status": status, "submitted_at_utc": at.isoformat(), "error_reason": reason,
    })


@pytest.mark.parametrize(("official", "header", "room"), [
    (3999, 1001, 801),
    (3903, 1097, 897),
    (3903, 1001, 801),
    (3903, 200, 0),
    (3903, None, 0),
    (4800, 1001, 0),
])
def test_drained_local_cap_uses_official_deficit_and_daily_floor(tmp_path, official, header, room):
    ledger = LedgerStore(tmp_path / "ledger.db")
    quota = quota_at(ledger, [0])
    client = ActivityClient([["2026-12-03", 5000], [DAY, official]])
    local = {"total": 4800, "api_remaining": header}
    assert quota.refresh(client, DAY) == official
    assert quota.reconcile(DAY, local, BUDGET)["dispatch_remaining"] == 0
    assert quota.refresh(client, DAY, force=True, drained_local_total=4800) == official
    result = quota.reconcile(DAY, local, BUDGET)
    assert result["dispatch_remaining"] == room
    assert result["local_total"] == 4800
    assert client.requests[0] == (ACTIVITY_ENDPOINT, {"params": {"date>": DAY}, "timeout": 15})
    ledger.close()


def test_old_and_unmatched_attempts_guard_top_up_through_restart(tmp_path):
    elapsed = [0]
    ledger = LedgerStore(tmp_path / "ledger.db")
    quota = quota_at(ledger, elapsed)
    client = ActivityClient([[DAY, 3999]])
    submit_attempt(ledger, "unknown", AT - timedelta(seconds=2), "PENDING_RECONCILE")
    submit_attempt(ledger, "rejected", AT - timedelta(seconds=1), "RESULTS_UNOBSERVED",
                   "Unobserved after 1 reconcile: POST HTTP 429")
    local = {"total": 4800, "api_remaining": 1001}
    quota.refresh(client, DAY, force=True, drained_local_total=4800)
    assert quota.reconcile(DAY, local, BUDGET)["dispatch_remaining"] == 800
    assert quota.reconcile(DAY, local, BUDGET, offered=8)["dispatch_remaining"] == 792
    submit_attempt(ledger, "new", AT + timedelta(seconds=1))
    elapsed[0] = 2
    local["total"] += 1
    ledger.close()

    ledger = LedgerStore(tmp_path / "ledger.db")
    quota = quota_at(ledger, elapsed)
    assert quota.reconcile(DAY, local, BUDGET)["dispatch_remaining"] == 0
    quota.refresh(client, DAY, force=True, drained_local_total=local["total"])
    assert quota.reconcile(DAY, local, BUDGET)["dispatch_remaining"] == 799
    elapsed[0] = 303
    assert quota.reconcile(DAY, local, BUDGET)["dispatch_remaining"] == 0
    ledger.close()


def test_drained_top_up_reopens_after_platform_counter_advances(tmp_path):
    ledger = LedgerStore(tmp_path / "ledger.db")
    elapsed = [0]
    quota = quota_at(ledger, elapsed)
    client = ActivityClient([[DAY, 4680]])
    local = {"total": 4800, "api_remaining": 412}
    quota.refresh(client, DAY, force=True, drained_local_total=local["total"])
    assert quota.reconcile(DAY, local, BUDGET)["dispatch_remaining"] == 120

    for index in range(120):
        status = "COMPLETED_QUICK" if index < 88 else "RESULTS_UNOBSERVED"
        submit_attempt(ledger, f"topup_{index}", AT + timedelta(seconds=1), status)
    local = {"total": 4920, "api_remaining": 304}
    elapsed[0] = 300
    quota.refresh(client, DAY, force=True, drained_local_total=local["total"])
    assert quota.reconcile(DAY, local, BUDGET)["dispatch_remaining"] == 0

    client.rows[0][1] = 4784
    assert quota.refresh(client, DAY, force=True) == 4784
    assert quota.reconcile(DAY, local, BUDGET)["dispatch_remaining"] == 0
    quota.refresh(client, DAY, force=True, drained_local_total=local["total"])
    assert quota.reconcile(DAY, local, BUDGET)["dispatch_remaining"] == 16
    assert quota.reconcile(DAY, {**local, "api_remaining": 206}, BUDGET)["dispatch_remaining"] == 6
    assert quota.reconcile(DAY, local, BUDGET, offered=16)["dispatch_remaining"] == 0
    ledger.close()


def test_historical_attempt_gap_allows_fresh_work_without_reopening_attempts(tmp_path):
    ledger = LedgerStore(tmp_path / "ledger.db")
    quota = quota_at(ledger, [0])
    count_by_status = {"COMPLETED_QUICK": 3903, "RESULTS_UNOBSERVED": 801, "SUBMITTED": 96}
    for status, count in count_by_status.items():
        submit_attempt(ledger, status, AT - timedelta(minutes=1), status)
        with ledger._conn:
            ledger._conn.executemany(
                """INSERT INTO sim_tasks (
                    task_id, batch_id, payload_fingerprint, canonical_dedup_key, source_side,
                    queue_type, region, universe, delay, simulation_mode, expression, settings_json,
                    status, submitted_at_utc, est_platform_date
                )
                SELECT ?, batch_id, ?, ?, source_side, queue_type, region, universe, delay,
                    simulation_mode, expression, settings_json, status, submitted_at_utc, est_platform_date
                FROM sim_tasks WHERE batch_id = ? ORDER BY rowid LIMIT 1""",
                [(f"{status}_{index}", f"fingerprint-{status}-{index}", f"dedup-{status}-{index}", status)
                 for index in range(count - 1)],
            )
    local = {"total": sum(count_by_status.values()), "api_remaining": 1025}
    quota.refresh(ActivityClient([[DAY, 3902]]), DAY, force=True, drained_local_total=local["total"])
    assert quota.reconcile(DAY, local, BUDGET)["dispatch_remaining"] == 0
    quota.refresh(ActivityClient([[DAY, 3999]]), DAY, force=True, drained_local_total=local["total"])
    result = quota.reconcile(DAY, local, BUDGET)
    assert result["official_activity"] == 3999
    assert result["dispatch_remaining"] == 705
    assert quota.reconcile(DAY, local, BUDGET, offered=8)["dispatch_remaining"] == 697
    assert dict(ledger._conn.execute("SELECT status, COUNT(*) FROM sim_tasks GROUP BY status")) == count_by_status
    ledger.close()


def test_activity_cadence_and_regression_remain_conservative(tmp_path):
    elapsed = [0]
    ledger = LedgerStore(tmp_path / "ledger.db")
    quota = quota_at(ledger, elapsed)
    client = ActivityClient([[DAY, 4792]])
    local = {"total": 4500, "api_remaining": 500}
    assert quota.refresh(client, DAY) == 4792
    submit_attempt(ledger, "afterpoll", AT + timedelta(seconds=1))
    assert quota.reconcile(DAY, local, BUDGET, offered=2)["dispatch_remaining"] == 5
    elapsed[0] = 299
    assert quota.refresh(client, DAY) == 4792
    assert len(client.requests) == 1
    elapsed[0] = 300
    client.rows = [[DAY, 4000]]
    assert quota.refresh(client, DAY) is None
    assert not quota.reconcile(DAY, local, BUDGET)["official_activity_fresh"]
    assert quota.reconcile(DAY, local, BUDGET)["dispatch_remaining"] == 7
    ledger.close()


def test_header_floor_carries_attempts_newer_than_header_and_open_posts(tmp_path):
    ledger = LedgerStore(tmp_path / "ledger.db")
    quota = quota_at(ledger, [10])
    ledger.record_ratelimit_event(
        observed_at_utc=AT.isoformat(), est_platform_date=DAY, endpoint="/simulations",
        http_status=201, limit_val=8, remaining_val=6, reset_val=None, retry_after_val=None,
        wait_applied_sec=0, raw_headers_json='{"x-ratelimit-remaining-day": "205"}',
    )
    submit_attempt(ledger, "openbeforeheader", AT - timedelta(seconds=1), "SUBMITTED")
    submit_attempt(ledger, "acceptedbeforeheader", AT - timedelta(seconds=2))
    submit_attempt(ledger, "afterheader", AT + timedelta(seconds=1))
    submit_attempt(ledger, "rejected", AT + timedelta(seconds=2), "RESULTS_UNOBSERVED",
                   "Unobserved after 1 reconcile: POST HTTP 429")
    local = _job_os_usage(ledger, DAY)
    assert local["total"] == 3
    assert quota.reconcile(DAY, local, BUDGET, offered=1)["dispatch_remaining"] == 2
    ledger.close()


@pytest.mark.parametrize(("limit", "remaining", "expected"), [(5000, 4329, 4126), (5000, 203, 0), (6000, 4329, 3126)])
def test_verified_daily_header_can_dispatch_past_total_activity_target(tmp_path, limit, remaining, expected):
    with closing(LedgerStore(tmp_path / "ledger.db")) as ledger:
        quota = quota_at(ledger, [10])
        quota.refresh(ActivityClient([[DAY, 4800]]), DAY, force=True, drained_local_total=4844)
        ledger.record_ratelimit_event(
            observed_at_utc=AT.isoformat(), est_platform_date=DAY, endpoint="/simulations",
            http_status=201, limit_val=limit, remaining_val=remaining, reset_val=None,
            retry_after_val=None, wait_applied_sec=0, raw_headers_json="{}",
        )
        submit_attempt(ledger, "accepted_after_header", AT + timedelta(seconds=1))

        usage = quota.reconcile(DAY, {"total": 4844, "api_remaining": remaining}, BUDGET, offered=2)

        assert usage["official_activity"] == 4800
        assert usage["dispatch_remaining"] == expected
        assert usage["quota_source"] == "platform_daily_remaining"
        assert BUDGET.dispatch_allowance("S12", usage, {"S12"}) == expected


def test_activity_counts_only_accepted_or_ambiguous_posts(tmp_path):
    with closing(LedgerStore(tmp_path / "ledger.db")) as ledger:
        quota = quota_at(ledger, [0])
        quota.refresh(ActivityClient([[DAY, 4798]]), DAY)
        submit_attempt(ledger, "unknown", AT + timedelta(seconds=1), "RESULTS_UNOBSERVED", "Missing Location header")
        submit_attempt(ledger, "rejected", AT + timedelta(seconds=2), "RESULTS_UNOBSERVED",
                       "Unobserved after 1 reconcile: POST HTTP 429")
        assert quota.reconcile(DAY, _job_os_usage(ledger, DAY), BUDGET)["dispatch_remaining"] == 1


@pytest.mark.parametrize("rows", [
    [["2026-12-03", 3999]], [[DAY, True]], [[DAY, -1]], [[DAY, "3999"]],
    [[DAY, 3999], [DAY, 3903]], [],
])
def test_missing_or_malformed_current_day_record_is_not_zero(rows):
    assert daily_activity_count(activity(rows), DAY) is None


@pytest.mark.parametrize(("day", "utc_hour"), [("2026-07-15", 4), ("2026-12-05", 5)])
def test_activity_snapshot_spanning_dst_aware_rollover_is_discarded(tmp_path, day, utc_hour):
    ledger = LedgerStore(tmp_path / "ledger.db")
    midnight = datetime.fromisoformat(day).replace(tzinfo=timezone.utc, hour=utc_hour)
    before = midnight - timedelta(seconds=1)
    before_day = (before.date() - timedelta(days=1)).isoformat()
    times = iter((before, midnight))
    quota = JobOSQuota(ledger, utc_now=lambda: next(times))
    client = ActivityClient([[before_day, 4799], [day, 1]])
    assert quota.refresh(client, before_day) is None
    assert len(client.requests) == 1
    result = quota.reconcile(day, {"total": 0, "api_remaining": None}, BUDGET)
    assert result["official_activity"] is None
    assert result["dispatch_remaining"] == 4800
    ledger.close()
