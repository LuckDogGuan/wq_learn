"""Aggregate completed JobOS simulations and register deterministic follow-up jobs."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from collections import Counter, defaultdict
from collections.abc import Callable, Mapping
from contextlib import closing
from datetime import datetime
from pathlib import Path

from wq_research_v2.alpha_screen_rules import check_rows, get_d1_profile, infer_alpha_type, number, ra_hard
from wq_research_v2.expr_validator import ExprValidator
from wq_research_v2.config_loader import load_d1_thresholds
from wq_research_v2.field_rotation_registry import FieldRotationRegistry
from wq_research_v2.job_os_manager import (
    JobOSManager, MAX_QUEUE_DAYS, ManagedJob, QueueCapacityError, job_os_batch_size, literal_sql_prefix, read_job_spec,
)
from wq_research_v2.job_os_refinement import ABLATION_METRICS, next_refinement
from wq_research_v2.quota_tracker import NY_TZ
from wq_research_v2.route1_dual_ring import evaluate_stage12_template_status, is_blind_stage12_task
from wq_research_v2.seed_pruner import prune_similar_seeds

COMPLETED = {"COMPLETED_QUICK", "COMPLETED_FULL"}
UNOBSERVED = {"RESULTS_UNOBSERVED", "PENDING_RECONCILE"}
FAILED = {"FAILED_TECH", "SYNTAX_ERROR", "RATE_LIMITED_429", "BLACKLIST_SKIPPED"}
COMPARISON_ARMS = ("CONTROL", "TREATMENT")
COHORT_SCHEMA = """
    CREATE TABLE IF NOT EXISTS job_os_refinement_cohort (
        region TEXT NOT NULL, universe TEXT NOT NULL, fingerprint TEXT NOT NULL,
        seed_task_id TEXT NOT NULL UNIQUE, arm TEXT NOT NULL CHECK (arm IN ('CONTROL','TREATMENT')),
        PRIMARY KEY (region, universe, fingerprint)
    )
