from contextlib import closing
from datetime import datetime, timezone
import json
import sqlite3

import pytest

from arc_route8.ledger import initialize, open_ledger, replay, report
from arc_route8.planning import POOLS, candidates, select_batch


@pytest.fixture
def db(tmp_path):
    with closing(sqlite3.connect(tmp_path / "offline.db")) as conn:
        initialize(conn)
        yield conn


def snapshot(start=0, count=8):
    ids = range(start, start + count)
    return {
        "mode": "offline", "glb_basis": None,
        "handoff": dict(target=8, original_units=["jobos"], active_units=[], inflight=0,
                        arc_stopped=True, unresolved=False, quota_verified=True,
                        reservations_clear=True, timer_catchup=False),
        "day_budget": 100, "remaining": 100, "capacity": 32, "excluded": [],
        "fields": {f"x{i}": {"regions": ["USA", "EUR"], "category": "model", "dataset": "m"}
                   for i in ids},
        "candidates": [{"seed": str(i), "cluster": str(i), "expression": f"rank(x{i})",
                        "settings": {"universe": "SMALL", "region": "ALL", "delay": 1,
                                     "simulationMode": "FULL", "maxTrade": "ON"}} for i in ids]
    }


def prepare(db, snap, now=None):
    return replay(db, {"event": "prepare", "snapshot": snap}, now=now)["last"]["id"]


def observe(db, batch, event, **kw):
    return replay(db, dict(batch=batch, event=event, **kw))


def receipts(db, batch):
    result = []
    for (raw,) in db.execute("SELECT candidate FROM parents WHERE batch=?", (batch,)):
        candidate = json.loads(raw)
        key = "p" + str(batch) + "-" + candidate["seed"]
        children = []
        for region in candidate["regions"]:
            children.append({
                "parent": key, "type": "RA_CHILD", "universe": POOLS["SMALL"][region],
                "evidence": dict(id=key + region, region=region, sharpe=2.4, fitness=1.7,
                                 ladder="PASS", subpool="PASS", other="PASS")
            })
        result.append(dict(fingerprint=candidate["fingerprint"], simulation="s" + key, children=children,
                           parent=dict(id=key, type="RA_PARENT", expression=candidate["expression"],
                                       settings=candidate["settings"], final="PENDING",
                                       children=[c["evidence"]["id"] for c in children])))
    return result[::-1]


def test_stall_recovery_and_halt(db):
    for first, size in [(0, 8), (8, 7), (15, 6)]:
        batch = prepare(db, snapshot(first))
        assert report(db)["size"] == size
        observe(db, batch, "accepted", location=f"offline/{batch}")
        observe(db, batch, "stall")
        observe(db, batch, "stall")
        with pytest.raises(ValueError, match="slot"):
            prepare(db, snapshot(32))
        status = observe(db, batch, "complete", receipts=receipts(db, batch))
        assert status["last"]["actual"] == size * 2
        assert {p["verdict"] for p in status["parents"]} == {"ARC_SC_PENDING"}
        with pytest.raises(ValueError, match="closed"):
            observe(db, batch, "uncertain")
    assert status["state"] == "HALTED"
    assert len(status["parents"]) == 21
    with pytest.raises(ValueError, match="halted"):
        prepare(db, snapshot(100))


def test_rejected_can_repack_but_read_429_never_downgrades(db):
    batch = prepare(db, snapshot())
    observe(db, batch, "capacity_rejected", confirmed_unaccepted=True)
    batch = prepare(db, snapshot())
    observe(db, batch, "accepted", location="offline/2")
    observe(db, batch, "query_429")
    assert observe(db, batch, "complete", receipts=receipts(db, batch))["size"] == 7
    with pytest.raises(ValueError, match="not enough"):
        prepare(db, snapshot())


