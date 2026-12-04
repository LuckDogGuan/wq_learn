#!/usr/bin/env python3
"""Route 2 ASI/MINVOL1M/D1 UNUSED_ALPHA0 (Alphas=0 exempt) FULL resume & expansion runner.

Resumes unrun batches from /root/worldquont/data/asi-ppa-alpha0-20261203/manifest.json,
adds targeted single-axis neutralization/decay rescues for near-line ASI exempt winners,
and expands across live-API-verified alphaCount==0 MATRIX fields in ASI/MINVOL1M/D1.

Strictly enforces:
  - D1-Only (delay == 1), ASI / MINVOL1M, simulationMode == FULL, maxTrade == ON
  - Decision #3 banned ops (+, *, add, multiply, trade_when) == 0
  - Every economic field verified alphaCount == 0 via live BRAIN /data-fields API
  - ASI concurrency <= 3 (strictly within <= 4 region cap)
  - Never calls POST /alphas/{id}/submit
"""
from __future__ import annotations

import json
import sqlite3
import sys
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Support running both on Guangzhou (/root/worldquont/...) and locally for tests
ROOT_CANDIDATES = [
    Path("/root/worldquont/wq_research_v2/src"),
    Path(__file__).resolve().parents[1] / "src",
]
for _p in ROOT_CANDIDATES:
    if _p.exists() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

DATA_DIR = Path("/root/worldquont/data")
RUN_DIR = DATA_DIR / "asi-ppa-alpha0-20261203"
MANIFEST_PATH = RUN_DIR / "manifest.json"
HISTORY_DB = DATA_DIR / "wq_v2_ledger.db"
LEDGER_DB = DATA_DIR / "asi_isolated_ledger.db"

PREFIX_20261204 = "ASI-R2-A0-FULL-20261204-"
ALLOWED_DECAYS = (5, 10, 20)
GROUP_LITERALS = {"subindustry", "industry", "sector", "country", "market", "exchange", "currency"}

EXPANSION_DATASETS = [
    "multifactor_return_pred",
    "predictive_starmine",
    "mmp_nlp_sentiment",
    "model219",
    "chart_cnn_alpha",
]

FINGERPRINT_SQL = (
    "SELECT 1 FROM sim_tasks WHERE payload_fingerprint=? AND status IN "
    "('COMPLETED_QUICK','COMPLETED_FULL','SUBMITTED','PENDING_RECONCILE','RESULTS_UNOBSERVED') LIMIT 1"
)


def build_base_settings(neutralization: str = "REVERSION_AND_MOMENTUM", decay: int = 5, truncation: float = 0.08) -> dict[str, Any]:
    if decay not in ALLOWED_DECAYS:
        raise ValueError(f"decay must be in {ALLOWED_DECAYS}, got {decay}")
    return {
        "instrumentType": "EQUITY",
        "region": "ASI",
        "universe": "MINVOL1M",
        "delay": 1,
        "decay": decay,
        "neutralization": neutralization,
        "truncation": truncation,
        "pasteurization": "ON",
        "unitHandling": "VERIFY",
        "nanHandling": "OFF",
        "maxTrade": "ON",
        "language": "FASTEXPR",
        "visualization": False,
        "simulationMode": "FULL",
    }


def build_unrun_manifest_batches(manifest: dict[str, Any], done_batch_ids: set[str]) -> list[dict[str, Any]]:
    """Return unrun batches from yesterday's Route 2 manifest (skipping -01 MCP pilot and DONE batches)."""
    out: list[dict[str, Any]] = []
    for batch in manifest.get("batches", []):
        bid = str(batch.get("batch_id", ""))
        if bid.endswith("-01") or bid in done_batch_ids:
            continue
        out.append(batch)
    return out


