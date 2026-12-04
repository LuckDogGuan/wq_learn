"""Unit tests for configurable wq_research_v2.pc_batch_harvester."""
from __future__ import annotations

import ast
import json
from pathlib import Path

from wq_research_v2.pc_batch_harvester import (
    DEFAULT_CONFIG_PATH,
    PCHarvesterConfig,
    compute_eta_snapshot,
    parse_args,
)

MODULE_PATH = Path(__file__).resolve().parents[1] / "src" / "wq_research_v2" / "pc_batch_harvester.py"


def test_ast_and_no_submit_endpoint():
    src = MODULE_PATH.read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            assert "/submit" not in node.value


def test_config_file_loads_and_cli_overrides_work(tmp_path: Path):
    cfg_default = PCHarvesterConfig.from_json(DEFAULT_CONFIG_PATH)
    assert cfg_default.max_slots == 2
    assert cfg_default.per_alpha_timeout_sec == 900
    assert cfg_default.poll_interval_sec == 15.0

    custom = tmp_path / "custom_pc.json"
    custom.write_text(json.dumps({"max_slots": 1, "per_alpha_timeout_sec": 600}), encoding="utf-8")
    cfg = parse_args(["--config", str(custom), "--slots", "2", "--poll-interval", "20", "--no-auto-patch"])
    assert cfg.max_slots == 2
    assert cfg.per_alpha_timeout_sec == 600
    assert cfg.poll_interval_sec == 20.0
    assert cfg.auto_patch_on_pass is False


def test_eta_snapshot_scales_by_slots():
    cfg1 = PCHarvesterConfig(max_slots=1, per_alpha_timeout_sec=900)
    cfg2 = PCHarvesterConfig(max_slots=2, per_alpha_timeout_sec=900)
    s1 = compute_eta_snapshot(
        cfg=cfg1, active_map={"A1": 900.0}, q_idx=1, total_q=10,
        resolved_new=0, pass_new=0, timed_out=0, resolve_durations=[120.0, 240.0], t_global=800.0, now_ts=1000.0,
    )
    s2 = compute_eta_snapshot(
        cfg=cfg2, active_map={"A1": 900.0, "A2": 950.0}, q_idx=2, total_q=10,
        resolved_new=0, pass_new=0, timed_out=0, resolve_durations=[120.0, 240.0], t_global=800.0, now_ts=1000.0,
    )
    assert s1["remaining_alphas"] == 10
    assert s2["remaining_alphas"] == 10
    assert s1["est_remaining_minutes"] == 30.0
    assert s2["est_remaining_minutes"] == 15.0
    assert s2["active_alphas"] == {"A1": 100.0, "A2": 50.0}
