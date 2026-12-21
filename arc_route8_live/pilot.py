"""Sequential 1-outer-slot Route 8 live pilot driving arc_route8.ledger."""
from __future__ import annotations

from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
import sys
import time
from typing import Any
from zoneinfo import ZoneInfo

import requests

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from arc_route8.ledger import initialize, open_ledger, replay, report
from arc_route8.planning import POOLS

from .client import ArcBrainClient
from .snapshot_builder import query_daily_activity

NY_TZ = ZoneInfo("America/New_York")
LIVE_RUNTIME = Path(__file__).resolve().parent / "runtime"
TERMINAL_STATUSES = frozenset({"COMPLETE", "WARNING", "ERROR", "FAIL", "FAILED", "CANCELLED"})
FAILED_STATUSES = frozenset({"ERROR", "FAIL", "FAILED", "CANCELLED"})
TRANSIENT_HTTP_STATUSES = frozenset({408, 500, 502, 503, 504})
OMITTABLE_DEFAULT_SETTINGS = {
    "simulationMode": "FULL",
    "maxPosition": "OFF",
    "visualization": False,
}
BASE_SHARPE_THRESHOLD = 1.58
BASE_FITNESS_THRESHOLD = 1.0
SEPARATE_OR_NONBLOCKING_CHECKS = frozenset({
    "LOW_SHARPE",
    "LOW_FITNESS",
    "LOW_2Y_SHARPE",
    "LOW_SUB_UNIVERSE_SHARPE",
    "SELF_CORRELATION",
    "PROD_CORRELATION",
    "REGULAR_SUBMISSION",
    "DATA_DIVERSITY",
    "MATCHES_COMPETITION",
    "MATCHES_PYRAMID",
    "MATCHES_THEMES",
})
HARD_OTHER_CHECKS = frozenset({
    "LOW_TURNOVER",
    "HIGH_TURNOVER",
    "CONCENTRATED_WEIGHT",
    "CLUSTER_TEST",
})


