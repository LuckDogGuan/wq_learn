"""Unit tests for drain audit, Big-4 queue refill diagnostics, and daily 4,800 acceptance."""
from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

import pytest

from wq_research_v2.config_loader import REPO_ROOT
from wq_research_v2.job_os_daily_acceptance import (
    BIG4_REGIONS,
    build_daily_acceptance_report,
    summarize_region_supply,
)
from wq_research_v2.job_os_daily_final import SCHEMA as DAILY_FINAL_SCHEMA
from wq_research_v2.job_os_manager import JobOSManager
from wq_research_v2.ledger_store import LedgerStore
from wq_research_v2.multiday_queue import BIG4_REGION_ORDER, refill_queue
from wq_research_v2.runtime_control import (
    DRAIN_CONFIRMED_PREFIX,
    platform_drain_audit,
    platform_drain_blockers,
)
from wq_research_v2.sim_runner import JOB_OS_COMPLETION_UNCONFIRMED


def _write_spec(path: Path, batch_id: str, region: str, universe: str, mode: str, count: int) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "batch_id": batch_id,
                "region": region,
                "universe": universe,
                "simulation_mode": mode,
                "settings": {
                    "instrumentType": "EQUITY",
                    "region": region,
                    "universe": universe,
                    "delay": 1,
                    "neutralization": "SUBINDUSTRY",
                    "decay": 0,
                    "maxTrade": "ON",
                    "truncation": 0.06,
                    "simulationMode": mode,
                },
                "items": [{"expression": f"rank(close_{i})"} for i in range(count)],
            }
        ),
        encoding="utf-8",
    )
    return path


def _seed_sim_task(
    ledger: LedgerStore,
    *,
    task_id: str,
    batch_id: str,
    region: str = "EUR",
    universe: str = "TOP1200",
    simulation_mode: str = "FULL",
    status: str = "COMPLETED_FULL",
    alpha_id: str | None = None,
    reconcile_attempts: int = 0,
    error_reason: str | None = None,
    submitted_at_utc: str | None = None,
    completed_at_utc: str | None = None,
    est_platform_date: str = "2026-12-14",
    progress_url: str | None = None,
) -> None:
    if not ledger.has_batch(batch_id):
        ledger.create_batch(
            batch_id=batch_id,
            hypothesis_id="h-test",
            queue_type="NORMAL",
            source_side="ADMIN_ORIGINAL",
            region=region,
            universe=universe,
            delay=1,
            simulation_mode=simulation_mode,
            slots_required=1,
            est_platform_date=est_platform_date,
        )
    if progress_url is not None:
        ledger.update_batch_progress(batch_id, "RUNNING", progress_url)
    ledger.upsert_sim_task(
        {
            "task_id": task_id,
            "batch_id": batch_id,
            "payload_fingerprint": f"fp-{task_id}",
            "canonical_dedup_key": f"dk-{task_id}",
            "source_side": "ADMIN_ORIGINAL",
            "queue_type": "NORMAL",
            "region": region,
            "universe": universe,
            "delay": 1,
            "simulation_mode": simulation_mode,
            "expression": f"rank(field_{task_id})",
            "settings_json": json.dumps({"region": region, "universe": universe, "delay": 1}),
            "status": status,
            "alpha_id": alpha_id,
            "sharpe": 1.85 if status.startswith("COMPLETED") else None,
            "fitness": 1.45 if status.startswith("COMPLETED") else None,
            "turnover": 0.12 if status.startswith("COMPLETED") else None,
            "margin": 0.0015 if status.startswith("COMPLETED") else None,
            "reconcile_attempts": reconcile_attempts,
            "error_reason": error_reason,
            "submitted_at_utc": submitted_at_utc,
            "completed_at_utc": completed_at_utc,
            "est_platform_date": est_platform_date,
        }
    )


