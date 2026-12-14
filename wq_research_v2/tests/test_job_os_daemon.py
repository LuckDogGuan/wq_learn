"""Exercise the managed daemon through the real queue, validator, and SQLite ledger."""
from __future__ import annotations

import json
import runpy
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from functools import partial
from pathlib import Path

import pytest

from wq_research_v2 import daemon_ra_runner as daemon, job_os_daily_final
from wq_research_v2.job_os_manager import DailyStageBudget, JobOSManager
from wq_research_v2.job_os_quota import JobOSQuota
from wq_research_v2.ledger_store import LedgerStore
from wq_research_v2.multiday_queue import stage12_settings
from wq_research_v2.quota_tracker import QuotaTracker, current_est_platform_date
from wq_research_v2.runtime_control import (
    PLATFORM_LOCK_FILENAME, RuntimeControl, RuntimeSnapshot, WorkerPoolBusyError,
    exclusive_platform_worker, platform_worker_lock,
)
from wq_research_v2.sim_runner import JOB_OS_COMPLETION_UNCONFIRMED, SimRunner


@pytest.fixture(autouse=True)
def isolated_sc_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(job_os_daily_final, "run_daily_final",
                        partial(job_os_daily_final.run_daily_final, sc_cache=tmp_path / "sc.db"))


class Response:
    def __init__(self, status, payload, headers=None):
        self.status_code = status
        self.ok = 200 <= status < 400
        self.text = json.dumps(payload)
        self.headers = headers or {}

    def json(self):
        return json.loads(self.text)


def job_fixture(tmp_path, *, batches=1, region="EUR", universe="TOP1200", auto_derive=False,
                settings_override=None, expression="rank(field_{j})"):
    path = tmp_path / "ledger.db"
    root = tmp_path / "job_os"
    control = RuntimeControl(root / "runtime_control.json")
    control.save(RuntimeSnapshot(max_slots=1))
    metadata = root / "metadata"
    metadata.mkdir()
    fields = [
        {"id": f"field_{i}", "dataset_id": "fundamental42", "category_id": "fundamental",
         "type": "MATRIX", "coverage": 0.9, "date_coverage": 0.8}
        for i in range(batches * 2)
    ]
    (metadata / f"{region}.json").write_text(json.dumps({
        "region": region, "universe": universe, "delay": 1, "source": "fixture", "fields": fields,
    }), encoding="utf-8")
    specs = []
    for i in range(batches):
        batch_id = f"FIX-JOB-{i}"
        spec = root / f"{batch_id}.json"
        spec.write_text(json.dumps({
            "batch_id": batch_id, "queue_type": "NORMAL", "region": region, "universe": universe,
            "dataset_id": "fundamental42", "settings": stage12_settings(region, universe),
            "simulation_mode": "QUICK",
            "items": [{"expression": expression.format(j=j), "settings_override": settings_override or {}}
                      for j in range(i * 2, i * 2 + 2)],
        }), encoding="utf-8")
        specs.append(spec)
    manager = JobOSManager(path)
    job = manager.enqueue_job(
        "FIX-JOB", "Managed fixture", region, universe, "S12", "QUICK", "FIX-JOB-", batches * 2,
        auto_derive_s3=auto_derive, spec_paths=specs,
    )
    return root, path, manager, job, control


