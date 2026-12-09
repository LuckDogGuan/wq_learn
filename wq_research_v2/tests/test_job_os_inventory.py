from contextlib import closing
from datetime import datetime, timezone

from wq_research_v2.alpha_screen_rules import QUALITY_REQUIRED, Decision
from wq_research_v2.alpha_screen_store import ScreenStore, encode
from wq_research_v2.job_os_daily_final import enable_daily_final_capture
from wq_research_v2.job_os_inventory import read_inventory
from wq_research_v2.ledger_store import LedgerStore

NOW = datetime(2026, 12, 9, 10, 0, tzinfo=timezone.utc)
DAY = "2026-12-09"
AT = f"{DAY}T09:50:00+00:00"
CHECKS = [{"name": name, "result": "PASS"} for name in sorted(QUALITY_REQUIRED | {"LOW_2Y_SHARPE", "IS_LADDER_SHARPE"})]
PYRAMID = {"name": "MATCHES_PYRAMID", "result": "PASS", "effective": 1, "pyramids": [{"name": "fundamental"}]}


def _metadata(root, region, universe, filename):
    path = root / "metadata" / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(encode({"source": "fixture", "region": region, "universe": universe, "delay": 1,
        "fields": [{"id": "field_one", "type": "MATRIX", "dataset_id": "ds_one", "category_id": "fundamental"}]}), encoding="utf-8")


def _seed(ledger, aid, region, universe, *, checks=None, mode="FULL", status=None, margin=.003):
    ledger.create_batch(aid, hypothesis_id=None, queue_type="NORMAL", source_side="ADMIN_ORIGINAL",
                        region=region, universe=universe, delay=1, simulation_mode=mode, slots_required=1)
    settings = {"region": region, "universe": universe, "delay": 1, "maxTrade": "ON", "simulationMode": mode}
    ledger.upsert_sim_task({"task_id": aid, "batch_id": aid, "region": region, "universe": universe,
        "delay": 1, "queue_type": "NORMAL", "source_side": "ADMIN_ORIGINAL", "simulation_mode": mode,
        "status": status or f"COMPLETED_{mode}", "payload_fingerprint": aid, "canonical_dedup_key": aid,
        "expression": "rank(field_one)", "settings_json": encode(settings), "checks_json": encode(checks or []),
        "alpha_id": aid, "sharpe": 1.65, "fitness": 0.93, "margin": margin, "completed_at_utc": AT})


def _final(db, aid, state="READY"):
    db.execute("INSERT INTO job_os_daily_final VALUES (?,?,?,?,?,?)",
        (DAY, aid, aid, state, encode({"sc": .42, "pc": .58, "categories": ["fundamental"], "pyramid_effective": 1}), AT))


def _read_cached_pc(db, aid, state, value, when):
    db.execute("INSERT INTO screen_reads VALUES (?,?,?,?,?,?,?,?,?)", (aid, "pc", state,
        encode({"max": value} if value is not None else {}), "jobos-pc:probe", 1, 200, when,
        f"{DAY}T10:30:00+00:00" if state == "PENDING" else None))


def test_inventory_prioritizes_four_regions_and_keeps_other_towers(tmp_path):
    path = tmp_path / "ledger.db"
    root = tmp_path / "job_os"
    _metadata(root, "EUR", "TOP1200", "EUR.json")
    _metadata(root, "JPN", "TOP500", "JPN-TOP500.json")
    with closing(LedgerStore(path)) as ledger:
        enable_daily_final_capture(ledger, DAY)
        _seed(ledger, "japanready", "JPN", "TOP500", checks=[*CHECKS, PYRAMID], margin=.009)
        _seed(ledger, "europefirst", "EUR", "TOP1200", checks=[*CHECKS, PYRAMID])
        _seed(ledger, "unobserved", "EUR", "TOP1200", status="RESULTS_UNOBSERVED")
    with closing(ScreenStore(path)) as store, store.db:
        _final(store.db, "japanready")
        _final(store.db, "europefirst")
    result = read_inventory(path, as_of=NOW, category="ready")
    assert [row["alpha_id"] for row in result["items"]] == ["europefirst", "japanready"]
    assert result["backtest_states"]["RESULTS_UNOBSERVED"] == 1
    item = read_inventory(path, as_of=NOW, category="tower", region="jpn")["items"][0]
    assert item["region"] == "JPN" and item["universe"] == "TOP500"
    assert item["dataset_ids"] == ["ds_one"]
    assert item["tower"] == {"effective": 1.0, "eligible": True, "targets": ["fundamental"], "account_progress": "NOT_OBSERVED"}


