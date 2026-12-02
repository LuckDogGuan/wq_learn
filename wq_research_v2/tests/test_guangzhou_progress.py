"""Read-only progress and candidate replay against the production ledger schema."""
import importlib.util
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from wq_research_v2.ledger_store import SCHEMA_SQL


_script = Path(__file__).resolve().parents[2] / "scripts" / "ops" / "check_guangzhou_v2.py"
_spec = importlib.util.spec_from_file_location("guangzhou_progress", _script)
progress = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(progress)


def test_progress_and_shadow_are_read_only():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA_SQL)
    conn.executemany("""
        INSERT INTO experiment_batches (
            batch_id, queue_type, source_side, region, universe, delay, simulation_mode,
            slots_required, status, created_at_utc, updated_at_utc, est_platform_date
        ) VALUES (?, 'NORMAL', 'MIXED_4_4', ?, 'TOP3000', 1, 'FULL', 1, 'QUEUED', '', '', ?)
    """, [("current", "USA", "2026-11-28"), ("old", "EUR", "2026-11-27")])

    checks = [
        {"name": "LOW_SHARPE", "result": "PASS"},
        {"name": "LOW_FITNESS", "result": "PASS"},
        {"name": "LOW_2Y_SHARPE", "result": "PASS", "value": 1.72},
        {"name": "PROD_CORRELATION", "result": "FAIL"},
        {"name": "REGULAR_SUBMISSION", "result": "PENDING"},
    ]
    ladder = [{"name": "IS_LADDER_SHARPE", "result": "PASS", "value": 3.21}]
    robust_returns = {"name": "LOW_ROBUST_UNIVERSE_RETURNS", "result": "FAIL", "value": 0.0432}
    robust_sharpe = {"name": "LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO", "result": "FAIL", "value": 1.53}

    rows = [
        ("base", "base", "QUICK", "COMPLETED_QUICK", 1.25, .77, checks, "2026-11-28T17:00:00+00:00"),
        ("edge", "edge", "QUICK", "COMPLETED_QUICK", 1.10, .77, checks, "2026-11-28T18:30:00+00:00"),
        ("full", "edge", "FULL", "COMPLETED_FULL", 1.90, 1.18, checks, "2026-11-28T19:00:00+00:00"),
        ("missing", "missing", "FULL", "COMPLETED_FULL", 1.90, 1.18, ladder, "2026-11-28T19:30:00+00:00"),
        ("returns", "returns", "FULL", "COMPLETED_FULL", 1.90, 1.18, checks + [robust_returns], "2026-11-28T19:45:00+00:00"),
        ("robust", "robust", "FULL", "COMPLETED_FULL", 1.90, 1.18, checks + [robust_returns, robust_sharpe], "2026-11-28T19:45:00+00:00"),
        ("ladder", "ladder", "QUICK", "COMPLETED_QUICK", 1.24, .80, ladder, "2026-11-28T19:00:00+00:00"),
        ("pending", "pending", "QUICK", "PENDING_RECONCILE", None, None, [], None),
    ]
    conn.executemany("""
        INSERT INTO sim_tasks (
            task_id, payload_fingerprint, canonical_dedup_key, simulation_mode, status, sharpe,
            fitness, checks_json, completed_at_utc, batch_id, source_side, queue_type,
            region, universe, delay, expression, settings_json, alpha_id, margin, turnover, est_platform_date
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'current', 'ADMIN_ORIGINAL', 'NORMAL',
                  'USA', 'TOP3000', 1, 'rank(x)', '{"visualization":false}', ?, .001, .10, '2026-11-28')
    """, [(task, task, key, mode, status, sh, fit, json.dumps(raw), at, task)
          for task, key, mode, status, sh, fit, raw, at in rows])
    conn.execute("""
        INSERT INTO sim_tasks (
            task_id, batch_id, payload_fingerprint, canonical_dedup_key, source_side,
            queue_type, region, universe, delay, simulation_mode, expression, settings_json, status
        ) VALUES ('old', 'old', 'old', 'old', 'ADMIN_ORIGINAL', 'NORMAL',
                  'EUR', 'TOP2500', 1, 'QUICK', 'rank(x)', '{}', 'SUBMITTED')
    """)

    conn.execute("PRAGMA query_only=ON")
    now = datetime(2026, 11, 28, 21, tzinfo=timezone.utc)
    report = progress.build_progress_review(conn, now, ["USA", "EUR"])
    usa = report["regions"]["USA"]
    assert usa["completed"] == {"current": {"QUICK": 2, "FULL": 4}, "previous": {"QUICK": 1, "FULL": 0}}
    assert usa["full_hard_pass_ids"] == ["full"]
    assert usa["full_hard_pass_per_100"] == 25
    assert usa["full_checks_unverified"] == 1
    assert usa["full_hard_failures_by_universe"] == {
        "TOP3000": {"LOW_ROBUST_UNIVERSE_RETURNS": 2, "LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO": 1},
    }
    assert usa["active"][0]["status"] == "PENDING_RECONCILE"
    eur = report["regions"]["EUR"]
    assert not eur["no_progress_with_active_work"]
    assert eur["prior_day_active"][0]["platform_date"] == "2026-11-27"

    candidate_report = progress.compare_refinement_seeds(conn, "2026-11-28", ["USA"])["USA"]
    assert candidate_report["sharpe_1_25"]["count"] == 1
    added = candidate_report["added_by_sharpe_1_10"]
    assert added["count"] == added["matched_full"] == added["matched_full_hard_pass"] == 1
    assert added["examples"][0]["alpha_id"] == "edge"
    conn.close()