def install_transport(monkeypatch, *, on_post=None, api_remaining=1000, sharpe=0.5, activity=None):
    posts, requests = [], []

    class FixtureTransport:
        def __init__(self, *, quota_observer):
            self.quota_observer = quota_observer

        def authenticate(self):
            requests.append("authenticate")

        def start_background_monitors(self):
            pass

        def close(self, *, wait_for_monitors):
            assert wait_for_monitors

        def post(self, endpoint, *, json, **kwargs):
            assert endpoint == "/simulations"
            posts.append(json)
            if on_post is not None:
                on_post(len(posts))
            response = Response(201, {}, {
                "Location": f"/fixture/{len(posts)}",
                "X-RateLimit-Limit-Day": "5000",
                "X-RateLimit-Remaining-Day": str(api_remaining),
            })
            self.quota_observer(endpoint, response)
            return response

        def get(self, endpoint, **kwargs):
            requests.append(endpoint)
            if endpoint == "/users/self/activities/simulations":
                if activity is None:
                    return Response(404, {})
                return Response(200, {"type": "DAILY", "records": {"records": [[current_est_platform_date(), activity]]}})
            if endpoint.startswith("/fixture/"):
                if endpoint == "/fixture/recover":
                    return Response(200, {"status": "COMPLETE", "children": ["C1", "C2"]})
                payload = posts[int(endpoint.rsplit("/", 1)[-1]) - 1]
                if isinstance(payload, dict):
                    return Response(200, {"status": "COMPLETE", "alpha": "single"})
                return Response(200, {"status": "COMPLETE", "children": [f"C{i + 1}" for i in range(len(payload))]})
            if endpoint.startswith("/simulations/"):
                return Response(200, {"alpha": endpoint.rsplit("/", 1)[-1] + "alpha"})
            assert endpoint.startswith("/alphas/")
            return Response(200, {"is": {
                "sharpe": sharpe, "fitness": 0.9, "checks": [{"name": "MATCHES_PYRAMID", "effective": 1}],
            }})

    monkeypatch.setattr(daemon, "BrainAuthSession", FixtureTransport)
    return posts, requests


@pytest.mark.parametrize("settings_override, expression, error", [
    ({"maxTrade": "OFF"}, "rank(field_{j})", "ASI requires maxTrade=ON"),
    ({}, "hump(rank(field_{j}), hump=0.01)", "ASI forbids hump"),
])
def test_asi_profile_blocks_invalid_specs_before_dispatch(tmp_path, monkeypatch, capsys, settings_override, expression, error):
    root, path, manager, job, _ = job_fixture(tmp_path, region="ASI", universe="MINVOL1M",
                                               settings_override=settings_override, expression=expression)
    posts, _ = install_transport(monkeypatch)

    daemon.run_job_os_loop(root, path, region_order=("ASI",), max_batches=1)

    assert posts == []
    assert manager.get_job(job.job_id).state == "FROZEN"
    assert error in capsys.readouterr().out


def test_empty_queue_with_quota_does_not_start_daily_final(tmp_path, monkeypatch):
    root, path, manager, job, _ = job_fixture(tmp_path)
    manager.suspend_job(job.job_id, "fixture rotation pause")
    posts, requests = install_transport(monkeypatch)
    daemon.run_job_os_loop(root, path, region_order=("EUR",), max_batches=1)
    progress = json.loads((root / "progress.json").read_text(encoding="utf-8"))
    assert progress["state"] == "WAITING_FOR_JOB"
    assert progress["daily_final"] == {}
    assert posts == requests == []


@pytest.mark.parametrize("activity, daily_balance, expected", [
    (None, 900, "WAITING_FOR_QUOTA_EVIDENCE"),
    (3, 900, "WAITING_FOR_DAILY_LIMIT"),
    (4, 900, "PENDING"),
    (None, 200, "PENDING"),
])
def test_daily_final_online_requires_confirmed_goal_or_daily_floor(tmp_path, monkeypatch, activity, daily_balance, expected):
    root, path, _, _, control = job_fixture(tmp_path, auto_derive=True)
    install_transport(monkeypatch, sharpe=1.3)
    daemon.run_job_os_loop(root, path, region_order=("EUR",), max_batches=2, post_stagger_sec=0)
    budget = DailyStageBudget(daily_hard_cap=4, daily_reserve=0, stage12_min=0, stage12_max=4,
                              stage34_min=0, stage34_max=4)
    control.save(replace(control.load(), budget=budget))
    ledger = LedgerStore(path)
    QuotaTracker(ledger).observe_response("/simulations", Response(
        201, {}, {"X-RateLimit-Remaining-Day": str(daily_balance)},
    ))
    ledger.close()
    posts, requests = install_transport(monkeypatch, activity=activity)
    daemon.run_job_os_loop(root, path, region_order=("EUR",), max_batches=1, post_stagger_sec=0)
    progress = json.loads((root / "progress.json").read_text(encoding="utf-8"))
    assert posts == []
    if expected == "WAITING_FOR_QUOTA_EVIDENCE":
        assert progress["state"] == expected and progress["daily_final"] == {}
    else:
        assert progress["daily_final"]["state"] == expected
    if expected == "WAITING_FOR_DAILY_LIMIT":
        assert progress["state"] == expected
    assert any(endpoint.startswith("/alphas/") for endpoint in requests) == (expected == "PENDING")


