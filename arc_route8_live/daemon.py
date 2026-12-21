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
from arc_route8.ledger import REGION_MISMATCH_SKIPPED, initialize, open_ledger, report
from arc_route8.planning import POOLS, candidates as validate_candidates, select_batch
from wq_research_v2.expr_validator import ExprValidator

BASE_SHARPE = 1.58
BASE_FITNESS = 1.0

from .client import ArcBrainClient
from .pilot import LIVE_RUNTIME, run_pilot
from .proven_anchors import load_proven_anchors
from .snapshot_builder import (
    AUX_PV1_FIELD_META,
    DEFAULT_DATASETS,
    DEFAULT_SETTINGS,
    DEFAULT_TEMPLATES,
    EXCLUDED_DATASETS,
    PAIR_TEMPLATES,
    _verify_exact_regions,
    fetch_dataset_verified_fields,
    query_daily_activity,
    wrap_field_inner,
)
from .wds_arc_priors import load_wds_arc_priors

NY_TZ = ZoneInfo("America/New_York")
CONTROL_FILENAME = "daemon_control.json"
HEARTBEAT_FILENAME = "daemon_heartbeat.json"
CURSOR_FILENAME = "daemon_cursor.json"
CACHE_FILENAME = "daemon_field_cache.json"
SNAPSHOT_FILENAME = "daemon_snapshot.json"
DAILY_BUDGET_STATE_FILENAME = "route8_daily_budget_state.json"
LIT_PYRAMIDS_FILENAME = "lit_pyramids.json"
DEFAULT_ROUTE8_DAILY_SIM_BUDGET = 1000
DEFAULT_EXCLUDE_CATEGORIES = ("model",)
DEFAULT_PRIORITY_CATEGORIES = (
    "macro",
    "socialmedia",
    "sentiment",
    "news",
    "earnings",
    "institutions",
    "insiders",
    "shortinterest",
    "risk",
    "analyst",
    "other",
)
MARGIN_LIFT_THRESHOLD = 0.0010  # 10 bp
DEFAULT_ORCHESTRATOR_PATH = ROOT / "scripts" / "ops" / "route8_route7_orchestrator.py"
ROUTE7_SYSTEMD_UNITS = (
    "worldquant-route1-eur.service",
    "worldquant-alpha-screen.service",
    "worldquant-q4-ready-review.timer",
    "worldquant-q4-ready-review.service",
)
ROUTE7_HANDBACK_UNITS = (
    "worldquant-route1-eur.service",
)
ALLOWED_REFINEMENT_NEUTS = ("STATISTICAL", "REVERSION_AND_MOMENTUM", "FAST", "SUBINDUSTRY")
DECAY_LADDER = (10, 14, 18, 22)
_DATASET_PREFIX_CATEGORIES = (
    ("shortinterest", "shortinterest"),
    ("socialmedia", "socialmedia"),
    ("institutions", "institutions"),
    ("fundamental", "fundamental"),
    ("sentiment", "sentiment"),
    ("insiders", "insiders"),
    ("earnings", "earnings"),
    ("imbalance", "imbalance"),
    ("analyst", "analyst"),
    ("option", "option"),
    ("macro", "macro"),
    ("model", "model"),
    ("other", "other"),
    ("news", "news"),
    ("risk", "risk"),
    ("pv", "pv"),
)


def _region_priority_tier(regs: list[str] | tuple[str, ...]) -> int:
    """Rank region sets to maximize passing region count, favoring 4R and USA-inclusive 3R."""
    rset = {str(r).upper() for r in regs}
    n = len(rset)
    has_usa = "USA" in rset
    if n >= 4:
        return 0
    if n == 3 and has_usa:
        return 1
    if n == 3:
        return 2
    if has_usa:
        return 3
    return 4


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


