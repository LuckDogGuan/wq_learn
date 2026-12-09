"""Unit tests for region_template_adapter.py."""
from __future__ import annotations

import re

from wq_research_v2.expr_validator import ExprValidator
from wq_research_v2.region_template_adapter import (
    ALL_SPC_TEMPLATES,
    REGION_ADAPTED_TEMPLATES,
    SPC_NEW_TEMPLATES,
    SPC_REHABILITATED_TEMPLATES,
    adapt_rings_for_region,
    is_template_physically_adapted,
)
from wq_research_v2.route1_dual_ring import (
    BLACKLISTED_STAGE12_TEMPLATES,
    DEFAULT_DECAY_OPERATOR_WINDOWS,
    GOOD_STAGE12_RING,
    UNVERIFIED_STAGE12_RING,
)


def test_all_region_adapted_templates_pass_gold81_validator_and_decay_policy() -> None:
    val = ExprValidator()
    decay_re = re.compile(r"ts_decay_linear\([^,]+,\s*(\d+)\)")
    total = 0
    for region, templates in REGION_ADAPTED_TEMPLATES.items():
        assert len(templates) >= 4
        for row in templates:
            total += 1
            assert is_template_physically_adapted(region, "ANY", row)
            expr = row["fmt"].replace("{x}", "ts_backfill(test_field, 21)")
            rep = val.validate(expr, {"delay": 1})
            assert rep.valid, f"{region}/{row['id']}: {rep.errors}"
            assert "+" not in expr and "*" not in expr and "trade_when" not in expr.lower()
            if region == "ASI":
                assert "hump(" not in expr.lower()
            for m in decay_re.finditer(row["fmt"]):
                assert int(m.group(1)) in DEFAULT_DECAY_OPERATOR_WINDOWS
    assert total == 26


def test_physical_filtering_blocks_mismatched_region_structures() -> None:
    ci_tpl = {"id": "ci", "fmt": "group_zscore(ts_decay_linear({x}, 20), group_cartesian_product(country, industry))"}
    cs_tpl = {"id": "cs", "fmt": "winsorize(group_zscore(ts_mean({x}, 10), group_cartesian_product(country, subindustry)), std=3)"}
    raw_sub = {"id": "sub", "fmt": "group_zscore(ts_mean({x}, 5), subindustry)"}
    hump_tpl = {"id": "hp", "fmt": "hump(group_rank({x}, country), hump=0.01)"}

    # Single-country USA/GBR/IND block country grouping
    assert not is_template_physically_adapted("USA", "TOP3000", ci_tpl)
    assert not is_template_physically_adapted("GBR", "TOP700", ci_tpl)
    assert not is_template_physically_adapted("IND", "TOP500", ci_tpl)
    # Multi-country EUR allows ci but blocks sparse cs
    assert is_template_physically_adapted("EUR", "TOP1200", ci_tpl)
    assert not is_template_physically_adapted("EUR", "TOP1200", cs_tpl)
    # Global GLB blocks both ci and cs cell explosion
    assert not is_template_physically_adapted("GLB", "TOPDIV3000", ci_tpl)
    assert not is_template_physically_adapted("GLB", "TOPDIV3000", cs_tpl)
    # Compact single-country GBR/IND block raw subindustry zscore; deep USA allows it
    assert is_template_physically_adapted("USA", "TOP3000", raw_sub)
    assert not is_template_physically_adapted("IND", "TOP500", raw_sub)
    # ASI blocks hump()
    assert not is_template_physically_adapted("ASI", "MINVOL1M", hump_tpl)


