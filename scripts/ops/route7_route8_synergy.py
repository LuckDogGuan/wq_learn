#!/usr/bin/env python3
"""Read-only bidirectional synergy exporter between Route 7 (RA) and Route 8 (ARC).

- Forward (`route7-to-route8`): Scans Route 7 ledger/audit JSON for strong 0-FAIL unlit D1 seeds
  (excluding `model` and lit pyramids), validates against `region="ALL"`, and exports ARC-ready
  `proven_anchors` entries (+ uncached pending verification list).
- Reverse (`route8-to-route7`): Scans Route 8 SQLite ledgers (`arc_daemon_v*.sqlite3`) for parents
  that passed 0-FAIL in STRICTLY 1 region (missed the >=2 region ARC bar) while hitting an unlit
  pyramid, exporting standalone single-region RA candidates (JSON + MD) split by Margin >= 10 bp.

Strictly read-only on all source databases (`?mode=ro`); zero network, zero submit, zero PATCH.
"""
from __future__ import annotations

import argparse
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SRC_V2 = ROOT / "wq_research_v2" / "src"
for _p in (str(ROOT), str(SRC_V2)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from arc_route8.planning import POOLS
from arc_route8_live.daemon import (
    DEFAULT_EXCLUDE_CATEGORIES,
    DEFAULT_PRIORITY_CATEGORIES,
    MARGIN_LIFT_THRESHOLD,
    _infer_dataset_category_hint,
    _normalize_categories,
    _resolve_primary_category,
    load_lit_pyramids,
)
from arc_route8_live.proven_anchors import (
    ANCHOR_REGIONS,
    LOOKUP_SCHEMA_VERSION,
    PILOT_EXCLUDED_DATASETS,
    REGION_UNIVERSE_TO_ARC_TIER,
    _map_neutralization,
)
from arc_route8_live.snapshot_builder import AUX_PV1_FIELD_META, is_noise_field_id
from wq_research_v2.expr_validator import ExprValidator

DEFAULT_OUTPUT_DIR = ROOT / "data" / "route_synergy_reports"
DEFAULT_R7_DB = ROOT / "data" / "wq_v2_ledger.db"
DEFAULT_R8_LEDGER_DIR = ROOT / "arc_route8" / "runtime"
DEFAULT_R8_RUNTIME_DIR = ROOT / "arc_route8_live" / "runtime"


def _ro_connect(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True, timeout=10)


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)
    return path


