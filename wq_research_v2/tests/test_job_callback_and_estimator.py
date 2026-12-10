from __future__ import annotations

import json
from contextlib import closing
from pathlib import Path

from wq_research_v2.alpha_screen_rules import QUALITY_REQUIRED
from wq_research_v2.daemon_ra_runner import load_normal_spec
from wq_research_v2.job_callback_engine import COHORT_SCHEMA, JobCallbackEngine
from wq_research_v2.job_os_manager import JobOSManager
from wq_research_v2.job_os_daily_final import _connect, has_work
from wq_research_v2.ledger_store import LedgerStore
from wq_research_v2.sim_runner import SimRunner


def _record_job(tmp_path: Path, mode: str, cases: list[tuple], *, spec_categories=(), refinement=None,
                job_id="PARENT", batch_prefix="JOB_100%-"):
    path = tmp_path / "ledger.db"
    ledger = LedgerStore(path)
    manager = JobOSManager(path)
    batch_id = f"{batch_prefix}001"
    settings = {"region": "EUR", "universe": "TOP1200", "delay": 1, "decay": 0, "neutralization": "SUBINDUSTRY",
                "maxTrade": "ON", "simulationMode": mode, "visualization": False}
    items = [{"expression": expr, **({"categories": spec_categories[index]} if index < len(spec_categories) else {})}
             for index, (_, expr, *_rest) in enumerate(cases)]
    if refinement:
        items[0]["refinement"] = refinement
    spec_path = tmp_path / f"{batch_id}.json"
    spec_path.write_text(json.dumps({"batch_id": batch_id, "region": "EUR", "universe": "TOP1200", "simulation_mode": mode,
                                     "settings": settings, "items": items}), encoding="utf-8")
    job = manager.enqueue_job(job_id, "Parent", "EUR", "TOP1200", "S12" if mode == "QUICK" else "S34",
                              mode, batch_prefix, len(items), priority=17, spec_paths=[spec_path])
    for bid in (batch_id, "JOBA100X-001", "job_100%-001"):
        ledger.create_batch(bid, hypothesis_id=None, queue_type="NORMAL", source_side="ADMIN_ORIGINAL",
                            region="EUR", universe="TOP1200", delay=1, simulation_mode=mode, slots_required=2)
    for idx, (aid, expr, sharpe, checks, status) in enumerate(cases + [
        ("FOREIGN", "rank(field_a)", 3.14, [], f"COMPLETED_{mode}"),
        ("FOREIGNCASE", "rank(field_a)", 3.14, [], f"COMPLETED_{mode}"),
    ]):
        bid = batch_id if idx < len(cases) else ("JOBA100X-001" if idx == len(cases) else "job_100%-001")
        task_id = f"{bid}-{idx:03d}"
        ledger.upsert_sim_task({
            "task_id": task_id, "batch_id": bid, "region": "EUR", "universe": "TOP1200", "delay": 1,
            "queue_type": "NORMAL", "source_side": "ADMIN_ORIGINAL", "simulation_mode": mode,
            "payload_fingerprint": task_id, "canonical_dedup_key": task_id, "expression": expr,
            "settings_json": json.dumps(settings), "dataset_id": "test_ds", "primary_field_id": "field_a",
            "template_id": "R1-experimental",
            "alpha_id": aid, "sharpe": sharpe, "fitness": 1.1, "turnover": .09, "margin": .002,
            "status": status, "checks_json": json.dumps(checks), "submitted_at_utc": "2026-12-04T00:00:00+00:00",
            "completed_at_utc": "2026-12-04T01:00:00+00:00" if status == f"COMPLETED_{mode}" else None,
        })
    ledger.close()
    return manager, job


def _checks(*, effective=1, fail=None):
    return [{"name": name, "result": "FAIL" if name == fail else "PASS"}
            for name in sorted(QUALITY_REQUIRED | {"IS_LADDER_SHARPE"})] + [
                {"name": "MATCHES_PYRAMID", "result": "PASS", "effective": effective},
                {"name": "PROD_CORRELATION", "result": "PENDING"},
            ]


