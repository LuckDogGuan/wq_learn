"""Extract and verify 0-FAIL single-region alphas across GLB/USA/ASI/EUR as Tier-0 ARC anchors."""
from __future__ import annotations

import collections
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3
import sys
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from arc_route8.planning import POOLS
from wq_research_v2.expr_validator import ExprValidator

from .client import ArcBrainClient
from .snapshot_builder import find_exact_field_in_region, is_noise_field_id

LOOKUP_SCHEMA_VERSION = 2
PILOT_EXCLUDED_DATASETS = frozenset({"techindi_model", "finnews_nlp_scores"})
ANCHOR_REGIONS = ("GLB", "USA", "ASI", "EUR")
VALID_ALL_NEUTRALIZATIONS = frozenset({
    "NONE",
    "REVERSION_AND_MOMENTUM",
    "STATISTICAL",
    "CROWDING",
    "FAST",
    "SLOW",
    "MARKET",
    "SECTOR",
    "INDUSTRY",
    "SUBINDUSTRY",
    "SLOW_AND_FAST",
})
REGION_UNIVERSE_TO_ARC_TIER = {
    "TOPDIV3000": "SMALL",
    "TOP1000": "SMALL",
    "TOP800": "SMALL",
    "TOP500": "SMALL",
    "MINVOL10M": "MEDIUM",
    "TOP2000": "MEDIUM",
    "TOP1200": "MEDIUM",
    "MINVOL1M": "LARGE",
    "TOP3000": "LARGE",
    "TOP2500": "LARGE",
}


def _map_neutralization(raw: Any) -> str:
    val = str(raw or "STATISTICAL").strip().upper()
    return val if val in VALID_ALL_NEUTRALIZATIONS else "STATISTICAL"


def _build_raw_candidate(
    validator: ExprValidator,
    *,
    alpha_id: str,
    region: str,
    universe: str,
    dataset_hint: str,
    sharpe: float,
    fitness: float,
    settings_dict: dict[str, Any],
    checks: Any,
    expression: str,
    max_fields: int,
    min_sharpe: float,
    min_fitness: float,
    seen_expr_keys: set[tuple[str, tuple[str, ...], str]],
) -> dict[str, Any] | None:
    reg = str(region or "").strip().upper()
    arc_univ = REGION_UNIVERSE_TO_ARC_TIER.get(str(universe or "").strip().upper())
    if reg not in ANCHOR_REGIONS or not arc_univ:
        return None
    if float(sharpe) < float(min_sharpe) or float(fitness) < float(min_fitness):
        return None
    ds_str = str(dataset_hint or "").strip()
    if ds_str in PILOT_EXCLUDED_DATASETS:
        return None
    if not isinstance(checks, list) or not checks:
        return None
    if any(isinstance(c, dict) and c.get("result") == "FAIL" for c in checks):
        return None

    all_settings = {
        "region": "ALL",
        "universe": arc_univ,
        "delay": 1,
        "decay": int(settings_dict.get("decay") if settings_dict.get("decay") is not None else 0),
        "neutralization": _map_neutralization(settings_dict.get("neutralization")),
        "truncation": float(settings_dict.get("truncation") if settings_dict.get("truncation") is not None else 0.08),
        "maxTrade": "OFF",
        "maxPosition": "OFF",
        "simulationMode": "FULL",
        "visualization": False,
    }
    code = re.sub(r"\s+", " ", str(expression or "")).strip()
    rep = validator.validate(code, all_settings)
    if not rep.valid or not (1 <= len(rep.fields_used) <= int(max_fields)):
        return None
    if any(is_noise_field_id(fid) or fid == "gaussian" for fid in rep.fields_used):
        return None

    dedup_key = (arc_univ, tuple(sorted(rep.fields_used)), code)
    if dedup_key in seen_expr_keys:
        return None
    seen_expr_keys.add(dedup_key)

    return {
        "source_alpha_id": str(alpha_id),
        "source_region": reg,
        "source_universe": str(universe or ""),
        "arc_universe": arc_univ,
        "dataset_hint": ds_str,
        "source_sharpe": round(float(sharpe), 4),
        "source_fitness": round(float(fitness), 4),
        "expression": code,
        "settings": all_settings,
        "fields_used": list(rep.fields_used),
        "fingerprint": rep.payload_fingerprint,
    }


