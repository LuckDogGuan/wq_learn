import json
import pytest
from contextlib import closing
from datetime import datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from wq_research_v2.job_os_manager import JobOSManager
from wq_research_v2.ledger_store import LedgerStore
from wq_research_v2.multiday_queue import (
    DEFAULT_REGION_ORDER, GLB_REGION_ORDER, _rotation_waves, blocked_rotation_task, refill_queue, refresh_rotation_pending, rotation_status,
    validated_categories,
)
from wq_research_v2.expr_validator import ExprValidator
from wq_research_v2.runtime_control import RotationControl, RotationRules
from wq_research_v2 import multiday_queue
from wq_research_v2.progress_estimator import estimate_progress
from wq_research_v2.sim_runner import WeightedSlotSemaphore


def test_refill_threshold_and_geographic_gate(tmp_path):
    root = tmp_path / "job_os"
    metadata = root / "metadata"
    metadata.mkdir(parents=True)
    db = tmp_path / "fixture.db"
    for region, universe in (("EUR", "TOP1200"), ("USA", "TOP3000"), ("GBR", "TOP700")):
        rows = [{"id": f"field_{region}_{i}", "dataset_id": f"ds{i // 2}", "category_id": "fundamental",
                 "type": "MATRIX", "coverage": 0.9, "dateCoverage": 0.8} for i in range(8)]
        (metadata / f"{region}.json").write_text(json.dumps({"region": region, "universe": universe,
            "delay": 1, "source": "test fixture", "fields": rows}), encoding="utf-8")
    with closing(LedgerStore(db)) as ledger:
        manager = JobOSManager(db)
        summary = refill_queue(manager, root, DEFAULT_REGION_ORDER, ledger, 8,
                               target_days=3.0, low_waterline_days=1.0, max_runway_days=5.0)
        assert summary["queued"] == 24
        jobs = manager.list_jobs()
        assert sum(job.planned_items for job in jobs if job.region == "EUR") == 16
        assert sum(job.planned_items for job in jobs if job.region == "USA") == 8
        for job in jobs:
            for path in job.spec_paths:
                spec = manager.read_job_spec(job, path)
                for item in spec["items"]:
                    assert validated_categories(item["expression"],
                        {f"field_{job.region}_{i}": "fundamental" for i in range(8)}, spec["settings"]) == ("fundamental",)
                    assert spec["settings"]["delay"] == 1
        assert refill_queue(manager, root, DEFAULT_REGION_ORDER, ledger, 8,
                            target_days=3.0, low_waterline_days=1.0, max_runway_days=5.0)["queued"] == 0
        for job in jobs:
            manager.suspend_job(job.job_id, "test")
        next_tranche = refill_queue(manager, root, GLB_REGION_ORDER, ledger, 8,
                                    target_days=3.0, low_waterline_days=1.0, max_runway_days=5.0)
        assert next_tranche["blocked"] == "MISSING_D1_METADATA:GLB/TOP3000"
        assert next_tranche["queued"] == 0
        next_tranche = refill_queue(manager, root, DEFAULT_REGION_ORDER, ledger, 8,
                                    target_days=3.0, low_waterline_days=1.0, max_runway_days=5.0)
        assert next_tranche["queued"] == 8
        assert {manager.get_job(job_id).region for job_id in next_tranche["jobs"]} == {"GBR"}


def test_refill_glb_top3000_writes_independently_tracked_batches_of_four(tmp_path):
    root = tmp_path / "job_os"
    metadata = root / "metadata"
    metadata.mkdir(parents=True)
    db = tmp_path / "fixture.db"
    for region, universe in (("EUR", "TOP1200"), ("USA", "TOP3000"), ("GLB", "TOP3000")):
        rows = [{"id": f"field_{region}_{i}", "dataset_id": "ds0", "category_id": "fundamental",
                 "type": "MATRIX", "coverage": 0.9, "dateCoverage": 0.8} for i in range(8)]
        (metadata / f"{region}.json").write_text(json.dumps({"region": region, "universe": universe,
            "delay": 1, "source": "test fixture", "fields": rows}), encoding="utf-8")

    with closing(LedgerStore(db)) as ledger:
        manager = JobOSManager(db)
        refill_queue(manager, root, GLB_REGION_ORDER, ledger, 16, target_days=4, low_waterline_days=1.0, max_runway_days=5.0)
        glb, = (job for job in manager.list_jobs() if job.region == "GLB")
        specs = [manager.read_job_spec(glb, path) for path in glb.spec_paths]
        assert [len(spec["items"]) for spec in specs] == [4, 4, 4, 4]
        assert len({spec["batch_id"] for spec in specs}) == 4