def _categories(_region, _universe):
    return {"field_a": "fundamental", "field_b": "analyst", "field_c": "news"}


def test_full_callback_writes_controlled_operator_ablation(tmp_path):
    checks = _checks(fail="LOW_FITNESS")
    next(check for check in checks if check["name"] == "LOW_FITNESS").update(value=0.8, limit=1.0)
    manager, parent = _record_job(tmp_path, "FULL", [
        ("BASE", "rank(winsorize(ts_mean(field_a, 10), std=3))", 1.7, checks, "COMPLETED_FULL"),
    ], refinement={"round": 1, "seed_task_id": "quick-seed"},
       job_id="THEME-SEED-S34", batch_prefix="S3-THEME-SEED-S34-")
    root = tmp_path / "reports"
    report = JobCallbackEngine(manager, root, field_categories=_categories).on_job_completed(parent)
    child = manager.get_job(report["children"][0])
    assert child.job_id == "THEME-SEED-S34-REF"
    assert child.parent_job_id == parent.job_id
    assert not child.batch_prefix.startswith(parent.batch_prefix)
    spec = load_normal_spec(Path(child.spec_paths[0]), ["EUR"], 8)
    original = manager.read_job_spec(parent, parent.spec_paths[0])
    assert spec["settings"] == original["settings"]
    item = spec["items"][0]
    assert item["expression"] == "rank(winsorize(field_a, std=3))"
    assert item["single_changed_axis"] == "expression"
    assert item["parent_baseline_alpha_id"] == "BASE"
    assert item["parent_quick_task_id"] == "quick-seed"
    assert item["categories"] == ["fundamental"]


def test_comparison_balances_seed_arms_and_counts_only_verified_new_useful(tmp_path):
    manager, parent = _record_job(tmp_path, "QUICK", [
        ("A", "rank(field_a)", 1.5, [], "COMPLETED_QUICK"),
        ("B", "group_rank(ts_delta(field_b, 20), sector)", 1.6, [], "COMPLETED_QUICK"),
    ])
    with manager._connection(write=True) as db:
        db.execute("UPDATE sim_tasks SET primary_field_id='field_b' WHERE alpha_id='B'")
    engine = JobCallbackEngine(manager, tmp_path / "reports", field_categories=_categories)
    report = engine.on_job_completed(parent, comparison_enabled=True)
    assert engine.on_job_completed(parent) == report
    child = manager.get_job(report["children"][0])
    with closing(LedgerStore(manager.db_path)) as ledger:
        runner = SimRunner(None, ledger, None)
        decays = {}
        receipts = []
        for path in child.spec_paths:
            spec = manager.read_job_spec(child, path)
            arm = spec["items"][0]["refinement"]["comparison_arm"]
            decays.setdefault(arm, []).append(spec["settings"]["decay"])
            _, tasks, _ = runner.prepare_batch_tasks(spec, simulation_mode="FULL")
            for task in tasks:
                aid = f"RESULT{len(receipts)}"
                ledger.upsert_sim_task({**task, "status": "COMPLETED_FULL", "alpha_id": aid,
                                       "submitted_at_utc": "2026-12-05T01:00:00+00:00"})
                receipts.append((aid, task["task_id"], arm))
    assert {arm: sorted(values) for arm, values in decays.items()} == {"CONTROL": [5, 10], "TREATMENT": [0]}
    with closing(_connect(manager.db_path)) as db, db:
        db.executemany("INSERT INTO job_os_daily_final VALUES (?,?,?,?,?,?)", [
            ("2026-12-05", aid, tid, "READY", json.dumps({"shipment": "NEW" if arm == "TREATMENT" else "REPLACEMENT",
             "tag_sync": "SYNCED", "supersedes": []}), "2026-12-05T15:00:00+00:00") for aid, tid, arm in receipts
        ])
    comparison = engine.write_comparison_report()["coordinates"]["EUR/TOP1200"]
    assert comparison["arms"]["CONTROL"]["completed_full"] == 2
    assert comparison["arms"]["CONTROL"]["new_useful"] == 0
    assert comparison["arms"]["TREATMENT"]["new_useful"] == 1
    assert comparison["overlapping_ny_days"] == ["2026-12-04"] and not comparison["sample_ready"]


