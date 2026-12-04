#!/usr/bin/env python3
"""Route 2 ASI/MINVOL1M/D1 UNUSED_ALPHA0 (Alphas=0 exempt) FULL resume & WDS multi-dataset rotation runner.

Resumes unrun batches from /root/worldquont/data/asi-ppa-alpha0-20261203/manifest.json,
adds targeted single-axis neutralization/decay rescues for near-line ASI exempt winners,
and rotates round-robin across Huazige WebDataScope (WDS) 4-Gap + post-WDS high-valueScore
datasets with live-API-verified alphaCount==0 fields in ASI/MINVOL1M/D1.

Strictly enforces:
  - D1-Only (delay == 1), ASI / MINVOL1M, simulationMode == FULL, maxTrade == ON
  - Decision #3 banned ops (+, *, add, multiply, trade_when) == 0
  - Huazige WDS 4-Gap non-monopoly neutralizations + JX79797/JX14975 blacklist & trap-field guard
  - Every economic field verified alphaCount == 0 via live BRAIN /data-fields API
  - Round-robin dataset rotation (1 field = 8 FULL sims per dataset per round) + per-dataset early-stop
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
VALID_ASI_NEUTRALIZATIONS = {
    "FAST",
    "SLOW",
    "SLOW_AND_FAST",
    "REVERSION_AND_MOMENTUM",
    "STATISTICAL",
    "CROWDING",
    "COUNTRY",
    "SECTOR",
    "INDUSTRY",
    "SUBINDUSTRY",
    "MARKET",
}

# Weak/blacklisted datasets permanently excluded from Route 2 rotation
EXCLUDED_DATASETS = {
    "earnings5",
    "model194",
    "option1",
    "predictive_starmine",  # 2026-12-04 empirical: 16 COMPLETED_FULL max Sh=0.61 + 48 stalls
    # JX14975 ASI recent-2Y missing datasets
    "analyst37",
    "broker1",
    "fundamental109",
    "fundamental30",
    "insiders5",
    "other315",
    "other36",
    "other428",
    "other534",
    "shortinterest38",
}

# Huazige WebDataScope (WDS) 4-Gap + live BRAIN alphaCount==0 verified ASI/MINVOL1M/D1 rotation pool
# Ordered by WDS BlueOcean/SweetSpot + live valueScore + coverage + ASI/D1 Theme priority.
# Each entry specifies: dataset_id, field_type ("MATRIX" or "VECTOR"), min_coverage, preferred_neuts (WDS or proven ASI).
ROTATION_DATASET_SPECS: list[dict[str, Any]] = [
    {
        "dataset_id": "multifactor_return_pred",
        "category": "model",
        "field_type": "MATRIX",
        "min_coverage": 0.75,
        "wds_source": "PROVEN_ASI_0FAIL_9qGe075d",
        "preferred_neuts": ["SLOW_AND_FAST", "FAST", "REVERSION_AND_MOMENTUM", "COUNTRY"],
    },
    {
        "dataset_id": "other496",
        "category": "other",
        "field_type": "MATRIX",
        "min_coverage": 0.75,
        "wds_source": "WDS_BLUE_OCEAN_sh0.48_pr0.00",
        "preferred_neuts": ["FAST", "REVERSION_AND_MOMENTUM", "STATISTICAL", "COUNTRY"],
    },
    {
        "dataset_id": "analyst_revision_horizons",
        "category": "model",
        "field_type": "MATRIX",
        "min_coverage": 0.75,
        "wds_source": "POST_WDS_VALUE5_M75_48",
        "preferred_neuts": ["SLOW_AND_FAST", "FAST", "COUNTRY", "REVERSION_AND_MOMENTUM"],
    },
    {
        "dataset_id": "multi_source_model",
        "category": "model",
        "field_type": "MATRIX",
        "min_coverage": 0.75,
        "wds_source": "POST_WDS_VALUE4_COV95_LOWCROWD",
        "preferred_neuts": ["SLOW_AND_FAST", "FAST", "REVERSION_AND_MOMENTUM", "STATISTICAL"],
    },
    {
        "dataset_id": "mmp_nlp_sentiment",
        "category": "other",
        "field_type": "MATRIX",
        "min_coverage": 0.75,
        "wds_source": "ASI_THEME_ADMIN_VALUE4_M75_14",
        "preferred_neuts": ["COUNTRY", "SLOW_AND_FAST", "FAST", "REVERSION_AND_MOMENTUM"],
    },
    {
        "dataset_id": "global_seasonal_model",
        "category": "model",
        "field_type": "MATRIX",
        "min_coverage": 0.75,
        "wds_source": "ADMIN_NEW_COV100_M75_50",
        "preferred_neuts": ["SLOW_AND_FAST", "COUNTRY", "FAST", "STATISTICAL"],
    },
    {
        "dataset_id": "other455",
        "category": "other",
        "field_type": "MATRIX",
        "min_coverage": 0.75,
        "wds_source": "POST_WDS_VALUE4_SUPPLYCHAIN",
        "preferred_neuts": ["FAST", "COUNTRY", "SLOW_AND_FAST", "REVERSION_AND_MOMENTUM"],
    },
    {
        "dataset_id": "pattern_scores",
        "category": "pv",
        "field_type": "MATRIX",
        "min_coverage": 0.75,
        "wds_source": "POST_WDS_COV100_M75_50",
        "preferred_neuts": ["SLOW_AND_FAST", "REVERSION_AND_MOMENTUM", "COUNTRY", "FAST"],
    },
    {
        "dataset_id": "continuation_score",
        "category": "pv",
        "field_type": "MATRIX",
        "min_coverage": 0.75,
        "wds_source": "POST_WDS_COV100_M75_50",
        "preferred_neuts": ["SLOW_AND_FAST", "REVERSION_AND_MOMENTUM", "FAST", "COUNTRY"],
    },
    {
        "dataset_id": "chart_cnn_alpha",
        "category": "model",
        "field_type": "MATRIX",
        "min_coverage": 0.75,
        "wds_source": "POST_WDS_COV95_M75_43",
        "preferred_neuts": ["SLOW_AND_FAST", "FAST", "COUNTRY", "STATISTICAL"],
    },
    {
        "dataset_id": "ai_equity_alpha",
        "category": "model",
        "field_type": "VECTOR",
        "min_coverage": 0.75,
        "wds_source": "POST_WDS_VALUE4_COV98_VECAVG",
        "preferred_neuts": ["SLOW_AND_FAST", "FAST", "COUNTRY", "REVERSION_AND_MOMENTUM"],
    },
    {
        "dataset_id": "intraday_pv_feats",
        "category": "pv",
        "field_type": "MATRIX",
        "min_coverage": 0.75,
        "wds_source": "POST_WDS_COV97_M75_49",
        "preferred_neuts": ["REVERSION_AND_MOMENTUM", "SLOW_AND_FAST", "FAST", "COUNTRY"],
    },
    # Secondary backup tier (moderate coverage 0.50-0.75, WDS SweetSpot & ASI Theme pure *_2)
    {
        "dataset_id": "fundamental89",
        "category": "fundamental",
        "field_type": "MATRIX",
        "min_coverage": 0.50,
        "wds_source": "WDS_SWEET_SPOT_sh0.53_gap+0.05",
        "preferred_neuts": ["SUBINDUSTRY", "FAST", "COUNTRY", "SLOW_AND_FAST"],
    },
    {
        "dataset_id": "ai_news_scores",
        "category": "other",
        "field_type": "MATRIX",
        "min_coverage": 0.50,
        "field_suffix_priority": "_2",
        "wds_source": "ASI_THEME_PURE_ASI_D1_SUFFIX2",
        "preferred_neuts": ["COUNTRY", "SLOW_AND_FAST", "FAST", "REVERSION_AND_MOMENTUM"],
    },
]

EXPANSION_DATASETS = [spec["dataset_id"] for spec in ROTATION_DATASET_SPECS]

EARLY_STOP_MIN_COMPLETED = 24
EARLY_STOP_SHARPE_HIT = 1.25
EARLY_STOP_MAX_SHARPE_FLOOR = 0.90

FINGERPRINT_SQL = (
    "SELECT 1 FROM sim_tasks WHERE payload_fingerprint=? AND status IN "
    "('COMPLETED_QUICK','COMPLETED_FULL','SUBMITTED','PENDING_RECONCILE','RESULTS_UNOBSERVED') LIMIT 1"
)


def build_base_settings(
    neutralization: str = "SLOW_AND_FAST",
    decay: int = 5,
    truncation: float = 0.08,
) -> dict[str, Any]:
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


def load_wds_asi_neutralizations() -> dict[str, list[str]]:
    """Optionally enrich dataset neutralizations directly from local WebDataScope-1.0.6 snapshot."""
    try:
        from wq_research_v2.wds_adapter import compute_region_d1_gaps

        gaps = compute_region_d1_gaps("ASI")
        if gaps.get("status") != "OK":
            return {}
        out: dict[str, list[str]] = {}
        for row in gaps.get("datasets", []):
            ds = str(row.get("dataset_id") or "")
            neuts = [
                str(n.get("neutralization") or "").upper()
                for n in (row.get("recommended_neutralizations") or [])
                if str(n.get("neutralization") or "").upper() in VALID_ASI_NEUTRALIZATIONS
            ]
            if ds and neuts:
                out[ds] = neuts[:4]
        return out
    except Exception:
        return {}


def resolve_dataset_neutralizations(
    spec: dict[str, Any],
    wds_neuts_map: dict[str, list[str]] | None = None,
) -> list[str]:
    """Combine live WDS non-monopoly neutralizations with proven ASI winner neutralizations."""
    ds = spec["dataset_id"]
    merged: list[str] = []
    for n in (wds_neuts_map or {}).get(ds, []):
        if n in VALID_ASI_NEUTRALIZATIONS and n not in merged:
            merged.append(n)
    for n in spec.get("preferred_neuts", []):
        if n in VALID_ASI_NEUTRALIZATIONS and n not in merged:
            merged.append(n)
    for fallback in ("SLOW_AND_FAST", "FAST", "REVERSION_AND_MOMENTUM", "COUNTRY", "STATISTICAL"):
        if fallback not in merged:
            merged.append(fallback)
    return merged[:5]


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
    neuts = ["SLOW_AND_FAST", "FAST", "STATISTICAL", "MARKET", "SUBINDUSTRY", "INDUSTRY", "SECTOR", "COUNTRY"]
    items: list[dict[str, Any]] = []
    seen: set[tuple[str, str, int, float]] = set()
    for row in nearline_rows:
        expr = row["expression"]
        base_s = row["settings"]
        aid = row["alpha_id"]
        pf = row["primary_field_id"]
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
        if "tail(group_rank(" in expr:
            z_expr = expr.replace("tail(group_rank(", "group_zscore(", 1)
            idx = z_expr.rfind(", lower=0.25")
            if idx > 0:
                z_expr = z_expr[:idx]
                for n, d in [("SLOW_AND_FAST", 5), ("REVERSION_AND_MOMENTUM", 5), ("FAST", 5), ("COUNTRY", 10)]:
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
    *,
    field_type: str = "MATRIX",
    preferred_neuts: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Build single-dataset ASI/MINVOL1M/D1 FULL UNUSED_ALPHA0 batches from live-verified alphaCount==0 fields.

    Uses WDS-recommended non-monopoly neutralizations when supplied, and strictly wraps VECTOR fields
    with vec_avg(x) per JX14975 fake-vector guard.
    """
    if not zero_fields:
        return []
    neuts = list(preferred_neuts or ["SLOW_AND_FAST", "FAST", "REVERSION_AND_MOMENTUM", "COUNTRY", "STATISTICAL"])
    while len(neuts) < 5:
        neuts.append("SLOW_AND_FAST")
    n0, n1, n2, n3, n4 = neuts[0], neuts[1], neuts[2], neuts[3], neuts[4]

    def _base(f: str) -> str:
        return f"ts_backfill(vec_avg({f}), 21)" if field_type.upper() == "VECTOR" else f"ts_backfill({f}, 21)"

    templates = [
        ("T1_GZS_SUB_D5",  lambda f: f"group_zscore({_base(f)}, subindustry)", n0, 5),
        ("T2_GRK_TDL10",   lambda f: f"group_rank(ts_decay_linear({_base(f)}, 10, dense=true), subindustry)", n1, 5),
        ("T3_GZS_TM20",    lambda f: f"group_zscore(ts_mean({_base(f)}, 20), subindustry)", n2, 5),
        ("T4_REV_GZS_SUB", lambda f: f"reverse(group_zscore({_base(f)}, subindustry))", n0, 5),
        ("T5_TSZ66_SUB",   lambda f: f"group_zscore(ts_zscore({_base(f)}, 66), subindustry)", n3, 10),
        ("T6_TSR126_IND",  lambda f: f"group_zscore(ts_rank({_base(f)}, 126), industry)", n4, 10),
        ("T7_TVR08_GZS",   lambda f: f"ts_target_tvr_decay(group_zscore({_base(f)}, subindustry), lambda_min=0, lambda_max=1, target_tvr=0.08)", n1, 5),
        ("T8_REV_TM20",    lambda f: f"reverse(group_zscore(ts_mean({_base(f)}, 20), subindustry))", n2, 10),
    ]
    batches: list[dict[str, Any]] = []
    seq = start_seq
    ds_tag = dataset_id[:10].upper()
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
            "batch_id": f"{PREFIX_20261204}ROT-{ds_tag}-{seq:03d}",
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