def test_verified_paid_balance_keeps_daemon_dispatching_after_activity_target(tmp_path, monkeypatch):
    root, path, _, _, _ = job_fixture(tmp_path)
    posts, _ = install_transport(monkeypatch, activity=4800)
    ledger = LedgerStore(path)
    QuotaTracker(ledger).observe_response("/simulations", Response(
        201, {}, {"X-RateLimit-Limit": "5000", "X-RateLimit-Remaining": "4329"},
    ))
    transport = daemon.BrainAuthSession(quota_observer=None)
    assert JobOSQuota(ledger).refresh(transport, current_est_platform_date()) == 4800
    ledger.close()

    result = daemon.run_job_os_loop(root, path, region_order=("EUR",), max_batches=1, post_stagger_sec=0)

    assert len(posts) == 1 and result["total_completed"] == 2
    progress = json.loads((root / "progress.json").read_text(encoding="utf-8"))
    assert progress["usage"]["official_activity"] == 4800
    assert progress["usage"]["dispatch_remaining"] > 0
    assert progress["daily_final"] == {}


def test_exclusive_work_waits_across_new_york_days_for_terminal_evidence(tmp_path, monkeypatch, capsys):
    root, path, _, _, control = job_fixture(tmp_path)
    install_transport(monkeypatch)
    daemon.run_job_os_loop(root, path, region_order=("EUR",), max_batches=1, post_stagger_sec=0)
    ledger = LedgerStore(path)
    with ledger._conn:
        ledger._conn.execute("""
            UPDATE sim_tasks SET status='RESULTS_UNOBSERVED', submitted_at_utc='2026-01-01T08:00:00+00:00',
                est_platform_date='2026-01-01', error_reason=?
        """, (JOB_OS_COMPLETION_UNCONFIRMED + ': Poll timeout',))
    ledger.close()

    lock = root / PLATFORM_LOCK_FILENAME
    with pytest.raises(WorkerPoolBusyError, match='FIX-JOB-0'):
        with exclusive_platform_worker(lock, path):
            pytest.fail('network entry must remain blocked')

    control.save(replace(control.load(), paused=True))
    script = Path(__file__).resolve().parents[2] / 'scripts' / 'ops' / 'wq_os_ctl.py'
    cli = runpy.run_path(str(script))['main']
    capsys.readouterr()
    cli(['--db', str(path), '--control', str(control.path), 'confirm-drained', 'FIX-JOB-0',
         '--evidence', 'fixture platform terminal result'])
    assert json.loads(capsys.readouterr().out)['rows_confirmed'] == 2
    with exclusive_platform_worker(lock, path):
        ledger = LedgerStore(path)
        row = ledger._conn.execute('SELECT status, error_reason FROM sim_tasks LIMIT 1').fetchone()
        assert row['status'] == 'RESULTS_UNOBSERVED'
        assert 'fixture platform terminal result' in row['error_reason']
        ledger.close()


def test_daily_report_uses_official_activity_and_preserves_measured_time(tmp_path, monkeypatch):
    root, path, _, _, _ = job_fixture(tmp_path)
    install_transport(monkeypatch)
    daemon.run_job_os_loop(root, path, region_order=("EUR",), max_batches=1, post_stagger_sec=0)
    ledger = LedgerStore(path)
    with ledger._conn:
        ledger._conn.execute("""UPDATE sim_tasks SET status='RESULTS_UNOBSERVED'
                                WHERE task_id=(SELECT min(task_id) FROM sim_tasks)""")
    day = current_est_platform_date()
    usage = {'total': 102, 'official_activity': 100, 'official_activity_fresh': True}
    final = {'new_useful': 2, 'same_cluster_upgrades': 1}
    daemon._write_job_os_daily_report(root, ledger, day, usage, final, final_elapsed=3.25)
    daemon._write_job_os_daily_report(root, ledger, day, usage, final, final_elapsed=1.5)
    base = root / 'job_reports' / 'daily' / day
    result = json.loads(base.with_suffix('.json').read_text(encoding='utf-8'))
    assert result['metrics'] == {'useful_per_1000_activity': 20.0, 'useful_per_100_full': None,
                                 'unobserved_rate_percent': 50.0, 'final_elapsed_seconds': 4.75}
    assert '| 同簇升级 | 1 |' in base.with_suffix('.md').read_text(encoding='utf-8')
    ledger.close()


