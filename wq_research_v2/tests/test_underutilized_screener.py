"""Unit tests for curated underutilized field screening, benchmark sizing, and template pack."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from wq_research_v2.config_loader import CONFIG_DIR, REPO_ROOT
from wq_research_v2.expr_validator import ExprValidator
from wq_research_v2.region_template_adapter import is_template_physically_adapted
from wq_research_v2.route1_dual_ring import (
    BLACKLISTED_STAGE12_TEMPLATES,
    DEFAULT_DECAY_OPERATOR_WINDOWS,
)
from wq_research_v2.underutilized_screener import (
    ALLOWED_REGIONS,
    DEFAULT_DAILY_BENCHMARK_SIMS,
    UNDERUTILIZED_DAILY_HARD_CAP,
    UNDERUTILIZED_UNLIMITED_DAILY_RUN,
    UnderutilizedScreenPolicy,
    render_underutilized_expressions,
    score_underutilized_row,
    select_curated_underutilized_fields,
)


def _sample_row(**overrides):
    base = {
        "id": "anl10_eps_revision_30d",
        "description": "Analyst 30-day EPS upward revision intensity across active brokers",
        "region": "EUR",
        "delay": 1,
        "universe": "TOP2500",
        "type": "MATRIX",
        "dateCoverage": 0.96,
        "coverage": 0.92,
        "userCount": 8,
        "alphaCount": 14,
        "pyramidMultiplier": 1.3,
        "themes": "[]",
        "underutilized": True,
        "dataset.id": "analyst10",
        "category.id": "analyst",
    }
    base.update(overrides)
    return base


def test_policy_defaults_benchmark_5000_and_unlimited_daily_run() -> None:
    policy = UnderutilizedScreenPolicy()
    assert policy.allowed_regions == ALLOWED_REGIONS
    assert policy.daily_benchmark_sims == 5000 == DEFAULT_DAILY_BENCHMARK_SIMS
    assert policy.daily_hard_cap is None is UNDERUTILIZED_DAILY_HARD_CAP
    assert policy.unlimited_daily_run is True is UNDERUTILIZED_UNLIMITED_DAILY_RUN

    with pytest.raises(ValueError, match="5-region hard lock"):
        UnderutilizedScreenPolicy(allowed_regions=("EUR", "CHN"))


def test_score_underutilized_row_hard_gates_and_tiers() -> None:
    gold = score_underutilized_row(_sample_row())
    assert gold is not None
    assert gold.tier == "S_GOLD"
    assert gold.quality_score >= 80.0
    assert gold.backfill_days == 66  # analyst is slow-updating
    assert gold.is_unlit_category is True

    # Non-5-region rejected
    assert score_underutilized_row(_sample_row(region="IND", universe="TOP500")) is None
    assert score_underutilized_row(_sample_row(region="CHN", universe="TOP2000U")) is None
    # Non-underutilized rejected
    assert score_underutilized_row(_sample_row(underutilized=False)) is None
    # GROUP/SYMBOL rejected
    assert score_underutilized_row(_sample_row(type="GROUP")) is None
    # Low coverage MATRIX rejected
    assert score_underutilized_row(_sample_row(coverage=0.40)) is None
    # Overly crowded field rejected
    assert score_underutilized_row(_sample_row(alphaCount=150)) is None
    # Banned PV1 field rejected
    assert score_underutilized_row(_sample_row(id="adv20")) is None
    # Junk identifier field rejected
    assert score_underutilized_row(_sample_row(id="company_cusip")) is None
    # GLB TOPDIV3000 excluded dataset rejected
    assert score_underutilized_row(
        _sample_row(region="GLB", universe="TOPDIV3000", **{"dataset.id": "techindi_model"})
    ) is None
    # Scoreboard blacklisted dataset rejected
    blocked = {("EUR", "TOP2500"): {"bad_ds_1"}}
    assert score_underutilized_row(
        _sample_row(**{"dataset.id": "bad_ds_1"}), blocked_datasets=blocked
    ) is None

    # Controlled zero-alpha blue-ocean passes only when coverage/dcov/pmult are strong
    assert score_underutilized_row(_sample_row(alphaCount=0, userCount=0, coverage=0.92, dateCoverage=0.95, pyramidMultiplier=1.3)) is not None
    assert score_underutilized_row(_sample_row(alphaCount=0, userCount=0, coverage=0.78, dateCoverage=0.95, pyramidMultiplier=1.3)) is None


def test_select_curated_enforces_dataset_diversity_cap_and_unlit_priority(tmp_path) -> None:
    rows = []
    # 15 fields in one bloated dataset -> must be capped at max_fields_per_dataset=3
    for i in range(15):
        rows.append(_sample_row(
            id=f"mdl_sig_{i}",
            region="USA",
            universe="TOP3000",
            **{"dataset.id": "bloated_mdl", "category.id": "model"},
        ))
    # 4 fields in a different dataset in earnings (unlit)
    for i in range(4):
        rows.append(_sample_row(
            id=f"ern_sig_{i}",
            region="USA",
            universe="TOP3000",
            **{"dataset.id": "earnings4", "category.id": "earnings"},
        ))

    policy = UnderutilizedScreenPolicy(max_fields_per_dataset=3, templates_per_field=8)
    result = select_curated_underutilized_fields(
        rows, policy=policy, scoreboard_path=tmp_path / "missing.json", target_days=1.0
    )
    assert result["policy"]["daily_benchmark_sims"] == 5000
    assert result["policy"]["daily_hard_cap"] is None
    assert result["policy"]["unlimited_daily_run"] is True
    usa = result["coordinates"]["USA/TOP3000"]
    assert len(usa) == 6  # 3 from bloated_mdl + 3 from earnings4
    assert sum(1 for x in usa if x["dataset_id"] == "bloated_mdl") == 3
    assert sum(1 for x in usa if x["dataset_id"] == "earnings4") == 3


def test_underutilized_templates_json_is_valid_atom_pure_and_physically_adapted() -> None:
    tpath = CONFIG_DIR / "underutilized_templates.json"
    assert tpath.is_file(), f"Missing {tpath}"
    cfg = json.loads(tpath.read_text(encoding="utf-8"))
    assert cfg["allowed_regions"] == list(ALLOWED_REGIONS)
    assert cfg["daily_benchmark_sims"] == 5000
    assert cfg["daily_hard_cap"] is None
    assert cfg["unlimited_daily_run"] is True
    assert cfg["counts_against_daily_quota"] is False

    ev = ExprValidator()
    decay_re = re.compile(r"ts_decay_linear\([^,]+,\s*(\d+)\)")
    coord_uni = {
        "EUR": "TOP2500",
        "USA": "TOP3000",
        "GBR": "TOP700",
        "GLB": "TOPDIV3000",
        "ASI": "MINVOL1M",
    }

    for reg, uni in coord_uni.items():
        tmpls = cfg["regions"][reg]
        assert len(tmpls) >= 8, f"{reg} should have >= 8 curated underutilized templates"
        for tmpl in tmpls:
            assert tmpl["id"] not in BLACKLISTED_STAGE12_TEMPLATES
            fmt = tmpl["fmt"]
            assert "+" not in fmt and "*" not in fmt and "trade_when" not in fmt
            assert is_template_physically_adapted(reg, uni, tmpl), f"Physical mismatch {reg}: {tmpl}"
            for m in decay_re.finditer(fmt):
                assert int(m.group(1)) in DEFAULT_DECAY_OPERATOR_WINDOWS, tmpl

        sample_field = {
            "field_id": "anl10_sample_field",
            "region": reg,
            "universe": uni,
            "field_type": "MATRIX",
            "dataset_id": "analyst10",
            "category_id": "analyst",
            "quality_score": 88.0,
            "tier": "S_GOLD",
            "backfill_days": 66,
        }
        rendered = render_underutilized_expressions(sample_field, cfg, validator=ev, max_templates=8)
        assert len(rendered) == 8, f"Expected 8 valid rendered expressions for {reg}, got {len(rendered)}"
        for item in rendered:
            assert item["underutilized"] is True
            assert item["category_count"] == 1
            rep = ev.validate(item["expression"], {"delay": 1, "region": reg, "universe": uni})
            assert rep.valid, f"Invalid rendered expr for {reg}: {item['expression']} -> {rep.errors}"


def test_run_config_underutilized_policy_matches_benchmark_and_unlimited_rules() -> None:
    rc = json.loads((REPO_ROOT / "goal" / "run_config.json").read_text(encoding="utf-8"))
    pol = rc["adaptive_pipeline_policy"]["stage34_dedicated_final"]["underutilized_and_queue_depth_policy"]
    assert pol["curated_quality_screening_required"] is True
    assert pol["backtest_all_underutilized_blindly"] is False
    assert pol["underutilized_counts_against_daily_quota"] is False
    assert pol["underutilized_daily_benchmark_sims"] == 5000
    assert pol["underutilized_daily_hard_cap"] is None
    assert pol["underutilized_unlimited_daily_run"] is True
