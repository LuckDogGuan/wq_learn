import json
import sqlite3
from contextlib import closing

from wq_research_v2.ledger_store import LedgerStore
from wq_research_v2.quota_tracker import QuotaTracker
from wq_research_v2.route6 import build_route6_plan
from wq_research_v2.route6_runner import load_wave, verify_parents
from wq_research_v2.sim_runner import SimRunner


def add_result(ledger, name, field, *, mode="QUICK", universe="TOP2500", settings=None,
               alpha_id=None, checks=None, sharpe=1.8, template_id=None):
    runner = SimRunner(None, ledger, QuotaTracker(ledger))
    _, (task,), _ = runner.prepare_batch_tasks({
        "batch_id": f"RA-R1-{name}", "region": "EUR", "universe": universe, "dataset_id": "model77",
        "settings": {"decay": 0, "neutralization": "SUBINDUSTRY", **(settings or {})},
        "items": [{"expression": f"rank({field})", "primary_field_id": field, "template_id": template_id}],
    }, simulation_mode=mode)
    ledger.mark_task_completed(
        task["task_id"], simulation_mode=mode, alpha_id=alpha_id or name, sharpe=sharpe, fitness=1.1,
        turnover=0.1, margin=0.001, checks_json=json.dumps(checks), sharpe_2y=4.0,
        est_platform_date="2026-11-30",
    )
    return task


def test_route6_promotes_only_exact_unique_eligible_payloads(tmp_path):
    ledger_path = tmp_path / "ledger.db"
    good_2y = [{"name": "LOW_2Y_SHARPE", "result": "PASS", "value": 2.0}]
    ladder_only = [{"name": "IS_LADDER_SHARPE", "result": "PASS", "value": 4.0}]
    with closing(LedgerStore(ledger_path)) as ledger, closing(sqlite3.connect(ledger_path)) as db:
        canonical = add_result(ledger, "canonical", "good_field", checks=good_2y, alpha_id="same-id")
        add_result(ledger, "wrong-alias", "different_field", checks=good_2y, alpha_id="same-id")
        add_result(ledger, "extra-key", "extra_field", checks=good_2y, settings={"nanHandling": "ON"})
        add_result(ledger, "previous-quick", "reused_field", checks=good_2y)
        add_result(ledger, "previous-full", "reused_field", mode="FULL", checks=good_2y)
        add_result(ledger, "small-pool", "excluded_field", universe="TOP1200", checks=good_2y)
        add_result(ledger, "probe", "excluded_field", template_id="PROBE_1", checks=good_2y)
        add_result(ledger, "ladder-not-2y", "ladder_field", checks=ladder_only, sharpe=1.45)
        very_low_2y = [{"name": "LOW_2Y_SHARPE", "result": "WARNING", "value": 0.5}]
        add_result(ledger, "low-2y", "low_2y_field", checks=very_low_2y)
        add_result(ledger, "repair-2y", "repair_field", mode="FULL", checks=very_low_2y)

        plain = build_route6_plan(db, "2026-11-30")
        assert plain["counts"]["ALPHA_ID_CONFLICT"] == 2
        assert plain["counts"]["FULL_ALREADY_COMPLETED_FULL"] == 1
        assert plain["counts"]["QUICK_MISSING_2Y_HELD"] == 1
        assert plain["full_single_blocker"]["first"][0]["blocking_checks"] == ["LOW_2Y_SHARPE"]
        assert plain["full_needs_live_recheck"]["first"][0]["alpha_id"] == "previous-full"

        platform = [{"id": "same-id", "type": "REGULAR", "stage": "IS",
                     "regular": {"code": canonical["expression"]}, "settings": json.loads(canonical["settings_json"])}]
        plan = build_route6_plan(db, "2026-11-30", platform)
        assert plan["counts"]["COLLISION_PLATFORM_MATCH"] == 1
        assert plan["counts"]["ALPHA_ID_CONFLICT"] == 1
        assert plan["counts"]["PROMOTED"] == 2
        assert len(plan["specs"]) == 2

        files = []
        for spec in plan["specs"]:
            path = tmp_path / f"{spec['batch_id']}.json"
            path.write_text(json.dumps(spec), encoding="utf-8")
            files.append(path)
        wave = load_wave(files)
        verify_parents(db, wave)
        assert {item["expression"] for spec in wave for item in spec["items"]} == {"rank(good_field)", "rank(extra_field)"}