def _append_jsonl(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def _parse_retry_after(headers: Any, default: float = 15.0, *, low: float = 5.0, high: float = 120.0) -> float:
    if not headers:
        return default
    raw = headers.get("Retry-After") or headers.get("retry-after")
    if raw is None:
        return default
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return default
    return max(low, min(high, val))


def build_raa_payload(candidate: dict[str, Any]) -> dict[str, Any]:
    """Build BRAIN REGION_AGNOSTIC POST /simulations payload from recorded candidate."""
    s = candidate["settings"]
    return {
        "type": "REGION_AGNOSTIC",
        "settings": {
            "instrumentType": "EQUITY",
            "region": s["region"],
            "universe": s["universe"],
            "delay": int(s["delay"]),
            "decay": int(s["decay"]),
            "neutralization": s["neutralization"],
            "truncation": float(s["truncation"]),
            "pasteurization": "ON",
            "unitHandling": "VERIFY",
            "nanHandling": "OFF",
            "maxTrade": s.get("maxTrade", "ON"),
            "maxPosition": s.get("maxPosition", "OFF"),
            "language": "FASTEXPR",
            "visualization": False,
            "simulationMode": s.get("simulationMode", "FULL"),
        },
        "regular": str(candidate["expression"]).strip(),
    }


def _check_map(checks: list[dict[str, Any]] | None) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for chk in checks or []:
        if isinstance(chk, dict) and chk.get("name"):
            out[str(chk["name"])] = chk
    return out


def _norm_result(chk: dict[str, Any] | None, *, default: str = "PENDING") -> str:
    if not chk:
        return default
    res = str(chk.get("result") or default).upper()
    return res if res in ("PASS", "FAIL", "PENDING") else default


def _safe_finite_float(val: Any) -> float | None:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        return None
    out = float(val)
    return out if math.isfinite(out) else None


def _norm_expr(expr: Any) -> str:
    collapsed = re.sub(r"\s+", " ", str(expr or "").strip())
    return re.sub(r"\s*([(),=<>!?:/*+\-])\s*", r"\1", collapsed)


def _norm_corr(chk: dict[str, Any] | None) -> float | None:
    if not chk:
        return None
    val = _safe_finite_float(chk.get("value"))
    if val is not None and -1.0 <= val <= 1.0:
        return val
    return None


def _summarize_other(checks: list[dict[str, Any]] | None) -> str:
    if not checks:
        return "PENDING"
    seen_pending = False
    for chk in checks:
        if not isinstance(chk, dict):
            continue
        name = str(chk.get("name") or "")
        if name in SEPARATE_OR_NONBLOCKING_CHECKS:
            continue
        res = str(chk.get("result") or "").upper()
        if res == "WARNING":
            continue
        if res == "FAIL":
            return "FAIL"
        if res == "PENDING":
            seen_pending = True
    by_name = _check_map(checks)
    for req_name in HARD_OTHER_CHECKS:
        if req_name not in by_name:
            seen_pending = True
    return "PENDING" if seen_pending else "PASS"


def _settings_subset_match(
    recorded: dict[str, Any],
    actual: dict[str, Any],
    *,
    allow_missing_sim_mode: bool = False,
    allow_missing_defaults: bool = True,
) -> bool:
    for key, val in recorded.items():
        if key not in actual:
            if allow_missing_sim_mode and key == "simulationMode":
                continue
            if allow_missing_defaults and key in OMITTABLE_DEFAULT_SETTINGS and val == OMITTABLE_DEFAULT_SETTINGS[key]:
                continue
            return False
        act_val = actual.get(key)
        if key == "truncation":
            r_num = _safe_finite_float(val)
            a_num = _safe_finite_float(act_val)
            if r_num is not None and a_num is not None:
                if abs(r_num - a_num) < 1e-9:
                    continue
                return False
        if act_val != val:
            return False
    return True


def _write_inflight_checkpoint(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def _diagnose_receipts_for_ledger(
    pending_rows: list[dict[str, Any]],
    receipts: list[dict[str, Any]],
) -> list[str]:
    """Read-only pre-check mirroring arc_route8.ledger._collect to log exact rejection reasons."""
    errors: list[str] = []
    expected = {r["fingerprint"]: r for r in pending_rows}
    if len(receipts) != len(expected):
        errors.append(f"incomplete_batch: receipts={len(receipts)} expected={len(expected)}")
    child_ids: set[str] = set()
    for item in receipts:
        fp = str(item.get("fingerprint") or "")
        row = expected.pop(fp, None)
        if row is None:
            errors.append(f"unknown_or_duplicate_fp: {fp}")
            continue
        status = str(item.get("status", "COMPLETE"))
        if status in FAILED_STATUSES:
            charged = item.get("charged")
            if type(charged) is not int or not (0 <= charged <= len(row["regions"])):
                errors.append(f"{row.get('seed')}: invalid failed charged={charged}")
            continue
        if status != "COMPLETE":
            errors.append(f"{row.get('seed')}: non_terminal_status={status}")
            continue
        parent = item.get("parent") or {}
        if parent.get("expression") != row.get("expression"):
            errors.append(f"{row.get('seed')}: expression_mismatch")
        if parent.get("settings") != row.get("settings"):
            errors.append(f"{row.get('seed')}: settings_mismatch")
        pool = POOLS.get(str((row.get("settings") or {}).get("universe") or ""), {})
        got_regs: list[str] = []
        got_cids: list[str] = []
        for ch in (item.get("children") or []):
            ev = ch.get("evidence") or {}
            cid = str(ev.get("id") or "")
            reg = str(ev.get("region") or "")
            got_regs.append(reg)
            got_cids.append(cid)
            if not cid or cid in child_ids:
                errors.append(f"{row.get('seed')}: missing_or_dup_child_id={cid}")
            child_ids.add(cid)
            if pool.get(reg) != ch.get("universe"):
                errors.append(f"{row.get('seed')}: universe_mismatch reg={reg} got={ch.get('universe')} exp={pool.get(reg)}")
            if reg == "ASI":
                mt, mp = ch.get("maxTrade"), ch.get("maxPosition")
                if mt not in ("ON", "OFF") or mp not in (None, "ON", "OFF") or (mt == "ON") == (mp == "ON"):
                    errors.append(f"{row.get('seed')}: asi_constraint mt={mt} mp={mp}")
        if sorted(got_regs) != sorted(row.get("regions") or []):
            errors.append(f"{row.get('seed')}: regions_mismatch exp={sorted(row.get('regions') or [])} got={sorted(got_regs)}")
        if sorted(parent.get("children") or []) != sorted(got_cids):
            errors.append(f"{row.get('seed')}: child_id_set_mismatch")
    return errors


def normalize_batch_receipts(
    pending_rows: list[dict[str, Any]],
    collected_items: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Convert raw BRAIN parent/child simulation records into arc_route8 receipt dicts."""
    remaining_by_fp: dict[str, dict[str, Any]] = {row["fingerprint"]: row for row in pending_rows}
    remaining_by_expr: dict[str, list[dict[str, Any]]] = {}
    for row in pending_rows:
        remaining_by_expr.setdefault(_norm_expr(row["expression"]), []).append(row)

    receipts: list[dict[str, Any]] = []
    matched_fps: set[str] = set()

    def _consume_row(row: dict[str, Any]) -> None:
        fp_key = row["fingerprint"]
        remaining_by_fp.pop(fp_key, None)
        norm_k = _norm_expr(row["expression"])
        if norm_k in remaining_by_expr:
            remaining_by_expr[norm_k] = [r for r in remaining_by_expr[norm_k] if r["fingerprint"] != fp_key]

    for idx, item in enumerate(collected_items):
        sim = item["simulation_data"]
        sim_id = str(item["simulation_id"])
        sim_status = str(sim.get("status") or "COMPLETE").upper()
        parent_data = item.get("parent_data")
        child_datas = item.get("child_datas") or []

        raw_expr = str(
            sim.get("regular")
            or ((parent_data or {}).get("regular") or {}).get("code")
            or ""
        ).strip()
        norm_raw_expr = _norm_expr(raw_expr)
        raw_settings = {
            **(sim.get("settings") or {}),
            **((parent_data or {}).get("settings") or {}),
        }
        allow_missing_sim_mode = parent_data is None

        matched_row = None
        exp_fp = str(item.get("expected_fingerprint") or "")
        if exp_fp and exp_fp in remaining_by_fp:
            matched_row = remaining_by_fp[exp_fp]
            _consume_row(matched_row)
        if matched_row is None and norm_raw_expr and norm_raw_expr in remaining_by_expr:
            for cand in list(remaining_by_expr[norm_raw_expr]):
                if not raw_settings or _settings_subset_match(
                    cand["settings"],
                    raw_settings,
                    allow_missing_sim_mode=allow_missing_sim_mode,
                    allow_missing_defaults=True,
                ):
                    matched_row = cand
                    _consume_row(cand)
                    break
        if matched_row is None and not raw_expr and idx < len(pending_rows):
            candidate = pending_rows[idx]
            if candidate["fingerprint"] not in matched_fps:
                matched_row = candidate
                _consume_row(candidate)
        if matched_row is None:
            raise ValueError(f"Could not match simulation {sim_id} to a pending candidate")

        matched_fps.add(matched_row["fingerprint"])
        fp = matched_row["fingerprint"]

        if sim_status in FAILED_STATUSES:
            charged = int(item.get("charged") if isinstance(item.get("charged"), int) else 0)
            charged = max(0, min(charged, len(matched_row.get("regions") or ())))
            receipts.append({
                "fingerprint": fp,
                "simulation": sim_id,
                "status": sim_status,
                "charged": charged,
                "message": str(sim.get("message") or "")[:300],
            })
            continue

        if sim_status not in TERMINAL_STATUSES or not parent_data:
            raise ValueError(
                f"Simulation {sim_id} is non-terminal or missing parent_data (status={sim_status})"
            )

        parent_id = str(parent_data["id"])
        p_settings = parent_data.get("settings") or {}
        if not _settings_subset_match(matched_row["settings"], p_settings, allow_missing_defaults=True):
            raise ValueError(f"Parent {parent_id} settings differ from recorded candidate")

        p_expr = str(((parent_data.get("regular") or {}).get("code") or raw_expr)).strip()
        if p_expr and _norm_expr(p_expr) != _norm_expr(matched_row["expression"]):
            raise ValueError(f"Parent {parent_id} expression differs from recorded candidate")

        p_checks = _check_map(((parent_data.get("is") or {}).get("checks")))
        final_verdict = _norm_result(p_checks.get("REGULAR_SUBMISSION"), default="PENDING")

        norm_children: list[dict[str, Any]] = []
        qualified_children: list[dict[str, Any]] = []
        for cdata in child_datas:
            cis = cdata.get("is") or {}
            c_checks_list = cis.get("checks") or []
            c_checks = _check_map(c_checks_list)
            c_settings = cdata.get("settings") or {}
            sc_chk = c_checks.get("SELF_CORRELATION")
            pc_chk = c_checks.get("PROD_CORRELATION")
            sh = _safe_finite_float(cis.get("sharpe"))
            fit = _safe_finite_float(cis.get("fitness"))
            other_res = _summarize_other(c_checks_list)
            if sh is None or fit is None:
                sh = 0.0 if sh is None else sh
                fit = 0.0 if fit is None else fit
                other_res = "FAIL"
            margin = _safe_finite_float(cis.get("margin"))
            ladder_res = _norm_result(c_checks.get("LOW_2Y_SHARPE"), default="PENDING")
            subpool_res = _norm_result(c_checks.get("LOW_SUB_UNIVERSE_SHARPE"), default="PENDING")
            self_res = _norm_result(sc_chk, default="PENDING")
            prod_res = _norm_result(pc_chk, default="PENDING")
            reg = str(c_settings.get("region") or "")
            entry: dict[str, Any] = {
                "parent": cdata.get("parent"),
                "type": cdata.get("type"),
                "universe": c_settings.get("universe"),
                "evidence": {
                    "id": str(cdata["id"]),
                    "region": reg,
                    "sharpe": sh,
                    "fitness": fit,
                    "ladder": ladder_res,
                    "subpool": subpool_res,
                    "other": other_res,
                    "self_check": self_res,
                    "prod_check": prod_res,
                    "sc": _norm_corr(sc_chk),
                    "pc": _norm_corr(pc_chk),
                    "pool_corr": None,
                    "route7_corr": None,
                    "margin": margin,
                },
            }
            if reg == "ASI":
                entry["maxTrade"] = c_settings.get("maxTrade")
                entry["maxPosition"] = c_settings.get("maxPosition")
            norm_children.append(entry)

            base_pass = (
                sh >= BASE_SHARPE_THRESHOLD
                and fit >= BASE_FITNESS_THRESHOLD
                and ladder_res == "PASS"
                and subpool_res == "PASS"
                and other_res == "PASS"
            )
            asi_ok = (reg != "ASI") or (entry.get("maxTrade") == "ON")
            if base_pass and self_res == "PASS" and asi_ok:
                qualified_children.append(entry)

        included_ids: list[str] | None = None
        if final_verdict == "PASS":
            if len(qualified_children) >= 2 and not all(
                c["evidence"]["prod_check"] == "FAIL" for c in qualified_children
            ):
                included_ids = [c["evidence"]["id"] for c in qualified_children]
            else:
                # Never emit an inconsistent PASS/included list that trips ledger screening.
                final_verdict = "PENDING"

        parent_block: dict[str, Any] = {
            "id": parent_id,
            "type": parent_data.get("type"),
            "expression": str(matched_row["expression"]),
            "settings": dict(matched_row["settings"]),
            "final": final_verdict,
            "children": list(parent_data.get("children") or []),
        }
        if included_ids is not None:
            parent_block["included"] = included_ids

        receipts.append({
            "fingerprint": fp,
            "simulation": sim_id,
            "status": "COMPLETE",
            "parent": parent_block,
            "children": norm_children,
        })

    return receipts


def _load_pending_candidates(db: Any, batch_id: int) -> list[dict[str, Any]]:
    rows = db.execute(
        "SELECT position, seed, fingerprint, candidate FROM parents WHERE batch=? ORDER BY position",
        (batch_id,),
    ).fetchall()
    return [json.loads(r["candidate"]) for r in rows]


def _poll_batch_until_terminal(
    client: ArcBrainClient,
    db: Any,
    batch_id: int,
    location: str,
    *,
    timings_path: Path,
    diag_path: Path,
    poll_interval_sec: float,
    poll_timeout_sec: float,
    sleep_fn: Any,
    allow_children_ready: bool = True,
    max_transient_errors: int = 6,
) -> dict[str, Any] | None:
    started_mono = time.monotonic()
    accepted_utc = datetime.now(timezone.utc).isoformat()
    deadline = started_mono + poll_timeout_sec
    last_progress: float | None = None
    last_progress_mono = started_mono
    first_progress_sec: float | None = None
    max_progress_gap_sec = 0.0
    query_429_count = 0
    transient_err_count = 0

    while time.monotonic() < deadline:
        try:
            resp = client.get(location, timeout=30)
        except requests.RequestException as exc:
            transient_err_count += 1
            _append_jsonl(diag_path, {
                "at_utc": datetime.now(timezone.utc).isoformat(),
                "batch": batch_id,
                "stage": "poll_transient_exception",
                "attempt": transient_err_count,
                "error": f"RequestException: {type(exc).__name__}",
            })
            if transient_err_count <= int(max_transient_errors):
                wait_s = min(30.0, max(poll_interval_sec, 5.0 * transient_err_count))
                sleep_fn(min(wait_s, max(0.0, deadline - time.monotonic())))
                continue
            replay(db, {"event": "uncertain", "batch": batch_id})
            return None

        retry_hdr = resp.headers.get("Retry-After") or resp.headers.get("retry-after")
        if resp.status_code == 429:
            query_429_count += 1
            replay(db, {"event": "query_429", "batch": batch_id})
            wait_s = _parse_retry_after(resp.headers, default=max(poll_interval_sec, 15.0))
            _append_jsonl(diag_path, {
                "at_utc": datetime.now(timezone.utc).isoformat(),
                "batch": batch_id,
                "stage": "poll_429",
                "retry_after_sec": wait_s,
            })
            sleep_fn(min(wait_s, max(0.0, deadline - time.monotonic())))
            continue

        if resp.status_code in TRANSIENT_HTTP_STATUSES:
            transient_err_count += 1
            _append_jsonl(diag_path, {
                "at_utc": datetime.now(timezone.utc).isoformat(),
                "batch": batch_id,
                "stage": "poll_transient_http",
                "attempt": transient_err_count,
                "status_code": resp.status_code,
                "body": (resp.text or "")[:500],
            })
            if transient_err_count <= int(max_transient_errors):
                wait_s = min(30.0, max(poll_interval_sec, 5.0 * transient_err_count))
                sleep_fn(min(wait_s, max(0.0, deadline - time.monotonic())))
                continue
            replay(db, {"event": "uncertain", "batch": batch_id})
            return None

        if resp.status_code >= 400:
            _append_jsonl(diag_path, {
                "at_utc": datetime.now(timezone.utc).isoformat(),
                "batch": batch_id,
                "stage": "poll_http_error",
                "status_code": resp.status_code,
                "body": (resp.text or "")[:500],
            })
            replay(db, {"event": "uncertain", "batch": batch_id})
            return None

        try:
            data = resp.json() if (resp.text or "").strip() else {}
        except ValueError as exc:
            transient_err_count += 1
            _append_jsonl(diag_path, {
                "at_utc": datetime.now(timezone.utc).isoformat(),
                "batch": batch_id,
                "stage": "poll_json_error",
                "attempt": transient_err_count,
                "error": f"{type(exc).__name__}: {exc}",
            })
            if transient_err_count <= int(max_transient_errors):
                sleep_fn(min(10.0, max(0.0, deadline - time.monotonic())))
                continue
            replay(db, {"event": "uncertain", "batch": batch_id})
            return None

        transient_err_count = 0
        now_mono = time.monotonic()
        prog = data.get("progress")
        if isinstance(prog, (int, float)):
            prog_f = float(prog)
            if first_progress_sec is None and prog_f > 0:
                first_progress_sec = round(now_mono - started_mono, 2)
            if last_progress is None or prog_f != last_progress:
                gap = now_mono - last_progress_mono
                if gap > max_progress_gap_sec:
                    max_progress_gap_sec = gap
                last_progress = prog_f
                last_progress_mono = now_mono
                replay(db, {"event": "progress", "batch": batch_id})

        status = str(data.get("status") or "").upper()
        is_done = status in TERMINAL_STATUSES or (allow_children_ready and bool(data.get("children")))
        if is_done:
            completed_mono = time.monotonic()
            _append_jsonl(timings_path, {
                "batch": batch_id,
                "accepted_at_utc": accepted_utc,
                "completed_at_utc": datetime.now(timezone.utc).isoformat(),
                "total_sec": round(completed_mono - started_mono, 2),
                "first_progress_sec": first_progress_sec,
                "max_progress_gap_sec": round(max_progress_gap_sec, 2),
                "query_429_count": query_429_count,
                "terminal_status": status or "CHILDREN_READY",
            })
            return data

        if retry_hdr is not None:
            wait_s = max(poll_interval_sec, _parse_retry_after(resp.headers, default=poll_interval_sec, high=60.0))
        else:
            wait_s = poll_interval_sec
        sleep_fn(min(wait_s, max(0.0, deadline - time.monotonic())))

    _append_jsonl(diag_path, {
        "at_utc": datetime.now(timezone.utc).isoformat(),
        "batch": batch_id,
        "stage": "poll_timeout",
        "elapsed_sec": round(time.monotonic() - started_mono, 2),
    })
    replay(db, {"event": "uncertain", "batch": batch_id})
    return None


def _get_json_with_429(
    client: ArcBrainClient,
    path: str,
    *,
    sleep_fn: Any = time.sleep,
    max_retries: int = 5,
) -> dict[str, Any]:
    last_err: str = ""
    for attempt in range(max_retries + 1):
        try:
            resp = client.get(path, timeout=30)
        except requests.RequestException as exc:
            last_err = f"{type(exc).__name__}: {exc}"
            if attempt < max_retries:
                sleep_fn(min(30.0, 3.0 * (attempt + 1)))
                continue
            raise RuntimeError(f"GET {path} failed after retries: {last_err}") from exc
        if resp.status_code == 200:
            try:
                return dict(resp.json())
            except ValueError as exc:
                last_err = f"{type(exc).__name__}: {exc}"
                if attempt < max_retries:
                    sleep_fn(min(30.0, 3.0 * (attempt + 1)))
                    continue
                raise RuntimeError(f"GET {path} invalid JSON after retries: {last_err}") from exc
        if resp.status_code == 429 and attempt < max_retries:
            sleep_fn(_parse_retry_after(resp.headers, default=10.0))
            continue
        if resp.status_code in TRANSIENT_HTTP_STATUSES and attempt < max_retries:
            sleep_fn(min(30.0, 4.0 * (attempt + 1)))
            continue
        raise RuntimeError(f"GET {path} returned HTTP {resp.status_code}")
    raise RuntimeError(f"GET {path} exhausted retries: {last_err}")


def _fetch_single_item_tree(
    client: ArcBrainClient,
    loc_data: dict[str, Any],
    location: str,
    *,
    expected_fingerprint: str | None = None,
    sleep_fn: Any = time.sleep,
) -> dict[str, Any]:
    """Fetch parent/child alpha payloads for a single-object REGION_AGNOSTIC simulation."""
    sim_id = str(loc_data.get("id") or location.rstrip("/").split("/")[-1])
    parent_id = loc_data.get("alpha")
    parent_data = None
    child_datas: list[dict[str, Any]] = []
    if parent_id:
        parent_data = _get_json_with_429(client, f"/alphas/{parent_id}", sleep_fn=sleep_fn)
        for cid in (parent_data.get("children") or []):
            child_datas.append(_get_json_with_429(client, f"/alphas/{cid}", sleep_fn=sleep_fn))
    out: dict[str, Any] = {
        "simulation_id": sim_id,
        "simulation_data": loc_data,
        "parent_data": parent_data,
        "child_datas": child_datas,
    }
    if expected_fingerprint:
        out["expected_fingerprint"] = str(expected_fingerprint)
    return out


def _fetch_batch_tree(client: ArcBrainClient, location_data: dict[str, Any], *, sleep_fn: Any = time.sleep) -> list[dict[str, Any]]:
    child_sim_ids = location_data.get("children") or []
    if not child_sim_ids and location_data.get("id"):
        child_sim_ids = [location_data["id"]]

    collected: list[dict[str, Any]] = []
    for sim_id in child_sim_ids:
        sim_data = _get_json_with_429(client, f"/simulations/{sim_id}", sleep_fn=sleep_fn)
        collected.append(_fetch_single_item_tree(client, sim_data, f"/simulations/{sim_id}", sleep_fn=sleep_fn))
    return collected


def _run_serial_batch(
    client: ArcBrainClient,
    db: Any,
    batch_id: int,
    pending_rows: list[dict[str, Any]],
    *,
    timings_path: Path,
    diag_path: Path,
    poll_interval_sec: float,
    poll_timeout_sec: float,
    sleep_fn: Any,
) -> tuple[str, list[dict[str, Any]] | None]:
    """Execute a logical ARC batch one single-object REGION_AGNOSTIC simulation at a time.

    Returns ("COMPLETE", collected), ("CAPACITY_REJECTED", None), or ("HALT", None).
    """
    collected: list[dict[str, Any]] = []
    batch_accepted = False

    for p_idx, row in enumerate(pending_rows):
        payload = build_raa_payload(row)
        location: str | None = None
        max_429_retries = 2 if not batch_accepted else 5

        for attempt in range(max_429_retries + 1):
            try:
                post_resp = client.post("/simulations", json=payload, timeout=45)
            except requests.RequestException as exc:
                _append_jsonl(diag_path, {
                    "at_utc": datetime.now(timezone.utc).isoformat(),
                    "batch": batch_id,
                    "parent_index": p_idx,
                    "seed": row.get("seed"),
                    "stage": "post_exception",
                    "error": f"RequestException: {type(exc).__name__}",
                })
                replay(db, {"event": "uncertain", "batch": batch_id})
                return "HALT", None

            if post_resp.status_code == 429:
                wait_s = _parse_retry_after(post_resp.headers, default=15.0)
                _append_jsonl(diag_path, {
                    "at_utc": datetime.now(timezone.utc).isoformat(),
                    "batch": batch_id,
                    "parent_index": p_idx,
                    "seed": row.get("seed"),
                    "stage": "post_429",
                    "attempt": attempt + 1,
                    "retry_after_sec": wait_s,
                    "body": (post_resp.text or "")[:500],
                })
                sleep_fn(wait_s)
                if attempt < max_429_retries:
                    continue
                if not batch_accepted:
                    replay(db, {
                        "event": "capacity_rejected",
                        "batch": batch_id,
                        "confirmed_unaccepted": True,
                    })
                    return "CAPACITY_REJECTED", None
                replay(db, {"event": "uncertain", "batch": batch_id})
                return "HALT", None

            if post_resp.status_code in (400, 403):
                _append_jsonl(diag_path, {
                    "at_utc": datetime.now(timezone.utc).isoformat(),
                    "batch": batch_id,
                    "parent_index": p_idx,
                    "seed": row.get("seed"),
                    "stage": "post_rejected",
                    "status_code": post_resp.status_code,
                    "body": (post_resp.text or "")[:1000],
                })
                if batch_accepted:
                    replay(db, {"event": "uncertain", "batch": batch_id})
                raise RuntimeError(
                    f"POST /simulations rejected with HTTP {post_resp.status_code}: {(post_resp.text or '')[:300]}"
                )

            if post_resp.status_code not in (200, 201):
                _append_jsonl(diag_path, {
                    "at_utc": datetime.now(timezone.utc).isoformat(),
                    "batch": batch_id,
                    "parent_index": p_idx,
                    "seed": row.get("seed"),
                    "stage": "post_unexpected_http",
                    "status_code": post_resp.status_code,
                    "body": (post_resp.text or "")[:500],
                })
                replay(db, {"event": "uncertain", "batch": batch_id})
                return "HALT", None

            location = post_resp.headers.get("Location") or post_resp.headers.get("location")
            if not location:
                _append_jsonl(diag_path, {
                    "at_utc": datetime.now(timezone.utc).isoformat(),
                    "batch": batch_id,
                    "parent_index": p_idx,
                    "seed": row.get("seed"),
                    "stage": "post_missing_location",
                })
                replay(db, {"event": "uncertain", "batch": batch_id})
                return "HALT", None
            break

        assert location is not None
        if not batch_accepted:
            replay(db, {"event": "accepted", "batch": batch_id, "location": location})
            batch_accepted = True
        else:
            replay(db, {"event": "progress", "batch": batch_id})

        loc_data = _poll_batch_until_terminal(
            client,
            db,
            batch_id,
            location,
            timings_path=timings_path,
            diag_path=diag_path,
            poll_interval_sec=poll_interval_sec,
            poll_timeout_sec=poll_timeout_sec,
            sleep_fn=sleep_fn,
            allow_children_ready=False,
        )
        if loc_data is None:
            return "HALT", None

        try:
            collected.append(
                _fetch_single_item_tree(
                    client,
                    loc_data,
                    location,
                    expected_fingerprint=row["fingerprint"],
                    sleep_fn=sleep_fn,
                )
            )
        except Exception as exc:
            _append_jsonl(diag_path, {
                "at_utc": datetime.now(timezone.utc).isoformat(),
                "batch": batch_id,
                "parent_index": p_idx,
                "seed": row.get("seed"),
                "stage": "fetch_tree_error",
                "error": f"{type(exc).__name__}: {exc}",
            })
            replay(db, {"event": "uncertain", "batch": batch_id})
            return "HALT", None

    return "COMPLETE", collected


def _run_concurrent_batch(
    client: ArcBrainClient,
    db: Any,
    batch_id: int,
    pending_rows: list[dict[str, Any]],
    *,
    max_concurrency: int = 3,
    max_child_slots: int = 6,
    timings_path: Path,
    diag_path: Path,
    inflight_path: Path | None = None,
    poll_interval_sec: float,
    poll_timeout_sec: float,
    sleep_fn: Any,
    clock_fn: Any = time.monotonic,
    max_transient_errors: int = 6,
) -> tuple[str, list[dict[str, Any]] | None]:
    """Execute a logical ARC batch using single-thread bounded concurrent single-object dispatch."""
    if not 1 <= int(max_concurrency) <= 4:
        raise ValueError("max_concurrency must be between 1 and 4")
    if not 2 <= int(max_child_slots) <= 10:
        raise ValueError("max_child_slots must be between 2 and 10")

    queue: list[tuple[int, dict[str, Any], int]] = [
        (i, row, max(1, len(row.get("regions") or ())))
        for i, row in enumerate(pending_rows)
    ]
    in_flight: list[dict[str, Any]] = []
    collected_by_idx: dict[int, dict[str, Any]] = {}
    accepted_locations: dict[str, dict[str, Any]] = {}
    effective_concurrency = int(max_concurrency)
    effective_child_slots = int(max_child_slots)
    dispatch_cooldown_until = 0.0
    empty_429_retries = 0
    batch_accepted = False

    def _save_inflight() -> None:
        if inflight_path is None:
            return
        _write_inflight_checkpoint(
            inflight_path,
            {
                "batch": batch_id,
                "updated_at_utc": datetime.now(timezone.utc).isoformat(),
                "accepted_locations": accepted_locations,
                "collected_indices": sorted(collected_by_idx),
            },
        )

    while queue or in_flight:
        while queue:
            now = clock_fn()
            if now < dispatch_cooldown_until:
                break
            if len(in_flight) >= effective_concurrency:
                break
            used_slots = sum(item["child_cost"] for item in in_flight)
            if not in_flight:
                chosen_q_pos = 0
            else:
                chosen_q_pos = None
                for q_pos, (_, _, q_cost) in enumerate(queue):
                    if used_slots + q_cost <= effective_child_slots:
                        chosen_q_pos = q_pos
                        break
                if chosen_q_pos is None:
                    break

            next_idx, next_row, next_cost = queue.pop(chosen_q_pos)
            payload = build_raa_payload(next_row)
            try:
                post_resp = client.post("/simulations", json=payload, timeout=45)
            except requests.RequestException as exc:
                _append_jsonl(diag_path, {
                    "at_utc": datetime.now(timezone.utc).isoformat(),
                    "batch": batch_id,
                    "parent_index": next_idx,
                    "seed": next_row.get("seed"),
                    "stage": "post_exception",
                    "error": f"RequestException: {type(exc).__name__}",
                })
                replay(db, {"event": "uncertain", "batch": batch_id})
                return "HALT", None

            if post_resp.status_code == 429:
                wait_s = _parse_retry_after(post_resp.headers, default=15.0)
                if in_flight:
                    queue.insert(0, (next_idx, next_row, next_cost))
                    effective_concurrency = max(1, len(in_flight))
                    effective_child_slots = max(4, sum(item["child_cost"] for item in in_flight))
                    dispatch_cooldown_until = clock_fn() + wait_s
                    _append_jsonl(diag_path, {
                        "at_utc": datetime.now(timezone.utc).isoformat(),
                        "batch": batch_id,
                        "parent_index": next_idx,
                        "seed": next_row.get("seed"),
                        "stage": "post_429_throttle",
                        "in_flight": len(in_flight),
                        "effective_concurrency": effective_concurrency,
                        "effective_child_slots": effective_child_slots,
                        "retry_after_sec": wait_s,
                        "body": (post_resp.text or "")[:500],
                    })
                    break

                empty_429_retries += 1
                _append_jsonl(diag_path, {
                    "at_utc": datetime.now(timezone.utc).isoformat(),
                    "batch": batch_id,
                    "parent_index": next_idx,
                    "seed": next_row.get("seed"),
                    "stage": "post_429",
                    "attempt": empty_429_retries,
                    "retry_after_sec": wait_s,
                    "body": (post_resp.text or "")[:500],
                })
                max_empty_retries = 2 if not batch_accepted else 5
                if empty_429_retries <= max_empty_retries:
                    queue.insert(0, (next_idx, next_row, next_cost))
                    sleep_fn(wait_s)
                    dispatch_cooldown_until = clock_fn()
                    break
                if not batch_accepted:
                    replay(db, {
                        "event": "capacity_rejected",
                        "batch": batch_id,
                        "confirmed_unaccepted": True,
                    })
                    return "CAPACITY_REJECTED", None
                replay(db, {"event": "uncertain", "batch": batch_id})
                return "HALT", None

            empty_429_retries = 0
            if post_resp.status_code in (400, 403):
                _append_jsonl(diag_path, {
                    "at_utc": datetime.now(timezone.utc).isoformat(),
                    "batch": batch_id,
                    "parent_index": next_idx,
                    "seed": next_row.get("seed"),
                    "stage": "post_rejected",
                    "status_code": post_resp.status_code,
                    "body": (post_resp.text or "")[:1000],
                })
                if batch_accepted:
                    replay(db, {"event": "uncertain", "batch": batch_id})
                raise RuntimeError(
                    f"POST /simulations rejected with HTTP {post_resp.status_code}: {(post_resp.text or '')[:300]}"
                )

            if post_resp.status_code not in (200, 201):
                _append_jsonl(diag_path, {
                    "at_utc": datetime.now(timezone.utc).isoformat(),
                    "batch": batch_id,
                    "parent_index": next_idx,
                    "seed": next_row.get("seed"),
                    "stage": "post_unexpected_http",
                    "status_code": post_resp.status_code,
                    "body": (post_resp.text or "")[:500],
                })
                replay(db, {"event": "uncertain", "batch": batch_id})
                return "HALT", None

            location = post_resp.headers.get("Location") or post_resp.headers.get("location")
            if not location:
                _append_jsonl(diag_path, {
                    "at_utc": datetime.now(timezone.utc).isoformat(),
                    "batch": batch_id,
                    "parent_index": next_idx,
                    "seed": next_row.get("seed"),
                    "stage": "post_missing_location",
                })
                replay(db, {"event": "uncertain", "batch": batch_id})
                return "HALT", None

            if not batch_accepted:
                replay(db, {"event": "accepted", "batch": batch_id, "location": location})
                batch_accepted = True
            else:
                replay(db, {"event": "progress", "batch": batch_id})

            started = clock_fn()
            accepted_locations[str(next_idx)] = {
                "fingerprint": next_row["fingerprint"],
                "seed": next_row.get("seed"),
                "location": location,
            }
            _save_inflight()
            in_flight.append({
                "p_idx": next_idx,
                "row": next_row,
                "child_cost": next_cost,
                "location": location,
                "started_mono": started,
                "accepted_utc": datetime.now(timezone.utc).isoformat(),
                "deadline": started + poll_timeout_sec,
                "next_poll_at": started + min(2.0, poll_interval_sec),
                "last_progress": None,
                "last_progress_mono": started,
                "first_progress_sec": None,
                "max_progress_gap_sec": 0.0,
                "query_429_count": 0,
                "transient_err_count": 0,
            })

        if not in_flight:
            now = clock_fn()
            if queue and dispatch_cooldown_until > now:
                sleep_fn(dispatch_cooldown_until - now)
            continue

        now = clock_fn()
        next_wake = min(item["next_poll_at"] for item in in_flight)
        if queue and len(in_flight) < effective_concurrency:
            used_slots = sum(item["child_cost"] for item in in_flight)
            if any(used_slots + q_cost <= effective_child_slots for _, _, q_cost in queue) and dispatch_cooldown_until > now:
                next_wake = min(next_wake, dispatch_cooldown_until)
        if next_wake > now:
            sleep_fn(next_wake - now)

        completed_pos: int | None = None
        for pos, item in enumerate(in_flight):
            now_mono = clock_fn()
            if now_mono < item["next_poll_at"]:
                continue
            if now_mono >= item["deadline"]:
                _append_jsonl(diag_path, {
                    "at_utc": datetime.now(timezone.utc).isoformat(),
                    "batch": batch_id,
                    "parent_index": item["p_idx"],
                    "seed": item["row"].get("seed"),
                    "stage": "poll_timeout",
                    "elapsed_sec": round(now_mono - item["started_mono"], 2),
                })
                replay(db, {"event": "uncertain", "batch": batch_id})
                return "HALT", None

            try:
                resp = client.get(item["location"], timeout=30)
            except requests.RequestException as exc:
                item["transient_err_count"] += 1
                _append_jsonl(diag_path, {
                    "at_utc": datetime.now(timezone.utc).isoformat(),
                    "batch": batch_id,
                    "parent_index": item["p_idx"],
                    "seed": item["row"].get("seed"),
                    "stage": "poll_transient_exception",
                    "attempt": item["transient_err_count"],
                    "error": f"RequestException: {type(exc).__name__}",
                })
                if item["transient_err_count"] <= int(max_transient_errors):
                    wait_s = min(30.0, max(poll_interval_sec, 5.0 * item["transient_err_count"]))
                    item["next_poll_at"] = min(item["deadline"], clock_fn() + wait_s)
                    continue
                replay(db, {"event": "uncertain", "batch": batch_id})
                return "HALT", None

            if resp.status_code == 429:
                item["query_429_count"] += 1
                replay(db, {"event": "query_429", "batch": batch_id})
                wait_s = _parse_retry_after(resp.headers, default=max(poll_interval_sec, 15.0))
                _append_jsonl(diag_path, {
                    "at_utc": datetime.now(timezone.utc).isoformat(),
                    "batch": batch_id,
                    "parent_index": item["p_idx"],
                    "seed": item["row"].get("seed"),
                    "stage": "poll_429",
                    "retry_after_sec": wait_s,
                })
                item["next_poll_at"] = min(item["deadline"], clock_fn() + wait_s)
                continue

            if resp.status_code in TRANSIENT_HTTP_STATUSES:
                item["transient_err_count"] += 1
                _append_jsonl(diag_path, {
                    "at_utc": datetime.now(timezone.utc).isoformat(),
                    "batch": batch_id,
                    "parent_index": item["p_idx"],
                    "seed": item["row"].get("seed"),
                    "stage": "poll_transient_http",
                    "attempt": item["transient_err_count"],
                    "status_code": resp.status_code,
                    "body": (resp.text or "")[:500],
                })
                if item["transient_err_count"] <= int(max_transient_errors):
                    wait_s = min(30.0, max(poll_interval_sec, 5.0 * item["transient_err_count"]))
                    item["next_poll_at"] = min(item["deadline"], clock_fn() + wait_s)
                    continue
                replay(db, {"event": "uncertain", "batch": batch_id})
                return "HALT", None

            if resp.status_code >= 400:
                _append_jsonl(diag_path, {
                    "at_utc": datetime.now(timezone.utc).isoformat(),
                    "batch": batch_id,
                    "parent_index": item["p_idx"],
                    "seed": item["row"].get("seed"),
                    "stage": "poll_http_error",
                    "status_code": resp.status_code,
                    "body": (resp.text or "")[:500],
                })
                replay(db, {"event": "uncertain", "batch": batch_id})
                return "HALT", None

            try:
                data = resp.json() if (resp.text or "").strip() else {}
            except ValueError as exc:
                item["transient_err_count"] += 1
                _append_jsonl(diag_path, {
                    "at_utc": datetime.now(timezone.utc).isoformat(),
                    "batch": batch_id,
                    "parent_index": item["p_idx"],
                    "seed": item["row"].get("seed"),
                    "stage": "poll_json_error",
                    "attempt": item["transient_err_count"],
                    "error": f"{type(exc).__name__}: {exc}",
                })
                if item["transient_err_count"] <= int(max_transient_errors):
                    item["next_poll_at"] = min(item["deadline"], clock_fn() + 5.0)
                    continue
                replay(db, {"event": "uncertain", "batch": batch_id})
                return "HALT", None

            item["transient_err_count"] = 0
            now_mono = clock_fn()
            prog = data.get("progress")
            if isinstance(prog, (int, float)):
                prog_f = float(prog)
                if item["first_progress_sec"] is None and prog_f > 0:
                    item["first_progress_sec"] = round(now_mono - item["started_mono"], 2)
                if item["last_progress"] is None or prog_f != item["last_progress"]:
                    gap = now_mono - item["last_progress_mono"]
                    if gap > item["max_progress_gap_sec"]:
                        item["max_progress_gap_sec"] = gap
                    item["last_progress"] = prog_f
                    item["last_progress_mono"] = now_mono
                    replay(db, {"event": "progress", "batch": batch_id})

            status = str(data.get("status") or "").upper()
            if status in TERMINAL_STATUSES:
                completed_mono = clock_fn()
                elapsed_s = round(completed_mono - item["started_mono"], 2)
                term_status = status
                _append_jsonl(timings_path, {
                    "batch": batch_id,
                    "parent_index": item["p_idx"],
                    "seed": item["row"].get("seed"),
                    "accepted_at_utc": item["accepted_utc"],
                    "completed_at_utc": datetime.now(timezone.utc).isoformat(),
                    "total_sec": elapsed_s,
                    "first_progress_sec": item["first_progress_sec"],
                    "max_progress_gap_sec": round(item["max_progress_gap_sec"], 2),
                    "query_429_count": item["query_429_count"],
                    "terminal_status": term_status,
                })
                print(
                    f"[ARC] batch={batch_id} seed={item['row'].get('seed')} status={term_status} sec={elapsed_s}",
                    flush=True,
                )
                try:
                    collected_by_idx[item["p_idx"]] = _fetch_single_item_tree(
                        client,
                        data,
                        item["location"],
                        expected_fingerprint=item["row"]["fingerprint"],
                        sleep_fn=sleep_fn,
                    )
                except Exception as exc:
                    _save_inflight()
                    _append_jsonl(diag_path, {
                        "at_utc": datetime.now(timezone.utc).isoformat(),
                        "batch": batch_id,
                        "parent_index": item["p_idx"],
                        "seed": item["row"].get("seed"),
                        "stage": "fetch_tree_error",
                        "error": f"{type(exc).__name__}: {exc}",
                    })
                    replay(db, {"event": "uncertain", "batch": batch_id})
                    return "HALT", None
                _save_inflight()
                completed_pos = pos
                break

            retry_hdr = resp.headers.get("Retry-After") or resp.headers.get("retry-after")
            if retry_hdr is not None:
                wait_s = max(poll_interval_sec, _parse_retry_after(resp.headers, default=poll_interval_sec, high=60.0))
            else:
                wait_s = poll_interval_sec
            item["next_poll_at"] = min(item["deadline"], now_mono + wait_s)

        if completed_pos is not None:
            in_flight.pop(completed_pos)

    return "COMPLETE", [collected_by_idx[i] for i in range(len(pending_rows))]


def run_pilot(
    experiment: str,
    snapshot_path: Path,
    client: ArcBrainClient,
    *,
    batches: int = 2,
    dispatch_mode: str = "concurrent",
    max_concurrency: int = 3,
    max_child_slots: int = 6,
    poll_interval_sec: float = 3.0,
    poll_timeout_sec: float = 2400.0,
    runtime_dir: Path | None = None,
    sleep_fn: Any = time.sleep,
    clock_fn: Any = time.monotonic,
) -> dict[str, Any]:
    """Run up to `batches` sequential 1-outer-slot ARC batches."""
    if not 1 <= int(batches) <= 3:
        raise ValueError("Pilot batches must be between 1 and 3")
    if dispatch_mode not in ("concurrent", "serial", "array"):
        raise ValueError("dispatch_mode must be 'concurrent', 'serial', or 'array'")

    live_dir = runtime_dir or LIVE_RUNTIME
    live_dir.mkdir(parents=True, exist_ok=True)
    diag_path = live_dir / f"{experiment}_diag.jsonl"
    timings_path = live_dir / f"{experiment}_timings.jsonl"
    summary_path = live_dir / f"{experiment}_summary.json"

    snapshot = json.loads(Path(snapshot_path).read_text(encoding="utf-8"))
    db = open_ledger(experiment)
    try:
        initialize(db)
        completed_target = 0
        post_attempts = 0
        max_post_attempts = int(batches) + 4

        while completed_target < int(batches) and post_attempts < max_post_attempts:
            cur = report(db)
            if cur["state"] != "READY":
                break

            ny_day = datetime.now(timezone.utc).astimezone(NY_TZ).date().isoformat()
            used_today = query_daily_activity(client, ny_day)
            snapshot["remaining"] = max(0, 5000 - used_today - 200)

            post_attempts += 1
            status = replay(db, {"event": "prepare", "snapshot": snapshot})
            batch_id = int(status["last"]["id"])
            pending_rows = _load_pending_candidates(db, batch_id)

            if dispatch_mode == "concurrent":
                inflight_path = live_dir / f"{experiment}_batch{batch_id}_inflight.json"
                outcome, collected = _run_concurrent_batch(
                    client,
                    db,
                    batch_id,
                    pending_rows,
                    max_concurrency=max_concurrency,
                    max_child_slots=max_child_slots,
                    timings_path=timings_path,
                    diag_path=diag_path,
                    inflight_path=inflight_path,
                    poll_interval_sec=poll_interval_sec,
                    poll_timeout_sec=poll_timeout_sec,
                    sleep_fn=sleep_fn,
                    clock_fn=clock_fn,
                )
                if outcome == "CAPACITY_REJECTED":
                    if report(db)["state"] != "READY":
                        break
                    continue
                if outcome != "COMPLETE" or collected is None:
                    break
                loc_dump = {
                    "mode": "concurrent",
                    "max_concurrency": int(max_concurrency),
                    "max_child_slots": int(max_child_slots),
                    "count": len(collected),
                }
            elif dispatch_mode == "serial":
                outcome, collected = _run_serial_batch(
                    client,
                    db,
                    batch_id,
                    pending_rows,
                    timings_path=timings_path,
                    diag_path=diag_path,
                    poll_interval_sec=poll_interval_sec,
                    poll_timeout_sec=poll_timeout_sec,
                    sleep_fn=sleep_fn,
                )
                if outcome == "CAPACITY_REJECTED":
                    if report(db)["state"] != "READY":
                        break
                    continue
                if outcome != "COMPLETE" or collected is None:
                    break
                loc_dump = {"mode": "serial", "count": len(collected)}
            else:
                payloads = [build_raa_payload(row) for row in pending_rows]
                try:
                    post_resp = client.post("/simulations", json=payloads, timeout=45)
                except requests.RequestException as exc:
                    _append_jsonl(diag_path, {
                        "at_utc": datetime.now(timezone.utc).isoformat(),
                        "batch": batch_id,
                        "stage": "post_exception",
                        "error": f"RequestException: {type(exc).__name__}",
                    })
                    status = replay(db, {"event": "uncertain", "batch": batch_id})
                    break

                if post_resp.status_code == 429:
                    wait_s = _parse_retry_after(post_resp.headers, default=15.0)
                    _append_jsonl(diag_path, {
                        "at_utc": datetime.now(timezone.utc).isoformat(),
                        "batch": batch_id,
                        "stage": "post_429",
                        "size": len(payloads),
                        "retry_after_sec": wait_s,
                        "body": (post_resp.text or "")[:500],
                    })
                    sleep_fn(wait_s)
                    status = replay(db, {
                        "event": "capacity_rejected",
                        "batch": batch_id,
                        "confirmed_unaccepted": True,
                    })
                    if status["state"] != "READY":
                        break
                    continue

                if post_resp.status_code in (400, 403):
                    _append_jsonl(diag_path, {
                        "at_utc": datetime.now(timezone.utc).isoformat(),
                        "batch": batch_id,
                        "stage": "post_rejected",
                        "status_code": post_resp.status_code,
                        "size": len(payloads),
                        "body": (post_resp.text or "")[:1000],
                    })
                    raise RuntimeError(
                        f"POST /simulations rejected with HTTP {post_resp.status_code}: {(post_resp.text or '')[:300]}"
                    )

                if post_resp.status_code not in (200, 201):
                    _append_jsonl(diag_path, {
                        "at_utc": datetime.now(timezone.utc).isoformat(),
                        "batch": batch_id,
                        "stage": "post_unexpected_http",
                        "status_code": post_resp.status_code,
                        "body": (post_resp.text or "")[:500],
                    })
                    status = replay(db, {"event": "uncertain", "batch": batch_id})
                    break

                location = post_resp.headers.get("Location") or post_resp.headers.get("location")
                if not location:
                    _append_jsonl(diag_path, {
                        "at_utc": datetime.now(timezone.utc).isoformat(),
                        "batch": batch_id,
                        "stage": "post_missing_location",
                    })
                    status = replay(db, {"event": "uncertain", "batch": batch_id})
                    break

                status = replay(db, {"event": "accepted", "batch": batch_id, "location": location})
                loc_data = _poll_batch_until_terminal(
                    client,
                    db,
                    batch_id,
                    location,
                    timings_path=timings_path,
                    diag_path=diag_path,
                    poll_interval_sec=poll_interval_sec,
                    poll_timeout_sec=poll_timeout_sec,
                    sleep_fn=sleep_fn,
                )
                if loc_data is None:
                    break
                loc_dump = loc_data
                try:
                    collected = _fetch_batch_tree(client, loc_data, sleep_fn=sleep_fn)
                except Exception as exc:
                    _append_jsonl(diag_path, {
                        "at_utc": datetime.now(timezone.utc).isoformat(),
                        "batch": batch_id,
                        "stage": "fetch_batch_tree_error",
                        "error": f"{type(exc).__name__}: {exc}",
                    })
                    replay(db, {"event": "uncertain", "batch": batch_id})
                    break

            raw_path = live_dir / f"{experiment}_batch{batch_id}_raw.json"
            raw_path.write_text(
                json.dumps({"location_data": loc_dump, "collected": collected}, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

            try:
                receipts = normalize_batch_receipts(pending_rows, collected)
            except Exception as exc:
                _append_jsonl(diag_path, {
                    "at_utc": datetime.now(timezone.utc).isoformat(),
                    "batch": batch_id,
                    "stage": "normalize_error",
                    "error": f"{type(exc).__name__}: {exc}",
                    "raw_path": str(raw_path),
                })
                replay(db, {"event": "uncertain", "batch": batch_id})
                raise

            precheck_errors = _diagnose_receipts_for_ledger(pending_rows, receipts)
            status = replay(db, {"event": "complete", "batch": batch_id, "receipts": receipts})
            if status["state"] == "UNCERTAIN":
                _append_jsonl(diag_path, {
                    "at_utc": datetime.now(timezone.utc).isoformat(),
                    "batch": batch_id,
                    "stage": "ledger_collect_rejected",
                    "raw_path": str(raw_path),
                    "precheck_errors": precheck_errors,
                })
                if dispatch_mode == "concurrent" and precheck_errors and all(": regions_mismatch " in error for error in precheck_errors):
                    try:
                        reconcile_batch(experiment, batch_id=batch_id, client=client,
                                        runtime_dir=live_dir, sleep_fn=sleep_fn, allow_terminal_region_skip=True)
                    except (RuntimeError, requests.RequestException) as exc:
                        _append_jsonl(diag_path, {
                            "at_utc": datetime.now(timezone.utc).isoformat(),
                            "batch": batch_id,
                            "stage": "reconcile_readonly_failed",
                            "error": f"{type(exc).__name__}: {exc}",
                        })
                        replay(db, {"event": "reconcile", "batch": batch_id, "receipts": []})
                    status = report(db)
                if status["state"] != "READY":
                    break
            print(
                f"[ARC] batch={batch_id} state={status['state']} actual={(status.get('last') or {}).get('actual')} parents={len(status.get('parents') or [])}",
                flush=True,
            )
            completed_target += 1

        final_report = report(db)
        try:
            ny_day = datetime.now(timezone.utc).astimezone(NY_TZ).date().isoformat()
            platform_used = query_daily_activity(client, ny_day)
        except Exception:
            platform_used = None

        summary = {
            "updated_at_utc": datetime.now(timezone.utc).isoformat(),
            "experiment": experiment,
            "platform_ny_activity_after": platform_used,
            "ledger": final_report,
        }
        summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        return summary
    finally:
        db.close()


def reconcile_batch(
    experiment: str,
    *,
    batch_id: int | None = None,
    client: ArcBrainClient | None = None,
    runtime_dir: Path | None = None,
    sleep_fn: Any = time.sleep,
    allow_terminal_region_skip: bool = False,
) -> dict[str, Any]:
    """Perform the single allowed read-only reconciliation on an UNCERTAIN/INTENT batch (never POSTs)."""
    live_dir = runtime_dir or LIVE_RUNTIME
    diag_path = live_dir / f"{experiment}_diag.jsonl"
    db = open_ledger(experiment)
    try:
        initialize(db)
        cur = report(db)
        last = cur.get("last")
        if not last:
            raise ValueError(f"Experiment {experiment} has no batches")
        target_id = int(batch_id if batch_id is not None else last["id"])
        target = db.execute("SELECT state,reconciled FROM batches WHERE id=?", (target_id,)).fetchone()
        if not target or target["state"] not in ("INTENT", "UNCERTAIN") or target["reconciled"]:
            raise ValueError(f"Batch {target_id} is not eligible for reconciliation")
        pending_rows = _load_pending_candidates(db, target_id)
        raw_path = live_dir / f"{experiment}_batch{target_id}_raw.json"
        inflight_path = live_dir / f"{experiment}_batch{target_id}_inflight.json"

        collected: list[dict[str, Any]] | None = None
        source = "none"
        raw_items = []
        if raw_path.is_file():
            raw_obj = json.loads(raw_path.read_text(encoding="utf-8"))
            if isinstance(raw_obj.get("collected"), list):
                raw_items = list(raw_obj["collected"])
        # An existing raw receipt may be the reason reconciliation is needed.
        if inflight_path.is_file() and client is not None:
            inf = json.loads(inflight_path.read_text(encoding="utf-8"))
            locs = inf.get("accepted_locations") or {}
            if len(locs) == len(pending_rows):
                collected = []
                terminal_simulations = {
                    item["simulation_id"]: item["simulation_data"] for item in raw_items
                    if item["simulation_data"].get("status") in TERMINAL_STATUSES
                }
                for idx in range(len(pending_rows)):
                    entry = locs[str(idx)]
                    loc = str(entry["location"])
                    # A completed simulation URL can expire while its alpha still exists.
                    sim_data = terminal_simulations.get(loc.rstrip("/").split("/")[-1])
                    if sim_data is None:
                        sim_data = _get_json_with_429(client, loc, sleep_fn=sleep_fn)
                    collected.append(
                        _fetch_single_item_tree(
                            client,
                            sim_data,
                            loc,
                            expected_fingerprint=str(entry.get("fingerprint") or pending_rows[idx]["fingerprint"]),
                            sleep_fn=sleep_fn,
                        )
                    )
                source = str(inflight_path)
        if collected is None and raw_items:
            collected = raw_items
            source = str(raw_path)

        receipts: list[dict[str, Any]] = []
        precheck_errors: list[str] = []
        if collected is not None:
            try:
                receipts = normalize_batch_receipts(pending_rows, collected)
                precheck_errors = _diagnose_receipts_for_ledger(pending_rows, receipts)
            except Exception as exc:
                precheck_errors = [f"normalize_error: {type(exc).__name__}: {exc}"]
                receipts = []
        else:
            precheck_errors = ["no_complete_raw_or_inflight_evidence"]

        if allow_terminal_region_skip and source == str(inflight_path) and collected is not None:
            expected_by_fp = {row["fingerprint"]: row["regions"] for row in pending_rows}
            verified_terminal = {
                item["expected_fingerprint"] for item in collected
                if item["simulation_data"].get("status") == "COMPLETE"
                and item["simulation_data"].get("alpha") == (item.get("parent_data") or {}).get("id")
            }
            for receipt in receipts:
                fp = receipt["fingerprint"]
                if fp not in verified_terminal:
                    continue
                observed = sorted(ch["evidence"]["region"] for ch in receipt["children"])
                expected = expected_by_fp[fp]
                if observed != expected:
                    receipt["verified_region_mismatch"] = {"expected_regions": expected, "observed_regions": observed}

        after = replay(db, {"event": "reconcile", "batch": target_id, "receipts": receipts,
                            "allow_terminal_region_skip": allow_terminal_region_skip})
        if after["state"] == "READY" and source == str(inflight_path) and raw_path.is_file():
            (live_dir / f"{experiment}_batch{target_id}_reconciled.json").write_text(
                json.dumps({"collected": collected}, ensure_ascii=False, indent=2), encoding="utf-8",
            )
        _append_jsonl(diag_path, {
            "at_utc": datetime.now(timezone.utc).isoformat(),
            "batch": target_id,
            "stage": "reconcile_readonly",
            "source": source,
            "state_after": after["state"],
            "precheck_errors": precheck_errors,
            "skipped_parents": after.get("skipped", []),
        })
        return {
            "experiment": experiment,
            "batch": target_id,
            "source": source,
            "state_after": after["state"],
            "precheck_errors": precheck_errors,
            "last_batch": after.get("last"),
        }
    finally:
        db.close()
