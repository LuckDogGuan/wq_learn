"""Build a read-only promotion and review plan for route ⑥ (EUR/TOP2500/D1)."""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from collections import Counter, defaultdict
from collections.abc import Sequence
from contextlib import closing
from datetime import date
from pathlib import Path
from typing import Any

from wq_research_v2.expr_validator import ExprValidator, normalize_expression
from wq_research_v2.ra_evaluator import BLOCKING_WARNING_CHECKS
from wq_research_v2.sim_runner import extract_sharpe_2y_from_checks

REGION = "EUR"
UNIVERSE = "TOP2500"
MAX_PROMOTIONS = 16
MAX_PER_DATASET = 8
MAX_MISSING_2Y = 4
FINAL_CHECKS = {"SELF_CORRELATION", "PROD_CORRELATION", "POWER_POOL_CORRELATION", "REGULAR_SUBMISSION"}


def _check_evidence(row: sqlite3.Row) -> tuple[float | None, list[str]]:
    checks = json.loads(row["checks_json"] or "null")
    if not isinstance(checks, list):
        return None, []
    failed = [
        check["name"] for check in checks
        if isinstance(check, dict) and check.get("name") and check["name"] not in FINAL_CHECKS
        and (check.get("result") == "FAIL"
             or (check.get("result") == "WARNING" and check["name"] in BLOCKING_WARNING_CHECKS))
    ]
    return extract_sharpe_2y_from_checks(checks), sorted(set(failed))


def _build_specs(selected: dict[tuple[str, tuple[str, ...]], list[tuple[sqlite3.Row, dict, str]]]) -> list[dict]:
    specs = []
    for (dataset, _), entries in selected.items():
        entries.sort(key=lambda entry: entry[2])
        batch_hash = hashlib.sha256("\n".join(entry[2] for entry in entries).encode()).hexdigest()[:16]
        base_settings = entries[0][1]
        items = []
        for row, settings, _ in entries:
            items.append({
                "expression": row["expression"],
                "settings_override": {key: value for key, value in settings.items() if base_settings.get(key) != value},
                "source_side": row["source_side"],
                "template_id": row["template_id"],
                "primary_field_id": row["primary_field_id"],
                "parent_baseline_alpha_id": row["alpha_id"],
                "parent_quick_task_id": row["task_id"],
                "parent_family_id": row["parent_family_id"],
                "single_changed_axis": "simulation_mode",
            })
        specs.append({
            "batch_id": f"S3-R6-{UNIVERSE}-{dataset}-{batch_hash}",
            "region": REGION,
            "universe": UNIVERSE,
            "delay": 1,
            "queue_type": "NORMAL",
            "source_side": "MIXED_4_4" if len({item['source_side'] for item in items}) > 1 else items[0]["source_side"],
            "dataset_id": dataset,
            "simulation_mode": "FULL",
            "settings": base_settings,
            "items": items,
        })
    return specs


def _matches_platform(row: sqlite3.Row, alpha: dict) -> bool:
    return (alpha["type"] == "REGULAR" and alpha["stage"] == "IS"
            and normalize_expression(alpha["regular"]["code"]) == normalize_expression(row["expression"])
            and all(alpha["settings"].get(key) == value for key, value in json.loads(row["settings_json"]).items()))