def test_pause_drains_and_resume_keeps_already_completed_rows(tmp_path, monkeypatch):
    root, path, manager, job, control = job_fixture(tmp_path, batches=2)
    posts, _ = install_transport(
        monkeypatch, on_post=lambda count: control.save(replace(control.load(), paused=True)) if count == 1 else None,
    )
    first = daemon.run_job_os_loop(root, path, region_order=("EUR",), max_batches=2, post_stagger_sec=0)
    assert first["total_completed"] == 2
    assert len(posts) == 1
    assert manager.get_job(job.job_id).state == "RUNNING"
    assert json.loads((root / "progress.json").read_text(encoding="utf-8"))["state"] == "PAUSED"
    ledger = LedgerStore(path)
    original = dict(ledger._conn.execute("SELECT * FROM sim_tasks WHERE task_id='FIX-JOB-0-000'").fetchone())
    ledger.close()

    control.save(replace(control.load(), paused=False))
    second = daemon.run_job_os_loop(root, path, region_order=("EUR",), max_batches=2, post_stagger_sec=0)
    assert second["total_completed"] == 2
    assert second["jobs_completed"] == 1
    assert len(posts) == 2
    assert manager.get_job(job.job_id).state == "COMPLETED"
    report = json.loads((root / "job_reports" / "FIX-JOB_summary.json").read_text(encoding="utf-8"))
    assert report["completed"] == 4
    ledger = LedgerStore(path)
    assert dict(ledger._conn.execute("SELECT * FROM sim_tasks WHERE task_id='FIX-JOB-0-000'").fetchone()) == original
    ledger.close()


@pytest.mark.parametrize("mode,activity,order", [
    ("NEXT_JOB", 3500, ["field_0", "field_2", "field_4", "urgent"]),
    ("NEXT_BATCH", 100, ["field_0", "urgent", "field_2", "field_4"]),
    ("AUTO", 3000, ["field_0", "field_2", "field_4", "urgent"]),
    ("AUTO", 3001, ["field_0", "urgent", "field_2", "field_4"]),
])
def test_priority_handoff_between_posts_and_across_remaining_batches(tmp_path, monkeypatch, mode, activity, order):
    root, path, manager, old, control = job_fixture(tmp_path, batches=3)
    spec_path = root / "URGENT-001.json"
    spec = json.loads(Path(old.spec_paths[0]).read_text(encoding="utf-8"))
    spec["batch_id"] = spec_path.stem
    spec["items"] = [{"expression": "reverse(rank(field_0))"}]
    spec_path.write_text(json.dumps(spec), encoding="utf-8")

    def enqueue_priority(count):
        if count == 1:
            manager.enqueue_job("URGENT", "Priority", "EUR", "TOP1200", "S12", "QUICK", "URGENT-", 1,
                                priority=1, spec_paths=[spec_path], auto_derive_s3=False, handoff=mode)

    posts, _ = install_transport(monkeypatch, on_post=enqueue_priority, activity=activity)
    result = daemon.run_job_os_loop(root, path, region_order=("EUR",), max_batches=4, post_stagger_sec=0)
    first_expressions = [(batch[0] if isinstance(batch, list) else batch)["regular"] for batch in posts]
    actual = ["urgent" if expr.startswith("reverse(") else expr[5:-1] for expr in first_expressions]
    assert actual == order
    assert result["jobs_completed"] == 2
    assert result["total_completed"] == 7
    assert manager.get_job("URGENT").handoff == mode
    old_events = [event["event"] for event in manager.list_events(old.job_id)]
    assert ("YIELD" in old_events) == (order[1] == "urgent")
    assert not control.load().paused


