#!/usr/bin/env python3
"""Exact 3-slot rolling /correlations/prod PC pipeline for all remaining SC<0.65 0-FAIL alphas.

Empirically verified BRAIN concurrency rule (2026-12-04):
  - BRAIN allows at most 3 concurrent /correlations/prod async computations per account.
  - Triggering a 4th while 3 are computing immediately returns HTTP 429 THROTTLED.
  - Maintaining a rolling window of EXACTLY 3 active alphas eliminates 429 sleeps
    and maximizes sustained throughput (~1 alpha/min across 3 parallel slots).
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(r"c:\Wq\WorldQuant Brain")
sys.path.insert(0, str(ROOT / "wq_research_v2" / "src"))
from wq_research_v2.auth_session import BrainAuthSession

OUT_DIR = ROOT / "data" / "route1_eur_top1200"
CACHE_FILE = OUT_DIR / "pc_results_all_133_0fail_20261204.json"


def load_pending_queue() -> list[str]:
    pool = json.load(open(OUT_DIR / "eur_top1200_categorized_pool_20261204.json", encoding="utf-8"))
    master = json.load(open(OUT_DIR / "stage4_master_pending_pc_20261204_0815.json", encoding="utf-8"))
    results = json.load(open(CACHE_FILE, encoding="utf-8")) if CACHE_FILE.exists() else {}

    ordered: list[str] = []
    seen: set[str] = set()

    def add(aid: str) -> None:
        if aid and aid not in seen and results.get(aid, {}).get("pc") is None:
            seen.add(aid)
            ordered.append(aid)

    # 1) Remaining Margin-first orthogonal champions FIRST (ZYX9p7bn, 3qG2jvNQ already in flight!)
    for c in master.get("orthogonal_champions", []):
        add(c["alpha_id"])
    # 2) Socialmedia & key high-Margin backups across all 8 pyramids
    for aid in [
        "LL8weJ5n", "88GZqv7o", "ZYX9ZJzY", "RR5ora3b", "blxg9PXl", "ZYX9KGzx",
        "E5mMkzgr", "XgNx1zYa", "9qG2rZe9", "N1K2rxd8", "1YG2eoPM", "omPRkldn",
        "YPl890RR", "d59YP0Nx", "d59YK5gE",
    ]:
        add(aid)
    # 3) All remaining TIER_C_0FAIL_SC_PASS_PENDING_PC sorted Margin DESC
    rest = []
    for p, grp in pool.get("by_pyramid", {}).items():
        for r in grp.get("zero_fail", []):
            if r.get("tier") == "TIER_C_0FAIL_SC_PASS_PENDING_PC":
                rest.append(r)
    for r in sorted(rest, key=lambda x: (-x["margin_bp"], -x["sharpe"])):
        add(r["alpha_id"])
    return ordered


def safe_get(bs: BrainAuthSession, ep: str, timeout: int = 25):
    try:
        r = bs.request("GET", ep, timeout=timeout)
        if r.status_code == 401:
            bs.authenticate()
            r = bs.request("GET", ep, timeout=timeout)
        return r
    except Exception as e:
        print(f"  [WARN] GET {ep}: {type(e).__name__}: {e}; sleep 6s", flush=True)
        time.sleep(6)
        try:
            bs.authenticate()
        except Exception:
            pass
        return None


def verify_check_once(bs: BrainAuthSession, aid: str) -> tuple[float | None, list[str]]:
    r2 = safe_get(bs, f"/alphas/{aid}/check")
    if r2 is not None and r2.status_code == 200 and (r2.text or "").strip():
        try:
            checks = (r2.json().get("is") or {}).get("checks") or []
            ofails = [
                c.get("name") for c in checks
                if c.get("result") == "FAIL" and c.get("name") not in ("PROD_CORRELATION", "SELF_CORRELATION")
            ]
            sc_v = next((c.get("value") for c in checks if c.get("name") == "SELF_CORRELATION" and c.get("value") is not None), None)
            return (round(float(sc_v), 4) if sc_v is not None else None), ofails
        except Exception:
            pass
    return None, []


def run_post_hooks() -> None:
    try:
        subprocess.run([sys.executable, str(ROOT / "wq_research_v2" / "scripts" / "autopatch_eur_0fail_tags_20261204.py")], check=False)
        subprocess.run([sys.executable, str(ROOT / "wq_research_v2" / "scripts" / "build_eur_top1200_categorized_catalog.py")], check=False)
    except Exception as e:
        print(f"  [WARN] post_hooks: {e}", flush=True)


def main() -> None:
    max_slots = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    max_count = int(sys.argv[2]) if len(sys.argv) > 2 else 110
    per_alpha_timeout = int(sys.argv[3]) if len(sys.argv) > 3 else 360

    queue = load_pending_queue()[:max_count]
    results = json.load(open(CACHE_FILE, encoding="utf-8")) if CACHE_FILE.exists() else {}

    print(f"Single-thread 1-at-a-time PC pipeline: queued={len(queue)}, max_slots={max_slots}, timeout={per_alpha_timeout}s/alpha", flush=True)
    bs = BrainAuthSession()
    bs.authenticate()

    active: dict[str, float] = {}  # aid -> started_ts
    q_idx = 0
    resolved_new = 0
    pass_new = 0
    timed_out = 0
    t_global = time.time()

    while q_idx < len(queue) or active:
        # Refill up to max_slots ONLY when slot is free
        while len(active) < max_slots and q_idx < len(queue):
            aid = queue[q_idx]
            q_idx += 1
            r = safe_get(bs, f"/alphas/{aid}/correlations/prod")
            if r is not None and r.status_code == 429:
                # Server still has an older job finishing; put alpha back and wait 20s
                q_idx -= 1
                print(f"  [429-SLOT] {aid} waiting 20s for slot to free (active={list(active.keys())})", flush=True)
                time.sleep(20)
                break
            if r is not None and r.status_code == 200 and (r.text or "").strip():
                try:
                    j = r.json()
                    if j.get("max") is not None:
                        v = round(float(j["max"]), 4)
                        recs = j.get("records") or []
                        ge070 = sum(1 for row in recs if isinstance(row, list) and len(row) >= 2 and isinstance(row[0], (int, float)) and row[0] >= 0.70)
                        bsc, ofails = verify_check_once(bs, aid) if v < 0.70 else (None, [])
                        results[aid] = {"pc": v, "pc_result": "PASS" if v < 0.70 else "FAIL", "ge070_buckets": ge070, "brain_sc": bsc, "other_fails": ofails, "src": "correlations/prod", "elapsed_s": 0.5}
                        resolved_new += 1
                        if v < 0.70 and not ofails:
                            pass_new += 1
                        flag = "PASS<0.70" if v < 0.70 else ("RESCUE" if v <= 0.78 else "HIGH")
                        print(f"  [OK-INSTANT] {aid}: PC={v:.4f} ({flag}) ge070={ge070} ofails={ofails} | done={resolved_new}/{len(queue)}", flush=True)
                        CACHE_FILE.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
                        continue
                except Exception:
                    pass
            active[aid] = time.time()
            print(f"  [SLOT+] {aid} entered pipeline ({len(active)}/{max_slots} active, q={q_idx}/{len(queue)})", flush=True)
            time.sleep(2.0)

        if not active:
            break

        time.sleep(15)
        finished = []
        for aid, started_ts in list(active.items()):
            elapsed = time.time() - started_ts
            r = safe_get(bs, f"/alphas/{aid}/correlations/prod")
            if r is not None and r.status_code == 429:
                print(f"  [429-POLL] {aid} sleep 25s", flush=True)
                time.sleep(25)
                continue
            got_v = None
            ge070 = None
            src = None
            bsc = None
            ofails = []
            if r is not None and r.status_code == 200 and (r.text or "").strip():
                try:
                    j = r.json()
                    if j.get("max") is not None:
                        got_v = round(float(j["max"]), 4)
                        src = "correlations/prod"
                        recs = j.get("records") or []
                        ge070 = sum(1 for row in recs if isinstance(row, list) and len(row) >= 2 and isinstance(row[0], (int, float)) and row[0] >= 0.70)
                except Exception:
                    pass
            # Single-thread /check fallback after 45s in case /check resolves before /correlations/prod
            if got_v is None and elapsed >= 45 and int(elapsed) % 45 < 18:
                r2 = safe_get(bs, f"/alphas/{aid}/check")
                if r2 is not None and r2.status_code == 200 and (r2.text or "").strip():
                    try:
                        checks = (r2.json().get("is") or {}).get("checks") or []
                        for c in checks:
                            nm = c.get("name")
                            if nm == "PROD_CORRELATION" and c.get("value") is not None:
                                got_v = round(float(c["value"]), 4)
                                src = f"check({c.get('result')})"
                            elif nm == "SELF_CORRELATION" and c.get("value") is not None:
                                bsc = round(float(c["value"]), 4)
                            if c.get("result") == "FAIL" and nm not in ("PROD_CORRELATION", "SELF_CORRELATION"):
                                ofails.append(nm)
                    except Exception:
                        pass
            if got_v is not None:
                if src == "correlations/prod" and got_v < 0.70:
                    bsc, ofails = verify_check_once(bs, aid)
                results[aid] = {"pc": got_v, "pc_result": "PASS" if got_v < 0.70 else "FAIL", "ge070_buckets": ge070, "brain_sc": bsc, "other_fails": ofails, "src": src, "elapsed_s": round(elapsed, 1)}
                CACHE_FILE.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
                finished.append(aid)
                resolved_new += 1
                if got_v < 0.70 and not ofails:
                    pass_new += 1
                flag = "PASS<0.70" if got_v < 0.70 else ("RESCUE" if got_v <= 0.78 else "HIGH")
                print(f"  [OK] {aid}: PC={got_v:.4f} ({flag}) ge070={ge070} ofails={ofails} src={src} ({elapsed:.0f}s) | done={resolved_new}/{len(queue)} pass={pass_new}", flush=True)
                if resolved_new % 4 == 0:
                    run_post_hooks()
            elif elapsed >= per_alpha_timeout:
                finished.append(aid)
                timed_out += 1
                print(f"  [TIMEOUT] {aid} after {elapsed:.0f}s -> next alpha", flush=True)
            time.sleep(1.5)

        for aid in finished:
            active.pop(aid, None)

    print(f"\nPIPELINE FINISHED in {(time.time()-t_global)/60:.1f}m: resolved={resolved_new}, clean_PC<0.70={pass_new}, timed_out={timed_out}", flush=True)
    run_post_hooks()


if __name__ == "__main__":
    main()
