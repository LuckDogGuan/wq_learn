"""Stage and activate the December 2026 GLB TOPDIV3000 theme pilot."""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "wq_research_v2" / "src"))

from wq_research_v2.auth_session import BrainAuthSession
from wq_research_v2.config_loader import DATA_DIR, LEDGER_DB_PATH
from wq_research_v2.expr_validator import ExprValidator
from wq_research_v2.field_screener import FieldScreener
from wq_research_v2.intra_dataset_pair_miner import FieldMeta, normalize_field_meta
from wq_research_v2.job_os_manager import JobOSManager
from wq_research_v2.multiday_queue import _write_json, stage12_settings, validated_categories
from wq_research_v2.quota_tracker import current_est_platform_date
from wq_research_v2.runtime_control import RuntimeControl

REGION, UNIVERSE = "GLB", "TOPDIV3000"
START_DAY, LAST_DAY = "2026-12-07", "2027-01-03"
CAMPAIGN = "GLB-TOPDIV-THEME-20261207"
BASELINE = (
    FieldMeta("mdl140_qes_sinc_neut", "model140", "model", "MATRIX", 0.9533, 0.9507, 4),
    FieldMeta("mdl140_qes_sinc_comp", "model140", "model", "MATRIX", 0.9588, 0.9507, 7),
    FieldMeta("headline_sentiment_score", "other635", "other", "VECTOR", 0.8249, 1.0, 12),
    FieldMeta("price_position_within_annual_range", "model170", "model", "VECTOR", 1.0, 0.8998, 1),
)


def _specs(root: Path, job_id: str, fields: list[FieldMeta] | tuple[FieldMeta, ...]) -> list[Path]:
    settings = stage12_settings(REGION, UNIVERSE)
    validator = ExprValidator()
    screener = FieldScreener()
    paths = []
    for index, field in enumerate(fields):
        dataset = field.dataset_id
        if screener.is_dataset_blacklisted(REGION, dataset)[0] or screener.is_trap_field(field.field_id):
            raise ValueError(f"Blacklisted field or dataset: {field.field_id}")
        window = 5 if dataset == "other635" else 22
        level = f"ts_backfill({field.wrapped_expr()}, 21)"
        if dataset == "other635":
            level = f"ts_mean(ts_backfill({field.wrapped_expr()}, 5), 5)"
        change = f"ts_delta({level}, {window})"
        expressions = (f"rank({level})", f"reverse(rank({level}))",
                       f"rank({change})", f"reverse(rank({change}))")
        items = [
            {"expression": expression, "dataset_id": dataset, "primary_field_id": field.field_id,
             "template_id": f"GLB_TOPDIV_THEME_{variant}",
             "categories": list(validated_categories(expression, {field.field_id: field.category_id},
                                                    settings, validator=validator)),
             "category_count": 1}
            for variant, expression in enumerate(expressions)
        ]
        batch_id = f"{job_id}-{index:03d}"
        path = root / "campaigns" / CAMPAIGN / f"{batch_id}.json"
        _write_json(path, {"batch_id": batch_id, "queue_type": "NORMAL", "region": REGION,
                           "universe": UNIVERSE, "delay": 1, "dataset_id": dataset,
                           "simulation_mode": "QUICK", "settings": settings, "items": items})
        paths.append(path)
    return paths


def _save_metadata(root: Path, fields: list[FieldMeta] | tuple[FieldMeta, ...]) -> None:
    path = root / "metadata" / f"{REGION}-{UNIVERSE}.json"
    if path.is_file():
        snapshot = json.loads(path.read_text(encoding="utf-8"))
    else:
        snapshot = {"region": REGION, "universe": UNIVERSE, "delay": 1,
                    "source": "BRAIN /data-fields, 2026-12-06 baseline and campaign Theme filter",
                    "fields": []}
    rows = {row["id"]: row for row in snapshot["fields"]}
    for field in fields:
        rows[field.field_id] = {"id": field.field_id, "dataset_id": field.dataset_id,
                                "category_id": field.category_id, "type": field.field_type,
                                "coverage": field.coverage, "dateCoverage": field.date_coverage,
                                "alphaCount": field.alpha_count, "description": field.description}
    _write_json(path, {**snapshot, "fields": list(rows.values())})