def build_nearline_rescue_batches(
    nearline_rows: list[dict[str, Any]],
    verified_zero_fields: dict[str, int],
) -> list[dict[str, Any]]:
    """Generate single-axis neutralization & decay rescues for near-line ASI exempt seeds."""
    neuts = ["FAST", "SLOW_AND_FAST", "STATISTICAL", "MARKET", "SUBINDUSTRY", "INDUSTRY", "SECTOR", "COUNTRY"]
    items: list[dict[str, Any]] = []
    seen: set[tuple[str, str, int, float]] = set()
    for row in nearline_rows:
        expr = row["expression"]
        base_s = row["settings"]
        aid = row["alpha_id"]
        pf = row["primary_field_id"]
        # 1) Single-axis neutralization sweep (keep proven expression & maxTrade=ON, decay in {5, 10})
        for n in neuts:
            if n == base_s.get("neutralization"):
                continue
            d = 5 if int(base_s.get("decay", 5)) <= 6 else 10
            tr = 0.08
            key = (expr, n, d, tr)
            if key in seen:
                continue
            seen.add(key)
            s = build_base_settings(neutralization=n, decay=d, truncation=tr)
            items.append({
                "expression": expr,
                "settings_override": s,
                "parent_baseline_alpha_id": aid,
                "parent_family_id": aid,
                "single_changed_axis": f"neut_{n}",
                "template_id": "ASI-R2-A0-NEARLINE-NEUT",
                "primary_field_id": pf,
            })
        # 2) Clean group_zscore (removing tail damping that clipped robust return) on top 2 neutralizations
        if "tail(group_rank(" in expr:
            z_expr = expr.replace("tail(group_rank(", "group_zscore(", 1)
            idx = z_expr.rfind(", lower=0.25")
            if idx > 0:
                z_expr = z_expr[:idx]
                for n, d in [("REVERSION_AND_MOMENTUM", 5), ("FAST", 5), ("COUNTRY", 10), ("STATISTICAL", 5)]:
                    key = (z_expr, n, d, 0.08)
                    if key in seen:
                        continue
                    seen.add(key)
                    s = build_base_settings(neutralization=n, decay=d, truncation=0.08)
                    items.append({
                        "expression": z_expr,
                        "settings_override": s,
                        "parent_baseline_alpha_id": aid,
                        "parent_family_id": aid,
                        "single_changed_axis": f"zscore_{n}_d{d}",
                        "template_id": "ASI-R2-A0-NEARLINE-ZSCORE",
                        "primary_field_id": pf,
                    })

    batches: list[dict[str, Any]] = []
    for off in range(0, len(items), 8):
        chunk = items[off : off + 8]
        if len(chunk) < 2:
            continue
        batches.append({
            "batch_id": f"{PREFIX_20261204}RESCUE-{1 + off // 8:02d}",
            "dataset_id": "multifactor_return_pred",
            "region": "ASI",
            "universe": "MINVOL1M",
            "delay": 1,
            "queue_type": "UNUSED_ALPHA0",
            "simulation_mode": "FULL",
            "settings": chunk[0]["settings_override"],
            "field_alpha_counts": dict(verified_zero_fields),
            "items": chunk,
        })
    return batches


def build_dataset_expansion_batches(
    dataset_id: str,
    zero_fields: list[str],
    start_seq: int = 1,
) -> list[dict[str, Any]]:
    """Build single-dataset ASI/MINVOL1M/D1 FULL UNUSED_ALPHA0 batches from live-verified alphaCount==0 fields."""
    if not zero_fields:
        return []
    templates = [
        ("T1_GZS_SUB_D5",  lambda f: f"group_zscore(ts_backfill({f}, 21), subindustry)", "FAST", 5),
        ("T2_GRK_TDL10",   lambda f: f"group_rank(ts_decay_linear(ts_backfill({f}, 21), 10, dense=true), subindustry)", "REVERSION_AND_MOMENTUM", 5),
        ("T3_GZS_TM20",    lambda f: f"group_zscore(ts_mean(ts_backfill({f}, 21), 20), subindustry)", "COUNTRY", 5),
        ("T4_REV_GZS_SUB", lambda f: f"reverse(group_zscore(ts_backfill({f}, 21), subindustry))", "FAST", 5),
        ("T5_TSZ66_SUB",   lambda f: f"group_zscore(ts_zscore(ts_backfill({f}, 21), 66), subindustry)", "SLOW_AND_FAST", 10),
        ("T6_TSR126_IND",  lambda f: f"group_zscore(ts_rank(ts_backfill({f}, 21), 126), industry)", "STATISTICAL", 10),
        ("T7_TVR08_GZS",   lambda f: f"ts_target_tvr_decay(group_zscore(ts_backfill({f}, 21), subindustry), lambda_min=0, lambda_max=1, target_tvr=0.08)", "FAST", 5),
        ("T8_REV_TM20",    lambda f: f"reverse(group_zscore(ts_mean(ts_backfill({f}, 21), 20), subindustry))", "REVERSION_AND_MOMENTUM", 10),
    ]
    batches: list[dict[str, Any]] = []
    seq = start_seq
    for fld in zero_fields:
        items = []
        for tname, fn, neut, dec in templates:
            s = build_base_settings(neutralization=neut, decay=dec, truncation=0.08)
            items.append({
                "expression": fn(fld),
                "settings_override": s,
                "template_id": f"ASI-R2-A0-{tname}",
                "primary_field_id": fld,
            })
        batches.append({
            "batch_id": f"{PREFIX_20261204}EXP-{dataset_id[:10].upper()}-{seq:03d}",
            "dataset_id": dataset_id,
            "region": "ASI",
            "universe": "MINVOL1M",
            "delay": 1,
            "queue_type": "UNUSED_ALPHA0",
            "simulation_mode": "FULL",
            "settings": items[0]["settings_override"],
            "field_alpha_counts": {fld: 0},
            "items": items,
        })
        seq += 1
    return batches


