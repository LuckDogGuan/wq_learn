import json
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from functools import partial

import numpy as np
import pandas as pd
import pytest
import requests

from wq_research_v2 import job_os_daily_final as final
from wq_research_v2.alpha_screen_rules import QUALITY_REQUIRED, Decision
from wq_research_v2.alpha_screen_store import ScreenStore
from wq_research_v2.job_os_manager import JobOSManager
from wq_research_v2.ledger_store import LedgerStore
from wq_research_v2.sc_local import LocalSCEngine
from wq_research_v2.tagger import format_sc_pc_alias

DAY = "2026-12-05"
SETTINGS = {"region": "EUR", "universe": "TOP1200", "delay": 1, "maxTrade": "ON", "simulationMode": "FULL"}
CHECKS = [{"name": name, "result": "PASS"} for name in sorted(QUALITY_REQUIRED | {"IS_LADDER_SHARPE"})]
CHECKS.append({"name": "MATCHES_PYRAMID", "result": "PASS", "effective": 1})


def response(payload, code=200):
    resp = requests.Response()
    resp.status_code = code
    resp._content = json.dumps(payload).encode()
    return resp


class Transport:
    def __init__(self):
        self.calls = []
        self.details = {}
        self.pc = {}
        self.histograms = {}
        self.empty_checks = set()
        self.computing_checks = set()
        self.pending_diversity = set()
        self.fail_readback = set()

    def candidate(self, aid, margin, pc):
        self.pc[aid] = pc
        self.details[aid] = {"id": aid, "status": "UNSUBMITTED", "type": "REGULAR", "settings": SETTINGS,
                             "tags": ["mine", "ATOM_Useful", "PPA_Useful"], "is": {"margin": margin},
                             "regular": {"code": "rank(field_one)"}}

    def get(self, endpoint, **kwargs):
        self.calls.append(("GET", endpoint))
        if endpoint.startswith("/users/self/alphas?"):
            return response({"results": [{"id": "os"}]})
        if endpoint == "/users/self/alphas":
            return response({"results": [row for row in self.details.values() if "Useful" in row["tags"]]})
        _, _, aid, *suffix = endpoint.split("/")
        if suffix == ["correlations", "prod"]:
            return response({} if self.pc[aid] is None else {"max": self.pc[aid], "records": self.histograms.get(aid)})
        if suffix == ["check"]:
            if aid in self.empty_checks:
                return response({})
            if aid in self.computing_checks:
                self.computing_checks.remove(aid)
                pending = response({})
                pending.headers["Retry-After"] = "1"
                return pending
            checks = CHECKS + [{"name": name, "result": "PASS"} for name in (
                "SELF_CORRELATION", "PROD_CORRELATION", "REGULAR_SUBMISSION")]
            if aid in self.pending_diversity:
                checks.append({"name": "DATA_DIVERSITY", "result": "PENDING"})
            return response({"is": {"checks": checks}})
        return response({} if aid in self.fail_readback else self.details[aid])

    def patch(self, endpoint, *, json, explicit_user_confirmed, **kwargs):
        assert explicit_user_confirmed
        self.calls.append(("PATCH", endpoint))
        aid = endpoint.rsplit("/", 1)[-1]
        self.details[aid].update(json)
        if aid == "unknown":
            self.fail_readback.add(aid)
        return response({})