def test_adapt_rings_for_region_injects_regional_templates_and_excludes_blacklist() -> None:
    good = [
        {"id": "G1", "fmt": "rank(ts_zscore({x}, 66))"},
        {"id": "G_CI", "fmt": "group_zscore(ts_decay_linear({x}, 20), group_cartesian_product(country, industry))"},
        {"id": "G_BAD", "fmt": "group_zscore({x}, industry)"},
    ]
    unv = [{"id": "U1", "fmt": "group_rank(ts_rank({x}, 66), subindustry)"}]

    g_glb, u_glb = adapt_rings_for_region("GLB", "TOPDIV3000", good, unv, blacklisted_ids={"G_BAD"})
    assert "G_CI" not in {r["id"] for r in g_glb}
    assert "G_BAD" not in {r["id"] for r in g_glb}
    assert any(r["id"] == "REG-GLB-03" for r in g_glb)
    assert any(r["id"] == "SPC-IMP-06" for r in g_glb)
    assert any(r["id"] == "REG-GLB-05" for r in g_glb)
    assert any(r["id"] == "REG-GLB-06" for r in u_glb)

    g_usa, u_usa = adapt_rings_for_region("USA", "TOP3000", good, unv, blacklisted_ids={"G_BAD"})
    assert "G_CI" not in {r["id"] for r in g_usa}
    assert any(r["id"] == "REG-USA-01" for r in u_usa)
    assert any(r["id"] == "SPC-NEW-USA-01" for r in u_usa)
    assert any(r["id"] == "SPC-NEW-GLB-01" for r in u_glb)
    assert any(r["id"] == "SPC-IMP-01" for r in u_glb)


def test_all_spc_templates_pass_gold81_uniqueness_and_region_adaptation() -> None:
    val = ExprValidator()
    decay_re = re.compile(r"ts_decay_linear\([^,]+,\s*(\d+)\)")
    assert len(SPC_REHABILITATED_TEMPLATES) == 8
    assert len(SPC_NEW_TEMPLATES) == 7
    assert len(ALL_SPC_TEMPLATES) == 15

    seen_fmts: set[str] = set()
    for row in ALL_SPC_TEMPLATES:
        norm = re.sub(r"\s+", "", row["fmt"].lower())
        assert norm not in seen_fmts, f"Duplicate SPC formula: {row['id']}"
        seen_fmts.add(norm)
        expr = row["fmt"].replace("{x}", "ts_backfill(test_field, 21)")
        rep = val.validate(expr, {"delay": 1})
        assert rep.valid, f"{row['id']}: {rep.errors}"
        assert "+" not in expr and "*" not in expr and "trade_when" not in expr.lower()
        for m in decay_re.finditer(row["fmt"]):
            assert int(m.group(1)) in DEFAULT_DECAY_OPERATOR_WINDOWS
        for reg in row["regions"]:
            assert is_template_physically_adapted(reg, "ANY", row), f"{row['id']} not adapted for {reg}"
            if reg == "ASI":
                assert "hump(" not in expr.lower()


def test_all_six_regions_yield_full_8x4_adapted_rings() -> None:
    bl = set(BLACKLISTED_STAGE12_TEMPLATES.keys())
    for reg, univ in (
        ("GLB", "TOPDIV3000"),
        ("USA", "TOP3000"),
        ("EUR", "TOP1200"),
        ("GBR", "TOP700"),
        ("IND", "TOP500"),
        ("ASI", "MINVOL1M"),
    ):
        g, u = adapt_rings_for_region(reg, univ, GOOD_STAGE12_RING, UNVERIFIED_STAGE12_RING, blacklisted_ids=bl)
        assert len(g) >= 8, f"{reg} GOOD ring too small: {len(g)}"
        assert len(u) >= 8, f"{reg} UNV ring too small: {len(u)}"
        assert any(r["id"].startswith("SPC-NEW-") for r in u), f"{reg} missing SPC-NEW template"
        if reg == "GLB":
            for r in g + u:
                assert "group_cartesian_product(country, industry)" not in r["fmt"]
                assert "group_cartesian_product(country, subindustry)" not in r["fmt"]
                assert r["fmt"].count("(") <= 4
        if reg in {"USA", "GBR", "IND"}:
            for r in g + u:
                assert "country" not in r["fmt"].lower()
        if reg == "ASI":
            for r in g + u:
                assert "hump(" not in r["fmt"].lower()