def test_platform_drain_audit_distinguishes_inflight_unconfirmed_and_drain_confirmed(tmp_path: Path) -> None:
    empty_db = tmp_path / "empty.db"
    with closing(sqlite3.connect(empty_db)) as conn:
        audit_empty = platform_drain_audit(conn)
        assert audit_empty["can_enter_final"] is True
        assert audit_empty["inflight_batch_count"] == 0
        assert audit_empty["unconfirmed_unobserved_batch_count"] == 0
        assert audit_empty["drain_confirmed_unobserved_batch_count"] == 0
        assert audit_empty["inflight_batches"] == []

    db_path = tmp_path / "ledger.db"
    with closing(LedgerStore(db_path)) as ledger:
        manager = JobOSManager(db_path)
        for job_id, batch_id in (
            ("JOB-INF", "JOB-INF-000"),
            ("JOB-UNC", "JOB-UNC-000"),
            ("JOB-CNF", "JOB-CNF-000"),
        ):
            spec = _write_spec(tmp_path / f"{batch_id}.json", batch_id, "GLB", "TOPDIV3000", "FULL", 2)
            manager.enqueue_job(job_id, job_id, "GLB", "TOPDIV3000", "S34", "FULL", f"{job_id}-", 2, spec_paths=[spec])

        _seed_sim_task(
            ledger,
            task_id="t-inf-1",
            batch_id="JOB-INF-000",
            region="GLB",
            universe="TOPDIV3000",
            status="SUBMITTED",
            submitted_at_utc="2026-12-14T08:00:00+00:00",
            progress_url="https://api.worldquantbrain.com/simulations/abc",
        )
        _seed_sim_task(
            ledger,
            task_id="t-inf-2",
            batch_id="JOB-INF-000",
            region="GLB",
            universe="TOPDIV3000",
            status="PENDING_RECONCILE",
            submitted_at_utc="2026-12-14T08:05:00+00:00",
        )
        _seed_sim_task(
            ledger,
            task_id="t-unc-1",
            batch_id="JOB-UNC-000",
            region="GLB",
            universe="TOPDIV3000",
            status="RESULTS_UNOBSERVED",
            reconcile_attempts=1,
            error_reason=f"{JOB_OS_COMPLETION_UNCONFIRMED}: timeout after 360s",
            submitted_at_utc="2026-12-14T07:00:00+00:00",
            progress_url="https://api.worldquantbrain.com/simulations/unc",
        )
        _seed_sim_task(
            ledger,
            task_id="t-cnf-1",
            batch_id="JOB-CNF-000",
            region="GLB",
            universe="TOPDIV3000",
            status="RESULTS_UNOBSERVED",
            reconcile_attempts=1,
            error_reason=(
                f"{DRAIN_CONFIRMED_PREFIX}2026-12-14T02:35:30+00:00: auto progress HTTP 404 | "
                f"{JOB_OS_COMPLETION_UNCONFIRMED}: timeout"
            ),
            submitted_at_utc="2026-12-14T01:10:00+00:00",
            progress_url="https://api.worldquantbrain.com/simulations/cnf",
        )

        audit = platform_drain_audit(ledger._conn)
        assert audit["can_enter_final"] is False
        assert audit["inflight_batch_count"] == 1
        assert audit["unconfirmed_unobserved_batch_count"] == 1
        assert audit["drain_confirmed_unobserved_batch_count"] == 1

        inf = audit["inflight_batches"][0]
        assert inf["batch_id"] == "JOB-INF-000"
        assert inf["statuses"] == ["PENDING_RECONCILE", "SUBMITTED"]
        assert inf["task_count"] == 2
        assert inf["has_progress_url"] is True
        assert inf["last_submitted_at_utc"] == "2026-12-14T08:05:00+00:00"
        assert inf["drain_confirmed"] is False
        assert inf["strategy_result_recovered"] is False
        assert inf["blocks_final"] is True

        unc = audit["unconfirmed_unobserved_batches"][0]
        assert unc["batch_id"] == "JOB-UNC-000"
        assert unc["max_reconcile_attempts"] == 1
        assert unc["drain_confirmed"] is False
        assert unc["strategy_result_recovered"] is False
        assert unc["blocks_final"] is True

        cnf = audit["drain_confirmed_unobserved_batches"][0]
        assert cnf["batch_id"] == "JOB-CNF-000"
        assert cnf["max_reconcile_attempts"] == 1
        assert cnf["drain_confirmed"] is True
        assert cnf["strategy_result_recovered"] is False
        assert cnf["counted_as_strategy_failure"] is False
        assert cnf["do_not_recheck_or_resend"] is True
        assert cnf["blocks_final"] is False

        # Drain inflight and confirm unconfirmed batch -> can_enter_final becomes True
        with ledger._lock, ledger._conn:
            ledger._conn.execute(
                "UPDATE sim_tasks SET status='COMPLETED_FULL', completed_at_utc='2026-12-14T09:00:00+00:00' WHERE batch_id='JOB-INF-000'"
            )
            ledger._conn.execute(
                "UPDATE sim_tasks SET error_reason=? WHERE batch_id='JOB-UNC-000'",
                (f"{DRAIN_CONFIRMED_PREFIX}2026-12-14T09:05:00+00:00: manual confirm",),
            )

        assert platform_drain_blockers(ledger._conn) == []
        after = platform_drain_audit(ledger._conn)
        assert after["can_enter_final"] is True
        assert after["inflight_batch_count"] == 0
        assert after["unconfirmed_unobserved_batch_count"] == 0
        assert after["drain_confirmed_unobserved_batch_count"] == 2


