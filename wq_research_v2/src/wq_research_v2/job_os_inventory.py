"""Read-only cross-region view of JobOS backtests and their recorded checks."""
from __future__ import annotations

import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from wq_research_v2.alpha_screen_evidence import EVIDENCE_TTL_MINUTES
from wq_research_v2.alpha_screen_rules import PC_LIMIT, SC_LIMIT, check_rows, evaluate_ra_hard, number
from wq_research_v2.alpha_screen_store import encode, read_database, read_json
from wq_research_v2.expr_validator import ExprValidator
from wq_research_v2.job_os_daily_final import _pyramid
from wq_research_v2.job_os_refinement import SUPPORTED_AXES, target_gap
from wq_research_v2.multiday_queue import load_field_metadata

PRIORITY_REGIONS = ("USA", "EUR", "GLB", "ASI")
INVENTORY_CATEGORIES = ("all", "ready", "pc-review", "improve", "tower", "hold")
_GROUP_ORDER = {"READY": 0, "PC_REVIEW": 1, "IMPROVE": 2, "HOLD": 3}


def _formal_filter(tables: set[str], category: str) -> str:
    if category not in {"ready", "pc-review"}:
        return ""
    sources = []
    if "job_os_daily_final" in tables:
        state = "state='READY'" if category == "ready" else (
            "state IN ('READY','PC_RESCUE','PENDING_PC','PC_UNOBSERVED') OR json_type(evidence_json,'$.sc') IN ('real','integer')"
        )
        sources.append(f"SELECT alpha_id FROM job_os_daily_final WHERE {state}")
    if "screen_ra_final" in tables:
        sources.append("SELECT alpha_id FROM screen_ra_final WHERE state='READY'")
    if category == "pc-review" and "screen_ra_sc" in tables:
        sources.append("SELECT alpha_id FROM screen_ra_sc WHERE state='PASS'")
    return "AND alpha_id IN (" + (" UNION ".join(sources) or "SELECT NULL") + ")"


def _scope_rows(db, region, universe, cutoff, tables, candidate_filter):
    if "sim_tasks" not in tables:
        return []
    formal = """OR EXISTS (SELECT 1 FROM job_os_daily_final f
                           WHERE f.alpha_id=s.alpha_id AND f.state IN ('READY','PC_RESCUE'))""" if (
        "job_os_daily_final" in tables
    ) else ""
    if candidate_filter:
        observation = candidate_filter
        terms = (region, region, universe, universe)
    else:
        observation = f"AND ((sharpe>=1.25 AND completed_at_utc>=?) {formal})"
        terms = (region, region, universe, universe, cutoff)
    return db.execute(f"""
        SELECT * FROM (
            SELECT s.*, row_number() OVER (PARTITION BY alpha_id
                ORDER BY (status='COMPLETED_FULL') DESC, completed_at_utc DESC, task_id) AS preferred
            FROM sim_tasks s
            WHERE delay=1 AND alpha_id IS NOT NULL AND alpha_id != ''
              AND status IN ('COMPLETED_FULL','COMPLETED_QUICK')
              AND (region=? OR ? IS NULL) AND (universe=? OR ? IS NULL)
              {observation}
        ) WHERE preferred=1
    """, terms).fetchall()


def _last(db, tables, table, alpha_id, order, suffix="") -> dict:
    if table not in tables:
        return {}
    row = db.execute(f"SELECT * FROM {table} WHERE alpha_id=? {suffix} ORDER BY {order} LIMIT 1", (alpha_id,)).fetchone()
    return dict(row) if row else {}


def _correlation(value) -> float | None:
    value = number(value)
    return value if value is not None and -1 <= value <= 1 else None


def _scope_metadata(db, tables, root, region, universe) -> dict:
    mapped = {field: (meta.category_id, meta.dataset_id)
              for field, meta in load_field_metadata(root, region, universe).items()}
    if "field_profiles" in tables:
        for field, category, dataset in db.execute("""
            SELECT field_id, min(lower(pyramid_category)), min(dataset_id) FROM field_profiles
            WHERE region=? AND universe=? AND delay=1 AND pyramid_category <> '' AND dataset_id <> ''
            GROUP BY field_id HAVING count(DISTINCT lower(pyramid_category))=1 AND count(DISTINCT dataset_id)=1
        """, (region, universe)):
            if field in mapped and mapped[field] != (category, dataset):
                mapped.pop(field)
            else:
                mapped[field] = (category, dataset)
    return mapped