@pytest.mark.parametrize("error", ["missing", "duplicate", "wrong_parent", "wrong_type", "wrong_input"])
def test_incomplete_mapping_blocks_all_resends(db, error):
    batch = prepare(db, snapshot())
    observe(db, batch, "accepted", location="offline/1")
    rows = receipts(db, batch)
    if error == "missing":
        rows.pop()
    if error == "duplicate":
        rows[-1]["simulation"] = rows[0]["simulation"]
    if error == "wrong_parent":
        rows[-1]["children"][0]["parent"] = "another"
    if error == "wrong_type":
        rows[-1]["parent"]["type"] = "REGULAR"
    if error == "wrong_input":
        rows[-1]["parent"]["expression"] = "rank(different)"
    assert observe(db, batch, "complete", receipts=rows)["state"] == "UNCERTAIN"
    status = observe(db, batch, "reconcile", receipts=rows)
    assert status["state"] == "RESULTS_UNOBSERVED"
    assert not status["parents"]
    with pytest.raises(ValueError, match="closed"):
        observe(db, batch, "reconcile", receipts=receipts(db, batch))
    with pytest.raises(ValueError, match="slot"):
        prepare(db, snapshot(10))


def test_reopen_after_lost_receipt(tmp_path):
    path = tmp_path / "restart.db"
    with closing(sqlite3.connect(path)) as db:
        initialize(db)
        batch = prepare(db, snapshot())
    with closing(sqlite3.connect(path)) as db:
        initialize(db)
        with pytest.raises(ValueError, match="slot"):
            prepare(db, snapshot(10))
        status = observe(db, batch, "reconcile", receipts=receipts(db, batch))
        assert status["state"] == "READY"
        assert status["last"]["reconciled"] == 1


def test_ny_rollover(db):
    snap = snapshot()
    snap["day_budget"] = 16
    batch = prepare(db, snap, datetime(2026, 12, 16, 4, 59, tzinfo=timezone.utc))
    observe(db, batch, "reconcile", receipts=receipts(db, batch))
    new = snapshot(10)
    new["day_budget"] = 16
    with pytest.raises(ValueError, match="quota"):
        prepare(db, new, datetime(2026, 12, 16, 4, 59, tzinfo=timezone.utc))
    prepare(db, new, datetime(2026, 12, 16, 5, 0, tzinfo=timezone.utc))


@pytest.mark.parametrize("key,value", [("mode", "live"), ("inflight", 1), ("active_units", ["agy"]),
                                       ("remaining", 15), ("capacity", 15)])
def test_blocked_snapshots(db, key, value):
    snap = snapshot()
    target = snap["handoff"] if key in snap["handoff"] else snap
    target[key] = value
    with pytest.raises(ValueError):
        prepare(db, snap)
    assert report(db)["last"] is None


def test_coverage_and_authorization():
    s = snapshot()
    s["fields"]["x0"]["regions"].append("GLB")
    with pytest.raises(ValueError, match="GLB"):
        candidates(s)
    s["glb_basis"] = "user_request"
    assert "GLB" in candidates(s)[0].regions
    s["candidates"][0]["expression"] = "min(rank(x0),rank(x1))"
    s["glb_basis"] = None
    assert "GLB" not in candidates(s)[0].regions
    s["fields"]["x1"]["regions"] = ["USA"]
    with pytest.raises(ValueError, match="intersection"):
        candidates(s)


def test_coverage_categories_and_duplicates():
    s = snapshot()
    s["candidates"][0]["expression"] = "min(rank(x0),min(rank(x1),rank(x2)))"
    s["fields"]["x1"]["category"] = "news"
    s["fields"]["x2"]["category"] = "fundamental"
    with pytest.raises(ValueError, match="category"):
        candidates(s)
    s = snapshot()
    s["candidates"][0]["cluster"] = "1"
    assert select_batch(candidates(s), 8, set()) == []


@pytest.mark.parametrize("name", ["", "../data", "C:/production", "a.db", "..", "data\\db"])
def test_no_arbitrary_output_path(name):
    with pytest.raises(ValueError):
        open_ledger(name)