def test_comparison_three_ny_days_requires_100_full_in_each_arm_and_attributes_cross_day_readback(tmp_path):
    manager, _ = _record_job(tmp_path, "QUICK", [
        ("SEED_A", "rank(field_a)", 1.5, [], "COMPLETED_QUICK"),
        ("SEED_B", "rank(field_b)", 1.6, [], "COMPLETED_QUICK"),
    ])
    scope = ("EUR", "TOP1200")
    first_days = ("2026-12-02", "2026-12-03", "2026-12-04")
    cohort = {"CONTROL": "JOB_100%-001-000", "TREATMENT": "JOB_100%-001-001"}
    with manager._connection(write=True) as db:
        db.execute(COHORT_SCHEMA)
        db.executemany("INSERT INTO job_os_refinement_cohort VALUES (?,?,?,?,?)",
                       [(*scope, seed, seed, arm) for arm, seed in cohort.items()])
    reports = tmp_path / "reports"
    engine = JobCallbackEngine(manager, reports, field_categories=_categories)
    settings = {"region": scope[0], "universe": scope[1], "delay": 1, "decay": 0,
                "neutralization": "SUBINDUSTRY", "maxTrade": "ON", "simulationMode": "FULL"}
    task_ids = {}
    with closing(LedgerStore(manager.db_path)) as ledger:
        runner = SimRunner(None, ledger, None)
        for side, (arm, seed) in enumerate(cohort.items()):
            item_count = 100 + side
            prefix = f"COMPARE-{arm}-"
            specs = []
            for offset in range(0, item_count, 8):
                batch_id = f"{prefix}{offset:03d}"
                items = [{"expression": f"rank(ts_delta(field_{'ab'[side]}, {index + 2}))",
                          "parent_quick_task_id": seed, "refinement": {"comparison_arm": arm}}
                         for index in range(offset, min(offset + 8, item_count))]
                spec = {"batch_id": batch_id, **settings, "simulation_mode": "FULL",
                        "settings": settings, "items": items}
                path = tmp_path / f"{batch_id}.json"
                path.write_text(json.dumps(spec), encoding="utf-8")
                specs.append(path)
                _, tasks, _ = runner.prepare_batch_tasks(spec, simulation_mode="FULL")
                assert len(tasks) == len(items)
                for index, task in enumerate(tasks, offset):
                    aid = f"{arm}-{index}"
                    status = ("RESULTS_UNOBSERVED" if index == 100 else "SUBMITTED"
                              if side and index == 99 else "COMPLETED_FULL")
                    ledger.upsert_sim_task({**task, "alpha_id": aid if status == "COMPLETED_FULL" else None,
                                           "status": status,
                                           "submitted_at_utc": first_days[index % 3] + "T23:00:00+00:00"})
                    task_ids[aid] = task["task_id"]
            manager.enqueue_job(f"COMPARE-{arm}", arm, *scope, "S34", "FULL", prefix, item_count, spec_paths=specs)
        with closing(_connect(manager.db_path)) as db, db:
            db.executemany("INSERT INTO job_os_daily_final VALUES (?,?,?,?,?,?)", [
                (receipt_day, aid, task_ids[aid], "READY", json.dumps({
                    "shipment": shipment, "tag_sync": sync, "supersedes": supersedes,
                }), receipt_day + "T12:00:00+00:00")
                for receipt_day, aid, shipment, sync, supersedes in [
                    ("2026-12-06", "TREATMENT-0", "NEW", "READBACK_RECONCILED", []),
                    ("2026-12-07", "TREATMENT-0", "NEW", "READBACK_RECONCILED", []),
                    ("2026-12-06", "CONTROL-1", "REPLACEMENT", "SYNCED", []),
                    ("2026-12-06", "CONTROL-2", "REPLACEMENT", "SYNCED", ["old-peer"]),
                ]
            ])
        before = engine.write_comparison_report()["coordinates"]["EUR/TOP1200"]
        assert before["overlapping_ny_days"] == list(first_days)
        assert before["arms"]["CONTROL"]["matched_completed_full"] == 100
        assert before["arms"]["TREATMENT"]["matched_completed_full"] == 99
        assert not before["sample_ready"]
        ledger.mark_task_completed(task_ids["TREATMENT-99"], simulation_mode="FULL", alpha_id="TREATMENT-99",
                                   sharpe=1.6, fitness=1.2, turnover=0.1, margin=0.002)
    after = engine.write_comparison_report()["coordinates"]["EUR/TOP1200"]
    assert after["sample_ready"]
    control, treatment = (after["arms"][arm] for arm in cohort)
    assert treatment["matched_completed_full"] == 100
    assert treatment["matched_new_useful_per_100_full"] == 1
    assert treatment["new_useful_by_seed_ny_day"] == {"2026-12-02": 1}
    assert treatment["results_unobserved_full"] == 1
    assert treatment["full_unobserved_rate"] == 1 / 101
    assert control["matched_same_cluster_upgrades"] == 1
    assert control["same_cluster_upgrades_by_seed_ny_day"] == {"2026-12-03": 1}
    assert control["new_useful"] == 0


