"""Isolated 24x7 Route 8 continuous backtesting daemon with Route 7 mutual exclusion."""
from __future__ import annotations

from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from typing import Any
from zoneinfo import ZoneInfo

import requests

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from arc_route8 import ledger as arc_ledger_mod
from arc_route8.ledger import initialize, open_ledger, report
from arc_route8.planning import POOLS, candidates as validate_candidates, select_batch
from wq_research_v2.expr_validator import ExprValidator

BASE_SHARPE = 1.58
BASE_FITNESS = 1.0

from .client import ArcBrainClient
from .pilot import LIVE_RUNTIME, run_pilot
from .proven_anchors import load_proven_anchors
from .snapshot_builder import (
    DEFAULT_DATASETS,
    DEFAULT_SETTINGS,
    DEFAULT_TEMPLATES,
    EXCLUDED_DATASETS,
    _verify_exact_regions,
    fetch_dataset_verified_fields,
    query_daily_activity,
)
from .wds_arc_priors import load_wds_arc_priors

NY_TZ = ZoneInfo("America/New_York")
CONTROL_FILENAME = "daemon_control.json"
HEARTBEAT_FILENAME = "daemon_heartbeat.json"
CURSOR_FILENAME = "daemon_cursor.json"
CACHE_FILENAME = "daemon_field_cache.json"
SNAPSHOT_FILENAME = "daemon_snapshot.json"
ROUTE7_SYSTEMD_UNITS = (
    "worldquant-route1-eur.service",
    "worldquant-alpha-screen.service",
    "worldquant-q4-ready-review.timer",
    "worldquant-q4-ready-review.service",
)
ALLOWED_REFINEMENT_NEUTS = ("STATISTICAL", "REVERSION_AND_MOMENTUM", "FAST", "SUBINDUSTRY")
DECAY_LADDER = (10, 17, 22)


def _atomic_write_json(path: Path, payload: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)
    return path


def read_control(runtime_dir: Path | None = None) -> dict[str, Any]:
    rt = runtime_dir or LIVE_RUNTIME
    path = rt / CONTROL_FILENAME
    if not path.is_file():
        data = {"paused": False, "updated_at_utc": datetime.now(timezone.utc).isoformat()}
        _atomic_write_json(path, data)
        return data
    return dict(json.loads(path.read_text(encoding="utf-8")))


