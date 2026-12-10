from dataclasses import replace
import json
from pathlib import Path
import sqlite3

import pytest

from wq_research_v2.job_os_manager import (
    DailyStageBudget, JobOSManager, job_schedule_key, literal_sql_prefix, read_job_spec,
)


def enqueue(manager, directory, job_id, *, region="EUR", band="S12", priority=100,
            count=1, daily_hard_cap=4800, prefix=None, parent=None):
    prefix = prefix or f"{job_id}-"
    path = directory / f"{prefix}01.json"
    mode = {"S12": "QUICK", "S34": "FULL"}[band]
    path.write_text(json.dumps({
        "batch_id": path.stem,
        "region": region,
        "universe": "TOP1200",
        "simulation_mode": mode,
        "items": [{"expression": "rank(close)"}] * count,
    }), encoding="utf-8")
    return manager.enqueue_job(
        job_id, job_id, region, "TOP1200", band, mode,
        prefix, count, priority, parent_job_id=parent, spec_paths=[path], daily_hard_cap=daily_hard_cap,
    )


def test_migration_keeps_legacy_pc_manual_and_persists_explicit_policy(tmp_path):
    path = tmp_path / "queue.db"
    manager = JobOSManager(path)
    manager.enqueue_job("LEGACY-PC", "Existing PC", "EUR", "TOP1200", "EXCLUSIVE_PC", "PC", "LEGACY-PC-", 1,
                        priority=1, alpha_ids=["Test1"])
    regular = enqueue(manager, tmp_path, "regular")
    with sqlite3.connect(path) as db:
        db.execute("ALTER TABLE managed_jobs DROP COLUMN auto_pc")
        db.execute("ALTER TABLE managed_jobs DROP COLUMN handoff")

    manager = JobOSManager(path)
    assert not manager.get_job("LEGACY-PC").auto_pc
    assert manager.get_job("LEGACY-PC").handoff == "AUTO"
    assert manager.priority_candidates({}, DailyStageBudget(), ("EUR",), ()) == ((), None, None)
    picked = manager.set_priority(regular.job_id, 1, handoff="NEXT_BATCH")
    assert picked.resolved_handoff({"total": 1}) == "NEXT_BATCH"
    assert JobOSManager(path).get_job(regular.job_id) == picked
    big_pc = manager.enqueue_job(
        "BIG-PC", "PC", "EUR", "TOP1200", "EXCLUSIVE_PC", "PC", "BIG-PC-", 12,
        priority=1, alpha_ids=[f"Test{i}" for i in range(12)], auto_pc=True,
    )
    assert big_pc.auto_pc is True and len(big_pc.alpha_ids) == 12
    with pytest.raises(ValueError, match="priority-1"):
        manager.enqueue_job("BAD-PC", "PC", "EUR", "TOP1200", "EXCLUSIVE_PC", "PC", "BAD-PC-", 2,
                            priority=2, alpha_ids=["Bad1", "Bad2"], auto_pc=True)


def test_transitions_and_recovery_are_audited_once(tmp_path):
    path = tmp_path / "queue.db"
    manager = JobOSManager(path)
    enqueue(manager, tmp_path, "first")
    assert manager.start_job("first").state == "RUNNING"
    manager.start_job("first")
    manager.suspend_job("first")
    manager.suspend_job("first")
    manager.freeze_job("first", "operator hold")
    with pytest.raises(ValueError, match="FROZEN"):
        manager.resume_job("first")
    assert manager.unfreeze_job("first").state == "PENDING"
    manager.set_priority("first", 10)
    manager.set_priority("first", 10)
    manager.start_job("first")
    restarted = JobOSManager(path)
    assert [row.state for row in restarted.recover_running_jobs()] == ["PENDING"]
    assert restarted.recover_running_jobs() == []
    restarted.start_job("first")
    restarted.complete_job("first")
    restarted.complete_job("first")
    assert restarted.delete_job("first").state == "DELETED"
    assert [event["event"] for event in restarted.list_events("first")] == [
        "ENQUEUE", "START", "SUSPEND", "FREEZE", "UNFREEZE", "REPRIORITIZE",
        "START", "RECOVER", "START", "COMPLETE", "DELETE",
    ]
    with sqlite3.connect(path) as db:
        assert db.execute("PRAGMA journal_mode").fetchone() == ("wal",)


