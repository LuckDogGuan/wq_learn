"""Keep ARC outside the live runner and cover the separate source tree."""
import ast
from contextlib import closing
import json
from pathlib import Path

import pytest

from wq_research_v2.alpha_screen_store import ScreenStore
from wq_research_v2.alpha_screening import BatchScreen
from wq_research_v2.runtime_control import RuntimeSnapshot


def test_offline_arc_sources():
    root = Path(__file__).resolve().parents[2] / "arc_route8"
    files = [p for p in root.rglob("*.py") if not {"runtime", "tests"}.intersection(p.relative_to(root).parts)]
    assert files
    banned = {"requests", "http", "httpx", "urllib", "socket", "aiohttp", "subprocess"}
    for path in files:
        src = path.read_text(encoding="utf-8")
        assert "127.0.0.1:7897" not in src and "verify=False" not in src
        for node in ast.walk(ast.parse(src, filename=str(path))):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                names = [node.module or ""] if isinstance(node, ast.ImportFrom) else [a.name for a in node.names]
                for name in names:
                    assert name.split(".")[0] not in banned, path
                    assert not name.startswith("wq_research_v2") or name == "wq_research_v2.expr_validator"
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                assert not any(x in node.value.lower() for x in ("/submit", "/check", "password/config.yaml")), path
            if isinstance(node, ast.Call):
                name = getattr(node.func, "id", getattr(node.func, "attr", ""))
                assert name not in {"patch", "submit_alpha", "_post_planned_alpha_once"}, path
                if name == "print":
                    assert "password" not in ast.dump(node).lower(), path
                if name in {"open", "write_text", "write_bytes", "mkdir", "unlink", "rename", "replace", "rmdir"}:
                    call = ast.unparse(node)
                    assert "runtime_data" not in call and "reference/" not in call, path


def test_regular_batch_limits_unchanged():
    with pytest.raises(ValueError):
        RuntimeSnapshot(batch_size=7)
    assert RuntimeSnapshot().effective_batch_size("GLB") == 6


@pytest.mark.parametrize("kind", ["RA_CHILD", "RA_PARENT"])
def test_inventory_excludes_known_arc_types_before_live_reads(tmp_path, kind):
    with closing(ScreenStore(tmp_path / "screen.db")) as store:
        run = store.begin({"scope": "arc-isolation"})
        runner = BatchScreen(store, None, {"themes": [], "pure_quota": {}}, 0)
        payload = dict(alpha_type=kind, mode="FULL", settings={"delay": 1}, expression="rank(close)",
                       status="UNSUBMITTED", id="sample", **{"is": {"sharpe": 2}})
        row = dict(payload_json=json.dumps(payload), source="archive", source_key="sample",
                   updated_at_utc="2026-12-16T00:00:00+00:00")
        for _ in range(2):
            runner.evaluate(run, "sample", row, checkpoint=False)
            actual = store.db.execute("SELECT disposition FROM screen_candidates WHERE alpha_id='sample'").fetchone()
            assert actual[0] == "OUTSIDE_REGULAR_TYPE"


def test_live_arc_sources_guardrails():
    root = Path(__file__).resolve().parents[2] / "arc_route8_live"
    files = [p for p in root.rglob("*.py") if not {"runtime", "tests"}.intersection(p.relative_to(root).parts)]
    assert files
    banned_v2 = {
        "daemon_ra_runner",
        "job_os_manager",
        "job_os_submission_plan",
        "ledger_store",
        "sim_runner",
        "alpha_screening",
    }
    for path in files:
        src = path.read_text(encoding="utf-8")
        assert "127.0.0.1:7897" not in src and "verify=False" not in src
        for node in ast.walk(ast.parse(src, filename=str(path))):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                names = [node.module or ""] if isinstance(node, ast.ImportFrom) else [a.name for a in node.names]
                for name in names:
                    assert not (name.startswith("wq_research_v2.") and name.split(".")[1] in banned_v2), path
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                assert not any(x in node.value.lower() for x in ("/submit", "/check", "password/config.yaml")), path
            if isinstance(node, ast.Call):
                name = getattr(node.func, "id", getattr(node.func, "attr", ""))
                assert name not in {"patch", "submit_alpha", "_post_planned_alpha_once"}, path
                if name == "print":
                    assert "password" not in ast.dump(node).lower(), path
                if name in {"open", "write_text", "write_bytes", "mkdir", "unlink", "rename", "replace", "rmdir"}:
                    call = ast.unparse(node)
                    assert "runtime_data" not in call and "reference/" not in call, path


def test_arc_batch_sizes_include_seven_only_in_route8():
    from arc_route8.planning import SIZES

    assert SIZES == (8, 7, 6)
    with pytest.raises(ValueError):
        RuntimeSnapshot(batch_size=7)