def _atomic_write_text(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    tmp.replace(path)
    return path


def _load_field_lookup(
    field_cache_path: Path | None,
    proven_anchors_path: Path | None,
) -> tuple[dict[str, list[dict[str, Any]]], dict[tuple[str, str], dict[str, Any]]]:
    cache: dict[str, list[dict[str, Any]]] = {}
    if field_cache_path and Path(field_cache_path).is_file():
        raw = json.loads(Path(field_cache_path).read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            cache = raw
    by_univ_fid: dict[tuple[str, str], dict[str, Any]] = {}
    for key, entries in cache.items():
        if ":" not in str(key) or not isinstance(entries, list):
            continue
        univ, _ = str(key).split(":", 1)
        univ_u = univ.upper()
        for ent in entries:
            fid = str(ent.get("id") or "")
            covs = ent.get("coverages") or {}
            if not fid or not covs:
                continue
            by_univ_fid[(univ_u, fid)] = {
                "dataset": str(ent.get("dataset") or ""),
                "category": str(ent.get("category") or "").lower(),
                "regions": sorted(str(r).upper() for r in covs.keys()),
                "coverages": {str(k).upper(): round(float(v), 4) for k, v in sorted(covs.items())},
                "type": str(ent.get("type") or "MATRIX").upper(),
            }
    if proven_anchors_path and Path(proven_anchors_path).is_file():
        raw_anc = json.loads(Path(proven_anchors_path).read_text(encoding="utf-8"))
        for anc in (raw_anc.get("anchors") or []):
            au = str((anc.get("settings") or {}).get("universe") or "").upper()
            for fid, meta in (anc.get("fields") or {}).items():
                if au and fid and isinstance(meta, dict) and meta.get("regions"):
                    by_univ_fid.setdefault((au, str(fid)), dict(meta))
    return cache, by_univ_fid


def _resolve_field_meta_offline(
    fid: str,
    arc_univ: str,
    dataset_hint: str,
    field_cache: dict[str, list[dict[str, Any]]],
    by_univ_fid: dict[tuple[str, str], dict[str, Any]],
) -> dict[str, Any] | None:
    if fid in AUX_PV1_FIELD_META:
        return dict(AUX_PV1_FIELD_META[fid])
    meta = by_univ_fid.get((arc_univ, fid))
    if meta is not None:
        return dict(meta)
    return None


def _is_cat_excluded_for_region(
    cat: str,
    region: str,
    *,
    exclude_cats: tuple[str, ...],
    lit_by_region: dict[str, set[str]],
) -> bool:
    c = str(cat or "").strip().lower()
    r = str(region or "").strip().upper()
    if c and (c in exclude_cats or c in lit_by_region.get("ALL", set())):
        return True
    if c and r and c in lit_by_region.get(r, set()):
        return True
    return False


def _is_all_regions_lit(
    cat: str,
    regions: list[str] | tuple[str, ...],
    *,
    exclude_cats: tuple[str, ...],
    lit_by_region: dict[str, set[str]],
) -> bool:
    c = str(cat or "").strip().lower()
    if c and (c in exclude_cats or c in lit_by_region.get("ALL", set())):
        return True
    if c and regions:
        return all(c in lit_by_region.get(str(r).upper(), set()) for r in regions)
    return False


def export_route7_to_route8(
    *,
    route7_db: Path,
    audit_json: Path | None = None,
    field_cache_path: Path | None = None,
    proven_anchors_path: Path | None = None,
    merge_into_path: Path | None = None,
    lit_pyramids_path: Path | None = None,
    exclude_categories: tuple[str, ...] | list[str] | str = DEFAULT_EXCLUDE_CATEGORIES,
    priority_categories: tuple[str, ...] | list[str] | str = DEFAULT_PRIORITY_CATEGORIES,
    min_sharpe: float = 1.58,
    min_fitness: float = 1.0,
    min_margin: float = MARGIN_LIFT_THRESHOLD,
    max_fields: int = 3,
    output_path: Path | None = None,
) -> dict[str, Any]:
    """Read-only export of verified unlit high-Margin Route 7 seeds to Route 8 proven_anchors format."""
    excl_cats = _normalize_categories(exclude_categories)
    prio_cats = _normalize_categories(priority_categories)
    lit_by_region = load_lit_pyramids(lit_pyramids_path)
    field_cache, by_univ_fid = _load_field_lookup(field_cache_path, proven_anchors_path)
    validator = ExprValidator()

    raw_rows: list[dict[str, Any]] = []
    if Path(route7_db).is_file():
        with closing(_ro_connect(Path(route7_db))) as conn:
            has_sim = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='sim_tasks'"
            ).fetchone()
            if has_sim:
                cols = {r[1] for r in conn.execute("PRAGMA table_info(sim_tasks)").fetchall()}
                margin_expr = "margin" if "margin" in cols else "NULL"
                sql = f"""
                    SELECT alpha_id, region, universe, dataset_id, sharpe, fitness, turnover, {margin_expr},
                           settings_json, checks_json, expression
                    FROM sim_tasks
                    WHERE delay = 1
                      AND alpha_id IS NOT NULL
                      AND expression IS NOT NULL
                      AND sharpe >= ?
                      AND fitness >= ?
                    ORDER BY COALESCE({margin_expr}, -1) DESC, sharpe DESC
                """
                for row in conn.execute(sql, (float(min_sharpe), float(min_fitness))).fetchall():
                    try:
                        checks = json.loads(row[9]) if row[9] else []
                        st = json.loads(row[8]) if row[8] else {}
                    except Exception:
                        continue
                    raw_rows.append({
                        "alpha_id": str(row[0]),
                        "region": str(row[1] or "").upper(),
                        "universe": str(row[2] or "").upper(),
                        "dataset_id": str(row[3] or ""),
                        "sharpe": float(row[4] or 0.0),
                        "fitness": float(row[5] or 0.0),
                        "turnover": float(row[6]) if isinstance(row[6], (int, float)) else None,
                        "margin": float(row[7]) if isinstance(row[7], (int, float)) else None,
                        "settings": st if isinstance(st, dict) else {},
                        "checks": checks if isinstance(checks, list) else [],
                        "expression": str(row[10] or ""),
                    })

    if audit_json and Path(audit_json).is_file():
        raw_obj = json.loads(Path(audit_json).read_text(encoding="utf-8"))
        items = list(raw_obj.values()) if isinstance(raw_obj, dict) else list(raw_obj or [])
        for it in items:
            if not isinstance(it, dict) or it.get("delay") != 1 or it.get("fails"):
                continue
            sh = float(it.get("sharpe") or 0.0)
            fit = float(it.get("fitness") or 0.0)
            if sh < min_sharpe or fit < min_fitness:
                continue
            raw_rows.append({
                "alpha_id": str(it.get("id") or ""),
                "region": str(it.get("region") or "").upper(),
                "universe": str(it.get("universe") or "").upper(),
                "dataset_id": str(it.get("dataset_id") or ""),
                "sharpe": sh,
                "fitness": fit,
                "turnover": float(it["turnover"]) if isinstance(it.get("turnover"), (int, float)) else None,
                "margin": float(it["margin"]) if isinstance(it.get("margin"), (int, float)) else None,
                "settings": {
                    "decay": it.get("decay"),
                    "neutralization": it.get("neutralization"),
                    "truncation": it.get("truncation"),
                },
                "checks": it.get("checks") or [],
                "expression": str(it.get("code") or it.get("expression") or ""),
            })

    verified_anchors: list[dict[str, Any]] = []
    pending_verify: list[dict[str, Any]] = []
    seen_fps: set[str] = set()
    skipped_stats = {"model_or_excluded": 0, "lit_pyramid": 0, "failed_checks": 0, "invalid_expr": 0, "low_margin": 0, "dup": 0}

    for row in raw_rows:
        reg = row["region"]
        arc_univ = REGION_UNIVERSE_TO_ARC_TIER.get(row["universe"])
        if reg not in ANCHOR_REGIONS or not arc_univ:
            continue
        if row["dataset_id"] in PILOT_EXCLUDED_DATASETS:
            skipped_stats["model_or_excluded"] += 1
            continue
        checks = row["checks"]
        if not checks or any(isinstance(c, dict) and c.get("result") == "FAIL" for c in checks):
            skipped_stats["failed_checks"] += 1
            continue
        margin = row["margin"]
        if margin is not None and margin < float(min_margin):
            skipped_stats["low_margin"] += 1
            continue
        st_in = row["settings"]
        all_settings = {
            "region": "ALL",
            "universe": arc_univ,
            "delay": 1,
            "decay": int(st_in.get("decay") if st_in.get("decay") is not None else 0),
            "neutralization": _map_neutralization(st_in.get("neutralization")),
            "truncation": float(st_in.get("truncation") if st_in.get("truncation") is not None else 0.08),
            "maxTrade": "OFF",
            "maxPosition": "OFF",
            "simulationMode": "FULL",
            "visualization": False,
        }
        code = re.sub(r"\s+", " ", row["expression"]).strip()
        vrep = validator.validate(code, all_settings)
        if not vrep.valid or not (1 <= len(vrep.fields_used) <= int(max_fields)):
            skipped_stats["invalid_expr"] += 1
            continue
        if any(is_noise_field_id(fid) or fid == "gaussian" for fid in vrep.fields_used):
            skipped_stats["invalid_expr"] += 1
            continue
        fp = vrep.payload_fingerprint
        if fp in seen_fps:
            skipped_stats["dup"] += 1
            continue

        # Offline category & region lookup
        ds_cat_hint = _infer_dataset_category_hint(row["dataset_id"], {}, field_cache, preferred_universe=arc_univ)
        if ds_cat_hint and ds_cat_hint in excl_cats:
            skipped_stats["model_or_excluded"] += 1
            continue
        if ds_cat_hint and _is_cat_excluded_for_region(ds_cat_hint, reg, exclude_cats=excl_cats, lit_by_region=lit_by_region):
            skipped_stats["lit_pyramid"] += 1
            continue

        fields_meta: dict[str, dict[str, Any]] = {}
        common_regions = set(POOLS[arc_univ].keys())
        missing_cache = False
        for fid in vrep.fields_used:
            fmeta = _resolve_field_meta_offline(fid, arc_univ, row["dataset_id"], field_cache, by_univ_fid)
            if fmeta is None:
                missing_cache = True
                break
            fields_meta[fid] = fmeta
            common_regions.intersection_update(fmeta.get("regions") or [])

        if missing_cache:
            seen_fps.add(fp)
            pending_verify.append({
                "source_alpha_id": row["alpha_id"],
                "source_region": reg,
                "source_universe": row["universe"],
                "arc_universe": arc_univ,
                "dataset_hint": row["dataset_id"],
                "category_hint": ds_cat_hint,
                "source_sharpe": round(row["sharpe"], 4),
                "source_fitness": round(row["fitness"], 4),
                "source_margin_bp": round(margin * 10000.0, 2) if margin is not None else None,
                "fields_used": list(vrep.fields_used),
                "expression": code,
                "fingerprint": fp,
            })
            continue

        primary_cat = _resolve_primary_category(fields_meta)
        cats_set = {str(m.get("category") or "").lower() for m in fields_meta.values() if m.get("category")}
        datasets = []
        for m in fields_meta.values():
            ds = str(m.get("dataset") or "")
            if ds and ds not in datasets:
                datasets.append(ds)
        if any(ds in PILOT_EXCLUDED_DATASETS for ds in datasets) or len(cats_set) > 2:
            skipped_stats["model_or_excluded"] += 1
            continue
        if primary_cat in excl_cats:
            skipped_stats["model_or_excluded"] += 1
            continue
        if len(common_regions) < 2 or reg not in common_regions:
            skipped_stats["invalid_expr"] += 1
            continue
        if _is_all_regions_lit(primary_cat, sorted(common_regions), exclude_cats=excl_cats, lit_by_region=lit_by_region):
            skipped_stats["lit_pyramid"] += 1
            continue

        non_pv = [d for d in datasets if d != "pv1"]
        cluster = "+".join(sorted(non_pv or datasets))
        seed = f"ANCHOR:{arc_univ}:{reg}:{cluster}:{fp[:8]}"
        seen_fps.add(fp)
        verified_anchors.append({
            "seed": seed,
            "cluster": cluster,
            "category": primary_cat,
            "type": "REGION_AGNOSTIC",
            "source_alpha_id": row["alpha_id"],
            "source_region": reg,
            "source_universe": row["universe"],
            "source_sharpe": round(row["sharpe"], 4),
            "source_fitness": round(row["fitness"], 4),
            "source_margin_bp": round(margin * 10000.0, 2) if margin is not None else None,
            "expression": code,
            "settings": all_settings,
            "regions": sorted(common_regions),
            "fingerprint": fp,
            "fields": fields_meta,
        })

    # Optional merge with existing proven_anchors while dropping model & fully-lit entries
    merged_anchors = list(verified_anchors)
    if merge_into_path and Path(merge_into_path).is_file():
        old = json.loads(Path(merge_into_path).read_text(encoding="utf-8"))
        for anc in (old.get("anchors") or []):
            fp = str(anc.get("fingerprint") or "")
            if not fp or fp in seen_fps:
                continue
            pcat = _resolve_primary_category(anc.get("fields") or {})
            if _is_all_regions_lit(pcat, anc.get("regions") or [], exclude_cats=excl_cats, lit_by_region=lit_by_region):
                continue
            seen_fps.add(fp)
            merged_anchors.append(anc)

    def _anchor_sort_key(a: dict[str, Any]) -> tuple[Any, ...]:
        cat = str(a.get("category") or _resolve_primary_category(a.get("fields") or {})).lower()
        prio = prio_cats.index(cat) if cat in prio_cats else len(prio_cats)
        mbp = a.get("source_margin_bp")
        mbp_val = float(mbp) if isinstance(mbp, (int, float)) else -1.0
        return (prio, -mbp_val, -float(a.get("source_sharpe") or 0.0), str(a.get("seed") or ""))

    merged_anchors.sort(key=_anchor_sort_key)
    payload = {
        "lookup_schema_version": LOOKUP_SCHEMA_VERSION,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_route7_db": str(route7_db),
        "exclude_categories": list(excl_cats),
        "total_scanned": len(raw_rows),
        "total_verified": len(merged_anchors),
        "newly_exported_count": len(verified_anchors),
        "pending_verify_count": len(pending_verify),
        "skipped_stats": skipped_stats,
        "anchors": merged_anchors,
        "pending_verify_candidates": pending_verify,
    }
    if output_path is not None:
        _atomic_write_json(Path(output_path), payload)
    return payload


def _load_margin_from_sibling_raw(ledger_path: Path, batch_id: int, live_dir: Path | None) -> dict[str, float]:
    if live_dir is None or not Path(live_dir).is_dir():
        return {}
    exp = ledger_path.stem
    reconciled = Path(live_dir) / f"{exp}_batch{batch_id}_reconciled.json"
    raw = Path(live_dir) / f"{exp}_batch{batch_id}_raw.json"
    target = reconciled if reconciled.is_file() else raw
    if not target.is_file():
        return {}
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except Exception:
        return {}
    out: dict[str, float] = {}
    for item in (data.get("collected") or []):
        for ch in (item.get("child_datas") or []):
            cid = str(ch.get("id") or "")
            margin = (ch.get("is") or {}).get("margin")
            if cid and isinstance(margin, (int, float)) and not isinstance(margin, bool):
                out[cid] = float(margin)
    return out


def export_route8_to_route7(
    *,
    route8_ledgers: list[Path],
    live_dir: Path | None = None,
    field_cache_path: Path | None = None,
    proven_anchors_path: Path | None = None,
    lit_pyramids_path: Path | None = None,
    exclude_categories: tuple[str, ...] | list[str] | str = DEFAULT_EXCLUDE_CATEGORIES,
    priority_categories: tuple[str, ...] | list[str] | str = DEFAULT_PRIORITY_CATEGORIES,
    min_sharpe: float = 1.58,
    min_fitness: float = 1.0,
    min_margin: float = MARGIN_LIFT_THRESHOLD,
    output_json: Path | None = None,
    output_md: Path | None = None,
) -> dict[str, Any]:
    """Read-only export of single-region 0-FAIL unlit Route 8 children for standalone Route 7 RA work."""
    excl_cats = _normalize_categories(exclude_categories)
    prio_cats = _normalize_categories(priority_categories)
    lit_by_region = load_lit_pyramids(lit_pyramids_path)
    field_cache, by_univ_fid = _load_field_lookup(field_cache_path, proven_anchors_path)
    validator = ExprValidator()

    ready_ra: list[dict[str, Any]] = []
    margin_opt: list[dict[str, Any]] = []
    seen_child_ids: set[str] = set()
    skipped = {"not_single_region_pass": 0, "model_or_excluded": 0, "lit_pyramid": 0, "dup": 0}
    raw_margin_cache: dict[tuple[Path, int], dict[str, float]] = {}

    for ledger_path in route8_ledgers:
        lp = Path(ledger_path)
        if not lp.is_file():
            continue
        with closing(_ro_connect(lp)) as conn:
            has_parents = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='parents'"
            ).fetchone()
            if not has_parents:
                continue
            rows = conn.execute(
                """
                SELECT batch, seed, parent, verdict, candidate, receipt
                FROM parents
                WHERE parent IS NOT NULL
                  AND verdict NOT IN ('SIMULATION_FAILED', 'REGION_MISMATCH_SKIPPED')
                  AND receipt IS NOT NULL
                ORDER BY batch ASC, position ASC
                """
            ).fetchall()

        for batch_id, seed, parent_id, verdict, cand_raw, receipt_raw in rows:
            try:
                cand = json.loads(cand_raw)
                rec = json.loads(receipt_raw)
            except Exception:
                continue
            children = rec.get("children") or []
            base_pass_children: list[dict[str, Any]] = []
            for ch in children:
                ev = ch.get("evidence") or {}
                reg = str(ev.get("region") or "").upper()
                sh = float(ev.get("sharpe") or 0.0)
                fit = float(ev.get("fitness") or 0.0)
                ladder_ok = ev.get("ladder") == "PASS"
                subpool_ok = ev.get("subpool") == "PASS"
                other_ok = ev.get("other") == "PASS"
                asi_ok = (reg != "ASI") or (ch.get("maxTrade") == "ON")
                if sh >= float(min_sharpe) and fit >= float(min_fitness) and ladder_ok and subpool_ok and other_ok and asi_ok:
                    base_pass_children.append(ch)
            if len(base_pass_children) != 1:
                skipped["not_single_region_pass"] += 1
                continue

            winner = base_pass_children[0]
            ev = winner.get("evidence") or {}
            cid = str(ev.get("id") or "")
            reg = str(ev.get("region") or "").upper()
            univ = str(winner.get("universe") or "")
            if not cid or cid in seen_child_ids:
                skipped["dup"] += 1
                continue

            arc_univ = str((cand.get("settings") or {}).get("universe") or "").upper()
            expr = str(cand.get("expression") or "")
            vrep = validator.validate(expr, dict(cand.get("settings") or {}))
            fmetas: dict[str, dict[str, Any]] = {}
            for fid in (vrep.fields_used if vrep.valid else ()):
                fm = _resolve_field_meta_offline(fid, arc_univ, str(cand.get("cluster") or ""), field_cache, by_univ_fid)
                if fm is not None:
                    fmetas[fid] = fm
            cat = _resolve_primary_category(fmetas)
            if not cat:
                cat = _infer_dataset_category_hint(str(cand.get("cluster") or "").split("+")[0], {}, field_cache, preferred_universe=arc_univ)
            if cat and cat in excl_cats:
                skipped["model_or_excluded"] += 1
                continue
            if cat and _is_cat_excluded_for_region(cat, reg, exclude_cats=excl_cats, lit_by_region=lit_by_region):
                skipped["lit_pyramid"] += 1
                continue

            raw_margin = ev.get("margin")
            margin = float(raw_margin) if isinstance(raw_margin, (int, float)) and not isinstance(raw_margin, bool) else None
            if margin is None:
                cache_key = (lp, int(batch_id))
                if cache_key not in raw_margin_cache:
                    raw_margin_cache[cache_key] = _load_margin_from_sibling_raw(lp, int(batch_id), live_dir)
                margin = raw_margin_cache[cache_key].get(cid)

            sh = float(ev.get("sharpe") or 0.0)
            fit = float(ev.get("fitness") or 0.0)
            is_d2 = sh > 2.0 and fit > 2.0
            entry = {
                "child_alpha_id": cid,
                "parent_alpha_id": str(parent_id),
                "source_ledger": lp.name,
                "batch": int(batch_id),
                "seed": str(seed),
                "cluster": str(cand.get("cluster") or ""),
                "category": cat or "unknown",
                "region": reg,
                "universe": univ,
                "arc_verdict": str(verdict),
                "sharpe": round(sh, 4),
                "fitness": round(fit, 4),
                "margin": round(margin, 6) if margin is not None else None,
                "margin_bp": round(margin * 10000.0, 2) if margin is not None else None,
                "is_double2": is_d2,
                "sc": ev.get("sc"),
                "pc": ev.get("pc"),
                "self_check": ev.get("self_check"),
                "prod_check": ev.get("prod_check"),
                "expression": expr,
                "settings": {
                    **(cand.get("settings") or {}),
                    "region": reg,
                    "universe": univ,
                    "maxTrade": winner.get("maxTrade") or (cand.get("settings") or {}).get("maxTrade", "OFF"),
                },
            }
            seen_child_ids.add(cid)
            if margin is not None and margin >= float(min_margin):
                entry["tier"] = "DOUBLE2_READY_RA" if is_d2 else "HIGH_POTENTIAL_RA"
                ready_ra.append(entry)
            else:
                entry["tier"] = "MARGIN_OPT_CANDIDATE"
                margin_opt.append(entry)

    def _prio(cat: str) -> int:
        c = str(cat or "").lower()
        return prio_cats.index(c) if c in prio_cats else len(prio_cats)

    ready_ra.sort(key=lambda r: (not r["is_double2"], _prio(r["category"]), -(r["margin"] or 0.0), -r["sharpe"]))
    margin_opt.sort(key=lambda r: (_prio(r["category"]), -r["sharpe"], -(r["margin"] or -1.0)))

    payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_ledgers": [str(p) for p in route8_ledgers],
        "exclude_categories": list(excl_cats),
        "min_margin_bp": round(float(min_margin) * 10000.0, 2),
        "ready_ra_count": len(ready_ra),
        "margin_opt_count": len(margin_opt),
        "skipped_stats": skipped,
        "ready_ra_candidates": ready_ra,
        "margin_opt_candidates": margin_opt,
    }
    if output_json is not None:
        _atomic_write_json(Path(output_json), payload)
    if output_md is not None:
        _atomic_write_text(Path(output_md), render_reverse_markdown(payload))
    return payload