def interleave_dataset_batches(
    batches_by_dataset: list[tuple[str, list[dict[str, Any]]]],
    *,
    per_round: int = 1,
) -> list[dict[str, Any]]:
    """Round-robin interleave batches across datasets so Route 2 rotates continuously across good datasets."""
    out: list[dict[str, Any]] = []
    cursors = [0] * len(batches_by_dataset)
    while True:
        progressed = False
        for idx, (_ds, blist) in enumerate(batches_by_dataset):
            c = cursors[idx]
            if c < len(blist):
                chunk = blist[c : c + per_round]
                out.extend(chunk)
                cursors[idx] = c + len(chunk)
                progressed = True
        if not progressed:
            break
    return out


def should_early_stop_dataset(
    conn: sqlite3.Connection,
    dataset_id: str,
    *,
    min_completed: int = EARLY_STOP_MIN_COMPLETED,
    sharpe_hit: float = EARLY_STOP_SHARPE_HIT,
    max_sharpe_floor: float = EARLY_STOP_MAX_SHARPE_FLOOR,
) -> tuple[bool, str]:
    """Check isolated ledger to demote weak datasets automatically during rotation."""
    row = conn.execute(
        """
        SELECT
            COUNT(*) AS n_done,
            COALESCE(MAX(sharpe), -99.0) AS max_sh,
            SUM(CASE WHEN sharpe >= ? THEN 1 ELSE 0 END) AS n_hits
        FROM sim_tasks
        WHERE dataset_id = ? AND status = 'COMPLETED_FULL'
        """,
        (sharpe_hit, dataset_id),
    ).fetchone()
    if not row:
        return False, "NO_DATA"
    n_done, max_sh, n_hits = int(row[0] or 0), float(row[1] or -99.0), int(row[2] or 0)
    if n_done >= min_completed and n_hits == 0 and max_sh < max_sharpe_floor:
        return True, f"EARLY_STOP(done={n_done},hits>={sharpe_hit}=0,max_sh={max_sh:.2f}<{max_sharpe_floor})"
    return False, f"ACTIVE(done={n_done},hits={n_hits},max_sh={max_sh:.2f})"