def test_six_round_cap_and_retained_versions(db):
    for round_no in range(1, 7):
        snap = snapshot()
        snap["day_budget"] = 128
        for c in snap["candidates"]:
            c["settings"]["decay"] = round_no
        batch = prepare(db, snap)
        observed = receipts(db, batch)
        if round_no == 1:
            for item in observed:
                item["parent"].update(final="PASS", included=item["parent"]["children"])
                for c in item["children"]:
                    c["evidence"].update(self_check="PASS", prod_check="PASS", sc=.4, pc=.6,
                                         pool_corr=.5, route7_corr=.61)
        status = observe(db, batch, "reconcile", receipts=observed)
    assert len(status["parents"]) == 48
    assert status["parents"][0]["verdict"] == "ARC_DELIVERABLE"
    assert status["retained_by_seed"]["0"] == {"parent": "p1-0", "regions": 2}
    assert list(status["usage"].values()) == [{"observed": 96, "reserved": 0}]
    assert len(status["parents"][0]["route7_warning"]) == 2
    assert status["parents"][-1]["verdict"] == "ARC_SC_PENDING"
    for c in snap["candidates"]:
        c["settings"]["decay"] = 7
    with pytest.raises(ValueError, match="six rounds"):
        prepare(db, snap)
    assert report(db)["last"]["id"] == 6


def test_known_failure_is_not_missing_or_weak(db):
    batch = prepare(db, snapshot())
    rows = receipts(db, batch)
    rows[0] = dict(status="ERROR", charged=1, simulation=rows[0]["simulation"],
                   fingerprint=rows[0]["fingerprint"])
    status = observe(db, batch, "reconcile", receipts=rows)
    assert len(status["parents"]) == 7
    assert status["last"]["actual"] == 15
    assert status["failed"][0]["verdict"] == "SIMULATION_FAILED"


def test_lost_response_with_late_recovery(db):
    batch = prepare(db, snapshot())
    observe(db, batch, "uncertain")
    with pytest.raises(ValueError, match="invalid transition"):
        observe(db, batch, "capacity_rejected", confirmed_unaccepted=True)
    status = observe(db, batch, "reconcile", receipts=receipts(db, batch))
    assert status["state"] == "READY"


@pytest.mark.parametrize("expression", ["x0 + x1", "x0 * x1", "trade_when(x0,x1,x2)",
                                         "ts_target_tvr_decay(x0,lambda_max=1.2)"])
def test_reuse_static_constraints(expression):
    data = snapshot()
    data["candidates"][0]["expression"] = expression
    with pytest.raises(ValueError):
        candidates(data)


def test_d1_and_unknown_coverage():
    data = snapshot()
    data["candidates"][0]["settings"]["delay"] = 0
    with pytest.raises(ValueError):
        candidates(data)
    data = snapshot()
    data["fields"]["x0"]["regions"].append("unknown")
    with pytest.raises(ValueError):
        candidates(data)


def test_prepare_skips_exhausted_seed_when_fresh_candidates_exist(db):
    for round_no in range(1, 7):
        snap = snapshot(0, 8)
        snap["day_budget"] = 256
        for c in snap["candidates"]:
            c["settings"]["decay"] = round_no
        batch = prepare(db, snap)
        status = observe(db, batch, "reconcile", receipts=receipts(db, batch))
    assert status["sealed_seeds"] == ["0", "1", "2", "3", "4", "5", "6", "7"]

    mixed = snapshot(0, 16)
    mixed["day_budget"] = 256
    for i in range(8):
        mixed["candidates"][i]["settings"]["decay"] = 7
    batch = prepare(db, mixed)
    pending_seeds = [p["seed"] for p in report(db)["pending"]]
    assert "0" not in pending_seeds
    assert pending_seeds == [str(i) for i in range(8, 16)]


