from contextlib import closing
from datetime import datetime, timezone

from wq_research_v2.alpha_screen_rules import ATOM_CLASS, QUALITY_REQUIRED, Decision, evaluate_ra_hard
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


def _read_detail(db, aid, payload, when=AT):
    db.execute(
        "INSERT INTO screen_reads VALUES (?,?,?,?,?,?,?,?,?)",
        (aid, "detail", "OK", encode(payload), "fixture:detail", 1, 200, when, None),
    )


def test_historical_pc_rescue_atoms_align_between_inventory_and_evaluate_ra_hard(tmp_path):
    path = tmp_path / "atom-pc-rescue.db"
    _metadata(tmp_path / "job_os", "EUR", "TOP1200", "EUR.json")
    atom_checks = [
        {"name": name, "result": "PASS"} for name in sorted(QUALITY_REQUIRED | {"LOW_2Y_SHARPE"})
    ] + [PYRAMID]
    aids = [f"atom_pc_{idx}" for idx in range(9)]
    with closing(LedgerStore(path)) as ledger:
        enable_daily_final_capture(ledger, DAY)
        for idx, aid in enumerate(aids):
            _seed(ledger, aid, "EUR", "TOP1200", checks=atom_checks, margin=0.003 + idx * 0.0001)
    with closing(ScreenStore(path)) as store, store.db:
        for aid in aids:
            store.db.execute(
                "INSERT INTO job_os_daily_final VALUES (?,?,?,?,?,?)",
                (
                    DAY,
                    aid,
                    aid,
                    "PC_RESCUE",
                    encode({
                        "sc": 0.42,
                        "pc": 0.8385,
                        "alpha_type": "ATOM",
                        "categories": ["fundamental"],
                        "pyramid_effective": 1,
                        "checks": atom_checks,
                    }),
                    AT,
                ),
            )

    direct_hard, direct_type = evaluate_ra_hard(atom_checks, region="EUR", detail={}, declared_alpha_type="ATOM")
    assert direct_hard.state == "PASS"
    assert direct_hard.evidence["missing"] == []
    assert direct_type.alpha_type == "ATOM"
    assert direct_type.conflict_reason is None

    assert read_inventory(path, as_of=NOW, category="ready")["matched"] == 0
    pc_items = read_inventory(path, as_of=NOW, category="pc-review", limit=20)["items"]
    assert len(pc_items) == 9
    for item in pc_items:
        assert item["hard_state"] == direct_hard.state == "PASS"
        assert item["missing_checks"] == direct_hard.evidence["missing"] == []
        assert item["alpha_type"] == direct_type.alpha_type == "ATOM"
        assert item["evidence_conflict"] is None
        assert item["category"] == "PC_REVIEW"
        assert item["blocker"] == "PC_ABOVE_LIMIT"
        assert item["pc"]["value"] == 0.8385


def test_real_ra_missing_ladder_never_falls_back_to_atom_on_single_dataset(tmp_path):
    path = tmp_path / "ra-missing-ladder.db"
    _metadata(tmp_path / "job_os", "EUR", "TOP1200", "EUR.json")
    base_checks = [{"name": name, "result": "PASS"} for name in sorted(QUALITY_REQUIRED)] + [PYRAMID]
    with closing(LedgerStore(path)) as ledger:
        enable_daily_final_capture(ledger, DAY)
        _seed(ledger, "ra_missing_ladder", "EUR", "TOP1200", checks=base_checks)
    with closing(ScreenStore(path)) as store, store.db:
        store.db.execute(
            "INSERT INTO job_os_daily_final VALUES (?,?,?,?,?,?)",
            (
                DAY,
                "ra_missing_ladder",
                "ra_missing_ladder",
                "READY",
                encode({
                    "sc": 0.42,
                    "pc": 0.58,
                    "categories": ["fundamental"],
                    "pyramid_effective": 1,
                    "checks": base_checks,
                }),
                AT,
            ),
        )

    direct_hard, direct_type = evaluate_ra_hard(base_checks, region="EUR", detail={})
    assert direct_hard.state == "PENDING"
    assert direct_hard.evidence["missing"] == ["IS_LADDER_SHARPE"]
    assert direct_type.alpha_type == "RA"
    assert direct_type.source == "default_ra_unconfirmed"
    assert direct_type.conflict_reason is None

    assert read_inventory(path, as_of=NOW, category="ready")["matched"] == 0
    item = read_inventory(path, as_of=NOW, category="all")["items"][0]
    assert item["dataset_ids"] == ["ds_one"]
    assert item["hard_state"] == direct_hard.state == "PENDING"
    assert item["missing_checks"] == direct_hard.evidence["missing"] == ["IS_LADDER_SHARPE"]
    assert item["alpha_type"] == "RA"
    assert item["alpha_type_source"] == "default_ra_unconfirmed"
    assert item["evidence_conflict"] is None
    assert item["category"] != "READY"