def test_theme_first_multiplier_priority_and_8_to_10_day_runway(tmp_path):
    root = tmp_path / "job_os"
    metadata = root / "metadata"
    metadata.mkdir(parents=True)
    db = tmp_path / "fixture.db"
    theme_rows = [
        {"id": "anl10_cpsfy2_pred_surps_v1_6286", "dataset_id": "analyst10", "category_id": "analyst",
         "type": "MATRIX", "coverage": 1.0, "dateCoverage": 1.0, "pyramidMultiplier": 1.4, "officialTheme3x": True,
         "expectedMergedMultiplier": 3.4},
        {"id": "mws36_sentiment_positive_confidence", "dataset_id": "news36", "category_id": "news",
         "type": "MATRIX", "coverage": 0.85, "dateCoverage": 0.95, "pyramidMultiplier": 1.3, "officialTheme3x": True,
         "expectedMergedMultiplier": 3.3},
        {"id": "tech_bad", "dataset_id": "techindi_model", "category_id": "model",
         "type": "MATRIX", "coverage": 0.99, "dateCoverage": 0.99, "pyramidMultiplier": 1.5, "officialTheme3x": True},
        {"id": "finnews_obs", "dataset_id": "finnews_nlp_scores", "category_id": "news",
         "type": "MATRIX", "coverage": 0.90, "dateCoverage": 0.90, "pyramidMultiplier": 1.4},
    ]
    (metadata / "GLB-TOPDIV3000.json").write_text(json.dumps({
        "region": "GLB", "universe": "TOPDIV3000", "delay": 1, "source": "theme fixture", "fields": theme_rows,
    }), encoding="utf-8")
    for region, universe in (("EUR", "TOP1200"), ("USA", "TOP3000")):
        rows = [{"id": f"f_{region}_{i}", "dataset_id": f"ds{i}", "category_id": "model",
                 "type": "MATRIX", "coverage": 0.9, "dateCoverage": 0.8} for i in range(6)]
        (metadata / f"{region}.json").write_text(json.dumps({
            "region": region, "universe": universe, "delay": 1, "source": "fixture", "fields": rows,
        }), encoding="utf-8")

    with closing(LedgerStore(db)) as ledger:
        manager = JobOSManager(db)
        # Default policy: target 9.0 days, low waterline 3.0 days, max 10.0 days (with cap=8 -> target=72, theme_target=48)
        summary = refill_queue(manager, root, GLB_REGION_ORDER, ledger, 8, today_est="2026-12-07")
        assert summary["theme_queued"] == 48
        assert summary["queued"] == 72  # 48 Theme (6d) + 16 EUR (2d) + 8 USA (1d) = 72 (9d in 8-10d band!)
        jobs = manager.list_jobs()
        theme_jobs = [j for j in jobs if j.job_id.startswith("THEME-")]
        assert theme_jobs and all(j.priority == 1 and j.universe == "TOPDIV3000" for j in theme_jobs)
        for tj in theme_jobs:
            for sp in tj.spec_paths:
                spec = manager.read_job_spec(tj, sp)
                assert len(spec["items"]) <= 8
                for it in spec["items"]:
                    assert it["dataset_id"] not in {"techindi_model", "finnews_nlp_scores"}
        # Above 3-day low waterline (runway=72 >= 24) and theme_runway=48 >= 16 -> no refill
        assert refill_queue(manager, root, GLB_REGION_ORDER, ledger, 8, today_est="2026-12-07")["queued"] == 0
        # Outside theme window (2027-02-01) -> falls back to regional order only
        db2 = tmp_path / "fallback.db"
        with closing(LedgerStore(db2)) as ledger2:
            mgr2 = JobOSManager(db2)
            fb = refill_queue(mgr2, root, DEFAULT_REGION_ORDER, ledger2, 8,
                              target_days=3.0, low_waterline_days=1.0, max_runway_days=5.0, today_est="2027-02-01")
            assert fb["theme_queued"] == 0 and fb["queued"] == 24


