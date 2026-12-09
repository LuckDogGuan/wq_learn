"""Unit tests for configurable wq_research_v2.pc_batch_harvester."""
from __future__ import annotations

import ast
import json
from pathlib import Path

from wq_research_v2.pc_batch_harvester import (
    DEFAULT_CONFIG_PATH,
    PCHarvesterConfig,
    compute_429_sleep_seconds,
    compute_eta_snapshot,
    count_ge070_alphas,
    effective_timeout_sec,
    load_timeout_registry,
    parse_args,
    save_timeout_registry,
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
    assert cfg_default.max_slots == 1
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


class _HeaderResponse:
    def __init__(self, headers):
        self.headers = headers


def test_compute_429_sleep_seconds_honours_retry_after():
    assert compute_429_sleep_seconds(_HeaderResponse({"Retry-After": "45"}), 25.0) == 45.0
    assert compute_429_sleep_seconds(_HeaderResponse({"Retry-After": "10"}), 25.0) == 25.0
    assert compute_429_sleep_seconds(_HeaderResponse({"Retry-After": "not-a-number"}), 25.0) == 25.0
    assert compute_429_sleep_seconds(_HeaderResponse({}), 25.0) == 25.0


def test_retry_timeout_config_cli_and_historical_timeout_extension(tmp_path: Path):
    cfg_default = PCHarvesterConfig.from_json(DEFAULT_CONFIG_PATH)
    assert cfg_default.retry_timeout_sec == 1800
    assert cfg_default.timeouts_filename == "pc_harvester_timeouts.json"

    custom = tmp_path / "custom_pc_retry.json"
    custom.write_text(json.dumps({"per_alpha_timeout_sec": 900}), encoding="utf-8")
    cfg = parse_args(["--config", str(custom), "--retry-timeout", "2400"])
    assert cfg.retry_timeout_sec == 2400

    prior_timeouts = {"A_HIST_TIMEOUT": 1}
    assert effective_timeout_sec(cfg_default, "A_HIST_TIMEOUT", prior_timeouts) == 1800
    assert effective_timeout_sec(cfg_default, "A_NEW", prior_timeouts) == 900

    path = tmp_path / "pc_harvester_timeouts.json"
    save_timeout_registry(path, {"A_HIST_TIMEOUT": 2})
    assert load_timeout_registry(path) == {"A_HIST_TIMEOUT": 2}


def test_default_check_is_disabled_and_ge070_counts_alphas():
    cfg_default = PCHarvesterConfig.from_json(DEFAULT_CONFIG_PATH)
    assert cfg_default.check_fallback_interval_sec == 0.0
    assert cfg_default.verify_check_on_pass is False

    cfg_cli = parse_args(["--priority-ids", "A1,A2", "--verify-check-on-pass"])
    assert cfg_cli.priority_ids == ("A1", "A2")
    assert cfg_cli.verify_check_on_pass is True

    recs = [[0.60, 0.70, 5], [0.70, 0.80, 4], [0.80, 0.90, 2]]
    assert count_ge070_alphas(recs) == 6
