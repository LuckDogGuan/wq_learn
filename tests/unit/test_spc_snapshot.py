"""Offline unit tests for legacy_core.pipelines.spc.snapshot_spc."""
from __future__ import annotations

import json

from legacy_core.pipelines.spc.snapshot_spc import summarize_submissions


def _sample_output(horizons: list[int]) -> str:
    return json.dumps(
        [
            {
                "company_name": f"Co {i}",
                "ticker": f"T{i}",
                "isin": "US0378331005",
                "mic": "XNAS",
                "confidence_score": 0.7,
                "investment_horizon": h,
                "return_prediction": 0.02,
            }
            for i, h in enumerate(horizons)
        ]
    )


def test_summarize_submissions_splits_freq_model_and_prev_diff() -> None:
    submissions = [
        {
            "id": "A1",
            "name": "AM101 Strategy | R20261202 DeepSeek V3.2",
            "status": "Active",
            "weight": "1.00",
            "modelFamily": "deepseek.v3.2",
            "updateFrequency": "daily",
            "lastModified": "2026-12-03T01:00:00-05:00",
            "sampleOutput": _sample_output([10, 20]),
        },
        {
            "id": "B2",
            "name": "AM504 Strategy | R20261203 DeepSeek R1",
            "status": "Failed",
            "weight": "1.00",
            "modelFamily": "us.deepseek.r1-v1:0",
            "updateFrequency": "weekly",
            "lastModified": "2026-12-03T02:00:00-05:00",
            "sampleOutput": _sample_output([40, 60]),
        },
        {
            "id": "C3",
            "name": "AM999 Old | R20261101",
            "status": "Unstable Output",
            "weight": "0.00",
            "modelFamily": "gpt-4o",
            "updateFrequency": "daily",
            "lastModified": "2026-11-01T00:00:00-05:00",
            "sampleOutput": _sample_output([5]),
        },
    ]
    histories = {
        "A1": {"count": 2, "results": [{"date": "2026-12-09", "weight": 1.0}]},
        "B2": {"count": 1, "results": [{"date": "2026-12-10", "weight": 1.0}]},
    }
    summary = summarize_submissions(
        submissions,
        weight_histories=histories,
        prev_weighted_ids={"A1", "B2"},
        prev_failed_ids={"B2"},
        observed_at_bjt="2026-12-09T14:00:00+08:00",
    )

    assert summary["total_submissions"] == 3
    assert summary["weighted_count"] == 2
    assert summary["weighted_ids_match_prev"] is True
    assert summary["weighted_statuses"] == {"Active": 1, "Failed": 1}
    assert summary["by_freq_status"] == {"daily": {"Active": 1}, "weekly": {"Failed": 1}}
    assert summary["weighted_horizon_ge_60"] == ["B2"]
    assert len(summary["failed_weighted"]) == 1
    assert summary["failed_weighted"][0]["was_failed_prev"] is True
    assert summary["failed_weighted"][0]["latest_history"] == {"date": "2026-12-10", "weight": 1.0}