def test_asi_child_validation_and_submit_maxtrade_rule(tmp_path):
    with closing(sqlite3.connect(tmp_path / "asi_ok.db")) as conn:
        initialize(conn)
        snap = snapshot(0, 8)
        for f in snap["fields"].values():
            f["regions"] = ["USA", "ASI"]
        batch = prepare(conn, snap)
        rows = receipts(conn, batch)
        for item in rows:
            for c in item["children"]:
                if c["evidence"]["region"] == "ASI":
                    c["maxTrade"] = "ON"
                    c["maxPosition"] = "OFF"
        assert observe(conn, batch, "reconcile", receipts=rows)["state"] == "READY"

        snap2 = snapshot(10, 8)
        for f in snap2["fields"].values():
            f["regions"] = ["USA", "ASI"]
        batch2 = prepare(conn, snap2)
        rows2 = receipts(conn, batch2)
        for item in rows2:
            for c in item["children"]:
                if c["evidence"]["region"] == "ASI":
                    c["maxTrade"] = "OFF"
                    c["maxPosition"] = "ON"
        assert observe(conn, batch2, "reconcile", receipts=rows2)["state"] == "READY"

    with closing(sqlite3.connect(tmp_path / "asi_pass_off.db")) as conn:
        initialize(conn)
        snap3 = snapshot(20, 8)
        for f in snap3["fields"].values():
            f["regions"] = ["USA", "ASI"]
        batch3 = prepare(conn, snap3)
        rows3 = receipts(conn, batch3)
        for item in rows3:
            for c in item["children"]:
                if c["evidence"]["region"] == "ASI":
                    c["maxTrade"] = "OFF"
                    c["maxPosition"] = "ON"
        rows3[0]["parent"].update(final="PASS", included=rows3[0]["parent"]["children"])
        assert observe(conn, batch3, "reconcile", receipts=rows3)["state"] == "RESULTS_UNOBSERVED"

    with closing(sqlite3.connect(tmp_path / "asi_both_on.db")) as conn:
        initialize(conn)
        snap4 = snapshot(30, 8)
        for f in snap4["fields"].values():
            f["regions"] = ["USA", "ASI"]
        batch4 = prepare(conn, snap4)
        rows4 = receipts(conn, batch4)
        for item in rows4:
            for c in item["children"]:
                if c["evidence"]["region"] == "ASI":
                    c["maxTrade"] = "ON"
                    c["maxPosition"] = "ON"
        assert observe(conn, batch4, "reconcile", receipts=rows4)["state"] == "RESULTS_UNOBSERVED"


def test_double2_and_margin_tiebreak_in_retained_by_seed(db):
    for r, sharpe, fitness, margin in [(1, 1.9, 1.5, 10.0), (2, 1.9, 1.5, 14.0), (3, 2.2, 2.1, 11.0)]:
        snap = snapshot(0, 8)
        snap["day_budget"] = 128
        for c in snap["candidates"]:
            c["settings"]["decay"] = r
        batch = prepare(db, snap)
        rows = receipts(db, batch)
        for item in rows:
            item["parent"].update(final="PASS", included=item["parent"]["children"])
            for c in item["children"]:
                c["evidence"].update(
                    sharpe=sharpe, fitness=fitness, margin=margin,
                    self_check="PASS", prod_check="PASS",
                    sc=0.4, pc=0.5, pool_corr=0.4, route7_corr=0.4,
                )
        status = observe(db, batch, "reconcile", receipts=rows)
        if r == 2:
            assert status["retained_by_seed"]["0"] == {"parent": "p2-0", "regions": 2}
        if r == 3:
            assert status["retained_by_seed"]["0"] == {"parent": "p3-0", "regions": 2}
    p3_card = [p for p in status["parents"] if p["parent"] == "p3-0"][0]
    assert p3_card["is_double2"] is True
    assert p3_card["double2_regions"] == ["EUR", "USA"]
    assert p3_card["min_margin"] == 11.0