def fetch_live_alpha0_fields(
    client: Any,
    dataset_id: str,
    *,
    limit: int = 8,
    field_type: str = "MATRIX",
    min_coverage: float = 0.75,
    field_suffix_priority: str | None = None,
    trap_checker: Any = None,
) -> list[str]:
    """Query live BRAIN /data-fields?alphaCount=0 API to guarantee alphaCount == 0 in ASI/MINVOL1M/D1."""
    primary: list[str] = []
    secondary: list[str] = []
    offset = 0
    while (len(primary) + len(secondary)) < limit * 2 and offset < 200:
        r = None
        for _attempt in range(4):
            r = client.request(
                "GET",
                f"/data-fields?dataset.id={dataset_id}&delay=1&instrumentType=EQUITY&region=ASI&universe=MINVOL1M&alphaCount=0&limit=50&offset={offset}",
                timeout=25,
            )
            if r.status_code == 429:
                ra = float(r.headers.get("Retry-After") or 5)
                time.sleep(min(max(ra, 3.0), 15.0))
                continue
            break
        if r is None or r.status_code != 200 or not (r.text or "").strip():
            break
        results = (r.json() or {}).get("results") or []
        if not results:
            break
        for row in results:
            fid = row.get("id")
            if not fid:
                continue
            if trap_checker is not None and trap_checker(fid):
                continue
            if (
                row.get("type") == field_type.upper()
                and row.get("alphaCount") == 0
                and float(row.get("coverage") or 0) >= min_coverage
                and float(row.get("dateCoverage") or 0) >= 0.60
            ):
                if field_suffix_priority and str(fid).endswith(field_suffix_priority):
                    primary.append(fid)
                else:
                    secondary.append(fid)
        if len(results) < 50:
            break
        offset += 50
        time.sleep(0.6)
    ordered = primary + secondary
    return ordered[:limit]


