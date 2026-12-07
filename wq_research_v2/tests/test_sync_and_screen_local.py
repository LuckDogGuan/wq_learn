import importlib.util
import json
from contextlib import closing
from pathlib import Path

from wq_research_v2.alpha_screen_rules import QUALITY_REQUIRED
from wq_research_v2.ledger_store import LedgerStore


def test_local_screen_consumes_snapshot_without_platform_or_ssh(tmp_path, monkeypatch):
    path = Path(__file__).resolve().parents[2] / "scripts/ops/sync_and_screen_local.py"
    spec = importlib.util.spec_from_file_location("sync_and_screen_fixture", path)
    sync = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sync)

    def unexpected(*args, **kwargs):
        raise AssertionError("Offline screen attempted an external call")

    monkeypatch.setattr(sync, "fetch_snapshot", unexpected)
    monkeypatch.setattr("wq_research_v2.alpha_screen_cli.BrainAuthSession", unexpected)
    source = tmp_path / "source.db"
    ledger = LedgerStore(source)
    ledger.create_batch("TEST", hypothesis_id=None, queue_type="NORMAL", source_side="ADMIN_ORIGINAL",
                        region="EUR", universe="TOP1200", delay=1, simulation_mode="FULL", slots_required=1)
    settings = {"region": "EUR", "universe": "TOP1200", "delay": 1, "maxTrade": "ON", "simulationMode": "FULL"}
    checks = [{"name": name, "result": "PASS"} for name in QUALITY_REQUIRED | {"IS_LADDER_SHARPE"}]
    checks.append({"name": "MATCHES_PYRAMID", "result": "PASS", "effective": 1})
    for aid, expr in (("KNOWN", "rank(field_one)"), ("UNKNOWN", "rank(not_in_metadata)")):
        ledger.upsert_sim_task({"task_id": aid, "batch_id": "TEST", "region": "EUR", "universe": "TOP1200", "delay": 1,
            "queue_type": "NORMAL", "source_side": "ADMIN_ORIGINAL", "simulation_mode": "FULL", "status": "COMPLETED_FULL",
            "payload_fingerprint": aid, "canonical_dedup_key": aid, "expression": expr, "settings_json": json.dumps(settings),
            "checks_json": json.dumps(checks), "alpha_id": aid, "sharpe": 1.7, "fitness": 1.1, "margin": .002})
    ledger.close()
    metadata_root = tmp_path / "context"
    metadata = metadata_root / "metadata"
    metadata.mkdir(parents=True)
    (metadata / "EUR.json").write_text(json.dumps({"region": "EUR", "universe": "TOP1200", "delay": 1, "source": "fixture",
        "fields": [{"id": "field_one", "type": "MATRIX", "dataset_id": "d", "category_id": "fundamental"}]}), encoding="utf-8")
    out = tmp_path / "output"
    assert sync.main(["--source", str(source), "--output", str(out), "--metadata-root", str(metadata_root),
                      "--sc-cache", str(tmp_path / "missing.db")]) == 0
    result = json.loads((out / "pending_exclusive_pc.json").read_text(encoding="utf-8"))
    assert result["alpha_ids"] == [] and result["platform_requests"] == 0
    assert result["states"] == {"PENDING_LOCAL_SC": 1, "CATEGORY_EVIDENCE_BLOCKED": 1}
    assert (out / "screen_all.csv").stat().st_size > 100
    with closing(sync.read_database(out / "wq_v2_ledger.db")) as db:
        assert db.execute("SELECT task_id FROM sim_tasks ORDER BY task_id").fetchall() == [("KNOWN",), ("UNKNOWN",)]
