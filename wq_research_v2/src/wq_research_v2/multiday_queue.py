"""Build the next JobOS tranche from auditable, coordinate-specific D1 field snapshots."""
from __future__ import annotations

import hashlib
import itertools
import json
from collections import defaultdict
from pathlib import Path

from wq_research_v2.config_loader import CONFIG_DIR, LEGACY_CORE_DIR, REPO_ROOT
from wq_research_v2.expr_validator import ExprValidator, compute_payload_fingerprint
from wq_research_v2.field_screener import FieldScreener
from wq_research_v2.intra_dataset_pair_miner import (
    FieldMeta, build_mode_a_expressions, build_strict_2cat_multileg_expr,
    find_intra_dataset_pairs, normalize_field_meta,
)
from wq_research_v2.job_os_manager import DEFAULT_REGION_ORDER, MAX_QUEUE_DAYS, job_os_batch_size
from wq_research_v2.legacy_template_harvester import harvest_legacy_templates
from wq_research_v2.quota_tracker import current_est_platform_date
from wq_research_v2.region_template_adapter import adapt_rings_for_region
from wq_research_v2.route1_dual_ring import BLACKLISTED_STAGE12_TEMPLATES
from wq_research_v2.runtime_control import RotationControl

REGION_UNIVERSES = dict(EUR="TOP1200", USA="TOP3000", GLB="TOP3000", GBR="TOP700", IND="TOP500", ASI="MINVOL1M")
GLB_REGION_ORDER = tuple(REGION_UNIVERSES)
BIG4_REGION_ORDER = ("EUR", "USA", "GLB", "ASI")
BIG4_NO_GLB_REGION_ORDER = ("EUR", "USA", "ASI")
ROLLING_REGION_ORDERS = (
    DEFAULT_REGION_ORDER,
    GLB_REGION_ORDER,
    BIG4_REGION_ORDER,
    BIG4_NO_GLB_REGION_ORDER,
)


def load_field_metadata(root: Path, region: str, universe: str) -> dict[str, FieldMeta]:
    filename = f"{region}.json" if REGION_UNIVERSES.get(region) == universe else f"{region}-{universe}.json"
    path = root / "metadata" / filename
    if not path.is_file():
        return {}
    snapshot = json.loads(path.read_text(encoding="utf-8"))
    if (snapshot["region"], snapshot["universe"], snapshot["delay"]) != (region, universe, 1) or not snapshot["source"]:
        raise ValueError(f"Wrong D1 coordinates or missing source in {path}")
    result = {}
    for row in snapshot["fields"]:
        meta = normalize_field_meta(row)
        if meta and meta.dataset_id and meta.category_id:
            if meta.field_id in result and (result[meta.field_id].category_id, result[meta.field_id].dataset_id) != (meta.category_id, meta.dataset_id):
                raise ValueError(f"Conflicting field metadata in {path}: {meta.field_id}")
            result[meta.field_id] = meta
    return result


def field_categories(root: Path, region: str, universe: str) -> dict[str, str]:
    return {key: meta.category_id for key, meta in load_field_metadata(root, region, universe).items()}


def validated_categories(expression: str, field_map: dict[str, str], settings=None, *, validator=None, report=None) -> tuple[str, ...]:
    if report is None:
        report = (validator or ExprValidator()).validate(expression, settings or {"delay": 1})
    if not report.valid:
        raise ValueError("; ".join(report.errors))
    unknown = set(report.fields_used) - field_map.keys()
    if unknown:
        raise ValueError(f"Missing category evidence for {', '.join(sorted(unknown))}")
    categories = tuple(sorted({field_map[field] for field in report.fields_used}))
    if not 1 <= len(categories) <= 2:
        raise ValueError(f"Expected one or two proven categories, got {categories}")
    return categories


def blocked_rotation_task(rules, item: dict, validator: ExprValidator, settings: dict, *, field_metadata=None, report=None) -> bool:
    if rules.blocked(item.get("dataset_id", ""), item.get("primary_field_id", ""), item.get("template_id", "")):
        return True
    if any(key.startswith(("field:", "dataset:")) for key in rules.paused):
        fields = (report if report is not None else validator.validate(item["expression"], settings)).fields_used
        return any(rules.blocked(field_metadata[name].dataset_id if field_metadata and name in field_metadata else "",
                                 name, "") for name in fields)
    return False


def stage12_settings(region: str, universe: str) -> dict:
    return {"instrumentType": "EQUITY", "region": region, "universe": universe, "delay": 1,
            "neutralization": "SUBINDUSTRY", "decay": 0, "maxTrade": "ON", "truncation": 0.06,
            "pasteurization": "ON", "unitHandling": "VERIFY", "nanHandling": "OFF", "language": "FASTEXPR",
            "visualization": False, "simulationMode": "QUICK", "testPeriod": "P0Y0M"}