def build_route6_plan(db: sqlite3.Connection, from_day: str, platform_details: Sequence[dict] = ()) -> dict[str, Any]:
    """Use the shared ledger for identity, keeping promotion and final-review evidence distinct."""
    db.row_factory = sqlite3.Row
    validator = ExprValidator()
    counts: Counter[str] = Counter()
    selected: dict[tuple[str, tuple[str, ...]], list[tuple[sqlite3.Row, dict, str]]] = defaultdict(list)
    selected_by_dataset: Counter[str] = Counter()
    seen_fields = set()
    seen_payloads = set()
    confirmed_by_id = {alpha["id"]: alpha for alpha in platform_details}
    full_recheck = []
    full_single_blocker = []
    rows = db.execute(
        """
        SELECT t.* FROM sim_tasks t
        WHERE region=? AND universe=? AND delay=1 AND est_platform_date>=?
          AND alpha_id IS NOT NULL AND sharpe>=1.25 AND fitness>=0.75
          AND (status='COMPLETED_FULL' OR (status='COMPLETED_QUICK' AND queue_type='NORMAL'
            AND (batch_id LIKE 'RA-R1-%' OR batch_id LIKE 'RA-R6-PILOT-%')
            AND coalesce(template_id, '') NOT LIKE 'PROBE%'
            AND batch_id NOT LIKE 'RA-R1-WDS-PROBE-%'))
        ORDER BY status, instr(coalesce(checks_json, ''), '"LOW_2Y_SHARPE"') > 0 DESC,
                 sharpe DESC, fitness DESC, margin DESC, task_id
        """, (REGION, UNIVERSE, from_day),
    )
    for row in rows:
        counts[row["status"]] += 1
        conflict = db.execute(
            "SELECT 1 FROM sim_tasks WHERE alpha_id=? AND payload_fingerprint<>? LIMIT 1",
            (row["alpha_id"], row["payload_fingerprint"]),
        ).fetchone()
        if conflict:
            alpha = confirmed_by_id.get(row["alpha_id"])
            if not alpha or not _matches_platform(row, alpha):
                counts["ALPHA_ID_CONFLICT"] += 1
                continue
            counts["COLLISION_PLATFORM_MATCH"] += 1
        two_year, failed = _check_evidence(row)
        if two_year is not None and two_year < 1.58 and "LOW_2Y_SHARPE" not in failed:
            failed.append("LOW_2Y_SHARPE")
        if row["status"] == "COMPLETED_FULL":
            if failed and len(failed) == 1:
                full_single_blocker.append((row, two_year, failed))
            elif not failed and row["sharpe"] >= 1.58 and row["fitness"] >= 1.0:
                full_recheck.append((row, two_year, failed))
            continue
        if failed:
            for name in failed:
                counts[f"QUICK_BLOCKER_{name}"] += 1
            continue
        dataset = row["dataset_id"]
        field = (dataset, row["primary_field_id"])
        if not dataset or not field[1]:
            counts["MISSING_FIELD_LINEAGE"] += 1
            continue
        if two_year is None and (row["sharpe"] < 1.58 or row["fitness"] < 1.0
                                 or counts["PROMOTED_MISSING_2Y"] >= MAX_MISSING_2Y):
            counts["QUICK_MISSING_2Y_HELD"] += 1
            continue
        settings = json.loads(row["settings_json"])
        if settings.get("simulationMode") != "QUICK" or settings.get("visualization") is not False:
            counts["QUICK_MODE_OR_SETTINGS_UNVERIFIED"] += 1
            continue
        settings["simulationMode"] = "FULL"
        report = validator.validate(row["expression"], settings)
        if not report.valid or report.canonical_dedup_key != row["canonical_dedup_key"]:
            counts["AST_OR_LINEAGE_MISMATCH"] += 1
            continue
        existing = db.execute(
            "SELECT status FROM sim_tasks WHERE payload_fingerprint=? AND status IN "
            "('QUEUED','SUBMITTED','COMPLETED_FULL','PENDING_RECONCILE','RESULTS_UNOBSERVED') LIMIT 1",
            (report.payload_fingerprint,),
        ).fetchone()
        if existing:
            counts["FULL_ALREADY_" + existing["status"]] += 1
            continue
        if (counts["PROMOTED"] >= MAX_PROMOTIONS or selected_by_dataset[dataset] >= MAX_PER_DATASET
                or field in seen_fields or report.payload_fingerprint in seen_payloads):
            counts["QUICK_HELD_BY_WAVE_LIMIT"] += 1
            continue
        # The runner merges overrides, so each batch must have the same settings keys.
        selected[(dataset, tuple(sorted(settings)))].append((row, settings, report.payload_fingerprint))
        selected_by_dataset[dataset] += 1
        seen_fields.add(field)
        seen_payloads.add(report.payload_fingerprint)
        counts["PROMOTED"] += 1
        if two_year is None:
            counts["PROMOTED_MISSING_2Y"] += 1

    reviews = {}
    for lane, candidates in (("full_needs_live_recheck", full_recheck), ("full_single_blocker", full_single_blocker)):
        by_alpha = {}
        for row, two_year, failed in sorted(candidates, key=lambda entry: -(entry[0]["margin"] or 0)):
            by_alpha.setdefault(row["alpha_id"], {
                "alpha_id": row["alpha_id"], "batch_id": row["batch_id"], "dataset": row["dataset_id"],
                "sharpe": row["sharpe"], "fitness": row["fitness"], "margin": row["margin"],
                "raw_2y": two_year, "blocking_checks": failed,
            })
        reviews[lane] = {"count": len(by_alpha), "first": list(by_alpha.values())[:8]}
    return {"region": REGION, "universe": UNIVERSE, "from_platform_day": from_day,
            "counts": dict(sorted(counts.items())), **reviews, "specs": _build_specs(selected)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True, help="Shared ledger or a consistent read-only snapshot")
    parser.add_argument("--from-day", type=date.fromisoformat, required=True, help="Inclusive New York platform day")
    parser.add_argument("--platform-details", type=Path, help="JSON array of BRAIN Alpha detail responses for resolving ambiguous IDs")
    parser.add_argument("--output", type=Path, help="Write only the generated FULL manifests into a new directory")
    args = parser.parse_args()
    details = json.loads(args.platform_details.read_text(encoding="utf-8")) if args.platform_details else []
    with closing(sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        plan = build_route6_plan(db, args.from_day.isoformat(), details)
    if args.output and plan["specs"]:
        args.output.mkdir(parents=True)
        for spec in plan["specs"]:
            (args.output / f"{spec['batch_id']}.json").write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(plan, indent=2))


if __name__ == "__main__":
    main()