def test_region_waterfall_stage_budget_and_preemption(tmp_path):
    manager = JobOSManager(tmp_path / "queue.db")
    enqueue(manager, tmp_path, "earlier")
    enqueue(manager, tmp_path, "later", region="USA", priority=2)
    refined = enqueue(manager, tmp_path, "refined", band="S34", priority=10, parent="earlier")
    manager.enqueue_job("pc", "pc", "EUR", "TOP1200", "EXCLUSIVE_PC", "PC", "pc-", 1, alpha_ids=["abc123"])
    budget = DailyStageBudget()
    pick = manager.pick_next_runnable_job
    assert pick({}, budget, active_region="USA") == refined
    assert pick({"stage12": 2500}, budget).job_id == "refined"
    assert pick({"total": 4800}, budget) is None
    assert pick({"api_remaining": 195}, budget) is None
    assert budget.dispatch_allowance("S34", {"api_remaining": 203}, {"S34"}) == 3
    manager.suspend_job("refined")
    assert pick({"stage12": 2500}, budget).job_id == "earlier"
    manager.suspend_job("earlier")
    assert pick({}, budget).job_id == "later"


def test_highest_priority_crosses_regions_within_allowed_order(tmp_path):
    manager = JobOSManager(tmp_path / "queue.db")
    earlier = enqueue(manager, tmp_path, "earlier")
    theme_s12 = enqueue(manager, tmp_path, "theme", region="GLB", priority=1)
    theme_s34 = enqueue(manager, tmp_path, "theme-s34", region="GLB", band="S34", priority=1,
                        parent="theme", prefix="S3-theme-s34-")
    enqueue(manager, tmp_path, "ordinary_glb_full", region="GLB", band="S34", priority=10)
    budget = DailyStageBudget()
    order = ("EUR", "GLB")
    assert manager.pick_next_runnable_job({}, budget, order, active_region="EUR") == theme_s34
    manager.suspend_job(theme_s34.job_id)
    assert manager.pick_next_runnable_job({"stage12": 2500}, budget, order, active_region="EUR") == theme_s12
    assert manager.runnable_bands(order) == {"S12"}
    assert manager.pick_next_runnable_job({}, budget, ("EUR",)) == earlier
    manager.suspend_job(theme_s12.job_id)
    assert manager.pick_next_runnable_job({}, budget, order) == earlier


def test_rolling_cycle_precedes_newer_region_and_keeps_same_region_full_priority(tmp_path):
    manager = JobOSManager(tmp_path / "queue.db")
    newer = enqueue(manager, tmp_path, "ROLL-2-USA-next", region="USA")
    gbr = enqueue(manager, tmp_path, "ROLL-1-GBR-first", region="GBR")
    ind = enqueue(manager, tmp_path, "ROLL-1-IND-first", region="IND")
    asi = enqueue(manager, tmp_path, "ROLL-1-ASI-first", region="ASI")
    full = enqueue(manager, tmp_path, f"{gbr.job_id}-S34", region="GBR", band="S34", priority=90,
                   parent=gbr.job_id, prefix=f"S3-{gbr.job_id}-S34-")
    theme = enqueue(manager, tmp_path, "GLB-THEME", region="GLB", priority=1)
    order = ("USA", "GLB", "GBR", "IND", "ASI")
    pick = lambda: manager.pick_next_runnable_job({}, DailyStageBudget(), order)

    for job in (theme, full, gbr, ind, asi, newer):
        assert pick().job_id == job.job_id
        manager.start_job(job.job_id)
        manager.complete_job(job.job_id)


