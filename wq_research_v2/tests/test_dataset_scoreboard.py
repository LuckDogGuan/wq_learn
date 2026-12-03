"""Unit tests for Region x Category dataset scoreboard and 200-sim blacklist rule."""
from __future__ import annotations

from wq_research_v2.dataset_scoreboard import (
    build_dataset_scoreboard,
    classify_dataset,
    is_dataset_blacklisted,
    render_dataset_scoreboard_markdown,
)


def test_classify_dataset_200_threshold_and_good_rules() -> None:
    assert classify_dataset(blind_samples=199, hits_ge_080=0, hits_ge_125=0, max_sharpe=0.60) == "WEAK_EARLY_STOPPED"
    assert classify_dataset(blind_samples=200, hits_ge_080=0, hits_ge_125=0, max_sharpe=0.60) == "BLACKLISTED_DATASET"
    assert classify_dataset(blind_samples=200, hits_ge_080=3, hits_ge_125=0, max_sharpe=0.85) == "BLACKLISTED_DATASET"
    assert classify_dataset(blind_samples=200, hits_ge_080=4, hits_ge_125=0, max_sharpe=0.85) == "EXPLORING"
    assert classify_dataset(blind_samples=24, hits_ge_080=3, hits_ge_125=1, max_sharpe=1.35) == "GOOD_DATASET"
    assert classify_dataset(blind_samples=60, hits_ge_080=4, hits_ge_125=0, max_sharpe=0.95) == "GOOD_DATASET"


def test_scoreboard_isolates_region_category_and_excludes_stage3() -> None:
    rows = []
    # EUR/news/news84: 200 blind QUICK with 0 hits -> BLACKLISTED in EUR/news
    for i in range(200):
        rows.append({
            "region": "EUR", "universe": "TOP1200", "dataset_id": "news84",
            "status": "COMPLETED_QUICK", "simulation_mode": "QUICK",
            "batch_id": f"RA-R1-W4-{i}", "expression": "group_zscore(ts_backfill(x, 21), industry)",
            "sharpe": 0.40, "fitness": 0.10, "sharpe_2y": 0.30,
        })
    # Stage-3 FULL row on same dataset MUST NOT promote it out of blacklist!
    rows.append({
        "region": "EUR", "universe": "TOP1200", "dataset_id": "news84",
        "status": "COMPLETED_FULL", "simulation_mode": "FULL",
        "batch_id": "000_S3-R1-01", "expression": "min(rank(a), rank(b))",
        "sharpe": 2.10, "fitness": 1.20, "sharpe_2y": 1.80,
    })
    # USA/news/news84: 10 blind QUICK with 2 hits >= 1.25 -> GOOD in USA/news (region isolated!)
    for i in range(10):
        rows.append({
            "region": "USA", "universe": "TOP3000", "dataset_id": "news84",
            "status": "COMPLETED_QUICK", "simulation_mode": "QUICK",
            "batch_id": f"RA-USA-{i}", "expression": "group_zscore(ts_backfill(x, 21), industry)",
            "sharpe": 1.40 if i < 2 else 0.50, "fitness": 0.85, "sharpe_2y": 1.60,
        })

    sb = build_dataset_scoreboard(rows, {"news84": "news"}, updated_at="2026-12-02T14:40:00+08:00")
    assert is_dataset_blacklisted(sb, region="EUR", category="news", dataset_id="news84", universe="TOP1200") is True
    assert is_dataset_blacklisted(sb, region="USA", category="news", dataset_id="news84", universe="TOP3000") is False
    assert sb["summary_counts"]["BLACKLISTED_DATASET"] == 1
    assert sb["summary_counts"]["GOOD_DATASET"] == 1
    md = render_dataset_scoreboard_markdown(sb)
    assert "BLACKLISTED" in md and "EUR / news" in md and "USA / news" in md
