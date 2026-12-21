"""Unit tests for scripts/analysis/check_cnhkmcp_version.py (synthetic fixtures only)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "analysis" / "check_cnhkmcp_version.py"
_SPEC = importlib.util.spec_from_file_location("check_cnhkmcp_version", _SCRIPT)
ccv = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(ccv)


def _make_install(
    base: Path,
    version: str | None,
    *,
    init_version: str | None = None,
    raise_on_import: bool = False,
) -> Path:
    site = base / "site-packages"
    root = site / "cnhkmcp"
    root.mkdir(parents=True, exist_ok=True)
    if version is not None:
        dist = site / f"cnhkmcp-{version}.dist-info"
        dist.mkdir(parents=True, exist_ok=True)
        (dist / "METADATA").write_text(
            f"Metadata-Version: 2.1\nName: cnhkmcp\nVersion: {version}\n",
            encoding="utf-8",
        )
    if init_version is not None:
        body = f'__version__ = "{init_version}"\n'
        if raise_on_import:
            body += 'raise RuntimeError("cnhkmcp must not be imported")\n'
        (root / "__init__.py").write_text(body, encoding="utf-8")
    return root


def _make_doc(base: Path, paths: list[str]) -> Path:
    doc = base / "external-cnhkmcp.md"
    rows = [
        "| ID | Skill | 相对路径（cnhkmcp 根） | 存在性 | 用途 | 节点 |",
        "|---|---|---|---|---|---|",
    ]
    for index, rel in enumerate(paths, 1):
        rows.append(f"| A{index} | skill-{index} | `{rel}` | ? | use | node |")
    doc.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return doc


def _create_paths(root: Path, rel_paths: list[str]) -> None:
    for rel in rel_paths:
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("stub\n", encoding="utf-8")


def _run(capsys, root: Path, doc: Path) -> tuple[int, dict, str]:
    code = ccv.main(["--cnhkmcp-root", str(root), "--doc", str(doc)])
    captured = capsys.readouterr()
    return code, json.loads(captured.out), captured.err


def test_matching_version_and_complete_paths_pass(tmp_path, capsys):
    root = _make_install(tmp_path, "4.3.18", init_version="4.3.18", raise_on_import=True)
    paths = [
        "untracked/skills/brain-research-controlled-multisim/SKILL.md",
        "untracked/skills/brain-alpha-judge/references/extra-standard-rubric.md",
    ]
    _create_paths(root, paths)
    doc = _make_doc(tmp_path, paths)

    code, report, err = _run(capsys, root, doc)

    assert code == 0
    assert report["status"] == "ok"
    assert report["detected_version"] == "4.3.18"
    assert report["version_ok"] is True
    assert report["version_source"].endswith("METADATA")
    assert report["a_class_count"] == 2
    assert report["missing_a_class_paths"] == []
    assert report["warnings"] == []
    assert err == ""


def test_version_upgrade_warns_and_exits_nonzero(tmp_path, capsys):
    root = _make_install(tmp_path, "4.4.0", init_version="4.4.0")
    paths = ["untracked/skills/brain-research-ladder-trace/SKILL.md"]
    _create_paths(root, paths)
    doc = _make_doc(tmp_path, paths)

    code, report, err = _run(capsys, root, doc)

    assert code == 1
    assert report["status"] == "error"
    assert report["detected_version"] == "4.4.0"
    assert report["version_ok"] is False
    assert any("4.4.0" in w and "4.3.18" in w for w in report["warnings"])
    assert "version mismatch" in err
    assert "4.3.18" in err


def test_missing_a_class_path_fails(tmp_path, capsys):
    root = _make_install(tmp_path, "4.3.18", init_version="4.3.18")
    existing = "untracked/skills/brain-research-correlation-novelty/SKILL.md"
    missing = "untracked/skills/brain-research-eligibility-routing/SKILL.md"
    _create_paths(root, [existing])
    doc = _make_doc(tmp_path, [existing, missing])

    code, report, err = _run(capsys, root, doc)

    assert code == 1
    assert report["status"] == "error"
    assert report["version_ok"] is True
    assert report["missing_a_class_paths"] == [missing]
    assert any(missing in w for w in report["warnings"])
    assert "missing A-class path" in err


def test_only_checks_specified_root_not_other_installations(tmp_path, capsys):
    decoy = _make_install(tmp_path / "decoy", "4.3.18", init_version="4.3.18")
    decoy_path = "untracked/skills/decoy/SKILL.md"
    _create_paths(decoy, [decoy_path])

    target = _make_install(tmp_path / "target", None, init_version=None)
    _create_paths(target, [decoy_path])
    doc = _make_doc(tmp_path, [decoy_path])

    code, report, err = _run(capsys, target, doc)

    assert code == 1
    assert report["detected_version"] is None
    assert report["dist_info_versions"] == []
    assert report["version_ok"] is False
    assert "unable to detect cnhkmcp version" in err
    # A decoy install elsewhere must not be picked up as the pinned root version.
    assert report["detected_version"] != "4.3.18"


def test_specified_root_with_other_version_does_not_read_decoy(tmp_path, capsys):
    _make_install(tmp_path / "decoy", "4.3.18", init_version="4.3.18")
    target = _make_install(tmp_path / "target", "9.9.9", init_version="9.9.9")
    rel = "untracked/skills/x/SKILL.md"
    _create_paths(target, [rel])
    doc = _make_doc(tmp_path, [rel])

    code, report, err = _run(capsys, target, doc)

    assert code == 1
    assert report["detected_version"] == "9.9.9"
    assert report["dist_info_versions"] == ["9.9.9"]
    assert report["version_ok"] is False
    assert "9.9.9" in err


def test_init_fallback_never_imports_package(tmp_path, capsys):
    root = _make_install(tmp_path, None, init_version="4.3.18", raise_on_import=True)
    rel = "untracked/skills/a/SKILL.md"
    _create_paths(root, [rel])
    doc = _make_doc(tmp_path, [rel])

    code, report, err = _run(capsys, root, doc)

    assert code == 0
    assert report["detected_version"] == "4.3.18"
    assert report["version_source"].endswith("__init__.py")
    assert report["version_ok"] is True
    assert err == ""


def test_missing_root_and_missing_doc_fail(tmp_path, capsys):
    root = tmp_path / "site-packages" / "cnhkmcp"
    doc = tmp_path / "does-not-exist.md"

    code, report, err = _run(capsys, root, doc)

    assert code == 1
    assert report["root_exists"] is False
    assert any("root not found" in w for w in report["warnings"])
    assert any("reference map not found" in w for w in report["warnings"])


def test_multiple_dist_info_versions_are_flagged(tmp_path, capsys):
    root = _make_install(tmp_path, "4.3.18", init_version="4.3.18")
    extra = root.parent / "cnhkmcp-4.2.0.dist-info"
    extra.mkdir()
    (extra / "METADATA").write_text("Name: cnhkmcp\nVersion: 4.2.0\n", encoding="utf-8")
    rel = "untracked/skills/a/SKILL.md"
    _create_paths(root, [rel])
    doc = _make_doc(tmp_path, [rel])

    code, report, err = _run(capsys, root, doc)

    assert code == 0
    assert report["detected_version"] == "4.3.18"
    assert any("multiple cnhkmcp dist-info versions" in w for w in report["warnings"])


def test_parent_traversal_path_is_rejected(tmp_path, capsys):
    root = _make_install(tmp_path, "4.3.18", init_version="4.3.18")
    outside = tmp_path / "outside.md"
    outside.write_text("outside\n", encoding="utf-8")
    doc = _make_doc(tmp_path, ["../outside.md"])

    code, report, err = _run(capsys, root, doc)

    assert code == 1
    assert report["missing_a_class_paths"] == ["../outside.md"]
    assert any("missing A-class path" in w for w in report["warnings"])