def write_control(*, paused: bool, reason: str = "", runtime_dir: Path | None = None) -> dict[str, Any]:
    rt = runtime_dir or LIVE_RUNTIME
    data = {
        "paused": bool(paused),
        "reason": str(reason),
        "updated_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    _atomic_write_json(rt / CONTROL_FILENAME, data)
    return data


def read_heartbeat(runtime_dir: Path | None = None) -> dict[str, Any]:
    rt = runtime_dir or LIVE_RUNTIME
    path = rt / HEARTBEAT_FILENAME
    if not path.is_file():
        return {}
    return dict(json.loads(path.read_text(encoding="utf-8")))


def write_heartbeat(payload: dict[str, Any], runtime_dir: Path | None = None) -> Path:
    rt = runtime_dir or LIVE_RUNTIME
    record = {"updated_at_utc": datetime.now(timezone.utc).isoformat(), **payload}
    return _atomic_write_json(rt / HEARTBEAT_FILENAME, record)


def check_route7_inactive(
    units: tuple[str, ...] = ROUTE7_SYSTEMD_UNITS,
    *,
    check_systemd: bool = True,
) -> tuple[bool, list[str]]:
    """Verify every Route 7 systemd unit is inactive before launching an ARC batch."""
    if not check_systemd:
        return True, []
    if shutil.which("systemctl") is None:
        return False, ["systemctl_unavailable"]
    try:
        proc = subprocess.run(
            ["systemctl", "is-active", *units],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except Exception:
        return False, ["systemctl_error"]

    lines = [ln.strip().lower() for ln in (proc.stdout or "").splitlines() if ln.strip()]
    if len(lines) < len(units):
        lines.extend(["unknown"] * (len(units) - len(lines)))
    active = [unit for unit, state in zip(units, lines) if state not in ("inactive", "dead", "unknown")]
    return len(active) == 0, active


def _load_turnover_map(experiment: str, live_dir: Path) -> dict[str, float]:
    out: dict[str, float] = {}
    for raw_path in sorted(live_dir.glob(f"{experiment}_batch*_raw.json")):
        try:
            data = json.loads(raw_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        for item in (data.get("collected") or []):
            for ch in (item.get("child_datas") or []):
                cid = str(ch.get("id") or "")
                tvr = (ch.get("is") or {}).get("turnover")
                if cid and isinstance(tvr, (int, float)):
                    out[cid] = float(tvr)
    return out


def _lookup_fid_meta(
    fid: str,
    expr: str,
    priors_fields: dict[str, Any],
    field_cache: dict[str, Any],
    *,
    preferred_universe: str | None = None,
    anchor_fields_by_univ_fid: dict[tuple[str, str], dict[str, Any]] | None = None,
    strict_universe: bool = True,
) -> dict[str, Any] | None:
    """Look up verified field metadata strictly within `preferred_universe` to prevent region drift."""
    pref_u = str(preferred_universe or "").upper()
    if strict_universe and not pref_u:
        return None
    if anchor_fields_by_univ_fid and pref_u and (pref_u, fid) in anchor_fields_by_univ_fid:
        return dict(anchor_fields_by_univ_fid[(pref_u, fid)])
    ordered_items = list(field_cache.items())
    if pref_u:
        prefix = f"{pref_u}:"
        if strict_universe:
            ordered_items = [kv for kv in ordered_items if str(kv[0]).startswith(prefix)]
        else:
            ordered_items.sort(key=lambda kv: (0 if str(kv[0]).startswith(prefix) else 1, str(kv[0])))
    for _, entries in ordered_items:
        for ent in entries:
            if str(ent.get("id") or "") == fid:
                return {
                    "dataset": ent["dataset"],
                    "category": ent["category"],
                    "regions": sorted(ent["coverages"]),
                    "coverages": {k: round(v, 4) for k, v in sorted(ent["coverages"].items())},
                    "type": ent["type"],
                }
    if not strict_universe:
        if anchor_fields_by_univ_fid:
            for (_, afid), meta in anchor_fields_by_univ_fid.items():
                if afid == fid:
                    return dict(meta)
        if fid in priors_fields:
            meta = priors_fields[fid]
            return {
                "dataset": meta.get("dataset", ""),
                "category": "model",
                "regions": list(meta.get("wds_regions") or []),
                "type": "VECTOR" if f"vec_avg({fid})" in expr else "MATRIX",
            }
    return None


def propose_refinements(
    db: Any,
    experiment: str,
    *,
    live_dir: Path,
    field_cache: dict[str, list[dict[str, Any]]],
    field_priors: dict[str, Any] | None = None,
    anchor_fields_by_univ_fid: dict[tuple[str, str], dict[str, Any]] | None = None,
    extra_tested_fps: set[str] | None = None,
    max_refinements: int = 4,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]], set[str]]:
    """Propose up to one validated single-axis refinement per promising seed (round < 6, 1-3 fields)."""
    rep = report(db)
    sealed = set(rep.get("sealed_seeds") or [])
    turnover_map = _load_turnover_map(experiment, live_dir)
    rows = db.execute(
        "SELECT batch, seed, fingerprint, candidate, verdict, receipt FROM parents ORDER BY batch ASC, position ASC"
    ).fetchall()

    tested_fps = {str(r[2]) for r in rows}
    if extra_tested_fps:
        tested_fps |= set(extra_tested_fps)
    seed_rows: dict[str, list[dict[str, Any]]] = {}
    for r_batch, r_seed, r_fp, r_cand, r_verdict, r_receipt in rows:
        verdict = str(r_verdict or "")
        if verdict == "SIMULATION_FAILED" or not r_receipt:
            continue
        seed_rows.setdefault(str(r_seed), []).append({
            "batch": int(r_batch),
            "seed": str(r_seed),
            "fingerprint": str(r_fp),
            "candidate": json.loads(r_cand),
            "verdict": verdict,
            "receipt": json.loads(r_receipt),
        })

    validator = ExprValidator()
    refinements: list[dict[str, Any]] = []
    ref_fields: dict[str, dict[str, Any]] = {}
    ref_fid_universes: dict[str, str] = {}
    seen_clusters: set[str] = set()

    scored_seeds: list[tuple[float, str, list[dict[str, Any]]]] = []
    for seed, entries in seed_rows.items():
        if seed in sealed or len(entries) >= 6:
            continue
        if any(e["verdict"] == "ARC_DELIVERABLE" for e in entries):
            continue
        best_abs_sh = 0.0
        for e in entries:
            for ch in (e["receipt"].get("children") or []):
                ev = ch.get("evidence") or {}
                best_abs_sh = max(best_abs_sh, abs(float(ev.get("sharpe") or 0.0)))
        scored_seeds.append((best_abs_sh, seed, entries))

    scored_seeds.sort(key=lambda item: (-item[0], item[1]))

    for _, seed, entries in scored_seeds:
        if len(refinements) >= int(max_refinements):
            break
        # Pick the seed's highest-abs-Sharpe attempt as parent for the next single-axis tweak
        best_entry = max(
            entries,
            key=lambda e: max(
                (abs(float((ch.get("evidence") or {}).get("sharpe") or 0.0)) for ch in (e["receipt"].get("children") or [])),
                default=0.0,
            ),
        )
        cand = best_entry["candidate"]
        cluster = str(cand.get("cluster") or seed)
        if cluster in seen_clusters:
            continue
        children = best_entry["receipt"].get("children") or []
        sharpes = [float((ch.get("evidence") or {}).get("sharpe") or 0.0) for ch in children]
        max_abs_sh = max((abs(s) for s in sharpes), default=0.0)
        ge_08_cnt = sum(1 for s in sharpes if s >= 0.8)
        neg_08_cnt = sum(1 for s in sharpes if s <= -0.8)
        if max_abs_sh < 0.90 and ge_08_cnt < 2 and neg_08_cnt < 2:
            continue

        best_child = max(
            children,
            key=lambda ch: abs(float((ch.get("evidence") or {}).get("sharpe") or 0.0)),
            default=None,
        )
        best_cid = str(((best_child or {}).get("evidence") or {}).get("id") or "")
        best_tvr = turnover_map.get(best_cid)

        base_expr = str(cand["expression"]).strip()
        base_settings = dict(cand["settings"])
        vrep_base = validator.validate(base_expr, base_settings)
        used_fids = list(vrep_base.fields_used) if vrep_base.valid else []
        if not used_fids:
            continue

        pref_univ = str(base_settings.get("universe") or "").upper()
        if any(fid in ref_fid_universes and ref_fid_universes[fid] != pref_univ for fid in used_fids):
            continue
        cand_fields_meta: dict[str, dict[str, Any]] = {}
        ok_fields = True
        for fid in used_fids:
            fmeta = _lookup_fid_meta(
                fid,
                base_expr,
                field_priors or {},
                field_cache,
                preferred_universe=pref_univ,
                anchor_fields_by_univ_fid=anchor_fields_by_univ_fid,
                strict_universe=True,
            )
            if fmeta is None:
                ok_fields = False
                break
            regs = list(cand.get("regions") or fmeta.get("regions") or []) if len(used_fids) == 1 else list(fmeta.get("regions") or [])
            if len(regs) < 2:
                ok_fields = False
                break
            cand_fields_meta[fid] = {**fmeta, "regions": sorted(regs)}
        if not ok_fields:
            continue

        variants: list[tuple[str, dict[str, Any]]] = []
        cur_decay = int(base_settings.get("decay", 10))
        if best_tvr is not None and best_tvr > 0.20 and cur_decay < 22:
            nxt_decay = next((d for d in DECAY_LADDER if d > cur_decay), None)
            if nxt_decay is not None:
                variants.append((base_expr, {**base_settings, "decay": nxt_decay}))
        if best_tvr is not None and best_tvr < 0.06 and cur_decay > 5:
            variants.append((base_expr, {**base_settings, "decay": 5}))

        cur_neut = str(base_settings.get("neutralization") or "STATISTICAL").upper()
        for alt_neut in ALLOWED_REFINEMENT_NEUTS:
            if alt_neut != cur_neut:
                variants.append((base_expr, {**base_settings, "neutralization": alt_neut}))

        if (neg_08_cnt >= 2 or min(sharpes, default=0.0) <= -0.90) and not base_expr.startswith("reverse("):
            variants.append((f"reverse({base_expr})", dict(base_settings)))

        if len(used_fids) == 1:
            fid = used_fids[0]
            fmeta = cand_fields_meta[fid]
            inner = (
                f"ts_backfill(vec_avg({fid}), 60)"
                if fmeta.get("type") == "VECTOR" or f"vec_avg({fid})" in base_expr
                else f"ts_backfill({fid}, 60)"
            )
            for tpl in DEFAULT_TEMPLATES:
                alt_expr = tpl.format(x=inner)
                if alt_expr != base_expr:
                    variants.append((alt_expr, dict(base_settings)))

        expected_sorted = sorted(used_fids)
        for v_expr, v_settings in variants:
            vrep = validator.validate(v_expr, v_settings)
            if not vrep.valid or sorted(vrep.fields_used) != expected_sorted:
                continue
            if vrep.payload_fingerprint in tested_fps:
                continue
            tested_fps.add(vrep.payload_fingerprint)
            for fid, fmeta in cand_fields_meta.items():
                ref_fields[fid] = fmeta
                ref_fid_universes[fid] = pref_univ
            refinements.append({
                "seed": seed,
                "cluster": cluster,
                "type": "REGION_AGNOSTIC",
                "expression": v_expr,
                "settings": v_settings,
            })
            seen_clusters.add(cluster)
            break

    return refinements, ref_fields, tested_fps


def _summarize_metrics(rep: dict[str, Any], live_dir: Path, experiment: str) -> dict[str, Any]:
    parents = rep.get("parents") or []
    two_plus = 0
    three_plus = 0
    four_cnt = 0
    d2_hits = 0
    best_sh = 0.0
    best_parent = None
    for p in parents:
        if p.get("is_double2"):
            d2_hits += 1
        regs = len(p.get("children") or {})
        if regs >= 2:
            two_plus += 1
        if regs >= 3:
            three_plus += 1
        if regs == 4:
            four_cnt += 1

    base_2r = 0
    base_3r = 0
    base_4r = 0
    for raw_path in sorted(live_dir.glob(f"{experiment}_batch*_raw.json")):
        try:
            data = json.loads(raw_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        for item in (data.get("collected") or []):
            par = item.get("parent_data") or {}
            pid = par.get("id")
            children = item.get("child_datas") or []
            base_ok = 0
            for ch in children:
                isb = ch.get("is") or {}
                sh = float(isb.get("sharpe") or 0.0)
                fit = float(isb.get("fitness") or 0.0)
                if sh > best_sh:
                    best_sh = sh
                    best_parent = pid
                chks = {c.get("name"): c.get("result") for c in (isb.get("checks") or [])}
                if sh >= BASE_SHARPE and fit >= BASE_FITNESS and chks.get("LOW_2Y_SHARPE") == "PASS":
                    base_ok += 1
            if base_ok >= 2:
                base_2r += 1
            if base_ok >= 3:
                base_3r += 1
            if base_ok >= 4:
                base_4r += 1

    return {
        "completed_parents": len(parents),
        "failed_parents": len(rep.get("failed") or []),
        "sealed_seeds": len(rep.get("sealed_seeds") or []),
        "base_2r": base_2r,
        "base_3r": base_3r,
        "base_4r": base_4r,
        "double2_hits": d2_hits,
        "best_child_sharpe": round(best_sh, 4),
        "best_parent": best_parent,
        "two_plus_child_parents": two_plus,
        "three_plus_child_parents": three_plus,
        "four_region_parents": four_cnt,
    }


def _seed_name(universe: str, dataset: str, field_id: str) -> str:
    return f"{dataset}:{field_id}" if str(universe).upper() == "SMALL" else f"{str(universe).upper()}:{dataset}:{field_id}"


def _normalize_universes(universes: tuple[str, ...] | list[str] | str | None, fallback: str = "SMALL") -> tuple[str, ...]:
    if universes is None:
        raw = [fallback]
    elif isinstance(universes, str):
        raw = [part.strip().upper() for part in universes.split(",") if part.strip()]
    else:
        raw = [str(part).strip().upper() for part in universes if str(part).strip()]
    out: list[str] = []
    for u in raw:
        if u not in POOLS:
            raise ValueError(f"Unknown ARC universe: {u}")
        if u not in out:
            out.append(u)
    return tuple(out) or (str(fallback).upper(),)


def _normalize_prior_experiments(prior_experiments: tuple[str, ...] | list[str] | str | None) -> tuple[str, ...]:
    if prior_experiments is None:
        return ()
    if isinstance(prior_experiments, str):
        raw = [part.strip() for part in prior_experiments.split(",") if part.strip()]
    else:
        raw = [str(part).strip() for part in prior_experiments if str(part).strip()]
    out: list[str] = []
    for name in raw:
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", name):
            raise ValueError(f"Invalid prior experiment name: {name}")
        if name not in out:
            out.append(name)
    return tuple(out)


def _load_prior_experiments_state(prior_experiments: tuple[str, ...]) -> tuple[set[str], dict[str, int]]:
    """Read-only import of tested fingerprints and seed round counts from prior ARC ledgers."""
    prior_fps: set[str] = set()
    prior_rounds: dict[str, int] = {}
    rt_dir = Path(arc_ledger_mod.RUNTIME).resolve()
    for exp_name in prior_experiments:
        db_path = (rt_dir / f"{exp_name}.sqlite3").resolve()
        if db_path.parent != rt_dir or not db_path.is_file():
            continue
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        try:
            rows = conn.execute(
                "SELECT p.seed, p.fingerprint FROM parents p JOIN batches b ON p.batch=b.id WHERE b.state!='REJECTED'"
            ).fetchall()
            for seed, fp in rows:
                if fp:
                    prior_fps.add(str(fp))
                if seed:
                    prior_rounds[str(seed)] = prior_rounds.get(str(seed), 0) + 1
        finally:
            conn.close()
    return prior_fps, prior_rounds


def _load_seed_rounds(db: Any) -> dict[str, int]:
    rows = db.execute(
        "SELECT seed, count(*) FROM parents WHERE parent IS NOT NULL GROUP BY seed"
    ).fetchall()
    return {str(r[0]): int(r[1]) for r in rows}


def audit_and_repair_field_cache(
    client: ArcBrainClient,
    cache_path: Path,
    *,
    sleep_fn: Any = time.sleep,
) -> dict[str, Any]:
    """Re-verify every cached field with paginated exact region lookup so no region is missing."""
    if not cache_path.is_file():
        return {"cache_path": str(cache_path), "checked": 0, "updated": 0, "removed": 0, "errors": 0}
    field_cache: dict[str, list[dict[str, Any]]] = json.loads(cache_path.read_text(encoding="utf-8"))
    checked = 0
    updated = 0
    removed = 0
    errors = 0
    new_cache: dict[str, list[dict[str, Any]]] = {}

    for cache_key, entries in field_cache.items():
        if ":" not in str(cache_key) or not isinstance(entries, list):
            new_cache[cache_key] = entries
            continue
        univ, ds = str(cache_key).split(":", 1)
        if univ not in POOLS:
            new_cache[cache_key] = entries
            continue
        pool = POOLS[univ]
        repaired_entries: list[dict[str, Any]] = []
        for ent in entries:
            checked += 1
            old_covs = dict(ent.get("coverages") or {})
            if len(old_covs) >= len(pool):
                repaired_entries.append(ent)
                continue
            try:
                verified_covs = _verify_exact_regions(
                    client,
                    str(ent.get("dataset") or ds),
                    str(ent["id"]),
                    pool,
                    old_covs,
                    sleep_fn=sleep_fn,
                )
            except RuntimeError:
                errors += 1
                # Cannot prove missing regions do not exist; drop from cache rather than risk UNCERTAIN.
                removed += 1
                continue
            if len(verified_covs) < 2 or min(verified_covs.values()) < 0.50:
                removed += 1
                continue
            if sorted(verified_covs) != sorted(old_covs):
                updated += 1
            repaired_entries.append({**ent, "coverages": verified_covs})
        new_cache[cache_key] = repaired_entries

    _atomic_write_json(cache_path, new_cache)
    return {
        "cache_path": str(cache_path),
        "checked": checked,
        "updated": updated,
        "removed": removed,
        "errors": errors,
    }


def compute_runway_stats(
    field_cache: dict[str, list[dict[str, Any]]],
    seed_rounds: dict[str, int],
    universes: tuple[str, ...] = ("SMALL", "MEDIUM", "LARGE"),
    *,
    fields_per_dataset: int = 12,
    max_explore_rounds: int = 2,
    glb_basis: str = "active_theme",
    parents_per_day: float = 640.0,
    proven_anchors_remaining: int = 0,
) -> dict[str, Any]:
    """Compute cached coverage & remaining exploration runway across configured universes."""
    nonempty_ds = 0
    total_fields = 0
    eligible_parents = 0
    by_universe: dict[str, dict[str, int]] = {}
    for univ in _normalize_universes(universes):
        u_ds = 0
        u_fields = 0
        u_parents = 0
        prefix = f"{univ}:"
        for key, entries in field_cache.items():
            if not str(key).startswith(prefix) or not isinstance(entries, list) or not entries:
                continue
            ds = str(key)[len(prefix):]
            ds_eligible = False
            for ent in entries[: max(1, int(fields_per_dataset))]:
                regs = sorted((ent.get("coverages") or {}).keys())
                if len(regs) < 2 or (glb_basis not in ("active_theme", "user_request") and "GLB" in regs):
                    continue
                ds_eligible = True
                u_fields += 1
                seed = _seed_name(univ, str(ent.get("dataset") or ds), str(ent["id"]))
                done = int(seed_rounds.get(seed, 0))
                if done < 6 and done < int(max_explore_rounds):
                    u_parents += int(max_explore_rounds) - done
            if ds_eligible:
                u_ds += 1
        nonempty_ds += u_ds
        total_fields += u_fields
        eligible_parents += u_parents
        by_universe[univ] = {
            "nonempty_datasets": u_ds,
            "verified_fields": u_fields,
            "eligible_exploration_parents": u_parents,
        }
    total_eligible = eligible_parents + max(0, int(proven_anchors_remaining))
    return {
        "cached_datasets_nonempty": nonempty_ds,
        "cached_verified_fields": total_fields,
        "eligible_exploration_parents": eligible_parents,
        "proven_anchors_remaining": max(0, int(proven_anchors_remaining)),
        "estimated_runway_days": round(total_eligible / max(1.0, float(parents_per_day)), 2),
        "by_universe": by_universe,
    }


def prewarm_field_cache(
    client: ArcBrainClient,
    wds_priors: dict[str, Any],
    *,
    universes: tuple[str, ...] | list[str] | str = ("SMALL", "MEDIUM"),
    fields_per_dataset: int = 12,
    cache_path: Path | None = None,
    meta_path: Path | None = None,
    glb_basis: str = "active_theme",
    max_datasets: int | None = None,
    max_explore_rounds: int = 2,
    sleep_fn: Any = time.sleep,
) -> dict[str, Any]:
    """Incrementally scan and exact-verify WDS ranked datasets across universes with checkpointing."""
    target_cache = cache_path or (LIVE_RUNTIME / CACHE_FILENAME)
    target_meta = meta_path or (LIVE_RUNTIME / "wds_prewarm_meta.json")
    field_cache: dict[str, list[dict[str, Any]]] = (
        json.loads(target_cache.read_text(encoding="utf-8"))
        if target_cache.is_file()
        else {}
    )
    meta: dict[str, int] = (
        json.loads(target_meta.read_text(encoding="utf-8"))
        if target_meta.is_file()
        else {}
    )

    excluded_ds = set(EXCLUDED_DATASETS) | set(wds_priors.get("excluded_datasets") or [])
    field_priors: dict[str, dict[str, Any]] = dict(wds_priors.get("field_priors") or {})
    trap_patterns = tuple(re.compile(pat, re.I) for pat in (wds_priors.get("trap_field_patterns") or []))
    dataset_order = [
        ds for ds in (wds_priors.get("ranked_datasets") or list(DEFAULT_DATASETS))
        if ds not in excluded_ds
    ]
    if max_datasets is not None:
        dataset_order = dataset_order[: max(1, int(max_datasets))]

    univ_tuple = _normalize_universes(universes)
    newly_scanned = 0
    for univ in univ_tuple:
        pool = POOLS[univ]
        for idx, ds in enumerate(dataset_order, 1):
            cache_key = f"{univ}:{ds}"
            if int(meta.get(cache_key) or 0) >= int(fields_per_dataset) and cache_key in field_cache:
                continue
            fetch_dataset_verified_fields(
                client,
                ds,
                pool,
                universe=univ,
                trap_patterns=trap_patterns,
                field_priors=field_priors,
                excluded_ds=excluded_ds,
                glb_basis=glb_basis,
                max_verified_per_dataset=int(fields_per_dataset),
                field_cache=field_cache,
                force_refresh=True,
                sleep_fn=sleep_fn,
            )
            meta[cache_key] = int(fields_per_dataset)
            newly_scanned += 1
            if newly_scanned % 15 == 0:
                _atomic_write_json(target_cache, field_cache)
                _atomic_write_json(target_meta, meta)
                stats_mid = compute_runway_stats(
                    field_cache,
                    {},
                    univ_tuple,
                    fields_per_dataset=fields_per_dataset,
                    max_explore_rounds=max_explore_rounds,
                    glb_basis=glb_basis,
                )
                print(
                    f"[ARC-PREWARM] univ={univ} progress={idx}/{len(dataset_order)} "
                    f"nonempty_ds={stats_mid['cached_datasets_nonempty']} "
                    f"fields={stats_mid['cached_verified_fields']} "
                    f"runway_days={stats_mid['estimated_runway_days']}",
                    flush=True,
                )

    _atomic_write_json(target_cache, field_cache)
    _atomic_write_json(target_meta, meta)
    stats = compute_runway_stats(
        field_cache,
        {},
        univ_tuple,
        fields_per_dataset=fields_per_dataset,
        max_explore_rounds=max_explore_rounds,
        glb_basis=glb_basis,
    )
    return {
        "cache_path": str(target_cache),
        "meta_path": str(target_meta),
        "universes": list(univ_tuple),
        "fields_per_dataset": int(fields_per_dataset),
        "newly_scanned": newly_scanned,
        **stats,
    }


def refresh_daemon_snapshot(
    client: ArcBrainClient,
    db: Any,
    experiment: str,
    handoff: dict[str, Any],
    *,
    wds_priors: dict[str, Any],
    live_dir: Path,
    universe: str = "SMALL",
    universes: tuple[str, ...] | list[str] | str | None = None,
    proven_anchors_path: Path | None = None,
    prior_experiments: tuple[str, ...] | list[str] | str | None = None,
    max_anchors_per_batch: int = 3,
    fields_per_dataset: int = 12,
    max_explore_rounds: int = 2,
    max_refinements_per_batch: int = 4,
    day_budget: int = 4600,
    daily_cap: int = 4800,
    daily_reserve: int = 200,
    glb_basis: str = "active_theme",
    scan_chunk: int = 12,
    min_exploration_clusters: int = 24,
    now_utc: datetime | None = None,
    sleep_fn: Any = time.sleep,
) -> Path:
    """Build or replenish daemon_snapshot.json with Tier-0 0-FAIL anchors + refinements + WDS exploration."""
    cursor_path = live_dir / CURSOR_FILENAME
    cache_path = live_dir / CACHE_FILENAME
    snap_path = live_dir / SNAPSHOT_FILENAME

    univ_tuple = _normalize_universes(universes, universe)
    prior_tuple = _normalize_prior_experiments(prior_experiments)
    prior_fps, prior_rounds = _load_prior_experiments_state(prior_tuple)
    cursor = (
        json.loads(cursor_path.read_text(encoding="utf-8"))
        if cursor_path.is_file()
        else {"universe": univ_tuple[0], "dataset_idx": 0, "template_offset": 0}
    )
    field_cache: dict[str, list[dict[str, Any]]] = (
        json.loads(cache_path.read_text(encoding="utf-8"))
        if cache_path.is_file()
        else {}
    )

    seed_rounds = _load_seed_rounds(db)
    for s, n in prior_rounds.items():
        seed_rounds[s] = seed_rounds.get(s, 0) + n
    sealed = set(report(db).get("sealed_seeds") or []) | {s for s, n in seed_rounds.items() if n >= 6}

    anchors = load_proven_anchors(proven_anchors_path)
    anchor_fields_by_univ_fid: dict[tuple[str, str], dict[str, Any]] = {}
    for anc in anchors:
        au = str((anc.get("settings") or {}).get("universe") or "").upper()
        for fid, fmeta in (anc.get("fields") or {}).items():
            anchor_fields_by_univ_fid[(au, str(fid))] = dict(fmeta)

    existing_fps = {
        str(r[0])
        for r in db.execute(
            "SELECT p.fingerprint FROM parents p JOIN batches b ON p.batch=b.id WHERE b.state!='REJECTED'"
        ).fetchall()
    } | prior_fps

    refinements, ref_fields, tested_fps = propose_refinements(
        db,
        experiment,
        live_dir=live_dir,
        field_cache=field_cache,
        field_priors=wds_priors.get("field_priors"),
        anchor_fields_by_univ_fid=anchor_fields_by_univ_fid,
        extra_tested_fps=prior_fps,
        max_refinements=int(max_refinements_per_batch),
    )
    reserved_fid_universes: dict[str, str] = {}
    for ref in refinements:
        u = str((ref.get("settings") or {}).get("universe") or "").upper()
        for fid in ref_fields:
            if re.search(rf"\b{re.escape(fid)}\b", str(ref.get("expression") or "")):
                reserved_fid_universes[fid] = u

    used_priority_clusters = {str(r.get("cluster") or "") for r in refinements}
    selected_anchors: list[dict[str, Any]] = []
    anchor_fields: dict[str, dict[str, Any]] = {}
    for anc in anchors:
        if len(selected_anchors) >= max(0, int(max_anchors_per_batch)):
            break
        anc_seed = str(anc.get("seed") or "")
        anc_fp = str(anc.get("fingerprint") or "")
        anc_cluster = str(anc.get("cluster") or "")
        anc_univ = str((anc.get("settings") or {}).get("universe") or "").upper()
        anc_regs = list(anc.get("regions") or [])
        anc_fmap = dict(anc.get("fields") or {})
        if not anc_seed or not anc_fp or not anc_cluster or not anc_fmap:
            continue
        if anc_fp in tested_fps or anc_seed in sealed or seed_rounds.get(anc_seed, 0) >= 1:
            continue
        if anc_cluster in used_priority_clusters:
            continue
        if "GLB" in anc_regs and glb_basis not in ("active_theme", "user_request"):
            continue
        if any(fid in reserved_fid_universes and reserved_fid_universes[fid] != anc_univ for fid in anc_fmap):
            continue
        tested_fps.add(anc_fp)
        used_priority_clusters.add(anc_cluster)
        for fid, fmeta in anc_fmap.items():
            anchor_fields[fid] = dict(fmeta)
            reserved_fid_universes[fid] = anc_univ
        selected_anchors.append({
            "seed": anc_seed,
            "cluster": anc_cluster,
            "type": "REGION_AGNOSTIC",
            "expression": anc["expression"],
            "settings": dict(anc["settings"]),
        })

    priority_candidates = selected_anchors + refinements
    priority_fields = {**ref_fields, **anchor_fields}

    excluded_ds = set(EXCLUDED_DATASETS) | set(wds_priors.get("excluded_datasets") or [])
    dataset_meta: dict[str, dict[str, Any]] = dict(wds_priors.get("dataset_meta") or {})
    field_priors: dict[str, dict[str, Any]] = dict(wds_priors.get("field_priors") or {})
    trap_patterns = tuple(re.compile(pat, re.I) for pat in (wds_priors.get("trap_field_patterns") or []))
    dataset_order = [
        ds for ds in (wds_priors.get("ranked_datasets") or list(DEFAULT_DATASETS))
        if ds not in excluded_ds
    ]

    validator = ExprValidator()
    now = now_utc or datetime.now(timezone.utc)
    ny_day = now.astimezone(NY_TZ).date().isoformat()
    used_today = query_daily_activity(client, ny_day)
    remaining = max(0, int(daily_cap) - used_today - int(daily_reserve))

    cur_u_name = str(cursor.get("universe") or univ_tuple[0]).upper()
    start_u_idx = univ_tuple.index(cur_u_name) if cur_u_name in univ_tuple else 0
    tpl_offset = int(cursor.get("template_offset") or 0)
    ds_idx = int(cursor.get("dataset_idx") or 0) % max(1, len(dataset_order))

    best_fields_meta: dict[str, dict[str, Any]] = dict(priority_fields)
    best_candidates: list[dict[str, Any]] = list(priority_candidates)
    active_universe = univ_tuple[start_u_idx]

    for u_idx in range(start_u_idx, len(univ_tuple)):
        cur_univ = univ_tuple[u_idx]
        cur_pool = POOLS[cur_univ]
        active_universe = cur_univ

        def _collect_universe(cur_tpl_offset: int) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]], set[str]]:
            staged: list[tuple[int, int, int, dict[str, Any], str, dict[str, Any], str, list[str]]] = []
            for d_pos, ds in enumerate(dataset_order):
                cache_key = f"{cur_univ}:{ds}"
                entries = field_cache.get(cache_key)
                if not entries:
                    continue
                cand_settings = dict(DEFAULT_SETTINGS)
                cand_settings["universe"] = cur_univ
                if ds in dataset_meta:
                    rec_neut = str(dataset_meta[ds].get("recommended_all_neut") or "").upper()
                    if rec_neut in ("STATISTICAL", "REVERSION_AND_MOMENTUM"):
                        cand_settings["neutralization"] = rec_neut

                for f_idx, ent in enumerate(entries[: max(1, int(fields_per_dataset))]):
                    regs = sorted(ent.get("coverages") or {})
                    if len(regs) < 2 or (glb_basis not in ("active_theme", "user_request") and "GLB" in regs):
                        continue
                    fid = str(ent["id"])
                    if fid in reserved_fid_universes and reserved_fid_universes[fid] != cur_univ:
                        continue
                    seed = _seed_name(cur_univ, str(ent["dataset"]), fid)
                    rounds_done = int(seed_rounds.get(seed, 0))
                    if seed in sealed or rounds_done >= int(max_explore_rounds):
                        continue

                    inner = (
                        f"ts_backfill(vec_avg({fid}), 60)"
                        if ent["type"] == "VECTOR"
                        else f"ts_backfill({fid}, 60)"
                    )
                    base_tpl = (d_pos + f_idx * 3 + rounds_done * 5 + cur_tpl_offset) % len(DEFAULT_TEMPLATES)
                    chosen_expr: str | None = None
                    for step in range(len(DEFAULT_TEMPLATES)):
                        tpl = DEFAULT_TEMPLATES[(base_tpl + step) % len(DEFAULT_TEMPLATES)]
                        expr = tpl.format(x=inner)
                        vrep = validator.validate(expr, cand_settings)
                        if not (vrep.valid and vrep.fields_used == [fid]):
                            continue
                        if vrep.payload_fingerprint in tested_fps:
                            continue
                        chosen_expr = expr
                        break
                    if chosen_expr is None:
                        continue
                    staged.append((rounds_done, f_idx, d_pos, ent, chosen_expr, dict(cand_settings), seed, regs))

            staged.sort(key=lambda item: (item[0], item[1], item[2]))
            exp_list: list[dict[str, Any]] = []
            f_meta: dict[str, dict[str, Any]] = dict(priority_fields)
            clusters: set[str] = set()
            max_emit = max(48, int(min_exploration_clusters) * 2)
            for _, _, _, ent, chosen_expr, cand_settings, seed, regs in staged:
                fid = str(ent["id"])
                if len(exp_list) >= max_emit and len(clusters) >= int(min_exploration_clusters):
                    break
                if fid not in f_meta:
                    f_meta[fid] = {
                        "dataset": ent["dataset"],
                        "category": ent["category"],
                        "regions": regs,
                        "coverages": {k: round(v, 4) for k, v in sorted((ent["coverages"] or {}).items())},
                        "type": ent["type"],
                    }
                exp_list.append({
                    "seed": seed,
                    "cluster": ent["dataset"],
                    "type": "REGION_AGNOSTIC",
                    "expression": chosen_expr,
                    "settings": cand_settings,
                })
                clusters.add(str(ent["dataset"]))
            return exp_list, f_meta, clusters

        exploration, f_meta, exploration_clusters = _collect_universe(tpl_offset)

        if len(exploration_clusters) < int(min_exploration_clusters) and dataset_order:
            fetched = 0
            scanned = 0
            while len(exploration_clusters) < int(min_exploration_clusters) and scanned < len(dataset_order):
                if fetched >= int(scan_chunk) and len(exploration_clusters) >= 12:
                    break
                ds = dataset_order[ds_idx]
                ds_idx = (ds_idx + 1) % len(dataset_order)
                scanned += 1
                if ds_idx == 0:
                    tpl_offset = (tpl_offset + 1) % len(DEFAULT_TEMPLATES)
                cache_key = f"{cur_univ}:{ds}"
                if cache_key not in field_cache:
                    fetched += 1
                    try:
                        fetch_dataset_verified_fields(
                            client,
                            ds,
                            cur_pool,
                            universe=cur_univ,
                            trap_patterns=trap_patterns,
                            field_priors=field_priors,
                            excluded_ds=excluded_ds,
                            glb_basis=glb_basis,
                            max_verified_per_dataset=int(fields_per_dataset),
                            field_cache=field_cache,
                            sleep_fn=sleep_fn,
                        )
                    except RuntimeError:
                        # Transient /data-fields failure: skip caching this dataset rather than storing partial regions.
                        continue
                    exploration, f_meta, exploration_clusters = _collect_universe(tpl_offset)

        all_candidates = priority_candidates + exploration
        min_need = min(8, max(6, len({c["cluster"] for c in all_candidates}))) if all_candidates else 8
        has_batch = bool(all_candidates) and len(all_candidates) >= 6 and bool(
            select_batch(
                [c for c in validate_candidates({
                    "mode": "offline",
                    "glb_basis": glb_basis,
                    "handoff": handoff,
                    "day_budget": int(day_budget),
                    "remaining": remaining,
                    "capacity": 32,
                    "excluded": sorted(existing_fps),
                    "fields": f_meta,
                    "candidates": all_candidates,
                }) if c.seed not in sealed],
                min_need,
                existing_fps,
            )
        )

        best_fields_meta = f_meta
        best_candidates = all_candidates
        cursor["universe"] = cur_univ
        cursor["dataset_idx"] = ds_idx
        cursor["template_offset"] = tpl_offset

        if has_batch and (len(exploration_clusters) >= 8 or u_idx + 1 >= len(univ_tuple)):
            break
        if u_idx + 1 < len(univ_tuple):
            ds_idx = 0
            tpl_offset = 0

    _atomic_write_json(cursor_path, cursor)
    _atomic_write_json(cache_path, field_cache)

    snapshot = {
        "mode": "offline",
        "generated_at_utc": now.isoformat(),
        "ny_day": ny_day,
        "activity_count": used_today,
        "handoff": handoff,
        "glb_basis": glb_basis,
        "day_budget": int(day_budget),
        "remaining": remaining,
        "capacity": 32,
        "excluded": sorted(prior_fps),
        "fields": best_fields_meta,
        "candidates": best_candidates,
        "active_universe": active_universe,
    }
    validate_candidates(snapshot)
    return _atomic_write_json(snap_path, snapshot)


