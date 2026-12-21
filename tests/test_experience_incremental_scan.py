"""Unit tests for the S6 incremental conversation scan tool.

Every test uses temporary fixtures. No real session container, watermark,
rule library, or platform endpoint is touched.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "analysis" / "experience_incremental_scan.py"
if str(SCRIPT.parent) not in sys.path:
    sys.path.insert(0, str(SCRIPT.parent))

import experience_incremental_scan as scanner  # noqa: E402

NOW = "2026-12-21T12:00:00+00:00"
WM_TS = "2026-12-20T10:00:00+00:00"
WORKSPACE = r"C:\Wq\WorldQuant Brain"


def _event(role: str, text: str, locator: str) -> dict:
    return {"role": role, "text": text, "locator": locator}


def _session(
    session_id: str,
    ts: str,
    events: list[dict] | None = None,
    *,
    system: str = "Codex",
    workspace: str = WORKSPACE,
    title: str | None = None,
    status: str | None = None,
) -> dict:
    payload = {
        "id": session_id,
        "system": system,
        "title": title or session_id,
        "workspace": workspace,
        "last_event_timestamp": ts,
        "events": events or [],
    }
    if status:
        payload["status"] = status
    return payload


def _write_sources(path: Path, sessions: list[dict]) -> None:
    text = "\n".join(json.dumps(item, ensure_ascii=False) for item in sessions)
    path.write_text(text + "\n", encoding="utf-8")


def _write_watermark(
    path: Path,
    *,
    codex_ts: str = WM_TS,
    processed: list[str] | None = None,
    idle_hours: float = 2,
    excluded: list[str] | None = None,
) -> dict:
    payload = {
        "schema_version": 1,
        "updated_at": "2026-12-18T01:30:00+00:00",
        "idle_threshold_hours": idle_hours,
        "schedule_enabled": False,
        "excluded_session_ids": excluded or [],
        "sources": {
            "codex": {
                "last_event_timestamp": codex_ts,
                "processed_session_ids": processed or [],
            },
            "antigravity_desktop": {
                "last_event_timestamp": "2026-12-18T01:30:00+00:00",
                "processed_session_ids": [],
            },
            "antigravity_cli": {
                "last_event_timestamp": "2026-12-16T04:18:00+00:00",
                "processed_session_ids": [],
            },
        },
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def _run_cli(args: list[str]):
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    summary = None
    if proc.returncode == 0 and proc.stdout.strip():
        try:
            summary = json.loads(proc.stdout)
        except json.JSONDecodeError:
            summary = None
    return proc, summary


def test_watermark_filter_skips_old_and_selects_new(tmp_path):
    sources = tmp_path / "sources.jsonl"
    wm = tmp_path / "watermark.json"
    out = tmp_path / "proposal.md"
    sessions = [
        _session("sess-old", "2026-12-20T09:00:00+00:00", [_event("user", "不要用旧模板", "step:1")]),
        _session("sess-equal", "2026-12-20T10:00:00+00:00", [_event("user", "不要用旧模板", "step:1")]),
        _session("sess-new", "2026-12-20T11:00:00+00:00", [_event("user", "不要用旧模板", "step:1")]),
    ]
    _write_sources(sources, sessions)
    _write_watermark(wm, processed=["sess-equal"])
    proc, summary = _run_cli([
        "--sources-json", str(sources), "--watermark", str(wm), "--output", str(out),
        "--dry-run", "--now", NOW,
    ])
    assert proc.returncode == 0, proc.stderr
    assert summary is not None
    assert [item["id"] for item in summary["sessions"]] == ["sess-new"]
    reasons = summary["input"]["skip_reasons"]
    assert reasons.get("below_watermark") == 1
    assert reasons.get("processed_not_updated") == 1


def test_idle_threshold_two_hours_inclusive(tmp_path):
    sources = tmp_path / "sources.jsonl"
    wm = tmp_path / "watermark.json"
    out = tmp_path / "proposal.md"
    sessions = [
        _session("too-fresh", "2026-12-21T10:30:00+00:00", []),
        _session("exact-2h", "2026-12-21T10:00:00+00:00", []),
        _session("over-2h", "2026-12-21T09:59:00+00:00", []),
    ]
    _write_sources(sources, sessions)
    _write_watermark(wm, codex_ts="2026-12-19T00:00:00+00:00")
    proc, summary = _run_cli([
        "--sources-json", str(sources), "--watermark", str(wm), "--output", str(out),
        "--now", NOW,
    ])
    assert proc.returncode == 0, proc.stderr
    selected = {item["id"] for item in summary["sessions"]}
    assert selected == {"exact-2h", "over-2h"}
    assert summary["input"]["skip_reasons"].get("not_idle") == 1


def test_excludes_current_audit_session_and_explicit_ids(tmp_path):
    sources = tmp_path / "sources.jsonl"
    wm = tmp_path / "watermark.json"
    out = tmp_path / "proposal.md"
    sessions = [
        _session("audit-self", "2026-12-20T11:00:00+00:00", [_event("user", "不要泄露", "step:1")]),
        _session("explicit-skip", "2026-12-20T11:00:00+00:00", []),
        _session("index-excluded", "2026-12-20T11:00:00+00:00", [], status="excluded_current_audit"),
        _session("keep-me", "2026-12-20T11:00:00+00:00", []),
    ]
    _write_sources(sources, sessions)
    _write_watermark(wm)
    proc, summary = _run_cli([
        "--sources-json", str(sources), "--watermark", str(wm), "--output", str(out),
        "--exclude-id", "audit-self", "--exclude-id", "explicit-skip", "--now", NOW,
    ])
    assert proc.returncode == 0, proc.stderr
    assert [item["id"] for item in summary["sessions"]] == ["keep-me"]
    assert summary["input"]["skip_reasons"].get("excluded_id") == 3


def test_workspace_filter_and_source_system_normalization(tmp_path):
    sources = tmp_path / "sources.jsonl"
    wm = tmp_path / "watermark.json"
    out = tmp_path / "proposal.md"
    sessions = [
        _session("non-wq", "2026-12-20T11:00:00+00:00", [], workspace=r"C:\Other\Project"),
        _session(
            "agy-cli", "2026-12-17T00:00:00+00:00",
            [_event("user", "不要用旧模板", "step:2")],
            system="antigravity-cli",
        ),
    ]
    _write_sources(sources, sessions)
    _write_watermark(wm)
    proc, summary = _run_cli([
        "--sources-json", str(sources), "--watermark", str(wm), "--output", str(out),
        "--now", NOW,
    ])
    assert proc.returncode == 0, proc.stderr
    assert [item["id"] for item in summary["sessions"]] == ["agy-cli"]
    assert summary["sessions"][0]["system"] == "antigravity_cli"
    assert summary["input"]["skip_reasons"].get("not_worldquant") == 1


def test_injection_text_filtered_and_secrets_redacted(tmp_path):
    sources = tmp_path / "sources.jsonl"
    wm = tmp_path / "watermark.json"
    out = tmp_path / "proposal.md"
    injected = (
        "# AGENTS.md instructions for C:\\Wq\\WorldQuant Brain\\AGENTS.md\n"
        "<environment_context>\nSYSTEM_INJECTED_TOKEN=ABCD\n</environment_context>\n"
        "不要再用 ts_decay_linear(66)，改为 ts_mean(5)。"
    )
    secrets = (
        "我的邮箱是 trader@example.com，密码 password=SuperSecret123，"
        "配置在 C:\\Wq\\Password\\auth.json，请勿提交。"
    )
    session = _session(
        "sess-redact",
        "2026-12-20T11:00:00+00:00",
        [
            _event("user", injected, "step:0"),
            _event("user", secrets, "step:1"),
            _event("assistant", "使用 ts_mean(5) 后 Sharpe 从 1.20 提升到 1.85，有效；Alpha ID 9q876RQ1。", "step:2"),
        ],
    )
    _write_sources(sources, [session])
    _write_watermark(wm)
    proc, summary = _run_cli([
        "--sources-json", str(sources), "--watermark", str(wm), "--output", str(out),
        "--now", NOW,
    ])
    assert proc.returncode == 0, proc.stderr
    assert summary["sessions"][0]["alpha_id_count"] == 1
    markdown = out.read_text(encoding="utf-8")
    assert "不要再用 ts_decay_linear(66)" in markdown
    for forbidden in [
        "AGENTS.md instructions", "environment_context", "SYSTEM_INJECTED_TOKEN",
        "SuperSecret123", "trader@example.com", "Password\\auth.json",
    ]:
        assert forbidden not in markdown
    assert "[REDACTED_EMAIL]" in markdown
    assert "password=[REDACTED]" in markdown
    assert "[REDACTED_PATH]" in markdown
    assert "9q876RQ1" in markdown
    assert "待台账核实" in markdown


def test_redact_and_clean_helpers():
    raw = "password=abc12345 email demo@example.com path C:\\Wq\\Password\\auth.json token=ghp_ABCDEFGH1234"
    cleaned = scanner.redact_sensitive(raw)
    assert "abc12345" not in cleaned
    assert "demo@example.com" not in cleaned
    assert "ghp_ABCDEFGH1234" not in cleaned
    assert "[REDACTED_EMAIL]" in cleaned
    assert "[REDACTED_PATH]" in cleaned
    injected = "# AGENTS.md instructions\n<environment_context>hidden</environment_context>\n只保留 EUR。"
    assert scanner.clean_message_text(injected, "user") == "只保留 EUR。"
    assert scanner.clean_message_text("secret", "system") == ""


def test_duplicate_fingerprints_deduplicated(tmp_path):
    sources = tmp_path / "sources.jsonl"
    wm = tmp_path / "watermark.json"
    out = tmp_path / "proposal.md"
    message = "使用 ts_mean(5) 后 Sharpe 从 1.20 提升到 1.85，有效；Alpha ID 9q876RQ1。"
    spaced = "使用 ts_mean(5) 后   Sharpe 从 1.20 提升到 1.85，有效；Alpha ID 9q876RQ1。"
    session = _session(
        "sess-dup",
        "2026-12-20T11:00:00+00:00",
        [
            _event("assistant", message, "step:2"),
            _event("assistant", message, "step:3"),
            _event("assistant", spaced, "step:4"),
        ],
    )
    _write_sources(sources, [session])
    _write_watermark(wm)
    proc, summary = _run_cli([
        "--sources-json", str(sources), "--watermark", str(wm), "--output", str(out),
        "--now", NOW,
    ])
    assert proc.returncode == 0, proc.stderr
    case = summary["sessions"][0]
    assert case["category_unique_counts"]["effective"] == 1
    assert case["category_unique_counts"]["metrics"] == 1
    assert summary["dedup"]["duplicates_removed"] >= 2
    assert scanner.fingerprint_text("Alpha   Sharpe") == scanner.fingerprint_text("alpha sharpe")


def test_dry_run_default_does_not_advance_watermark(tmp_path):
    sources = tmp_path / "sources.jsonl"
    wm = tmp_path / "watermark.json"
    out = tmp_path / "proposal.md"
    sessions = [_session("sess-new", "2026-12-20T11:00:00+00:00", [_event("assistant", "Sharpe 从 1.0 提升到 1.5，有效。", "step:1")])]
    _write_sources(sources, sessions)
    _write_watermark(wm, codex_ts="2026-12-19T00:00:00+00:00", processed=["old-id"])
    before = wm.read_bytes()
    proc, summary = _run_cli([
        "--sources-json", str(sources), "--watermark", str(wm), "--output", str(out),
        "--now", NOW,
    ])
    assert proc.returncode == 0, proc.stderr
    assert summary["dry_run"] is True
    assert summary["watermark_advanced"] is False
    assert wm.read_bytes() == before
    assert out.is_file()
    assert not (tmp_path / "rules.jsonl").exists()


def test_advance_watermark_updates_timestamp_and_ids(tmp_path):
    sources = tmp_path / "sources.jsonl"
    wm = tmp_path / "watermark.json"
    out = tmp_path / "proposal.md"
    sessions = [
        _session("new-a", "2026-12-20T11:00:00+00:00", []),
        _session("new-b", "2026-12-20T12:00:00+00:00", []),
    ]
    _write_sources(sources, sessions)
    _write_watermark(wm, codex_ts="2026-12-19T00:00:00+00:00", processed=["old-id"])
    proc, summary = _run_cli([
        "--sources-json", str(sources), "--watermark", str(wm), "--output", str(out),
        "--advance-watermark", "--now", NOW,
    ])
    assert proc.returncode == 0, proc.stderr
    assert summary["dry_run"] is False
    assert summary["watermark_advanced"] is True
    data = json.loads(wm.read_text(encoding="utf-8"))
    codex = data["sources"]["codex"]
    assert codex["last_event_timestamp"] == "2026-12-20T12:00:00+00:00"
    assert set(codex["processed_session_ids"]) == {"old-id", "new-a", "new-b"}
    assert codex["processed_session_count"] == 3
    assert data["updated_at"] == NOW
    assert data["schedule_enabled"] is False
    assert data["sources"]["antigravity_desktop"]["last_event_timestamp"] == "2026-12-18T01:30:00+00:00"


def test_dry_run_and_advance_flags_are_mutually_exclusive(tmp_path):
    sources = tmp_path / "sources.jsonl"
    wm = tmp_path / "watermark.json"
    out = tmp_path / "proposal.md"
    _write_sources(sources, [])
    _write_watermark(wm)
    proc, summary = _run_cli([
        "--sources-json", str(sources), "--watermark", str(wm), "--output", str(out),
        "--dry-run", "--advance-watermark", "--now", NOW,
    ])
    assert proc.returncode != 0
    assert summary is None


def test_case_card_structure_complete(tmp_path):
    sources = tmp_path / "sources.jsonl"
    wm = tmp_path / "watermark.json"
    out = tmp_path / "proposal.md"
    session = _session(
        "sess-card",
        "2026-12-20T11:00:00+00:00",
        [
            _event("user", "不要用 ts_decay_linear(66)，改为 ts_mean(5)。", "step:0"),
            _event("assistant", "使用 ts_mean(5) 后 Sharpe 从 1.20 提升到 1.85，有效；Alpha ID 9q876RQ1。", "step:1"),
            _event("assistant", "ts_decay_linear(66) 方案失败，Sharpe 0.42 未达标，已排除。", "step:2"),
            _event("assistant", "规则：PC >= 0.7 时必须先做相关性剪枝。", "step:3"),
        ],
    )
    _write_sources(sources, [session])
    _write_watermark(wm)
    proc, summary = _run_cli([
        "--sources-json", str(sources), "--watermark", str(wm), "--output", str(out),
        "--now", NOW,
    ])
    assert proc.returncode == 0, proc.stderr
    markdown = out.read_text(encoding="utf-8")
    assert "未合入 L1" in markdown
    assert "未推进水位" in markdown
    assert "### 案例卡 1" in markdown
    for heading in [
        "#### 起点状态",
        "#### 用户约束",
        "#### 用户纠正（原话线索）",
        "#### 有效动作线索",
        "#### 无效动作线索",
        "#### 规则候选线索（未入 L1）",
        "#### 指标与 ID 线索",
        "#### 证据定位",
        "#### 待人工审阅确认项",
    ]:
        assert heading in markdown
    assert "codex:sess-card@step:0" in markdown
    assert "9q876RQ1" in markdown
    assert "待台账核实" in markdown
    assert "SHA-256" in markdown
    assert "未创建或修改任何定时任务" in markdown
    assert summary["safety"]["scheduler_created"] is False


def test_guards_reject_password_auth_and_rules_paths(tmp_path):
    sources = tmp_path / "sources.jsonl"
    wm = tmp_path / "watermark.json"
    _write_sources(sources, [_session("sess-x", "2026-12-20T11:00:00+00:00", [])])
    _write_watermark(wm)
    rules_out = tmp_path / "rules.jsonl"
    proc, _ = _run_cli([
        "--sources-json", str(sources), "--watermark", str(wm), "--output", str(rules_out), "--now", NOW,
    ])
    assert proc.returncode != 0
    assert not rules_out.exists()
    pw_wm = tmp_path / "Password" / "watermark.json"
    pw_wm.parent.mkdir()
    proc, _ = _run_cli([
        "--sources-json", str(sources), "--watermark", str(pw_wm), "--output", str(tmp_path / "p.md"), "--now", NOW,
    ])
    assert proc.returncode != 0
    assert not pw_wm.exists()
    auth = tmp_path / "auth.json"
    auth.write_text("{}", encoding="utf-8")
    proc, _ = _run_cli([
        "--sources-json", str(auth), "--watermark", str(wm), "--output", str(tmp_path / "p2.md"), "--now", NOW,
    ])
    assert proc.returncode != 0