@pytest.fixture
def screening(tmp_path, monkeypatch):
    monkeypatch.setattr(final, "ScreenEvidence", partial(final.ScreenEvidence, pace=0))
    path = tmp_path / "ledger.db"
    cache_path = tmp_path / "os.db"
    root = tmp_path / "job_os"
    (root / "metadata").mkdir(parents=True)
    (root / "metadata/EUR.json").write_text(json.dumps({
        "region": "EUR", "universe": "TOP1200", "delay": 1, "source": "fixture",
        "fields": [{"id": "field_one", "type": "MATRIX", "dataset_id": "one", "category_id": "fundamental"}],
    }), encoding="utf-8")
    ledger = LedgerStore(path)
    manager = JobOSManager(path)
    spec = root / "JOB-1.json"
    spec.write_text(json.dumps({
        "batch_id": "JOB-1", "queue_type": "NORMAL", "region": "EUR", "universe": "TOP1200",
        "settings": SETTINGS, "simulation_mode": "FULL", "items": [{"expression": "rank(field_one)"}],
    }), encoding="utf-8")
    manager.enqueue_job("JOB", "managed", "EUR", "TOP1200", "S34", "FULL", "JOB-", 1, spec_paths=[spec])
    for batch in ("JOB-1", "UNMANAGED"):
        ledger.create_batch(batch, hypothesis_id=None, queue_type="NORMAL", source_side="ADMIN_ORIGINAL",
                            region="EUR", universe="TOP1200", delay=1, simulation_mode="FULL", slots_required=1)
    days = pd.bdate_range("2020-01-01", periods=500).strftime("%Y-%m-%d").tolist()
    rng = np.random.default_rng(10)
    with closing(LocalSCEngine(cache_path)) as cache:
        cache.upsert_os_alpha(alpha_id="os", region="EUR", universe="TOP1200", delay=1, is_ppa=False,
                              sharpe=1.0, date_submitted=None, dates=days, pnls=np.cumsum(rng.normal(size=500)).tolist())
    transport = Transport()

    def add(aid, margin, *, pc=.69, day=DAY, effective=1, batch="JOB-1", return_seed=31, settings=SETTINGS):
        checks = [*CHECKS[:-1], {**CHECKS[-1], "effective": effective}]
        ledger.upsert_sim_task({
            "task_id": aid, "batch_id": batch, "region": "EUR", "universe": "TOP1200", "delay": 1,
            "queue_type": "NORMAL", "source_side": "ADMIN_ORIGINAL", "simulation_mode": "FULL",
            "status": "COMPLETED_FULL", "payload_fingerprint": aid, "canonical_dedup_key": aid,
            "expression": "rank(field_one)", "settings_json": json.dumps(settings), "checks_json": json.dumps(checks),
            "alpha_id": aid, "margin": margin, "completed_at_utc": f"{day}T18:20:00+00:00",
        })
        with closing(LocalSCEngine(cache_path)) as cache:
            returns = np.random.default_rng(return_seed).normal(size=500)
            cache.save_pnl(aid, days, np.cumsum(returns).tolist())
        transport.candidate(aid, margin, pc)

    def run(day=DAY):
        return final.run_daily_final(transport, root, ledger, date.fromisoformat(day),
                                     datetime.now(timezone.utc) + timedelta(minutes=2), sc_cache=cache_path)

    yield add, run, transport, root, ledger
    ledger.close()


def test_cold_start_captures_only_enabled_managed_full_days_without_pc_queue(screening):
    add, _, client, root, ledger = screening
    add("before_enable", .004, day="2026-12-02")
    final.enable_daily_final_capture(ledger, "2026-12-03")
    add("first_enabled", .003, day="2026-12-03")
    add("missed_closeout", .004, day="2026-12-04")
    add("external", .005, day="2026-12-04", batch="UNMANAGED")

    # A new connection after an outage can recover without an in-memory previous day.
    final.enable_daily_final_capture(ledger.db_path, DAY)
    assert final.has_work(root, ledger.db_path, DAY)
    assert final.has_work(root, ledger.db_path, DAY)
    with closing(final._connect(ledger.db_path)) as db:
        assert [tuple(row) for row in db.execute("SELECT ny_day, alpha_id FROM job_os_daily_final ORDER BY alpha_id")] == [
            (DAY, "first_enabled"), (DAY, "missed_closeout"),
        ]
        assert tuple(db.execute("SELECT first_ny_day,captured_ny_day FROM job_os_daily_capture_boundary").fetchone()) == (
            "2026-12-03", DAY,
        )
    assert client.calls == []


def test_daily_final_waits_when_official_data_diversity_is_pending(screening):
    add, run, client, _, _ = screening
    add("diversity", .004)
    client.pending_diversity.add("diversity")

    result = run()

    assert result["states"] == {"PENDING_FINAL": 1}
    assert ("GET", "/alphas/diversity/check") in client.calls
    assert ("PATCH", "/alphas/diversity") not in client.calls


