"""One-axis FULL followups with a bounded, replayable per-seed history."""
from __future__ import annotations

from collections.abc import Callable

from wq_research_v2.ablation_engine import build_operator_ablations
from wq_research_v2.alpha_screen_rules import canonical_check_name, get_d1_profile, infer_alpha_type, number, ra_hard
from wq_research_v2.expr_validator import ExprValidator, compute_payload_fingerprint

MAX_ROUNDS = 6
SUPPORTED_AXES = {
    "LOW_FITNESS": (("decay", 5), ("decay", 10), ("neutralization", "SECTOR"), ("decay", 20), ("neutralization", "MARKET")),
    "LOW_SHARPE": (("neutralization", "SECTOR"), ("decay", 5), ("neutralization", "MARKET"), ("decay", 10), ("decay", 20)),
    "IS_LADDER_SHARPE": (("decay", 5), ("decay", 10), ("neutralization", "SECTOR"), ("decay", 20), ("neutralization", "MARKET")),
    "LOW_2Y_SHARPE": (("decay", 5), ("neutralization", "SECTOR"), ("decay", 10), ("decay", 20), ("neutralization", "MARKET")),
    "LOW_SUB_UNIVERSE_SHARPE": (("neutralization", "SECTOR"), ("truncation", 0.04), ("neutralization", "MARKET"), ("decay", 5), ("decay", 10)),
    "LOW_GLB_EMEA_SHARPE": (("neutralization", "COUNTRY"), ("neutralization", "REVERSION_AND_MOMENTUM"), ("neutralization", "SECTOR"), ("decay", 5), ("decay", 10)),
    "LOW_GLB_APAC_SHARPE": (("neutralization", "COUNTRY"), ("neutralization", "REVERSION_AND_MOMENTUM"), ("neutralization", "SECTOR"), ("decay", 5), ("decay", 10)),
    "LOW_GLB_AMER_SHARPE": (("neutralization", "COUNTRY"), ("neutralization", "REVERSION_AND_MOMENTUM"), ("neutralization", "SECTOR"), ("decay", 5), ("decay", 10)),
    "LOW_ASI_JPN_SHARPE": (("neutralization", "COUNTRY"), ("neutralization", "REVERSION_AND_MOMENTUM"), ("decay", 5), ("neutralization", "SECTOR"), ("decay", 10)),
    "LOW_ROBUST_UNIVERSE_SHARPE": (("truncation", 0.04), ("decay", 5), ("neutralization", "COUNTRY"), ("neutralization", "SECTOR"), ("decay", 10)),
    "LOW_ROBUST_UNIVERSE_RETURNS": (("truncation", 0.06), ("decay", 5), ("neutralization", "COUNTRY"), ("neutralization", "SECTOR"), ("decay", 10)),
    "LOW_RETURNS": (("truncation", 0.06), ("neutralization", "SECTOR"), ("neutralization", "MARKET"), ("decay", 5)),
    "HIGH_TURNOVER": (("decay", 5), ("decay", 10), ("decay", 20)),
    "LOW_TURNOVER": (("decay", 0), ("decay", 5), ("neutralization", "SECTOR")),
    "CONCENTRATED_WEIGHT": (("truncation", 0.04), ("truncation", 0.03)),
    "PROD_CORRELATION": (("neutralization", "CROWDING"), ("neutralization", "STATISTICAL"),
                         ("neutralization", "REVERSION_AND_MOMENTUM")),
}
MINIMUM_CHECKS = {
    "LOW_FITNESS", "LOW_SHARPE", "LOW_SUB_UNIVERSE_SHARPE", "LOW_2Y_SHARPE",
    "IS_LADDER_SHARPE", "LOW_TURNOVER", "LOW_GLB_EMEA_SHARPE", "LOW_GLB_APAC_SHARPE",
    "LOW_GLB_AMER_SHARPE", "LOW_ASI_JPN_SHARPE", "LOW_ROBUST_UNIVERSE_SHARPE",
    "LOW_ROBUST_UNIVERSE_RETURNS", "LOW_RETURNS",
}
ABLATION_METRICS = ("sharpe", "fitness", "turnover", "margin")


def target_gap(check: dict) -> float | None:
    value, limit = number(check.get("value")), number(check.get("limit"))
    if value is None or limit is None or limit <= 0:
        return None
    cname = canonical_check_name(check["name"])
    delta = limit - value if cname in MINIMUM_CHECKS else value - limit
    return max(0, delta / limit)