def test_atom_missing_low_2y_sharpe_is_pending_in_both_views(tmp_path):
    path = tmp_path / "atom-missing-2y.db"
    _metadata(tmp_path / "job_os", "EUR", "TOP1200", "EUR.json")
    base_checks = [{"name": name, "result": "PASS"} for name in sorted(QUALITY_REQUIRED)] + [PYRAMID]
    with closing(LedgerStore(path)) as ledger:
        enable_daily_final_capture(ledger, DAY)
        _seed(ledger, "atom_detail_missing_2y", "EUR", "TOP1200", checks=base_checks)
        _seed(ledger, "atom_declared_missing_2y", "EUR", "TOP1200", checks=base_checks)
    with closing(ScreenStore(path)) as store, store.db:
        _read_detail(
            store.db,
            "atom_detail_missing_2y",
            {"id": "atom_detail_missing_2y", "status": "UNSUBMITTED", "classifications": [{"id": ATOM_CLASS}]},
        )
        store.db.execute(
            "INSERT INTO job_os_daily_final VALUES (?,?,?,?,?,?)",
            (
                DAY,
                "atom_declared_missing_2y",
                "atom_declared_missing_2y",
                "READY",
                encode({
                    "sc": 0.42,
                    "pc": 0.58,
                    "alpha_type": "ATOM",
                    "categories": ["fundamental"],
                    "pyramid_effective": 1,
                    "checks": base_checks,
                }),
                AT,
            ),
        )

    hard_detail, type_detail = evaluate_ra_hard(
        base_checks, region="EUR", detail={"classifications": [{"id": ATOM_CLASS}]}
    )
    hard_declared, type_declared = evaluate_ra_hard(
        base_checks, region="EUR", detail={}, declared_alpha_type="ATOM"
    )
    assert hard_detail.state == hard_declared.state == "PENDING"
    assert hard_detail.evidence["missing"] == hard_declared.evidence["missing"] == ["LOW_2Y_SHARPE"]
    assert type_detail.alpha_type == type_declared.alpha_type == "ATOM"

    assert read_inventory(path, as_of=NOW, category="ready")["matched"] == 0
    items = {row["alpha_id"]: row for row in read_inventory(path, as_of=NOW, category="all")["items"]}
    for aid, expected_source in (
        ("atom_detail_missing_2y", "detail_classification"),
        ("atom_declared_missing_2y", "declared_alpha_type"),
    ):
        assert items[aid]["hard_state"] == "PENDING"
        assert items[aid]["missing_checks"] == ["LOW_2Y_SHARPE"]
        assert items[aid]["alpha_type"] == "ATOM"
        assert items[aid]["alpha_type_source"] == expected_source
        assert items[aid]["evidence_conflict"] is None
        assert items[aid]["category"] != "READY"