def test_local_precheck_closes_only_proven_blocks_and_honors_deadline(screening):
    add, _, client, root, ledger = screening
    add("pyramid", .003, effective=0)
    add("failed", .004)
    add("unknown", .005)
    with ledger._conn:
        failed = [{**item, "result": "FAIL"} if item["name"] in {"LOW_FITNESS", "LOW_SHARPE"} else item for item in CHECKS]
        ledger._conn.execute("UPDATE sim_tasks SET checks_json=? WHERE task_id='failed'", (json.dumps(failed),))
        ledger._conn.execute("UPDATE sim_tasks SET checks_json='[]' WHERE task_id='unknown'")
    now = datetime.now(timezone.utc)
    future = now + timedelta(minutes=2)
    assert final.run_daily_final(None, root, ledger, DAY, future)["states"] == {"QUEUED": 3}
    assert final.run_daily_final(None, root, ledger, DAY, now, local_precheck=True)["states"] == {"QUEUED": 3}
    result = final.run_daily_final(None, root, ledger, DAY, future, local_precheck=True)
    assert result["states"] == {"PYRAMID_BLOCKED": 1, "RA_BLOCKED": 1, "QUEUED": 1}
    assert result["processed"] == 2 and result["reasons"] == {"LOW_FITNESS": 1, "LOW_SHARPE": 1}
    repeated = final.run_daily_final(None, root, ledger, DAY, future, local_precheck=True)
    assert repeated["processed"] == 0 and repeated["reasons"] == result["reasons"]
    assert client.calls == []


def test_daily_final_reuses_fresh_managed_pc_but_still_runs_normal_check(screening):
    add, run, client, _, ledger = screening
    add("refreshed", .004, settings={**SETTINGS, "testPeriod": "P0Y0M"})
    client.computing_checks.add("refreshed")
    with closing(ScreenStore(ledger.db_path)) as store, store.db:
        store.db.execute("INSERT INTO screen_reads VALUES (?,?,?,?,?,?,?,?,?)", (
            "refreshed", "pc", "OK", '{"max": 0.61}', "jobos-pc:request", 1, 200,
            datetime.now(timezone.utc).isoformat(), None,
        ))
    assert run()["states"] == {"READY": 1}
    assert ("GET", "/alphas/refreshed/correlations/prod") not in client.calls
    assert client.calls.count(("GET", "/alphas/refreshed/check")) == 2
    with closing(final._connect(ledger.db_path)) as db:
        proof = json.loads(db.execute("SELECT evidence_json FROM job_os_daily_final").fetchone()[0])
    assert proof["pc"] == .61
    assert proof["pc_source"] == "MANAGED_PC_REFRESH"


def test_managed_candidates_require_pc_then_one_check_and_preserve_tags(screening):
    add, run, client, root, ledger = screening
    assert not final.has_work(root, ledger, DAY)
    assert run()["state"] == "DONE"
    assert client.calls == []
    add("rescue", .002, pc=.70, return_seed=55)
    client.histograms["rescue"] = [[0.6, 0.7, 20], [0.7, 0.8, 10], [0.8, 0.9, 0]]
    add("ready", .003)
    add("pyramid_zero", .004, effective=0)
    add("unmanaged", .005, batch="UNMANAGED")
    assert final.has_work(root, ledger, DAY)
    result = run()
    assert result["states"] == {"PC_RESCUE": 1, "PYRAMID_BLOCKED": 1, "READY": 1}
    for aid in ("ready", "rescue"):
        calls = [event for event in client.calls if event[1].startswith(f"/alphas/{aid}")]
        pc, check, patch = (calls.index(event) for event in (
            ("GET", f"/alphas/{aid}/correlations/prod"), ("GET", f"/alphas/{aid}/check"), ("PATCH", f"/alphas/{aid}")))
        assert pc < check < patch
        assert {"mine", "ATOM_Useful", "PPA_Useful", "RA_CAT_FUNDAMENTAL"} <= set(client.details[aid]["tags"])
    assert {"SC_PASS", "RA_PC_RESCUE"} <= set(client.details["rescue"]["tags"])
    assert {"Useful", "RA_READY"} <= set(client.details["ready"]["tags"])
    with closing(final._connect(ledger)) as db:
        verdicts = dict(db.execute("SELECT alpha_id,json_extract(evidence_json,'$.rescue_eligible') FROM job_os_daily_final"))
    assert verdicts == {"ready": 0, "rescue": 1, "pyramid_zero": None}
    assert not final.has_work(root, ledger, DAY)


def test_numeric_pc_and_clear_patch_readback_are_required(screening):
    add, run, client, _, _ = screening
    add("unknown", .003, pc=None)
    add("later", .002)
    assert run()["states"] == {"PENDING_PC": 1, "QUEUED": 1}
    assert all(event[0] != "PATCH" and not event[1].endswith("/check") for event in client.calls)
    client.calls.clear()
    assert run()["state"] == "PENDING"
    assert client.calls == []


