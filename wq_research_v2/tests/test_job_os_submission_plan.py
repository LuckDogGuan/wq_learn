import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime, time, timedelta
from functools import partial

import numpy as np
import pandas as pd
import pytest
import requests

from wq_research_v2 import job_os_submission_plan as submission
from wq_research_v2.alpha_screen_rules import QUALITY_REQUIRED
from wq_research_v2.ledger_store import LedgerStore
from wq_research_v2.sc_local import LocalSCEngine


ALPHA = "Test0001"
QUALITY = [{"name": name, "result": "PASS"} for name in sorted(QUALITY_REQUIRED | {"IS_LADDER_SHARPE"})]
QUALITY.append({"name": "MATCHES_PYRAMID", "result": "PASS", "effective": 1})
FINAL = QUALITY + [{"name": name, "result": "PASS"} for name in (
    "SELF_CORRELATION", "PROD_CORRELATION", "REGULAR_SUBMISSION",
)]


def response(payload, status=200):
    result = requests.Response()
    result.status_code = status
    result._content = json.dumps(payload).encode()
    return result


class Transport:
    def __init__(self, post_http=202, pc=.66, checks=FINAL):
        self.posts = []
        self.post_http = post_http
        self.pc = pc
        self.checks = checks
        self.alpha = {"id": ALPHA, "type": "REGULAR", "stage": "IS", "status": "UNSUBMITTED",
                      "tags": ["Useful"], "regular": {"code": "rank(field_one)"},
                      "is": {"checks": QUALITY}, "settings": {
                          "region": "EUR", "universe": "TOP1200", "delay": 1, "simulationMode": "FULL",
                      }}

    def get(self, endpoint, **kwargs):
        if endpoint.startswith("/users/self/alphas?"):
            return response({"results": [{"id": "OS000001"}]})
        if endpoint == "/users/self/alphas":
            return response({"results": [self.alpha]})
        if endpoint.endswith("/correlations/prod"):
            return response({"max": self.pc} if self.pc is not None else {})
        if endpoint.endswith("/check"):
            return response({"checks": self.checks})
        assert endpoint == f"/alphas/{ALPHA}"
        return response(self.alpha)

    def _post_planned_alpha_once(self, alpha_id):
        self.posts.append(alpha_id)
        return response({}, self.post_http)


@pytest.fixture
def planned(tmp_path, monkeypatch):
    monkeypatch.setattr(submission, "ScreenEvidence", partial(submission.ScreenEvidence, pace=0))
    monkeypatch.setattr(submission, "is_safe_check_window", lambda now: True)
    db = tmp_path / "ledger.db"
    LedgerStore(db).close()
    plan = submission.SubmissionPlan(db)
    day = (datetime.now(submission.CST) + timedelta(days=1)).date()
    plan.schedule(day, time(20), [ALPHA])
    root = tmp_path / "job_os"
    (root / "metadata").mkdir(parents=True)
    (root / "metadata/EUR.json").write_text(json.dumps({
        "region": "EUR", "universe": "TOP1200", "delay": 1, "source": "fixture",
        "fields": [{"id": "field_one", "type": "MATRIX", "dataset_id": "one", "category_id": "fundamental"}],
    }), encoding="utf-8")
    cache_path = tmp_path / "os.db"
    rng = np.random.default_rng(10)
    days = pd.bdate_range("2020-01-01", periods=500).strftime("%Y-%m-%d").tolist()
    with closing(LocalSCEngine(cache_path)) as cache:
        cache.upsert_os_alpha(alpha_id="OS000001", region="EUR", universe="TOP1200", delay=1, is_ppa=False,
                              sharpe=1.0, date_submitted=None, dates=days, pnls=np.cumsum(rng.normal(size=500)).tolist())
        cache.save_pnl(ALPHA, days, np.cumsum(rng.normal(size=500)).tolist())

    def advance(client):
        now = datetime.now(UTC)
        with closing(sqlite3.connect(db)) as connection, connection:
            connection.execute("UPDATE job_os_submission_plan SET next_at_utc=?", (now.isoformat(),))
        row = plan.next_due(now)
        if row:
            plan.advance(row, client, root, sc_cache=cache_path)
        return plan.status(day)["days"][0]["items"][0]

    return plan, advance, day


def test_date_groups_and_cancel_preserve_alpha_list(planned):
    plan, _, day = planned
    assert plan.next_due(datetime.now(UTC)) is None
    with pytest.raises(sqlite3.IntegrityError):
        plan.schedule(day, time(21), ["Test0002", ALPHA])
    assert plan.status(day)["days"][0]["count"] == 1
    plan.schedule(day, time(21), ["Test0002", "Test0003"])
    assert plan.status(day)["days"][0]["count"] == 3
    assert plan.cancel("Test0003")["days"][0]["states"] == {"QUEUED": 2, "CANCELLED": 1}


def test_post_once_and_record_real_platform_readback(planned):
    plan, advance, _ = planned
    client = Transport()
    assert advance(client)["state"] == "ACCEPTED"
    assert plan.awaiting_readback()
    assert advance(client)["state"] == "ACCEPTED"
    client.alpha.update(status="ACTIVE", dateSubmitted="2026-12-15T20:02:00+08:00")
    item = advance(client)
    assert item["state"] == "SUBMITTED"
    assert item["evidence"]["dateSubmitted"] == client.alpha["dateSubmitted"]
    assert advance(client)["state"] == "SUBMITTED"
    assert client.posts == [ALPHA]


def test_ambiguous_post_is_reconciled_without_resending(planned):
    plan, advance, day = planned
    client = Transport(post_http=503)
    assert advance(client)["state"] == "POST_STARTED"
    assert advance(client)["state"] == "UNOBSERVED"
    assert advance(client)["state"] == "UNOBSERVED"
    with pytest.raises(sqlite3.IntegrityError):
        plan.schedule(day, time(21), [ALPHA])
    assert client.posts == [ALPHA]


@pytest.mark.parametrize(("pc", "checks", "expected"), [
    (.70, FINAL, "BLOCKED"), (None, FINAL, "QUEUED"), (.66, [], "QUEUED"),
    (.66, [*FINAL, {"name": "DATA_DIVERSITY", "result": "PENDING"}], "QUEUED"),
])
def test_failed_or_unobserved_final_gate_does_not_post(planned, pc, checks, expected):
    _, advance, _ = planned
    client = Transport(pc=pc, checks=checks)
    assert advance(client)["state"] == expected
    assert client.posts == []