def test_next_job_keeps_current_job_after_daemon_restart(tmp_path, monkeypatch):
    root, path, manager, old, _ = job_fixture(tmp_path, batches=2)
    install_transport(monkeypatch)
    daemon.run_job_os_loop(root, path, region_order=("EUR",), max_batches=1, post_stagger_sec=0)
    assert manager.get_job(old.job_id).state == "RUNNING"
    spec_path = root / "URGENT-001.json"
    spec = json.loads(Path(old.spec_paths[0]).read_text(encoding="utf-8"))
    spec.update(batch_id=spec_path.stem, items=[{"expression": "reverse(rank(field_0))"}])
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    manager.enqueue_job("URGENT", "Priority", "EUR", "TOP1200", "S12", "QUICK", "URGENT-", 1,
                        priority=1, spec_paths=[spec_path], auto_derive_s3=False, handoff="NEXT_JOB")

    posts, _ = install_transport(monkeypatch)
    result = daemon.run_job_os_loop(root, path, region_order=("EUR",), max_batches=2, post_stagger_sec=0)
    assert posts[0][0]["regular"] == "rank(field_2)"
    assert posts[1]["regular"] == "reverse(rank(field_0))"
    assert result["jobs_completed"] == 2


def test_mixed_wave_stops_before_refilling_slots_for_next_batch_priority(tmp_path, monkeypatch):
    root, path, manager, old, control = job_fixture(tmp_path, batches=3)
    control.save(replace(control.load(), max_slots=2, multi_region_mix=True))
    metadata = json.loads((root / "metadata" / "EUR.json").read_text(encoding="utf-8"))
    metadata.update(region="USA", universe="TOP3000")
    (root / "metadata" / "USA.json").write_text(json.dumps(metadata), encoding="utf-8")
    other = []
    for i, source in enumerate(old.spec_paths):
        spec = json.loads(Path(source).read_text(encoding="utf-8"))
        spec_path = root / f"PARTNER-{i}.json"
        spec.update(batch_id=spec_path.stem, region="USA", universe="TOP3000", settings=stage12_settings("USA", "TOP3000"))
        spec_path.write_text(json.dumps(spec), encoding="utf-8")
        other.append(spec_path)
    manager.enqueue_job("PARTNER", "Partner", "USA", "TOP3000", "S12", "QUICK", "PARTNER-", 6,
                        spec_paths=other, auto_derive_s3=False)
    spec_path = root / "URGENT-001.json"
    spec = json.loads(Path(old.spec_paths[0]).read_text(encoding="utf-8"))
    spec["batch_id"] = spec_path.stem
    spec["items"] = [{"expression": "reverse(rank(field_0))"}]
    spec_path.write_text(json.dumps(spec), encoding="utf-8")

    def enqueue_priority(count):
        if count == 1:
            manager.enqueue_job("URGENT", "Priority", "EUR", "TOP1200", "S12", "QUICK", "URGENT-", 1,
                                priority=1, spec_paths=[spec_path], auto_derive_s3=False, handoff="NEXT_BATCH")

    posts, _ = install_transport(monkeypatch, on_post=enqueue_priority)
    result = daemon.run_job_os_loop(root, path, region_order=("EUR", "USA"), max_batches=7, post_stagger_sec=0)
    regular = [(batch[0] if isinstance(batch, list) else batch)["regular"] for batch in posts]
    assert regular.index("reverse(rank(field_0))") in (1, 2)
    assert result["jobs_completed"] == 3
    assert result["total_completed"] == 13
    assert not control.load().paused