def test_new_pending_or_high_pc_overrides_formal_ready_and_keeps_provenance(tmp_path):
    path = tmp_path / "ledger.db"
    _metadata(tmp_path / "job_os", "EUR", "TOP1200", "EUR.json")
    with closing(LedgerStore(path)) as ledger:
        enable_daily_final_capture(ledger, DAY)
        for aid in ("pending", "high", "untrusted"):
            _seed(ledger, aid, "EUR", "TOP1200", checks=[*CHECKS, PYRAMID])
    with closing(ScreenStore(path)) as store, store.db:
        for aid in ("pending", "high", "untrusted"):
            _final(store.db, aid)
        when = f"{DAY}T09:57:00+00:00"
        _read_cached_pc(store.db, "pending", "PENDING", None, when)
        _read_cached_pc(store.db, "high", "OK", .79, when)
        _read_cached_pc(store.db, "untrusted", "OK", 3.1, when)

    assert read_inventory(path, as_of=NOW, category="ready")["matched"] == 0
    items = {row["alpha_id"]: row for row in read_inventory(path, as_of=NOW, category="pc-review")["items"]}
    assert items["pending"]["pc"]["value"] is None
    assert items["pending"]["pc"]["status"] == "PENDING"
    assert items["pending"]["pc"]["last_numeric"] == {"observed_at_utc": AT, "source": "daily_final", "value": .58}
    assert items["high"]["pc"]["value"] == .79 and items["high"]["blocker"] == "PC_ABOVE_LIMIT"
    assert items["high"]["formal_state"] == "READY"
    assert items["untrusted"]["pc"]["status"] == "UNOBSERVED"


def test_legacy_ledger_reports_actionable_axes_without_creating_formal_tables(tmp_path):
    path = tmp_path / "legacy.db"
    _metadata(tmp_path / "job_os", "EUR", "TOP1200", "EUR.json")
    failure = {"name": "LOW_FITNESS", "result": "FAIL", "value": .93, "limit": 1}
    with closing(LedgerStore(path)) as ledger:
        _seed(ledger, "decay", "EUR", "TOP1200", checks=[failure, *[c for c in CHECKS if c["name"] != "LOW_FITNESS"], PYRAMID])
        _seed(ledger, "quick", "EUR", "TOP1200", checks=[*CHECKS, PYRAMID], mode="QUICK")
    result = read_inventory(path, as_of=NOW, category="improve")
    items = {row["alpha_id"]: row for row in result["items"]}
    assert items["decay"]["suggested_axis"] == {"setting": "decay", "value": 5}
    assert items["quick"]["suggested_axis"] == {"simulation_mode": "FULL"}
    assert read_inventory(path, as_of=NOW, category="ready")["matched"] == 0
    with closing(ScreenStore(path, read_only=True)) as store:
        assert store.db.execute("SELECT name FROM sqlite_master WHERE name='job_os_daily_final'").fetchone() is None


def test_imported_screen_evidence_requires_same_run_sync_and_honors_new_platform_status(tmp_path):
    path = tmp_path / "archive-screen.db"
    _metadata(tmp_path / "job_os", "EUR", "TOP1200", "EUR.json")
    settings = {"region": "EUR", "universe": "TOP1200", "delay": 1, "maxTrade": "ON"}
    with closing(ScreenStore(path)) as store:
        run = store.begin({})
        with store.db:
            for aid in ("synced", "preview", "submitted"):
                store.candidate(run, aid, "FULL", {"source": "archive", "expression": "rank(field_one)",
                    "settings": settings, "is": {"sharpe": 1.8, "fitness": 1.2, "margin": .003}})
                checks = [*CHECKS, PYRAMID]
                for stage, state, proof in (
                    ("ra_hard", "PASS", {}), ("ra_sc", "PASS", {"value": .52}), ("ra_pc", "PASS", {"value": .61}),
                    ("ra_final", "READY", {"checks": checks, "sc": .52, "pc": .61}),
                    ("tag_sync", "PREVIEW" if aid == "preview" else "SYNCED", {}),
                ):
                    store.decision(run, stage, aid, Decision(state, "fixture", proof), observed_at=AT)
                if aid == "submitted":
                    store.db.execute("INSERT INTO screen_reads VALUES (?,?,?,?,?,?,?,?,?)", (aid, "detail", "OK",
                        encode({"id": aid, "stage": "OS", "status": "ACTIVE", "settings": settings}),
                        "archive:probe", 1, 200, AT, None))
    rows = read_inventory(path, as_of=NOW, category="ready")["items"]
    assert [item["alpha_id"] for item in rows] == ["synced"]
    assert rows[0]["source"] == "archive" and rows[0]["ready_requires_live_confirmation"]