def _theme_fields(client: BrainAuthSession) -> list[FieldMeta]:
    patterns = {"model140": "mdl140_qes_sinc_", "other635": "sentiment",
                "model170": "annual_range"}
    result = []
    for index, (dataset, pattern) in enumerate(patterns.items()):
        if index:
            time.sleep(3)
        response = client.get("/data-fields", params={
            "instrumentType": "EQUITY", "region": REGION, "universe": UNIVERSE, "delay": 1,
            "dataset.id": dataset, "theme": "true", "limit": 50, "offset": 0,
        }, timeout=15)
        response.raise_for_status()
        candidates = []
        for row in response.json()["results"]:
            if (row["region"], row["universe"], row["delay"]) != (REGION, UNIVERSE, 1):
                continue
            field = normalize_field_meta(row)
            if (field and field.dataset_id == dataset and field.category_id and pattern in field.field_id
                    and field.coverage >= 0.75 and field.date_coverage >= 0.60):
                candidates.append(field)
        result.extend(sorted(candidates, key=lambda field: (
            field.alpha_count, -field.coverage, field.field_id,
        ))[:1])
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "activate"))
    parser.add_argument("--job-root", type=Path, default=DATA_DIR / "job_os")
    parser.add_argument("--ledger", type=Path, default=LEDGER_DB_PATH)
    args = parser.parse_args(argv)
    day = current_est_platform_date()
    if args.action == "activate" and not START_DAY <= day <= LAST_DAY:
        print(f"Theme activation blocked outside {START_DAY} to {LAST_DAY}: {day}")
        return 1

    root = args.job_root
    baseline_id, theme_id = f"{CAMPAIGN}-BASE", f"{CAMPAIGN}-3X"
    manager = JobOSManager(args.ledger) if args.action == "activate" else None
    registered = {job.job_id for job in manager.list_jobs()} if manager is not None else set()
    baseline_paths = []
    if baseline_id not in registered:
        _save_metadata(root, BASELINE)
        baseline_paths = _specs(root, baseline_id, BASELINE)
    if manager is None:
        print(f"Prepared {len(baseline_paths)} batches and {4 * len(BASELINE)} seeds for {baseline_id}")
        return 0

    budget = RuntimeControl(root / "runtime_control.json").load().budget
    if baseline_paths:
        manager.enqueue_job(baseline_id, "GLB TOPDIV3000 theme baseline", REGION, UNIVERSE,
                            "S12", "QUICK", baseline_id + "-", 4 * len(BASELINE), priority=1,
                            spec_paths=baseline_paths, daily_hard_cap=budget.daily_hard_cap)
        print(f"{baseline_id}: priority 1, {4 * len(BASELINE)} baseline candidates")
    if theme_id in registered:
        return 0

    client = BrainAuthSession()
    try:
        client.authenticate()
        themed = _theme_fields(client)
    finally:
        client.close()
    if not themed:
        print("No eligible fields returned by the official Theme filter for the pilot datasets")
        return 1

    print("Theme-filtered fields:", ", ".join(field.field_id for field in themed))
    extra = [field for field in themed if field.field_id not in {row.field_id for row in BASELINE}]
    if extra:
        _save_metadata(root, extra)
        paths = _specs(root, theme_id, extra)
        manager.enqueue_job(theme_id, "GLB TOPDIV3000 single-dataset theme candidates", REGION, UNIVERSE,
                            "S12", "QUICK", theme_id + "-", 4 * len(extra), priority=1,
                            spec_paths=paths, daily_hard_cap=budget.daily_hard_cap)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