@pytest.mark.parametrize(("handoff", "regions"), [
    ("AUTO", {"GLB"}),
    ("NEXT_BATCH", {"GLB"}),
])
def test_theme_priority_mixes_unless_handoff_is_explicit(tmp_path, monkeypatch, handoff, regions):
    root, path, manager, eur, control = job_fixture(tmp_path, batches=3)
    control.save(replace(control.load(), max_slots=4, multi_region_mix=True))
    metadata = json.loads((root / "metadata" / "EUR.json").read_text(encoding="utf-8"))
    for job_id, region, universe, metadata_file, priority, mode in (
        ("THEME-16-GLB-fixture", "GLB", "TOPDIV3000", "GLB-TOPDIV3000.json", 1, handoff),
        ("USA-PARTNER", "USA", "TOP3000", "USA.json", 100, "AUTO"),
    ):
        (root / "metadata" / metadata_file).write_text(
            json.dumps({**metadata, "region": region, "universe": universe}), encoding="utf-8",
        )
        specs = []
        for index, source in enumerate(eur.spec_paths):
            spec = json.loads(Path(source).read_text(encoding="utf-8"))
            path_for_batch = root / f"{job_id}-{index}.json"
            spec.update(batch_id=path_for_batch.stem, region=region, universe=universe,
                        settings=stage12_settings(region, universe))
            path_for_batch.write_text(json.dumps(spec), encoding="utf-8")
            specs.append(path_for_batch)
        manager.enqueue_job(job_id, job_id, region, universe, "S12", "QUICK", f"{job_id}-", 6,
                            priority=priority, handoff=mode, spec_paths=specs, auto_derive_s3=False)

    posts, _ = install_transport(monkeypatch, activity=3500)
    daemon.run_job_os_loop(root, path, region_order=("EUR", "USA", "GLB"), max_batches=3, post_stagger_sec=0)

    assert {batch[0]["settings"]["region"] for batch in posts} == regions


@pytest.mark.parametrize("blocked", [False, True])
def test_automatic_pc_runs_after_submitted_wave_only_under_exclusive_lock(tmp_path, monkeypatch, blocked):
    from wq_research_v2 import job_os_daily_final, job_os_exclusive_pc

    monkeypatch.setattr(job_os_daily_final, "is_pc_skip_window", lambda *_a, **_kw: False)
    root, path, manager, _, control = job_fixture(tmp_path, batches=2)

    def enqueue_pc():
        manager.enqueue_job("PC", "Priority PC", "EUR", "TOP1200", "EXCLUSIVE_PC", "PC", "PC-", 1,
                            priority=1, alpha_ids=["TestAlpha"], auto_pc=True)

    if blocked:
        install_transport(monkeypatch)
        daemon.run_job_os_loop(root, path, region_order=("EUR",), max_batches=1, post_stagger_sec=0)
        ledger = LedgerStore(path)
        with ledger._conn:
            ledger._conn.execute("UPDATE sim_tasks SET status='RESULTS_UNOBSERVED', error_reason=?",
                                 (JOB_OS_COMPLETION_UNCONFIRMED + ': fixture',))
        ledger.close()
        enqueue_pc()

    observed = []

    def run_pc(queue, job, work_root):
        with pytest.raises(WorkerPoolBusyError, match="worker lock is occupied"):
            with platform_worker_lock(work_root / PLATFORM_LOCK_FILENAME):
                pytest.fail("a second simulation worker obtained the lock")
        assert not control.load().paused
        assert len(posts) == 1
        observed.append(job.job_id)
        queue.start_job(job.job_id)
        queue.complete_job(job.job_id)
        return {"state": "COMPLETED"}

    monkeypatch.setattr(job_os_exclusive_pc, "run_managed_pc", run_pc)
    posts, _ = install_transport(monkeypatch, on_post=lambda count: enqueue_pc() if count == 1 and not blocked else None)
    result = daemon.run_job_os_loop(root, path, region_order=("EUR",), max_batches=2, post_stagger_sec=0)
    assert result["batches_executed"] == (1 if blocked else 2)
    assert observed == ([] if blocked else ["PC"])
    assert manager.get_job("PC").state == ("PENDING" if blocked else "COMPLETED")
    progress = json.loads((root / "progress.json").read_text(encoding="utf-8"))
    assert progress["exclusive_pc"]["state"] == ("WAITING_FOR_PLATFORM_DRAIN" if blocked else "COMPLETED")
    assert not control.load().paused


@pytest.mark.parametrize("with_short_window", [False, True])
def test_persisted_daily_floor_stops_with_no_platform_calls(tmp_path, monkeypatch, with_short_window):
    root, path, _, _, _ = job_fixture(tmp_path)
    ledger = LedgerStore(path)
    headers = {"X-RateLimit-Limit-Day": "5000", "X-RateLimit-Remaining-Day": "200"}
    if with_short_window:
        headers.update({"X-RateLimit-Limit": "50", "X-RateLimit-Remaining": "48", "X-RateLimit-Remaining-Day": "195"})
    QuotaTracker(ledger).observe_response("/simulations", Response(201, {}, headers))
    ledger.close()
    posts, requests = install_transport(monkeypatch)
    outcome = daemon.run_job_os_loop(root, path, region_order=("EUR",), max_batches=1)
    assert outcome["batches_executed"] == 0
    assert posts == requests == []
    progress = json.loads((root / "progress.json").read_text(encoding="utf-8"))
    assert progress["state"] == "SLEEP_UNTIL_NY_ROLLOVER"
    assert progress["usage"]["api_remaining"] == int(headers["X-RateLimit-Remaining-Day"])


