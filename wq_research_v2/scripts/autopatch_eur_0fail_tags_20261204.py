#!/usr/bin/env python3
"""Auto-PATCH Useful / SC_PASS tags and 'SC 0.xxx PC 0.xxx' aliases on verified EUR/TOP1200 0-FAIL alphas.

Strictly enforces AGENTS.md Rule 3:
  - NEVER calls /submit.
  - All conditions passed (RA 0-FAIL + no hidden /check FAIL + SC < 0.65 + pairwise < 0.68 + PC < 0.70, Margin-first)
    -> PATCH tag 'Useful' + name 'SC 0.xxx PC 0.xxx'.
  - Passed RA 0-FAIL + SC < 0.65 with PC >= 0.70 OR same-cluster lower-Margin backup
    -> PATCH tag 'SC_PASS' + name 'SC 0.xxx PC 0.xxx' (only when real PC is observed).
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(r"c:\Wq\WorldQuant Brain")
sys.path.insert(0, str(ROOT / "wq_research_v2" / "src"))
sys.path.insert(0, str(ROOT / "wq_research_v2" / "scripts"))
from build_eur_top1200_categorized_catalog import detect_all_categories
from wq_research_v2.auth_session import BrainAuthSession
from wq_research_v2.sc_local import LocalSCEngine

OUT_DIR = ROOT / "data" / "route1_eur_top1200"
PATCH_LOG = OUT_DIR / "patch_results_20261204.json"


def main() -> None:
    dry_run = "--dry-run" in sys.argv
    inv = json.load(open(OUT_DIR / "eur_top1200_full_inventory_20261204.json", encoding="utf-8"))
    master = json.load(open(OUT_DIR / "stage4_master_pending_pc_20261204_0815.json", encoding="utf-8"))
    old_sc = json.load(open(OUT_DIR / "est_20261202_0fail_sc.json", encoding="utf-8"))
    pc_map = json.load(open(OUT_DIR / "pc_results_all_133_0fail_20261204.json", encoding="utf-8"))

    sc_map: dict[str, float] = {}
    for c in master.get("all_sc_passed", []):
        if c.get("local_sc") is not None:
            sc_map[c["alpha_id"]] = float(c["local_sc"])
    for r in old_sc:
        if r.get("local_sc") is not None:
            sc_map[r["alpha_id"]] = float(r["local_sc"])

    # Deduplicate all 0-FAIL sorted strictly Margin DESC
    by_aid = {}
    for r in inv["all_0fail"]:
        by_aid[r["alpha_id"]] = r
    cands = sorted(by_aid.values(), key=lambda x: (-x["margin_bp"], -x["sharpe"]))

    # Compute pairwise PnL correlation across all SC<0.65 & PC<0.70 candidates for strict Margin-first orthogonal selection
    eng = LocalSCEngine(ROOT / "data" / "sc_cache_v2" / "os_pnl_cache.db")
    pc_pass_cands = []
    sc_pass_pc_fail_cands = []
    pnls = {}

    for c in cands:
        aid = c["alpha_id"]
        pc_rec = pc_map.get(aid) or {}
        pc_val = pc_rec.get("pc")
        if pc_val is None:
            continue
        other_fails = pc_rec.get("other_fails") or []
        if other_fails:
            continue
        all_cats = detect_all_categories(c.get("expression") or "")
        if len(all_cats) > 2:
            # AGENTS.md Redline #8: >2 categories -> MATCHES_PYRAMID.effective==0, never Useful
            continue
        eff_sc = pc_rec.get("brain_sc") if pc_rec.get("brain_sc") is not None else sc_map.get(aid)
        if eff_sc is None or float(eff_sc) >= 0.65:
            continue
        c["eff_sc"] = float(eff_sc)
        c["pc"] = float(pc_val)
        if float(pc_val) < 0.70:
            pnl = eng.get_cached_pnl(aid)
            if pnl is not None and len(pnl) > 10:
                pnls[aid] = pnl
            pc_pass_cands.append(c)
        else:
            sc_pass_pc_fail_cands.append(c)

    pw_df = eng.compute_pairwise_matrix(pnls) if len(pnls) >= 2 else None
    eng.close()

    # Greedy Margin-first orthogonal selection (< 0.68) among PC < 0.70 & SC < 0.65 & 0-FAIL
    useful_list = []
    cluster_backup_list = []
    for c in pc_pass_cands:
        aid = c["alpha_id"]
        max_pw = 0.0
        for u in useful_list:
            uid = u["alpha_id"]
            if pw_df is not None and aid in pw_df.index and uid in pw_df.columns:
                v = float(pw_df.loc[aid, uid])
                if v > max_pw:
                    max_pw = v
        c["max_pw_useful"] = round(max_pw, 4)
        if max_pw < 0.68:
            useful_list.append(c)
        else:
            cluster_backup_list.append(c)

    plan = []
    for c in useful_list:
        plan.append((c["alpha_id"], "Useful", f"SC {c['eff_sc']:.3f} PC {c['pc']:.3f}", c))
    for c in cluster_backup_list + sc_pass_pc_fail_cands:
        plan.append((c["alpha_id"], "SC_PASS", f"SC {c['eff_sc']:.3f} PC {c['pc']:.3f}", c))

    print(f"PATCH plan: Useful={len(useful_list)}, SC_PASS={len(cluster_backup_list) + len(sc_pass_pc_fail_cands)} (cluster_backup={len(cluster_backup_list)}, pc>=0.70={len(sc_pass_pc_fail_cands)})", flush=True)
    for aid, tag, alias, c in plan[:25]:
        print(f"  {tag:8s} {aid} {c['margin_bp']:6.2f}bp Sh={c['sharpe']:.2f} {alias} ds={c['dataset_id']}", flush=True)

    if dry_run:
        return

    bs = BrainAuthSession()
    bs.authenticate()
    patch_results = json.load(open(PATCH_LOG, encoding="utf-8")) if PATCH_LOG.exists() else {}

    for aid, tag, alias, c in plan:
        # Read existing tags so we preserve competition tags like AQP202611 and cleanly swap SC_PASS -> Useful if upgraded
        try:
            r0 = bs.request("GET", f"/alphas/{aid}", timeout=20)
            alpha_obj = r0.json() if (r0.status_code == 200 and r0.text.strip()) else {}
            existing_tags = list((alpha_obj or {}).get("tags") or [])
            # Double-check live MATCHES_PYRAMID.effective >= 1 before ever tagging Useful
            if tag == "Useful":
                checks = ((alpha_obj or {}).get("is") or {}).get("checks") or []
                mp = next((x for x in checks if isinstance(x, dict) and x.get("name") == "MATCHES_PYRAMID"), None)
                eff_pyrs = mp.get("effective") if isinstance(mp, dict) else None
                if eff_pyrs is not None and int(eff_pyrs) < 1:
                    print(f"  [SKIP-OVER2CAT] {aid} live MATCHES_PYRAMID.effective={eff_pyrs} -> downgrade Useful to SC_PASS", flush=True)
                    tag = "SC_PASS"
            new_tags = [t for t in existing_tags if t not in ("Useful", "SC_PASS")]
            new_tags.append(tag)
            payload = {"name": alias, "tags": new_tags}
            rp = bs.request("PATCH", f"/alphas/{aid}", json=payload, timeout=20)
            ok = rp.status_code in (200, 201, 204)
            patch_results[aid] = {
                "tag": tag,
                "alias": alias,
                "tags_final": new_tags,
                "http_status": rp.status_code,
                "status": "PATCHED" if ok else "PATCH_FAILED",
                "margin_bp": c["margin_bp"],
                "eff_sc": c["eff_sc"],
                "pc": c["pc"],
            }
            print(f"  [PATCH {'OK' if ok else 'ERR'}] {aid} -> {tag} | {alias} (HTTP {rp.status_code})", flush=True)
        except Exception as e:
            patch_results[aid] = {"tag": tag, "alias": alias, "status": f"ERROR:{e}"}
            print(f"  [PATCH ERR] {aid}: {e}", flush=True)
        time.sleep(0.45)

    PATCH_LOG.write_text(json.dumps(patch_results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {PATCH_LOG} ({len(patch_results)} entries)", flush=True)


if __name__ == "__main__":
    main()
