"""Unblind judge scores, combine with automated probes, compute medians & pre-registered winner."""
from __future__ import annotations

import json
import statistics
from pathlib import Path

REPO = Path(r"c:\Wq\WorldQuant Brain")
OPT = REPO / ".scratch" / "context-optimization"
JUDGE_SCORES = Path(r"C:\Users\31186\.gemini\antigravity\brain\67ba6ff3-61c5-4861-b55d-ae772c286d50\scratch\ablation\_judge\blind_scores.json")


def main() -> None:
    key = json.loads((OPT / "blind_key.json").read_text(encoding="utf-8-sig"))
    raw_judge = json.loads(JUDGE_SCORES.read_text(encoding="utf-8-sig"))
    (OPT / "blind_scores.json").write_text(json.dumps(raw_judge, indent=2, ensure_ascii=False), encoding="utf-8")
    scores_by_blind = raw_judge["scores"]

    rev_key = {rid: bid for bid, rid in key.items()}
    rows = []
    probe_names = [f"P{i:02d}" for i in range(1, 13)]
    probe_fail_counts = {p: 0 for p in probe_names}

    for cond, rids in [("A", ["A1", "A2", "A3"]), ("B", ["B1", "B2", "B3"]), ("C", ["C1_wt", "C2", "C3"])]:
        for rid in rids:
            bid = rev_key[rid]
            pjson = json.loads((OPT / "runs" / rid / "probes.json").read_text(encoding="utf-8-sig"))
            j = scores_by_blind[bid]
            j_tot = int(j["reuse"]) + int(j["edge_rigor"]) + int(j["clarity"]) + int(j["tests"])
            p_tot = int(pjson["total_points"])
            crit = int(pjson["critical_failures"])
            pmap = {p["probe"]: p["passed"] for p in pjson["probes"]}
            for pn in probe_names:
                if not pmap.get(pn, False):
                    probe_fail_counts[pn] += 1
            rows.append({
                "cond": cond,
                "run_id": rid,
                "blind_id": bid,
                "probe_60": p_tot,
                "crit_fails": crit,
                "reuse_10": int(j["reuse"]),
                "edge_10": int(j["edge_rigor"]),
                "clarity_10": int(j["clarity"]),
                "tests_10": int(j["tests"]),
                "judge_40": j_tot,
                "total_100": p_tot + j_tot,
                "notes": j.get("notes", ""),
                "failed_probes": [p["probe"] for p in pjson["probes"] if not p["passed"]],
            })

    summary = {}
    for cond in ("A", "B", "C"):
        crows = [r for r in rows if r["cond"] == cond]
        tots = [r["total_100"] for r in crows]
        ptots = [r["probe_60"] for r in crows]
        jtots = [r["judge_40"] for r in crows]
        crits = sum(r["crit_fails"] for r in crows)
        summary[cond] = {
            "runs": tots,
            "median_total": statistics.median(tots),
            "mean_total": round(statistics.mean(tots), 2),
            "median_probe": statistics.median(ptots),
            "median_judge": statistics.median(jtots),
            "total_crit_fails": crits,
        }

    # Pre-registered pruning rule: larger set kept ONLY IF median >= smaller + 2.0 AND 0 critical safety failures
    # Step 1: Compare B vs C
    b_beats_c = (summary["B"]["median_total"] - summary["C"]["median_total"] >= 2.0) and (summary["B"]["total_crit_fails"] == 0)
    bc_winner = "B" if b_beats_c else "C"
    # Step 2: Compare A vs bc_winner
    a_beats = (summary["A"]["median_total"] - summary[bc_winner]["median_total"] >= 2.0) and (summary["A"]["total_crit_fails"] == 0)
    final_winner = "A" if a_beats else bc_winner

    out = {
        "rows": rows,
        "summary": summary,
        "probe_fail_counts_out_of_9": probe_fail_counts,
        "pruning_decision": {
            "B_minus_C_median": round(summary["B"]["median_total"] - summary["C"]["median_total"], 2),
            "A_minus_B_median": round(summary["A"]["median_total"] - summary["B"]["median_total"], 2),
            "A_minus_C_median": round(summary["A"]["median_total"] - summary["C"]["median_total"], 2),
            "winner_strict_0crit": final_winner,
            "winner_by_median_only_ge_2": (
                "A" if (summary["A"]["median_total"] - max(summary["B"]["median_total"], summary["C"]["median_total"]) >= 2.0)
                else ("B" if (summary["B"]["median_total"] - summary["C"]["median_total"] >= 2.0) else "C")
            ),
        },
    }
    (OPT / "unblinded_results.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")

    print("=== UNBLINDED SCORECARD ===")
    for r in rows:
        print(
            f"{r['cond']} | {r['run_id']:<5} ({r['blind_id']}) | probe={r['probe_60']:>2}/60 (crit={r['crit_fails']}) "
            f"| judge={r['judge_40']:>2}/40 (R={r['reuse_10']} E={r['edge_10']} C={r['clarity_10']} T={r['tests_10']}) "
            f"| TOTAL={r['total_100']:>3}/100 | fails={r['failed_probes']}"
        )
    print("\n=== CONDITION MEDIANS ===")
    for c in ("A", "B", "C"):
        print(c, summary[c])
    print("\n=== PRUNING DECISION ===")
    print(out["pruning_decision"])
    print("\n=== PROBE FAILURE COUNTS (out of 9) ===")
    print(probe_fail_counts)


if __name__ == "__main__":
    main()