def test_big4_refill_diagnostics_skips_missing_glb_top3000_when_theme_ready_and_excludes_small_regions(
    tmp_path: Path,
) -> None:
    policy = json.loads((REPO_ROOT / "goal" / "run_config.json").read_text(encoding="utf-8"))["job_os_policy"]
    assert policy["active_rolling_region_order"] == ["EUR", "USA", "GLB", "ASI"]
    assert policy["region_order"] == ["EUR", "USA", "GBR", "IND", "ASI"]

    root = tmp_path / "job_os"
    metadata = root / "metadata"
    metadata.mkdir(parents=True)
    # Theme GLB-TOPDIV3000 exists, regular GLB.json does NOT exist; IND and GBR exist but must NOT be refilled.
    theme_rows = [
        {
            "id": "anl10_cpsfy2_pred_surps_v1_6286",
            "dataset_id": "analyst10",
            "category_id": "analyst",
            "type": "MATRIX",
            "coverage": 0.95,
            "dateCoverage": 0.95,
            "officialTheme3x": True,
            "expectedMergedMultiplier": 3.4,
        },
        {
            "id": "mws36_sentiment_positive_confidence",
            "dataset_id": "news36",
            "category_id": "news",
            "type": "MATRIX",
            "coverage": 0.90,
            "dateCoverage": 0.90,
            "officialTheme3x": True,
            "expectedMergedMultiplier": 3.3,
        },
    ]
    (metadata / "GLB-TOPDIV3000.json").write_text(
        json.dumps(
            {
                "region": "GLB",
                "universe": "TOPDIV3000",
                "delay": 1,
                "source": "theme fixture",
                "fields": theme_rows,
            }
        ),
        encoding="utf-8",
    )
    for region, universe in (
        ("EUR", "TOP1200"),
        ("USA", "TOP3000"),
        ("ASI", "MINVOL1M"),
        ("IND", "TOP500"),
        ("GBR", "TOP700"),
    ):
        rows = [
            {
                "id": f"f_{region}_{i}",
                "dataset_id": f"ds{i // 2}",
                "category_id": "fundamental",
                "type": "MATRIX",
                "coverage": 0.9,
                "dateCoverage": 0.8,
            }
            for i in range(8)
        ]
        (metadata / f"{region}.json").write_text(
            json.dumps(
                {
                    "region": region,
                    "universe": universe,
                    "delay": 1,
                    "source": "fixture",
                    "fields": rows,
                }
            ),
            encoding="utf-8",
        )

    db_path = tmp_path / "queue.db"
    with closing(LedgerStore(db_path)) as ledger:
        manager = JobOSManager(db_path)
        # Seed a suspended IND job and frozen GBR job to ensure they are excluded from executable_runway_before
        ind_spec = _write_spec(tmp_path / "IND-HOLD-000.json", "IND-HOLD-000", "IND", "TOP500", "QUICK", 6)
        gbr_spec = _write_spec(tmp_path / "GBR-HOLD-000.json", "GBR-HOLD-000", "GBR", "TOP700", "QUICK", 4)
        manager.enqueue_job("IND-HOLD", "ind hold", "IND", "TOP500", "S12", "QUICK", "IND-HOLD-", 6, spec_paths=[ind_spec])
        manager.enqueue_job("GBR-HOLD", "gbr hold", "GBR", "TOP700", "S12", "QUICK", "GBR-HOLD-", 4, spec_paths=[gbr_spec])
        manager.suspend_job("IND-HOLD", "pause small region")
        manager.freeze_job("GBR-HOLD", "freeze small region")

        # cap=8, target_days=6 (48 items): theme_target=min(6,6)*8=48 -> limit theme via target_days=7 (56) and max=10 (80)
        # Wait: policy theme_target_days=6.0, so with target_days=10.0, max_runway_days=10.0, cap=8:
        # total_reserved=10, max_items=80 -> capacity=70, theme_target=48 -> 48 GLB theme + remaining 22 across EUR(16), USA(6)
        # Better: use cap=4, target_days=9.0 -> desired=36, max_runway_days=10.0 -> max_items=40, reserved=10 -> capacity=30.
        # To guarantee ASI also gets refilled in cycle 1:
        # Use today_est="2026-12-14", cap=8, target_days=10.0 -> theme_target=48, EUR=16, USA=8, GLB(skipped), ASI=8 => total 80.
        # Since reserved=10, let's suspend/freeze 2-item jobs so capacity=76 >= 48+16+8+4!
        manager.unfreeze_job("GBR-HOLD")
        manager.delete_job("GBR-HOLD")
        manager.resume_job("IND-HOLD")
        manager.delete_job("IND-HOLD")

        ind_spec2 = _write_spec(tmp_path / "IND-HOLD2-000.json", "IND-HOLD2-000", "IND", "TOP500", "QUICK", 2)
        gbr_spec2 = _write_spec(tmp_path / "GBR-HOLD2-000.json", "GBR-HOLD2-000", "GBR", "TOP700", "QUICK", 2)
        manager.enqueue_job("IND-HOLD2", "ind hold", "IND", "TOP500", "S12", "QUICK", "IND-HOLD2-", 2, spec_paths=[ind_spec2])
        manager.enqueue_job("GBR-HOLD2", "gbr hold", "GBR", "TOP700", "S12", "QUICK", "GBR-HOLD2-", 2, spec_paths=[gbr_spec2])
        manager.suspend_job("IND-HOLD2", "pause")
        manager.freeze_job("GBR-HOLD2", "freeze")

        res = refill_queue(
            manager,
            root,
            BIG4_REGION_ORDER,
            ledger,
            8,
            target_days=10.0,
            low_waterline_days=3.0,
            max_runway_days=10.0,
            today_est="2026-12-14",
        )
        assert res["region_order"] == ["EUR", "USA", "GLB", "ASI"]
        assert res["big4_only"] is True
        assert res["executable_runway_before"] == 0
        assert res["suspended_or_frozen_excluded"] == 4
        assert res["triggered"] is True
        assert res["trigger_reason"] == "BELOW_LOW_WATERLINE"
        assert res["blocked"] is None
        assert res["theme_queued"] == 48
        assert res["queued"] == 76  # 48 GLB theme + 16 EUR + 8 USA + 4 ASI (GLB/TOP3000 skipped without blocking ASI!)

        new_regions = {manager.get_job(jid).region for jid in res["jobs"]}
        assert new_regions == {"GLB", "EUR", "USA", "ASI"}
        assert not (new_regions & {"IND", "GBR"})

        # Next call is above low waterline -> triggered=False, trigger_reason="ABOVE_WATERLINE"
        second = refill_queue(
            manager,
            root,
            BIG4_REGION_ORDER,
            ledger,
            8,
            target_days=10.0,
            low_waterline_days=3.0,
            max_runway_days=10.0,
            today_est="2026-12-14",
        )
        assert second["triggered"] is False
        assert second["trigger_reason"] == "ABOVE_WATERLINE"
        assert second["queued"] == 0
        assert second["executable_runway_before"] == 76
        assert second["suspended_or_frozen_excluded"] == 4


