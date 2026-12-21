# -*- coding: utf-8 -*-
"""Minimal offline tests for scripts/analysis/check_md_links.py."""
from __future__ import annotations

import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = REPO_ROOT / "scripts" / "analysis" / "check_md_links.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("check_md_links_under_test", MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_extract_relative_targets_ignores_code_and_external_links():
    module = _load_module()
    text = """
[ok](target.md)
[frag](target.md#part)
[space](<dir with space/child.md>)
[web](https://example.com/a.md)
`[inline](missing-inline.md)`

```
[fenced](missing-fenced.md)
```
"""
    targets = [target for _, target in module.extract_relative_targets(text)]
    assert "target.md" in targets
    assert "target.md#part" in targets
    assert "dir with space/child.md" in targets
    assert "https://example.com/a.md" in targets
    assert "missing-inline.md" not in targets
    assert "missing-fenced.md" not in targets


def test_check_repository_reports_missing_relative_link(tmp_path: Path):
    module = _load_module()
    base = tmp_path / "docs" / "整理与研究"
    base.mkdir(parents=True)
    target = base / "target.md"
    target.write_text("# target\n", encoding="utf-8")
    good = base / "good.md"
    good.write_text("[ok](target.md#part)\n", encoding="utf-8")
    broken = base / "broken.md"
    broken.write_text("[bad](missing.md)\n", encoding="utf-8")

    result = module.check_repository(tmp_path)
    assert result["files"] == 3
    assert len(result["broken"]) == 1
    assert result["broken"][0]["file"] == "docs/整理与研究/broken.md"
    assert result["broken"][0]["target"] == "missing.md"