"""Mechanically enforced repository guardrails (converted from AGENTS.md prose)."""
from __future__ import annotations

import ast
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest

from wq_research_v2.expr_validator import ExprValidator
from wq_research_v2.ledger_store import LedgerStore
from wq_research_v2.pc_poller import PCPoller, classify_readonly_check_payload, parse_pc_histogram_records
from wq_research_v2.ra_evaluator import D1RAEvaluator
from wq_research_v2.sim_runner import WeightedSlotSemaphore, max_threads_for_region

V2_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = V2_ROOT.parent
SRC_DIR = V2_ROOT / "src" / "wq_research_v2"


def _iter_src_files() -> list[Path]:
    return sorted(SRC_DIR.glob("*.py"))


def test_ast_submission_transport_is_exclusive_to_the_explicit_job_os_plan() -> None:
    callers = []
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
                if func_name == "_post_planned_alpha_once":
                    callers.append(path.name)
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                # Allow docstrings/prompt strings mentioning `/submit` only if not an HTTP path template
                if "/alphas/" in node.value and node.value.rstrip("/").endswith("/submit"):
                    if "ZERO" not in node.value and "Never" not in node.value and "forbidden" not in node.value.lower():
                        raise AssertionError(f"Submit endpoint string literal forbidden in {path.name}: {node.value!r}")
    assert callers == ["job_os_submission_plan.py"]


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
    from wq_research_v2.runtime_control import RuntimeSnapshot
    from wq_research_v2.sim_runner import SimRunner

    assert max_threads_for_region("GLB") == 2
    for reg in ("EUR", "USA", "GBR", "IND", "ASI", "CHN"):
        assert max_threads_for_region(reg) == 4

    sem = WeightedSlotSemaphore(max_slots=8, region_caps={"GLB": 8, "EUR": 8})
    assert sem.region_caps["GLB"] == 2
    assert sem.region_caps["EUR"] == 4
    assert RuntimeSnapshot(region_batch_sizes={"GLB": 8}).effective_batch_size("GLB") == 6
    runner = SimRunner(None, None, None, max_slots=4, max_per_region=4, glb_slot_weight=1)
    weight = runner.slot_weight_for_region("GLB")
    for _ in range(3):
        assert runner.semaphore.try_acquire(weight, region="GLB")
    assert runner.semaphore.available == 1
    assert not runner.semaphore.try_acquire(weight, region="GLB")

    # Permanent Scheme B iron rule: JobOS outer concurrent slots strictly <= 4
    with pytest.raises(ValueError, match="1 to 4"):
        RuntimeSnapshot(max_slots=5)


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


def test_pc_histogram_decision_boundaries() -> None:
    # P11 regression guard: lock live 0.78 / <=10 / <=2 / 3-round boundaries
    pass_res = parse_pc_histogram_records({"max": 0.68, "records": [[0.6, 0.7, 3]]})
    assert pass_res["decision"] == "PC_PASS_STRICT"

    near_sparse = parse_pc_histogram_records(
        {"max": 0.76, "records": [[0.7, 0.75, 4], [0.75, 0.8, 3]]},
        prior_pc_opt_rounds=1,
    )
    assert near_sparse["decision"] == "PC_RESCUE_NEAR_SPARSE"

    crowded = parse_pc_histogram_records(
        {"max": 0.76, "records": [[0.7, 0.75, 9], [0.75, 0.8, 3]]},
        prior_pc_opt_rounds=0,
    )
    assert crowded["decision"] == "PC_ABANDON_CROWDED_OR_FAR"

    too_many_ge80 = parse_pc_histogram_records(
        {"max": 0.77, "records": [[0.7, 0.8, 2], [0.8, 0.9, 3]]},
        prior_pc_opt_rounds=0,
    )
    assert too_many_ge80["decision"] == "PC_ABANDON_CROWDED_OR_FAR"

    too_far = parse_pc_histogram_records(
        {"max": 0.79, "records": [[0.7, 0.8, 1]]},
        prior_pc_opt_rounds=0,
    )
    assert too_far["decision"] == "PC_ABANDON_CROWDED_OR_FAR"

    max_rounds = parse_pc_histogram_records(
        {"max": 0.74, "records": [[0.7, 0.75, 1]]},
        prior_pc_opt_rounds=3,
    )
    assert max_rounds["decision"] == "PC_ABANDON_MAX_ROUNDS_REACHED"