@pytest.mark.parametrize("crash_boundary", [None, "refresh", "enqueue"])
def test_rotation_filters_datasets_and_refreshes_only_unstarted_automated_jobs(tmp_path, monkeypatch, crash_boundary):
    root = tmp_path / "job_os"
    metadata = root / "metadata"
    metadata.mkdir(parents=True)
    rows = [{"id": f"fixture_{dataset}_{i}", "dataset_id": dataset, "category_id": "fundamental",
             "type": "MATRIX", "coverage": .9, "dateCoverage": .8}
            for dataset in ("ds0", "ds1", "ds2", "ds3", "stopped") for i in range(6)]
    (metadata / "EUR.json").write_text(json.dumps({"region": "EUR", "universe": "TOP1200",
        "delay": 1, "source": "fixture", "fields": rows}), encoding="utf-8")
    db = tmp_path / "fixture.db"
    with closing(LedgerStore(db)) as ledger:
        manager = JobOSManager(db)
        baseline = refill_queue(manager, root, DEFAULT_REGION_ORDER, ledger, 48,
                                dataset_stopped=lambda _r, _u, d: d == "stopped")
        assert len(baseline["jobs"]) >= 3
        jobs = manager.list_jobs()
        for job in jobs:
            assert all(manager.read_job_spec(job, path)["dataset_id"] != "stopped" for path in job.spec_paths)
        assert rotation_status(root, "EUR/TOP1200")["cursors"]["good_cursor"] > 0
        manager.start_job(jobs[0].job_id)
        manager.freeze_job(jobs[1].job_id)
        control = RotationControl({"EUR/TOP1200": RotationRules(32, 0, revision=1, refresh_revision=1)})
        write = multiday_queue._write_json
        if crash_boundary == "refresh":
            def fail_after_delete(path, payload):
                if path.name == "rotation_state.json" and payload["EUR/TOP1200"].get("refresh_remaining"):
                    raise OSError("crash after SQLite delete commit")
                write(path, payload)
            with monkeypatch.context() as patch:
                patch.setattr(multiday_queue, "_write_json", fail_after_delete)
                with pytest.raises(OSError, match="after SQLite delete"):
                    refresh_rotation_pending(manager, root, control)
            assert all(manager.get_job(job.job_id).state == "DELETED" for job in jobs[2:])
        cancelled = refresh_rotation_pending(manager, root, control)
        assert set(cancelled) == {job.job_id for job in jobs[2:]}
        assert manager.get_job(jobs[0].job_id).state == "RUNNING"
        assert manager.get_job(jobs[1].job_id).state == "FROZEN"
        assert refresh_rotation_pending(manager, root, control) == []
        kwargs = {"low_waterline_days": 0.5, "rotation": control,
                  "dataset_stopped": lambda _r, _u, d: d == "stopped"}
        if crash_boundary == "enqueue":
            enqueue = manager.enqueue_job

            def fail_after_enqueue(*args, **options):
                enqueue(*args, **options)
                raise OSError("crash after SQLite enqueue commit")
            with monkeypatch.context() as patch:
                patch.setattr(manager, "enqueue_job", fail_after_enqueue)
                with pytest.raises(OSError, match="after SQLite enqueue"):
                    refill_queue(manager, root, DEFAULT_REGION_ORDER, ledger, 48, **kwargs)
            pending = rotation_status(root, "EUR/TOP1200")["pending_enqueue"]
            assert manager.get_job(pending["job_id"]).state == "PENDING"
            before = rotation_status(root, "EUR/TOP1200")["cursors"]["good_cursor"]
            recovery_state = multiday_queue._rotation_state(root)
            assert multiday_queue._recover_rotation_enqueue(manager, recovery_state)
            assert recovery_state["EUR/TOP1200"]["cursors"]["good_cursor"] == before + pending["good"]
            assert not multiday_queue._recover_rotation_enqueue(manager, recovery_state)
        after = refill_queue(manager, root, DEFAULT_REGION_ORDER, ledger, 48, **kwargs)
        assert after["queued"] > 0
        assert all(manager.get_job(job).region == "EUR" for job in after["jobs"])
        status = rotation_status(root, "EUR/TOP1200")
        assert status["applied_revision"] == 1 and not status.get("refresh_remaining")


def test_rotation_mixes_rings_and_checks_secondary_paused_fields():
    pools = {"first": {"good": ["G"] * 48, "unv": ["U"] * 16}}
    assert [wave.count("G") for wave in _rotation_waves(pools, RotationRules(24, 8), 64)] == [24, 24]
    item = {"expression": "min(rank(main_news),rank(secondary_news))", "primary_field_id": "main_news"}
    validator = ExprValidator()
    settings = {"delay": 1}
    rules = RotationRules(paused={"field:secondary_news": "operator hold"})
    assert blocked_rotation_task(rules, item, validator, settings)
    rules = RotationRules(paused={"dataset:other_dataset": "operator hold"})
    assert blocked_rotation_task(rules, item, validator, settings,
                                 field_metadata={"secondary_news": SimpleNamespace(dataset_id="other_dataset")})


def test_estimator_has_dst_and_daily_capacity_aware_finish():
    now = datetime(2026, 6, 1, 11, 0, tzinfo=ZoneInfo("Asia/Shanghai"))
    job = SimpleNamespace(job_id="test", state="RUNNING", sim_mode="QUICK", region="EUR")
    estimate = estimate_progress([job], {"test": 100}, {"QUICK": 40}, 2, 4780, now=now)
    assert estimate["next_rollover_cst"] == "2026-06-01T12:00:00+08:00"
    assert estimate["estimated_quota_full_cst"] == "2026-06-01T11:15:00+08:00"
    assert estimate["exclusive_window_minutes"] == 45
    assert estimate["jobs"][0]["estimated_finish_cst"] == "2026-06-01T13:00:00+08:00"
    assert estimate["next_six_hours"] == 100


def test_decreasing_slots_drains_inflight_and_does_not_oversubscribe():
    semaphore = WeightedSlotSemaphore(4)
    for _ in range(4):
        assert semaphore.try_acquire(region="EUR")
    semaphore.set_limits(2, region_caps={"GLB": 4})
    assert semaphore.available == -2 and semaphore.region_caps["GLB"] == 2
    for _ in range(2):
        semaphore.release(region="EUR")
        assert not semaphore.try_acquire(region="EUR")
    semaphore.set_limits(4)
    assert semaphore.try_acquire(2, region="GLB")
    assert not semaphore.try_acquire(region="EUR")