def write_control(
    *,
    paused: bool,
    reason: str = "",
    handback_ny_day: str | None = None,
    extra: dict[str, Any] | None = None,
    runtime_dir: Path | None = None,
) -> dict[str, Any]:
    rt = runtime_dir or LIVE_RUNTIME
    data: dict[str, Any] = {
        "paused": bool(paused),
        "reason": str(reason),
        "updated_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    if handback_ny_day is not None:
        data["handback_ny_day"] = str(handback_ny_day)
    if extra:
        for key, val in extra.items():
            if key not in ("paused", "reason", "updated_at_utc"):
                data[key] = val
    _atomic_write_json(rt / CONTROL_FILENAME, data)
    return data


def _normalize_categories(raw: tuple[str, ...] | list[str] | str | None) -> tuple[str, ...]:
    if raw is None:
        return ()
    parts = raw.split(",") if isinstance(raw, str) else list(raw)
    out: list[str] = []
    for part in parts:
        cat = str(part or "").strip().lower()
        if cat and cat not in out:
            out.append(cat)
    return tuple(out)


def load_lit_pyramids(path: Path | None) -> dict[str, set[str]]:
    """Load lit pyramid snapshot JSON into `{REGION_OR_ALL: {category_lower, ...}}`."""
    if path is None or not Path(path).is_file():
        return {}
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return {}
    out: dict[str, set[str]] = {}

    def _add(reg: Any, cat: Any) -> None:
        r_key = str(reg or "").strip().upper()
        c_key = str(cat or "").strip().lower()
        if not r_key or not c_key:
            return
        if r_key == "GLOBAL":
            r_key = "ALL"
        out.setdefault(r_key, set()).add(c_key)

    if isinstance(raw, dict):
        for g_key in ("global_excluded", "lit_categories", "excluded_categories"):
            vals = raw.get(g_key)
            if isinstance(vals, list):
                for cat in vals:
                    _add("ALL", cat)
        reg_map = raw.get("by_region") or raw.get("lit_by_region") or raw.get("regions")
        if isinstance(reg_map, dict):
            for reg, cats in reg_map.items():
                if isinstance(cats, list):
                    for cat in cats:
                        _add(reg, cat)
                elif isinstance(cats, dict):
                    for cat, active in cats.items():
                        if active:
                            _add(reg, cat)
        items = raw.get("items")
        if isinstance(items, list):
            for ent in items:
                if isinstance(ent, dict) and ent.get("lit", True):
                    _add(ent.get("region"), ent.get("category"))
        if reg_map is None and items is None:
            for key, val in raw.items():
                ukey = str(key).strip().upper()
                if ukey in ("ASI", "EUR", "GLB", "USA", "ALL", "GLOBAL", "GBR", "IND", "CHN", "JPN", "HKG", "KOR", "DEU", "AMR") and isinstance(val, list):
                    for cat in val:
                        _add(ukey, cat)
    elif isinstance(raw, list):
        for ent in raw:
            if isinstance(ent, dict) and ent.get("lit", True):
                _add(ent.get("region"), ent.get("category"))
    return out


def _infer_dataset_category_hint(
    ds: str,
    dataset_meta: dict[str, dict[str, Any]],
    field_cache: dict[str, list[dict[str, Any]]],
    *,
    preferred_universe: str | None = None,
) -> str:
    meta_cat = str((dataset_meta.get(ds) or {}).get("category") or "").strip().lower()
    if meta_cat:
        return meta_cat
    keys = list(field_cache.keys())
    if preferred_universe:
        pref = f"{str(preferred_universe).upper()}:"
        keys.sort(key=lambda k: (0 if str(k).startswith(pref) else 1, str(k)))
    target_suffix = f":{ds}"
    for key in keys:
        if not str(key).endswith(target_suffix):
            continue
        entries = field_cache.get(key) or []
        for ent in entries:
            cat = str(ent.get("category") or "").strip().lower()
            if cat:
                return cat
    low = str(ds or "").strip().lower()
    for prefix, cat in _DATASET_PREFIX_CATEGORIES:
        if re.fullmatch(rf"{prefix}\d+", low):
            return cat
    return ""


def _resolve_primary_category(fields_meta: dict[str, dict[str, Any]]) -> str:
    cats = [str(m.get("category") or "").strip().lower() for m in fields_meta.values() if m.get("category")]
    non_pv = [c for c in cats if c != "pv"]
    if non_pv:
        return non_pv[0]
    return cats[0] if cats else ""


def _category_lit_status(
    category: str,
    regions: list[str] | tuple[str, ...],
    *,
    exclude_categories: tuple[str, ...] = (),
    lit_by_region: dict[str, set[str]] | None = None,
    priority_categories: tuple[str, ...] = (),
) -> tuple[bool, int, int, int]:
    """Return `(is_excluded, lit_bucket, prio_idx, unlit_region_count)`."""
    cat = str(category or "").strip().lower()
    excl_set = set(exclude_categories) | (lit_by_region.get("ALL", set()) if lit_by_region else set())
    if cat and cat in excl_set:
        return True, 99, 999, 0
    reg_list = [str(r).upper() for r in regions if str(r).strip()]
    if lit_by_region and cat and reg_list:
        unlit_regs = [r for r in reg_list if cat not in lit_by_region.get(r, set())]
        if not unlit_regs:
            return True, 99, 999, 0
        if len(unlit_regs) == len(reg_list):
            lit_bucket = 0
        elif len(unlit_regs) >= 2:
            lit_bucket = 1
        else:
            lit_bucket = 2
        unlit_count = len(unlit_regs)
    else:
        lit_bucket = 0
        unlit_count = len(reg_list)
    if priority_categories:
        prio_idx = priority_categories.index(cat) if cat in priority_categories else len(priority_categories)
    else:
        prio_idx = 0
    return False, lit_bucket, prio_idx, unlit_count


def read_daily_budget_state(runtime_dir: Path | None = None) -> dict[str, Any]:
    rt = runtime_dir or LIVE_RUNTIME
    path = rt / DAILY_BUDGET_STATE_FILENAME
    if not path.is_file():
        return {}
    try:
        return dict(json.loads(path.read_text(encoding="utf-8")))
    except Exception:
        return {}


def sync_daily_budget_state(
    ny_day: str,
    platform_activity: int | None,
    runtime_dir: Path | None = None,
    *,
    handback_ny_day: str | None = None,
) -> dict[str, Any]:
    """Persist NY-day starting platform activity for Route 8 daily budget accounting."""
    rt = runtime_dir or LIVE_RUNTIME
    cur = read_daily_budget_state(rt)
    if cur.get("ny_day") != ny_day or not isinstance(cur.get("route8_day_start_activity"), int):
        start_act = int(platform_activity) if isinstance(platform_activity, int) and platform_activity >= 0 else 0
        cur = {
            "ny_day": str(ny_day),
            "route8_day_start_activity": start_act,
            "handback_ny_day": None,
        }
    elif isinstance(platform_activity, int) and platform_activity >= 0 and platform_activity < int(cur["route8_day_start_activity"]):
        # Platform counter reset unexpectedly (e.g. fresh NY day boundary).
        cur["route8_day_start_activity"] = int(platform_activity)
    if handback_ny_day is not None:
        cur["handback_ny_day"] = str(handback_ny_day)
    cur["updated_at_utc"] = datetime.now(timezone.utc).isoformat()
    _atomic_write_json(rt / DAILY_BUDGET_STATE_FILENAME, cur)
    return cur


def compute_route8_daily_usage(
    db: Any,
    ny_day: str,
    platform_activity: int | None,
    runtime_dir: Path | None = None,
) -> dict[str, Any]:
    """Return Route 8 NY-day consumption: max(ledger SUM(actual), platform_activity - start_activity)."""
    state = sync_daily_budget_state(ny_day, platform_activity, runtime_dir)
    start_act = int(state["route8_day_start_activity"])
    row = db.execute("SELECT COALESCE(SUM(actual), 0) FROM batches WHERE day = ?", (str(ny_day),)).fetchone()
    ledger_actual = int(row[0] or 0) if row else 0
    platform_delta = (
        max(0, int(platform_activity) - start_act)
        if isinstance(platform_activity, int) and platform_activity >= 0
        else 0
    )
    return {
        "ny_day": str(ny_day),
        "start_activity": start_act,
        "platform_activity": int(platform_activity) if isinstance(platform_activity, int) else None,
        "platform_delta": platform_delta,
        "ledger_actual": ledger_actual,
        "route8_used": max(ledger_actual, platform_delta),
    }


def invoke_orchestrator_handback(
    *,
    experiment: str,
    ny_day: str,
    live_dir: Path,
    orchestrator_path: Path | None = None,
    check_systemd: bool = True,
) -> tuple[bool, list[str]]:
    """Invoke out-of-process Route 8 -> Route 7 orchestrator handback."""
    orch = Path(orchestrator_path) if orchestrator_path is not None else DEFAULT_ORCHESTRATOR_PATH
    if not orch.is_file():
        return False, [f"orchestrator_missing:{orch}"]
    ledger_path = Path(arc_ledger_mod.RUNTIME).resolve() / f"{experiment}.sqlite3"
    cmd = [
        sys.executable,
        str(orch),
        "handback-to-route7",
        "--ny-day", str(ny_day),
        "--route8-runtime", str(live_dir),
        "--route8-ledger", str(ledger_path),
        "--route8-control", str(live_dir / CONTROL_FILENAME),
        "--route8-heartbeat", str(live_dir / HEARTBEAT_FILENAME),
        "--called-from-route8",
    ]
    if check_systemd:
        cmd.append("--verify-quota")
    else:
        cmd.extend(["--dry-run", "--skip-quota-check"])
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180, check=False)
    except Exception as exc:
        return False, [f"orchestrator_error:{type(exc).__name__}"]
    if proc.returncode == 0:
        return True, list(ROUTE7_HANDBACK_UNITS)
    detail = (proc.stderr or proc.stdout or f"rc={proc.returncode}").strip().splitlines()[-1][:200]
    return False, [f"orchestrator_rc_{proc.returncode}:{detail}"]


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


