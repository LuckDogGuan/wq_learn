#!/usr/bin/env python3
"""Read-only live inspector for Guangzhou wq_research_v2 SQLite ledger & systemd service.

Usage (PowerShell-safe, zero nested quoting):
    Get-Content scripts/ops/check_guangzhou_v2.py | ssh guangzhou "/root/miniconda3/bin/python -"

Never reads credentials, never modifies remote state, minimal RAM footprint.
"""
from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo


DB_PATH = os.environ.get("WQ_V2_DB", "/root/worldquont/data/wq_v2_ledger.db")
LOG_PATH = os.environ.get("WQ_V2_LOG", "/root/worldquont/data/deu_ra_runner.log")
EXPORT_DIR = os.environ.get("WQ_V2_EXPORT_DIR", "/root/worldquont/data/exports")
SERVICE_NAME = os.environ.get("WQ_V2_SERVICE", "worldquant-v2-deu-ra.service")
STAGE4_CHECKS = {"SELF_CORRELATION", "PROD_CORRELATION", "POWER_POOL_CORRELATION", "REGULAR_SUBMISSION"}


def full_hard_check(row: sqlite3.Row, region: str, evaluator) -> tuple[str, list[str]]:
    from wq_research_v2.batch_audit_logger import classify_checks_state
    from wq_research_v2.ra_evaluator import BLOCKING_WARNING_CHECKS
    from wq_research_v2.sim_runner import extract_sharpe_2y_from_checks

    checks = json.loads(row["checks_json"] or "null")
    if not isinstance(checks, list):
        return "UNVERIFIED", []
    checks = [
        item for item in checks
        if not isinstance(item, dict) or item.get("name") not in STAGE4_CHECKS
    ]
    state, reasons = classify_checks_state(json.dumps(checks))
    if state != "VERIFIED_ZERO_FAIL":
        return state, reasons
    results = {item.get("name"): item["result"].upper() for item in checks}
    required = {"LOW_SHARPE", "LOW_FITNESS", "LOW_2Y_SHARPE"}
    two_year = extract_sharpe_2y_from_checks(checks)
    if not row["alpha_id"] or not required <= results.keys() or two_year is None:
        return "UNVERIFIED", []
    failed = {name for name in required if results[name] != "PASS"}
    if two_year < 1.58:
        failed.add("LOW_2Y_SHARPE")
    failed.update(name for name in BLOCKING_WARNING_CHECKS if results.get(name) == "WARNING")
    if failed:
        return "HAS_FAIL", sorted(failed)
    gate = evaluator.evaluate(
        row["alpha_id"], region=region, delay=1, sharpe=row["sharpe"],
        fitness=row["fitness"], turnover=row["turnover"], margin=row["margin"],
        returns=row["returns"], active_years=row["active_years"],
        max_flat_streak_days=row["max_flat_streak_days"], is_checks=checks,
    )
    return ("VERIFIED_ZERO_FAIL" if gate.tier1_passed else "HAS_FAIL"), gate.failed_checks


