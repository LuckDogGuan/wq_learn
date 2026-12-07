"""Configurable, observable rolling PC harvester with structured debug logging & ETA tracking.

All runtime tuning parameters (max_slots, per_alpha_timeout_sec, poll_interval_sec,
check_fallback_interval_sec, throttle_429_sleep_sec, progress_log_interval_sec, etc.)
can be adjusted either in `wq_research_v2/config/pc_harvester_config.json` or via CLI flags.
Progress & ETA are printed periodically inside the program itself and persisted to both
a debug log file and a JSON status file — no external cron polling required.
"""
from __future__ import annotations

import argparse
import json
import logging
import math
import os
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CONFIG_PATH = REPO_ROOT / "wq_research_v2" / "config" / "pc_harvester_config.json"
CST = timezone(timedelta(hours=8))


@dataclass
class PCHarvesterConfig:
    max_slots: int = 1
    per_alpha_timeout_sec: int = 900
    retry_timeout_sec: int = 1800
    poll_interval_sec: float = 15.0
    slot_stagger_sec: float = 2.0
    between_poll_sleep_sec: float = 1.5
    check_fallback_interval_sec: float = 0.0
    verify_check_on_pass: bool = False
    throttle_429_sleep_sec: float = 30.0
    network_error_sleep_sec: float = 8.0
    progress_log_interval_sec: float = 120.0
    max_count: int = 110
    auto_patch_on_pass: bool = True
    auto_patch_every_n: int = 4
    log_every_poll_debug: bool = True
    data_dir: str = "data/route1_eur_top1200"
    cache_filename: str = "pc_results_all_133_0fail_20261204.json"
    status_filename: str = "pc_harvester_status.json"
    log_filename: str = "pc_harvester_debug.log"
    timeouts_filename: str = "pc_harvester_timeouts.json"
    priority_ids: tuple[str, ...] = ()

    @classmethod
    def from_json(cls, path: Path) -> "PCHarvesterConfig":
        raw = json.loads(path.read_text(encoding="utf-8"))
        valid = {k: v for k, v in raw.items() if k in cls.__dataclass_fields__}
        return cls(**valid)

    def resolved_data_dir(self, repo_root: Path = REPO_ROOT) -> Path:
        p = Path(self.data_dir)
        return p if p.is_absolute() else (repo_root / p)


def compute_eta_snapshot(
    *,
    cfg: PCHarvesterConfig,
    active_map: dict[str, float],
    q_idx: int,
    total_q: int,
    resolved_new: int,
    pass_new: int,
    timed_out: int,
    resolve_durations: list[float],
    t_global: float,
    now_ts: float | None = None,
) -> dict[str, Any]:
    now = now_ts if now_ts is not None else time.time()
    rem = max(0, total_q - q_idx + len(active_map))
    avg_s = (sum(resolve_durations) / len(resolve_durations)) if resolve_durations else 240.0
    eff_slots = max(1, int(cfg.max_slots))
    est_rem_min = round((rem * avg_s) / (60.0 * eff_slots), 1)
    est_finish_cst = datetime.fromtimestamp(now + est_rem_min * 60.0, tz=CST).strftime("%Y-%m-%d %H:%M:%S CST")
    return {
        "updated_at_cst": datetime.fromtimestamp(now, tz=CST).strftime("%Y-%m-%d %H:%M:%S CST"),
        "max_slots": cfg.max_slots,
        "per_alpha_timeout_sec": cfg.per_alpha_timeout_sec,
        "poll_interval_sec": cfg.poll_interval_sec,
        "active_alphas": {k: round(now - v, 1) for k, v in active_map.items()},
        "queue_index": q_idx,
        "queue_total": total_q,
        "remaining_alphas": rem,
        "resolved_this_run": resolved_new,
        "clean_pc_pass_this_run": pass_new,
        "timed_out_this_run": timed_out,
        "avg_sec_per_resolved": round(avg_s, 1),
        "est_remaining_minutes": est_rem_min,
        "est_finish_cst": est_finish_cst,
        "elapsed_total_minutes": round((now - t_global) / 60.0, 1),
    }


def setup_logger(log_path: Path) -> logging.Logger:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("wq_pc_harvester")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    fh = logging.FileHandler(log_path, encoding="utf-8")
    fh.setFormatter(fmt)
    logger.addHandler(sh)
    logger.addHandler(fh)
    return logger