def handback_to_route7(
    units: tuple[str, ...] = ROUTE7_HANDBACK_UNITS,
    *,
    check_systemd: bool = True,
) -> tuple[bool, list[str]]:
    """Explicitly start Route 7 systemd units after Route 8 has drained and paused itself."""
    if not check_systemd:
        return True, list(units)
    if shutil.which("systemctl") is None:
        return False, ["systemctl_unavailable"]
    started: list[str] = []
    for unit in units:
        try:
            proc = subprocess.run(
                ["systemctl", "start", unit],
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )
            if proc.returncode == 0:
                started.append(unit)
        except Exception:
            continue
    return len(started) == len(units), started


def _load_child_metrics_maps(experiment: str, live_dir: Path) -> tuple[dict[str, float], dict[str, float]]:
    tvr_out: dict[str, float] = {}
    margin_out: dict[str, float] = {}
    for raw_path in sorted(live_dir.glob(f"{experiment}_batch*_raw.json")):
        try:
            reconciled_path = raw_path.with_name(raw_path.name.replace("_raw.json", "_reconciled.json"))
            data = json.loads((reconciled_path if reconciled_path.is_file() else raw_path).read_text(encoding="utf-8"))
        except Exception:
            continue
        for item in (data.get("collected") or []):
            for ch in (item.get("child_datas") or []):
                cid = str(ch.get("id") or "")
                if not cid:
                    continue
                isb = ch.get("is") or {}
                tvr = isb.get("turnover")
                if isinstance(tvr, (int, float)) and not isinstance(tvr, bool):
                    tvr_out[cid] = float(tvr)
                margin = isb.get("margin")
                if isinstance(margin, (int, float)) and not isinstance(margin, bool):
                    margin_out[cid] = float(margin)
    return tvr_out, margin_out


