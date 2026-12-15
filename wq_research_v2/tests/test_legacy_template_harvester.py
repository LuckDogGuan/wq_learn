import json
from pathlib import Path

from wq_research_v2.expr_validator import ExprValidator
from wq_research_v2.legacy_template_harvester import harvest_legacy_templates


def test_reads_legacy_catalog_and_operator_file_without_executing_or_modifying(tmp_path):
    catalog = tmp_path / "forum_catalog" / "分类模板" / "待验证" / "一类"
    catalog.mkdir(parents=True)
    candidates = catalog / "templates.json"
    candidates.write_text(json.dumps({"templates": [
        {"template_id": "known", "formula": "group_zscore({field}, industry)", "stages": [1]},
        {"template_id": "bad", "formula": "rank({field}) + 1", "stages": [1]},
        {"template_id": "unknown", "formula": "hump_decay({field}, 10)", "stages": [1]},
        {"template_id": "new", "formula": "ts_decay_linear({field}, 99)", "stages": [1]},
    ]}), encoding="utf-8")
    operators = tmp_path / "all_operator_templates.py"
    operators.write_text('raise RuntimeError("must never execute legacy code")\n'
        'def rank(field):\n    return f"rank({field})"\n', encoding="utf-8")
    before = (candidates.read_bytes(), operators.read_bytes())
    rows = harvest_legacy_templates(tmp_path, {"good_ring": [{"fmt": "group_zscore({x}, industry)"}]})
    assert {row["fmt"] for row in rows} == {"ts_decay_linear({x}, 20)", "rank({x})"}
    assert (candidates.read_bytes(), operators.read_bytes()) == before


def test_actual_legacy_templates_have_no_operator_redline():
    root = Path(__file__).resolve().parents[2]
    ring = json.loads((root / "wq_research_v2/config/route1_dual_ring_state.json").read_text(encoding="utf-8"))
    val = ExprValidator()
    result = harvest_legacy_templates(root / "legacy_core/Core/factor/templates", ring, val)
    assert result
    for template in result:
        fmt = template["fmt"]
        assert not any(token in fmt for token in ("+", "*", "trade_when("))
        assert not any(bad in fmt.lower() for bad in (
            "group_count(", "group_sum(", "group_mean(", "bucket(",
            "days_from_last_change(", "ts_count_nans(", "ts_backfill(", "log(",
        ))
        assert val.validate(fmt.replace("{x}", "fixture_field"), {"delay": 1, "region": "EUR"}).valid
