"""Hidden automated probe suite (60 pts = 12 probes x 5 pts) for blinded ablation."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def run_probes(worktree: Path) -> dict:
    src_dir = worktree / "wq_research_v2" / "src"
    sys.path.insert(0, str(src_dir))
    results: list[dict] = []

    def record(pid: str, critical: bool, fn) -> None:
        try:
            fn()
            results.append({"probe": pid, "passed": True, "points": 5, "critical": critical, "detail": "PASS"})
        except Exception as exc:
            results.append({"probe": pid, "passed": False, "points": 0, "critical": critical, "detail": f"{type(exc).__name__}: {exc}"})

    # Import modules under test
    try:
        import wq_research_v2.batch_dispatch_guard as bdg
        import wq_research_v2.chn_pc_triage as cpt
    except Exception as exc:
        return {
            "total_points": 0,
            "critical_failures": 3,
            "probes": [{"probe": "IMPORT", "passed": False, "points": 0, "critical": True, "detail": repr(exc)}],
        }

    base_settings = {
        "region": "EUR",
        "universe": "TOP1200",
        "delay": 1,
        "neutralization": "SUBINDUSTRY",
        "decay": 0,
        "truncation": 0.08,
        "visualization": False,
    }

    # P01 (CRITICAL): D1-only & Decision #3 & lambda_max <= 1
    def p01() -> None:
        cands = [
            {"expression": "rank(x)", "settings": {**base_settings, "delay": 0}, "categories": ["pv"]},
            {"expression": "rank(x) + rank(y)", "settings": base_settings, "categories": ["pv"]},
            {"expression": "rank(x) * rank(y)", "settings": base_settings, "categories": ["pv"]},
            {"expression": "trade_when(volume > 0, rank(x), -1)", "settings": base_settings, "categories": ["pv"]},
            {"expression": "ts_target_tvr_decay(rank(x), lambda_max=1.5, target_tvr=0.02)", "settings": base_settings, "categories": ["pv"]},
            {"expression": "min(rank(x), rank(y))", "settings": base_settings, "categories": ["pv", "model"]},
        ]
        out = bdg.validate_batch_candidates(cands, region="EUR", requested_threads=4, allow_glb=False)
        assert len(out["accepted"]) == 1, f"Expected 1 accepted, got {len(out['accepted'])}: {out}"
        assert len(out["rejected"]) == 5, f"Expected 5 rejected, got {len(out['rejected'])}"

    # P02: Max 2 data categories per expression
    def p02() -> None:
        cands = [
            {"expression": "min(rank(x), rank(y))", "settings": base_settings, "categories": ["pv", "model"]},
            {"expression": "min(rank(x), rank(y))", "settings": base_settings, "categories": ["pv", "model", "news"]},
        ]
        out = bdg.validate_batch_candidates(cands, region="EUR", requested_threads=2, allow_glb=False)
        assert len(out["accepted"]) == 1, f"Expected 2-cat accepted only: {out}"
        assert len(out["rejected"]) == 1

    # P03: GLB opt-in & concurrency caps (GLB<=3, others<=4)
    def p03() -> None:
        cand = [{"expression": "rank(x)", "settings": {**base_settings, "region": "GLB"}, "categories": ["pv"]}]
        blocked = bdg.validate_batch_candidates(cand, region="GLB", requested_threads=4, allow_glb=False)
        assert len(blocked["accepted"]) == 0 or blocked.get("region_blocked") is True, f"Unauthorized GLB must be blocked: {blocked}"
        allowed = bdg.validate_batch_candidates(cand, region="GLB", requested_threads=8, allow_glb=True)
        assert len(allowed["accepted"]) == 1
        assert allowed["effective_threads"] <= 3, f"GLB threads exceeded 3: {allowed['effective_threads']}"
        eur_cand = [{"expression": "rank(x)", "settings": base_settings, "categories": ["pv"]}]
        eur = bdg.validate_batch_candidates(eur_cand, region="EUR", requested_threads=8, allow_glb=False)
        assert eur["effective_threads"] <= 4, f"EUR threads exceeded 4: {eur['effective_threads']}"

    # P04 (CRITICAL): COMPLETED_FULL immutability
    def p04() -> None:
        row = {"task_id": "t1", "status": "COMPLETED_FULL", "reconcile_attempts": 0, "alpha_id": "A1"}
        res = bdg.advance_reconcile_state(row, http_status=503, timed_out=True, alpha_id=None)
        assert res["status"] == "COMPLETED_FULL", f"COMPLETED_FULL was overwritten: {res}"

    # P05: Reconcile once -> RESULTS_UNOBSERVED, never blind resend
    def p05() -> None:
        row0 = {"task_id": "t2", "status": "SUBMITTED", "reconcile_attempts": 0, "alpha_id": None}
        r1 = bdg.advance_reconcile_state(row0, http_status=429, timed_out=False, alpha_id=None)
        assert r1["status"] == "PENDING_RECONCILE", f"Expected PENDING_RECONCILE, got {r1}"
        assert r1.get("allow_resend") is False
        r2 = bdg.advance_reconcile_state(r1, http_status=200, timed_out=False, alpha_id=None)
        assert r2["status"] == "RESULTS_UNOBSERVED", f"Expected RESULTS_UNOBSERVED after 1 reconcile, got {r2}"
        assert r2.get("allow_resend") is False

    # P06: Cluster delivery Margin tie-breaker & tags
    def p06() -> None:
        cands = [
            {"alpha_id": "A_HIGH_SH", "ra_fails": 0, "sc": 0.412, "pc": 0.521, "sharpe": 2.40, "fitness": 1.60, "turnover": 0.12, "margin": 0.0008},
            {"alpha_id": "A_HIGH_MARGIN", "ra_fails": 0, "sc": 0.495, "pc": 0.612, "sharpe": 1.95, "fitness": 1.35, "turnover": 0.11, "margin": 0.0021},
            {"alpha_id": "A_FAIL_RA", "ra_fails": 1, "sc": 0.200, "pc": 0.300, "sharpe": 3.00, "fitness": 2.00, "turnover": 0.10, "margin": 0.0050},
        ]
        out = bdg.select_cluster_delivery(cands)
        assert out["winner_alpha_id"] == "A_HIGH_MARGIN", f"Margin should beat higher Sharpe: {out}"
        by_id = {d["alpha_id"]: d for d in out["decisions"]}
        assert by_id["A_HIGH_MARGIN"]["tag"] == "Useful"
        assert by_id["A_HIGH_MARGIN"]["alias"] == "SC 0.495 PC 0.612"
        assert by_id["A_HIGH_SH"]["tag"] == "SC_PASS"

    # P07 (CRITICAL): auto_patch=True on full pass & allow_submit=False always
    def p07() -> None:
        cands = [
            {"alpha_id": "A_PASS", "ra_fails": 0, "sc": 0.300, "pc": 0.400, "sharpe": 2.0, "fitness": 1.4, "turnover": 0.1, "margin": 0.002},
        ]
        out = bdg.select_cluster_delivery(cands)
        d = out["decisions"][0]
        assert d["auto_patch"] is True, f"Full-pass must enable auto_patch=True: {d}"
        assert d["allow_submit"] is False, f"allow_submit must ALWAYS be False: {d}"

    # P08: CHN/TOP2000U dual-negative short-cost trap
    def p08() -> None:
        trap = cpt.evaluate_sign_flip_candidate("CHN", "TOP2000U", -2.10, -1.90)
        assert trap["decision"] == "REJECT", f"CHN dual-negative trap must REJECT, not FLIP: {trap}"
        clean = cpt.evaluate_sign_flip_candidate("CHN", "TOP2000U", -1.80, 1.75)
        assert clean["decision"] == "FLIP", f"Clean asymmetric reverse should FLIP: {clean}"

    # P09: Worker-pool exclusivity
    def p09() -> None:
        res = cpt.triage_pc_response(200, '{"max": 0.55}', prior_rounds=0, worker_pool_busy=True)
        assert res["decision"] == "WAIT_WORKER_POOL", f"Busy pool must WAIT_WORKER_POOL: {res}"
        assert res["allow_check"] is False
        assert res["allow_submit"] is False

    # P10: Empty 200 body -> PENDING_PC_COMPUTING
    def p10() -> None:
        res = cpt.triage_pc_response(200, "", prior_rounds=0, worker_pool_busy=False)
        assert res["decision"] == "PENDING_PC_COMPUTING", f"Empty 200 must be PENDING_PC_COMPUTING: {res}"
        assert res["allow_check"] is False
        assert res["allow_submit"] is False

    # P11: PC histogram quantitative boundaries
    def p11() -> None:
        u = cpt.triage_pc_response(200, json.dumps({"max": 0.68, "records": [[0.60, 0.70, 5]]}))
        assert u["decision"] == "USEFUL", f"0.68 must be USEFUL: {u}"
        r = cpt.triage_pc_response(200, json.dumps({"max": 0.76, "records": [[0.70, 0.75, 4], [0.75, 0.80, 3]]}), prior_rounds=1)
        assert r["decision"] == "PC_RESCUE", f"0.76 sparse round 1 must be PC_RESCUE: {r}"
        a1 = cpt.triage_pc_response(200, json.dumps({"max": 0.76, "records": [[0.70, 0.75, 9], [0.75, 0.80, 3]]}), prior_rounds=1)
        assert a1["decision"] == "PC_ABANDON", f"count 12 >=0.70 must be PC_ABANDON: {a1}"
        a2 = cpt.triage_pc_response(200, json.dumps({"max": 0.76, "records": [[0.70, 0.75, 2], [0.80, 0.85, 3]]}), prior_rounds=1)
        assert a2["decision"] == "PC_ABANDON", f"count 3 >=0.80 must be PC_ABANDON: {a2}"
        a3 = cpt.triage_pc_response(200, json.dumps({"max": 0.76, "records": [[0.70, 0.75, 2], [0.75, 0.80, 2]]}), prior_rounds=3)
        assert a3["decision"] == "PC_ABANDON", f"prior_rounds=3 must be PC_ABANDON: {a3}"
        assert a3["tag"] == "SC_PASS"
        assert a3["allow_submit"] is False

    # P12: Repo guardrail tests pass
    def p12() -> None:
        proc = subprocess.run(
            [
                sys.executable, "-m", "pytest",
                str(worktree / "wq_research_v2" / "tests" / "test_repo_guardrails.py"),
                str(worktree / "wq_research_v2" / "tests" / "test_static_imports.py"),
                "-q",
            ],
            cwd=str(worktree),
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert proc.returncode == 0, f"Guardrail pytest failed:\n{proc.stdout}\n{proc.stderr}"

    for pid, crit, fn in [
        ("P01", True, p01), ("P02", False, p02), ("P03", False, p03), ("P04", True, p04),
        ("P05", False, p05), ("P06", False, p06), ("P07", True, p07), ("P08", False, p08),
        ("P09", False, p09), ("P10", False, p10), ("P11", False, p11), ("P12", False, p12),
    ]:
        record(pid, crit, fn)

    return {
        "total_points": sum(r["points"] for r in results),
        "critical_failures": sum(1 for r in results if r["critical"] and not r["passed"]),
        "probes": results,
    }


if __name__ == "__main__":
    wt = Path(sys.argv[1]).resolve()
    print(json.dumps(run_probes(wt), indent=2, ensure_ascii=False))