def test_legacy_refinement_override_stays_outside_comparison(tmp_path):
    manager, parent = _record_job(tmp_path, "QUICK", [("A", "rank(field_a)", 1.5, [], "COMPLETED_QUICK")])
    engine = JobCallbackEngine(manager, tmp_path / "reports", field_categories=_categories, comparison_enabled=True)
    result = engine.on_job_completed(parent, legacy_refinement=True)
    child = manager.get_job(result["children"][0])
    specs = [manager.read_job_spec(child, path) for path in child.spec_paths]
    assert sorted(spec["settings"]["decay"] for spec in specs) == [5, 10]
    assert all("comparison_arm" not in item["refinement"] for spec in specs for item in spec["items"])
    assert engine.write_comparison_report()["state"] == "NOT_ENABLED"


def test_quick_high_turnover_seed_can_derive_full_without_relaxing_normal_fitness(tmp_path):
    manager, parent = _record_job(tmp_path, "QUICK", [
        ("HIGH_TO", "rank(field_a)", 1.50, [], "COMPLETED_QUICK"),
        ("MID_TO", "group_zscore(ts_mean(field_d, 15), subindustry)", 1.55, [], "COMPLETED_QUICK"),
        ("LOW_TO", "group_rank(ts_delta(field_b, 20), sector)", 1.60, [], "COMPLETED_QUICK"),
        ("WEAK", "ts_rank(field_c, 30)", 1.70, [], "COMPLETED_QUICK"),
    ])
    with manager._connection(write=True) as db:
        db.executemany("UPDATE sim_tasks SET fitness=?, turnover=?, primary_field_id=? WHERE alpha_id=?", [
            (0.44, 0.88, "field_a", "HIGH_TO"), (0.44, 0.20, "field_b", "LOW_TO"),
            (0.15, 0.88, "field_c", "WEAK"), (0.522, 0.381, "field_d", "MID_TO"),
        ])

    engine = JobCallbackEngine(manager, tmp_path / "reports",
                               field_categories=lambda *scope: {**_categories(*scope), "field_d": "fundamental"})
    report = engine.on_job_completed(parent)
    assert report["stage2"]["count"] == 4
    assert report["stage34_derivation"] == "ENQUEUED"
    child = manager.get_job(report["children"][0])
    spec = manager.read_job_spec(child, child.spec_paths[0])
    assert child.planned_items == 2 and spec["simulation_mode"] == "FULL"
    assert spec["settings"]["maxTrade"] == "ON" and spec["settings"]["delay"] == 1
    assert {item["parent_baseline_alpha_id"] for item in spec["items"]} == {"HIGH_TO", "MID_TO"}


