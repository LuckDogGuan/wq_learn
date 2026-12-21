"""Unit tests for scripts/analysis/check_evidence_links.py (synthetic fixtures only)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "analysis" / "check_evidence_links.py"
_SPEC = importlib.util.spec_from_file_location("check_evidence_links", _SCRIPT)
cel = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(cel)


def _write_jsonl(path: Path, rows: list[dict]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )
    return path


def _paths(repo_root: Path) -> tuple[Path, Path]:
    refs = repo_root / ".agents" / "skills" / "worldquant-experience-reuse" / "references"
    return refs / "rules.jsonl", refs / "source-index.jsonl"


def _rule(evidence: list, rule_id: str = "rule-1") -> dict:
    return {"id": rule_id, "evidence": evidence}


def _ev(**overrides) -> dict:
    base = {
        "evidence_id": "ev-1",
        "root_evidence_id": "root-1",
        "source": "project-a",
        "locator": "note",
        "summary": "synthetic evidence",
    }
    base.update(overrides)
    return base


def _run(rules: Path, sources: Path, repo_root: Path, capsys, *extra: str) -> tuple[int, dict]:
    code = cel.main([
        "--rules", str(rules),
        "--sources", str(sources),
        "--repo-root", str(repo_root),
        *extra,
    ])
    out = capsys.readouterr().out
    return code, json.loads(out)


def test_local_references_pass(tmp_path, capsys):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "note.md").write_text("x", encoding="utf-8")
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "tool.py").write_text("x", encoding="utf-8")

    rules, sources = _paths(tmp_path)
    _write_jsonl(rules, [
        _rule([
            _ev(source="docs/note.md"),
            _ev(evidence_id="ev-2", locator="see scripts/tool.py and docs/note.md"),
        ])
    ])
    _write_jsonl(sources, [{"source_id": "s1", "path": "docs/note.md"}])

    code, report = _run(rules, sources, tmp_path, capsys)
    assert code == 0
    assert report["status"] == "ok"
    assert report["total"] == 4
    assert report["ok"] == 4
    assert report["missing_local"] == 0
    assert report["external_ref"] == 0
    assert report["warnings"] == []


def test_missing_local_reference_fails(tmp_path, capsys):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "exists.md").write_text("x", encoding="utf-8")

    rules, sources = _paths(tmp_path)
    _write_jsonl(rules, [_rule([_ev(locator="docs/missing.md")])])
    _write_jsonl(sources, [{"source_id": "s1", "path": "docs/exists.md"}])

    code, report = _run(rules, sources, tmp_path, capsys)
    assert code == 1
    assert report["status"] == "failed"
    assert report["total"] == 2
    assert report["ok"] == 1
    assert report["missing_local"] == 1
    missing = [ref for ref in report["refs"] if ref["status"] == "missing_local"]
    assert len(missing) == 1
    assert missing[0]["raw"] == "docs/missing.md"


def test_external_references_are_classified_not_missing(tmp_path, capsys):
    rules, sources = _paths(tmp_path)
    external_rollout = r"C:\Users\someone\history\rollout.jsonl"
    historical_project = r"D:\code\WorldQuant Brain\goal\AGENTS.md"
    _write_jsonl(rules, [
        _rule([
            _ev(source=external_rollout),
            _ev(evidence_id="ev-2", locator=historical_project),
        ])
    ])
    _write_jsonl(sources, [{"source_id": "s1", "path": r"D:\code\WorldQuant Brain"}])

    code, report = _run(rules, sources, tmp_path, capsys)
    assert code == 0
    assert report["status"] == "ok"
    assert report["total"] == 3
    assert report["ok"] == 0
    assert report["missing_local"] == 0
    assert report["external_ref"] == 3
    assert all(ref["kind"] == "external" for ref in report["refs"])
    assert all(ref["status"] == "external_ref" for ref in report["refs"])


def test_invalid_jsonl_reports_parse_error_and_fails(tmp_path, capsys):
    rules, sources = _paths(tmp_path)
    rules.parent.mkdir(parents=True, exist_ok=True)
    rules.write_text(
        '{"id": "ok", "evidence": []}\n{"id": broken json\n',
        encoding="utf-8",
    )
    _write_jsonl(sources, [])

    code, report = _run(rules, sources, tmp_path, capsys)
    assert code == 1
    assert report["status"] == "failed"
    assert len(report["parse_errors"]) == 1
    assert report["parse_errors"][0]["line"] == 2


def test_empty_evidence_is_handled_and_strict_fails_on_warnings(tmp_path, capsys):
    rules, sources = _paths(tmp_path)
    _write_jsonl(rules, [
        {"id": "rule-empty", "evidence": []},
        {"id": "rule-missing"},
    ])
    _write_jsonl(sources, [
        {"source_id": "task-only", "path": "task:019feae3-11f1-7ae1-b5d7-8fcf877469cf"},
    ])

    code, report = _run(rules, sources, tmp_path, capsys)
    assert code == 0
    assert report["status"] == "ok"
    assert report["total"] == 0
    assert report["ok"] == 0
    assert report["missing_local"] == 0
    assert report["external_ref"] == 0
    warning_codes = {warning["code"] for warning in report["warnings"]}
    assert {"empty_evidence", "missing_evidence"}.issubset(warning_codes)

    strict_code, strict_report = _run(rules, sources, tmp_path, capsys, "--strict")
    assert strict_code == 1
    assert strict_report["status"] == "failed"


def test_cnhkmcp_paths_are_checked_for_existence(tmp_path, capsys):
    existing = tmp_path / "ext" / "cnhkmcp" / "references" / "rubric.md"
    existing.parent.mkdir(parents=True)
    existing.write_text("x", encoding="utf-8")
    missing = tmp_path / "ext" / "cnhkmcp" / "references" / "missing.md"

    rules, sources = _paths(tmp_path)
    _write_jsonl(rules, [_rule([_ev(source=str(existing))])])
    _write_jsonl(sources, [{"source_id": "s1", "path": str(missing)}])

    code, report = _run(rules, sources, tmp_path, capsys)
    assert code == 1
    assert report["status"] == "failed"
    assert report["ok"] == 1
    assert report["missing_cnhkmcp"] == 1
    assert report["external_ref"] == 0
    assert any(ref["status"] == "missing_cnhkmcp" for ref in report["refs"])


def test_prose_in_summary_is_not_misread_as_repo_path(tmp_path, capsys):
    rules, sources = _paths(tmp_path)
    _write_jsonl(rules, [_rule([_ev(summary="本地 21 tests/py_compile 通过与平台分层")])])
    _write_jsonl(sources, [{"source_id": "task-only", "path": "task:123"}])

    code, report = _run(rules, sources, tmp_path, capsys)
    assert code == 0
    assert report["total"] == 0
    assert report["missing_local"] == 0