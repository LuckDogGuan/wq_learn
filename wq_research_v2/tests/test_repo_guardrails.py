"""Mechanically enforced repository guardrails (converted from AGENTS.md prose)."""
from __future__ import annotations

import ast
from pathlib import Path
from types import SimpleNamespace

import pytest

from wq_research_v2.expr_validator import ExprValidator
from wq_research_v2.ledger_store import LedgerStore
from wq_research_v2.pc_poller import PCPoller, classify_readonly_check_payload
from wq_research_v2.sim_runner import WeightedSlotSemaphore, max_threads_for_region

V2_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = V2_ROOT / "src" / "wq_research_v2"


def _iter_src_files() -> list[Path]:
    return sorted(SRC_DIR.glob("*.py"))


def test_ast_no_submit_outside_auth_guard() -> None:
    for path in _iter_src_files():
        src = path.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(path))
        if path.name == "auth_session.py":
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                func_name = ""
                if isinstance(node.func, ast.Name):
                    func_name = node.func.id
                elif isinstance(node.func, ast.Attribute):
                    func_name = node.func.attr
                assert func_name != "submit_alpha", f"submit_alpha forbidden in {path.name}"
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                # Allow docstrings/prompt strings mentioning `/submit` only if not an HTTP path template
                if "/alphas/" in node.value and node.value.rstrip("/").endswith("/submit"):
                    if "ZERO" not in node.value and "Never" not in node.value and "forbidden" not in node.value.lower():
                        raise AssertionError(f"Submit endpoint string literal forbidden in {path.name}: {node.value!r}")


def test_ast_no_secret_logging_or_insecure_defaults() -> None:
    for path in _iter_src_files():
        src = path.read_text(encoding="utf-8")
        assert "verify=False" not in src, f"verify=False forbidden in {path.name}"
        assert "127.0.0.1:7897" not in src, f"Hardcoded proxy forbidden in {path.name}"
        tree = ast.parse(src, filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "print":
                dumped = ast.dump(node)
                assert "WQ_PASSWORD" not in dumped and "password" not in dumped.lower(), (
                    f"Must not print credentials in {path.name}"
                )


def test_ast_no_writes_to_protected_readonly_dirs() -> None:
    write_methods = {"write_text", "write_bytes", "unlink", "rmdir", "mkdir", "replace", "rename"}
    for path in _iter_src_files():
        src = path.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if node.func.attr in write_methods:
                    call_src = ast.get_source_segment(src, node) or ""
                    assert "runtime_data" not in call_src and "reference/" not in call_src, (
                        f"Forbidden write call targeting protected dir in {path.name}: {call_src}"
                    )


def test_d1_only_and_decision3_enforced_in_validator() -> None:
    v = ExprValidator()
    base = {
        "region": "EUR",
        "universe": "TOP1200",
        "delay": 1,
        "neutralization": "SUBINDUSTRY",
        "decay": 0,
        "truncation": 0.08,
        "visualization": False,
    }
    assert not v.validate("rank(close)", {**base, "delay": 0}).valid
    for bad in [
        "rank(a) + rank(b)",
        "add(rank(a), rank(b))",
        "rank(a) * rank(b)",
        "multiply(rank(a), rank(b))",
        "trade_when(volume > 0, rank(a), -1)",
        "ts_target_tvr_decay(rank(a), lambda_max=1.5, target_tvr=0.02)",
    ]:
        rep = v.validate(bad, base)
        assert not rep.valid, f"Expected validator rejection for {bad}"


def test_region_concurrency_caps_glb_3_others_4() -> None:
    assert max_threads_for_region("GLB") == 3
    for reg in ("EUR", "USA", "GBR", "IND", "ASI", "CHN"):
        assert max_threads_for_region(reg) == 4

    sem = WeightedSlotSemaphore(max_slots=8, region_caps={"GLB": 8, "EUR": 8})
    assert sem.region_caps["GLB"] == 3
    assert sem.region_caps["EUR"] == 4


def test_ledger_completed_full_is_immutable(tmp_path: Path) -> None:
    db_path = tmp_path / "ledger.db"
    store = LedgerStore(db_path)
    try:
        store.create_batch(
            batch_id="b-1",
            hypothesis_id="h-1",
            queue_type="NORMAL",
            source_side="ADMIN_ORIGINAL",
            region="EUR",
            universe="TOP1200",
            delay=1,
            simulation_mode="FULL",
            slots_required=1,
        )
        base_task = {
            "task_id": "t-immutable-1",
            "batch_id": "b-1",
            "payload_fingerprint": "fp-1",
            "canonical_dedup_key": "dk-1",
            "source_side": "ADMIN_ORIGINAL",
            "queue_type": "NORMAL",
            "region": "EUR",
            "universe": "TOP1200",
            "delay": 1,
            "simulation_mode": "FULL",
            "expression": "rank(x)",
            "settings_json": "{}",
            "status": "COMPLETED_FULL",
            "alpha_id": "Alpha123",
            "sharpe": 1.75,
        }
        store.upsert_sim_task(base_task)
        # Restart dedup / queue attempt must NOT overwrite COMPLETED_FULL
        for attempt_status in ("DEDUP_SKIPPED", "QUEUED", "SYNTAX_ERROR", "SUBMITTED"):
            store.upsert_sim_task({**base_task, "status": attempt_status})
            assert store.get_task_status("t-immutable-1") == "COMPLETED_FULL"
    finally:
        store.close()


def test_pc_poller_empty_200_never_false_passes() -> None:
    fake_client = SimpleNamespace(
        get=lambda url, timeout=30: SimpleNamespace(status_code=200, text="", headers={})
    )
    res = PCPoller(fake_client).poll_once("AlphaEmpty200", "EUR", include_check=False)
    assert res.status == "PENDING_PC_COMPUTING"
    assert res.pc_max is None

    status, fails, msg = classify_readonly_check_payload(200, "")
    assert status == "PENDING"
    assert fails == []
    assert "Empty" in msg