def _candidates(fields, good, unverified, validator, rules, cursors):
    raw = [{"id": f.field_id, "dataset_id": f.dataset_id, "category_id": f.category_id,
            "type": f.field_type, "coverage": f.coverage, "date_coverage": f.date_coverage,
            "description": f.description} for f in fields]
    by_field = {f.field_id: f for f in fields}
    partners = defaultdict(list)
    for pair in find_intra_dataset_pairs(raw):
        partners[pair.field_a].extend(build_mode_a_expressions(pair, validator))

    first_by_category = {}
    for field in fields:
        first_by_category.setdefault(field.category_id, field)

    for index, field in enumerate(fields):
        wrapped = f"ts_backfill({field.wrapped_expr()}, 21)"
        for side, rings in (("good", good), ("unv", unverified)):
            if not (rules.good if side == "good" else rules.unverified):
                continue
            offset = (cursors.get(f"{side}_cursor", 0) + index) % len(rings) if rings else 0
            for template in rings[offset:] + rings[:offset]:
                yield template["fmt"].replace("{x}", wrapped), field.dataset_id, field.field_id, template["id"], side
        if not rules.unverified:
            continue
        for cand in partners[field.field_id]:
            yield cand.expression, field.dataset_id, field.field_id, f"JOBOS_A_{cand.family}", "unv"
        nearby = fields[max(0, index - 2):index] + fields[index + 1:index + 3]
        other_categories = [f for category, f in first_by_category.items() if category != field.category_id]
        for other in nearby + other_categories:
            if other.field_id not in by_field or other.field_id == field.field_id:
                continue
            def leg(f):
                return f.category_id, f.dataset_id, f.field_id, f"group_zscore(ts_backfill({f.wrapped_expr()}, 21), subindustry)"
            cand = build_strict_2cat_multileg_expr(leg(field), leg(other), validator=validator)
            if cand:
                yield cand.expression, field.dataset_id, field.field_id, f"JOBOS_{cand.mode}", "unv"


def _theme_candidates(fields, raw_meta_by_id, good, unverified, validator, rules, cursors):
    """Yield Theme-first candidates prioritizing single-dataset (3x eligible) and intra-dataset pairs first."""
    raw = [{"id": f.field_id, "dataset_id": f.dataset_id, "category_id": f.category_id,
            "type": f.field_type, "coverage": f.coverage, "date_coverage": f.date_coverage,
            "description": f.description} for f in fields]
    by_field = {f.field_id: f for f in fields}
    partners = defaultdict(list)
    for pair in find_intra_dataset_pairs(raw, min_coverage=0.75, min_date_coverage=0.60):
        partners[pair.field_a].extend(build_mode_a_expressions(pair, validator))

    # Pass 1: Single-dataset templates + intra-dataset economic pairs (preserves 3x single-dataset eligibility & lightweight on GLB)
    for index, field in enumerate(fields):
        wrapped = f"ts_backfill({field.wrapped_expr()}, 21)"
        for side, rings in (("good", good), ("unv", unverified)):
            if not (rules.good if side == "good" else rules.unverified):
                continue
            offset = (cursors.get(f"{side}_cursor", 0) + index) % len(rings) if rings else 0
            for template in rings[offset:] + rings[:offset]:
                # Keep fundamental44 lightweight on 3000-stock GLB universes
                if field.dataset_id == "fundamental44" and template["fmt"].count("(") > 5:
                    continue
                yield template["fmt"].replace("{x}", wrapped), field.dataset_id, field.field_id, template["id"], side
        if rules.unverified:
            for cand in partners[field.field_id]:
                yield cand.expression, field.dataset_id, field.field_id, f"THEME_A_{cand.family}", "unv"

    # Pass 2: High-multiplier <=2-category pairings across approved theme datasets (2x + min_pyramid)
    if not rules.unverified:
        return
    first_by_dataset = {}
    for field in fields:
        first_by_dataset.setdefault(field.dataset_id, field)
    anchors = list(first_by_dataset.values())[:12]
    for index, field in enumerate(fields):
        for other in anchors:
            if other.field_id not in by_field or other.field_id == field.field_id or other.dataset_id == field.dataset_id:
                continue
            def leg(f):
                return f.category_id, f.dataset_id, f.field_id, f"group_zscore(ts_backfill({f.wrapped_expr()}, 21), subindustry)"
            cand = build_strict_2cat_multileg_expr(leg(field), leg(other), validator=validator)
            if cand:
                yield cand.expression, field.dataset_id, field.field_id, f"THEME_{cand.mode}", "unv"