def _load_turnover_map(experiment: str, live_dir: Path) -> dict[str, float]:
    tvr_out, _ = _load_child_metrics_maps(experiment, live_dir)
    return tvr_out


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
    exclude_categories: tuple[str, ...] | list[str] | str | None = (),
    lit_by_region: dict[str, set[str]] | None = None,
    priority_categories: tuple[str, ...] | list[str] | str | None = (),
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]], set[str]]:
    """Propose up to one validated single-axis refinement per promising seed (round < 6, 1-3 fields)."""
    rep = report(db)
    sealed = set(rep.get("sealed_seeds") or [])
    turnover_map, margin_map = _load_child_metrics_maps(experiment, live_dir)
    excl_cats = _normalize_categories(exclude_categories)
    prio_cats = _normalize_categories(priority_categories)
    use_cat_prio = bool(prio_cats or lit_by_region)
    rows = db.execute(
        "SELECT batch, seed, fingerprint, candidate, verdict, receipt FROM parents ORDER BY batch ASC, position ASC"
    ).fetchall()

    tested_fps = {str(r[2]) for r in rows}
    if extra_tested_fps:
        tested_fps |= set(extra_tested_fps)
    seed_rows: dict[str, list[dict[str, Any]]] = {}
    for r_batch, r_seed, r_fp, r_cand, r_verdict, r_receipt in rows:
        verdict = str(r_verdict or "")
        if verdict in ("SIMULATION_FAILED", REGION_MISMATCH_SKIPPED) or not r_receipt:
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

    scored_seeds: list[tuple[int, int, int, float, str, list[dict[str, Any]]]] = []
    for seed, entries in seed_rows.items():
        if seed in sealed or len(entries) >= 6:
            continue
        if any(e["verdict"] == "ARC_DELIVERABLE" for e in entries):
            continue
        best_abs_sh = 0.0
        best_multi_score = 0
        for e in entries:
            chs = e["receipt"].get("children") or []
            strong_regs = 0
            usa_strong = 0
            for ch in chs:
                ev = ch.get("evidence") or {}
                sh_val = abs(float(ev.get("sharpe") or 0.0))
                best_abs_sh = max(best_abs_sh, sh_val)
                if sh_val >= 1.25:
                    strong_regs += 1
                    if str(ch.get("region") or "").upper() == "USA":
                        usa_strong = 1
            best_multi_score = max(best_multi_score, strong_regs * 2 + usa_strong)
        lit_bucket, prio_idx = 0, 0
        if excl_cats or use_cat_prio:
            sample_cand = entries[-1]["candidate"]
            sample_u = str((sample_cand.get("settings") or {}).get("universe") or "").upper()
            sample_v = validator.validate(str(sample_cand.get("expression") or ""), dict(sample_cand.get("settings") or {}))
            sample_metas: dict[str, dict[str, Any]] = {}
            for fid in (sample_v.fields_used if sample_v.valid else ()):
                if fid in AUX_PV1_FIELD_META:
                    sample_metas[fid] = dict(AUX_PV1_FIELD_META[fid])
                else:
                    fm = _lookup_fid_meta(
                        fid, str(sample_cand.get("expression") or ""), field_priors or {}, field_cache,
                        preferred_universe=sample_u, anchor_fields_by_univ_fid=anchor_fields_by_univ_fid,
                        strict_universe=True,
                    )
                    if fm is not None:
                        sample_metas[fid] = fm
            pcat = _resolve_primary_category(sample_metas)
            sample_regs = list(sample_cand.get("regions") or [])
            is_excl, lit_bucket, prio_idx, _ = _category_lit_status(
                pcat, sample_regs, exclude_categories=excl_cats, lit_by_region=lit_by_region, priority_categories=prio_cats,
            )
            if is_excl:
                continue
        scored_seeds.append((lit_bucket if use_cat_prio else 0, prio_idx if use_cat_prio else 0, best_multi_score, best_abs_sh, seed, entries))

    scored_seeds.sort(key=lambda item: (item[0], item[1], -item[2], -item[3], item[4]))

    for _, _, _, _, seed, entries in scored_seeds:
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
        best_ev = (best_child or {}).get("evidence") or {}
        best_cid = str(best_ev.get("id") or "")
        best_sh = float(best_ev.get("sharpe") or 0.0)
        best_tvr = turnover_map.get(best_cid)
        raw_margin = best_ev.get("margin")
        best_margin = float(raw_margin) if isinstance(raw_margin, (int, float)) and not isinstance(raw_margin, bool) else margin_map.get(best_cid)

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
            if fid in AUX_PV1_FIELD_META:
                cand_fields_meta[fid] = dict(AUX_PV1_FIELD_META[fid])
                continue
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

        primary_cat = _resolve_primary_category(cand_fields_meta)
        common_regs = set(POOLS.get(pref_univ, {}).keys())
        for fm in cand_fields_meta.values():
            common_regs.intersection_update(fm.get("regions") or [])
        is_excl_ref, _, _, _ = _category_lit_status(
            primary_cat,
            sorted(common_regs) if common_regs else list(cand.get("regions") or []),
            exclude_categories=excl_cats,
            lit_by_region=lit_by_region,
            priority_categories=prio_cats,
        )
        if is_excl_ref:
            continue

        base_categories = {str(m.get("category") or "") for m in cand_fields_meta.values() if m.get("category")}
        can_add_pv_aux = len(base_categories | {"pv"}) <= 2

        variants: list[tuple[str, dict[str, Any]]] = []
        cur_decay = int(base_settings.get("decay", 10))
        cur_trunc = float(base_settings.get("truncation", 0.08))
        if best_tvr is not None and best_tvr > 0.14 and cur_decay < 22:
            nxt_decay = next((d for d in DECAY_LADDER if d > cur_decay), None)
            if nxt_decay is not None:
                variants.append((base_expr, {**base_settings, "decay": nxt_decay, "truncation": max(cur_trunc, 0.10)}))
        if best_tvr is not None and best_tvr < 0.06 and cur_decay > 5:
            variants.append((base_expr, {**base_settings, "decay": 5}))

        # Deadzone Margin-lifting branch for seeds with Margin < 10 bp (0.0010)
        if (
            best_margin is not None
            and best_margin < MARGIN_LIFT_THRESHOLD
            and best_sh > 0
            and "greater(abs(" not in base_expr
            and "ts_target_tvr_hump(" not in base_expr
        ):
            deadzone_sig = f"if_else(greater(abs({base_expr}), 0.75), {base_expr}, 0)"
            lift_settings = {**base_settings, "decay": max(cur_decay, 12), "truncation": max(cur_trunc, 0.10)}
            variants.append((
                f"ts_target_tvr_hump({deadzone_sig}, lambda_min=0, lambda_max=0.9, target_tvr=0.07)",
                lift_settings,
            ))
            hump_sig = f"ts_target_tvr_hump({base_expr}, lambda_min=0, lambda_max=0.9, target_tvr=0.07)"
            variants.append((
                f"if_else(greater(abs({hump_sig}), 0.75), {hump_sig}, 0)",
                lift_settings,
            ))

        cur_neut = str(base_settings.get("neutralization") or "STATISTICAL").upper()
        for alt_neut in ALLOWED_REFINEMENT_NEUTS:
            if alt_neut != cur_neut:
                variants.append((base_expr, {**base_settings, "neutralization": alt_neut}))

        if (neg_08_cnt >= 2 or min(sharpes, default=0.0) <= -0.90) and not base_expr.startswith("reverse("):
            variants.append((f"reverse({base_expr})", dict(base_settings)))

        # High-Margin multi-op refinement ladder (TVR-decay, non-decay TVR-hump, vector_neut(vol/cap), cap-bucket, adv20 gate)
        if max_abs_sh >= 1.35 and not base_expr.startswith("if_else("):
            if "ts_target_tvr_decay(" not in base_expr:
                variants.append((
                    f'signed_power(tail(quantile(ts_target_tvr_decay({base_expr}, lambda_min=0, lambda_max=0.9, target_tvr=0.08), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.5)',
                    {**base_settings, "decay": max(cur_decay, 12), "truncation": max(cur_trunc, 0.10)},
                ))
            if "ts_target_tvr_hump(" not in base_expr:
                variants.append((
                    f'signed_power(tail(quantile(ts_target_tvr_hump({base_expr}, lambda_min=0, lambda_max=0.9, target_tvr=0.08), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.5)',
                    {**base_settings, "decay": max(cur_decay, 12), "truncation": max(cur_trunc, 0.10)},
                ))
            if can_add_pv_aux and "vector_neut(" not in base_expr:
                variants.append((
                    f'signed_power(tail(quantile(vector_neut({base_expr}, rank(ts_std_dev(returns, 22))), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.5)',
                    {**base_settings, "decay": max(cur_decay, 14), "truncation": max(cur_trunc, 0.10)},
                ))
                variants.append((
                    f'signed_power(tail(quantile(vector_neut({base_expr}, rank(cap)), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.5)',
                    {**base_settings, "decay": max(cur_decay, 14), "truncation": max(cur_trunc, 0.10)},
                ))
            if can_add_pv_aux and "bucket(" not in base_expr:
                variants.append((
                    f'signed_power(tail(quantile(group_neutralize({base_expr}, densify(bucket(rank(cap), range="0.2, 1, 0.2"))), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.5)',
                    {**base_settings, "decay": max(cur_decay, 12), "truncation": max(cur_trunc, 0.10)},
                ))
            if can_add_pv_aux and "adv20" not in base_expr:
                variants.append((
                    f"if_else(rank(adv20) > 0.35, {base_expr}, 0)",
                    {**base_settings, "decay": max(cur_decay, 12), "truncation": max(cur_trunc, 0.10)},
                ))
            if "hump(" not in base_expr and "ts_target_tvr_hump(" not in base_expr:
                variants.append((
                    f"hump({base_expr}, hump=0.01)",
                    {**base_settings, "decay": max(cur_decay, 12), "truncation": max(cur_trunc, 0.10)},
                ))

        core_fids = [fid for fid in used_fids if fid not in AUX_PV1_FIELD_META]
        if len(core_fids) == 1:
            fid = core_fids[0]
            fmeta = cand_fields_meta[fid]
            is_vec = fmeta.get("type") == "VECTOR" or any(f"{agg}({fid})" in base_expr for agg in ("vec_avg", "vec_max", "vec_min", "vec_stddev", "vec_range", "vec_sum"))
            for t_idx, tpl in enumerate(DEFAULT_TEMPLATES):
                inner = wrap_field_inner(fid, "VECTOR" if is_vec else "MATRIX", len(entries) + t_idx)
                alt_expr = tpl.format(x=inner)
                if alt_expr != base_expr:
                    variants.append((alt_expr, dict(base_settings)))

        allowed_ref_fids = set(used_fids) | (set(AUX_PV1_FIELD_META) if can_add_pv_aux else set())
        core_fid_set = set(core_fids)
        for v_expr, v_settings in variants:
            vrep = validator.validate(v_expr, v_settings)
            if not vrep.valid:
                continue
            v_fids = set(vrep.fields_used)
            if not (core_fid_set <= v_fids <= allowed_ref_fids):
                continue
            if vrep.payload_fingerprint in tested_fps:
                continue
            tested_fps.add(vrep.payload_fingerprint)
            for fid, fmeta in cand_fields_meta.items():
                if fid in v_fids:
                    ref_fields[fid] = fmeta
                    if fid not in AUX_PV1_FIELD_META:
                        ref_fid_universes[fid] = pref_univ
            for aux_fid in v_fids:
                if aux_fid in AUX_PV1_FIELD_META and aux_fid not in ref_fields:
                    ref_fields[aux_fid] = dict(AUX_PV1_FIELD_META[aux_fid])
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
    skipped = rep.get("skipped") or []
    skipped_ids = {p["parent"] for p in skipped}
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
            reconciled_path = raw_path.with_name(raw_path.name.replace("_raw.json", "_reconciled.json"))
            data = json.loads((reconciled_path if reconciled_path.is_file() else raw_path).read_text(encoding="utf-8"))
        except Exception:
            continue
        for item in (data.get("collected") or []):
            par = item.get("parent_data") or {}
            pid = par.get("id")
            if pid in skipped_ids:
                continue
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
        "skipped_parents": len(skipped),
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


