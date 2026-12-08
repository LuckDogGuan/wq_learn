import importlib.util
import json
import sqlite3
from argparse import Namespace
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

import pytest
from requests import Timeout

from wq_research_v2.runtime_control import (
    PLATFORM_LOCK_FILENAME,
    RuntimeControl,
    RuntimeSnapshot,
    WorkerPoolBusyError,
    exclusive_platform_worker,
    platform_worker_lock,
)

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/tools/resim_os_regular_as_region_agnostic.py"
SPEC = importlib.util.spec_from_file_location("arc_resim", SCRIPT)
arc = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(arc)


class Brain:
    def __init__(self, batch_size, *, ambiguous_post=False, partial_batch=False, alpha_type="RA_PARENT"):
        self.batch_size = batch_size
        self.ambiguous_post = ambiguous_post
        self.partial_batch = partial_batch
        self.alpha_type = alpha_type
        self.posts = []
        self.completed = set()

    def post(self, path, *, json, **kwargs):
        assert path == "/simulations"
        assert len(json) == self.batch_size
        assert len(self.completed) == len(self.posts) * self.batch_size
        assert {payload["type"] for payload in json} == {"REGION_AGNOSTIC"}
        assert {(p["settings"]["region"], p["settings"]["universe"], p["settings"]["delay"]) for p in json} == {
            ("ALL", "SMALL", 1)
        }
        self.posts.append(json)
        if self.ambiguous_post:
            raise Timeout("no response after POST")
        return self.response({}, status=201, headers={"Location": f"/simulations/batch-{len(self.posts)}"})

    def get(self, path, *, params=None, **kwargs):
        if path == "/users/self/alphas":
            return self.response({"results": [
                {"id": str(index), "regular": {"code": f"rank(field_{index})"}, "type": "REGULAR",
                 "classifications": [{"id": arc.ATOM_CLASS}]}
                for index in range(self.batch_size * 2 + 1)
            ]})
        if path.startswith("/simulations/batch-"):
            batch = path.rsplit("-", 1)[1]
            count = self.batch_size - self.partial_batch
            return self.response({"children": [f"{batch}-{index}" for index in range(count)]})
        if path.startswith("/alphas/"):
            return self.response({"type": self.alpha_type, "is": {"sharpe": 2.3, "fitness": 1.6, "turnover": 0.15}})
        simulation_id = path.rsplit("/", 1)[1]
        self.completed.add(simulation_id)
        return self.response({"status": "COMPLETE", "alpha": f"ra-{simulation_id}"})

    @staticmethod
    def response(data, *, status=200, headers=None):
        return SimpleNamespace(status_code=status, headers=headers or {}, text=json.dumps(data),
                               json=lambda: data, raise_for_status=lambda: None)


@pytest.fixture
def paused_jobos(tmp_path, monkeypatch):
    control = RuntimeControl(tmp_path / "runtime_control.json")
    control.save(RuntimeSnapshot(paused=True))
    db_path = tmp_path / "ledger.db"
    with closing(sqlite3.connect(db_path)):
        pass
    monkeypatch.setattr(arc, "RuntimeControl", lambda: control)
    monkeypatch.setattr(arc, "exclusive_platform_worker", lambda path: exclusive_platform_worker(path, db_path))
    monkeypatch.setattr(arc, "CHECKPOINT_FILE", tmp_path / "arc.json")
    return control.path.parent / PLATFORM_LOCK_FILENAME


@pytest.mark.parametrize("batch_size", (6, 8))
def test_arc_dispatches_one_full_batch_at_a_time(paused_jobos, batch_size):
    client = Brain(batch_size)
    args = Namespace(universe=["SMALL"], batch_size=batch_size, max_items=batch_size * 3, poll_timeout=1, alpha_id=None)
    with platform_worker_lock(paused_jobos), pytest.raises(WorkerPoolBusyError):
        arc.execute(client, args)
    arc.execute(client, args)

    assert len(client.posts) == 2
    checkpoint = arc.load_checkpoint()
    assert len(checkpoint) == batch_size * 2
    assert {row["status"] for row in checkpoint.values()} == {"COMPLETE"}
    assert {row["sharpe"] for row in checkpoint.values()} == {2.3}
    assert {row["ra_alpha_type"] for row in checkpoint.values()} == {"RA_PARENT"}
    assert len({row["simulation_location"] for row in checkpoint.values()}) == batch_size * 2


@pytest.mark.parametrize("ambiguous_post", (False, True))
def test_arc_stops_on_unobserved_batch_and_will_not_repost(paused_jobos, ambiguous_post):
    client = Brain(6, ambiguous_post=ambiguous_post, partial_batch=True)
    args = Namespace(universe=["SMALL"], batch_size=6, max_items=12, poll_timeout=1, alpha_id=None)
    with pytest.raises(Timeout if ambiguous_post else ValueError):
        arc.execute(client, args)
    checkpoint = arc.load_checkpoint()
    assert len(checkpoint) == 6
    if ambiguous_post:
        assert {row["status"] for row in checkpoint.values()} == {"SUBMITTING"}
    else:
        assert {row["status"] for row in checkpoint.values()} == {"RESULTS_UNOBSERVED"}
        assert checkpoint["0::SMALL"]["location"] == "/simulations/batch-1"
        assert len(checkpoint["0::SMALL"]["returned_children"]) == 5

    with pytest.raises(ValueError, match="completion unconfirmed"):
        arc.execute(client, args)
    assert len(client.posts) == 1


def test_arc_stops_when_batch_does_not_produce_ra_parents(paused_jobos):
    client = Brain(6, alpha_type="REGULAR")
    args = Namespace(universe=["SMALL"], batch_size=6, max_items=12, poll_timeout=1, alpha_id=None)
    with pytest.raises(ValueError, match="Alpha type is unconfirmed"):
        arc.execute(client, args)

    assert len(client.posts) == 1
    assert {row["ra_alpha_type"] for row in arc.load_checkpoint().values()} == {"REGULAR"}