def _interleave_by_region(by_region: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    interleaved: list[dict[str, Any]] = []
    max_len = max((len(v) for v in by_region.values()), default=0)
    for i in range(max_len):
        for reg in ANCHOR_REGIONS:
            if i < len(by_region[reg]):
                interleaved.append(by_region[reg][i])
    return interleaved


def extract_raw_anchors_from_db(
    db_path: Path,
    *,
    max_per_region: int = 20,
    max_fields: int = 3,
    min_sharpe: float = 1.58,
    min_fitness: float = 1.0,
    target_regions: tuple[str, ...] = ANCHOR_REGIONS,
) -> list[dict[str, Any]]:
    """Read-only extraction of 0-FAIL D1 REGULAR alphas from Route 7 sim_tasks."""
    resolved = Path(db_path).resolve()
    conn = sqlite3.connect(f"file:{resolved}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            """
            SELECT alpha_id, region, universe, dataset_id, sharpe, fitness, turnover, settings_json, checks_json, expression
            FROM sim_tasks
            WHERE delay = 1
              AND region IN ('GLB', 'USA', 'ASI', 'EUR')
              AND sharpe >= ?
              AND fitness >= ?
              AND alpha_id IS NOT NULL
              AND expression IS NOT NULL
            ORDER BY sharpe DESC
            """,
            (float(min_sharpe), float(min_fitness)),
        ).fetchall()
    finally:
        conn.close()

    validator = ExprValidator()
    allowed = {r.upper() for r in target_regions}
    by_region: dict[str, list[dict[str, Any]]] = {r: [] for r in ANCHOR_REGIONS}
    seen_expr_keys: set[tuple[str, tuple[str, ...], str]] = set()
    raw_cap = max(1, int(max_per_region))

    for alpha_id, region, universe, dataset_id, sharpe, fitness, _tvr, settings_json, checks_json, expr in rows:
        reg = str(region or "").strip().upper()
        if reg not in allowed or reg not in by_region or len(by_region[reg]) >= raw_cap:
            continue
        try:
            checks = json.loads(checks_json) if checks_json else []
            st = json.loads(settings_json) if settings_json else {}
        except Exception:
            continue
        cand = _build_raw_candidate(
            validator,
            alpha_id=str(alpha_id),
            region=reg,
            universe=str(universe or ""),
            dataset_hint=str(dataset_id or ""),
            sharpe=float(sharpe or 0.0),
            fitness=float(fitness or 0.0),
            settings_dict=st if isinstance(st, dict) else {},
            checks=checks,
            expression=str(expr or ""),
            max_fields=max_fields,
            min_sharpe=min_sharpe,
            min_fitness=min_fitness,
            seen_expr_keys=seen_expr_keys,
        )
        if cand is not None:
            by_region[reg].append(cand)

    return _interleave_by_region(by_region)


def extract_raw_anchors_from_audit_json(
    audit_json_path: Path | None,
    *,
    max_per_region: int = 120,
    max_fields: int = 3,
    min_sharpe: float = 1.58,
    min_fitness: float = 1.0,
    target_regions: tuple[str, ...] = ANCHOR_REGIONS,
) -> list[dict[str, Any]]:
    """Extract 0-FAIL D1 REGULAR candidates from an IS audit snapshot JSON (dict keyed by alpha_id)."""
    if audit_json_path is None or not Path(audit_json_path).is_file():
        return []
    raw_obj = json.loads(Path(audit_json_path).read_text(encoding="utf-8"))
    entries = list(raw_obj.values()) if isinstance(raw_obj, dict) else list(raw_obj or [])
    entries.sort(
        key=lambda it: (
            1 if "ohlcv_img" in str((it or {}).get("code") or (it or {}).get("expression") or "") else 0,
            -float((it or {}).get("sharpe") or 0.0),
        )
    )

    validator = ExprValidator()
    allowed = {r.upper() for r in target_regions}
    by_region: dict[str, list[dict[str, Any]]] = {r: [] for r in ANCHOR_REGIONS}
    seen_expr_keys: set[tuple[str, tuple[str, ...], str]] = set()
    raw_cap = max(1, int(max_per_region))

    for it in entries:
        if not isinstance(it, dict) or it.get("delay") != 1:
            continue
        if it.get("fails"):
            continue
        reg = str(it.get("region") or "").strip().upper()
        if reg not in allowed or reg not in by_region or len(by_region[reg]) >= raw_cap:
            continue
        cand = _build_raw_candidate(
            validator,
            alpha_id=str(it.get("id") or ""),
            region=reg,
            universe=str(it.get("universe") or ""),
            dataset_hint=str(it.get("dataset_id") or ""),
            sharpe=float(it.get("sharpe") or 0.0),
            fitness=float(it.get("fitness") or 0.0),
            settings_dict={
                "decay": it.get("decay"),
                "neutralization": it.get("neutralization"),
                "truncation": it.get("truncation"),
            },
            checks=it.get("checks") or [],
            expression=str(it.get("code") or it.get("expression") or ""),
            max_fields=max_fields,
            min_sharpe=min_sharpe,
            min_fitness=min_fitness,
            seen_expr_keys=seen_expr_keys,
        )
        if cand is not None:
            by_region[reg].append(cand)

    return _interleave_by_region(by_region)


def _lookup_field_across_pool(
    client: ArcBrainClient,
    field_id: str,
    arc_universe: str,
    lookup_cache: dict[tuple[str, str], dict[str, Any] | None],
    *,
    dataset_hint: str = "",
    sleep_fn: Any = time.sleep,
) -> dict[str, Any] | None:
    """Verify EVERY region in `POOLS[arc_universe]` where `field_id` exists.

    CRITICAL INVARIANT: BRAIN `region="ALL"` generates a child for every region where the
    field exists (even if coverage < 0.50). Therefore we NEVER drop a region due to low
    coverage; instead we record all present regions and reject the *entire* field if any
    present region is non-MATRIX/VECTOR or critically sparse (< 0.10). API errors raise
    and are never cached as "region absent".
    """
    cache_key = (arc_universe, field_id)
    if cache_key in lookup_cache:
        return lookup_cache[cache_key]

    pool = POOLS[arc_universe]
    coverages: dict[str, float] = {}
    dataset_name = ""
    category_name = ""
    field_type = ""
    invalid_type = False
    hint = str(dataset_hint or "").strip()

    for region, reg_universe in pool.items():
        item = find_exact_field_in_region(
            client,
            field_id,
            region,
            reg_universe,
            dataset_hint=dataset_name or hint,
            sleep_fn=sleep_fn,
        )
        if item is None:
            continue
        cov = float(item.get("coverage") or 0.0)
        ftype = str(item.get("type") or "").upper()
        cat = str((item.get("category") or {}).get("id") or "").strip()
        ds = str((item.get("dataset") or {}).get("id") or "").strip()
        coverages[region] = round(cov, 4)
        if ftype not in ("MATRIX", "VECTOR"):
            invalid_type = True
        if ds:
            dataset_name = dataset_name or ds
        if cat:
            category_name = category_name or cat
        if ftype:
            field_type = field_type or ftype

    if (
        invalid_type
        or not coverages
        or not dataset_name
        or not category_name
        or min(coverages.values()) < 0.10
        or max(coverages.values()) < 0.50
    ):
        lookup_cache[cache_key] = None
        return None

    meta = {
        "dataset": dataset_name,
        "category": category_name,
        "regions": sorted(coverages),
        "coverages": {k: coverages[k] for k in sorted(coverages)},
        "type": field_type,
    }
    lookup_cache[cache_key] = meta
    return meta


def _seed_lookup_cache(existing_path: Path | None) -> dict[tuple[str, str], dict[str, Any] | None]:
    cache: dict[tuple[str, str], dict[str, Any] | None] = {}
    if existing_path is None or not Path(existing_path).is_file():
        return cache
    try:
        data = json.loads(Path(existing_path).read_text(encoding="utf-8"))
    except Exception:
        return cache
    if not isinstance(data, dict) or int(data.get("lookup_schema_version") or 1) < LOOKUP_SCHEMA_VERSION:
        return cache
    for anc in (data.get("anchors") or []):
        arc_univ = str((anc.get("settings") or {}).get("universe") or "").upper()
        if not arc_univ:
            continue
        for fid, fmeta in (anc.get("fields") or {}).items():
            if isinstance(fmeta, dict) and fmeta.get("regions"):
                cache[(arc_univ, str(fid))] = dict(fmeta)
    return cache


def verify_and_build_proven_anchors(
    client: ArcBrainClient,
    db_path: Path,
    *,
    output_path: Path,
    audit_json_path: Path | None = None,
    max_per_region: int = 18,
    min_per_region: int = 5,
    max_fields: int = 3,
    glb_basis: str = "active_theme",
    sleep_fn: Any = time.sleep,
) -> dict[str, Any]:
    """Verify multi-region field intersections for 0-FAIL anchors and write proven_anchors.json."""
    scan_cap = max(120, int(max_per_region) * 6)
    db_raw = extract_raw_anchors_from_db(
        db_path,
        max_per_region=scan_cap,
        max_fields=max_fields,
    )
    audit_raw = extract_raw_anchors_from_audit_json(
        audit_json_path,
        max_per_region=scan_cap,
        max_fields=max_fields,
    )
    # Prioritize non-GLB-only image fields first in GLB audit candidates while keeping exact dedup
    audit_raw.sort(
        key=lambda c: (
            1 if any("ohlcv_img" in fid for fid in c["fields_used"]) else 0,
            -float(c["source_sharpe"]),
        )
    )
    raw_candidates: list[dict[str, Any]] = []
    seen_fp: set[str] = set()
    for src_list in (db_raw, audit_raw):
        for cand in src_list:
            fp = str(cand["fingerprint"])
            if fp in seen_fp:
                continue
            seen_fp.add(fp)
            raw_candidates.append(cand)

    lookup_cache = _seed_lookup_cache(output_path)
    verified_by_region: dict[str, int] = {r: 0 for r in ANCHOR_REGIONS}
    verified_by_universe: dict[str, int] = {}
    anchors: list[dict[str, Any]] = []
    accepted_fps: set[str] = set()

    def _verify_batch(cands: list[dict[str, Any]], region_caps: dict[str, int]) -> None:
        for cand in cands:
            src_reg = cand["source_region"]
            if verified_by_region.get(src_reg, 0) >= int(region_caps.get(src_reg, 0)):
                continue
            fp = str(cand["fingerprint"])
            if fp in accepted_fps:
                continue
            arc_univ = cand["arc_universe"]
            fields_meta: dict[str, dict[str, Any]] = {}
            common_regions = set(POOLS[arc_univ].keys())
            categories: set[str] = set()
            datasets: list[str] = []
            ok = True

            for fid in cand["fields_used"]:
                try:
                    meta = _lookup_field_across_pool(
                        client,
                        fid,
                        arc_univ,
                        lookup_cache,
                        dataset_hint=str(cand.get("dataset_hint") or "") if len(cand["fields_used"]) == 1 else "",
                        sleep_fn=sleep_fn,
                    )
                except RuntimeError:
                    ok = False
                    break
                if meta is None or meta["dataset"] in PILOT_EXCLUDED_DATASETS:
                    ok = False
                    break
                fields_meta[fid] = meta
                common_regions.intersection_update(meta["regions"])
                categories.add(meta["category"])
                if meta["dataset"] not in datasets:
                    datasets.append(meta["dataset"])

            if not ok or len(categories) > 2 or len(common_regions) < 2 or src_reg not in common_regions:
                continue
            if len(fields_meta) == 1 and datasets == ["pv1"]:
                continue
            if "GLB" in common_regions and glb_basis not in ("active_theme", "user_request"):
                continue

            non_pv = [d for d in datasets if d != "pv1"]
            cluster = "+".join(sorted(non_pv or datasets))
            seed = f"ANCHOR:{arc_univ}:{src_reg}:{cluster}:{fp[:8]}"
            accepted_fps.add(fp)
            anchors.append({
                "seed": seed,
                "cluster": cluster,
                "type": "REGION_AGNOSTIC",
                "source_alpha_id": cand["source_alpha_id"],
                "source_region": src_reg,
                "source_universe": cand["source_universe"],
                "source_sharpe": cand["source_sharpe"],
                "source_fitness": cand["source_fitness"],
                "expression": cand["expression"],
                "settings": dict(cand["settings"]),
                "regions": sorted(common_regions),
                "fingerprint": fp,
                "fields": fields_meta,
            })
            verified_by_region[src_reg] = verified_by_region.get(src_reg, 0) + 1
            verified_by_universe[arc_univ] = verified_by_universe.get(arc_univ, 0) + 1

    _verify_batch(raw_candidates, {r: int(max_per_region) for r in ANCHOR_REGIONS})

    # Pass 2: supplement any region still below min_per_region using 0-FAIL relaxed Sharpe/Fitness thresholds
    under_regions = tuple(r for r in ANCHOR_REGIONS if verified_by_region.get(r, 0) < int(min_per_region))
    total_scanned = len(raw_candidates)
    if under_regions:
        sup_db = extract_raw_anchors_from_db(
            db_path,
            max_per_region=scan_cap,
            max_fields=max_fields,
            min_sharpe=1.25,
            min_fitness=0.55,
            target_regions=under_regions,
        )
        sup_audit = extract_raw_anchors_from_audit_json(
            audit_json_path,
            max_per_region=scan_cap,
            max_fields=max_fields,
            min_sharpe=1.25,
            min_fitness=0.55,
            target_regions=under_regions,
        )
        sup_cands: list[dict[str, Any]] = []
        for cand in sup_db + sup_audit:
            fp = str(cand["fingerprint"])
            if fp not in seen_fp:
                seen_fp.add(fp)
                sup_cands.append(cand)
        total_scanned += len(sup_cands)
        sup_caps = {r: min(int(max_per_region), max(int(min_per_region), 8)) for r in under_regions}
        _verify_batch(sup_cands, sup_caps)

    # Re-interleave verified anchors across regions for balanced batch selection
    reg_buckets: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for anc in anchors:
        reg_buckets[anc["source_region"]].append(anc)
    balanced: list[dict[str, Any]] = []
    max_b = max((len(v) for v in reg_buckets.values()), default=0)
    for i in range(max_b):
        for reg in ANCHOR_REGIONS:
            if i < len(reg_buckets[reg]):
                balanced.append(reg_buckets[reg][i])

    output_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = output_path.with_name(output_path.name + ".tmp")
    payload = {
        "lookup_schema_version": LOOKUP_SCHEMA_VERSION,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_db": str(Path(db_path)),
        "audit_json": str(Path(audit_json_path)) if audit_json_path else None,
        "total_raw_scanned": total_scanned,
        "total_verified": len(balanced),
        "counts_by_region": verified_by_region,
        "counts_by_universe": verified_by_universe,
        "anchors": balanced,
    }
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(output_path)

    return {
        "output_path": str(output_path),
        "total_raw_scanned": total_scanned,
        "total_verified": len(balanced),
        "counts_by_region": verified_by_region,
        "counts_by_universe": verified_by_universe,
        "anchors_preview": [
            {
                "seed": a["seed"],
                "source_alpha_id": a["source_alpha_id"],
                "source_sharpe": a["source_sharpe"],
                "regions": a["regions"],
                "expression": a["expression"][:100],
            }
            for a in balanced[:12]
        ],
    }


def load_proven_anchors(path: Path | None) -> list[dict[str, Any]]:
    if path is None or not Path(path).is_file():
        return []
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return list(data.get("anchors") or [])
