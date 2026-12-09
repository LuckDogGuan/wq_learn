import json

import requests

from wq_research_v2 import job_os_exclusive_pc as refresh
from wq_research_v2.job_os_manager import JobOSManager
from wq_research_v2.runtime_control import exclusive_platform_worker


def test_managed_pc_stores_numeric_and_empty_http_200_separately(tmp_path, monkeypatch):
    paths = []

    class PcResponses:
        def get(self, path, *, timeout):
            paths.append(path)
            response = requests.Response()
            response.status_code = 200
            response._content = b'{"max": 0.61}' if "/alphaA/" in path else b""
            return response

        def close(self):
            pass

    manager = JobOSManager(tmp_path / "ledger.db")
    job = manager.enqueue_job("pc-test", "pc-test", "USA", "TOP3000", "EXCLUSIVE_PC", "PC", "pc-test", 2,
                              1, alpha_ids=("alphaA", "alphaB"), auto_pc=True)
    monkeypatch.setattr(refresh, "BrainAuthSession", PcResponses)
    monkeypatch.setattr(refresh, "MAX_REFRESH_SECONDS", 10)
    with exclusive_platform_worker(tmp_path / "platform.lock", manager.db_path):
        result = refresh.run_managed_pc(manager, job, tmp_path)

    assert paths == ["/alphas/alphaA/correlations/prod", "/alphas/alphaB/correlations/prod"]
    assert result["observations"]["alphaA"]["pc"] == 0.61
    assert result["observations"]["alphaB"]["state"] == "PENDING_PC_COMPUTING"
    assert result["unresolved"] == ["alphaB"]
    assert manager.get_job(job.job_id).state == "FROZEN"
    assert json.loads((tmp_path / "exclusive_pc" / job.job_id / "refresh.json").read_text()) == result


def test_managed_pc_records_auth_failure_without_interrupting_scheduler(tmp_path, monkeypatch):
    class Unauthenticated:
        def get(self, path, *, timeout):
            response = requests.Response()
            response.status_code = 401
            raise refresh.BrainAuthenticationError(response)

        def close(self):
            pass

    manager = JobOSManager(tmp_path / "ledger.db")
    job = manager.enqueue_job("pc-auth", "pc-auth", "USA", "TOP3000", "EXCLUSIVE_PC", "PC", "pc-auth", 1,
                              1, alpha_ids=("alphaA",), auto_pc=True)
    monkeypatch.setattr(refresh, "BrainAuthSession", Unauthenticated)
    with exclusive_platform_worker(tmp_path / "platform.lock", manager.db_path):
        result = refresh.run_managed_pc(manager, job, tmp_path)

    assert result["reason"] == "BrainAuthenticationError"
    assert result["observations"]["alphaA"]["pc"] is None
    assert manager.get_job(job.job_id).state == "FROZEN"