def _pc_evidence(daily, proof, cached, polled, screened, cutoff) -> dict:
    sources = []
    if "pc" in proof or daily.get("state") in {"PENDING_PC", "PC_UNOBSERVED"}:
        at = proof.get("pc_observed_at_utc")
        eligible_after = proof.get("pc_eligible_after")
        attempts = proof.get("pc_attempts")
        if not at and eligible_after and attempts and _correlation(proof.get("pc")) is not None:
            # The daily final can carry its decision into a later NY day without rereading PC.
            wait = min(15 * 2 ** min(attempts - 1, 4), 180)
            at = (datetime.fromisoformat(eligible_after) - timedelta(seconds=wait)).isoformat()
        sources.append((at or daily["updated_at_utc"], "daily_final", proof.get("pc"), daily.get("state"), eligible_after, None))
    if polled:
        sources.append((polled["updated_at_utc"], "pc_poll_queue", polled.get("pc_max"), polled["status"],
                        polled.get("next_poll_at_utc"), polled.get("last_http_status")))
    if cached:
        sources.append((cached["observed_at_utc"], "screen_reads", read_json(cached["payload_json"], {}).get("max"),
                        cached["state"], cached.get("eligible_after_utc"), cached.get("http_status")))
    if screened.get("state") in {"PASS", "FAIL", "PENDING"}:
        sources.append((screened["observed_at_utc"], "screen_ra_pc", read_json(screened["evidence_json"], {}).get("value"),
                        screened["state"], None, None))
    if not sources:
        return {"status": "UNOBSERVED", "value": None, "observed_at_utc": None, "source": None}
    unresolved = {"PENDING", "UNOBSERVED", "PENDING_PC", "PENDING_PC_COMPUTING", "PC_RATE_LIMITED_429", "PC_ERROR", "PC_UNOBSERVED"}
    ordered = sorted(sources, key=lambda candidate: candidate[0], reverse=True)
    at, source, raw_value, state, after, http_status = ordered[0]
    value = None if state in unresolved else _correlation(raw_value)
    status = "OBSERVED" if value is not None and at >= cutoff else "STALE" if value is not None else "UNOBSERVED"
    if value is None and (after or "PENDING" in state or "RATE_LIMITED" in state):
        status = "PENDING"
    result = {"status": status, "value": value, "observed_at_utc": at, "source": source,
              "source_state": state, "eligible_after_utc": after, "http_status": http_status}
    if value is None:
        previous = next(((when, provider, _correlation(pc)) for when, provider, pc, status, _, _ in ordered[1:]
                         if status not in unresolved and _correlation(pc) is not None), None)
        if previous:
            result["last_numeric"] = {"observed_at_utc": previous[0], "source": previous[1], "value": previous[2]}
    return result