def test_unverified_patch_reconciles_without_dispatching_again(screening):
    add, run, client, _, _ = screening
    add("unknown", .003)
    assert run()["states"] == {"PENDING_READBACK": 1}
    assert run()["states"] == {"READBACK_UNOBSERVED": 1}
    client.fail_readback.clear()
    assert run("2026-12-06")["states"] == {"READY": 1}
    assert client.calls.count(("PATCH", "/alphas/unknown")) == 1
    assert client.calls.count(("GET", "/alphas/unknown/check")) == 1


def test_invalid_pc_reaches_bounded_limit_and_next_candidate_runs(screening):
    add, run, client, _, ledger = screening
    add("invalid", .003, pc=-1.1)
    add("later", .002)
    assert run()["states"] == {"PENDING_PC": 1, "QUEUED": 1}
    with closing(final._connect(ledger)) as db, db:
        db.execute("""UPDATE job_os_daily_final SET evidence_json=json_set(evidence_json,
            '$.pc_attempts', ?, '$.pc_eligible_after', '2000-01-01T00:00:00+00:00') WHERE alpha_id='invalid'""",
            (final.PC_READ_MAX_ATTEMPTS - 1,))
    assert run()["states"] == {"PC_UNOBSERVED": 1, "READY": 1}
    assert ("GET", "/alphas/invalid/check") not in client.calls
    assert ("PATCH", "/alphas/later") in client.calls


def test_same_cluster_incumbent_changes_only_after_new_winner_is_verified(screening):
    add, run, client, _, _ = screening
    add("old", .002)
    assert run()["states"] == {"READY": 1}
    add("new", .004, day="2026-12-06")
    assert run("2026-12-06")["states"] == {"CLUSTER_RESERVE": 1, "READY": 1}
    winner_patch = client.calls.index(("PATCH", "/alphas/new"))
    winner_readback = client.calls.index(("GET", "/alphas/new"), winner_patch + 1)
    assert winner_patch < winner_readback < max(i for i, e in enumerate(client.calls) if e == ("PATCH", "/alphas/old"))
    assert {"SC_PASS", "RA_CLUSTER_RESERVE"} <= set(client.details["old"]["tags"])
    assert "Useful" not in client.details["old"]["tags"]


def test_unobserved_check_is_single_attempt_and_missing_material_settings_prevent_pc(screening):
    add, run, client, _, _ = screening
    add("empty_check", .003)
    client.empty_checks.add("empty_check")
    add("incomplete_settings", .002)
    client.details["incomplete_settings"]["settings"] = {key: value for key, value in SETTINGS.items() if key != "maxTrade"}
    add("omitted_nonzero_period", .001, settings={**SETTINGS, "testPeriod": "P1Y0M"})
    assert run()["states"] == {"PENDING_CHECK": 1, "PENDING_INPUT": 2}
    assert run()["states"] == {"PENDING_CHECK": 1, "PENDING_INPUT": 2}
    assert client.calls.count(("GET", "/alphas/empty_check/check")) == 1
    assert ("GET", "/alphas/incomplete_settings/correlations/prod") not in client.calls
    assert ("GET", "/alphas/omitted_nonzero_period/correlations/prod") not in client.calls
    assert all(event[0] != "PATCH" for event in client.calls)


def test_current_historical_useful_requires_authoritative_screen_and_managed_full(screening):
    add, run, client, root, ledger = screening
    add("old", .002, day="2026-12-04")
    client.details["old"]["tags"].append("Useful")
    client.details["old"]["name"] = format_sc_pc_alias(.21, .58)
    add("new", .003)
    assert final.run_daily_final(None, root, ledger, DAY, datetime.now(timezone.utc))["states"] == {"QUEUED": 1}
    assert client.calls == []
    with closing(ScreenStore(ledger.db_path)) as store:
        screen_run = store.begin({})
        with store.db:
            for stage, state, value in (
                ("ra_hard", "PASS", None), ("ra_sc", "PASS", .21), ("ra_pc", "PASS", .58),
                ("ra_final", "READY", None), ("tag_sync", "SYNCED", None),
            ):
                store.decision(screen_run, stage, "old", Decision(state, "fixture", {"value": value}))
    assert run()["states"] == {"CLUSTER_RESERVE": 1, "READY": 1}
    assert "RA_CLUSTER_RESERVE" in client.details["old"]["tags"]