def _pair_seed_name(universe: str, dataset: str, fid_a: str, fid_b: str) -> str:
    pair_key = f"{fid_a}__{fid_b}"
    return f"{dataset}:PAIR:{pair_key}" if str(universe).upper() == "SMALL" else f"{str(universe).upper()}:{dataset}:PAIR:{pair_key}"


def _iter_dataset_pairs(
    entries: list[dict[str, Any]],
    *,
    max_pairs: int = 8,
    glb_basis: str = "active_theme",
) -> list[tuple[dict[str, Any], dict[str, Any], list[str]]]:
    """Select up to `max_pairs` intra-dataset field pairs with >=2 intersecting regions, prioritized by 4R/3R(USA)."""
    limit = max(0, int(max_pairs))
    if limit == 0 or len(entries) < 2:
        return []
    candidates_pairs: list[tuple[int, int, int, dict[str, Any], dict[str, Any], list[str]]] = []
    n = min(len(entries), 16)
    for i in range(n):
        ea = entries[i]
        regs_a = set((ea.get("coverages") or {}).keys())
        for j in range(i + 1, n):
            eb = entries[j]
            if str(ea.get("id") or "") == str(eb.get("id") or ""):
                continue
            inter = sorted(regs_a & set((eb.get("coverages") or {}).keys()))
            if len(inter) < 2:
                continue
            if glb_basis not in ("active_theme", "user_request") and "GLB" in inter:
                continue
            candidates_pairs.append((_region_priority_tier(inter), i, j, ea, eb, inter))
    candidates_pairs.sort(key=lambda item: (item[0], item[1], item[2]))
    return [(ea, eb, inter) for _, _, _, ea, eb, inter in candidates_pairs[:limit]]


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
                "SELECT p.seed, p.fingerprint, p.verdict FROM parents p JOIN batches b ON p.batch=b.id WHERE b.state!='REJECTED'"
            ).fetchall()
            for seed, fp, verdict in rows:
                if fp:
                    prior_fps.add(str(fp))
                if seed:
                    rounds = 6 if verdict == REGION_MISMATCH_SKIPPED else 1
                    prior_rounds[str(seed)] = prior_rounds.get(str(seed), 0) + rounds
        finally:
            conn.close()
    return prior_fps, prior_rounds