def build_progress_review(conn: sqlite3.Connection, now: datetime, regions: list[str]) -> dict:
    from wq_research_v2.ra_evaluator import D1RAEvaluator

    now = now.astimezone(timezone.utc)
    day = now.astimezone(ZoneInfo("America/New_York")).date().isoformat()
    start = now - timedelta(hours=3)
    previous = (now - timedelta(hours=6)).isoformat()
    end = now.isoformat()
    modes = ("QUICK", "FULL")
    evaluator = D1RAEvaluator()
    report = {}
    for region in regions:
        counts = [
            dict(row) for row in conn.execute("""
                SELECT universe, queue_type, simulation_mode, status, COUNT(*) AS tasks
                FROM sim_tasks WHERE region=? AND delay=1 AND est_platform_date=?
                GROUP BY 1, 2, 3, 4 ORDER BY 1, 2, 3, 4
            """, (region, day))
        ]
        active = [
            dict(row) for row in conn.execute("""
                SELECT COALESCE(t.est_platform_date, b.est_platform_date) AS platform_date,
                       t.queue_type, t.simulation_mode, t.status, COUNT(*) AS tasks,
                       MIN(t.submitted_at_utc) AS oldest_submission
                FROM sim_tasks t JOIN experiment_batches b ON b.batch_id=t.batch_id
                WHERE t.region=? AND t.delay=1
                    AND t.status IN ('QUEUED', 'SUBMITTED', 'PENDING_RECONCILE')
                GROUP BY 1, 2, 3, 4 ORDER BY 1, 2, 3, 4
            """, (region,))
        ]
        windows = {
            key: {mode: 0 for mode in modes} for key in ("current", "previous")
        }
        hard_pass = set()
        unverified_full = 0
        failures_by_universe = defaultdict(Counter)
        quick_hits = {"sharpe_0_80": 0, "sharpe_1_25": 0}
        for row in conn.execute("""
            SELECT alpha_id, universe, simulation_mode, completed_at_utc, sharpe,
                   CASE WHEN json_valid(checks_json) THEN checks_json END AS checks_json,
                   fitness, turnover, margin, returns, active_years, max_flat_streak_days
            FROM sim_tasks WHERE region=? AND delay=1
              AND status IN ('COMPLETED_QUICK', 'COMPLETED_FULL')
              AND completed_at_utc > ? AND completed_at_utc <= ?
        """, (region, previous, end)):
            window = "current" if datetime.fromisoformat(row["completed_at_utc"]) > start else "previous"
            mode = row["simulation_mode"]
            windows[window][mode] += 1
            if window != "current":
                continue
            if mode == "QUICK":
                if row["sharpe"] is not None:
                    quick_hits["sharpe_0_80"] += row["sharpe"] >= 0.80
                    quick_hits["sharpe_1_25"] += row["sharpe"] >= 1.25
                continue
            state, reasons = full_hard_check(row, region, evaluator)
            if state == "UNVERIFIED":
                unverified_full += 1
            elif state == "VERIFIED_ZERO_FAIL":
                hard_pass.add(row["alpha_id"])
            else:
                failures_by_universe[row["universe"]].update(set(reasons))

        done = sum(windows["current"].values())
        prior_done = sum(windows["previous"].values())
        today_active = [row for row in active if row["platform_date"] == day]
        report[region] = {
            "platform_day_counts": counts,
            "active": today_active,
            "prior_day_active": [row for row in active if row["platform_date"] != day],
            "completed": windows,
            "completed_per_hour": round(done / 3, 2),
            "previous_per_hour": round(prior_done / 3, 2),
            "no_progress_with_active_work": done == 0 and bool(today_active),
            "quick_hits_current": quick_hits,
            "full_hard_pass_ids": sorted(hard_pass),
            "full_hard_pass_per_100": round(100 * len(hard_pass) / windows["current"]["FULL"], 2)
            if windows["current"]["FULL"] else None,
            "full_checks_unverified": unverified_full,
            "full_hard_failures_by_universe": {
                universe: dict(sorted(counter.items()))
                for universe, counter in sorted(failures_by_universe.items())
            },
        }

    quota = conn.execute("""
        SELECT observed_at_utc, http_status, limit_val, remaining_val, reset_val
        FROM ratelimit_events WHERE est_platform_date=? AND endpoint='/simulations'
          AND limit_val IS NOT NULL AND remaining_val IS NOT NULL
        ORDER BY id DESC LIMIT 1
    """, (day,)).fetchone()
    return {
        "as_of_utc": end,
        "platform_day": day,
        "current_window_start_utc": start.isoformat(),
        "previous_window_start_utc": previous,
        "quota": dict(quota) if quota else None,
        "regions": report,
    }