def test_later_quick_roll_remains_visible_when_earlier_full_reaches_its_budget(tmp_path):
    manager = JobOSManager(tmp_path / "queue.db")
    newer = enqueue(manager, tmp_path, "ROLL-2-USA-quick", region="USA")
    older = enqueue(manager, tmp_path, "ROLL-1-GBR-full", region="GBR", band="S34", priority=90)
    budget = DailyStageBudget()
    assert manager.runnable_bands() == {"S12", "S34"}
    assert manager.pick_next_runnable_job({}, budget) == older
    assert manager.pick_next_runnable_job({"stage34": budget.stage34_max}, budget) == newer


def test_spec_binding_progress_and_ten_day_cap(tmp_path):
    path = tmp_path / "ledger.db"
    manager = JobOSManager(path)
    first = enqueue(manager, tmp_path, "first", prefix="FIRST_%", count=10, daily_hard_cap=1)
    assert enqueue(manager, tmp_path, "first", prefix="FIRST_%", count=10, daily_hard_cap=1) == first
    assert read_job_spec(first, first.spec_paths[0])["batch_id"] == "FIRST_%01"
    with pytest.raises(ValueError, match="registered"):
        read_job_spec(first, tmp_path / "foreign.json")
    with pytest.raises(ValueError, match="ten days"):
        enqueue(manager, tmp_path, "second", daily_hard_cap=1)
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE sim_tasks(batch_id TEXT, status TEXT)")
        db.executemany("INSERT INTO sim_tasks VALUES (?,?)", [
            ("FIRST_%01", "COMPLETED_FULL"),
            ("FIRST_%01", "PENDING_RECONCILE"),
            ("FIRST_X01", "COMPLETED_FULL"),
        ])
        pattern = literal_sql_prefix(first.batch_prefix)
        assert db.execute("SELECT count(*) FROM sim_tasks WHERE batch_id LIKE ? ESCAPE '\\'", (pattern,)).fetchone() == (2,)
    assert manager.remaining_items(first) == 9
    enqueue(manager, tmp_path, "second", daily_hard_cap=1)
    manager.delete_job("first")
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT count(*) FROM sim_tasks WHERE status='COMPLETED_FULL'").fetchone() == (2,)
    Path(first.spec_paths[0]).write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="changed"):
        read_job_spec(first, first.spec_paths[0])


def test_budget_preserves_stage_minimum_with_other_usage():
    budget = replace(DailyStageBudget(), daily_hard_cap=4500)
    assert budget.dispatch_allowance("S12", {"stage12": 2499}, {"S12", "S34"}) == 1
    assert budget.dispatch_allowance("S34", {"stage34": 1000, "total": 2400}, {"S12", "S34"}) == 100
    assert budget.dispatch_allowance("S34", {"stage34": 1000, "total": 2400}, {"S34"}) == 2100
    usage = {"stage12": 2, "stage34": 0, "total": 2, "api_remaining": 1000}
    assert budget.dispatch_allowance("S34", usage, {"S12", "S34"}) == 800


def test_job_schedule_key_orders_urgent_then_cycle_then_region(tmp_path):
    manager = JobOSManager(tmp_path / "queue.db")
    roll2_usa = enqueue(manager, tmp_path, "ROLL-2-USA-next", region="USA")
    roll1_gbr = enqueue(manager, tmp_path, "ROLL-1-GBR-curr", region="GBR")
    theme = enqueue(manager, tmp_path, "GLB-TOPDIV-THEME-BASE", region="GLB", priority=1)
    jobs = [roll2_usa, roll1_gbr, theme]
    order = ("EUR", "USA", "GLB", "GBR", "IND", "ASI")
    ordered = sorted(jobs, key=job_schedule_key(jobs, order))
    assert [job.job_id for job in ordered] == [theme.job_id, roll1_gbr.job_id, roll2_usa.job_id]