def _inventory_item(row, *, db, tables, root, validator, metadata, pc_cutoff) -> dict | None:
    aid, region, universe = row["alpha_id"], row["region"], row["universe"]
    screen = _last(db, tables, "screen_candidates", aid, "run_id DESC")
    detail_row = _last(db, tables, "screen_reads", aid, "observed_at_utc DESC", "AND endpoint='detail' AND state='OK'")
    detail = read_json(detail_row.get("payload_json"), {})
    if screen.get("disposition") in {"ALREADY_SUBMITTED_OR_ARCHIVED", "OUTSIDE_REGULAR_TYPE", "EXCLUDED_HIDDEN"}:
        return None
    if detail.get("status") in {"ACTIVE", "SUBMITTED", "ARCHIVED"} or detail.get("stage") == "OS" or detail.get("hidden") is True:
        return None
    daily = _last(db, tables, "job_os_daily_final", aid, "ny_day DESC")
    proof = read_json(daily.get("evidence_json"), {})
    state = daily.get("state")
    screened = _last(db, tables, "screen_ra_final", aid, "id DESC")
    sc_screen = _last(db, tables, "screen_ra_sc", aid, "id DESC")
    pc_screen = _last(db, tables, "screen_ra_pc", aid, "id DESC")
    screen_proof = read_json(screened.get("evidence_json"), {})
    finalized_at = daily.get("updated_at_utc") if state == "READY" else None
    proof_for_release = proof
    if not state and screened.get("state") == "READY":
        sync = _last(db, tables, "screen_tag_sync", aid, "id DESC")
        hard = _last(db, tables, "screen_ra_hard", aid, "id DESC")
        run = screened["checked_run_id"]
        if sync.get("state") in {"SYNCED", "UNCHANGED"} and sync.get("checked_run_id") == run and all(
            check.get("state") == "PASS" and check.get("checked_run_id") == run for check in (hard, sc_screen, pc_screen)
        ):
            proof_for_release, state, finalized_at = screen_proof, "READY", sync.get("observed_at_utc")
    if _correlation(proof_for_release.get("sc")) is None or _correlation(proof_for_release.get("pc")) is None:
        finalized_at = None
    checks = check_rows({"checks": proof.get("checks") or screen_proof.get("checks") or
                         check_rows(detail) or read_json(row.get("checks_json"), [])})
    pyramid = next((check for check in checks if check["name"] == "MATCHES_PYRAMID"), {})
    effective = number(proof.get("pyramid_effective"))
    if effective is None:
        effective = _pyramid(checks)

    settings = read_json(row.get("settings_json"), {})
    validation = validator.validate(row["expression"], settings) if row.get("expression") and (effective is None or effective >= 1) else None
    fields = list(validation.fields_used) if validation and validation.valid else []
    if fields and (region, universe) not in metadata:
        metadata[region, universe] = _scope_metadata(db, tables, root, region, universe)
    field_map = metadata.get((region, universe), {})
    mapped = bool(fields) and all(field in field_map for field in fields)
    categories = proof.get("categories") or (sorted({field_map[field][0] for field in fields}) if mapped else [])
    by_dataset = {field_map[field][1] for field in fields} if mapped else set()
    if isinstance(detail.get("classifications"), list):
        effective_detail = detail
    elif isinstance(proof.get("classifications"), list):
        effective_detail = {"classifications": proof["classifications"]}
    elif isinstance(screen_proof.get("classifications"), list):
        effective_detail = {"classifications": screen_proof["classifications"]}
    else:
        effective_detail = detail
    checks_verdict, type_res = evaluate_ra_hard(
        checks,
        region=region,
        detail=effective_detail,
        declared_alpha_type=proof.get("alpha_type") or screen_proof.get("alpha_type"),
    )
    failures = checks_verdict.evidence["failures"]
    missing_checks = checks_verdict.evidence["missing"]
    has_conflict = bool(type_res.conflict_reason)
    known_hard = False if has_conflict else (
        checks_verdict.state == "PASS" or ((bool(finalized_at) or state == "PC_RESCUE") and not missing_checks)
    )
    sc = _correlation(proof.get("sc"))
    if sc is None:
        sc = _correlation(proof_for_release.get("sc"))
    if sc is None:
        sc = _correlation(read_json(sc_screen.get("evidence_json"), {}).get("value"))
    cached = _last(db, tables, "screen_reads", aid, "observed_at_utc DESC", "AND endpoint='pc'")
    polled = _last(db, tables, "pc_poll_queue", aid, "updated_at_utc DESC")
    pc = _pc_evidence(daily, proof, cached, polled, pc_screen, pc_cutoff)
    if pc["source"] is None and finalized_at:
        pc = {"status": "STALE" if finalized_at < pc_cutoff else "OBSERVED",
              "value": _correlation(proof_for_release.get("pc")), "observed_at_utc": finalized_at, "source": "screen_ra_final"}
    full = row["simulation_mode"] == "FULL"
    scope_match = settings.get("delay") == 1 and settings.get("region") == region and settings.get("universe") == universe
    compliant = scope_match and bool(fields) and 1 <= len(categories) <= 2 and (effective is None or effective >= 1)
    pc_eligible = full and compliant and known_hard and sc is not None and sc < SC_LIMIT and effective is not None
    refresh = pc_eligible and pc["status"] != "OBSERVED"
    high_pc = pc["value"] is not None and pc["value"] >= PC_LIMIT
    pc_conflicts = bool(finalized_at and pc["source"] and (high_pc or pc["value"] is None))
    blocker = None
    gap = None
    action = None
    if effective is not None and effective < 1:
        category, blocker = "HOLD", "PYRAMID_BLOCKED"
    elif not scope_match or not fields:
        category, blocker = "HOLD", "EXPRESSION_OR_SCOPE_INVALID"
    elif len(categories) > 2:
        category, blocker = "HOLD", "CATEGORY_LIMIT_EXCEEDED"
    elif not categories:
        category, blocker = "HOLD", "CATEGORY_EVIDENCE_UNOBSERVED"
    elif has_conflict:
        category, blocker = "HOLD", type_res.conflict_reason
    elif (full and finalized_at and effective is not None and not pc_conflicts
          and checks_verdict.state == "PASS"
          and _correlation(proof_for_release.get("sc")) < SC_LIMIT and _correlation(proof_for_release.get("pc")) < PC_LIMIT):
        category = "READY"
    elif refresh or pc_conflicts or (pc_eligible and high_pc) or state in {"PC_RESCUE", "PENDING_PC", "PC_UNOBSERVED"}:
        category, blocker = "PC_REVIEW", "PC_ABOVE_LIMIT" if high_pc else "PC_REFRESH_DUE" if refresh else "PC_REVIEW_REQUIRED"
    elif len(failures) == 1 and failures[0]["name"] in SUPPORTED_AXES:
        category, blocker = "IMPROVE", failures[0]["name"]
        gap = target_gap(failures[0])
        action = next(({"setting": key, "value": value} for key, value in SUPPORTED_AXES[blocker]
                       if settings.get(key) != value), None)
    elif row["simulation_mode"] == "QUICK" and not failures:
        category, blocker, action = "IMPROVE", "QUICK_NEEDS_FULL", {"simulation_mode": "FULL"}
    else:
        category, blocker = "HOLD", proof.get("reason") or checks_verdict.reason

    metrics = {key: number(row.get(key)) for key in ("sharpe", "fitness", "margin", "turnover", "sharpe_2y")}
    return {"alpha_id": aid, "task_id": row.get("task_id"), "batch_id": row.get("batch_id"), "region": region,
            "universe": universe, "dataset_id": row.get("dataset_id"), "dataset_ids": sorted(by_dataset),
            "categories": categories, "fields": sorted(fields), "source": row["source"],
            "simulation_mode": row["simulation_mode"], "completed_at_utc": row.get("completed_at_utc"), **metrics,
            "category": category, "formal_state": state, "formal_observed_at_utc": finalized_at,
            "platform_status": detail.get("status"), "platform_observed_at_utc": detail_row.get("observed_at_utc"),
            "pc": pc, "sc": sc, "pc_refresh_due": refresh or pc_conflicts, "ready_requires_live_confirmation": category == "READY",
            "pc_rescue_eligible_at_final": proof.get("rescue_eligible"),
            "alpha_type": type_res.alpha_type, "alpha_type_source": type_res.source,
            "evidence_conflict": type_res.conflict_reason,
            "hard_state": checks_verdict.state, "missing_checks": missing_checks, "blocker": blocker,
            "gap_fraction": gap, "suggested_axis": action,
            "tower": {"effective": effective, "eligible": compliant and effective is not None and effective >= 1,
                      "targets": [p["name"] for p in (pyramid.get("pyramids") or [])
                      if isinstance(p, dict) and p.get("name")], "account_progress": "NOT_OBSERVED"}}


