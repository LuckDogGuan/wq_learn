#!/usr/bin/env python3
"""Unit tests for historical region backtest evidence aggregator (CHN excluded, deduped)."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "analysis"))

import aggregate_region_backtest_evidence as arb  # noqa: E402


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


def test_region_aggregator_excludes_chn_and_dedupes(tmp_path: Path):
    cov = tmp_path / "cov"
    _write_csv(
        cov / "地区类别统计.csv",
        ["region", "universe", "delay", "category", "parsed", "quick", "full", "sh08", "sh125", "double2"],
        [
            {"region": "EUR", "universe": "TOP2500", "delay": "1", "category": "fundamental", "parsed": "100", "quick": "80", "full": "20", "sh08": "10", "sh125": "4", "double2": "1"},
            {"region": "CHN", "universe": "TOP2000U", "delay": "1", "category": "fundamental", "parsed": "50", "quick": "40", "full": "10", "sh08": "2", "sh125": "0", "double2": "0"},
        ],
    )
    _write_csv(
        cov / "地区类别失败项.csv",
        ["region", "universe", "delay", "category", "failure", "full_fail_count"],
        [
            {"region": "EUR", "universe": "TOP2500", "delay": "1", "category": "fundamental", "failure": "LOW_SUB_UNIVERSE_SHARPE", "full_fail_count": "7"},
            {"region": "CHN", "universe": "TOP2000U", "delay": "1", "category": "fundamental", "failure": "LOW_SHARPE", "full_fail_count": "9"},
        ],
    )
    _write_csv(
        cov / "候选改善线索.csv",
        ["alpha_id", "region", "universe", "dataset_id", "sharpe", "fitness", "margin", "turnover"],
        [
            {"alpha_id": "AAA11111", "region": "EUR", "universe": "TOP2500", "dataset_id": "fundamental72", "sharpe": "2.1", "fitness": "2.2", "margin": "0.0012", "turnover": "0.14"},
            {"alpha_id": "AAA11111", "region": "EUR", "universe": "TOP2500", "dataset_id": "fundamental72", "sharpe": "2.1", "fitness": "2.2", "margin": "0.0012", "turnover": "0.14"},
        ],
    )

    ledger = tmp_path / "OPTIMIZATION_LEDGER.json"
    ledger.write_text(
        json.dumps({
            "effective_cases": [
                {"case_id": "EFF-01", "region_dataset": "EUR/TOP2500/fundamental72", "controlled_change": "quantile gaussian", "metric_delta": "Sh +0.2", "reusable_rule": "effective"},
                {"case_id": "EFF-99", "region_dataset": "CHN/TOP2000U/pv1", "controlled_change": "skip chn", "metric_delta": "none", "reusable_rule": "chn"},
            ],
            "ineffective_cases": [
                {"case_id": "INEFF-01", "region_dataset": "EUR/TOP2500/fundamental72", "controlled_change": "long decay", "metric_delta": "PC unchanged", "root_cause_and_ban": "bad"},
            ],
        }),
        encoding="utf-8",
    )

    synced = tmp_path / "synced"
    _write_csv(
        synced / "screen_EUR.csv",
        ["alpha_id", "region", "universe", "sharpe", "fitness"],
        [
            {"alpha_id": "S1", "region": "EUR", "universe": "TOP2500", "sharpe": "1.5", "fitness": "1.1"},
            {"alpha_id": "S1", "region": "EUR", "universe": "TOP2500", "sharpe": "1.5", "fitness": "1.1"},
        ],
    )
    # Test fixture dir MUST be ignored
    _write_csv(
        synced / "test_fixture" / "screen_EUR.csv",
        ["alpha_id", "region", "universe", "sharpe", "fitness"],
        [{"alpha_id": "FAKE1", "region": "EUR", "universe": "TOP2500", "sharpe": "9.9", "fitness": "9.9"}],
    )

    out_dir = tmp_path / "out"
    overview = arb.build_all_region_packets(
        out_dir=out_dir,
        cov_dir=cov,
        ledger_path=ledger,
        synced_dir=synced,
        alphaforge_dir=tmp_path / "af_missing",
    )
    assert "CHN" in overview["excluded_regions"]
    assert "CHN" not in overview["regions"]
    assert not (out_dir / "CHN.json").exists()

    eur = json.loads((out_dir / "EUR.json").read_text(encoding="utf-8"))
    assert eur["optimization_ledger"]["eff_count"] == 1
    assert eur["optimization_ledger"]["ineff_count"] == 1
    assert len(eur["top_candidates"]) == 1  # deduped AAA11111
    assert eur["extra_run_summary"]["synced_screen_unique_alphas"] == 1  # deduped S1, ignored test_fixture
    assert eur["full_failures_top12"]["LOW_SUB_UNIVERSE_SHARPE"] == 7