def load_pending_queue(
    data_dir: Path,
    cache_file: Path,
    priority_ids: tuple[str, ...] | list[str] = (),
) -> list[str]:
    pool_path = data_dir / "eur_top1200_categorized_pool_20261204.json"
    master_path = data_dir / "stage4_master_pending_pc_20261204_0815.json"
    pool = json.loads(pool_path.read_text(encoding="utf-8"))
    master = json.loads(master_path.read_text(encoding="utf-8")) if master_path.exists() else {}
    results = json.loads(cache_file.read_text(encoding="utf-8")) if cache_file.exists() else {}

    ordered: list[str] = []
    seen: set[str] = set()

    def add(aid: str | None) -> None:
        if aid and aid not in seen and results.get(aid, {}).get("pc") is None:
            seen.add(aid)
            ordered.append(aid)

    for aid in priority_ids:
        add(aid)

    # Strictly prefer <=2-category (pyramid_effective_eligible) pending-PC alphas from catalog
    rest = []
    for grp in pool.get("by_pyramid", {}).values():
        for r in grp.get("zero_fail", []):
            if r.get("tier") == "TIER_C_0FAIL_SC_PASS_PENDING_PC" and r.get("pyramid_effective_eligible", True):
                rest.append(r)
    for r in sorted(rest, key=lambda x: (-x["margin_bp"], -x["sharpe"])):
        add(r.get("alpha_id"))
    return ordered


def safe_get(bs: Any, ep: str, logger: logging.Logger, sleep_sec: float = 8.0, timeout: int = 25):
    try:
        r = bs.request("GET", ep, timeout=timeout)
        if r.status_code == 401:
            logger.warning("HTTP 401 on %s -> refreshing auth", ep)
            bs.authenticate()
            r = bs.request("GET", ep, timeout=timeout)
        return r
    except Exception as e:
        logger.warning("GET %s error %s: %s -> sleep %.1fs & re-auth", ep, type(e).__name__, e, sleep_sec)
        time.sleep(sleep_sec)
        try:
            bs.authenticate()
        except Exception:
            pass
        return None


def compute_429_sleep_seconds(resp: Any, default_sleep_sec: float) -> float:
    """Honour a positive Retry-After header, otherwise keep the configured default sleep."""
    try:
        headers = getattr(resp, "headers", None) or {}
        raw = headers.get("Retry-After")
        if raw is None:
            raw = headers.get("retry-after")
        retry_after = float(raw)
    except (TypeError, ValueError):
        return float(default_sleep_sec)
    if not math.isfinite(retry_after) or retry_after <= 0:
        return float(default_sleep_sec)
    return max(float(default_sleep_sec), retry_after)


def load_timeout_registry(path: Path) -> dict[str, int]:
    """Load per-alpha historical timeout counts, tolerating a missing/corrupt file."""
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(raw, dict):
        return {}
    registry: dict[str, int] = {}
    for aid, count in raw.items():
        try:
            registry[str(aid)] = int(count)
        except (TypeError, ValueError):
            continue
    return registry