def render_reverse_markdown(payload: dict[str, Any]) -> str:
    lines = [
        "# 路线⑧ → 路线⑦ 单区 0-FAIL 未亮塔位独立 RA 候选清单",
        "",
        f"- 生成时间 (UTC): `{payload['generated_at_utc']}`",
        f"- 排除类别: `{', '.join(payload.get('exclude_categories') or [])}`",
        f"- 高潜力门槛: `Margin >= {payload.get('min_margin_bp', 10.0)} bp`（仅保留 strictly 1 区过线未亮塔子本）",
        f"- 达标直推 RA (`ready_ra_candidates`): **{payload['ready_ra_count']}** 条",
        f"- 待提 Margin 优化 (`margin_opt_candidates`): **{payload['margin_opt_count']}** 条",
        "",
        "## 一、达标单区 RA 候选 (`Margin >= 10 bp`)",
        "",
    ]
    ready = payload.get("ready_ra_candidates") or []
    if not ready:
        lines.append("_暂无命中记录_")
    else:
        lines.append("| 层级 | Child ID | Parent | 地区/宇宙 | 类别 | Cluster | Sharpe | Fitness | Margin (bp) | SC/PC |")
        lines.append("|---|---|---|---|---|---|---:|---:|---:|---|")
        for r in ready:
            sc_pc = f"{r.get('sc')}/{r.get('pc')}"
            lines.append(
                f"| `{r['tier']}` | `{r['child_alpha_id']}` | `{r['parent_alpha_id']}` | "
                f"{r['region']}/{r['universe']} | `{r['category']}` | `{r['cluster']}` | "
                f"{r['sharpe']:.2f} | {r['fitness']:.2f} | {r['margin_bp']:.2f} | `{sc_pc}` |"
            )
    lines.extend(["", "## 二、待提 Margin 优化清单 (`Margin < 10 bp` 或缺失)", ""])
    opt = payload.get("margin_opt_candidates") or []
    if not opt:
        lines.append("_暂无记录_")
    else:
        lines.append("| Child ID | Parent | 地区/宇宙 | 类别 | Cluster | Sharpe | Fitness | Margin (bp) |")
        lines.append("|---|---|---|---|---|---:|---:|---:|")
        for r in opt:
            mbp = f"{r['margin_bp']:.2f}" if r.get("margin_bp") is not None else "N/A"
            lines.append(
                f"| `{r['child_alpha_id']}` | `{r['parent_alpha_id']}` | "
                f"{r['region']}/{r['universe']} | `{r['category']}` | `{r['cluster']}` | "
                f"{r['sharpe']:.2f} | {r['fitness']:.2f} | {mbp} |"
            )
    lines.append("")
    return "\n".join(lines)


