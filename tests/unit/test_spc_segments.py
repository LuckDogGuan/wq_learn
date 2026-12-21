"""Offline unit tests for legacy_core.pipelines.spc.segments."""
from __future__ import annotations

import json

from legacy_core.pipelines.spc.segments import (
    MIN_REQUIRED_SEGMENTS,
    SPC_14_SEGMENTS,
    audit_portfolio_scoring,
    audit_prompt_segments,
)


def _row(isin: str, mic: str, ticker: str, *, conf: float = 0.7, h: int = 20, ret: float = 0.03) -> dict:
    return {
        "company_name": ticker,
        "ticker": ticker,
        "isin": isin,
        "mic": mic,
        "confidence_score": conf,
        "investment_horizon": h,
        "return_prediction": ret,
    }


def test_exact_10_percent_segment_contribution_threshold() -> None:
    # 10 instruments: 1 Real Estate (10.0%) MUST contribute; 9 IT (90.0%) contribute.
    ten_rows = [_row("GB00B5ZN1N88", "XLON", "SGRO")] + [
        _row("US0378331005", "XNAS", f"AAPL{i}") for i in range(9)
    ]
    res10 = audit_prompt_segments(ten_rows)
    assert "Real Estate" in res10["contributed_segments"]
    assert "EMEA" in res10["contributed_segments"]
    assert "AMER" in res10["contributed_segments"]
    assert "Information Technology" in res10["contributed_segments"]

    # 11 instruments: 1 Real Estate (9.09%) MUST NOT contribute (< 10%).
    eleven_rows = ten_rows + [_row("US5949181045", "XNAS", "MSFT")]
    res11 = audit_prompt_segments(eleven_rows)
    assert "Real Estate" not in res11["contributed_segments"]
    assert "EMEA" not in res11["contributed_segments"]
    assert "AMER" in res11["contributed_segments"]
    assert "Information Technology" in res11["contributed_segments"]


def test_portfolio_scoring_tracks_14_segments_and_stale_isins() -> None:
    assert len(SPC_14_SEGMENTS) == 14
    assert MIN_REQUIRED_SEGMENTS == 5

    # Active prompt 1: AMER + EMEA + IT + Real Estate + Utilities = 5 segments
    sub_active = {
        "id": "P1",
        "name": "AM504 Test | R20261221",
        "status": "Active",
        "weight": "0.50",
        "modelFamily": "deepseek.v3.2",
        "updateFrequency": "weekly",
        "prompt": "Use verified primary listing menu and search the web.",
        "sampleOutput": json.dumps(
            [
                _row("US0378331005", "XNAS", "AAPL", h=20),
                _row("GB00B5ZN1N88", "XLON", "SGRO", h=22),
                _row("GB00BDR05C01", "XLON", "NG.", h=24),
                _row("US5949181045", "XNAS", "MSFT", h=26),
                _row("US67066G1040", "XNAS", "NVDA", h=28),
            ]
        ),
    }
    # Unstable prompt 2: APAC + Consumer Staples + stale ULVR ISIN + constant horizon
    sub_unstable = {
        "id": "P2",
        "name": "AM405 Old | R20261202",
        "status": "Unstable Output",
        "weight": "1.00",
        "modelFamily": "deepseek.v3.2",
        "updateFrequency": "weekly",
        "prompt": "Old prompt without menu.",
        "sampleOutput": json.dumps(
            [
                _row("GB00B10RZP78", "XLON", "ULVR", h=40),
                _row("JP3633400001", "XTKS", "7203", h=40),
            ]
        ),
    }

    report = audit_portfolio_scoring([sub_active, sub_unstable], model_catalog={"deepseek.v3.2": {}})
    cov = report["segment_coverage"]
    hyg = report["scoring_hygiene"]

    assert cov["active_only_covered_count"] == 5
    assert cov["active_only_eligible"] is True
    assert "Real Estate" not in cov["active_only_missing"]
    assert cov["all_weighted_covered_count"] == 8  # adds APAC, Consumer Staples, Consumer Discretionary
    assert hyg["weighted_count"] == 2
    assert hyg["vacant_slots"] == 48
    assert hyg["total_weight"] == 1.5
    assert hyg["stale_identifier_prompt_count"] == 1
    assert hyg["stale_identifier_prompts"][0]["id"] == "P2"
    assert hyg["constant_horizon_ids"] == ["P2"]
    assert hyg["verified_menu_prompts"] == 1
    assert hyg["web_search_prompts"] == 1
    assert hyg["out_of_catalog_model_ids"] == []
