import json
from types import SimpleNamespace

from scripts.ops import activate_glb_topdiv_theme as theme
from wq_research_v2.daemon_ra_runner import _prepare_job_os_window
from wq_research_v2.job_os_manager import JobOSManager
from wq_research_v2.ledger_store import LedgerStore
from wq_research_v2.multiday_queue import field_categories
from wq_research_v2.runtime_control import RotationControl
from wq_research_v2.sim_runner import SimRunner


def test_staged_theme_is_date_gated_and_dispatchable_through_jobos(tmp_path, monkeypatch):
    root, database = tmp_path / "job_os", tmp_path / "ledger.db"
    argv = ["--job-root", str(root), "--ledger", str(database)]
    monkeypatch.setattr(theme, "current_est_platform_date", lambda: "2026-12-06")
    assert theme.main(["activate", *argv]) == 1
    assert not database.exists()
    assert theme.main(["prepare", *argv]) == 0

    job_id = f"{theme.CAMPAIGN}-BASE"
    specs = sorted((root / "campaigns" / theme.CAMPAIGN).glob("*.json"))
    assert len(specs) == 4
    ledger = LedgerStore(database)
    manager = JobOSManager(database)
    job = manager.enqueue_job(job_id, "Theme", "GLB", "TOPDIV3000", "S12", "QUICK",
                              job_id + "-", 16, priority=1, spec_paths=specs)
    window, _, _, _ = _prepare_job_os_window(
        SimRunner(None, ledger, None), job, 0, 16, 16, 8, root, 48, 0.80, RotationControl(),
    )
    assert sum(len(batch["tasks"]) for batch in window) == 16
    assert json.loads(specs[0].read_text(encoding="utf-8"))["dataset_id"] == "model140"
    assert field_categories(root, "GLB", "TOPDIV3000") == {
        field.field_id: field.category_id for field in theme.BASELINE
    }
    assert field_categories(root, "GLB", "TOP3000") == {}
    ledger.close()


def test_active_theme_enqueues_single_dataset_bonus_from_platform_filter(tmp_path, monkeypatch):
    root, database = tmp_path / "job_os", tmp_path / "ledger.db"
    queries = []
    field = "mdl140_qes_sinc_sensitivity"

    def get(endpoint, *, params, timeout):
        queries.append((endpoint, params))
        rows = [{"id": field, "region": "GLB", "universe": "TOPDIV3000", "delay": 1,
                 "type": "MATRIX", "coverage": 0.95, "dateCoverage": 0.95, "alphaCount": 6,
                 "dataset": {"id": "model140"}, "category": {"id": "model"}}]
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {"results": rows if params["dataset.id"] == "model140" else []},
        )

    monkeypatch.setattr(theme, "BrainAuthSession", lambda: SimpleNamespace(
        authenticate=lambda: None, get=get, close=lambda: None,
    ))
    monkeypatch.setattr(theme.time, "sleep", lambda _: None)
    monkeypatch.setattr(theme, "current_est_platform_date", lambda: "2026-12-07")
    argv = ["activate", "--job-root", str(root), "--ledger", str(database)]
    assert theme.main(argv) == 0
    monkeypatch.setattr(theme, "BASELINE", theme.BASELINE[::-1])
    assert theme.main(argv) == 0
    jobs = JobOSManager(database).list_jobs()
    assert [(job.priority, job.planned_items) for job in jobs] == [(1, 16), (1, 4)]
    base = next(job for job in jobs if job.job_id.endswith("-BASE"))
    assert JobOSManager.read_job_spec(base, base.spec_paths[0])["dataset_id"] == "model140"
    assert len(queries) == 3
    assert all(endpoint == "/data-fields" and params["theme"] == "true" for endpoint, params in queries)
    assert field_categories(root, "GLB", "TOPDIV3000")[field] == "model"
