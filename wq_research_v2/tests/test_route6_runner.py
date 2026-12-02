import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from wq_research_v2 import route6_runner
from wq_research_v2.ledger_store import LedgerStore
from wq_research_v2.quota_tracker import QuotaTracker, current_est_platform_date
from wq_research_v2.route6_runner import check_quota, load_wave, main, verify_parents
from wq_research_v2.sim_runner import SimRunner


def manifest(tmp_path: Path, mode: str, *, override=None, expression="rank(close)", parent=None, suffix="TEST", hypothesis=None) -> Path:
    prefix = "S3-R6-" if mode == "FULL" else "RA-R6-PILOT-"
    batch_id = prefix + suffix
    items = [{"expression": expression, "settings_override": override or {}}]
    if parent is not None:
        items[0]["parent_quick_task_id"] = parent
        items[0]["parent_baseline_alpha_id"] = "AID001"
    spec = {
        "batch_id": batch_id, "region": "EUR", "universe": "TOP2500", "dataset_id": "pv1",
        "queue_type": "NORMAL", "simulation_mode": mode,
        "settings": {
            "region": "EUR", "universe": "TOP2500", "delay": 1, "decay": 0,
            "neutralization": "SUBINDUSTRY", "simulationMode": mode, "visualization": False,
        },
        "items": items,
    }
    if hypothesis is not None:
        spec["hypothesis_id"] = hypothesis
    path = tmp_path / f"{batch_id}.json"
    path.write_text(json.dumps(spec), encoding="utf-8")
    return path


def test_only_explicit_route6_manifests_verify(tmp_path, capsys):
    quick = manifest(tmp_path, "QUICK")
    full = manifest(tmp_path, "FULL", parent="one-quick-task")
    assert main([str(quick), str(full)]) == 0
    assert json.loads(capsys.readouterr().out) == {"verified_batches": 2, "verified_items": 2}
    with pytest.raises(ValueError, match="more than once"):
        load_wave([quick, quick])


@pytest.mark.parametrize(("mode", "options", "reason"), [
    ("FULL", {}, "requires parent_quick_task_id"),
    ("FULL", {"parent": "q", "override": {"simulationMode": "QUICK"}}, "each item must use FULL"),
    ("FULL", {"parent": "q", "override": {"universe": "TOP1200"}}, "changes the batch coordinates"),
    ("QUICK", {"parent": "q"}, "cannot carry a promotion parent"),
    ("QUICK", {"expression": "rank(close)+rank(open)"}, "forbidden|Forbidden"),
    ("QUICK", {"override": {"delay": 0}}, "changes the batch coordinates"),
])
def test_route6_rejects_invalid_manifests(tmp_path, mode, options, reason):
    with pytest.raises(ValueError, match=reason):
        load_wave([manifest(tmp_path, mode, **options)])


def test_full_promotion_replays_real_quick_task_with_only_mode_changed(tmp_path):
    with closing(LedgerStore(tmp_path / "ledger.db")) as ledger:
        runner = SimRunner(None, ledger, QuotaTracker(ledger))
        quick, = load_wave([manifest(tmp_path, "QUICK")])
        _, tasks, _ = runner.prepare_batch_tasks(quick, simulation_mode="QUICK")
        task_id = tasks[0]["task_id"]
        full_path = manifest(tmp_path, "FULL", parent=task_id)
        with closing(sqlite3.connect(ledger.db_path)) as db:
            with pytest.raises(ValueError, match="matching completed QUICK parent"):
                verify_parents(db, load_wave([full_path]))
            ledger.mark_task_completed(
                task_id, simulation_mode="QUICK", alpha_id="AID001",
                sharpe=1.6, fitness=1.0, turnover=0.1, margin=0.0005,
            )
            verify_parents(db, load_wave([full_path]))
            altered = manifest(tmp_path, "FULL", parent=task_id, override={"decay": 5})
            with pytest.raises(ValueError, match="matching completed QUICK parent"):
                verify_parents(db, load_wave([altered]))


def test_route6_uses_latest_same_day_simulation_quota(tmp_path):
    day = current_est_platform_date()
    with closing(LedgerStore(tmp_path / "ledger.db")) as ledger:
        with closing(sqlite3.connect(ledger.db_path)) as db:
            db.executemany(
                """INSERT INTO ratelimit_events (observed_at_utc, est_platform_date, endpoint, remaining_val)
                   VALUES ('now', ?, ?, ?)""",
                [(day, "/simulations", 90), (day, "/simulations", 83), (day, "/authentication", 100)],
            )
            db.commit()
            check_quota(db, day, 3)
            with pytest.raises(ValueError, match="83 remaining for 4"):
                check_quota(db, day, 4)