def next_refinement(
    row: dict, evidence: dict, *, pc_rescue: dict | None = None,
    ablation_validator: ExprValidator | None = None, seen_payload: Callable[[str], bool] | None = None,
) -> tuple[dict | None, str]:
    next_round = evidence["round"] + 1
    if next_round > MAX_ROUNDS:
        return None, "ROUND_LIMIT"
    alpha_type = row.get("alpha_type") or infer_alpha_type(row["checks"])
    is_atom = str(alpha_type).strip().upper() == "ATOM"
    universe = str(row.get("universe") or (row.get("settings") or {}).get("universe") or "")
    profile = get_d1_profile(row["region"], "ATOM" if is_atom else "RA", universe)
    hard = ra_hard(row["checks"], atom=is_atom, region=row["region"])
    if hard.evidence["missing"]:
        return None, "PENDING_FULL_CHECKS"
    failures = {canonical_check_name(check["name"]): check for check in hard.evidence["failures"]}
    old = evidence.get("target")
    pc = number((pc_rescue or {}).get("pc"))
    if old == "PROD_CORRELATION" and pc is None:
        return None, "WAITING_FOR_PC_RECHECK"
    if hard.state == "PASS" and pc is not None and 0.70 <= pc <= 0.78 and pc_rescue.get("rescue_eligible") is True:
        failures["PROD_CORRELATION"] = {"name": "PROD_CORRELATION", "value": pc, "limit": 0.70}
    if not failures:
        return None, "HARD_PASS_PENDING_FINAL"
    attempts = evidence.get("tried", [])
    stagnant = evidence.get("stagnant", 0)
    base = row["settings"]
    expression = row.get("expression")
    alpha_id = row.get("alpha_id")
    prior_failures = evidence.get("failure_names", [])
    prior_gap = evidence.get("target_gap")
    ablation = evidence.get("ablation")
    metrics = {key: row.get(key) for key in ABLATION_METRICS}
    improved = False
    if old:
        current = target_gap(failures[old]) if old in failures else 0.0
        new_failures = failures.keys() - set(prior_failures)
        if hard.state == "PASS" and old != "PROD_CORRELATION":
            new_failures.discard("PROD_CORRELATION")
        improved = (not new_failures
                    and (old not in failures or (current is not None and prior_gap is not None
                                                and prior_gap > 0 and current <= prior_gap * 0.9)))
        if ablation and not new_failures and current is not None and prior_gap is not None and current <= prior_gap:
            comparable = [(number(metrics[key]), number(ablation["baseline_metrics"][key]))
                          for key in ("sharpe", "fitness", "margin")]
            improved = improved or all(after is not None and before is not None and after >= before
                                       for after, before in comparable)
        if ablation and not improved:
            expression = ablation["baseline_expression"]
            alpha_id = ablation["baseline_alpha_id"]
            failures = ablation["baseline_failures"]
            metrics = ablation["baseline_metrics"]
        elif improved:
            stagnant = 0
        else:
            stagnant += 1
            base = evidence["baseline_settings"]
    if stagnant >= 2:
        return None, "TWO_ROUNDS_NO_IMPROVEMENT"
    if next_round >= 5:
        if len(failures) != 1 or not old or stagnant:
            return None, "NO_NEAR_LINE_EVIDENCE"
        gap = target_gap(next(iter(failures.values())))
        if gap is None or ("PROD_CORRELATION" not in failures and gap > 0.10):
            return None, "NO_NEAR_LINE_EVIDENCE"
    lineage = {
        "round": next_round, "seed_task_id": evidence["seed_task_id"],
        "baseline_settings": base, "failure_names": sorted(failures), "stagnant": stagnant,
        "alpha_type": profile["alpha_type"],
    }
    if expression != row.get("expression"):
        lineage.update(expression=expression, baseline_alpha_id=alpha_id)
    if (ablation_validator is not None and pc_rescue is None and not evidence.get("comparison_arm")
            and (next_round == 2 or (next_round == 3 and ablation))
            and base.get("simulationMode") == "FULL" and base.get("maxTrade") == "ON"):
        target = next((name for name in SUPPORTED_AXES if name in failures and target_gap(failures[name]) is not None), None)
        if target and expression:
            for trial in build_operator_ablations(expression, base, max_removed=1, validator=ablation_validator):
                if trial["expression"] == row.get("expression"):
                    continue
                fingerprint, _ = compute_payload_fingerprint(trial["expression"], base)
                if seen_payload is not None and seen_payload(fingerprint):
                    continue
                return {
                    **lineage, "target": target, "target_gap": target_gap(failures[target]),
                    "tried": attempts, "setting": "expression", "value": trial["expression"],
                    "ablation": {
                        "removed_operators": trial["removed_operators"],
                        "baseline_expression": expression, "baseline_alpha_id": alpha_id,
                        "baseline_failures": failures,
                        "baseline_metrics": metrics,
                    },
                }, "ENQUEUED"
    forbidden_neuts = set(profile["forbidden_neutralizations"])
    for name in SUPPORTED_AXES:
        if name not in failures:
            continue
        for key, value in SUPPORTED_AXES[name]:
            if key == "neutralization" and value in forbidden_neuts:
                continue
            choice = f"{key}={value}"
            if base.get(key) != value and choice not in attempts:
                return {
                    **lineage, "target": name, "target_gap": target_gap(failures[name]),
                    "tried": [*attempts, choice], "setting": key, "value": value,
                }, "ENQUEUED"
    return None, "NO_UNTESTED_AXIS"
