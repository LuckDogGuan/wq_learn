#!/usr/bin/env python3
"""Fault-tolerant /correlations/prod FIFO PC harvester for all EUR/TOP1200 0-FAIL alphas.

Features:
  - Per-request try/except with 10s reconnect & auth refresh (never crashes on ReadTimeout).
  - Respects X-RateLimit-Remaining-Minute (50/min pacing, zero 429 flood).
  - Saves checkpoint JSON after every resolved alpha.
  - Runs live /check on every PC < 0.70 alpha to confirm zero hidden IS_LADDER_SHARPE FAIL.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(r"c:\Wq\WorldQuant Brain")
sys.path.insert(0, str(ROOT / "wq_research_v2" / "src"))
from wq_research_v2.auth_session import BrainAuthSession

OUT_DIR = ROOT / "data" / "route1_eur_top1200"
CACHE_FILE = OUT_DIR / "pc_results_all_133_0fail_20261204.json"


def load_ordered_ids() -> tuple[list[str], int]:
    master = json.load(open(OUT_DIR / "stage4_master_pending_pc_20261204_0815.json", encoding="utf-8"))
    old_sc = json.load(open(OUT_DIR / "est_20261202_0fail_sc.json", encoding="utf-8"))
    inv = json.load(open(OUT_DIR / "eur_top1200_full_inventory_20261204.json", encoding="utf-8"))

    ordered: list[str] = []
    seen: set[str] = set()

    def add(a: str | None) -> None:
        if a and a not in seen:
            seen.add(a)
            ordered.append(a)

    for c in master["orthogonal_champions"]:
        add(c["alpha_id"])
    for a in [
        "YPl30dzo", "LL8weJ5n", "88GZqv7o", "ZYX9ZJzY", "RR5ora3b", "blxg9PXl",
        "ZYX9KGzx", "E5mMkzgr", "XgNx1zYa", "9qG2rZe9", "N1K2rxd8", "1YG2eoPM",
    ]:
        add(a)
    for c in master["all_sc_passed"]:
        add(c["alpha_id"])
    for r in sorted(old_sc, key=lambda x: -x["margin_bp"]):
        if r.get("local_sc") is not None and r["local_sc"] < 0.65:
            add(r["alpha_id"])
    n_sc_pass = len(ordered)
    for r in inv["all_0fail"]:
        add(r["alpha_id"])
    return ordered, n_sc_pass


def safe_get(bs: BrainAuthSession, endpoint: str, timeout: int = 20):
    try:
        r = bs.request("GET", endpoint, timeout=timeout)
        if r.status_code == 401:
            bs.authenticate()
            r = bs.request("GET", endpoint, timeout=timeout)
        return r
    except Exception as e:
        print(f"  [WARN] GET {endpoint} error: {type(e).__name__}: {e}; sleep 5s", flush=True)
        time.sleep(5)
        try:
            bs.authenticate()
        except Exception:
            pass
        return None


def main() -> None:
    ordered, n_sc_pass = load_ordered_ids()
    results = json.load(open(CACHE_FILE, encoding="utf-8")) if CACHE_FILE.exists() else {}
    bs = BrainAuthSession()
    bs.authenticate()

    max_sweeps = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    target_n = int(sys.argv[2]) if len(sys.argv) > 2 else len(ordered)
    targets = ordered[:target_n]
    print(
        f"Fault-tolerant PC harvester: targets={len(targets)} (SC<0.65={n_sc_pass}), "
        f"already_resolved={sum(1 for a in targets if results.get(a, {}).get('pc') is not None)}",
        flush=True,
    )

    t0 = time.time()
    for sweep in range(1, max_sweeps + 1):
        pending = [a for a in targets if results.get(a, {}).get("pc") is None]
        if not pending:
            print("ALL TARGETS RESOLVED!", flush=True)
            break
        got = 0
        print(f"\n=== SWEEP {sweep}/{max_sweeps} | pending={len(pending)}/{len(targets)} | elapsed={time.time()-t0:.0f}s ===", flush=True)
        for idx, aid in enumerate(pending, 1):
            r = safe_get(bs, f"/alphas/{aid}/correlations/prod", timeout=20)
            if r is None:
                continue
            if r.status_code == 429:
                ra = float(r.headers.get("Retry-After") or 10)
                time.sleep(min(max(ra, 3.0), 20.0))
                r = safe_get(bs, f"/alphas/{aid}/correlations/prod", timeout=20)
                if r is None:
                    continue
            if r.status_code == 200 and (r.text or "").strip():
                try:
                    j = r.json()
                    if "max" in j and j["max"] is not None:
                        v = round(float(j["max"]), 4)
                        recs = j.get("records") or []
                        ge070 = sum(
                            1 for row in recs
                            if isinstance(row, list) and len(row) >= 2
                            and isinstance(row[0], (int, float)) and row[0] >= 0.70
                        )
                        results[aid] = {
                            "pc": v,
                            "pc_result": "PASS" if v < 0.70 else "FAIL",
                            "ge070_buckets": ge070,
                            "src": "correlations/prod",
                            "elapsed_s": round(time.time() - t0, 1),
                        }
                        got += 1
                        flag = "PASS<0.70" if v < 0.70 else ("RESCUE" if v <= 0.78 else "HIGH")
                        print(f"  [{idx:3d}/{len(pending)}] [OK] {aid}: PC={v:.4f} ({flag}) ge070={ge070} ({time.time()-t0:.0f}s)", flush=True)
                        CACHE_FILE.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
                except Exception as e:
                    print(f"  [WARN] parse {aid}: {e}", flush=True)

            rem = r.headers.get("X-RateLimit-Remaining-Minute")
            if rem is not None and int(rem) <= 3:
                rst = float(r.headers.get("RateLimit-Reset") or 15)
                time.sleep(min(max(rst, 5.0), 30.0))
            else:
                time.sleep(1.1)

        CACHE_FILE.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
        ok_tot = sum(1 for a in targets if results.get(a, {}).get("pc") is not None)
        lt070 = sum(1 for a in targets if results.get(a, {}).get("pc") is not None and results[a]["pc"] < 0.70)
        print(f"=== SWEEP {sweep} END: +{got} new | total={ok_tot}/{len(targets)} | PC<0.70={lt070} ===", flush=True)
        if sweep < max_sweeps and ok_tot < len(targets):
            time.sleep(25)

    # Verify live /check ONLY on PC < 0.70 alphas that haven't had other_fails verified yet
    pass_ids = [a for a in targets if results.get(a, {}).get("pc") is not None and results[a]["pc"] < 0.70]
    print(f"\n=== VERIFYING LIVE /check ON {len(pass_ids)} PC<0.70 WINNERS ===", flush=True)
    for aid in pass_ids:
        r2 = safe_get(bs, f"/alphas/{aid}/check", timeout=25)
        if r2 is not None and r2.status_code == 200 and (r2.text or "").strip():
            try:
                j2 = r2.json()
                checks = j2.get("is", {}).get("checks", []) if isinstance(j2.get("is"), dict) else []
                ofails = [
                    c.get("name") for c in checks
                    if c.get("result") == "FAIL" and c.get("name") not in ("PROD_CORRELATION", "SELF_CORRELATION")
                ]
                sc_v = next((c.get("value") for c in checks if c.get("name") == "SELF_CORRELATION" and c.get("value") is not None), None)
                results[aid]["other_fails"] = ofails
                if sc_v is not None:
                    results[aid]["brain_sc"] = round(float(sc_v), 4)
                results[aid]["check_verified"] = True
                print(f"  [CHK] {aid}: PC={results[aid]['pc']:.4f} brainSC={sc_v} other_fails={ofails}", flush=True)
            except Exception:
                pass
        time.sleep(1.0)
    CACHE_FILE.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\nHARVEST COMPLETE.", flush=True)


if __name__ == "__main__":
    main()