def test_quota_counts_dispatch_in_new_york_day_even_after_next_day_completion(tmp_path, monkeypatch):
    monkeypatch.setattr(route6_runner, "NORMAL_DAILY_BUDGET", 1)
    with closing(LedgerStore(tmp_path / "ledger.db")) as ledger:
        runner = SimRunner(None, ledger, QuotaTracker(ledger))
        quick, = load_wave([manifest(tmp_path, "QUICK")])
        _, tasks, _ = runner.prepare_batch_tasks(quick, simulation_mode="QUICK")
        task = tasks[0]
        ledger.upsert_sim_task({**task, "status": "SUBMITTED", "submitted_at_utc": "2026-11-28T05:00:00+00:00"})
        ledger.mark_task_completed(
            task["task_id"], simulation_mode="QUICK", alpha_id="AID001",
            sharpe=1.6, fitness=1.0, turnover=0.1, margin=0.0005, est_platform_date="2026-11-29",
        )
        with closing(sqlite3.connect(ledger.db_path)) as db:
            check_quota(db, "2026-11-27", 1)
            check_quota(db, "2026-11-29", 1)
            with pytest.raises(ValueError, match=r"1\+1>1"):
                check_quota(db, "2026-11-28", 1)


def test_inbox_discovers_next_wave_and_prioritizes_full_after_first_batch(tmp_path, monkeypatch):
    first = manifest(tmp_path, "QUICK")
    with closing(LedgerStore(tmp_path / "ledger.db")) as ledger:
        runner = SimRunner(None, ledger, QuotaTracker(ledger))
        with closing(sqlite3.connect(ledger.db_path)) as db:
            queue = route6_runner.iter_inbox(tmp_path, ledger, db, current_est_platform_date())
            quick = next(queue)
            assert quick["batch_id"] == first.stem
            batch_id, tasks, _ = runner.prepare_batch_tasks(quick, simulation_mode="QUICK")
            task_id = tasks[0]["task_id"]
            ledger.mark_task_completed(
                task_id, simulation_mode="QUICK", alpha_id="AID001",
                sharpe=1.6, fitness=1.0, turnover=0.1, margin=0.0005,
            )
            ledger.update_batch_progress(batch_id, "DONE")

            def publish_second_wave(seconds):
                assert seconds == route6_runner.INBOX_POLL_SECONDS
                manifest(tmp_path, "QUICK", suffix="NEXT", expression="rank(open)")
                manifest(tmp_path, "FULL", parent=task_id)

            monkeypatch.setattr(route6_runner.time, "sleep", publish_second_wave)
            full = next(queue)
            assert full["batch_id"] == "S3-R6-TEST"
            runner.prepare_batch_tasks(full, simulation_mode="FULL")
            assert next(queue)["batch_id"] == "RA-R6-PILOT-NEXT"
            queue.close()


def test_clamp_slots_enforces_eur_hard_cap():
    assert route6_runner.clamp_slots(0) == 1
    assert route6_runner.clamp_slots(2) == 2
    assert route6_runner.clamp_slots(4) == 4
    assert route6_runner.clamp_slots(9) == 4


def test_auto_promote_writes_verified_full_manifest_immediately(tmp_path):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    quick_path = manifest(tmp_path, "QUICK", suffix="AUTO01", expression="rank(close)")
    with closing(LedgerStore(tmp_path / "ledger.db")) as ledger:
        runner = SimRunner(None, ledger, QuotaTracker(ledger))
        quick, = load_wave([quick_path])
        quick["items"][0]["primary_field_id"] = "close"
        _, tasks, _ = runner.prepare_batch_tasks(quick, simulation_mode="QUICK")
        task_id = tasks[0]["task_id"]
        day = current_est_platform_date()
        ledger.mark_task_completed(
            task_id, simulation_mode="QUICK", alpha_id="AID777",
            sharpe=1.95, fitness=1.30, turnover=0.12, margin=0.0022,
            checks_json=json.dumps([{"name": "LOW_2Y_SHARPE", "result": "PASS", "value": 2.15}]),
            est_platform_date=day,
        )
        created = route6_runner.promote_ready_quick_to_inbox(ledger.db_path, inbox, day)
        assert len(created) == 1
        assert created[0].name.startswith("S3-R6-TOP2500-pv1-")
        promoted = load_wave(created)
        assert promoted[0]["simulation_mode"] == "FULL"
        assert promoted[0]["items"][0]["parent_quick_task_id"] == task_id
        with closing(sqlite3.connect(ledger.db_path)) as db:
            verify_parents(db, promoted)
        # Idempotent on second call
        assert route6_runner.promote_ready_quick_to_inbox(ledger.db_path, inbox, day) == []