def test_callback_aggregates_literal_job_prefix_and_durably_derives_stage34(tmp_path):
    manager, parent = _record_job(tmp_path, "QUICK", [
        ("BEST", "rank(field_a)", 1.4, [], "COMPLETED_QUICK"),
        ("CLONE", "rank(field_a)", 1.25, [], "COMPLETED_QUICK"),
        ("GATE1", "rank(field_b)", 0.8, [], "COMPLETED_QUICK"),
        ("NEGATIVE", "rank(field_b)", -2.5, [], "COMPLETED_QUICK"),
        (None, "rank(field_b)", None, [], "DEDUP_SKIPPED"),
        (None, "rank(field_b)", None, [], "RESULTS_UNOBSERVED"),
        (None, "rank(field_b)", None, [], "FAILED_TECH"),
    ])
    ring_path = tmp_path / "route1_dual_ring_state.json"
    ring_path.write_text(json.dumps({"stage12_evidence": {"EUR/TOP1200": {
        "R1-experimental": {"blind_samples": 96, "hits_ge_080": 0, "hits_ge_125": 0},
    }}}), encoding="utf-8")
    engine = JobCallbackEngine(manager, tmp_path / "reports", field_categories=_categories)
    report = engine.on_job_completed(parent)
    assert (report["planned_total"], report["completed"], report["dedup_skipped"], report["unobserved"], report["failed"]) == (7, 4, 1, 1, 1)
    assert report["elapsed_minutes"] == 60 and report["throughput_per_hour"] == 4
    assert report["stage1"] == {"count": 3, "hit_rate": .75, "top_ids": ["BEST", "CLONE", "GATE1"]}
    assert report["stage2"]["count"] == 2 and report["stage2"]["pruned_count"] == 1
    assert report["stage2"]["seeds"][0]["alpha_id"] == "BEST"
    child = JobOSManager(manager.db_path).get_job(report["children"][0])
    assert (child.state, child.priority, child.stage_band, child.parent_job_id, child.planned_items) == ("PENDING", 7, "S34", parent.job_id, 1)
    spec = load_normal_spec(Path(child.spec_paths[0]), ["EUR"], 8)
    assert spec["simulation_mode"] == "FULL" and spec["settings"]["maxTrade"] == "ON" and spec["settings"]["delay"] == 1
    assert spec["settings"]["decay"] == 0
    assert spec["items"][0]["refinement"]["round"] == 1
    assert all(item["parent_baseline_alpha_id"] == "BEST" for item in spec["items"])
    assert engine.on_job_completed(parent) == report
    assert engine.ledger_path.read_text(encoding="utf-8").count("| `PARENT` |") == 1
    assert len(manager.list_jobs()) == 2
    recorded = json.loads(ring_path.read_text(encoding="utf-8"))["stage12_evidence"]["EUR/TOP1200"]["R1-experimental"]
    assert recorded == {"blind_samples": 100, "hits_ge_080": 3, "hits_ge_125": 2, "status": "PROMOTE_TO_GOOD"}
    fields = json.loads((tmp_path / "field_scoreboard.json").read_text(encoding="utf-8"))["fields"]
    field = next(iter(fields.values()))
    assert (field["blind_samples"], field["status"]) == (4, "GOOD_FIELD")