def compare_refinement_seeds(conn: sqlite3.Connection, since_day: str, regions: list[str]) -> dict:
    from wq_research_v2.ra_evaluator import D1RAEvaluator
    from wq_research_v2.sim_runner import extract_sharpe_2y_from_checks

    comparison = {}
    evaluator = D1RAEvaluator()
    for region in regions:
        cohorts = {"sharpe_1_25": {}, "added_by_sharpe_1_10": {}}
        for row in conn.execute("""
            SELECT q.alpha_id, q.canonical_dedup_key, q.sharpe, q.fitness, q.checks_json,
                   json_extract(q.settings_json, '$.visualization') AS visualization
            FROM sim_tasks q
            WHERE q.region=? AND q.delay=1 AND q.status='COMPLETED_QUICK'
                AND q.est_platform_date>=? AND q.sharpe>=1.10 AND q.fitness>=0.75
                AND json_valid(q.checks_json) AND q.alpha_id IS NOT NULL
            ORDER BY q.sharpe DESC, q.completed_at_utc DESC, q.alpha_id
        """, (region, since_day)):
            checks = json.loads(row["checks_json"])
            two_year = extract_sharpe_2y_from_checks(checks)
            if two_year is None or two_year < 1.58:
                continue
            key = row["canonical_dedup_key"]
            if key in cohorts["sharpe_1_25"] or key in cohorts["added_by_sharpe_1_10"]:
                continue
            target = "sharpe_1_25" if row["sharpe"] >= 1.25 else "added_by_sharpe_1_10"
            matches = [
                full_hard_check(full, region, evaluator)[0] for full in conn.execute("""
                    SELECT alpha_id, sharpe, fitness, turnover, margin, returns,
                           CASE WHEN json_valid(checks_json) THEN checks_json END AS checks_json,
                           active_years, max_flat_streak_days
                    FROM sim_tasks WHERE region=? AND delay=1 AND status='COMPLETED_FULL'
                      AND canonical_dedup_key=?
                      AND json_extract(settings_json, '$.visualization') IS ?
                """, (region, key, row["visualization"]))
            ]
            cohorts[target][key] = {
                "alpha_id": row["alpha_id"], "sharpe": row["sharpe"], "two_year": two_year,
                "fitness": row["fitness"], "has_matched_full": bool(matches),
                "matched_full_hard_pass": "VERIFIED_ZERO_FAIL" in matches,
            }
        comparison[region] = {
            key: {
                "count": len(group), "matched_full": sum(r["has_matched_full"] for r in group.values()),
                "matched_full_hard_pass": sum(r["matched_full_hard_pass"] for r in group.values()),
                "examples": list(group.values())[:3],
            }
            for key, group in cohorts.items()
        }
    return comparison


def progress_review() -> None:
    workspace = Path(__file__).resolve().parents[2] if __file__ != "<stdin>" else Path("/root/worldquont")
    sys.path.insert(0, str(workspace / "wq_research_v2" / "src"))
    now = datetime.now(timezone.utc)
    today = now.astimezone(ZoneInfo("America/New_York")).date()
    regions = ["EUR", "USA", "ASI", "KOR"]
    with sqlite3.connect(Path(DB_PATH).resolve().as_uri() + "?mode=ro", uri=True) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only=ON")
        conn.execute("BEGIN")
        observed_regions = [
            row["region"] for row in conn.execute("""
                SELECT DISTINCT region FROM sim_tasks WHERE delay=1 AND est_platform_date=?
                ORDER BY region
            """, (today.isoformat(),))
        ]
        regions = list(dict.fromkeys(regions + observed_regions))
        result = build_progress_review(conn, now, regions)
        since = (today - timedelta(days=6)).isoformat()
        result["offline_comparison"] = {
            "since_platform_day": since, "regions": compare_refinement_seeds(conn, since, regions),
        }
    print(json.dumps(result, ensure_ascii=False))


def _run_cmd(cmd: list[str]) -> str:
    try:
        out = subprocess.check_output(cmd, stderr=subprocess.STDOUT, text=True, timeout=10)
        return out.strip()
    except Exception as exc:
        return f"<err: {exc}>"