def _load_seed_rounds(db: Any) -> dict[str, int]:
    rows = db.execute(
        "SELECT seed, CASE WHEN sum(verdict=?) > 0 THEN 6 ELSE count(*) END "
        "FROM parents WHERE parent IS NOT NULL GROUP BY seed", (REGION_MISMATCH_SKIPPED,)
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
    max_pairs_per_dataset: int = 0,
    max_pair_rounds: int = 2,
    glb_basis: str = "active_theme",
    parents_per_day: float = 800.0,
    proven_anchors_remaining: int = 0,
) -> dict[str, Any]:
    """Compute cached coverage & remaining exploration runway across configured universes."""
    nonempty_ds = 0
    total_fields = 0
    eligible_parents = 0
    eligible_pair_parents = 0
    by_universe: dict[str, dict[str, int]] = {}
    for univ in _normalize_universes(universes):
        u_ds = 0
        u_fields = 0
        u_parents = 0
        u_pair_parents = 0
        prefix = f"{univ}:"
        for key, entries in field_cache.items():
            if not str(key).startswith(prefix) or not isinstance(entries, list) or not entries:
                continue
            ds = str(key)[len(prefix):]
            ds_eligible = False
            capped_entries = entries[: max(1, int(fields_per_dataset))]
            for ent in capped_entries:
                regs = sorted((ent.get("coverages") or {}).keys())
                if len(regs) < 2 or (glb_basis not in ("active_theme", "user_request") and "GLB" in regs):
                    continue
                ds_eligible = True
                u_fields += 1
                seed = _seed_name(univ, str(ent.get("dataset") or ds), str(ent["id"]))
                done = int(seed_rounds.get(seed, 0))
                if done < 6 and done < int(max_explore_rounds):
                    u_parents += int(max_explore_rounds) - done
            if int(max_pairs_per_dataset) > 0:
                for ea, eb, _ in _iter_dataset_pairs(
                    capped_entries,
                    max_pairs=int(max_pairs_per_dataset),
                    glb_basis=glb_basis,
                ):
                    pseed = _pair_seed_name(univ, str(ea.get("dataset") or ds), str(ea["id"]), str(eb["id"]))
                    pdone = int(seed_rounds.get(pseed, 0))
                    if pdone < 6 and pdone < int(max_pair_rounds):
                        u_pair_parents += int(max_pair_rounds) - pdone
            if ds_eligible:
                u_ds += 1
        nonempty_ds += u_ds
        total_fields += u_fields
        eligible_parents += u_parents
        eligible_pair_parents += u_pair_parents
        by_universe[univ] = {
            "nonempty_datasets": u_ds,
            "verified_fields": u_fields,
            "eligible_exploration_parents": u_parents,
            "eligible_pair_parents": u_pair_parents,
        }
    total_eligible = eligible_parents + eligible_pair_parents + max(0, int(proven_anchors_remaining))
    return {
        "cached_datasets_nonempty": nonempty_ds,
        "cached_verified_fields": total_fields,
        "eligible_exploration_parents": eligible_parents + eligible_pair_parents,
        "eligible_single_parents": eligible_parents,
        "eligible_pair_parents": eligible_pair_parents,
        "proven_anchors_remaining": max(0, int(proven_anchors_remaining)),
        "parents_per_day_target": float(parents_per_day),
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
    max_pairs_per_dataset: int = 0,
    max_pair_rounds: int = 2,
    parents_per_day: float = 800.0,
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
                    max_pairs_per_dataset=max_pairs_per_dataset,
                    max_pair_rounds=max_pair_rounds,
                    glb_basis=glb_basis,
                    parents_per_day=parents_per_day,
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
        max_pairs_per_dataset=max_pairs_per_dataset,
        max_pair_rounds=max_pair_rounds,
        glb_basis=glb_basis,
        parents_per_day=parents_per_day,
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
    max_pairs_per_dataset: int = 0,
    max_pair_rounds: int = 2,
    max_refinements_per_batch: int = 4,
    day_budget: int = 4600,
    daily_cap: int = 4800,
    daily_reserve: int = 200,
    glb_basis: str = "active_theme",
    exclude_categories: tuple[str, ...] | list[str] | str | None = (),
    priority_categories: tuple[str, ...] | list[str] | str | None = (),
    lit_pyramids_path: Path | None = None,
    scan_chunk: int = 12,
    min_exploration_clusters: int = 24,
    now_utc: datetime | None = None,
    sleep_fn: Any = time.sleep,
) -> Path:
    """Build or replenish daemon_snapshot.json with Tier-0 0-FAIL anchors + refinements + WDS exploration."""
    cursor_path = live_dir / CURSOR_FILENAME
    cache_path = live_dir / CACHE_FILENAME
    snap_path = live_dir / SNAPSHOT_FILENAME

    excl_cats = _normalize_categories(exclude_categories)
    prio_cats = _normalize_categories(priority_categories)
    resolved_lit_path = Path(lit_pyramids_path) if lit_pyramids_path is not None else (live_dir / LIT_PYRAMIDS_FILENAME)
    lit_by_region = load_lit_pyramids(resolved_lit_path)
    use_cat_prio = bool(prio_cats or lit_by_region)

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
        exclude_categories=excl_cats,
        lit_by_region=lit_by_region,
        priority_categories=prio_cats,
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
    ordered_anchors: list[tuple[int, int, int, int, dict[str, Any]]] = []
    for a_idx, anc in enumerate(anchors):
        anc_fmap = dict(anc.get("fields") or {})
        anc_regs = list(anc.get("regions") or [])
        anc_cat = _resolve_primary_category(anc_fmap)
        is_excl, lit_bucket, prio_idx, unlit_cnt = _category_lit_status(
            anc_cat,
            anc_regs,
            exclude_categories=excl_cats,
            lit_by_region=lit_by_region,
            priority_categories=prio_cats,
        )
        if is_excl:
            continue
        ordered_anchors.append((lit_bucket if use_cat_prio else 0, prio_idx if use_cat_prio else 0, -unlit_cnt if use_cat_prio else 0, a_idx, anc))
    ordered_anchors.sort(key=lambda item: (item[0], item[1], item[2], item[3]))
    for _, _, _, _, anc in ordered_anchors:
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
    raw_dataset_order = [
        ds for ds in (wds_priors.get("ranked_datasets") or list(DEFAULT_DATASETS))
        if ds not in excluded_ds
    ]
    global_excl_cats = set(excl_cats) | lit_by_region.get("ALL", set())
    dataset_order: list[str] = []
    for ds in raw_dataset_order:
        cat_hint = _infer_dataset_category_hint(ds, dataset_meta, field_cache)
        if cat_hint and cat_hint in global_excl_cats:
            continue
        dataset_order.append(ds)
    if prio_cats:
        ranked_ds: list[tuple[int, int, str]] = []
        for idx, ds in enumerate(dataset_order):
            cat_hint = _infer_dataset_category_hint(ds, dataset_meta, field_cache)
            prio = prio_cats.index(cat_hint) if cat_hint in prio_cats else len(prio_cats)
            ranked_ds.append((prio, idx, ds))
        ranked_ds.sort(key=lambda item: (item[0], item[1]))
        dataset_order = [ds for _, _, ds in ranked_ds]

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
            staged: list[tuple[tuple[Any, ...], list[dict[str, Any]], str, dict[str, Any], str, list[str]]] = []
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

                capped_entries = entries[: max(1, int(fields_per_dataset))]
                for f_idx, ent in enumerate(capped_entries):
                    regs = sorted(ent.get("coverages") or {})
                    if len(regs) < 2 or (glb_basis not in ("active_theme", "user_request") and "GLB" in regs):
                        continue
                    is_excl_ent, lit_bucket, prio_idx, unlit_cnt = _category_lit_status(
                        str(ent.get("category") or ""),
                        regs,
                        exclude_categories=excl_cats,
                        lit_by_region=lit_by_region,
                        priority_categories=prio_cats,
                    )
                    if is_excl_ent:
                        continue
                    fid = str(ent["id"])
                    if fid in reserved_fid_universes and reserved_fid_universes[fid] != cur_univ:
                        continue
                    seed = _seed_name(cur_univ, str(ent["dataset"]), fid)
                    rounds_done = int(seed_rounds.get(seed, 0))
                    if seed in sealed or rounds_done >= int(max_explore_rounds):
                        continue

                    inner = wrap_field_inner(fid, ent["type"], rounds_done + f_idx)
                    base_tpl = (d_pos + f_idx * 3 + rounds_done * 7 + cur_tpl_offset) % len(DEFAULT_TEMPLATES)
                    chosen_expr: str | None = None
                    chosen_used: list[str] = []
                    allowed_fids = {fid} | set(AUX_PV1_FIELD_META)
                    for step in range(len(DEFAULT_TEMPLATES)):
                        tpl = DEFAULT_TEMPLATES[(base_tpl + step) % len(DEFAULT_TEMPLATES)]
                        expr = tpl.format(x=inner)
                        vrep = validator.validate(expr, cand_settings)
                        if not (vrep.valid and fid in vrep.fields_used and set(vrep.fields_used) <= allowed_fids):
                            continue
                        if vrep.payload_fingerprint in tested_fps:
                            continue
                        chosen_expr = expr
                        chosen_used = list(vrep.fields_used)
                        break
                    if chosen_expr is None:
                        continue
                    reg_tier = _region_priority_tier(regs)
                    sort_key = (
                        (lit_bucket, prio_idx, -unlit_cnt, rounds_done, reg_tier, 0, f_idx, d_pos)
                        if use_cat_prio
                        else (rounds_done, reg_tier, 0, f_idx, d_pos)
                    )
                    staged.append((sort_key, [ent], chosen_expr, dict(cand_settings), seed, chosen_used))

                if int(max_pairs_per_dataset) > 0:
                    for p_idx, (ea, eb, inter_regs) in enumerate(
                        _iter_dataset_pairs(
                            capped_entries,
                            max_pairs=int(max_pairs_per_dataset),
                            glb_basis=glb_basis,
                        )
                    ):
                        is_excl_pair, plit_bucket, pprio_idx, punlit_cnt = _category_lit_status(
                            str(ea.get("category") or ""),
                            inter_regs,
                            exclude_categories=excl_cats,
                            lit_by_region=lit_by_region,
                            priority_categories=prio_cats,
                        )
                        if is_excl_pair:
                            continue
                        fid_a = str(ea["id"])
                        fid_b = str(eb["id"])
                        if (fid_a in reserved_fid_universes and reserved_fid_universes[fid_a] != cur_univ) or (
                            fid_b in reserved_fid_universes and reserved_fid_universes[fid_b] != cur_univ
                        ):
                            continue
                        pseed = _pair_seed_name(cur_univ, str(ea["dataset"]), fid_a, fid_b)
                        prounds = int(seed_rounds.get(pseed, 0))
                        if pseed in sealed or prounds >= int(max_pair_rounds):
                            continue
                        inner_a = wrap_field_inner(fid_a, ea["type"], prounds + p_idx)
                        inner_b = wrap_field_inner(fid_b, eb["type"], prounds + p_idx + 1)
                        base_ptpl = (d_pos + p_idx * 3 + prounds * 5 + cur_tpl_offset) % len(PAIR_TEMPLATES)
                        chosen_pexpr: str | None = None
                        chosen_pused: list[str] = []
                        allowed_pfids = {fid_a, fid_b} | set(AUX_PV1_FIELD_META)
                        for step in range(len(PAIR_TEMPLATES)):
                            ptpl = PAIR_TEMPLATES[(base_ptpl + step) % len(PAIR_TEMPLATES)]
                            pexpr = ptpl.format(a=inner_a, b=inner_b)
                            vrep = validator.validate(pexpr, cand_settings)
                            if not (
                                vrep.valid
                                and fid_a in vrep.fields_used
                                and fid_b in vrep.fields_used
                                and set(vrep.fields_used) <= allowed_pfids
                            ):
                                continue
                            if vrep.payload_fingerprint in tested_fps:
                                continue
                            chosen_pexpr = pexpr
                            chosen_pused = list(vrep.fields_used)
                            break
                        if chosen_pexpr is None:
                            continue
                        preg_tier = _region_priority_tier(inter_regs)
                        psort_key = (
                            (plit_bucket, pprio_idx, -punlit_cnt, prounds, preg_tier, 1, p_idx, d_pos)
                            if use_cat_prio
                            else (prounds, preg_tier, 1, p_idx, d_pos)
                        )
                        staged.append((psort_key, [ea, eb], chosen_pexpr, dict(cand_settings), pseed, chosen_pused))

            staged.sort(key=lambda item: item[0])
            exp_list: list[dict[str, Any]] = []
            f_meta: dict[str, dict[str, Any]] = dict(priority_fields)
            clusters: set[str] = set()
            max_emit = max(48, int(min_exploration_clusters) * 2)
            for _, ent_list, chosen_expr, cand_settings, seed, chosen_used in staged:
                if len(exp_list) >= max_emit and len(clusters) >= int(min_exploration_clusters):
                    break
                for ent in ent_list:
                    fid = str(ent["id"])
                    if fid not in f_meta:
                        f_meta[fid] = {
                            "dataset": ent["dataset"],
                            "category": ent["category"],
                            "regions": sorted(ent.get("coverages") or {}),
                            "coverages": {k: round(v, 4) for k, v in sorted((ent["coverages"] or {}).items())},
                            "type": ent["type"],
                        }
                for aux_fid in chosen_used:
                    if aux_fid in AUX_PV1_FIELD_META and aux_fid not in f_meta:
                        f_meta[aux_fid] = dict(AUX_PV1_FIELD_META[aux_fid])
                cluster_ds = str(ent_list[0]["dataset"])
                exp_list.append({
                    "seed": seed,
                    "cluster": cluster_ds,
                    "type": "REGION_AGNOSTIC",
                    "expression": chosen_expr,
                    "settings": cand_settings,
                })
                clusters.add(cluster_ds)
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
    max_pairs_per_dataset: int = 0,
    max_pair_rounds: int = 2,
    parents_per_day: float = 800.0,
    max_refinements_per_batch: int = 4,
    max_concurrency: int = 3,
    max_child_slots: int = 6,
    poll_interval_sec: float = 3.0,
    poll_timeout_sec: float = 2400.0,
    day_budget: int = 4600,
    daily_cap: int = 4800,
    daily_reserve: int = 200,
    route8_daily_sim_budget: int = DEFAULT_ROUTE8_DAILY_SIM_BUDGET,
    exclude_categories: tuple[str, ...] | list[str] | str | None = (),
    priority_categories: tuple[str, ...] | list[str] | str | None = DEFAULT_PRIORITY_CATEGORIES,
    lit_pyramids_path: Path | None = None,
    orchestrator_path: Path | None = None,
    orchestrator_handback_fn: Any = None,
    glb_basis: str = "active_theme",
    check_systemd: bool = True,
    route7_check_fn: Any = check_route7_inactive,
    auto_handback_route7: bool = False,
    route7_handback_fn: Any = handback_to_route7,
    runtime_dir: Path | None = None,
    max_cycles: int | None = None,
    idle_sleep_sec: float = 30.0,
    quota_sleep_sec: float = 300.0,
    halt_sleep_sec: float = 60.0,
    net_retry_sleep_sec: float = 15.0,
    sleep_fn: Any = time.sleep,
    clock_fn: Any = time.monotonic,
) -> dict[str, Any]:
    """Run isolated continuous Route 8 loop until stopped, paused, daily budget handed back, or max_cycles."""
    live_dir = runtime_dir or LIVE_RUNTIME
    live_dir.mkdir(parents=True, exist_ok=True)
    wds_priors = load_wds_arc_priors(wds_priors_path)
    univ_tuple = _normalize_universes(universes, universe)
    prior_tuple = _normalize_prior_experiments(prior_experiments)
    excl_cats = _normalize_categories(exclude_categories)
    prio_cats = _normalize_categories(priority_categories)
    read_control(live_dir)

    def _run_daily_budget_handback(ny_day_val: str, usage: dict[str, Any], rep_obj: dict[str, Any], cycle_num: int) -> dict[str, Any]:
        reason = f"daily_budget_{int(route8_daily_sim_budget)}_handback_route7"
        write_control(
            paused=True,
            reason=reason,
            handback_ny_day=ny_day_val,
            runtime_dir=live_dir,
        )
        sync_daily_budget_state(ny_day_val, usage.get("platform_activity"), live_dir, handback_ny_day=ny_day_val)
        if orchestrator_handback_fn is not None:
            ok_hb, hb_detail = orchestrator_handback_fn(ny_day_val, usage)
        elif route7_handback_fn is not handback_to_route7:
            ok_hb, hb_detail = route7_handback_fn()
        else:
            ok_hb, hb_detail = invoke_orchestrator_handback(
                experiment=experiment,
                ny_day=ny_day_val,
                live_dir=live_dir,
                orchestrator_path=orchestrator_path,
                check_systemd=check_systemd,
            )
        metrics = _summarize_metrics(rep_obj, live_dir, experiment)
        hb_payload = {
            "experiment": experiment,
            "status": "HANDBACK_TO_ROUTE7" if ok_hb else "HANDBACK_FAILED",
            "reason": reason,
            "handback_ny_day": ny_day_val,
            "cycle": cycle_num,
            "ledger_state": rep_obj["state"],
            "ny_day": ny_day_val,
            "route8_daily_budget": int(route8_daily_sim_budget),
            "route8_daily_used": usage["route8_used"],
            "route8_day_start_activity": usage["start_activity"],
            "route8_ledger_actual_today": usage["ledger_actual"],
            "route8_platform_delta_today": usage["platform_delta"],
            "handback_ok": bool(ok_hb),
            "handback_units": list(hb_detail),
            **metrics,
        }
        write_heartbeat(hb_payload, live_dir)
        print(
            f"[ARC-DAEMON] cycle={cycle_num} daily_budget={route8_daily_sim_budget} used={usage['route8_used']} "
            f"-> handback_to_route7 ok={ok_hb} detail={hb_detail}",
            flush=True,
        )
        return hb_payload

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
                    "alert": f"ROUTE8_{cur['state']}_NO_AUTO_HANDBACK",
                    "cycle": cycles,
                    "ledger_state": cur["state"],
                    "last_batch": cur.get("last"),
                    **metrics,
                }
                write_heartbeat(last_hb, live_dir)
                print(f"[ARC-DAEMON] cycle={cycles} halted ledger_state={cur['state']} (no auto handback)", flush=True)
                if max_cycles is None or cycles < int(max_cycles):
                    sleep_fn(halt_sleep_sec)
                continue

        try:
            ny_day = datetime.now(timezone.utc).astimezone(NY_TZ).date().isoformat()
            used_today = query_daily_activity(client, ny_day)
            remaining = max(0, int(daily_cap) - used_today - int(daily_reserve))
            if int(route8_daily_sim_budget) > 0:
                with closing(open_ledger(experiment)) as db:
                    initialize(db)
                    cur_pre = report(db)
                    usage_pre = compute_route8_daily_usage(db, ny_day, used_today, live_dir)
                if cur_pre["state"] == "READY" and usage_pre["route8_used"] >= int(route8_daily_sim_budget):
                    return _run_daily_budget_handback(ny_day, usage_pre, cur_pre, cycles)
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
                    max_pairs_per_dataset=max_pairs_per_dataset,
                    max_pair_rounds=max_pair_rounds,
                    max_refinements_per_batch=max_refinements_per_batch,
                    day_budget=day_budget,
                    daily_cap=daily_cap,
                    daily_reserve=daily_reserve,
                    glb_basis=glb_basis,
                    exclude_categories=excl_cats,
                    priority_categories=prio_cats,
                    lit_pyramids_path=lit_pyramids_path,
                    sleep_fn=sleep_fn,
                )

            if auto_handback_route7:
                snap_obj = json.loads(snap_path.read_text(encoding="utf-8"))
                with closing(open_ledger(experiment)) as db:
                    initialize(db)
                    cur_after_snap = report(db)
                    tested_in_db = {
                        str(r[0])
                        for r in db.execute(
                            "SELECT p.fingerprint FROM parents p JOIN batches b ON p.batch=b.id WHERE b.state!='REJECTED'"
                        ).fetchall()
                    }
                    sealed_now = set(cur_after_snap.get("sealed_seeds") or [])
                prior_fps_chk, _ = _load_prior_experiments_state(prior_tuple)
                all_excl = tested_in_db | prior_fps_chk
                valid_cands = [c for c in validate_candidates(snap_obj) if c.seed not in sealed_now]
                can_form_batch = bool(select_batch(valid_cands, 6, all_excl))
                if not can_form_batch and cur_after_snap["state"] == "READY":
                    write_control(paused=True, reason="exhausted_handback_to_route7", runtime_dir=live_dir)
                    ok_hb, hb_units = (
                        route7_handback_fn(check_systemd=check_systemd)
                        if route7_handback_fn is handback_to_route7
                        else route7_handback_fn()
                    )
                    metrics = _summarize_metrics(cur_after_snap, live_dir, experiment)
                    last_hb = {
                        "experiment": experiment,
                        "status": "HANDBACK_TO_ROUTE7" if ok_hb else "HANDBACK_FAILED",
                        "cycle": cycles,
                        "ledger_state": cur_after_snap["state"],
                        "handback_ok": bool(ok_hb),
                        "handback_units": list(hb_units),
                        **metrics,
                    }
                    write_heartbeat(last_hb, live_dir)
                    print(
                        f"[ARC-DAEMON] cycle={cycles} exhausted -> handback_to_route7 ok={ok_hb} units={hb_units}",
                        flush=True,
                    )
                    return last_hb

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
                max_pairs_per_dataset=max_pairs_per_dataset,
                max_pair_rounds=max_pair_rounds,
                glb_basis=glb_basis,
                parents_per_day=parents_per_day,
                proven_anchors_remaining=anc_rem,
            )
            after_used = summary.get("platform_ny_activity_after")
            usage_after: dict[str, Any] | None = None
            if int(route8_daily_sim_budget) > 0:
                with closing(open_ledger(experiment)) as db:
                    initialize(db)
                    usage_after = compute_route8_daily_usage(db, ny_day, after_used, live_dir)
                if rep["state"] == "READY" and usage_after["route8_used"] >= int(route8_daily_sim_budget):
                    return _run_daily_budget_handback(ny_day, usage_after, rep, cycles)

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
                "route8_daily_budget": int(route8_daily_sim_budget) if int(route8_daily_sim_budget) > 0 else None,
                "route8_daily_used": usage_after["route8_used"] if usage_after else None,
                "route8_day_start_activity": usage_after["start_activity"] if usage_after else None,
                "last_batch": rep.get("last"),
                **runway,
                **metrics,
            }
            if rep["state"] != "READY":
                last_hb["alert"] = f"ROUTE8_{rep['state']}_NO_AUTO_HANDBACK"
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
