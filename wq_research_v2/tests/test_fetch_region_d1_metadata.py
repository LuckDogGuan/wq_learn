"""Unit tests for fetch_region_d1_metadata.py."""
from __future__ import annotations

import importlib.util
from pathlib import Path

SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "fetch_region_d1_metadata.py"
SPEC = importlib.util.spec_from_file_location("fetch_region_d1_metadata", SCRIPT_PATH)
assert SPEC and SPEC.loader
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


class _DummyScreener:
    def __init__(self, blocked: set[tuple[str, str]]):
        self._blocked = blocked

    def is_dataset_blacklisted(self, region: str, dataset_id: str) -> tuple[bool, str]:
        return ((region, dataset_id) in self._blocked, "blocked")


def test_select_diverse_datasets_round_robin_and_blacklist() -> None:
    rows = [
        {"id": "news_bad", "category": {"id": "news"}, "fieldCount": 10, "coverage": 0.95, "pyramidMultiplier": 1.6, "valueScore": 8},
        {"id": "news_1", "category": {"id": "news"}, "fieldCount": 10, "coverage": 0.90, "pyramidMultiplier": 1.5, "valueScore": 7},
        {"id": "news_2", "category": {"id": "news"}, "fieldCount": 10, "coverage": 0.85, "pyramidMultiplier": 1.4, "valueScore": 6},
        {"id": "sent_1", "category": {"id": "sentiment"}, "fieldCount": 12, "coverage": 0.92, "pyramidMultiplier": 1.6, "valueScore": 9},
        {"id": "low_cov", "category": {"id": "macro"}, "fieldCount": 10, "coverage": 0.30, "pyramidMultiplier": 1.8, "valueScore": 9},
        {"id": "tiny", "category": {"id": "earnings"}, "fieldCount": 1, "coverage": 0.95, "pyramidMultiplier": 1.5, "valueScore": 7},
    ]
    screener = _DummyScreener({("USA", "news_bad")})
    selected = MOD.select_diverse_datasets(rows, region="USA", screener=screener, max_datasets=3)
    assert [r["id"] for r in selected] == ["news_1", "sent_1", "news_2"]


def test_write_region_metadata_snapshot_validates_with_multiday_queue(tmp_path: Path) -> None:
    fields = [
        {
            "id": "f_alpha_1",
            "dataset": {"id": "news10"},
            "category": {"id": "news"},
            "region": "USA",
            "universe": "TOP3000",
            "delay": 1,
            "type": "MATRIX",
            "coverage": 0.91,
            "dateCoverage": 0.88,
            "description": "Test field",
        }
    ]
    out_path, count = MOD.write_region_metadata_snapshot(
        tmp_path,
        region="USA",
        universe="TOP3000",
        fields=fields,
        source="unit test export",
    )
    assert out_path == tmp_path / "metadata" / "USA.json"
    assert count == 1