def test_summarize_region_supply_statuses_and_non_big4_alerts(tmp_path: Path) -> None:
    db_path = tmp_path / "supply.db"
    now_utc = datetime(2026, 12, 14, 14, 0, tzinfo=timezone.utc)  # NY day = 2026-12-14
    with closing(LedgerStore(db_path)) as ledger:
        manager = JobOSManager(db_path)
        specs = [
            ("USA-S12", "USA", "TOP3000", "S12", "QUICK", 10, "PENDING"),
            ("USA-S34", "USA", "TOP3000", "S34", "FULL", 5, "RUNNING"),
            ("EUR-S12", "EUR", "TOP1200", "S12", "QUICK", 20, "PENDING"),
            ("GLB-SUSP", "GLB", "TOPDIV3000", "S12", "QUICK", 12, "SUSPENDED"),
            ("GLB-FRZ", "GLB", "TOPDIV3000", "S34", "FULL", 8, "FROZEN"),
            ("ASI-S12", "ASI", "MINVOL1M", "S12", "QUICK", 40, "PENDING"),
            ("IND-RUN", "IND", "TOP500", "S12", "QUICK", 15, "PENDING"),
            ("GBR-SUSP", "GBR", "TOP700", "S12", "QUICK", 9, "SUSPENDED"),
        ]
        for job_id, reg, univ, band, mode, cnt, target_state in specs:
            sp = _write_spec(tmp_path / f"{job_id}-000.json", f"{job_id}-000", reg, univ, mode, cnt)
            manager.enqueue_job(job_id, job_id, reg, univ, band, mode, f"{job_id}-", cnt, spec_paths=[sp])
            if target_state == "RUNNING":
                manager.start_job(job_id)
            elif target_state == "SUSPENDED":
                manager.suspend_job(job_id, "hold")
            elif target_state == "FROZEN":
                manager.freeze_job(job_id, "freeze")

        # Historical completions in past 7 complete NY days (2026-12-07..2026-12-13):
        # USA: 10 completions on 2026-12-13 -> avg 10/day -> 15 / 10 = 1.5d -> LOW_RUNWAY
        for i in range(10):
            _seed_sim_task(
                ledger,
                task_id=f"usa-hist-{i}",
                batch_id="HIST-USA-000",
                region="USA",
                universe="TOP3000",
                simulation_mode="QUICK",
                status="COMPLETED_QUICK",
                completed_at_utc="2026-12-13T18:00:00+00:00",
                est_platform_date="2026-12-13",
            )
        # ASI: 5 completions on 2026-12-12, 5 on 2026-12-13 -> avg 5/day -> 40 / 5 = 8.0d -> OK
        for i in range(5):
            _seed_sim_task(
                ledger,
                task_id=f"asi-hist-a-{i}",
                batch_id="HIST-ASI-A",
                region="ASI",
                universe="MINVOL1M",
                simulation_mode="QUICK",
                status="COMPLETED_QUICK",
                completed_at_utc="2026-12-12T18:00:00+00:00",
                est_platform_date="2026-12-12",
            )
            _seed_sim_task(
                ledger,
                task_id=f"asi-hist-b-{i}",
                batch_id="HIST-ASI-B",
                region="ASI",
                universe="MINVOL1M",
                simulation_mode="QUICK",
                status="COMPLETED_QUICK",
                completed_at_utc="2026-12-13T18:00:00+00:00",
                est_platform_date="2026-12-13",
            )
        # EUR has NO historical completions in lookback -> PENDING_ESTIMATE
        # Inflight task in GLB
        _seed_sim_task(
            ledger,
            task_id="glb-inf-1",
            batch_id="INF-GLB-000",
            region="GLB",
            universe="TOPDIV3000",
            simulation_mode="FULL",
            status="SUBMITTED",
            submitted_at_utc="2026-12-14T10:00:00+00:00",
        )

        summary = summarize_region_supply(
            ledger._conn,
            manager,
            daily_hard_cap=100,
            lookback_days=7,
            now_utc=now_utc,
        )
        assert tuple(summary["big4"].keys()) == BIG4_REGIONS

        usa = summary["big4"]["USA"]
        assert usa["s12_runnable"] == 10 and usa["s34_runnable"] == 5 and usa["executable_total"] == 15
        assert usa["recent_daily_consumption"] == 10.0
        assert usa["estimated_runway_days"] == 1.5
        assert usa["runway_status"] == "LOW_RUNWAY"

        eur = summary["big4"]["EUR"]
        assert eur["executable_total"] == 20
        assert eur["recent_daily_consumption"] is None
        assert eur["estimated_runway_days"] is None
        assert eur["runway_status"] == "PENDING_ESTIMATE"

        glb = summary["big4"]["GLB"]
        assert glb["executable_total"] == 0
        assert glb["suspended"] == 12 and glb["frozen"] == 8 and glb["inflight"] == 1
        assert glb["zero_supply"] is True
        assert glb["estimated_runway_days"] == 0.0
        assert glb["runway_status"] == "ZERO_SUPPLY"

        asi = summary["big4"]["ASI"]
        assert asi["executable_total"] == 40
        assert asi["recent_daily_consumption"] == 5.0
        assert asi["estimated_runway_days"] == 8.0
        assert asi["runway_status"] == "OK"

        # Suspended/frozen must NOT be counted in executable totals
        assert summary["big4_executable_total"] == 15 + 20 + 0 + 40
        assert summary["big4_executable_days"] == 0.75
        assert summary["refill_recommended"] is True
        assert summary["all_executable_total"] == 75 + 15
        assert summary["all_executable_days"] == 0.9
        assert summary["non_big4_runnable_regions"] == ["IND"]
        assert summary["other_regions"]["GBR"]["suspended"] == 9
        assert summary["other_regions"]["GBR"]["executable_total"] == 0