def _active_themes_for_day(policy: dict, region_order: tuple[str, ...], day_est: str) -> list[dict]:
    if not policy.get("theme_first_enabled", True):
        return []
    result = []
    for theme in policy.get("active_themes", ()):
        start_est = str(theme.get("start_est") or "")
        end_est = str(theme.get("end_est") or "")
        region = str(theme.get("region") or "").upper()
        universe = str(theme.get("universe") or "").upper()
        if region in region_order and universe and start_est <= day_est <= end_est:
            result.append({**theme, "region": region, "universe": universe})
    return result


def _refill_theme_tranche(
    manager,
    root: Path,
    theme: dict,
    *,
    capacity: int,
    daily_hard_cap: int,
    max_runway_days: float,
    ledger,
    registry,
    validator: ExprValidator,
    screener: FieldScreener,
    ring: dict,
    rotation: RotationControl,
    state: dict,
    rotation_path: Path,
    seen: set[str],
    dataset_stopped,
    jobs,
    batch_size_fn=None,
) -> tuple[int, list[str]]:
    region, universe = theme["region"], theme["universe"]
    meta_file = root / "metadata" / (f"{region}.json" if REGION_UNIVERSES.get(region) == universe else f"{region}-{universe}.json")
    if capacity <= 0 or not meta_file.is_file():
        return 0, []
    field_map = load_field_metadata(root, region, universe)
    if not field_map:
        return 0, []
    raw_snapshot = json.loads(meta_file.read_text(encoding="utf-8"))
    raw_by_id = {str(r.get("id") or ""): r for r in raw_snapshot.get("fields", ()) if r.get("id")}

    excluded_ds = set(theme.get("excluded_datasets", ()))
    recommended_ds = list(theme.get("recommended_datasets", ()))
    approved_ds = list(theme.get("approved_datasets", ()))
    anchor_fields = list(theme.get("anchor_fields", ()))
    anchor_rank = {fid: idx for idx, fid in enumerate(anchor_fields)}
    rec_rank = {ds: idx for idx, ds in enumerate(recommended_ds)}
    app_rank = {ds: idx for idx, ds in enumerate(approved_ds)}

    rules = rotation.for_scope(region, universe)
    scope = f"{region}/{universe}"
    scope_state = state.setdefault(scope, {})
    cursors = scope_state.setdefault("cursors", dict(ring.get("cursors", {})))
    evidence = ring.get("stage12_evidence", {}).get(scope, {})
    ring_state = lambda row: evidence.get(row["id"], {}).get("status")
    good = [row for row in ring["good_ring"] if ring_state(row) != "BLACKLIST_STAGE12"]
    good.extend(row for row in ring["unverified_ring"] if ring_state(row) == "PROMOTE_TO_GOOD")
    unverified = [row for row in ring["unverified_ring"]
                  if ring_state(row) not in {"BLACKLIST_STAGE12", "PROMOTE_TO_GOOD"}]
    bl_ids = set((ring.get("blacklisted_templates") or {}).keys()) | set(BLACKLISTED_STAGE12_TEMPLATES.keys())
    good, unverified = adapt_rings_for_region(region, universe, good, unverified, blacklisted_ids=bl_ids)

    allowed = {
        ds for ds in {f.dataset_id for f in field_map.values()}
        if ds not in excluded_ds
        and not rules.blocked(ds, "", "")
        and not screener.is_dataset_blacklisted(region, ds)[0]
        and (dataset_stopped is None or not dataset_stopped(region, universe, ds))
    }
    eligible_by_ds = defaultdict(list)
    for f in field_map.values():
        if (f.coverage >= 0.75 and f.date_coverage >= 0.60 and f.dataset_id in allowed
                and not screener.is_trap_field(f.field_id) and not rules.blocked(f.dataset_id, f.field_id, "")):
            eligible_by_ds[f.dataset_id].append(f.field_id)
    if not eligible_by_ds:
        return 0, []

    with ledger._lock:
        last_sent = dict(ledger._conn.execute("""
            SELECT primary_field_id, MAX(submitted_at_utc) FROM sim_tasks
            WHERE region=? AND universe=? AND delay=1 AND submitted_at_utc IS NOT NULL GROUP BY primary_field_id
        """, (region, universe)).fetchall())

    def _mult(fid: str) -> float:
        raw = raw_by_id.get(fid, {})
        if raw.get("expectedMergedMultiplier") is not None:
            return float(raw["expectedMergedMultiplier"])
        is_3x = bool(raw.get("officialTheme3x") or raw.get("themes"))
        t_mult = float(theme.get("official_theme_field_multiplier", 3.0) if is_3x else theme.get("base_multiplier", 2.0))
        pyr = float(raw.get("pyramidMultiplier") or 1.0)
        return round(1.0 + max(0.0, t_mult - 1.0) + max(0.0, pyr - 1.0), 3)

    def _ds_priority_key(item: tuple[str, list[str]]) -> tuple:
        ds, fids = item
        best_mult = max((_mult(fid) for fid in fids), default=2.0)
        has_anchor = any(fid in anchor_rank for fid in fids)
        return (
            0 if ds in rec_rank else (1 if has_anchor else 2),
            -best_mult,
            rec_rank.get(ds, 99),
            app_rank.get(ds, 500),
            min((last_sent.get(fid, ""), fid) for fid in fids),
        )

    ordered_ds_iters = []
    for ds, fids in sorted(eligible_by_ds.items(), key=_ds_priority_key):
        base_ranked = list(registry.ranked_fields(region, universe, ds, sorted(fids), last_sent=last_sent))
        rank_pos = {fid: idx for idx, fid in enumerate(base_ranked)}
        sorted_fids = sorted(
            base_ranked,
            key=lambda fid: (
                0 if fid in anchor_rank else 1,
                anchor_rank.get(fid, 999),
                -_mult(fid),
                rank_pos[fid],
            ),
        )
        ordered_ds_iters.append(iter(sorted_fids))

    fields = [field_map[fid] for wave in itertools.zip_longest(*ordered_ds_iters) for fid in wave if fid is not None]
    settings = stage12_settings(region, universe)
    cats = {f.field_id: f.category_id for f in field_map.values()}
    batch_size = int((batch_size_fn or job_os_batch_size)(region, universe))
    wave_size = 128  # 32 x 4-item batches -> ~20m feedback & S34 promotion loop

    selected_items = []
    for expr, dataset, field, template, side in _theme_candidates(fields, raw_by_id, good, unverified, validator, rules, cursors):
        if rules.blocked(dataset, field, template):
            continue
        item = {"expression": expr, "dataset_id": dataset, "primary_field_id": field, "template_id": template}
        report = validator.validate(expr, settings)
        try:
            categories = validated_categories(expr, cats, report=report)
        except ValueError:
            continue
        if blocked_rotation_task(rules, item, validator, settings, field_metadata=field_map, report=report):
            continue
        fingerprint = compute_payload_fingerprint(expr, settings)[0]
        if fingerprint in seen or ledger.has_completed_fingerprint(fingerprint):
            continue
        seen.add(fingerprint)
        selected_items.append({
            **item,
            "categories": list(categories),
            "category_count": len(categories),
            "expected_merged_multiplier": _mult(field),
        })
        if len(selected_items) >= capacity:
            break

    theme_cycles = [
        int(j.job_id.split("-", 2)[1])
        for j in jobs
        if j.job_id.startswith("THEME-") and j.job_id.split("-", 2)[1].isdecimal()
    ]
    cycle = max(theme_cycles, default=0) + 1
    priority = int(theme.get("priority", 1))
    good_ids = {row["id"] for row in good}
    queued_total = 0
    queued_jobs = []

    for start in range(0, len(selected_items), wave_size):
        wave = selected_items[start:start + wave_size]
        identity = json.dumps([theme.get("theme_id", "THEME"), rules.revision, start, wave], sort_keys=True).encode()
        job_id = f"THEME-{cycle}-{region}-{hashlib.sha256(identity).hexdigest()[:18]}"
        prefix = job_id + "-"
        paths = []
        for i in range(0, len(wave), batch_size):
            batch_id = f"{prefix}{i // batch_size:03d}"
            chunk = wave[i:i + batch_size]
            path = root / "normal_inbox" / f"{batch_id}.json"
            _write_json(path, {
                "batch_id": batch_id, "queue_type": "NORMAL", "region": region, "universe": universe,
                "delay": 1, "dataset_id": chunk[0]["dataset_id"], "simulation_mode": "QUICK",
                "settings": settings, "items": chunk,
            })
            paths.append(str(path.resolve()))
        good_count = sum(item["template_id"] in good_ids for item in wave)
        scope_state["pending_enqueue"] = {
            "job_id": job_id, "good": good_count, "unv": len(wave) - good_count,
            "revision": rules.revision, "refresh": False,
        }
        _write_json(rotation_path, state)
        manager.enqueue_job(
            job_id, f"Theme {region}/{universe}", region, universe, "S12", "QUICK",
            prefix, len(wave), priority=priority, spec_paths=paths,
            daily_hard_cap=daily_hard_cap, max_runway_days=max_runway_days,
        )
        queued_jobs.append(job_id)
        queued_total += len(wave)
        _apply_rotation_enqueue(scope_state, scope_state.pop("pending_enqueue"))
        _write_json(rotation_path, state)

    return queued_total, queued_jobs