def run_daemon(
    experiment: str,
    handoff: dict[str, Any],
    client: ArcBrainClient,
    *,
    wds_priors_path: Path | None = None,
    proven_anchors_path: Path | None = None,
    prior_experiments: tuple[str, ...] | list[str] | str | None = None,
    max_anchors_per_batch: int = 3,
    universe: str = "SMALL",
    universes: tuple[str, ...] | list[str] | str | None = None,
    fields_per_dataset: int = 12,
    max_explore_rounds: int = 2,
    max_refinements_per_batch: int = 4,
    max_concurrency: int = 3,
    max_child_slots: int = 6,
    poll_interval_sec: float = 3.0,
    poll_timeout_sec: float = 2400.0,
    day_budget: int = 4600,
    daily_cap: int = 4800,
    daily_reserve: int = 200,
    glb_basis: str = "active_theme",
    check_systemd: bool = True,
    route7_check_fn: Any = check_route7_inactive,
    runtime_dir: Path | None = None,
    max_cycles: int | None = None,
    idle_sleep_sec: float = 30.0,
    quota_sleep_sec: float = 300.0,
    halt_sleep_sec: float = 60.0,
    net_retry_sleep_sec: float = 15.0,
    sleep_fn: Any = time.sleep,
    clock_fn: Any = time.monotonic,
) -> dict[str, Any]:
    """Run isolated continuous Route 8 daemon until stopped, paused, or max_cycles reached."""
    live_dir = runtime_dir or LIVE_RUNTIME
    live_dir.mkdir(parents=True, exist_ok=True)
    wds_priors = load_wds_arc_priors(wds_priors_path)
    univ_tuple = _normalize_universes(universes, universe)
    prior_tuple = _normalize_prior_experiments(prior_experiments)
    read_control(live_dir)

    cycles = 0
    last_hb: dict[str, Any] = {}
    while max_cycles is None or cycles < int(max_cycles):
        cycles += 1
        ctrl = read_control(live_dir)
        if ctrl.get("paused"):
            last_hb = {
                "experiment": experiment,
                "status": "PAUSED",
                "cycle": cycles,
                "reason": ctrl.get("reason", ""),
            }
            write_heartbeat(last_hb, live_dir)
            print(f"[ARC-DAEMON] cycle={cycles} status=PAUSED", flush=True)
            if max_cycles is None or cycles < int(max_cycles):
                sleep_fn(idle_sleep_sec)
            continue

        ok_r7, active_r7 = route7_check_fn(check_systemd=check_systemd) if route7_check_fn is check_route7_inactive else route7_check_fn()
        if not ok_r7:
            last_hb = {
                "experiment": experiment,
                "status": "BLOCKED_ROUTE7_ACTIVE",
                "cycle": cycles,
                "active_route7_units": active_r7,
            }
            write_heartbeat(last_hb, live_dir)
            print(f"[ARC-DAEMON] cycle={cycles} blocked by active Route 7 units: {active_r7}", flush=True)
            if max_cycles is None or cycles < int(max_cycles):
                sleep_fn(halt_sleep_sec)
            continue

        with closing(open_ledger(experiment)) as db:
            initialize(db)
            cur = report(db)
            if cur["state"] != "READY":
                metrics = _summarize_metrics(cur, live_dir, experiment)
                last_hb = {
                    "experiment": experiment,
                    "status": f"HALTED_{cur['state']}",
                    "cycle": cycles,
                    "ledger_state": cur["state"],
                    "last_batch": cur.get("last"),
                    **metrics,
                }
                write_heartbeat(last_hb, live_dir)
                print(f"[ARC-DAEMON] cycle={cycles} halted ledger_state={cur['state']}", flush=True)
                if max_cycles is None or cycles < int(max_cycles):
                    sleep_fn(halt_sleep_sec)
                continue

        try:
            ny_day = datetime.now(timezone.utc).astimezone(NY_TZ).date().isoformat()
            used_today = query_daily_activity(client, ny_day)
            remaining = max(0, int(daily_cap) - used_today - int(daily_reserve))
            if remaining < 32:
                with closing(open_ledger(experiment)) as db:
                    cur = report(db)
                    metrics = _summarize_metrics(cur, live_dir, experiment)
                last_hb = {
                    "experiment": experiment,
                    "status": "QUOTA_SLEEP",
                    "cycle": cycles,
                    "ny_day": ny_day,
                    "quota_used": used_today,
                    "quota_remaining": remaining,
                    **metrics,
                }
                write_heartbeat(last_hb, live_dir)
                print(f"[ARC-DAEMON] cycle={cycles} QUOTA_SLEEP used={used_today} rem={remaining}", flush=True)
                if max_cycles is None or cycles < int(max_cycles):
                    sleep_fn(quota_sleep_sec)
                continue

            with closing(open_ledger(experiment)) as db:
                initialize(db)
                snap_path = refresh_daemon_snapshot(
                    client,
                    db,
                    experiment,
                    handoff,
                    wds_priors=wds_priors,
                    live_dir=live_dir,
                    universe=univ_tuple[0],
                    universes=univ_tuple,
                    proven_anchors_path=proven_anchors_path,
                    prior_experiments=prior_tuple,
                    max_anchors_per_batch=max_anchors_per_batch,
                    fields_per_dataset=fields_per_dataset,
                    max_explore_rounds=max_explore_rounds,
                    max_refinements_per_batch=max_refinements_per_batch,
                    day_budget=day_budget,
                    daily_cap=daily_cap,
                    daily_reserve=daily_reserve,
                    glb_basis=glb_basis,
                    sleep_fn=sleep_fn,
                )

            summary = run_pilot(
                experiment,
                snap_path,
                client,
                batches=1,
                dispatch_mode="concurrent",
                max_concurrency=max_concurrency,
                max_child_slots=max_child_slots,
                poll_interval_sec=poll_interval_sec,
                poll_timeout_sec=poll_timeout_sec,
                runtime_dir=live_dir,
                sleep_fn=sleep_fn,
                clock_fn=clock_fn,
            )
            rep = summary["ledger"]
            metrics = _summarize_metrics(rep, live_dir, experiment)
            cache_path = live_dir / CACHE_FILENAME
            cursor_path = live_dir / CURSOR_FILENAME
            field_cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.is_file() else {}
            cursor_data = json.loads(cursor_path.read_text(encoding="utf-8")) if cursor_path.is_file() else {}
            with closing(open_ledger(experiment)) as db:
                initialize(db)
                seed_rounds = _load_seed_rounds(db)
                db_fps = {str(r[0]) for r in db.execute("SELECT fingerprint FROM parents").fetchall()}
            prior_fps, prior_rounds = _load_prior_experiments_state(prior_tuple)
            db_fps |= prior_fps
            for s, n in prior_rounds.items():
                seed_rounds[s] = seed_rounds.get(s, 0) + n
            anchors = load_proven_anchors(proven_anchors_path)
            anc_rem = sum(1 for a in anchors if str(a.get("fingerprint") or "") not in db_fps and seed_rounds.get(str(a.get("seed") or ""), 0) < 1)
            runway = compute_runway_stats(
                field_cache,
                seed_rounds,
                univ_tuple,
                fields_per_dataset=fields_per_dataset,
                max_explore_rounds=max_explore_rounds,
                glb_basis=glb_basis,
                proven_anchors_remaining=anc_rem,
            )
            after_used = summary.get("platform_ny_activity_after")
            last_hb = {
                "experiment": experiment,
                "status": "RUNNING" if rep["state"] == "READY" else f"HALTED_{rep['state']}",
                "cycle": cycles,
                "ledger_state": rep["state"],
                "size": rep.get("size"),
                "ny_day": ny_day,
                "active_universe": cursor_data.get("universe", univ_tuple[0]),
                "quota_used": after_used,
                "quota_remaining": (max(0, int(daily_cap) - int(after_used) - int(daily_reserve)) if isinstance(after_used, int) else None),
                "last_batch": rep.get("last"),
                **runway,
                **metrics,
            }
            write_heartbeat(last_hb, live_dir)
            print(
                f"[ARC-DAEMON] cycle={cycles} status={last_hb['status']} univ={last_hb['active_universe']} "
                f"parents={metrics['completed_parents']} 2R={metrics['base_2r']} d2={metrics['double2_hits']} "
                f"best_sh={metrics['best_child_sharpe']} runway_days={runway['estimated_runway_days']} "
                f"eligible_exp={runway['eligible_exploration_parents']}",
                flush=True,
            )
        except requests.RequestException as exc:
            last_hb = {
                "experiment": experiment,
                "status": "NET_RETRY",
                "cycle": cycles,
                "error": f"{type(exc).__name__}: {exc}",
            }
            write_heartbeat(last_hb, live_dir)
            print(f"[ARC-DAEMON] cycle={cycles} net_retry: {type(exc).__name__}", flush=True)
            if max_cycles is None or cycles < int(max_cycles):
                sleep_fn(net_retry_sleep_sec)
        except Exception as exc:
            last_hb = {
                "experiment": experiment,
                "status": "ERROR_RETRY",
                "cycle": cycles,
                "error": f"{type(exc).__name__}: {exc}",
            }
            write_heartbeat(last_hb, live_dir)
            print(f"[ARC-DAEMON] cycle={cycles} error_retry: {type(exc).__name__}: {exc}", flush=True)
            if max_cycles is None or cycles < int(max_cycles):
                sleep_fn(net_retry_sleep_sec)

    return last_hb