def read_inventory(db_path: Path, *, category: str = "all", region: str | None = None, universe: str | None = None,
                   limit: int = 20, job_root: Path | None = None, days: int = 30, as_of: datetime | None = None) -> dict:
    """Group existing evidence. Results are last-observed, and never perform platform reads."""
    if category not in INVENTORY_CATEGORIES or days < 1 or limit < 1:
        raise ValueError("inventory requires a valid category and positive days/limit")
    root = job_root or db_path.parent / "job_os"
    now = as_of or datetime.now(timezone.utc)
    cutoff = (now - timedelta(days=days)).isoformat()
    pc_cutoff = (now - timedelta(minutes=EVIDENCE_TTL_MINUTES)).isoformat()
    region = region.upper() if region else None
    universe = universe.upper() if universe else None
    items = []
    backtest_states = {}
    with closing(read_database(db_path)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "sim_tasks" in tables:
            backtest_states = dict(db.execute("""
                SELECT status, count(*) FROM sim_tasks WHERE delay=1
                AND (region=? OR ? IS NULL) AND (universe=? OR ? IS NULL) GROUP BY status
            """, (region, region, universe, universe)))
        candidate_filter = _formal_filter(tables, category)
        raw = {row["alpha_id"]: {**dict(row), "source": "sim_tasks"}
               for row in _scope_rows(db, region, universe, cutoff, tables, candidate_filter)}
        if "screen_candidates" in tables:
            for screen in db.execute("SELECT * FROM screen_candidates WHERE disposition IN ('FULL','QUICK','PENDING_MODE') "
                                     + candidate_filter):
                if screen["alpha_id"] in raw:
                    continue
                payload = read_json(screen["payload_json"], {})
                settings = payload.get("settings") or {}
                r, u = settings.get("region"), settings.get("universe")
                if (settings.get("delay") != 1 or not r or not u or (region and r != region)
                        or (universe and u != universe)):
                    continue
                if not candidate_filter and screen["observed_at_utc"] < cutoff and not (
                    _last(db, tables, "screen_ra_final", screen["alpha_id"], "id DESC").get("state") == "READY"
                ):
                    continue
                raw[screen["alpha_id"]] = {**(payload.get("is") or {}), "alpha_id": screen["alpha_id"],
                    "source": payload.get("source", "screen_candidates"), "simulation_mode": screen["disposition"],
                    "region": r, "universe": u, "settings_json": encode(settings),
                    "expression": payload.get("expression"), "checks_json": encode(check_rows(payload)),
                    "completed_at_utc": payload.get("source_observed_at")}
        metadata = {}
        validator = ExprValidator()
        for row in raw.values():
            item = _inventory_item(row, db=db, tables=tables, root=root, validator=validator, metadata=metadata, pc_cutoff=pc_cutoff)
            if item is not None:
                items.append(item)
    items.sort(key=lambda row: (_GROUP_ORDER[row["category"]], row["region"] not in PRIORITY_REGIONS,
                               not ((row["sharpe"] or 0) > 2 and (row["fitness"] or 0) > 2),
                               row["category"] == "IMPROVE" and row["simulation_mode"] != "FULL",
                               row["margin"] is None, -(row["margin"] or 0), row["alpha_id"]))
    scopes = defaultdict(Counter)
    for row in items:
        scopes[row["region"], row["universe"]][row["category"]] += 1
        if row["tower"]["eligible"]:
            scopes[row["region"], row["universe"]]["tower_eligible_at_observation"] += 1
    selected = [row for row in items if category == "all" or row["category"] == category.upper().replace("-", "_")
                or (category == "pc-review" and row["pc_refresh_due"]) or (category == "tower" and row["tower"]["eligible"])]
    return {"observed_at_utc": now.isoformat(), "candidate_since_utc": cutoff, "priority_regions": list(PRIORITY_REGIONS),
            "category": category, "backtest_states": backtest_states,
            "counts": dict(Counter(row["category"] for row in items)), "matched": len(selected),
            "scopes": [{"region": r, "universe": u, **counts} for (r, u), counts in sorted(scopes.items(),
                        key=lambda entry: (entry[0][0] not in PRIORITY_REGIONS, entry[0]))], "items": selected[:limit]}