def test_alpha_type_evidence_conflict_blocks_ready_in_both_views(tmp_path):
    path = tmp_path / "evidence-conflict.db"
    _metadata(tmp_path / "job_os", "EUR", "TOP1200", "EUR.json")
    ladder_checks = [
        {"name": name, "result": "PASS"} for name in sorted(QUALITY_REQUIRED | {"IS_LADDER_SHARPE"})
    ] + [PYRAMID]
    atom_checks = [
        {"name": name, "result": "PASS"} for name in sorted(QUALITY_REQUIRED | {"LOW_2Y_SHARPE"})
    ] + [PYRAMID]
    with closing(LedgerStore(path)) as ledger:
        enable_daily_final_capture(ledger, DAY)
        _seed(ledger, "conflict_atom_class_vs_ladder", "EUR", "TOP1200", checks=ladder_checks)
        _seed(ledger, "conflict_ra_class_vs_declared_atom", "EUR", "TOP1200", checks=atom_checks)
        _seed(ledger, "conflict_ra_class_vs_2y_check", "EUR", "TOP1200", checks=atom_checks)
    with closing(ScreenStore(path)) as store, store.db:
        _read_detail(
            store.db,
            "conflict_atom_class_vs_ladder",
            {"id": "conflict_atom_class_vs_ladder", "status": "UNSUBMITTED", "classifications": [{"id": ATOM_CLASS}]},
        )
        _read_detail(
            store.db,
            "conflict_ra_class_vs_declared_atom",
            {"id": "conflict_ra_class_vs_declared_atom", "status": "UNSUBMITTED", "classifications": []},
        )
        _read_detail(
            store.db,
            "conflict_ra_class_vs_2y_check",
            {"id": "conflict_ra_class_vs_2y_check", "status": "UNSUBMITTED", "classifications": []},
        )
        for aid, proof in (
            (
                "conflict_atom_class_vs_ladder",
                {"sc": 0.42, "pc": 0.58, "categories": ["fundamental"], "pyramid_effective": 1, "checks": ladder_checks},
            ),
            (
                "conflict_ra_class_vs_declared_atom",
                {"sc": 0.42, "pc": 0.58, "alpha_type": "ATOM", "categories": ["fundamental"], "pyramid_effective": 1, "checks": atom_checks},
            ),
            (
                "conflict_ra_class_vs_2y_check",
                {"sc": 0.42, "pc": 0.58, "categories": ["fundamental"], "pyramid_effective": 1, "checks": atom_checks},
            ),
        ):
            store.db.execute(
                "INSERT INTO job_os_daily_final VALUES (?,?,?,?,?,?)",
                (DAY, aid, aid, "READY", encode(proof), AT),
            )

    for checks, detail, declared in (
        (ladder_checks, {"classifications": [{"id": ATOM_CLASS}]}, None),
        (atom_checks, {"classifications": []}, "ATOM"),
        (atom_checks, {"classifications": []}, None),
    ):
        hard, res = evaluate_ra_hard(checks, region="EUR", detail=detail, declared_alpha_type=declared)
        assert hard.state == "PENDING"
        assert hard.reason == "ALPHA_TYPE_EVIDENCE_CONFLICT"
        assert res.alpha_type is None
        assert res.source == "conflict"
        assert res.conflict_reason == "ALPHA_TYPE_EVIDENCE_CONFLICT"

    assert read_inventory(path, as_of=NOW, category="ready")["matched"] == 0
    items = {row["alpha_id"]: row for row in read_inventory(path, as_of=NOW, category="all")["items"]}
    for aid in (
        "conflict_atom_class_vs_ladder",
        "conflict_ra_class_vs_declared_atom",
        "conflict_ra_class_vs_2y_check",
    ):
        assert items[aid]["hard_state"] == "PENDING"
        assert items[aid]["alpha_type"] is None
        assert items[aid]["alpha_type_source"] == "conflict"
        assert items[aid]["evidence_conflict"] == "ALPHA_TYPE_EVIDENCE_CONFLICT"
        assert items[aid]["category"] == "HOLD"
        assert items[aid]["blocker"] == "ALPHA_TYPE_EVIDENCE_CONFLICT"