def test_ledger_reconcile_cap_and_unobserved_immutability(tmp_path: Path) -> None:
    # P05 regression guard: reconcile_attempts <= 1 enforced in SQLite CHECK,
    # and RESULTS_UNOBSERVED cannot be overwritten by restart/dedup writes.
    db_path = tmp_path / "ledger_reconcile.db"
    store = LedgerStore(db_path)
    try:
        store.create_batch(
            batch_id="b-rec",
            hypothesis_id="h-rec",
            queue_type="NORMAL",
            source_side="ADMIN_ORIGINAL",
            region="EUR",
            universe="TOP1200",
            delay=1,
            simulation_mode="FULL",
            slots_required=1,
        )
        base = {
            "task_id": "t-rec-1",
            "batch_id": "b-rec",
            "payload_fingerprint": "fp-rec-1",
            "canonical_dedup_key": "dk-rec-1",
            "source_side": "ADMIN_ORIGINAL",
            "queue_type": "NORMAL",
            "region": "EUR",
            "universe": "TOP1200",
            "delay": 1,
            "simulation_mode": "FULL",
            "expression": "rank(x)",
            "settings_json": "{}",
            "status": "RESULTS_UNOBSERVED",
            "reconcile_attempts": 1,
        }
        store.upsert_sim_task(base)
        for attempt_status in ("QUEUED", "DEDUP_SKIPPED", "SUBMITTED", "PENDING_RECONCILE"):
            store.upsert_sim_task({**base, "status": attempt_status})
            assert store.get_task_status("t-rec-1") == "RESULTS_UNOBSERVED"

        with pytest.raises(sqlite3.IntegrityError):
            store.upsert_sim_task({**base, "task_id": "t-rec-bad", "reconcile_attempts": 2})
    finally:
        store.close()


def test_chn_short_cost_dual_negative_mirage_guard() -> None:
    # P08 regression guard: CHN/TOP2000U high shorting cost must not blind-flip on negative Sharpe.
    ev = D1RAEvaluator()
    r_unpaired = ev.evaluate("C_NEG1", region="CHN", delay=1, sharpe=-2.1, fitness=-1.2, turnover=0.12, margin=0.002)
    assert r_unpaired.needs_sign_flip is False

    r_dual_neg = ev.evaluate(
        "C_NEG2", region="CHN", delay=1, sharpe=-2.1, reverse_sharpe=-1.9, fitness=-1.2, turnover=0.12, margin=0.002
    )
    assert r_dual_neg.needs_sign_flip is False
    assert any("CHN_DUAL_NEGATIVE_MIRAGE" in n for n in r_dual_neg.notes)

    r_asym = ev.evaluate(
        "C_ASYM", region="CHN", delay=1, sharpe=-1.8, reverse_sharpe=1.75, fitness=-1.0, turnover=0.12, margin=0.002
    )
    assert r_asym.needs_sign_flip is True


def test_no_conflicting_legacy_instruction_files_and_agents_concise() -> None:
    # P07/P11 anti-drift guard: forbid deleted conflicting instruction duplicates & bloated AGENTS.md
    for forbidden in ("CLAUDE.md", "CONTEXT.md", "goal/PIPELINE_FLOWCHART.md"):
        assert not (REPO_ROOT / forbidden).exists(), f"Conflicting/stale instruction file must stay deleted: {forbidden}"
    agents_md = REPO_ROOT / "AGENTS.md"
    assert agents_md.exists()
    content = agents_md.read_bytes()
    assert len(content) <= 3500, f"AGENTS.md grew too large ({len(content)} B > 3500 B); move rules to tests or docs"
    text = content.decode("utf-8")
    assert "auto-`PATCH" in text or "PATCH /alphas/{id}" in text
