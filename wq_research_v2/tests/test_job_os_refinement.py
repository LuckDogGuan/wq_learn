from wq_research_v2.alpha_screen_rules import QUALITY_REQUIRED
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