def _discover_route8_ledgers(explicit: list[Path], ledger_dir: Path, glob_pat: str) -> list[Path]:
    if explicit:
        return [Path(p) for p in explicit]
    if not Path(ledger_dir).is_dir():
        return []
    return sorted(Path(ledger_dir).glob(glob_pat))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest="cmd", required=True)

    def _add_shared(p: argparse.ArgumentParser) -> None:
        p.add_argument("--field-cache", type=Path, default=DEFAULT_R8_RUNTIME_DIR / "daemon_field_cache.json")
        p.add_argument("--proven-anchors", type=Path, default=None)
        p.add_argument("--lit-pyramids", type=Path, default=DEFAULT_R8_RUNTIME_DIR / "lit_pyramids.json")
        p.add_argument("--exclude-categories", default=",".join(DEFAULT_EXCLUDE_CATEGORIES))
        p.add_argument("--priority-categories", default=",".join(DEFAULT_PRIORITY_CATEGORIES))
        p.add_argument("--min-sharpe", type=float, default=1.58)
        p.add_argument("--min-fitness", type=float, default=1.0)
        p.add_argument("--min-margin", type=float, default=MARGIN_LIFT_THRESHOLD)

    fwd = sub.add_parser("route7-to-route8", help="Export strong unlit Route 7 seeds into Route 8 proven_anchors JSON")
    _add_shared(fwd)
    fwd.add_argument("--route7-db", type=Path, default=DEFAULT_R7_DB)
    fwd.add_argument("--audit-json", type=Path, default=None)
    fwd.add_argument("--merge-into", type=Path, default=None)
    fwd.add_argument("--max-fields", type=int, default=3)
    fwd.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_DIR / "r7_to_r8_proven_anchors.json")

    rev = sub.add_parser("route8-to-route7", help="Export single-region 0-FAIL unlit Route 8 children for Route 7 RA")
    _add_shared(rev)
    rev.add_argument("--route8-ledger", type=Path, action="append", default=[])
    rev.add_argument("--route8-ledger-dir", type=Path, default=DEFAULT_R8_LEDGER_DIR)
    rev.add_argument("--route8-glob", default="arc_daemon_v*.sqlite3")
    rev.add_argument("--route8-live-dir", type=Path, default=DEFAULT_R8_RUNTIME_DIR)
    rev.add_argument("--output-json", type=Path, default=DEFAULT_OUTPUT_DIR / "r8_to_r7_single_region_ra.json")
    rev.add_argument("--output-md", type=Path, default=DEFAULT_OUTPUT_DIR / "r8_to_r7_single_region_ra.md")

    both = sub.add_parser("both", help="Run both R7->R8 and R8->R7 read-only synergy exports")
    _add_shared(both)
    both.add_argument("--route7-db", type=Path, default=DEFAULT_R7_DB)
    both.add_argument("--audit-json", type=Path, default=None)
    both.add_argument("--merge-into", type=Path, default=None)
    both.add_argument("--max-fields", type=int, default=3)
    both.add_argument("--route8-ledger", type=Path, action="append", default=[])
    both.add_argument("--route8-ledger-dir", type=Path, default=DEFAULT_R8_LEDGER_DIR)
    both.add_argument("--route8-glob", default="arc_daemon_v*.sqlite3")
    both.add_argument("--route8-live-dir", type=Path, default=DEFAULT_R8_RUNTIME_DIR)
    both.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)

    args = parser.parse_args(argv)
    if args.cmd == "route7-to-route8":
        res = export_route7_to_route8(
            route7_db=args.route7_db,
            audit_json=args.audit_json,
            field_cache_path=args.field_cache,
            proven_anchors_path=args.proven_anchors,
            merge_into_path=args.merge_into,
            lit_pyramids_path=args.lit_pyramids,
            exclude_categories=args.exclude_categories,
            priority_categories=args.priority_categories,
            min_sharpe=args.min_sharpe,
            min_fitness=args.min_fitness,
            min_margin=args.min_margin,
            max_fields=args.max_fields,
            output_path=args.output,
        )
        print(json.dumps({k: res[k] for k in ("total_scanned", "total_verified", "newly_exported_count", "pending_verify_count", "skipped_stats")}, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "route8-to-route7":
        ledgers = _discover_route8_ledgers(args.route8_ledger, args.route8_ledger_dir, args.route8_glob)
        res = export_route8_to_route7(
            route8_ledgers=ledgers,
            live_dir=args.route8_live_dir,
            field_cache_path=args.field_cache,
            proven_anchors_path=args.proven_anchors,
            lit_pyramids_path=args.lit_pyramids,
            exclude_categories=args.exclude_categories,
            priority_categories=args.priority_categories,
            min_sharpe=args.min_sharpe,
            min_fitness=args.min_fitness,
            min_margin=args.min_margin,
            output_json=args.output_json,
            output_md=args.output_md,
        )
        print(json.dumps({k: res[k] for k in ("source_ledgers", "ready_ra_count", "margin_opt_count", "skipped_stats")}, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "both":
        out_dir = Path(args.output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        fwd_res = export_route7_to_route8(
            route7_db=args.route7_db,
            audit_json=args.audit_json,
            field_cache_path=args.field_cache,
            proven_anchors_path=args.proven_anchors,
            merge_into_path=args.merge_into,
            lit_pyramids_path=args.lit_pyramids,
            exclude_categories=args.exclude_categories,
            priority_categories=args.priority_categories,
            min_sharpe=args.min_sharpe,
            min_fitness=args.min_fitness,
            min_margin=args.min_margin,
            max_fields=args.max_fields,
            output_path=out_dir / "r7_to_r8_proven_anchors.json",
        )
        ledgers = _discover_route8_ledgers(args.route8_ledger, args.route8_ledger_dir, args.route8_glob)
        rev_res = export_route8_to_route7(
            route8_ledgers=ledgers,
            live_dir=args.route8_live_dir,
            field_cache_path=args.field_cache,
            proven_anchors_path=args.proven_anchors,
            lit_pyramids_path=args.lit_pyramids,
            exclude_categories=args.exclude_categories,
            priority_categories=args.priority_categories,
            min_sharpe=args.min_sharpe,
            min_fitness=args.min_fitness,
            min_margin=args.min_margin,
            output_json=out_dir / "r8_to_r7_single_region_ra.json",
            output_md=out_dir / "r8_to_r7_single_region_ra.md",
        )
        summary_md = "\n".join([
            "# 路线⑦ ↔ 路线⑧ 双向协同汇总",
            "",
            f"- 生成时间 (UTC): `{datetime.now(timezone.utc).isoformat()}`",
            f"- 正向 (`R7 -> R8`): 扫描 {fwd_res['total_scanned']} 条，可直接注入锚点 **{fwd_res['newly_exported_count']}** 条（合并后 {fwd_res['total_verified']} 条），待验证跨区字段 **{fwd_res['pending_verify_count']}** 条。",
            f"- 反向 (`R8 -> R7`): 扫描 {len(ledgers)} 个账本，单区 0-FAIL 未亮塔位直推 RA (`Margin >= {rev_res['min_margin_bp']} bp`) **{rev_res['ready_ra_count']}** 条，待提 Margin 优化 **{rev_res['margin_opt_count']}** 条。",
            "",
            render_reverse_markdown(rev_res),
        ])
        _atomic_write_text(out_dir / "synergy_summary.md", summary_md)
        print(json.dumps({
            "forward": {k: fwd_res[k] for k in ("total_scanned", "total_verified", "newly_exported_count", "pending_verify_count", "skipped_stats")},
            "reverse": {k: rev_res[k] for k in ("source_ledgers", "ready_ra_count", "margin_opt_count", "skipped_stats")},
            "output_dir": str(out_dir),
        }, ensure_ascii=False, indent=2))
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
