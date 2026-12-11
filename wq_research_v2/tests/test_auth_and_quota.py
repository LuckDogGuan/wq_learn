"""Offline tests for BrainAuthSession (10m refresh, 10s reconnect, /submit block) & QuotaTracker (EST DST, 429)."""
from __future__ import annotations

import datetime
from email.utils import format_datetime
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from wq_research_v2.auth_session import BiometricsRequiredError, BrainAuthSession
from wq_research_v2.ledger_store import LedgerStore
from wq_research_v2.quota_tracker import QuotaTracker, current_est_platform_date, extract_ratelimit_headers


class _FakeResp:
    def __init__(self, status_code: int = 200, headers: dict | None = None, text: str = "{}") -> None:
        self.status_code = status_code
        self.headers = headers or {}
        self.text = text

    def json(self):
        import json
        return json.loads(self.text)


def test_est_dst_boundary_beijing_1300_winter_and_1200_summer() -> None:
    # Winter EST (UTC-5): 2026-11-25 12:59 CST (04:59 UTC) -> 2026-11-24 EST
    bj_winter_before = datetime.datetime(2026, 11, 25, 4, 59, tzinfo=datetime.timezone.utc)
    bj_winter_after = datetime.datetime(2026, 11, 25, 5, 1, tzinfo=datetime.timezone.utc)
    assert current_est_platform_date(bj_winter_before) == "2026-11-24"
    assert current_est_platform_date(bj_winter_after) == "2026-11-25"

    # Summer EDT (UTC-4): 2026-07-15 11:59 CST (03:59 UTC) -> 2026-07-14 EDT
    bj_summer_before = datetime.datetime(2026, 7, 15, 3, 59, tzinfo=datetime.timezone.utc)
    bj_summer_after = datetime.datetime(2026, 7, 15, 4, 1, tzinfo=datetime.timezone.utc)
    assert current_est_platform_date(bj_summer_before) == "2026-07-14"
    assert current_est_platform_date(bj_summer_after) == "2026-07-15"


def test_quota_tracker_records_headers_and_share_core_429_backoff(tmp_path: Path) -> None:
    ledger = LedgerStore(tmp_path / "ledger.db")
    sleeps: list[float] = []
    now = [100.0]

    def sleep(seconds):
        sleeps.append(seconds)
        now[0] += seconds

    qt = QuotaTracker(ledger, clock=lambda: now[0], sleeper=sleep)

    # Normal 201 captures limit/remaining/reset
    snap1 = qt.observe_response(
        "/simulations",
        _FakeResp(201, {"X-Ratelimit-Limit": "5000", "X-Ratelimit-Remaining": "4992", "X-Ratelimit-Reset": "3600"}),
    )
    assert snap1.limit_val == 5000
    assert snap1.remaining_val == 4992

    # 429 with X-RateLimit-Reset (no Retry-After) respects reset
    snap2 = qt.observe_response("/simulations", _FakeResp(429, {"X-RateLimit-Reset": "12"}))
    assert snap2.http_status == 429
    waited = qt.wait_if_circuit_open()
    assert waited == pytest.approx(12.0, abs=0.1)
    assert sleeps and sleeps[-1] == pytest.approx(12.0, abs=0.1)

    qt.observe_response("/simulations/running-batch", _FakeResp(200))
    qt.observe_response("/simulations", _FakeResp(429))
    assert qt.wait_if_circuit_open() == 30.0
    qt.observe_response("/simulations", _FakeResp(201))
    qt.observe_response("/simulations", _FakeResp(429))
    assert qt.wait_if_circuit_open() == 10.0
    ledger.close()


def test_sim_post_wait_honors_long_platform_hints_and_grows_without_headers():
    now = datetime.datetime(2026, 12, 11, 5, 0, tzinfo=datetime.timezone.utc)
    retry_at = format_datetime(now + datetime.timedelta(seconds=420), usegmt=True)
    qt = QuotaTracker()
    for headers in ({"Retry-After": "420", "X-RateLimit-Reset": "60"}, {"Retry-After": retry_at}):
        hint = extract_ratelimit_headers("/simulations", 429, headers, now_utc=now)
        assert qt.compute_wait_seconds(hint) == 420.0
    no_hint = extract_ratelimit_headers("/simulations", 429, {}, now_utc=now)
    assert [qt.compute_wait_seconds(no_hint, attempt) for attempt in range(6)] == [10, 30, 60, 120, 240, 240]


def test_cooldown_rechecks_new_wait_and_yields_to_a_stop():
    now = [0.0]

    def sleep(seconds):
        now[0] += seconds
        if now[0] == 10.0:
            qt.observe_response("/simulations", _FakeResp(429))

    qt = QuotaTracker(clock=lambda: now[0], sleeper=sleep)
    qt.observe_response("/simulations", _FakeResp(429))
    assert qt.wait_if_circuit_open(should_stop=lambda: now[0] >= 10) == 10.0
    assert qt.wait_if_circuit_open() == 30.0


def test_progress_query_keeps_its_own_retry_after_during_simulation_post_backoff():
    now = [0.0]

    def sleep(seconds):
        now[0] += seconds

    qt = QuotaTracker(clock=lambda: now[0], sleeper=sleep)
    qt.observe_response("/simulations", _FakeResp(429, {"Retry-After": "240"}))
    qt.observe_response("/simulations/running-batch", _FakeResp(429, {"Retry-After": "5"}))
    assert qt.wait_if_circuit_open(simulation_post=False) == 5.0
    assert qt.wait_if_circuit_open() == 235.0


def test_auth_session_blocks_submit_and_unconfirmed_patch_and_handles_biometrics() -> None:
    fake_sess = MagicMock()
    fake_sess.cookies = {}
    fake_sess.post.return_value = _FakeResp(201)
    fake_sess.request.return_value = _FakeResp(200)

    auth = BrainAuthSession(session_factory=lambda: fake_sess)
    auth._username = "user@example.com"
    auth._password = "redacted"

    with pytest.raises(PermissionError, match="Formal Alpha Submission"):
        auth.post("/alphas/ABC123/submit")

    with pytest.raises(PermissionError, match="explicit_user_confirmed"):
        auth.patch("/alphas/ABC123", json={"tags": ["test"]})

    # Biometrics persona pause
    fake_sess.post.return_value = _FakeResp(401, {"WWW-Authenticate": "persona"})
    with pytest.raises(BiometricsRequiredError):
        auth.authenticate(force=True)
    assert auth.paused_needs_biometrics is True
    auth.close()
