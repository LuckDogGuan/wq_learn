#!/usr/bin/env python3
"""Unit tests for conversation & document summary ledgers, guards, and AGY CLI matching."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "analysis"))

import build_summary_ledgers as bsl  # noqa: E402
import merge_summary_proposals as msp  # noqa: E402
import render_experience_topics as ret  # noqa: E402
import summary_ledger_lib as sll  # noqa: E402


def _make_conv(status: str = "summarized", sha: str = "abc123", conflicts: list[str] | None = None) -> dict:
    return {
        "session_id": "11111111-2222-3333-4444-555555555555",
        "system": "codex",
        "title": "EUR fundamental optimization",
        "created_at_utc": "2026-12-10T00:00:00+00:00",
        "updated_at_utc": "2026-12-10T01:00:00+00:00",
        "parent_session_id": None,
        "is_subagent": False,
        "step_or_record_count": 50,
        "research_hit_count": 20,
        "keyword_indexed": True,
        "content_sha256": sha,
        "priority_tier": "A",
        "summary_status": status,
        "scope_class": "general_optimization",
        "skip_reason": "",
        "local_doc_refs": [],
        "summarized_at": "2026-12-22T00:00:00+00:00" if status == "summarized" else "",
        "summarized_by": "dsh-flash:high" if status == "summarized" else "",
        "contributed_rule_ids": ["wq-exp-001"],
        "contributed_skill_sections": [],
        "conflict_rule_ids": conflicts or [],
        "conflict_reopen_reason": "test conflict" if conflicts else "",
        "notes": "",
    }


def test_hard_skip_and_conflict_reopen_invariants():
    rec = _make_conv("summarized", sha="hash_v1")
    assert sll.should_skip_item(rec, current_content_sha256="hash_v1")[0] is True
    # Content grew -> delta_pending, NOT skipped
    skip, why = sll.should_skip_item(rec, current_content_sha256="hash_v2")
    assert skip is False and why == "content_changed_delta_pending"

    # Hard skip on covered_by_local_doc / screened_project_only / external_deferred
    for st in ("covered_by_local_doc", "screened_project_only", "screened_no_signal", "duplicate_absorbed", "external_deferred"):
        assert sll.should_skip_item(_make_conv(st))[0] is True

    # Conflict forces reopen and bypasses hard skip
    reopened = sll.mark_conflict_reopen(rec, ["wq-exp-001"], "contradicts new controlled ablation")
    assert reopened["summary_status"] == "conflict_reopen"
    assert sll.should_skip_item(reopened, current_content_sha256="hash_v1")[0] is False

    # Resolving conflict restores hard skip and preserves audit note
    closed = sll.resolve_conflict_reopen(reopened, restore_status="summarized", resolution_note="kept both with scope split")
    assert closed["summary_status"] == "summarized"
    assert closed["conflict_rule_ids"] == []
    assert "conflict_resolved" in closed["notes"]
    assert sll.should_skip_item(closed, current_content_sha256="hash_v1")[0] is True


def test_agy_cli_local_doc_matcher():
    st, refs, reason = sll.match_agy_cli_local_docs(
        title="",
        preview="你是 WorldQuant BRAIN 路线 ⑦「AGY+JobOS 全自动锻造学习闭环」(agy_os_autopilot_v1) 第 1 代主控 Agent",
        local_autopilot_docs=["docs/agy_os_autopilot/agy_os_autopilot_log.md"],
        desktop_ids=set(),
        session_id="aaaa",
    )
    assert st == "covered_by_local_doc"
    assert "docs/agy_os_autopilot/agy_os_autopilot_log.md" in refs
    assert "autopilot" in reason

    st2, _, _ = sll.match_agy_cli_local_docs(
        title="",
        preview="/plan Reply with exactly AGY_QUOTA_OK. Do not use any tools.",
        local_autopilot_docs=[],
        desktop_ids=set(),
        session_id="bbbb",
    )
    assert st2 == "screened_no_signal"

    st3, refs3, _ = sll.match_agy_cli_local_docs(
        title="Some Desktop Session",
        preview="continue",
        local_autopilot_docs=[],
        desktop_ids={"cccc"},
        session_id="cccc",
    )
    assert st3 == "covered_by_local_doc"
    assert refs3 == ["antigravity_desktop:cccc"]


def test_project_leakage_firewall_and_merge():
    assert sll.detect_project_leakage("在广州服务器上用 JobOS 跑路线⑧并更新 ACTIVE OS=121") != []
    assert sll.detect_project_leakage("将 ts_decay_linear 放在双支 min(rank(A), rank(B)) 外层可降低换手并提升稳健性") == []

    worker_items = [
        {
            "item_id": "codex:11111111-2222-3333-4444-555555555555",
            "recommended_status": "summarized",
            "scope_class": "mixed",
            "candidate_claims": [
                {
                    "claim": "使用 quantile(x, driver=gaussian) 塑形比直接拉长 decay 更有利于降 PC 且保持信号锐度",
                    "relation_to_existing": "new",
                    "related_rule_ids": [],
                },
                {
                    "claim": "必须在广州服务器 systemd 里把路线⑦与 JobOS 队列分开跑",
                    "relation_to_existing": "new",
                    "related_rule_ids": [],
                },
                {
                    "claim": "在某地区长 decay 对 PC 反而有效",
                    "relation_to_existing": "conflicts",
                    "related_rule_ids": ["wq-exp-001"],
                },
            ],
        }
    ]
    merged = msp.filter_and_dedupe_claims(worker_items)
    assert len(merged["accepted_general_claims"]) == 1
    assert len(merged["rejected_project_leakage"]) == 1
    assert len(merged["conflict_candidates"]) == 1


def test_protected_path_guard():
    with pytest.raises(ValueError):
        sll.assert_safe_path(REPO_ROOT / "Password" / "config.yaml")
    with pytest.raises(ValueError):
        sll.assert_safe_path(REPO_ROOT / "reference" / "something.md")
    with pytest.raises(ValueError):
        sll.assert_safe_path(REPO_ROOT / "auth.json")


def test_build_document_records_dedupe_and_idempotency(tmp_path: Path):
    # Create synthetic mini-repo
    (tmp_path / ".agents" / "skills" / "s1").mkdir(parents=True)
    (tmp_path / ".agents" / "skills" / "s1" / "SKILL.md").write_text("# Skill", encoding="utf-8")
    (tmp_path / "data" / "forum_kb").mkdir(parents=True)
    (tmp_path / "data" / "forum_kb" / "post1.md").write_text("# Forum Post", encoding="utf-8")
    (tmp_path / "staging" / "playbooks").mkdir(parents=True)
    (tmp_path / "staging" / "playbooks" / "alpha_opt.md").write_text("# Alpha Optimization Guide\nSharpe and Fitness", encoding="utf-8")
    (tmp_path / "docs" / "memory").mkdir(parents=True)
    (tmp_path / "docs" / "memory" / "alpha_opt_copy.md").write_text("# Alpha Optimization Guide\nSharpe and Fitness", encoding="utf-8")

    recs = bsl.build_document_records({}, {}, {}, repo_root=tmp_path)
    by_p = {r["rel_path"]: r for r in recs}
    assert by_p[".agents/skills/s1/SKILL.md"]["summary_status"] == "summarized"
    assert by_p["data/forum_kb/post1.md"]["summary_status"] == "external_deferred"
    # Exact SHA-256 duplicate: one pending, one duplicate_absorbed
    dup_statuses = sorted([
        by_p["staging/playbooks/alpha_opt.md"]["summary_status"],
        by_p["docs/memory/alpha_opt_copy.md"]["summary_status"],
    ])
    assert dup_statuses == ["duplicate_absorbed", "pending"]

    # Mark pending as summarized and re-run -> idempotent hard skip preserves summarized
    for r in recs:
        if r["summary_status"] == "pending":
            r["summary_status"] = "summarized"
            r["summarized_at"] = "2026-12-22T00:00:00+00:00"
    recs2 = bsl.build_document_records({r["rel_path"]: r for r in recs}, {}, {}, repo_root=tmp_path)
    assert all(r["summary_status"] != "pending" for r in recs2)


def test_render_overview_and_split_lists(tmp_path: Path):
    conv = [_make_conv("summarized"), _make_conv("pending", sha="xyz")]
    conv[1]["session_id"] = "22222222-2222-3333-4444-555555555555"
    conv[1]["system"] = "antigravity_cli"
    conv[1]["summary_status"] = "covered_by_local_doc"
    conv[1]["local_doc_refs"] = ["docs/agy_os_autopilot/agy_os_autopilot_log.md"]
    doc = [
        {
            "rel_path": "docs/test.md",
            "dir_group": "docs",
            "doc_tier": "core_candidate",
            "size_bytes": 100,
            "content_sha256": "aaa",
            "summary_status": "pending",
            "scope_class": "general_optimization",
            "duplicate_of": "",
            "absorbed_into": [],
            "skip_reason": "",
            "summarized_at": "",
            "summarized_by": "",
            "conflict_rule_ids": [],
            "conflict_reopen_reason": "",
            "notes": "",
        }
    ]
    overview = tmp_path / "overview.md"
    split = tmp_path / "lists"
    stats = sll.render_overview_and_split_lists(conv, doc, overview_path=overview, split_dir=split)
    assert stats["conv_total"] == 2
    assert overview.is_file()
    assert (split / "清单_Codex.md").is_file()
    assert (split / "清单_AGY_CLI.md").is_file()
    assert (split / "清单_本地文档.md").is_file()


def test_render_experience_topics_from_rules(tmp_path: Path):
    rules_file = tmp_path / "rules.jsonl"
    rules_file.write_text(
        json.dumps({
            "id": "demo-op-rule",
            "category": "operators",
            "rule": "demo rule",
            "generality": "universal_by_definition",
            "basis": "formal_definition",
            "confidence": "high",
            "status": "active",
            "scope": {"delay": [1]},
            "reuse_instruction": "demo reuse",
            "counterexamples": "none",
        }, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    out_dir = tmp_path / "topics"
    counts = ret.render_topics(rules_path=rules_file, topics_dir=out_dir, today="2026-12-22")
    assert counts["operators-and-layers.md"] == 1
    assert (out_dir / "README.md").is_file()
    assert "delay=1" in (out_dir / "operators-and-layers.md").read_text(encoding="utf-8")