def save_timeout_registry(path: Path, registry: dict[str, int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(registry, indent=2, ensure_ascii=False), encoding="utf-8")


def effective_timeout_sec(cfg: PCHarvesterConfig, aid: str, prior_timeouts: dict[str, int]) -> int:
    """Historical timeout alphas get the longer retry timeout (default 30 minutes)."""
    if aid in prior_timeouts:
        return max(int(cfg.per_alpha_timeout_sec), int(cfg.retry_timeout_sec))
    return int(cfg.per_alpha_timeout_sec)


def count_ge070_alphas(recs: Any) -> int:
    total = 0
    for row in recs or []:
        if isinstance(row, list) and len(row) >= 3 and isinstance(row[0], (int, float)) and row[0] >= 0.70:
            if isinstance(row[2], (int, float)):
                total += int(row[2])
        elif isinstance(row, dict) and isinstance(row.get("min"), (int, float)) and row["min"] >= 0.70:
            total += int(row.get("alphas") or 0)
    return total


def verify_check_once(bs: Any, aid: str, logger: logging.Logger, sleep_sec: float = 8.0) -> tuple[float | None, list[str], str | None]:
    r2 = safe_get(bs, f"/alphas/{aid}/check", logger, sleep_sec=sleep_sec)
    if r2 is not None and r2.status_code == 200 and (r2.text or "").strip():
        try:
            checks = (r2.json().get("is") or {}).get("checks") or []
            ofails = [
                c.get("name") for c in checks
                if c.get("result") == "FAIL" and c.get("name") not in ("PROD_CORRELATION", "SELF_CORRELATION")
            ]
            sc_v = next((c.get("value") for c in checks if c.get("name") == "SELF_CORRELATION" and c.get("value") is not None), None)
            sc_state = next(
                (str(c.get("result")) for c in checks if c.get("name") == "SELF_CORRELATION" and c.get("result") is not None),
                None,
            )
            return (round(float(sc_v), 4) if sc_v is not None else None), ofails, sc_state
        except Exception:
            pass
    return None, [], None


def run_post_hooks(logger: logging.Logger) -> None:
    for script_name in ("autopatch_eur_0fail_tags_20261204.py", "build_eur_top1200_categorized_catalog.py"):
        sp = REPO_ROOT / "wq_research_v2" / "scripts" / script_name
        try:
            proc = subprocess.run([sys.executable, str(sp)], capture_output=True, text=True, check=False)
            tail = (proc.stdout or "").strip().splitlines()[-3:]
            logger.info("[HOOK %s rc=%d] %s", script_name, proc.returncode, " | ".join(tail))
        except Exception as e:
            logger.warning("[HOOK %s ERR] %s", script_name, e)


def run_harvester(
    cfg: PCHarvesterConfig, *, alpha_ids: tuple[str, ...] | None = None,
) -> dict[str, Any]:
    from wq_research_v2.auth_session import BrainAuthSession

    data_dir = cfg.resolved_data_dir()
    cache_file = data_dir / cfg.cache_filename
    status_file = data_dir / cfg.status_filename
    log_file = data_dir / cfg.log_filename
    logger = setup_logger(log_file)

    results = json.loads(cache_file.read_text(encoding="utf-8")) if cache_file.exists() else {}
    if alpha_ids is None:
        queue = load_pending_queue(data_dir, cache_file, priority_ids=cfg.priority_ids)
    else:
        queue = [alpha_id for alpha_id in alpha_ids if results.get(alpha_id, {}).get("pc") is None]
    queue = queue[:cfg.max_count]
    timeouts_path = data_dir / cfg.timeouts_filename
    prior_timeouts = load_timeout_registry(timeouts_path)

    logger.info("START PC Harvester | config=%s", json.dumps(asdict(cfg), ensure_ascii=False))
    logger.info(
        "Queue loaded: %d pending SC<0.65 0-FAIL alphas | prior_timeouts=%d | log=%s",
        len(queue), len(prior_timeouts), log_file,
    )

    def note_timeout(aid: str) -> None:
        prior_timeouts[aid] = int(prior_timeouts.get(aid, 0)) + 1
        save_timeout_registry(timeouts_path, prior_timeouts)

    def note_success(aid: str) -> None:
        if aid in prior_timeouts:
            prior_timeouts.pop(aid, None)
            save_timeout_registry(timeouts_path, prior_timeouts)

    if queue:
        bs = BrainAuthSession()
        bs.authenticate()

    active: dict[str, float] = {}
    last_check_ts: dict[str, float] = {}
    q_idx = 0
    resolved_new = 0
    pass_new = 0
    timed_out = 0
    resolve_durations: list[float] = []
    t_global = time.time()
    last_progress_log = t_global

    def persist_status(force_log: bool = False) -> dict[str, Any]:
        nonlocal last_progress_log
        snap = compute_eta_snapshot(
            cfg=cfg, active_map=active, q_idx=q_idx, total_q=len(queue),
            resolved_new=resolved_new, pass_new=pass_new, timed_out=timed_out,
            resolve_durations=resolve_durations, t_global=t_global,
        )
        try:
            status_file.write_text(json.dumps(snap, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
        now = time.time()
        if force_log or (now - last_progress_log) >= cfg.progress_log_interval_sec:
            last_progress_log = now
            logger.info(
                "[PROGRESS] done=%d/%d (pass=%d timeout=%d) | rem=%d | active=%s | avg=%.0fs | ETA~%.1fm (%s)",
                resolved_new, len(queue), pass_new, timed_out, snap["remaining_alphas"],
                snap["active_alphas"], snap["avg_sec_per_resolved"], snap["est_remaining_minutes"], snap["est_finish_cst"],
            )
        return snap

    persist_status(force_log=True)

    while q_idx < len(queue) or active:
        while len(active) < cfg.max_slots and q_idx < len(queue):
            aid = queue[q_idx]
            q_idx += 1
            r = safe_get(bs, f"/alphas/{aid}/correlations/prod", logger, sleep_sec=cfg.network_error_sleep_sec)
            if r is not None and r.status_code == 429:
                q_idx -= 1
                sleep_sec = compute_429_sleep_seconds(r, cfg.throttle_429_sleep_sec)
                logger.warning(
                    "[429-SLOT] %s HTTP 429 rem_min=%s ra=%s -> sleep %.1fs (active=%s)",
                    aid, r.headers.get("X-RateLimit-Remaining-Minute"), r.headers.get("Retry-After"),
                    sleep_sec, list(active.keys()),
                )
                time.sleep(sleep_sec)
                break
            if r is not None and r.status_code == 200 and (r.text or "").strip():
                try:
                    j = r.json()
                    if j.get("max") is not None:
                        v = round(float(j["max"]), 4)
                        recs = j.get("records") or []
                        ge070 = count_ge070_alphas(recs)
                        if cfg.verify_check_on_pass and v < 0.70:
                            bsc, ofails, sc_state = verify_check_once(bs, aid, logger, cfg.network_error_sleep_sec)
                        else:
                            bsc, ofails, sc_state = None, [], None
                        record = {"pc": v, "pc_result": "PASS" if v < 0.70 else "FAIL", "ge070_buckets": ge070, "brain_sc": bsc, "other_fails": ofails, "src": "correlations/prod", "elapsed_s": 0.5}
                        if sc_state is not None:
                            record["brain_sc_state"] = sc_state
                        results[aid] = record
                        cache_file.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
                        note_success(aid)
                        resolved_new += 1
                        resolve_durations.append(30.0)
                        if v < 0.70 and not ofails:
                            pass_new += 1
                        flag = "PASS<0.70" if v < 0.70 else ("RESCUE" if v <= 0.78 else "HIGH")
                        logger.info("[OK-INSTANT] %s PC=%.4f (%s) ge070=%s sc=%s ofails=%s", aid, v, flag, ge070, bsc, ofails)
                        if cfg.auto_patch_on_pass and v < 0.70 and not ofails:
                            run_post_hooks(logger)
                        persist_status(force_log=True)
                        continue
                except Exception as e:
                    logger.warning("[PARSE-ERR] %s: %s", aid, e)
            active[aid] = time.time()
            last_check_ts[aid] = active[aid]
            eff_timeout = effective_timeout_sec(cfg, aid, prior_timeouts)
            logger.info(
                "[SLOT+] %s entered (%d/%d active, q=%d/%d, max=%ds, init_http=%s len=%d rem_min=%s)",
                aid, len(active), cfg.max_slots, q_idx, len(queue), eff_timeout,
                r.status_code if r is not None else None, len(r.text) if r is not None else -1,
                r.headers.get("X-RateLimit-Remaining-Minute") if r is not None else None,
            )
            persist_status()
            time.sleep(cfg.slot_stagger_sec)

        if not active:
            break

        time.sleep(cfg.poll_interval_sec)
        finished = []
        for aid, started_ts in list(active.items()):
            elapsed = time.time() - started_ts
            r = safe_get(bs, f"/alphas/{aid}/correlations/prod", logger, sleep_sec=cfg.network_error_sleep_sec)
            if r is not None and r.status_code == 429:
                sleep_sec = compute_429_sleep_seconds(r, cfg.throttle_429_sleep_sec)
                logger.warning(
                    "[429-POLL] %s elapsed=%.0fs rem_min=%s ra=%s -> sleep %.1fs",
                    aid, elapsed, r.headers.get("X-RateLimit-Remaining-Minute"), r.headers.get("Retry-After"),
                    sleep_sec,
                )
                time.sleep(sleep_sec)
                continue
            got_v = None
            ge070 = None
            src = None
            bsc = None
            sc_state = None
            ofails = []
            if r is not None and r.status_code == 200 and (r.text or "").strip():
                try:
                    j = r.json()
                    if j.get("max") is not None:
                        got_v = round(float(j["max"]), 4)
                        src = "correlations/prod"
                        recs = j.get("records") or []
                        ge070 = count_ge070_alphas(recs)
                except Exception:
                    pass
            elif cfg.log_every_poll_debug:
                logger.info(
                    "[POLL] %s elapsed=%.0fs/%ds prod_http=%s len=%d rem_min=%s ra=%s",
                    aid, elapsed, effective_timeout_sec(cfg, aid, prior_timeouts),
                    r.status_code if r is not None else None, len(r.text) if r is not None else -1,
                    r.headers.get("X-RateLimit-Remaining-Minute") if r is not None else None,
                    r.headers.get("Retry-After") if r is not None else None,
                )

            if got_v is None and cfg.check_fallback_interval_sec > 0 and (time.time() - last_check_ts.get(aid, started_ts)) >= cfg.check_fallback_interval_sec:
                last_check_ts[aid] = time.time()
                r2 = safe_get(bs, f"/alphas/{aid}/check", logger, sleep_sec=cfg.network_error_sleep_sec)
                chk_pc_state = None
                if r2 is not None and r2.status_code == 200 and (r2.text or "").strip():
                    try:
                        checks = (r2.json().get("is") or {}).get("checks") or []
                        for c in checks:
                            nm = c.get("name")
                            if nm == "PROD_CORRELATION":
                                chk_pc_state = c.get("result")
                                if c.get("value") is not None:
                                    got_v = round(float(c["value"]), 4)
                                    src = f"check({c.get('result')})"
                            elif nm == "SELF_CORRELATION":
                                if c.get("value") is not None:
                                    bsc = round(float(c["value"]), 4)
                                if c.get("result") is not None:
                                    sc_state = str(c.get("result"))
                            if c.get("result") == "FAIL" and nm not in ("PROD_CORRELATION", "SELF_CORRELATION"):
                                ofails.append(nm)
                    except Exception:
                        pass
                if got_v is None and cfg.log_every_poll_debug:
                    logger.info(
                        "[CHECK-FB] %s elapsed=%.0fs check_http=%s len=%d pc_state=%s sc_state=%s ofails=%s",
                        aid, elapsed, r2.status_code if r2 is not None else None,
                        len(r2.text) if r2 is not None else -1, chk_pc_state, sc_state, ofails,
                    )

            if got_v is not None:
                if cfg.verify_check_on_pass and src == "correlations/prod" and got_v < 0.70:
                    bsc, ofails, sc_state = verify_check_once(bs, aid, logger, cfg.network_error_sleep_sec)
                record = {"pc": got_v, "pc_result": "PASS" if got_v < 0.70 else "FAIL", "ge070_buckets": ge070, "brain_sc": bsc, "other_fails": ofails, "src": src, "elapsed_s": round(elapsed, 1)}
                if sc_state is not None:
                    record["brain_sc_state"] = sc_state
                results[aid] = record
                staged = cache_file.with_suffix(cache_file.suffix + ".tmp")
                staged.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
                staged.replace(cache_file)
                note_success(aid)
                finished.append(aid)
                resolved_new += 1
                resolve_durations.append(elapsed)
                if got_v < 0.70 and not ofails:
                    pass_new += 1
                flag = "PASS<0.70" if got_v < 0.70 else ("RESCUE" if got_v <= 0.78 else "HIGH")
                logger.info(
                    "[OK] %s PC=%.4f (%s) ge070=%s sc=%s ofails=%s src=%s elapsed=%.0fs",
                    aid, got_v, flag, ge070, bsc, ofails, src, elapsed,
                )
                if cfg.auto_patch_on_pass and ((got_v < 0.70 and not ofails) or (resolved_new % max(1, cfg.auto_patch_every_n) == 0)):
                    run_post_hooks(logger)
                persist_status(force_log=True)
            elif elapsed >= effective_timeout_sec(cfg, aid, prior_timeouts):
                eff_timeout = effective_timeout_sec(cfg, aid, prior_timeouts)
                finished.append(aid)
                timed_out += 1
                note_timeout(aid)
                logger.warning("[TIMEOUT] %s reached %ds limit (elapsed=%.0fs) -> releasing slot", aid, eff_timeout, elapsed)
                persist_status(force_log=True)
            time.sleep(cfg.between_poll_sleep_sec)

        for aid in finished:
            active.pop(aid, None)
            last_check_ts.pop(aid, None)
        persist_status()

    final_snap = persist_status(force_log=True)
    logger.info("FINISHED PC Harvester | %s", json.dumps(final_snap, ensure_ascii=False))
    if cfg.auto_patch_on_pass:
        run_post_hooks(logger)
    return final_snap


def parse_args(argv: list[str] | None = None) -> PCHarvesterConfig:
    p = argparse.ArgumentParser(description="Configurable rolling PC harvester with debug logs & ETA.")
    p.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH, help="Path to pc_harvester_config.json")
    p.add_argument("--slots", type=int, default=None, help="Max concurrent PC slots (e.g. 1 or 2)")
    p.add_argument("--per-alpha-timeout", type=int, default=None, help="Per-alpha max wait in seconds (default 900)")
    p.add_argument("--retry-timeout", type=int, default=None, help="Extended timeout for historically timed-out alphas (default 1800)")
    p.add_argument("--poll-interval", type=float, default=None, help="Seconds between poll cycles")
    p.add_argument("--slot-stagger", type=float, default=None, help="Seconds between launching adjacent slots")
    p.add_argument("--check-fallback-interval", type=float, default=None, help="Seconds between /check fallback probes (default 0=off)")
    p.add_argument("--verify-check-on-pass", action="store_true", help="Enable optional /check verification after PC<0.70 (default off)")
    p.add_argument("--throttle-sleep", type=float, default=None, help="Seconds to sleep on HTTP 429")
    p.add_argument("--progress-log-interval", type=float, default=None, help="Seconds between [PROGRESS] ETA log lines")
    p.add_argument("--max-count", type=int, default=None, help="Max alphas to process this run")
    p.add_argument("--no-auto-patch", action="store_true", help="Disable auto-PATCH hook")
    p.add_argument("--quiet-polls", action="store_true", help="Suppress per-poll [POLL] debug lines")
    p.add_argument("--priority-ids", type=str, default=None, help="Comma-separated Alpha IDs to prioritize first")
    args = p.parse_args(argv)

    cfg = PCHarvesterConfig.from_json(args.config) if args.config.exists() else PCHarvesterConfig()
    if args.slots is not None:
        cfg.max_slots = args.slots
    if args.per_alpha_timeout is not None:
        cfg.per_alpha_timeout_sec = args.per_alpha_timeout
    if args.retry_timeout is not None:
        cfg.retry_timeout_sec = args.retry_timeout
    if args.poll_interval is not None:
        cfg.poll_interval_sec = args.poll_interval
    if args.slot_stagger is not None:
        cfg.slot_stagger_sec = args.slot_stagger
    if args.check_fallback_interval is not None:
        cfg.check_fallback_interval_sec = args.check_fallback_interval
    if args.verify_check_on_pass:
        cfg.verify_check_on_pass = True
    if args.throttle_sleep is not None:
        cfg.throttle_429_sleep_sec = args.throttle_sleep
    if args.progress_log_interval is not None:
        cfg.progress_log_interval_sec = args.progress_log_interval
    if args.max_count is not None:
        cfg.max_count = args.max_count
    if args.no_auto_patch:
        cfg.auto_patch_on_pass = False
    if args.quiet_polls:
        cfg.log_every_poll_debug = False
    if args.priority_ids:
        cfg.priority_ids = tuple(x.strip() for x in args.priority_ids.split(",") if x.strip())
    return cfg


def main(argv: list[str] | None = None) -> int:
    from wq_research_v2.runtime_control import DEFAULT_CONTROL_PATH, PLATFORM_LOCK_FILENAME, exclusive_platform_worker

    cfg = parse_args(argv)
    if os.name == "nt":
        raise SystemExit("Use wq_os_ctl.py --ssh guangzhou run-pc for the shared worker lock")
    with exclusive_platform_worker(DEFAULT_CONTROL_PATH.parent / PLATFORM_LOCK_FILENAME):
        run_harvester(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