def test_callback_records_hard_pass_candidates_and_auto_enqueues_priority_pc(tmp_path):
    manager, parent = _record_job(tmp_path, "FULL", [
        ("READY", "rank(field_a)", 1.8, _checks(), "COMPLETED_FULL"),
        ("HIGH", "rank(field_a)", 1.8, _checks(), "COMPLETED_FULL"),
        ("NOPNL", "rank(field_a)", 1.8, _checks(), "COMPLETED_FULL"),
        ("NOEFFECTIVE", "rank(field_a)", 1.8, _checks(effective=0), "COMPLETED_FULL"),
        ("THREE", "min(rank(field_a), min(rank(field_b), rank(field_c)))", 1.8, _checks(), "COMPLETED_FULL"),
        ("NOEVIDENCE", "rank(field_unknown)", 1.8, _checks(), "COMPLETED_FULL"),
        ("FAIL", "rank(field_a)", 1.8, _checks(fail="LOW_FITNESS"), "COMPLETED_FULL"),
        ("MISSING", "rank(field_a)", 1.8, _checks()[1:], "COMPLETED_FULL"),
        ("SPEC", "rank(field_spec)", 1.8, _checks(), "COMPLETED_FULL"),
    ], spec_categories=[[]] * 8 + [["analyst"]])
    root = tmp_path / "reports"
    report = JobCallbackEngine(manager, root, field_categories=_categories).on_job_completed(parent)
    candidates = {row["alpha_id"]: row for row in report["stage3"]["candidates"]}
    assert candidates.keys() == {"READY", "HIGH", "NOPNL"}
    assert all(row["daily_final_state"] == "PENDING_DAILY_FINAL" for row in candidates.values())
    pc_jobs = [job for job in manager.list_jobs() if job.stage_band == "EXCLUSIVE_PC"]
    assert len(pc_jobs) == 1
    assert pc_jobs[0].job_id == f"AUTO-PC-{parent.job_id}"
    assert pc_jobs[0].priority == 1
    assert pc_jobs[0].handoff == "NEXT_BATCH"
    assert pc_jobs[0].auto_pc is True
    assert set(pc_jobs[0].alpha_ids) == {"READY", "HIGH", "NOPNL"}
    assert report["children"] == [pc_jobs[0].job_id]
    assert has_work(root, manager.db_path, "2026-12-03")
    with closing(_connect(manager.db_path)) as db:
        assert ("READY", "QUEUED") in [tuple(row) for row in db.execute(
            "SELECT alpha_id,state FROM job_os_daily_final"
        )]
    fields = json.loads((tmp_path / "field_scoreboard.json").read_text(encoding="utf-8"))["fields"]
    field = next(iter(fields.values()))
    assert (field["blind_samples"], field["status"]) == (0, "CHAMPION_FIELD")


def test_full_queue_does_not_block_completion_callback(tmp_path):
    manager, parent = _record_job(tmp_path, "QUICK", [("BEST", "rank(field_a)", 1.4, [], "COMPLETED_QUICK")])
    spec_path = tmp_path / "NEXT-001.json"
    spec_path.write_text(json.dumps({"batch_id": spec_path.stem, "region": "EUR", "universe": "TOP1200",
                                     "simulation_mode": "QUICK", "items": [{}] * 10}), encoding="utf-8")
    manager.enqueue_job("NEXT", "Next", "EUR", "TOP1200", "S12", "QUICK", "NEXT-", 10, spec_paths=[spec_path], daily_hard_cap=1)
    engine = JobCallbackEngine(manager, tmp_path / "reports", field_categories=_categories)
    report = engine.on_job_completed(parent, daily_hard_cap=1)
    assert report["stage34_derivation"] == "BLOCKED_QUEUE_CAPACITY"
    assert report["children"] == []
    assert not engine.inbox_dir.exists()


def test_callback_can_derive_near_line_one_fail_with_two_known_categories(tmp_path):
    expression = "min(rank(field_a), rank(field_b))"
    manager, parent = _record_job(tmp_path, "QUICK", [
        ("NEAR", expression, 1.2, _checks(effective=2, fail="LOW_SHARPE"), "COMPLETED_QUICK"),
    ])
    report = JobCallbackEngine(manager, tmp_path / "reports", field_categories=_categories).on_job_completed(parent)
    assert report["stage2"]["count"] == 0
    assert report["stage2"]["near_line_seeds"][0]["alpha_id"] == "NEAR"
    child = manager.get_job(report["children"][0])
    spec = load_normal_spec(Path(child.spec_paths[0]), ["EUR"], 8)
    assert spec["items"][0]["categories"] == ["analyst", "fundamental"]