def test_worker_lock_blocks_glb_before_single_slot_dispatch(tmp_path, monkeypatch):
    root, path, _, _, control = job_fixture(tmp_path, region="GLB", universe="TOP3000")
    posts, requests = install_transport(monkeypatch)
    assert control.load().max_slots == 1
    with platform_worker_lock(root / "platform_worker.lock.db"):
        daemon.run_job_os_loop(root, path, region_order=("GLB",), max_batches=1)
    assert json.loads((root / "progress.json").read_text(encoding="utf-8"))["state"] == "WAITING_FOR_WORKER_POOL"
    assert posts == requests == []
    daemon.run_job_os_loop(root, path, region_order=("GLB",), max_batches=1)
    assert len(posts) == 1


def test_available_above_floor_sends_only_the_remaining_child(tmp_path, monkeypatch):
    root, path, manager, job, _ = job_fixture(tmp_path)
    ledger = LedgerStore(path)
    QuotaTracker(ledger).observe_response("/simulations", Response(
        201, {}, {"X-RateLimit-Limit-Day": "5000", "X-RateLimit-Remaining-Day": "201"},
    ))
    ledger.close()
    posts, _ = install_transport(monkeypatch, api_remaining=200)
    outcome = daemon.run_job_os_loop(root, path, region_order=("EUR",), max_batches=2, post_stagger_sec=0)
    assert outcome["total_completed"] == 1
    assert len(posts) == 1 and isinstance(posts[0], dict)
    assert manager.get_job(job.job_id).state == "RUNNING"
    ledger = LedgerStore(path)
    assert [row["status"] for row in ledger._conn.execute(
        "SELECT status FROM sim_tasks ORDER BY task_id",
    )] == ["COMPLETED_QUICK", "QUEUED"]
    ledger.close()


def test_completed_quick_parent_dispatches_derived_full_before_other_quick(tmp_path, monkeypatch):
    root, path, manager, job, _ = job_fixture(tmp_path, auto_derive=True)
    other = root / "FIX-LATER-0.json"
    spec = json.loads(Path(job.spec_paths[0]).read_text(encoding="utf-8"))
    spec["batch_id"] = other.stem
    spec["items"] = [{"expression": "reverse(rank(field_0))"}]
    other.write_text(json.dumps(spec), encoding="utf-8")
    manager.enqueue_job(
        "FIX-LATER", "Later Quick", "EUR", "TOP1200", "S12", "QUICK", "FIX-LATER-", 1,
        auto_derive_s3=False, spec_paths=[other],
    )
    posts, _ = install_transport(monkeypatch, sharpe=1.3)
    daemon.run_job_os_loop(root, path, region_order=("EUR",), max_batches=2, post_stagger_sec=0)
    assert len(posts) == 2
    assert manager.get_job("FIX-JOB-S34").state == "COMPLETED"
    assert manager.get_job("FIX-LATER").state == "PENDING"
    baseline = posts[1] if isinstance(posts[1], list) else [posts[1]]
    assert {item["settings"]["maxTrade"] for item in baseline} == {"ON"}
    assert {item["settings"]["decay"] for item in baseline} == {0}


