from wq_research_v2.ablation_engine import build_operator_ablations
from wq_research_v2.alpha_screen_rules import QUALITY_REQUIRED
from wq_research_v2.expr_validator import ExprValidator
from wq_research_v2.job_os_refinement import next_refinement


def full_result(value, settings=None, *, another_failure=False):
    checks = [{"name": name, "result": "PASS"} for name in sorted(QUALITY_REQUIRED | {"IS_LADDER_SHARPE"})]
    fitness = next(check for check in checks if check["name"] == "LOW_FITNESS")
    fitness.update(result="FAIL" if value < 1 else "PASS", value=value, limit=1.0)
    if another_failure:
        next(check for check in checks if check["name"] == "LOW_SHARPE").update(result="FAIL", value=1.4, limit=1.58)
    return {"checks": checks, "region": "USA", "settings": settings or {"decay": 0, "neutralization": "SUBINDUSTRY"}}


def test_refinement_uses_one_axis_and_stops_after_round_six():
    prior = {"round": 1, "seed_task_id": "original"}
    settings = {"decay": 0, "neutralization": "SUBINDUSTRY"}
    for step, value in enumerate((0.60, 0.74, 0.91, 0.94, 0.97), 2):
        row = full_result(value, settings)
        plan, reason = next_refinement(row, prior)
        assert reason == "ENQUEUED"
        assert plan["round"] == step and plan["seed_task_id"] == "original"
        new_settings = {**plan["baseline_settings"], plan["setting"]: plan["value"]}
        assert [key for key in new_settings if new_settings[key] != settings[key]] == [plan["setting"]]
        settings, prior = new_settings, plan
    assert next_refinement(full_result(0.99, settings), prior) == (None, "ROUND_LIMIT")


def test_two_weak_rounds_stop_and_replace_with_known_reference():
    basis = full_result(0.70)
    seed = {"round": 1, "seed_task_id": "root"}
    second, _ = next_refinement(basis, seed)
    third, _ = next_refinement(full_result(0.69, {"decay": 5}, another_failure=True), second)
    assert third["stagnant"] == 1 and third["baseline_settings"] == basis["settings"]
    assert next_refinement(full_result(0.65, {"decay": 10}, another_failure=True), third) == (None, "TWO_ROUNDS_NO_IMPROVEMENT")


def test_operator_ablation_retains_fields_vector_reducer_and_precedence():
    items = build_operator_ablations("rank(ts_mean(vec_avg(field_a), 10) / 2 - field_b)", {"delay": 1})
    by_expression = {item["expression"]: item["removed_operators"] for item in items}
    assert by_expression["rank((ts_mean(vec_avg(field_a), 10) - field_b))"] == ["/"]
    assert by_expression["rank((vec_avg(field_a) - field_b))"] == ["ts_mean", "/"]
    assert len(by_expression) == len(items)
    assert all("vec_avg(field_a)" in expression and "field_b" in expression for expression in by_expression)
    assert not build_operator_ablations("rank(field_a + field_b)", {"delay": 1})


def test_full_ablation_uses_improved_expression_and_rolls_back_failed_removal():
    base = {"delay": 1, "decay": 0, "neutralization": "SUBINDUSTRY", "simulationMode": "FULL", "maxTrade": "ON"}
    validator = ExprValidator()
    original = "rank(winsorize(ts_mean(field_a, 10), std=3))"
    row = {**full_result(.70, base), "expression": original, "alpha_id": "reference"}
    seed = {"round": 1, "seed_task_id": "root"}
    first, _ = next_refinement(row, seed, ablation_validator=validator)
    assert first["setting"] == "expression"
    assert first["value"] == "rank(winsorize(field_a, std=3))"
    assert first["baseline_settings"] == base
    first_row = {**full_result(.80, base), "expression": first["value"], "alpha_id": "first"}
    second, _ = next_refinement(first_row, first, ablation_validator=validator)
    assert second["ablation"]["baseline_alpha_id"] == "first"
    assert second["value"] == "rank(field_a)"
    second_row = {**full_result(.6, base, another_failure=True), "expression": second["value"], "alpha_id": "second"}
    parameter, _ = next_refinement(second_row, second, ablation_validator=validator)
    assert parameter["expression"] == first["value"]
    assert parameter["baseline_alpha_id"] == "first"
    assert parameter["setting"] == "decay"
    assert parameter["failure_names"] == ["LOW_FITNESS"]
    parameter, _ = next_refinement(row, seed, ablation_validator=validator, seen_payload=lambda _: True)
    assert parameter["setting"] == "decay"
    control, _ = next_refinement(row, {**seed, "comparison_arm": "TREATMENT"}, ablation_validator=validator)
    assert control["setting"] == "decay"