"""


def _write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(content, encoding="utf-8")
    temporary.replace(path)


def _write_json(path: Path, data: dict) -> None:
    _write_text(path, json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n")


class JobCallbackEngine:
    def __init__(
        self,
        manager: JobOSManager,
        report_dir: Path,
        *,
        inbox_dir: Path | None = None,
        ledger_path: Path | None = None,
        field_scoreboard_markdown: Path | None = None,
        field_categories: Callable[[str, str], Mapping[str, str]] | None = None,
        comparison_enabled: bool = False,
        seen_payload: Callable[[str], bool] | None = None,
    ) -> None:
        self.manager = manager
        self.report_dir = report_dir
        self.inbox_dir = inbox_dir if inbox_dir is not None else report_dir.parent / "normal_inbox"
        self.ledger_path = ledger_path if ledger_path is not None else report_dir / "JOB_COMPLETION_LEDGER.md"
        self.field_scoreboard_markdown = (field_scoreboard_markdown if field_scoreboard_markdown is not None
                                          else self.ledger_path.parent / "FIELD_SCOREBOARD_BY_REGION.md")
        self.field_categories = field_categories
        self.comparison_enabled = comparison_enabled
        self.seen_payload = seen_payload
        self.validator = ExprValidator()
        self.ra_thresholds = load_d1_thresholds()["regular_d1"]

    def on_job_completed(self, job: ManagedJob, *, daily_hard_cap: int = 4800,
                         comparison_enabled: bool | None = None, legacy_refinement: bool = False) -> dict:
        path = self.report_dir / f"{job.job_id}_summary.json"
        if path.is_file():
            report = json.loads(path.read_text(encoding="utf-8"))
        else:
            compare = self.comparison_enabled if comparison_enabled is None else comparison_enabled
            report = self._build_report(job, daily_hard_cap, compare and not legacy_refinement, legacy_refinement)
            _write_json(path, report)
        self._record_template_evidence(report)
        self._record_markdown(report)
        return report

    def _build_report(self, job: ManagedJob, daily_hard_cap: int, compare: bool, legacy_refinement: bool) -> dict:
        with closing(sqlite3.connect(self.manager.db_path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            rows = [dict(row) for row in db.execute(
                "SELECT * FROM sim_tasks WHERE batch_id LIKE ? ESCAPE '\\' "
                "AND region=? AND universe=? AND simulation_mode=? ORDER BY task_id",
                (literal_sql_prefix(job.batch_prefix), job.region, job.universe, job.sim_mode),
            ) if row["batch_id"].startswith(job.batch_prefix)]
            profiles = dict(db.execute(
                "SELECT field_id, MIN(pyramid_category) FROM field_profiles "
                "WHERE region=? AND universe=? AND delay=1 AND pyramid_category <> '' "
                "GROUP BY field_id HAVING COUNT(DISTINCT pyramid_category)=1",
                (job.region, job.universe),
            ))
            field_datasets = dict(db.execute(
                "SELECT field_id, MIN(dataset_id) FROM field_profiles "
                "WHERE region=? AND universe=? AND delay=1 AND dataset_id <> '' "
                "GROUP BY field_id HAVING COUNT(DISTINCT dataset_id)=1",
                (job.region, job.universe),
            ))
        if self.field_categories is not None:
            for field, category in self.field_categories(job.region, job.universe).items():
                profiles[field] = category if profiles.get(field, category).lower() == category.lower() else "unknown"
        spec_items = self._spec_items(job)
        counts = Counter(row["status"] for row in rows)
        completed = sum(counts[status] for status in COMPLETED)
        region_profile = get_d1_profile(job.region, "RA", job.universe)
        stage2_sharpe_min = region_profile["stage2_quick_sharpe_min"]
        stage1, stage2, stage3, near_line = [], [], [], []
        for row in rows:
            if row["status"] not in COMPLETED:
                continue
            item = spec_items.get(row["task_id"], {})
            passes_stage1 = (number(row["sharpe"]) or 0) >= 0.80
            if passes_stage1:
                stage1.append(row)
                if row["sharpe"] >= stage2_sharpe_min:
                    stage2.append(row)
            elif not (item.get("refinement") or {}).get("ablation"):
                continue
            evidence = self._candidate_evidence(row, profiles, item, field_datasets)
            if evidence is None:
                continue
            row.update(evidence)
            if not passes_stage1:
                continue
            hard = ra_hard(row["checks"], atom=(row.get("alpha_type") == "ATOM"), region=job.region)
            effective = row["pyramid_effective"]
            if effective is not None and effective >= 1 and hard.state == "PASS":
                if job.sim_mode == "FULL":
                    row["daily_final_state"] = "PENDING_DAILY_FINAL"
                stage3.append(row)
            if (hard.state == "FAIL" and len(hard.evidence["failures"]) == 1 and not hard.evidence["missing"]
                    and (effective is None or effective >= 1) and row["sharpe"] < stage2_sharpe_min):
                near_line.append(row)

        qualified = [row for row in stage2 if "categories" in row
                     and (row["pyramid_effective"] is None or row["pyramid_effective"] >= 1)]
        seeds, pruned = prune_similar_seeds(qualified)
        children = []
        derivation_status = None
        refinement_decisions = []
        if job.sim_mode == "QUICK" and job.auto_derive_s3 and (qualified or near_line):
            thresholds = self.ra_thresholds["chn" if job.region == "CHN" else "non_chn"]
            base_fit_min = 0.9 * next(value for key, value in thresholds.items() if key.startswith("fitness_"))
            fitness_min = 0.55 if (job.universe == "TOPDIV3000" or job.job_id.startswith("THEME-")) else base_fit_min
            eligible = qualified + near_line
            if not legacy_refinement:
                eligible = [seed for seed in eligible if _passes_quick_fitness(seed, fitness_min)]
            derivation_seeds, _ = prune_similar_seeds(eligible)
            selected_fields = set()
            nominated = []
            for seed in derivation_seeds:
                field = seed["primary_field_id"]
                if legacy_refinement or field not in selected_fields:
                    selected_fields.add(field)
                    nominated.append(seed)
            nominated = nominated[:16]
            arms = self._assign_cohort(job, nominated) if compare and nominated and not self._existing_child(job, f"{job.job_id}-S34") else {}
            plans = []
            for seed in nominated:
                arm = arms.get(seed["task_id"])
                if compare and not arm:
                    continue
                lineage = {"round": 1, "seed_task_id": seed["task_id"]}
                if arm:
                    lineage["comparison_arm"] = arm
                if legacy_refinement or arm == "CONTROL":
                    for decay in (5, 10):
                        plans.append((seed, {**seed["settings"], "decay": decay}, {**lineage, "strategy": "LEGACY", "setting": "decay"}))
                else:
                    plans.append((seed, seed["settings"], lineage))
            derivation_status = "NO_VALID_STAGE34_BATCH"
            try:
                child = self._enqueue_full(job, plans, daily_hard_cap)
            except QueueCapacityError:
                child = None
                derivation_status = "BLOCKED_QUEUE_CAPACITY"
            if child is not None:
                children.append(child)
                derivation_status = "ENQUEUED"
        if job.sim_mode == "FULL":
            plans = []
            for row in rows:
                spec = spec_items.get(row["task_id"], {})
                previous = spec.get("refinement")
                if not previous or previous.get("strategy") == "LEGACY":
                    continue
                ablation = previous.get("ablation")
                if "settings" in row:
                    refinement, reason = next_refinement(
                        row, previous, ablation_validator=self.validator, seen_payload=self.seen_payload,
                    )
                elif ablation:
                    refinement, reason = None, row["status"]
                else:
                    continue
                decision = {"alpha_id": row["alpha_id"], "round": previous["round"], "reason": reason}
                if ablation:
                    decision["ablation"] = {
                        **ablation, "expression": row["expression"], "target": previous["target"],
                        "status": row["status"], "checks": row.get("checks"),
                        "metrics": {key: row.get(key) for key in ABLATION_METRICS},
                    }
                    if refinement is not None:
                        decision["next_reference_alpha_id"] = refinement.get("baseline_alpha_id", row["alpha_id"])
                refinement_decisions.append(decision)
                if refinement is not None:
                    if previous.get("comparison_arm"):
                        refinement["comparison_arm"] = previous["comparison_arm"]
                    settings = dict(refinement["baseline_settings"])
                    if refinement["setting"] != "expression":
                        settings[refinement["setting"]] = refinement["value"]
                    plans.append((row, settings, refinement))
            if plans:
                try:
                    child = self._enqueue_full(job, plans, daily_hard_cap, suffix="REF")
                except QueueCapacityError:
                    derivation_status = "BLOCKED_QUEUE_CAPACITY"
                else:
                    if child is not None:
                        children.append(child)
            auto_pc_children = self._enqueue_auto_pc_for_stage3(job, stage3, daily_hard_cap)
            children.extend(auto_pc_children)
        self._record_field_evidence(job, rows, stage3)

        started_at = job.started_at or min((row["submitted_at_utc"] for row in rows if row["submitted_at_utc"]), default=None)
        finished_at = job.finished_at or max((row["completed_at_utc"] for row in rows if row["completed_at_utc"]), default=started_at)
        seconds = max(0, (datetime.fromisoformat(finished_at) - datetime.fromisoformat(started_at)).total_seconds()) if started_at and finished_at else 0
        return {
            "job_id": job.job_id, "region": job.region, "universe": job.universe,
            "parent_job_id": job.parent_job_id, "sim_mode": job.sim_mode, "batch_prefix": job.batch_prefix,
            "planned_total": job.planned_items, "completed": completed, "dedup_skipped": counts["DEDUP_SKIPPED"],
            "unobserved": sum(counts[status] for status in UNOBSERVED), "failed": sum(counts[status] for status in FAILED),
            "status_counts": dict(counts), "started_at": started_at, "finished_at": finished_at,
            "elapsed_minutes": round(seconds / 60, 3),
            "throughput_per_hour": round(completed * 3600 / seconds, 3) if seconds else None,
            "stage1": {"count": len(stage1), "hit_rate": len(stage1) / completed if completed else 0,
                       "top_ids": [row["alpha_id"] or row["task_id"] for row in sorted(stage1, key=lambda r: -r["sharpe"])[:5]]},
            "stage2": {"count": len(stage2), "hit_rate": len(stage2) / completed if completed else 0,
                       "category_or_pyramid_held": len(stage2) - len(qualified),
                       "seeds": [_candidate_summary(row, expression=True) for row in seeds], "pruned_count": len(pruned),
                       "near_line_seeds": [_candidate_summary(row, expression=True) for row in near_line]},
            "stage3": {"count": len(stage3), "candidates": [_candidate_summary(row) for row in stage3]},
            "children": children, "stage34_derivation": derivation_status, "templates": _template_samples(rows),
            "refinement_decisions": refinement_decisions,
        }

    @staticmethod
    def _spec_items(job: ManagedJob) -> dict[str, dict]:
        items = {}
        for spec_path in job.spec_paths:
            spec = read_job_spec(job, spec_path)
            for index, item in enumerate(spec["items"]):
                items[f"{spec['batch_id']}-{index:03d}"] = item
        return items

    def _assign_cohort(self, job: ManagedJob, seeds: list[dict]) -> dict[str, str]:
        assigned = {}
        with self.manager._connection(write=True) as db:
            db.execute(COHORT_SCHEMA)
            scope = (job.region, job.universe)
            counts = Counter(dict(db.execute("""SELECT arm, count(*) FROM job_os_refinement_cohort
                WHERE region=? AND universe=? GROUP BY arm""", scope)))
            def rank(seed):
                return hashlib.sha256(f"{'/'.join(scope)}/{seed['canonical_dedup_key']}".encode()).hexdigest()
            for seed in sorted(seeds, key=rank):
                fingerprint, task_id = seed["canonical_dedup_key"], seed["task_id"]
                existing = db.execute("""SELECT seed_task_id, arm FROM job_os_refinement_cohort
                    WHERE region=? AND universe=? AND fingerprint=?""", (*scope, fingerprint)).fetchone()
                if existing is not None:
                    if existing[0] == task_id:
                        assigned[task_id] = existing[1]
                    continue
                preference = COMPARISON_ARMS[int(rank(seed)[0], 16) % 2]
                arm = min(COMPARISON_ARMS, key=lambda name: (counts[name], name != preference))
                db.execute("INSERT INTO job_os_refinement_cohort VALUES (?,?,?,?,?)", (*scope, fingerprint, task_id, arm))
                assigned[task_id] = arm
                counts[arm] += 1
        return assigned

    def write_comparison_report(self) -> dict:
        """Read the immutable experiment arms and verified shipments."""
        cohorts = {}
        with self.manager._connection() as db:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE name='job_os_refinement_cohort'").fetchone():
                return {"state": "NOT_ENABLED", "coordinates": {}}
            for region, universe, arm, count in db.execute("""SELECT region, universe, arm, count(*)
                    FROM job_os_refinement_cohort GROUP BY region, universe, arm"""):
                record = cohorts.setdefault(f"{region}/{universe}", {name: {"nominated": 0, "completed_full": 0,
                    "attempted_full": 0, "results_unobserved_full": 0, "completed_full_by_ny_day": {},
                    "new_useful": 0, "new_useful_by_seed_ny_day": {},
                    "same_cluster_upgrades": 0, "same_cluster_upgrades_by_seed_ny_day": {}}
                    for name in COMPARISON_ARMS})
                record[arm]["nominated"] = count
            rows = db.execute("""
                SELECT t.task_id, t.region, t.universe, t.status, t.submitted_at_utc, c.arm, j.job_id
                FROM job_os_refinement_cohort c JOIN sim_tasks t ON t.parent_quick_task_id=c.seed_task_id
                    AND t.region=c.region AND t.universe=c.universe
                JOIN managed_jobs j ON t.batch_id>=j.batch_prefix
                    AND t.batch_id<substr(j.batch_prefix,1,length(j.batch_prefix)-1)
                                   || char(unicode(substr(j.batch_prefix,-1))+1)
                WHERE t.simulation_mode='FULL' AND t.submitted_at_utc IS NOT NULL
            """).fetchall()
            receipts = []
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='job_os_daily_final'").fetchone():
                receipts = db.execute("""SELECT alpha_id, task_id, json_extract(evidence_json,'$.shipment')
                    FROM job_os_daily_final
                    WHERE state='READY' AND json_extract(evidence_json,'$.shipment') IN ('NEW','REPLACEMENT')
                    AND json_extract(evidence_json,'$.tag_sync') IN ('SYNCED','READBACK_RECONCILED')
                    AND COALESCE(json_array_length(evidence_json,'$.supersedes'),0)=0
                    ORDER BY ny_day, updated_at_utc, alpha_id""").fetchall()
        specs = {}
        completed_tasks = {}
        for task_id, region, universe, status, sent_at, arm, job_id in rows:
            if job_id not in specs:
                specs[job_id] = self._spec_items(self.manager.get_job(job_id))
            item_arm = specs[job_id].get(task_id, {}).get("refinement", {}).get("comparison_arm")
            if item_arm != arm:
                continue
            record = cohorts[f"{region}/{universe}"][arm]
            record["attempted_full"] += 1
            if status == "COMPLETED_FULL":
                record["completed_full"] += 1
                day = datetime.fromisoformat(sent_at).astimezone(NY_TZ).date().isoformat()
                counts = record["completed_full_by_ny_day"]
                counts[day] = counts.get(day, 0) + 1
                completed_tasks[task_id] = (record, day)
            elif status == "RESULTS_UNOBSERVED":
                record["results_unobserved_full"] += 1
        counted_shipments = set()
        for alpha_id, task_id, shipment in receipts:
            key = (alpha_id, shipment)
            if key not in counted_shipments and task_id in completed_tasks:
                record, day = completed_tasks[task_id]
                metric = "new_useful" if shipment == "NEW" else "same_cluster_upgrades"
                record[metric] += 1
                counts = record[f"{metric}_by_seed_ny_day"]
                counts[day] = counts.get(day, 0) + 1
                counted_shipments.add(key)
        output = {}
        for scope, arms in cohorts.items():
            overlap = sorted(set.intersection(*(set(record["completed_full_by_ny_day"]) for record in arms.values())))
            for record in arms.values():
                attempted = record["attempted_full"]
                record["full_unobserved_rate"] = record["results_unobserved_full"] / attempted if attempted else None
                n = record["completed_full"]
                record["new_useful_per_100_completed_full"] = 100 * record["new_useful"] / n if n else None
                n = sum(record["completed_full_by_ny_day"][day] for day in overlap)
                confirmed = sum(record["new_useful_by_seed_ny_day"].get(day, 0) for day in overlap)
                record["matched_completed_full"] = n
                record["matched_new_useful"] = confirmed
                record["matched_new_useful_per_100_full"] = 100 * confirmed / n if n else None
                record["matched_same_cluster_upgrades"] = sum(
                    record["same_cluster_upgrades_by_seed_ny_day"].get(day, 0) for day in overlap
                )
            output[scope] = {"arms": arms, "overlapping_ny_days": overlap,
                             "sample_ready": len(overlap) >= 3 and min(record["matched_completed_full"] for record in arms.values()) >= 100}
        report = {"state": "TRACKING", "coordinates": output}
        _write_json(self.report_dir / "RA_REFINEMENT_COMPARISON.json", report)
        return report

    def _candidate_evidence(
        self, row: dict, profiles: Mapping[str, str], item: dict | None,
        field_datasets: Mapping[str, str] | None = None,
    ) -> dict | None:
        settings = json.loads(row["settings_json"])
        if row["delay"] != 1 or type(settings.get("delay")) is not int or settings["delay"] != 1 or not row["alpha_id"]:
            return None
        if settings.get("region") != row["region"] or settings.get("universe") != row["universe"]:
            return None
        result = self.validator.validate(row["expression"], settings)
        if not result.valid or not result.fields_used:
            return None
        categories = {str(profiles.get(field) or "").strip().lower() for field in result.fields_used}
        checks = check_rows({"checks": json.loads(row["checks_json"] or "null")})
        pyramid = next((row for row in checks if row["name"] == "MATCHES_PYRAMID"), {})
        effective = number(pyramid.get("effective"))
        declared = set()
        if item and str(item["expression"]).strip() == row["expression"]:
            declared = {value.strip().lower() for value in item.get("categories", []) if isinstance(value, str) and value.strip()}
        if categories & {"", "unknown"} or (declared and declared != categories):
            return None
        if not 1 <= len(categories) <= 2:
            return None
        ds_map = dict(field_datasets or {})
        if row.get("primary_field_id") and row.get("dataset_id"):
            ds_map.setdefault(str(row["primary_field_id"]), str(row["dataset_id"]))
        alpha_type = infer_alpha_type(
            checks,
            datasets=ds_map,
            operators=result.operators_used,
            fields=result.fields_used,
        )
        return {"categories": sorted(categories), "category_count": len(categories), "pyramid_effective": effective,
                "checks": checks, "settings": settings, "alpha_type": alpha_type}

    def _enqueue_full(self, job: ManagedJob, plans: list[tuple[dict, dict, dict]], daily_hard_cap: int,
                      *, suffix: str = "S34") -> str | None:
        child_id = f"{job.job_id}-{suffix}"
        if self._existing_child(job, child_id):
            return child_id
        # Refinement IDs extend their parent's ID, but batch prefixes must not overlap.
        prefix = (f"S3-{child_id}-" if suffix == "S34"
                  else f"S3-REF-{hashlib.sha256(child_id.encode()).hexdigest()[:20]}-")
        groups = defaultdict(list)
        for seed, settings, refinement in plans:
            if not seed["dataset_id"]:
                continue
            base = {**settings, "simulationMode": "FULL", "maxTrade": "ON", "visualization": False}
            group_key = (seed["dataset_id"], json.dumps(base, sort_keys=True))
            expression = (refinement["value"] if refinement.get("setting") == "expression"
                          else refinement.get("expression", seed["expression"]))
            if self.validator.validate(expression, base).valid:
                groups[group_key].append({
                    "expression": expression, "refinement": refinement,
                    "source_side": seed["source_side"], "template_id": seed["template_id"],
                    "primary_field_id": seed["primary_field_id"], "categories": seed["categories"],
                    "category_count": seed["category_count"],
                    "parent_baseline_alpha_id": refinement.get("baseline_alpha_id", seed["alpha_id"]),
                    "parent_quick_task_id": refinement["seed_task_id"],
                    "parent_family_id": seed["parent_family_id"], "single_changed_axis": refinement.get("setting", "simulationMode"),
                })
        planned_total = sum(len(items) for items in groups.values())
        if planned_total > max(0, MAX_QUEUE_DAYS * daily_hard_cap - self.manager.remaining_items()):
            raise QueueCapacityError("Stage 3–4 child would exceed the queue runway")
        spec_paths = []
        batch_size = job_os_batch_size(job.region, job.universe)
        for (dataset_id, base_json), items in groups.items():
            for start in range(0, len(items), batch_size):
                batch = items[start:start + batch_size]
                sources = {item["source_side"] for item in batch}
                batch_id = f"{prefix}{len(spec_paths):05d}"
                path = self.inbox_dir / f"{batch_id}.json"
                _write_json(path, {"batch_id": batch_id, "region": job.region, "universe": job.universe, "delay": 1,
                                   "queue_type": "NORMAL", "simulation_mode": "FULL", "dataset_id": dataset_id,
                                   "source_side": sources.pop() if len(sources) == 1 else "MIXED_4_4",
                                   "settings": json.loads(base_json), "items": batch})
                spec_paths.append(str(path.resolve()))
        if not spec_paths:
            return None
        self.manager.enqueue_job(child_id, f"Stage 3–4 from {job.job_id}", job.region, job.universe,
                                 "S34", "FULL", prefix, planned_total, priority=max(1, job.priority - 10),
                                 parent_job_id=job.job_id, auto_derive_s3=False, spec_paths=spec_paths,
                                 daily_hard_cap=daily_hard_cap)
        return child_id

    def _existing_child(self, job: ManagedJob, child_id: str) -> bool:
        try:
            child = self.manager.get_job(child_id)
        except KeyError:
            return False
        if child.parent_job_id != job.job_id:
            raise ValueError(f"derived job ID belongs to a different parent: {child_id}")
        return True

    def _already_has_numeric_pc(self, alpha_ids: list[str]) -> set[str]:
        if not alpha_ids:
            return set()
        found: set[str] = set()
        with closing(sqlite3.connect(self.manager.db_path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='screen_reads'").fetchone():
                placeholders = ",".join("?" for _ in alpha_ids)
                for aid, payload in db.execute(
                    f"SELECT alpha_id, payload_json FROM screen_reads "
                    f"WHERE endpoint='pc' AND state='OK' AND alpha_id IN ({placeholders})",
                    alpha_ids,
                ):
                    try:
                        val = number(json.loads(payload or "{}").get("max"))
                    except (ValueError, TypeError):
                        val = None
                    if val is not None and -1 <= val <= 1:
                        found.add(aid)
        return found

    def _enqueue_auto_pc_for_stage3(
        self, job: ManagedJob, stage3: list[dict], daily_hard_cap: int, *,
        job_id_override: str | None = None,
    ) -> list[str]:
        """Auto-enqueue priority-1 NEXT_BATCH EXCLUSIVE_PC job for ALL 0-FAIL FULL candidates (no count cap)."""
        if not stage3:
            return []
        existing_ids: set[str] = set()
        for existing in self.manager.list_jobs():
            if existing.stage_band == "EXCLUSIVE_PC" and existing.state != "DELETED":
                existing_ids.update(existing.alpha_ids)
        ordered = sorted(
            stage3,
            key=lambda row: (-(number(row.get("margin")) or 0.0), -(number(row.get("sharpe")) or 0.0), str(row.get("alpha_id") or "")),
        )
        candidate_ids = [
            str(row.get("alpha_id") or "").strip()
            for row in ordered
            if str(row.get("alpha_id") or "").strip().isalnum()
        ]
        already_pc = self._already_has_numeric_pc(candidate_ids)
        fresh: list[str] = []
        seen: set[str] = set()
        for aid in candidate_ids:
            if not aid or aid in existing_ids or aid in already_pc or aid in seen:
                continue
            seen.add(aid)
            fresh.append(aid)
        if not fresh:
            return []
        pc_job_id = job_id_override or f"AUTO-PC-{job.job_id}"
        try:
            self.manager.enqueue_job(
                pc_job_id,
                f"Auto PC {job_id_override or job.job_id}",
                job.region,
                job.universe,
                "EXCLUSIVE_PC",
                "PC",
                f"{pc_job_id}-",
                len(fresh),
                priority=1,
                parent_job_id=job.job_id,
                auto_derive_s3=False,
                alpha_ids=tuple(fresh),
                daily_hard_cap=daily_hard_cap,
                handoff="NEXT_BATCH",
                auto_pc=True,
            )
        except ValueError:
            return []
        return [pc_job_id]

    def enqueue_auto_pc_for_batch(
        self, job: ManagedJob, batch_id: str, *, daily_hard_cap: int = 4800,
    ) -> list[str]:
        """Immediately enqueue ALL 0-FAIL passing RA/ATOM FULL alphas right after a batch finishes."""
        if job.sim_mode != "FULL":
            return []
        with closing(sqlite3.connect(self.manager.db_path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            rows = [dict(row) for row in db.execute(
                "SELECT * FROM sim_tasks WHERE batch_id=? AND status='COMPLETED_FULL' "
                "AND simulation_mode='FULL' AND delay=1 AND alpha_id IS NOT NULL AND alpha_id != '' "
                "ORDER BY margin DESC, sharpe DESC, task_id",
                (batch_id,),
            )]
        if not rows:
            return []
        passing: list[dict] = []
        for row in rows:
            checks = check_rows({"checks": json.loads(row.get("checks_json") or "[]")})
            if any(c.get("result") == "FAIL" for c in checks):
                continue
            pyr_vals = [number(c.get("effective")) for c in checks if c.get("name") == "MATCHES_PYRAMID"]
            effective = pyr_vals[0] if pyr_vals and len(set(pyr_vals)) == 1 else None
            if effective is not None and effective < 1:
                continue
            alpha_type = infer_alpha_type(checks)
            hard = ra_hard(checks, atom=(alpha_type == "ATOM"), region=job.region)
            if hard.state == "PASS":
                passing.append(row)
        if not passing:
            return []
        safe_batch = "".join(ch if ch.isalnum() or ch in "._-" else "-" for ch in batch_id)
        return self._enqueue_auto_pc_for_stage3(
            job, passing, daily_hard_cap, job_id_override=f"AUTO-PC-B-{safe_batch}",
        )

    def enqueue_pc_rescues(self, day: str, daily_hard_cap: int) -> list[str]:
        with closing(sqlite3.connect(self.manager.db_path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE name='job_os_daily_final'").fetchone():
                return []
            db.row_factory = sqlite3.Row
            rows = [dict(row) for row in db.execute("""
                SELECT t.*, j.job_id, f.evidence_json FROM job_os_daily_final f
                JOIN sim_tasks t USING(task_id)
                JOIN managed_jobs j ON t.batch_id>=j.batch_prefix
                  AND t.batch_id<substr(j.batch_prefix,1,length(j.batch_prefix)-1)
                                  || char(unicode(substr(j.batch_prefix,-1))+1)
                WHERE f.ny_day < ? AND f.state='PC_RESCUE' AND json_extract(f.evidence_json,'$.rescue_eligible')=1
                  AND j.state='COMPLETED'
                  AND NOT EXISTS (SELECT 1 FROM job_os_daily_final newer
                                  WHERE newer.alpha_id=f.alpha_id AND newer.ny_day>f.ny_day)
                ORDER BY f.ny_day DESC, t.margin DESC
            """, (day,))]
        children = []
        for row in rows:
            job = self.manager.get_job(row["job_id"])
            suffix = f"PCR-{row['alpha_id']}"
            if self._existing_child(job, f"{job.job_id}-{suffix}"):
                continue
            item = self._spec_items(job).get(row["task_id"], {})
            previous = item.get("refinement")
            if not previous or previous.get("strategy") == "LEGACY":
                continue
            proof = json.loads(row["evidence_json"])
            profiles = self.field_categories(job.region, job.universe) if self.field_categories is not None else {}
            evidence = self._candidate_evidence(row, profiles, item)
            if evidence is None or tuple(evidence["categories"]) != tuple(sorted(proof["categories"])):
                continue
            row.update(evidence)
            refinement, _ = next_refinement(row, previous, pc_rescue=proof)
            if refinement is None:
                continue
            if previous.get("comparison_arm"):
                refinement["comparison_arm"] = previous["comparison_arm"]
            settings = {**refinement["baseline_settings"], refinement["setting"]: refinement["value"]}
            try:
                child = self._enqueue_full(job, [(row, settings, refinement)], daily_hard_cap, suffix=suffix)
            except QueueCapacityError:
                break
            if child:
                children.append(child)
        return children

    def _record_template_evidence(self, report: dict) -> None:
        samples = report.get("templates", {})
        path = self.report_dir.parent / "route1_dual_ring_state.json"
        if not samples or not path.is_file():
            return
        state = json.loads(path.read_text(encoding="utf-8"))
        applied = state.setdefault("evidence_job_ids", [])
        if report["job_id"] in applied:
            return
        coordinate = f"{report['region']}/{report['universe']}"
        records = state.setdefault("stage12_evidence", {}).setdefault(coordinate, {})
        for template_id, counts in sorted(samples.items()):
            record = records.setdefault(template_id, {})
            for key, count in counts.items():
                record[key] = record.get(key, 0) + count
            if record.get("status") not in {"BLACKLIST_STAGE12", "BLACKLISTED_STAGE12"}:
                record["status"] = evaluate_stage12_template_status(
                    template_id=template_id, blind_samples=record["blind_samples"],
                    hits_ge_080=record["hits_ge_080"], hits_ge_125=record["hits_ge_125"],
                    is_stage3_refiner=template_id in state.get("stage3_refiner_only_ids", ()),
                )
        applied.append(report["job_id"])
        _write_json(path, state)

    def _record_field_evidence(self, job: ManagedJob, rows: list[dict], stage3: list[dict]) -> None:
        passed = {row["task_id"] for row in stage3}
        evidence = []
        for row in rows:
            blind = _is_blind_sample(row)
            ra_pass = row["task_id"] in passed
            if (blind or ra_pass) and row["dataset_id"] and row["primary_field_id"]:
                evidence.append({
                    "region": row["region"], "universe": row["universe"], "dataset_id": row["dataset_id"],
                    "field_id": row["primary_field_id"], "sharpe": row["sharpe"],
                    "blind_sample": blind, "ra_pass": ra_pass,
                })
        if evidence:
            registry = FieldRotationRegistry(self.report_dir.parent / "field_scoreboard.json", self.field_scoreboard_markdown)
            registry.record_batch(f"JOBOS:{job.job_id}", evidence)

    def _record_markdown(self, report: dict) -> None:
        text = (self.ledger_path.read_text(encoding="utf-8") if self.ledger_path.is_file()
                else "# Job completion ledger\n\n| Job | Region | Completed / planned | Dedup | Unobserved | Failed | Minutes | Stage 1 | Stage 2 | Stage 3 | Parent | Children |\n"
                     "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|\n")
        prefix = f"| `{report['job_id']}` |"
        if any(line.startswith(prefix) for line in text.splitlines()):
            return
        children = ", ".join(f"`{child}`" for child in report["children"]) or "—"
        parent = f"`{report['parent_job_id']}`" if report["parent_job_id"] else "—"
        _write_text(self.ledger_path, text.rstrip() + "\n" +
                    f"{prefix} {report['region']} | {report['completed']} / {report['planned_total']} | "
                    f"{report['dedup_skipped']} | {report['unobserved']} | {report['failed']} | "
                    f"{report['elapsed_minutes']} | {report['stage1']['count']} | {report['stage2']['count']} | "
                    f"{report['stage3']['count']} | {parent} | {children} |\n")


def _passes_quick_fitness(seed: dict, fitness_min: float) -> bool:
    fitness = number(seed["fitness"]) or 0
    if fitness >= fitness_min:
        return True
    turnover = number(seed["turnover"]) or 0
    # Project to the Fitness turnover floor for nomination only. FULL must pass its actual checks.
    return (seed["sharpe"] >= 1.25 and turnover > 0.25
            and fitness * (min(turnover, 1.5) / 0.125) ** 0.5 >= fitness_min)


def _candidate_summary(row: dict, *, expression: bool = False) -> dict:
    keys = ("alpha_id", "task_id", "dataset_id", "alpha_type", "sharpe", "fitness", "margin", "turnover", "categories",
            "category_count", "pyramid_effective", "daily_final_state")
    return {key: row[key] for key in (*keys, "expression") if key in row and (key != "expression" or expression)}


def _template_samples(rows: list[dict]) -> dict[str, dict]:
    samples = {}
    for row in rows:
        template = row["template_id"]
        sharpe = number(row["sharpe"])
        if not template or not _is_blind_sample(row):
            continue
        count = samples.setdefault(template, {"blind_samples": 0, "hits_ge_080": 0, "hits_ge_125": 0})
        count["blind_samples"] += 1
        count["hits_ge_080"] += sharpe >= .80
        count["hits_ge_125"] += sharpe >= 1.25
    return samples


def _is_blind_sample(row: dict) -> bool:
    return (row["status"] == "COMPLETED_QUICK" and number(row["sharpe"]) is not None
            and is_blind_stage12_task(row["batch_id"], row["simulation_mode"], row["expression"]))