def main() -> int:
    from wq_research_v2.auth_session import BrainAuthSession
    from wq_research_v2.blacklist_registry import BlacklistRegistry
    from wq_research_v2.expr_validator import ExprValidator
    from wq_research_v2.field_screener import FieldScreener
    from wq_research_v2.ledger_store import LedgerStore
    from wq_research_v2.quota_tracker import QuotaTracker
    from wq_research_v2.sim_runner import SimRunner

    dry_run = "--validate" in sys.argv
    no_cutoff = "--no-cutoff" in sys.argv
    fields_per_dataset = 6

    screener = FieldScreener()
    wds_neuts_map = load_wds_asi_neutralizations()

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
    active_specs = [
        sp for sp in ROTATION_DATASET_SPECS
        if sp["dataset_id"] not in EXCLUDED_DATASETS and not screener.is_dataset_blacklisted("ASI", sp["dataset_id"])[0]
    ]
    print(json.dumps({
        "stage1_unrun_manifest_batches": len(s1),
        "stage1_items": sum(len(b["items"]) for b in s1),
        "stage2_rescue_batches": len(s2),
        "stage2_items": sum(len(b["items"]) for b in s2),
        "rotation_datasets": [sp["dataset_id"] for sp in active_specs],
        "rotation_dataset_count": len(active_specs),
        "wds_enriched_datasets": len(wds_neuts_map),
    }, ensure_ascii=False), flush=True)
    if dry_run:
        return 0

    with closing(LedgerStore(LEDGER_DB)) as ledger:
        quota = QuotaTracker(ledger)
        with closing(BrainAuthSession(quota_observer=quota.observe_response)) as client:
            client.authenticate()
            client.start_background_monitors()
            batches_by_ds: list[tuple[str, list[dict[str, Any]]]] = []
            seq = 1
            for spec in active_specs:
                ds = spec["dataset_id"]
                stop_now, stop_reason = should_early_stop_dataset(ledger._conn, ds)
                if stop_now:
                    print(f"SKIP {ds}: {stop_reason}", flush=True)
                    continue
                neuts = resolve_dataset_neutralizations(spec, wds_neuts_map)
                live_flds = [
                    f for f in fetch_live_alpha0_fields(
                        client,
                        ds,
                        limit=fields_per_dataset + 4,
                        field_type=spec.get("field_type", "MATRIX"),
                        min_coverage=float(spec.get("min_coverage", 0.75)),
                        field_suffix_priority=spec.get("field_suffix_priority"),
                        trap_checker=screener.is_trap_field,
                    )
                    if f not in tested_fields
                ][:fields_per_dataset]
                print(
                    f"ROTATION {ds} ({spec['category']}, {spec['field_type']}, {spec['wds_source']}): "
                    f"{len(live_flds)} new a0 fields | neuts={neuts[:3]}",
                    flush=True,
                )
                exp_b = build_dataset_expansion_batches(
                    ds,
                    live_flds,
                    start_seq=seq,
                    field_type=spec.get("field_type", "MATRIX"),
                    preferred_neuts=neuts,
                )
                seq += len(exp_b)
                if exp_b:
                    batches_by_ds.append((ds, exp_b))

            s3_interleaved = interleave_dataset_batches(batches_by_ds, per_round=1)
            s3 = filter_batches(s3_interleaved)
            all_batches = s1 + s2 + s3
            print(
                f"TOTAL QUEUED ASI ROUTE 2 WDS-ROTATION FULL UNUSED_ALPHA0: "
                f"{len(all_batches)} batches ({sum(len(b['items']) for b in all_batches)} FULL sims across {len(batches_by_ds)} datasets)",
                flush=True,
            )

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
                ds = b["dataset_id"]
                stop_now, stop_reason = should_early_stop_dataset(ledger._conn, ds)
                if stop_now:
                    print(f"EARLY_STOP_SKIP {b['batch_id']} ({ds}): {stop_reason}", flush=True)
                    continue
                bid, tasks, _ = runner.prepare_batch_tasks(
                    b, simulation_mode="FULL", field_alpha_counts=b["field_alpha_counts"], resume_queued=True
                )
                if len(tasks) < 2:
                    continue
                print(f"DISPATCH {bid} ({len(tasks)} ASI FULL UNUSED_ALPHA0, ds={ds})", flush=True)
                res = runner.run_prepared_tasks(bid, tasks, batch_size=min(8, len(tasks)))
                ledger._conn.execute("PRAGMA wal_checkpoint(PASSIVE)")
                total_done += int(res.get("completed", 0))
                print(json.dumps({"batch_id": bid, "dataset_id": ds, "result": res, "total_completed": total_done}), flush=True)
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