def test_opt_full_refinement_requires_parent_alpha_and_single_axis(tmp_path):
    opt_path = tmp_path / "S3-R6-OPT-TEST01.json"
    spec = {
        "batch_id": "S3-R6-OPT-TEST01", "region": "EUR", "universe": "TOP2500", "dataset_id": "pv1",
        "queue_type": "NORMAL", "simulation_mode": "FULL",
        "settings": {
            "region": "EUR", "universe": "TOP2500", "delay": 1, "decay": 5,
            "neutralization": "SUBINDUSTRY", "simulationMode": "FULL", "visualization": False,
        },
        "items": [{
            "expression": "rank(ts_decay_linear(close, 10))",
            "parent_baseline_alpha_id": "AID888",
            "single_changed_axis": "decay_and_smoothing",
        }],
    }
    opt_path.write_text(json.dumps(spec), encoding="utf-8")
    loaded = load_wave([opt_path])
    assert loaded[0]["batch_id"] == "S3-R6-OPT-TEST01"
    with closing(LedgerStore(tmp_path / "ledger.db")) as ledger:
        runner = SimRunner(None, ledger, QuotaTracker(ledger))
        quick_path = manifest(tmp_path, "QUICK", suffix="BASE888", expression="rank(close)")
        quick, = load_wave([quick_path])
        _, tasks, _ = runner.prepare_batch_tasks(quick, simulation_mode="QUICK")
        with closing(sqlite3.connect(ledger.db_path)) as db:
            with pytest.raises(ValueError, match="not a completed EUR/TOP2500 parent"):
                verify_parents(db, loaded)
            ledger.mark_task_completed(
                tasks[0]["task_id"], simulation_mode="QUICK", alpha_id="AID888",
                sharpe=2.1, fitness=0.73, turnover=0.72, margin=0.0003,
            )
            verify_parents(db, loaded)


def test_inbox_stops_only_the_weak_quick_campaign(tmp_path, capsys, monkeypatch):
    hypothesis = "HYP-R6-WEAK"
    with closing(LedgerStore(tmp_path / "ledger.db")) as ledger:
        runner = SimRunner(None, ledger, QuotaTracker(ledger))
        for batch_index in range(6):
            path = manifest(tmp_path, "QUICK", suffix=f"WEAK-{batch_index}", hypothesis=hypothesis)
            spec, = load_wave([path])
            spec["items"] = [
                {"expression": "rank(close)" if idx == 1 else f"ts_mean(close, {idx})"}
                for idx in range(batch_index * 8 + 1, batch_index * 8 + 9)
            ]
            _, tasks, _ = runner.prepare_batch_tasks(spec, simulation_mode="QUICK")
            for task_index, task in enumerate(tasks, start=1):
                ledger.mark_task_completed(
                    task["task_id"], simulation_mode="QUICK", alpha_id=f"AID{batch_index * 8 + task_index:03d}",
                    sharpe=0.79, fitness=0.5, turnover=0.1, margin=0.0005,
                )
        weak_a = manifest(tmp_path, "QUICK", suffix="EXTRA-A", hypothesis=hypothesis)
        weak_b = manifest(tmp_path, "QUICK", suffix="EXTRA-B", hypothesis=hypothesis)
        full = manifest(tmp_path, "FULL", parent="RA-R6-PILOT-WEAK-0-000", hypothesis=hypothesis)
        other = manifest(tmp_path, "QUICK", suffix="OTHER", hypothesis="HYP-R6-OTHER")

        def unexpected_idle(_seconds):
            pytest.fail("The FULL or unrelated campaign was incorrectly blocked")

        monkeypatch.setattr(route6_runner.time, "sleep", unexpected_idle)
        with closing(sqlite3.connect(ledger.db_path)) as db:
            queue = route6_runner.iter_inbox(tmp_path, ledger, db, current_est_platform_date())
            assert next(queue)["batch_id"] == full.stem
            runner.prepare_batch_tasks(load_wave([full])[0], simulation_mode="FULL")
            assert next(queue)["batch_id"] == other.stem
            queue.close()
        assert not ledger.has_batch(weak_a.stem)
        assert not ledger.has_batch(weak_b.stem)
        events = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
        assert [event["event"] for event in events] == ["quick_campaign_early_stop"]
        assert events[0]["completed"] == 48
        assert events[0]["hits"] == 0