def test_build_daily_acceptance_report_ny_dst_reconciliation_deliveries_and_readonly(tmp_path: Path) -> None:
    db_path = tmp_path / "acceptance.db"
    with closing(LedgerStore(db_path)) as ledger:
        ledger._conn.executescript(DAILY_FINAL_SCHEMA)
        ledger._conn.commit()

        # Winter NY day 2026-12-14 -> [2026-12-14T05:00:00+00:00, 2026-12-15T05:00:00+00:00)
        # 1. Exact start boundary -> INCLUDED (EUR QUICK)
        _seed_sim_task(
            ledger,
            task_id="t-start",
            batch_id="B-EUR-1",
            region="EUR",
            universe="TOP1200",
            simulation_mode="QUICK",
            status="COMPLETED_QUICK",
            submitted_at_utc="2026-12-14T05:00:00+00:00",
            completed_at_utc="2026-12-14T05:00:00+00:00",
        )
        # 2. Exact end boundary -> EXCLUDED (belongs to 2026-12-15)
        _seed_sim_task(
            ledger,
            task_id="t-end-excl",
            batch_id="B-EUR-1",
            region="EUR",
            universe="TOP1200",
            simulation_mode="QUICK",
            status="COMPLETED_QUICK",
            submitted_at_utc="2026-12-15T04:50:00+00:00",
            completed_at_utc="2026-12-15T05:00:00+00:00",
        )
        # 3. Cross-day recovery Big-4 FULL (submitted yesterday, completed today)
        _seed_sim_task(
            ledger,
            task_id="t-full-1",
            batch_id="B-GLB-1",
            region="GLB",
            universe="TOPDIV3000",
            simulation_mode="FULL",
            status="COMPLETED_FULL",
            alpha_id="A_NEW_1",
            submitted_at_utc="2026-12-14T04:30:00+00:00",
            completed_at_utc="2026-12-14T06:00:00+00:00",
        )
        # 4. Same-day Big-4 FULL
        _seed_sim_task(
            ledger,
            task_id="t-full-2",
            batch_id="B-USA-1",
            region="USA",
            universe="TOP3000",
            simulation_mode="FULL",
            status="COMPLETED_FULL",
            alpha_id="A_REPL_1",
            submitted_at_utc="2026-12-14T10:00:00+00:00",
            completed_at_utc="2026-12-14T10:30:00+00:00",
        )
        # 5. Inventory rescue FULL completed 3 days ago (not part of today's completed_full denominator!)
        _seed_sim_task(
            ledger,
            task_id="t-hist-rescue",
            batch_id="B-ASI-OLD",
            region="ASI",
            universe="MINVOL1M",
            simulation_mode="FULL",
            status="COMPLETED_FULL",
            alpha_id="A_NEW_RESCUE",
            submitted_at_utc="2026-12-11T10:00:00+00:00",
            completed_at_utc="2026-12-11T11:00:00+00:00",
            est_platform_date="2026-12-11",
        )
        # 6. Other-region historical recovery (IND) -> MUST NOT count toward Big-4 completed_total
        _seed_sim_task(
            ledger,
            task_id="t-ind-rec",
            batch_id="B-IND-1",
            region="IND",
            universe="TOP500",
            simulation_mode="QUICK",
            status="COMPLETED_QUICK",
            submitted_at_utc="2026-12-14T03:00:00+00:00",
            completed_at_utc="2026-12-14T07:00:00+00:00",
        )
        # 7. Inflight, failed, unobserved (drain_confirmed + unconfirmed)
        _seed_sim_task(
            ledger,
            task_id="t-inflight",
            batch_id="B-EUR-2",
            region="EUR",
            status="SUBMITTED",
            submitted_at_utc="2026-12-14T12:00:00+00:00",
        )
        _seed_sim_task(
            ledger,
            task_id="t-fail",
            batch_id="B-EUR-2",
            region="EUR",
            status="FAILED_TECH",
            submitted_at_utc="2026-12-14T12:05:00+00:00",
        )
        _seed_sim_task(
            ledger,
            task_id="t-unobs-cnf",
            batch_id="B-EUR-2",
            region="EUR",
            status="RESULTS_UNOBSERVED",
            reconcile_attempts=1,
            error_reason=f"{DRAIN_CONFIRMED_PREFIX}2026-12-14T13:00:00+00:00: HTTP 404",
            submitted_at_utc="2026-12-14T12:10:00+00:00",
        )
        _seed_sim_task(
            ledger,
            task_id="t-unobs-unc",
            batch_id="B-EUR-2",
            region="EUR",
            status="RESULTS_UNOBSERVED",
            reconcile_attempts=1,
            error_reason=f"{JOB_OS_COMPLETION_UNCONFIRMED}: stall",
            submitted_at_utc="2026-12-14T12:15:00+00:00",
        )

        # Rate limit event for 2026-12-14
        ledger.record_ratelimit_event(
            observed_at_utc="2026-12-14T12:20:00+00:00",
            est_platform_date="2026-12-14",
            endpoint="/simulations",
            http_status=201,
            limit_val=5000,
            remaining_val=3456,
            reset_val=10.0,
            retry_after_val=None,
            wait_applied_sec=0.0,
            raw_headers_json=json.dumps({"x-ratelimit-limit-day": "5000", "x-ratelimit-remaining-day": "3456"}),
        )

        # Daily final rows:
        # Prior NY day READY for A_PRIOR_EXIST so it cannot be counted as NEW today
        final_rows = [
            ("2026-12-13", "A_PRIOR_EXIST", "t-prior", "READY", {"region": "EUR", "sc": 0.4, "pc": 0.5, "shipment": "NEW"}),
            # Today's 2 NEW (1 attributable to today's FULL + 1 inventory rescue)
            ("2026-12-14", "A_NEW_1", "t-full-1", "READY", {"region": "GLB", "sc": 0.42, "pc": 0.55, "shipment": "NEW", "conflicts": {}}),
            ("2026-12-14", "A_NEW_RESCUE", "t-hist-rescue", "READY", {"region": "ASI", "sc": 0.38, "pc": 0.61, "shipment": "NEW", "conflicts": {}}),
            # Today's 1 REPLACEMENT (must NOT increment independent_delivered_count)
            ("2026-12-14", "A_REPL_1", "t-full-2", "READY", {"region": "USA", "sc": 0.35, "pc": 0.58, "shipment": "REPLACEMENT", "conflicts": {"OLD1": 0.78}}),
            # Today's 1 EXISTING (explicit) + 1 prior READY reappearing
            ("2026-12-14", "A_EXIST_1", "t-full-2", "READY", {"region": "EUR", "sc": 0.31, "pc": 0.52, "shipment": "EXISTING"}),
            ("2026-12-14", "A_PRIOR_EXIST", "t-prior", "READY", {"region": "EUR", "sc": 0.40, "pc": 0.50, "shipment": "NEW"}),
            # Non-Big4 READY (IND) -> other_region_ready
            ("2026-12-14", "A_IND_1", "t-ind-rec", "READY", {"region": "IND", "sc": 0.30, "pc": 0.40, "shipment": "NEW"}),
            # Pending review items: PC_RESCUE + invalid READY with PC >= 0.70
            ("2026-12-14", "A_RESCUE_1", "t-full-2", "PC_RESCUE", {"region": "EUR", "sc": 0.44, "pc": 0.74}),
            ("2026-12-14", "A_BAD_PC", "t-full-2", "READY", {"region": "EUR", "sc": 0.41, "pc": 0.72, "shipment": "NEW"}),
        ]
        with ledger._lock, ledger._conn:
            for ny_d, aid, tid, st, ev in final_rows:
                ledger._conn.execute(
                    "INSERT INTO job_os_daily_final VALUES (?, ?, ?, ?, ?, ?)",
                    (ny_d, aid, tid, st, json.dumps(ev), "2026-12-14T16:00:00+00:00"),
                )

        # Summer NY day 2026-07-15 -> [2026-07-15T04:00:00+00:00, 2026-07-16T04:00:00+00:00)
        _seed_sim_task(
            ledger,
            task_id="t-summer-in",
            batch_id="B-SUM-1",
            region="USA",
            universe="TOP3000",
            simulation_mode="QUICK",
            status="COMPLETED_QUICK",
            submitted_at_utc="2026-07-15T04:15:00+00:00",
            completed_at_utc="2026-07-15T04:30:00+00:00",
            est_platform_date="2026-07-15",
        )

    report = build_daily_acceptance_report(
        db_path,
        ny_day="2026-12-14",
        daily_target=3,
        independent_target=3,
        as_of=datetime(2026, 12, 14, 17, 0, tzinfo=timezone.utc),
    )
    assert report["ny_day"] == "2026-12-14"
    assert report["is_dst"] is False
    assert report["ny_rollover_cst"] == "13:00 CST"
    assert report["start_utc"] == "2026-12-14T05:00:00+00:00"
    assert report["end_utc"] == "2026-12-15T05:00:00+00:00"

    assert report["big4"]["completed_quick"] == 1
    assert report["big4"]["completed_full"] == 2
    assert report["big4"]["completed_total"] == 3
    assert report["big4"]["gap_to_target"] == 0
    assert report["other_regions_recovery"]["completed_total"] == 1
    assert report["other_regions_recovery"]["by_region"]["IND"]["completed_quick"] == 1
    assert report["all_regions_completed_total"] == 4
    assert report["cross_day_recovery_count"] == 2  # t-full-1 and t-ind-rec
    assert report["dispatched_on_ny_day"] == 7  # t-start, t-end-excl(sub 04:50), t-full-2, t-inflight, t-fail, t-unobs-cnf, t-unobs-unc
    assert report["inflight_count"] == 1
    assert report["failed_count"] == 1
    assert report["results_unobserved"] == {"total": 2, "drain_confirmed": 1, "unconfirmed": 1}

    # Strict NEW vs REPLACEMENT vs EXISTING accounting (2 NEW + 1 REPLACEMENT vs target 3 -> 2/3, NOT met!)
    assert [x["alpha_id"] for x in report["deliveries"]["new"]] == ["A_NEW_1", "A_NEW_RESCUE"]
    assert [x["alpha_id"] for x in report["deliveries"]["replacement"]] == ["A_REPL_1"]
    assert {x["alpha_id"] for x in report["deliveries"]["existing"]} == {"A_EXIST_1", "A_PRIOR_EXIST"}
    assert [x["alpha_id"] for x in report["deliveries"]["other_region_ready"]] == ["A_IND_1"]
    assert {x["alpha_id"] for x in report["deliveries"]["pending_review"]} == {"A_RESCUE_1", "A_BAD_PC"}

    assert report["independent_delivered_count"] == 2
    assert report["independent_target"] == 3
    assert report["independent_gap"] == 1
    assert report["target_backtest_met"] is True
    assert report["target_independent_met"] is False
    assert report["both_targets_met"] is False

    # Same-batch conversion rate: only 1 of 2 NEW is attributable to today's 2 Big-4 FULL (1/2 * 100 = 50.0)
    assert report["per_100_full_independent_rate"] == 50.0
    assert report["cohort_conversion"]["attributable_new_independent"] == 1
    assert report["cohort_conversion"]["inventory_rescue_new_independent"] == 1
    assert report["latest_platform_quota"]["observed"] is True
    assert report["latest_platform_quota"]["remaining_val"] == 3456
    assert report["region_supply"] is None  # managed_jobs table was never created

    # Verify summer DST slice (EDT -> 12:00 CST rollover, 04:00 UTC start) & zero FULL denominator -> PENDING_ESTIMATE
    summer = build_daily_acceptance_report(db_path, ny_day="2026-07-15", daily_target=10, independent_target=2)
    assert summer["is_dst"] is True
    assert summer["ny_rollover_cst"] == "12:00 CST"
    assert summer["start_utc"] == "2026-07-15T04:00:00+00:00"
    assert summer["end_utc"] == "2026-07-16T04:00:00+00:00"
    assert summer["big4"]["completed_quick"] == 1
    assert summer["big4"]["completed_full"] == 0
    assert summer["per_100_full_independent_rate"] is None
    assert summer["conversion_rate_status"] == "PENDING_ESTIMATE"

    # Verify strict read-only behavior: minimal DB with ONLY sim_tasks must not gain any tables
    ro_db = tmp_path / "minimal_ro.db"
    with closing(sqlite3.connect(ro_db)) as conn:
        conn.execute(
            """
            CREATE TABLE sim_tasks (
                task_id TEXT PRIMARY KEY,
                batch_id TEXT,
                region TEXT,
                universe TEXT,
                delay INTEGER,
                simulation_mode TEXT,
                status TEXT,
                error_reason TEXT,
                submitted_at_utc TEXT,
                completed_at_utc TEXT,
                est_platform_date TEXT
            )
            """
        )
        conn.commit()
    ro_report = build_daily_acceptance_report(ro_db, ny_day="2026-12-14", daily_target=4800, independent_target=2)
    assert ro_report["big4"]["completed_total"] == 0
    assert ro_report["region_supply"] is None
    assert ro_report["drain_audit"]["can_enter_final"] is True
    with closing(sqlite3.connect(ro_db)) as conn:
        tables_after = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    assert tables_after == {"sim_tasks"}

    with pytest.raises(ValueError, match="independent_target"):
        build_daily_acceptance_report(ro_db, ny_day="2026-12-14", independent_target=0)