@pytest.mark.parametrize("attempt_already_reserved", [False, True])
def test_recovery_gets_only_pending_child_and_keeps_original_child_index(tmp_path, monkeypatch, attempt_already_reserved):
    root, path, manager, job, control = job_fixture(tmp_path)
    ledger = LedgerStore(path)
    runner = SimRunner(None, ledger, QuotaTracker(ledger))
    batch_id, tasks, _ = runner.prepare_batch_tasks(
        json.loads(Path(job.spec_paths[0]).read_text(encoding="utf-8")), simulation_mode="QUICK",
    )
    submitted_at = datetime.now(UTC).isoformat()
    for task in tasks:
        task.update(status="SUBMITTED", submitted_at_utc=submitted_at)
        ledger.upsert_sim_task(task)
    ledger.mark_task_completed(
        tasks[0]["task_id"], simulation_mode="QUICK", alpha_id="original", sharpe=0.7,
        fitness=0.9, turnover=0.2, margin=0.01,
    )
    if attempt_already_reserved:
        task_id = tasks[1]["task_id"]
        ledger.mark_task_pending_reconcile(task_id, "interrupted reconcile")
        ledger.reserve_reconcile([task_id])
    ledger.update_batch_progress(batch_id, "RUNNING", "/fixture/recover")
    QuotaTracker(ledger).observe_response("/simulations", Response(
        201, {}, {"X-RateLimit-Limit-Day": "5000", "X-RateLimit-Remaining-Day": "195"},
    ))
    ledger.close()
    manager.start_job(job.job_id)

    posts, requests = install_transport(monkeypatch)
    daemon.run_job_os_loop(root, path, region_order=("EUR",), max_batches=1)
    assert posts == requests == []
    ledger = LedgerStore(path)
    expected = "PENDING_RECONCILE" if attempt_already_reserved else "SUBMITTED"
    assert ledger.get_task_status(tasks[1]["task_id"]) == expected
    ledger.close()

    next_day = (date.fromisoformat(current_est_platform_date()) + timedelta(days=1)).isoformat()
    monkeypatch.setattr(daemon, "current_est_platform_date", lambda at=None: next_day)
    control.save(replace(control.load(), paused=True))
    daemon.run_job_os_loop(root, path, region_order=("EUR",), max_batches=1)
    assert posts == requests == []
    assert json.loads((root / "progress.json").read_text(encoding="utf-8"))["startup_reconciliation_pending"] is True
    control.save(replace(control.load(), paused=False))
    daemon.run_job_os_loop(root, path, region_order=("EUR",), max_batches=1)
    assert posts == []
    expected_requests = [] if attempt_already_reserved else [
        "authenticate", "/fixture/recover", "/simulations/C2", "/alphas/C2alpha",
    ]
    assert requests == expected_requests
    recovered = (None, "RESULTS_UNOBSERVED") if attempt_already_reserved else ("C2alpha", "COMPLETED_QUICK")
    ledger = LedgerStore(path)
    assert [tuple(row) for row in ledger._conn.execute(
        "SELECT alpha_id, status FROM sim_tasks ORDER BY task_id",
    )] == [("original", "COMPLETED_QUICK"), recovered]
    ledger.close()


def test_job_os_normal_cli_entry_accepts_approved_order_and_runs_refill(tmp_path):
    root = tmp_path / "job_os"
    assert daemon.main(["--job-os", "--job-os-dir", str(root), "--job-os-ledger", str(tmp_path / "ledger.db"),
                        "--region", "EUR,USA,GLB,GBR,IND,ASI", "--max-batches", "1"]) == 0
    status = json.loads((root / "progress.json").read_text(encoding="utf-8"))
    assert status["refill"]["blocked"] == "MISSING_D1_METADATA:EUR/TOP1200"


def test_ny_day_usage_counts_submission_on_dst_boundary(tmp_path):
    _, path, _, job, _ = job_fixture(tmp_path)
    ledger = LedgerStore(path)
    runner = SimRunner(None, ledger, QuotaTracker(ledger))
    with open(job.spec_paths[0], encoding="utf-8") as source:
        _, tasks, _ = runner.prepare_batch_tasks(json.load(source), simulation_mode="QUICK")
    start = datetime(2026, 3, 8, 5, tzinfo=UTC)
    for task, submitted in zip(tasks, [start, datetime(2026, 3, 9, 4, tzinfo=UTC)]):
        task.update(status="SUBMITTED", submitted_at_utc=submitted.isoformat(),
                    est_platform_date=current_est_platform_date(submitted))
        ledger.upsert_sim_task(task)
    assert daemon._job_os_usage(ledger, "2026-03-08")["total"] == 1
    assert daemon._job_os_usage(ledger, "2026-03-09")["total"] == 1
    ledger.close()