def fetch_live_alpha0_fields(client: Any, dataset_id: str, limit: int = 24) -> list[str]:
    """Query live BRAIN /data-fields API to guarantee alphaCount == 0 in ASI/MINVOL1M/D1."""
    found: list[str] = []
    offset = 0
    while len(found) < limit and offset < 300:
        r = client.request(
            "GET",
            f"/data-fields?dataset.id={dataset_id}&delay=1&instrumentType=EQUITY&region=ASI&universe=MINVOL1M&limit=50&offset={offset}",
            timeout=25,
        )
        if r.status_code != 200 or not (r.text or "").strip():
            break
        results = (r.json() or {}).get("results") or []
        if not results:
            break
        for row in results:
            fid = row.get("id")
            if (
                fid
                and row.get("type") == "MATRIX"
                and row.get("alphaCount") == 0
                and float(row.get("coverage") or 0) >= 0.80
                and float(row.get("dateCoverage") or 0) >= 0.60
            ):
                found.append(fid)
                if len(found) >= limit:
                    break
        if len(results) < 50:
            break
        offset += 50
        time.sleep(0.3)
    return found


def main() -> int:
    from wq_research_v2.auth_session import BrainAuthSession
    from wq_research_v2.blacklist_registry import BlacklistRegistry
    from wq_research_v2.expr_validator import ExprValidator
    from wq_research_v2.ledger_store import LedgerStore
    from wq_research_v2.quota_tracker import QuotaTracker
    from wq_research_v2.sim_runner import SimRunner

    dry_run = "--validate" in sys.argv
    stop_hour_cst = 12.90  # Default stop before 13:00 CST NY rollover unless --no-cutoff
    no_cutoff = "--no-cutoff" in sys.argv

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    with closing(sqlite3.connect(f"file:{LEDGER_DB}?mode=ro", uri=True)) as iso:
        done_bids = {r[0] for r in iso.execute("SELECT DISTINCT batch_id FROM sim_tasks WHERE status='COMPLETED_FULL'")}
        tested_fields = {r[0] for r in iso.execute("SELECT DISTINCT primary_field_id FROM sim_tasks WHERE status='COMPLETED_FULL'")}
        nearline_rows = []
        for aid in ("YPlY3Aow", "wpNWkvY1", "58GYd2Qn", "3qGJmAvN"):
            row = iso.execute(
                "SELECT alpha_id, expression, settings_json, primary_field_id FROM sim_tasks WHERE alpha_id=?",
                (aid,),
            ).fetchone()
            if row:
                nearline_rows.append({
                    "alpha_id": row[0],
                    "expression": row[1],
                    "settings": json.loads(row[2]),
                    "primary_field_id": row[3],
                })

    stage1_batches = build_unrun_manifest_batches(manifest, done_bids)
    zero_map = {k: 0 for k, v in manifest.get("field_evidence", {}).items() if v.get("alphaCount") == 0}
    stage2_batches = build_nearline_rescue_batches(nearline_rows, zero_map)

    validator = ExprValidator()
    # Filter fingerprints against both history and isolated DBs
    def filter_batches(raw_batches: list[dict[str, Any]]) -> list[dict[str, Any]]:
        kept = []
        seen_fp = set()
        with closing(sqlite3.connect(f"file:{HISTORY_DB}?mode=ro", uri=True)) as hdb, \
             closing(sqlite3.connect(f"file:{LEDGER_DB}?mode=ro", uri=True)) as idb:
            for b in raw_batches:
                items = []
                counts = b["field_alpha_counts"]
                for it in b["items"]:
                    s = dict(b["settings"])
                    s.update(it.get("settings_override") or {})
                    rep = validator.validate(it["expression"], s, queue_type="UNUSED_ALPHA0", field_alpha_counts=counts)
                    if not rep.valid:
                        continue
                    fp = rep.payload_fingerprint
                    if fp in seen_fp:
                        continue
                    if hdb.execute(FINGERPRINT_SQL, (fp,)).fetchone() or idb.execute(FINGERPRINT_SQL, (fp,)).fetchone():
                        continue
                    seen_fp.add(fp)
                    items.append(it)
                if len(items) >= 2:
                    kept.append({**b, "items": items})
        return kept

    s1 = filter_batches(stage1_batches)
    s2 = filter_batches(stage2_batches)
    print(json.dumps({
        "stage1_unrun_manifest_batches": len(s1),
        "stage1_items": sum(len(b["items"]) for b in s1),
        "stage2_rescue_batches": len(s2),
        "stage2_items": sum(len(b["items"]) for b in s2),
    }), flush=True)
    if dry_run:
        return 0

    with closing(LedgerStore(LEDGER_DB)) as ledger:
        quota = QuotaTracker(ledger)
        with closing(BrainAuthSession(quota_observer=quota.observe_response)) as client:
            client.authenticate()
            client.start_background_monitors()
            # Live-verify expansion alphaCount==0 fields across ASI/MINVOL1M/D1
            s3_raw: list[dict[str, Any]] = []
            seq = 1
            for ds in EXPANSION_DATASETS:
                live_flds = [f for f in fetch_live_alpha0_fields(client, ds, limit=18) if f not in tested_fields]
                print(f"LIVE alphaCount==0 {ds}: {len(live_flds)} new fields", flush=True)
                exp_b = build_dataset_expansion_batches(ds, live_flds, start_seq=seq)
                seq += len(exp_b)
                s3_raw.extend(exp_b)
            s3 = filter_batches(s3_raw)
            all_batches = s1 + s2 + s3
            print(f"TOTAL QUEUED ASI ROUTE 2 FULL UNUSED_ALPHA0: {len(all_batches)} batches ({sum(len(b['items']) for b in all_batches)} FULL sims)", flush=True)

            runner = SimRunner(
                client,
                ledger,
                quota,
                blacklist_registry=BlacklistRegistry(ledger),
                max_per_region=3,
                region_caps={"ASI": 3},
                max_post_429_retries=0,
                poll_interval_sec=4,
                poll_timeout_sec=720,
                stall_timeout_sec=360,
            )
            consecutive_429 = 0
            total_done = 0
            for b in all_batches:
                now_cst_h = (datetime.now(timezone.utc).hour + 8) % 24 + datetime.now(timezone.utc).minute / 60.0
                if not no_cutoff and 12.85 <= now_cst_h < 13.05:
                    print("REACHED 12:51 CST pre-rollover stop cleanly.", flush=True)
                    break
                bid, tasks, _ = runner.prepare_batch_tasks(
                    b, simulation_mode="FULL", field_alpha_counts=b["field_alpha_counts"], resume_queued=True
                )
                if len(tasks) < 2:
                    continue
                print(f"DISPATCH {bid} ({len(tasks)} ASI FULL UNUSED_ALPHA0, ds={b['dataset_id']})", flush=True)
                res = runner.run_prepared_tasks(bid, tasks, batch_size=min(8, len(tasks)))
                ledger._conn.execute("PRAGMA wal_checkpoint(PASSIVE)")
                total_done += int(res.get("completed", 0))
                print(json.dumps({"batch_id": bid, "result": res, "total_completed": total_done}), flush=True)
                post_429 = ledger._conn.execute(
                    "SELECT count(*) FROM sim_tasks WHERE batch_id=? AND error_reason LIKE '%POST HTTP 429%'", (bid,)
                ).fetchone()[0]
                consecutive_429 = consecutive_429 + 1 if post_429 else 0
                if consecutive_429 >= 2:
                    print("CIRCUIT_BREAKER: 2 consecutive POST 429 batches, stopping cleanly.", flush=True)
                    break
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