def main() -> None:
    print(f"=== GUANGZHOU V2 LIVE AUDIT @ {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')} ===")
    print(f"\n[1] SYSTEMD SERVICE ({SERVICE_NAME}):")
    print(_run_cmd([
        "systemctl", "show", SERVICE_NAME,
        "--property=ActiveState,SubState,MainPID,MemoryCurrent,CPUUsageNSec,ExecStart"
    ]))

    print("\n[2] SYSTEM RESOURCES:")
    print(_run_cmd(["free", "-m"]))
    print(_run_cmd(["df", "-h", "/"]))

    if not os.path.exists(DB_PATH):
        print(f"\n[3] LEDGER DB NOT FOUND: {DB_PATH}")
        return

    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    print("\n[3] OVERALL SIM_TASKS STATUS COUNTS:")
    for r in cur.execute("SELECT status, COUNT(*) as cnt FROM sim_tasks GROUP BY status ORDER BY cnt DESC"):
        print(f"  {r['status']}: {r['cnt']}")

    print("\n[4] PER-(REGION, UNIVERSE, DATASET, QUEUE, MODE) PERFORMANCE BREAKDOWN:")
    query = """
        SELECT
            region,
            universe,
            COALESCE(dataset_id, 'unknown') AS ds,
            queue_type,
            simulation_mode AS sim_mode,
            COUNT(*) AS total,
            SUM(CASE WHEN status IN ('COMPLETED_FULL','COMPLETED_QUICK') THEN 1 ELSE 0 END) AS done,
            SUM(CASE WHEN status IN ('COMPLETED_FULL','COMPLETED_QUICK') AND ABS(COALESCE(sharpe,0)) >= 0.80 THEN 1 ELSE 0 END) AS abs_ge_08,
            SUM(CASE WHEN status IN ('COMPLETED_FULL','COMPLETED_QUICK') AND COALESCE(sharpe,0) >= 1.25 THEN 1 ELSE 0 END) AS sh_ge_125,
            SUM(CASE WHEN status IN ('COMPLETED_FULL','COMPLETED_QUICK') AND COALESCE(sharpe,0) >= 1.58 THEN 1 ELSE 0 END) AS sh_ge_158,
            SUM(CASE WHEN status IN ('COMPLETED_FULL','COMPLETED_QUICK') AND COALESCE(sharpe,0) <= -1.20 THEN 1 ELSE 0 END) AS flip_le_m12,
            ROUND(AVG(CASE WHEN status IN ('COMPLETED_FULL','COMPLETED_QUICK') THEN sharpe END), 3) AS avg_sh,
            ROUND(MAX(CASE WHEN status IN ('COMPLETED_FULL','COMPLETED_QUICK') THEN sharpe END), 3) AS max_sh,
            ROUND(MIN(CASE WHEN status IN ('COMPLETED_FULL','COMPLETED_QUICK') THEN sharpe END), 3) AS min_sh,
            ROUND(AVG(CASE WHEN status IN ('COMPLETED_FULL','COMPLETED_QUICK') THEN turnover END), 4) AS avg_to,
            ROUND(AVG(CASE WHEN status IN ('COMPLETED_FULL','COMPLETED_QUICK') THEN margin END) * 10000.0, 2) AS avg_mgn_bp,
            ROUND(MAX(CASE WHEN status IN ('COMPLETED_FULL','COMPLETED_QUICK') THEN fitness END), 3) AS max_fit
        FROM sim_tasks
        GROUP BY region, universe, ds, queue_type, sim_mode
        ORDER BY region, ds, total DESC
    """
    for r in cur.execute(query):
        print(
            f"  {r['region']}/{r['universe']} | ds={r['ds']} ({r['queue_type']},{r['sim_mode']}) | "
            f"tot={r['total']} done={r['done']} | |sh|>=0.8:{r['abs_ge_08']} sh>=1.25:{r['sh_ge_125']} "
            f"sh>=1.58:{r['sh_ge_158']} flip<=-1.2:{r['flip_le_m12']} | "
            f"avg_sh={r['avg_sh']} max={r['max_sh']} min={r['min_sh']} | "
            f"avg_to={r['avg_to']} avg_mgn={r['avg_mgn_bp']}bp max_fit={r['max_fit']}"
        )

    print("\n[5] PER-TEMPLATE SUMMARY (COMPLETED ONLY):")
    tpl_q = """
        SELECT
            region,
            COALESCE(dataset_id, 'unknown') AS ds,
            COALESCE(template_id, 'unknown') AS tpl,
            source_side,
            COUNT(*) AS done,
            ROUND(AVG(sharpe), 3) AS avg_sh,
            ROUND(MAX(sharpe), 3) AS max_sh,
            ROUND(MIN(sharpe), 3) AS min_sh,
            ROUND(AVG(turnover), 4) AS avg_to,
            SUM(CASE WHEN ABS(COALESCE(sharpe,0)) >= 0.80 THEN 1 ELSE 0 END) AS hits_08
        FROM sim_tasks
        WHERE status IN ('COMPLETED_FULL','COMPLETED_QUICK')
        GROUP BY region, ds, tpl, source_side
        ORDER BY region, ds, hits_08 DESC, max_sh DESC
        LIMIT 30
    """
    for r in cur.execute(tpl_q):
        print(
            f"  {r['region']}/{r['ds']} | {r['tpl']} ({r['source_side'][:5]}) | "
            f"n={r['done']} | hits08={r['hits_08']} | avg={r['avg_sh']} max={r['max_sh']} min={r['min_sh']} to={r['avg_to']}"
        )

    print("\n[6] TOP 20 COMPLETED ALPHAS BY ABS(SHARPE):")
    top_q = """
        SELECT alpha_id, region, universe, COALESCE(dataset_id, 'unknown') AS ds,
               primary_field_id, template_id, sharpe, fitness, turnover, margin,
               sharpe_2y, rn_sharpe, expression
        FROM sim_tasks
        WHERE status IN ('COMPLETED_FULL','COMPLETED_QUICK') AND sharpe IS NOT NULL
        ORDER BY ABS(sharpe) DESC
        LIMIT 20
    """
    for r in cur.execute(top_q):
        mgn_bp = round(r["margin"] * 10000.0, 2) if r["margin"] is not None else None
        expr = (r["expression"] or "").replace("\n", " ")[:90]
        print(
            f"  {r['alpha_id']} | {r['region']}/{r['universe']}/{r['ds']} | "
            f"sh={r['sharpe']} 2y={r['sharpe_2y']} fit={r['fitness']} to={r['turnover']} "
            f"mgn={mgn_bp}bp | {expr}"
        )

    print("\n[7] RATELIMIT / HTTP EVENTS SUMMARY:")
    for r in cur.execute(
        "SELECT http_status, COUNT(*) AS cnt, MIN(remaining_val) AS min_rem, MAX(limit_val) AS max_lim "
        "FROM ratelimit_events GROUP BY http_status ORDER BY cnt DESC"
    ):
        print(f"  HTTP {r['http_status']}: cnt={r['cnt']} min_remaining={r['min_rem']} limit={r['max_lim']}")

    print("\n[8] DAILY VOLUME SNAPSHOTS:")
    for r in cur.execute("SELECT * FROM daily_volume_snapshots ORDER BY est_platform_date DESC LIMIT 5"):
        d = dict(r)
        print(
            f"  EST {d['est_platform_date']}: full={d['full_valid_completed_count']} "
            f"quick={d['quick_screened_count']} sub={d['submitted_count']} "
            f"unobs={d['unobserved_count']} alpha0={d['alpha0_completed']} "
            f"normal={d['normal_completed']} g1={d['gate1_count']} t1={d['tier1_pass_count']}"
        )

    conn.close()

    if os.path.isdir(EXPORT_DIR):
        print("\n[9] EXPORTED FUNNEL SNAPSHOTS:")
        for fn in sorted(os.listdir(EXPORT_DIR)):
            if fn.endswith(".json"):
                fp = os.path.join(EXPORT_DIR, fn)
                try:
                    with open(fp, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    print(
                        f"  {fn}: region={data.get('region')} total={data.get('total_completed')} "
                        f"counts={data.get('counts')}"
                    )
                except Exception as exc:
                    print(f"  {fn}: <parse err: {exc}>")

    if os.path.exists(LOG_PATH):
        print("\n[10] RUNNER LOG TAIL (last 20 lines):")
        with open(LOG_PATH, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()[-20:]
        for ln in lines:
            print("  " + ln.rstrip())


if __name__ == "__main__":
    if sys.argv[1:] == ["--review"]:
        progress_review()
    else:
        main()