def load_job_policy() -> dict:
    return json.loads((REPO_ROOT / "goal" / "run_config.json").read_text(encoding="utf-8"))["job_os_policy"]


def refill_queue(manager, root: Path, region_order, ledger, daily_hard_cap=None, *,
                 target_days=None, low_waterline_days=None, max_runway_days=None, registry=None,
                 rotation=None, dataset_stopped=None, today_est: str | None = None,
                 theme_first: bool | None = None, batch_size_fn=None) -> dict:
    policy = load_job_policy()
    rotation = rotation or RotationControl()
    daily_hard_cap = policy["daily_hard_cap"] if daily_hard_cap is None else daily_hard_cap
    target_days = policy["refill_days"] if target_days is None else target_days
    low_waterline_days = policy["low_waterline_days"] if low_waterline_days is None else low_waterline_days
    max_runway_days = policy["max_runway_days"] if max_runway_days is None else max_runway_days
    if not 0 < low_waterline_days <= target_days <= max_runway_days <= MAX_QUEUE_DAYS:
        raise ValueError(f"Require 0 < low waterline <= target <= max runway <= {MAX_QUEUE_DAYS}")
    if tuple(region_order) not in ROLLING_REGION_ORDERS:
        raise ValueError(
            "JobOS rolling region order must be EUR,USA,GBR,IND,ASI or Big-4 EUR,USA,ASI with optional GLB after USA"
        )
    jobs = manager.list_jobs()
    rotation_path = root / "rotation_state.json"
    state = _rotation_state(root)
    if _recover_rotation_enqueue(manager, state):
        _write_json(rotation_path, state)
    refresh_scopes = {scope: item["refresh_remaining"] for scope, item in state.items() if item.get("refresh_remaining", 0)}
    reservations = [job for job in jobs if job.state in {"RUNNING", "PENDING", "FROZEN", "SUSPENDED"} and job.sim_mode != "PC"]
    progress = manager.remaining_by_job()
    remaining = [(job, progress[job.job_id]) for job in reservations]
    total_reserved = sum(left for _, left in remaining)
    runway = sum(left for job, left in remaining if job.state in {"RUNNING", "PENDING"} and job.region in region_order)
    theme_runway = sum(
        left for job, left in remaining
        if job.state in {"RUNNING", "PENDING"} and (job.job_id.startswith("THEME-") or job.universe == "TOPDIV3000")
    )

    day_est = today_est or current_est_platform_date()
    use_themes = policy.get("theme_first_enabled", True) if theme_first is None else theme_first
    active_themes = _active_themes_for_day(policy, tuple(region_order), day_est) if use_themes and not refresh_scopes else []
    ready_themes = [
        t for t in active_themes
        if (root / "metadata" / (
            f"{t['region']}.json" if REGION_UNIVERSES.get(t["region"]) == t["universe"] else f"{t['region']}-{t['universe']}.json"
        )).is_file()
    ]
    theme_low_waterline = float(policy.get("theme_low_waterline_days", min(2.0, low_waterline_days))) * daily_hard_cap
    theme_target_items = int(min(float(policy.get("theme_target_days", target_days)), float(target_days)) * daily_hard_cap)
    need_theme_topup = bool(ready_themes) and theme_runway < theme_low_waterline

    desired_addition = int(target_days * daily_hard_cap) - runway if runway > 0 else int(target_days * daily_hard_cap)
    capacity = min(max(0, desired_addition), int(max_runway_days * daily_hard_cap) - total_reserved)
    suspended_or_frozen_excluded = sum(left for job, left in remaining if job.state in {"SUSPENDED", "FROZEN"})
    status = {
        "remaining_before": runway,
        "theme_remaining_before": theme_runway,
        "requested": max(0, capacity),
        "queued": 0,
        "theme_queued": 0,
        "jobs": [],
        "blocked": None,
        "region_order": list(region_order),
        "big4_only": set(region_order) <= {"USA", "GLB", "EUR", "ASI"},
        "executable_runway_before": runway,
        "suspended_or_frozen_excluded": suspended_or_frozen_excluded,
        "triggered": False,
        "trigger_reason": "ABOVE_WATERLINE",
    }
    below_low_waterline = runway < low_waterline_days * daily_hard_cap
    if refresh_scopes:
        capacity = min(int(max_runway_days * daily_hard_cap) - total_reserved, sum(refresh_scopes.values()))
        status["requested"] = max(0, capacity)
        if capacity <= 0:
            status["trigger_reason"] = "NO_CAPACITY"
            return status
        status["triggered"] = True
        status["trigger_reason"] = "REFRESH_SCOPES"
    else:
        if not need_theme_topup and not below_low_waterline:
            status["trigger_reason"] = "ABOVE_WATERLINE"
            return status
        if capacity <= 0:
            status["trigger_reason"] = "NO_CAPACITY"
            return status
        if not below_low_waterline and need_theme_topup:
            # Only top up the active theme slice when total runway is already at/above low waterline
            capacity = min(capacity, max(0, theme_target_items - theme_runway))
            status["requested"] = max(0, capacity)
            if capacity <= 0:
                status["trigger_reason"] = "NO_CAPACITY"
                return status
            status["triggered"] = True
            status["trigger_reason"] = "THEME_LOW_WATERLINE"
        else:
            status["triggered"] = True
            status["trigger_reason"] = "BELOW_LOW_WATERLINE"
    if registry is None:
        from wq_research_v2.field_rotation_registry import FieldRotationRegistry
        registry = FieldRotationRegistry(root / "field_scoreboard.json")

    validator = ExprValidator()
    screener = FieldScreener()
    ring_path = root / "route1_dual_ring_state.json"
    baseline = json.loads((CONFIG_DIR / ring_path.name).read_text(encoding="utf-8"))
    ring = json.loads(ring_path.read_text(encoding="utf-8")) if ring_path.is_file() else baseline
    if not ring_path.exists():
        ring["unverified_ring"].extend(harvest_legacy_templates(LEGACY_CORE_DIR / "factor" / "templates", ring, validator))
        root.mkdir(parents=True, exist_ok=True)
        _write_json(ring_path, ring)

    scheduled = defaultdict(int)
    latest_cycle = 1
    for job in jobs:
        if (job.job_id.startswith("ROLL-") and job.stage_band == "S12"
                and job.state != "DELETED" and job.region in region_order):
            part = job.job_id.split("-", 2)[1]
            cycle = int(part) if part.isdecimal() else 1
            scheduled[cycle, job.region] += job.planned_items
            latest_cycle = max(latest_cycle, cycle)
    seen = set()
    for job in reservations:
        for path in job.spec_paths:
            spec = manager.read_job_spec(job, path)
            for item in spec["items"]:
                settings = {**spec["settings"], **item.get("settings_override", {}), "simulationMode": job.sim_mode}
                seen.add(compute_payload_fingerprint(item["expression"], settings)[0])

    # Step A: Active high-multiplier Theme priority refill FIRST
    theme_only_mode = not refresh_scopes and runway >= low_waterline_days * daily_hard_cap and need_theme_topup
    if ready_themes and capacity > 0:
        theme_room = min(capacity, max(0, theme_target_items - theme_runway))
        for theme in ready_themes:
            if theme_room <= 0:
                break
            q_cnt, q_jobs = _refill_theme_tranche(
                manager, root, theme, capacity=theme_room, daily_hard_cap=daily_hard_cap,
                max_runway_days=max_runway_days, ledger=ledger, registry=registry, validator=validator,
                screener=screener, ring=ring, rotation=rotation, state=state, rotation_path=rotation_path,
                seen=seen, dataset_stopped=dataset_stopped, jobs=jobs,
                batch_size_fn=batch_size_fn,
            )
            status["jobs"].extend(q_jobs)
            status["queued"] += q_cnt
            status["theme_queued"] += q_cnt
            capacity -= q_cnt
            theme_room -= q_cnt
        if theme_only_mode:
            return status

    coordinates = itertools.product((latest_cycle, latest_cycle + 1, latest_cycle + 2), region_order)
    if refresh_scopes:
        coordinates = ((latest_cycle, region) for region in region_order if f"{region}/{REGION_UNIVERSES[region]}" in refresh_scopes)
    for cycle, region in coordinates:
        if capacity <= 0:
            break
        universe = REGION_UNIVERSES[region]
        batch_size = int((batch_size_fn or job_os_batch_size)(region, universe))
        rules = rotation.for_scope(region, universe)
        scope = f"{region}/{universe}"
        scope_state = state.setdefault(scope, {})
        cursors = scope_state.setdefault("cursors", dict(ring.get("cursors", {})))
        evidence = ring.get("stage12_evidence", {}).get(f"{region}/{universe}", {})
        ring_state = lambda row: evidence.get(row["id"], {}).get("status")
        good = [row for row in ring["good_ring"] if ring_state(row) != "BLACKLIST_STAGE12"]
        good.extend(row for row in ring["unverified_ring"] if ring_state(row) == "PROMOTE_TO_GOOD")
        unverified = [row for row in ring["unverified_ring"]
                      if ring_state(row) not in {"BLACKLIST_STAGE12", "PROMOTE_TO_GOOD"}]
        bl_ids = set((ring.get("blacklisted_templates") or {}).keys()) | set(BLACKLISTED_STAGE12_TEMPLATES.keys())
        good, unverified = adapt_rings_for_region(region, universe, good, unverified, blacklisted_ids=bl_ids)
        region_capacity = min(capacity, daily_hard_cap * policy["stage12_days_by_region"][region] - scheduled[cycle, region])
        if refresh_scopes:
            region_capacity = min(region_capacity, refresh_scopes[scope])
        if region_capacity <= 0:
            if refresh_scopes:
                scope_state["refresh_shortfall"] = scope_state.pop("refresh_remaining", 0)
                _write_json(rotation_path, state)
            continue
        field_map = load_field_metadata(root, region, universe)
        if not field_map:
            if region == "GLB" and any(t["region"] == "GLB" for t in ready_themes):
                continue
            status["blocked"] = f"MISSING_D1_METADATA:{region}/{universe}"
            if refresh_scopes:
                scope_state["refresh_shortfall"] = scope_state.pop("refresh_remaining", 0)
                _write_json(rotation_path, state)
            break
        eligible = defaultdict(list)
        allowed = {f.dataset_id for f in field_map.values()}
        allowed = {dataset for dataset in allowed if not rules.blocked(dataset, "", "")
                   and not screener.is_dataset_blacklisted(region, dataset)[0]
                   and (dataset_stopped is None or not dataset_stopped(region, universe, dataset))}
        for f in field_map.values():
            if f.coverage >= 0.75 and f.date_coverage >= 0.60 and f.dataset_id in allowed and not rules.blocked(f.dataset_id, f.field_id, ""):
                eligible[f.dataset_id].append(f.field_id)
        with ledger._lock:
            last_sent = dict(ledger._conn.execute("""
                SELECT primary_field_id, MAX(submitted_at_utc) FROM sim_tasks
                WHERE region=? AND universe=? AND delay=1 AND submitted_at_utc IS NOT NULL GROUP BY primary_field_id
            """, (region, universe)).fetchall())
        ranked = [iter(registry.ranked_fields(region, universe, dataset, sorted(ids), last_sent=last_sent))
                  for dataset, ids in sorted(eligible.items(), key=lambda item: min((last_sent.get(fid, ""), fid) for fid in item[1]))]
        fields = [field_map[key] for wave in itertools.zip_longest(*ranked) for key in wave if key is not None]
        settings = stage12_settings(region, universe)
        cats = {f.field_id: f.category_id for f in field_map.values()}
        pools = defaultdict(lambda: {"good": [], "unv": []})
        count = 0
        for expr, dataset, field, template, side in _candidates(fields, good, unverified, validator, rules, cursors):
            if rules.blocked(dataset, field, template):
                continue
            limit = rules.good if side == "good" else rules.unverified
            pool = pools[dataset][side]
            if len(pool) >= limit * ((region_capacity + 31) // 32):
                continue
            item = {"expression": expr, "dataset_id": dataset, "primary_field_id": field, "template_id": template}
            report = validator.validate(expr, settings)
            try:
                categories = validated_categories(expr, cats, report=report)
            except ValueError:
                continue
            if blocked_rotation_task(rules, item, validator, settings, field_metadata=field_map, report=report):
                continue
            fingerprint = compute_payload_fingerprint(expr, settings)[0]
            if fingerprint in seen or ledger.has_completed_fingerprint(fingerprint):
                continue
            seen.add(fingerprint)
            pool.append({**item, "categories": list(categories), "category_count": len(categories)})
            count += 1
            if count >= 2 * region_capacity and all(any(pool[side] for pool in pools.values())
                        for side, limit in (("good", rules.good), ("unv", rules.unverified)) if limit):
                break
        waves = _rotation_waves(pools, rules, region_capacity)
        good_ids = {row["id"] for row in good}
        for wave in waves:
            identity = json.dumps([rules.revision, wave], sort_keys=True).encode()
            job_id = f"ROLL-{cycle}-{region}-{hashlib.sha256(identity).hexdigest()[:18]}"
            prefix = job_id + "-"
            paths = []
            for i in range(0, len(wave), batch_size):
                batch_id = f"{prefix}{i // batch_size:03d}"
                path = root / "normal_inbox" / f"{batch_id}.json"
                _write_json(path, {"batch_id": batch_id, "queue_type": "NORMAL", "region": region, "universe": universe,
                                   "delay": 1, "dataset_id": wave[0]["dataset_id"], "simulation_mode": "QUICK",
                                   "settings": settings, "items": wave[i:i + batch_size]})
                paths.append(str(path.resolve()))
            good_count = sum(item["template_id"] in good_ids for item in wave)
            scope_state["pending_enqueue"] = {"job_id": job_id, "good": good_count, "unv": len(wave) - good_count,
                                               "revision": rules.revision, "refresh": scope in refresh_scopes}
            _write_json(rotation_path, state)
            manager.enqueue_job(job_id, f"D1 rolling {region}", region, universe, "S12", "QUICK", prefix, len(wave),
                                spec_paths=paths, daily_hard_cap=daily_hard_cap, max_runway_days=max_runway_days)
            status["jobs"].append(job_id)
            status["queued"] += len(wave)
            capacity -= len(wave)
            _apply_rotation_enqueue(scope_state, scope_state.pop("pending_enqueue"))
            _write_json(rotation_path, state)
        if refresh_scopes:
            scope_state["refresh_shortfall"] = scope_state.pop("refresh_remaining", 0)
            _write_json(rotation_path, state)
    if not status["blocked"] and status["queued"] < status["requested"]:
        status["blocked"] = "ELIGIBLE_CANDIDATES_EXHAUSTED"
    return status


def _rotation_waves(pools, rules, capacity):
    offsets = defaultdict(int)
    while capacity:
        changed = False
        for dataset, pool in pools.items():
            wave = []
            for side, limit in (("good", rules.good), ("unv", rules.unverified)):
                start = offsets[dataset, side]
                part = pool[side][start:start + min(limit, capacity - len(wave))]
                wave.extend(part)
                offsets[dataset, side] += len(part)
            if wave:
                changed = True
                capacity -= len(wave)
                yield wave
            if not capacity:
                return
        if not changed:
            return


def _rotation_state(root: Path) -> dict:
    path = root / "rotation_state.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def _apply_rotation_enqueue(record: dict, pending: dict) -> None:
    cursors = record["cursors"]
    for side in ("good", "unv"):
        key = f"{side}_cursor"
        cursors[key] = cursors.get(key, 0) + pending[side]
    record["applied_revision"] = pending["revision"]
    if pending["refresh"]:
        record["refresh_remaining"] -= pending["good"] + pending["unv"]


def _recover_rotation_enqueue(manager, state: dict) -> bool:
    recovered = False
    for record in state.values():
        pending = record.pop("pending_enqueue", None)
        if not pending:
            continue
        recovered = True
        try:
            manager.get_job(pending["job_id"])
        except KeyError:
            continue
        _apply_rotation_enqueue(record, pending)
    return recovered


def rotation_status(root: Path, scope: str) -> dict:
    return _rotation_state(root).get(scope, {"cursors": {"good_cursor": 0, "unv_cursor": 0}})


def refresh_rotation_pending(manager, root: Path, rotation: RotationControl) -> list[str]:
    state = _rotation_state(root)
    path = root / "rotation_state.json"
    if _recover_rotation_enqueue(manager, state):
        _write_json(path, state)
    deleted = []
    for scope, rules in rotation.scopes.items():
        if not rules.refresh_revision:
            continue
        region, universe = scope.split("/", 1)
        record = state.setdefault(scope, {})
        if "pending_refresh" not in record and record.get("refresh_revision", 0) >= rules.refresh_revision:
            continue
        with manager._connection(write=True) as db:
            intent = record.get("pending_refresh")
            if intent is None:
                pending = db.execute("""
                    SELECT job_id FROM managed_jobs WHERE region=? AND universe=? AND state='PENDING'
                        AND started_at IS NULL AND stage_band='S12' AND name=? AND job_id LIKE 'ROLL-%'
                """, (region, universe, f"D1 rolling {region}")).fetchall()
                intent = {"revision": rules.refresh_revision, "job_ids": [job_id for (job_id,) in pending]}
                record["pending_refresh"] = intent
                _write_json(path, state)
            affected = []
            reason = f"rotation refresh {intent['revision']}"
            for job_id in intent["job_ids"]:
                job = manager._find(db, job_id)
                if job.state == "PENDING" and not job.started_at:
                    manager._change(db, job, "DELETE", "DELETED", reason)
                    affected.append(job)
                elif job.state == "DELETED" and db.execute("""
                    SELECT 1 FROM job_events WHERE job_id=? AND event='DELETE' AND reason=?
                """, (job_id, reason)).fetchone():
                    affected.append(job)
        deleted.extend(job.job_id for job in affected)
        record["refresh_revision"] = intent["revision"]
        record["refresh_remaining"] = sum(job.planned_items for job in affected)
        del record["pending_refresh"]
        _write_json(path, state)
    return deleted


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)
