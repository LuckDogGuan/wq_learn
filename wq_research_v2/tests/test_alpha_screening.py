import argparse
import csv
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import pytest
import requests

from wq_research_v2 import alpha_screen_cli
from wq_research_v2.alpha_screen_cli import export_csv, snapshot_db
from wq_research_v2.alpha_screen_evidence import ScreenEvidence
from wq_research_v2.alpha_screen_rules import (
    ATOM_CLASS, PC_LIMIT, SC_LIMIT, QUALITY_REQUIRED, Structure, atom_precheck,
    correlation, ppa_precheck, prescreen, ra_final, ra_hard,
)
from wq_research_v2.alpha_screen_store import ScreenStore
from wq_research_v2.alpha_screening import BatchScreen, pool_decision
from wq_research_v2.auth_session import BrainAuthenticationError
from wq_research_v2.ledger_store import LedgerStore
from wq_research_v2.sc_local import LocalSCEngine


SETTINGS = {"instrumentType": "EQUITY", "region": "EUR", "universe": "TOP1200", "delay": 1,
            "neutralization": "INDUSTRY", "simulationMode": "FULL", "maxTrade": "OFF"}
EMPTY_THEMES = {"themes": [], "pure_quota": {}}


def checks_for(atom=False):
    return [{"name": name, "result": "PASS"} for name in sorted(QUALITY_REQUIRED)] + [
        {"name": "LOW_2Y_SHARPE" if atom else "IS_LADDER_SHARPE", "result": "PASS", "value": 2.20, "limit": 1.58},
    ]


def terminal():
    return [{"name": name, "result": "PASS"} for name in ("SELF_CORRELATION", "PROD_CORRELATION", "REGULAR_SUBMISSION")]


def make_ledger(path):
    ledger = LedgerStore(path)
    ledger._conn.execute("""INSERT INTO experiment_batches
        (batch_id,queue_type,source_side,region,universe,delay,simulation_mode,slots_required,status,created_at_utc,updated_at_utc,est_platform_date)
        VALUES ('sample','NORMAL','ADMIN_ORIGINAL','EUR','TOP1200',1,'FULL',1,'RUNNING','2026-12-02','2026-12-02','2026-12-02')""")
    for key, alpha_id, mode, status in (
        ("a", "sampleReady", "FULL", "COMPLETED_FULL"), ("b", "sampleQuick", "QUICK", "COMPLETED_QUICK"),
        ("c", None, "FULL", "SUBMITTED"), ("d", "sampleReady", "QUICK", "COMPLETED_QUICK"),
    ):
        ledger._conn.execute("""INSERT INTO sim_tasks
            (task_id,batch_id,payload_fingerprint,canonical_dedup_key,source_side,queue_type,region,universe,delay,
            simulation_mode,expression,settings_json,status,alpha_id,sharpe,fitness,margin,turnover,checks_json)
            VALUES (?,'sample',?,?,'ADMIN_ORIGINAL','NORMAL','EUR','TOP1200',1,?,'rank(close)',?,?,?,2.3,1.1,0.001,0.2,?)""",
            (key, key, key, mode, json.dumps({**SETTINGS, "simulationMode": mode}), status, alpha_id, json.dumps(checks_for())))
    ledger._conn.commit()
    ledger.close()


def test_full_inventory_resume_and_in_place_completion(tmp_path):
    source = tmp_path / "source.db"
    make_ledger(source)
    snapshot = snapshot_db(source, tmp_path / "snapshot.db")
    assert snapshot["quick_check"] == "ok"
    assert snapshot["counts"] == {"sim_tasks": 4}
    assert snapshot["foreign_key_violations"] == 0
    with closing(ScreenStore(tmp_path / "screen.db")) as store:
        options = {"scope": "test"}
        run = store.begin(options)
        store.import_source(run, "ledger", source)
        assert store.begin(options) == run
        runner = BatchScreen(store, None, EMPTY_THEMES, 0)
        runner.scan({"ledger": source}, options, apply_tags=False)
        status = store.status()
        assert status["sources"][0]["processed"] == 4
        assert status["candidates"] == {"FULL": 1, "QUICK": 1}
        assert status["input_counts"]["SUBMITTED"] == 1
        assert status["stages"]["ra_final"] == {"PENDING_SC": 1}
        with sqlite3.connect(source) as conn:
            conn.execute("UPDATE sim_tasks SET status='COMPLETED_FULL', alpha_id='sampleNew' WHERE task_id='c'")
        runner.scan({"ledger": source}, options, apply_tags=False)
        assert store.status()["candidates"] == {"FULL": 2, "QUICK": 1}
        assert store.status()["sources"][0]["processed"] == 4
        assert store.latest("ra_final", "sampleNew")["state"] != "READY"


def test_strict_thresholds_and_official_pc_exception():
    hard = ra_hard(checks_for(), atom=False, region="EUR")
    assert hard.state == "PASS"
    sc = correlation(0.649999, SC_LIMIT, {})
    assert sc.state == "PASS"
    assert correlation(0.65, SC_LIMIT, {}).state == "FAIL"
    result = ra_final(terminal(), hard, sc, correlation(0.70, PC_LIMIT, {}))
    assert result.state == "PC_RESCUE" and result.tags == ("SC_PASS",)
    assert ra_final([], hard, sc, correlation(0.699999, PC_LIMIT, {})).state == "PENDING_FINAL"
    assert ra_hard(checks_for()[:-1] + [{"name": "IS_LADDER_SHARPE", "result": "WARNING", "value": 1.36, "limit": 1.58}],
                   atom=False, region="EUR").state == "FAIL"


def test_historical_mirror_is_deduplicated_and_cannot_infer_full(tmp_path):
    source = tmp_path / "source.db"
    archive = tmp_path / "archive.db"
    make_ledger(source)
    with sqlite3.connect(archive) as conn:
        conn.executescript("""
        CREATE TABLE alphas(alpha_id TEXT PRIMARY KEY,status,stage,type,date_created,date_submitted,regular_code,description);
        CREATE TABLE alpha_settings(alpha_id TEXT PRIMARY KEY,region,universe,delay,instrument_type,max_trade,neutralization);
        CREATE TABLE alpha_is_stats(alpha_id TEXT PRIMARY KEY,sharpe,fitness,margin,turnover);
        CREATE TABLE alpha_is_checks(alpha_id,name,result,value,limit_val);
        CREATE TABLE alpha_classifications(alpha_id,class_id);
        INSERT INTO alphas VALUES ('sampleReady','UNSUBMITTED','IS','REGULAR','2026-06-01',NULL,'rank(close)',NULL);
        INSERT INTO alphas VALUES ('archiveOnly','UNSUBMITTED','IS','REGULAR','2026-06-01',NULL,'rank(close)',NULL);
        INSERT INTO alpha_settings VALUES ('archiveOnly','EUR','TOP1200',1,'EQUITY','OFF','INDUSTRY');
        INSERT INTO alpha_is_stats VALUES ('archiveOnly',2.3,1.2,0.001,0.2);
        """)
    with closing(ScreenStore(tmp_path / "screen.db")) as store:
        runner = BatchScreen(store, None, EMPTY_THEMES, 0)
        runner.scan({"ledger": source, "archive": archive}, {"scope": "both"}, apply_tags=False)
        assert store.status()["candidates"] == {"FULL": 1, "PENDING_MODE": 1, "QUICK": 1}
        assert sum(store.status()["input_counts"].values()) == 6
        runner.scan({"ledger": source}, {"scope": "primary"}, apply_tags=False)
        assert store.status()["candidates"] == {"FULL": 1, "QUICK": 1}
        assert sum(store.status()["input_counts"].values()) == 4


def test_prescreen_low_sharpe_and_factory():
    # 全段夏普 < 0.5 → 排除
    assert prescreen({"is": {"sharpe": 0.3}}).state == "EXCLUDED_LOW_SHARPE"
    assert prescreen({"is": {"sharpe": -0.5}}).state == "EXCLUDED_LOW_SHARPE"
    # 夏普 == 0.5 边界不排除（严格小于）
    assert prescreen({"is": {"sharpe": 0.5}}) is None
    # 近两年 Sharpe 为 0 → 厂字型排除
    assert prescreen({"is": {"sharpe": 1.2, "checks": [
        {"name": "LOW_2Y_SHARPE", "result": "FAIL", "value": 0}]}}).state == "EXCLUDED_FACTORY"
    # 有效年份 < 8 → 厂字型排除
    assert prescreen({"is": {"sharpe": 1.2}, "active_years": 5}).state == "EXCLUDED_FACTORY"
    # 最大平坦天数 >= 200 → 厂字型排除
    assert prescreen({"is": {"sharpe": 1.2}, "max_flat_streak_days": 250}).state == "EXCLUDED_FACTORY"
    # 正常因子 / 夏普缺失 / 近两年 Sharpe 正常 → 不排除
    assert prescreen({"is": {"sharpe": 1.2}}) is None
    assert prescreen({"is": {}}) is None
    assert prescreen({"is": {"sharpe": 1.2, "checks": [
        {"name": "LOW_2Y_SHARPE", "result": "PASS", "value": 1.9}]}}) is None
    assert prescreen({"is": {"sharpe": 1.2}, "active_years": 8, "max_flat_streak_days": 199}) is None


def test_prescreen_applied_before_hard_check(tmp_path):
    source = tmp_path / "source.db"
    make_ledger(source)
    with sqlite3.connect(source) as conn:
        conn.execute("UPDATE sim_tasks SET sharpe=0.3 WHERE task_id='a'")
    with closing(ScreenStore(tmp_path / "screen.db")) as store:
        runner = BatchScreen(store, None, EMPTY_THEMES, 0)
        runner.scan({"ledger": source}, {"scope": "test"}, apply_tags=False)
        assert store.status()["candidates"] == {"EXCLUDED_LOW_SHARPE": 1, "QUICK": 1}
        assert store.status()["stages"]["ra_hard"] == {}


def test_atom_and_ppa_structural_checks_keep_separate_evidence():
    detail = {"classifications": [{"id": ATOM_CLASS}], "is": {"sharpe": 1.3}, "settings": SETTINGS}
    expr = Structure(("x", "y", "industry"), ("rank", "group_rank"))
    assert atom_precheck(expr, {"x": "news59", "y": "news59"}, detail, checks_for(atom=True)).state == "ATOM_CHECK"
    assert atom_precheck(expr, {"x": "news59", "y": "pv1"}, detail, checks_for(atom=True)).state == "PENDING_STRUCTURE"
    now = datetime.now(timezone.utc)
    theme = {"id": "valid", "starts_at": now - timedelta(days=1), "ends_at": now + timedelta(days=1),
             "regions": ["EUR"], "universes": []}
    matches = [{"name": "MATCHES_THEMES", "result": "WARNING", "themes": [{"id": "other"}]},
               {"name": "MATCHES_THEMES", "result": "PASS", "themes": [{"id": "valid"}]}]
    assert ppa_precheck(expr, detail, matches, [theme], now).state == "PPA_CHECK"
    assert ppa_precheck(expr, detail, matches[:1], [theme], now).state == "PENDING_THEME"
    repeated = Structure(("x",), ("rank",) * 9 + ("ts_backfill", "group_backfill"))
    assert ppa_precheck(repeated, detail, matches, [theme], now).state == "STRUCTURE_FAILED"
    assert ppa_precheck(expr, detail, matches, [theme], theme["ends_at"]).state == "PENDING_THEME"


def test_pairwise_missing_and_high_correlation(tmp_path):
    dates = pd.date_range("2026-01-01", periods=110).strftime("%Y-%m-%d")
    pnl = pd.Series(np.cumsum(np.random.default_rng(1).normal(size=110)), index=dates)
    with closing(LocalSCEngine(tmp_path / "cache.db")) as cache:
        assert pool_decision("second", pnl, [("first", pnl)], cache, {}).state == "CLUSTER_RESERVE"
        assert pool_decision("second", pnl, [("first", pnl.iloc[:10])], cache, {}).state == "PENDING_POOL"


class RecordingPlatform:
    def __init__(self):
        self.tags = ["existing"]
        self.name = None
        self.patches = []
        self.dates = pd.date_range("2026-01-01", periods=110).strftime("%Y-%m-%d")
        self.rng = np.random.default_rng(13)
        self.fail_readback = False

    def get(self, endpoint, **kwargs):
        if endpoint == "/alphas/sampleReady":
            data = {"id": "sampleReady", "status": "UNSUBMITTED", "regular": {"code": "rank(close)"},
                    "settings": SETTINGS, "is": {"sharpe": 2.3, "fitness": 1.1, "margin": 0.001, "checks": checks_for()},
                    "tags": self.tags, "name": self.name}
            if self.fail_readback and self.patches:
                return response(503, {})
        elif endpoint.endswith("/check"):
            data = {"checks": checks_for() + terminal()}
        elif endpoint.endswith("/correlations/prod"):
            data = {"max": 0.65, "records": [[0.6, 0.65, 1]]}
        elif endpoint.endswith("/recordsets/pnl"):
            data = {"records": list(zip(self.dates, np.cumsum(self.rng.normal(size=110)).tolist()))}
        elif endpoint.startswith("/users/self/alphas"):
            data = {"results": [] if kwargs.get("params", {}).get("tag") else [{"id": "peer", "settings": SETTINGS}]}
        else:
            raise AssertionError(endpoint)
        return response(200, data)

    def patch(self, endpoint, *, explicit_user_confirmed, json, **kwargs):
        assert endpoint == "/alphas/sampleReady" and explicit_user_confirmed
        self.patches.append(json)
        self.tags = json.get("tags", self.tags)
        self.name = json.get("name", self.name)
        return response(200, {})


def response(status, data):
    result = requests.Response()
    result.status_code = status
    result._content = json.dumps(data).encode()
    return result


def test_live_screener_and_tag_readback(tmp_path):
    source = tmp_path / "source.db"
    make_ledger(source)
    platform = RecordingPlatform()
    with closing(ScreenStore(tmp_path / "screen.db")) as store, closing(LocalSCEngine(tmp_path / "cache.db")) as cache:
        evidence = ScreenEvidence(store, platform, cache, pace=0)
        scan = BatchScreen(store, evidence, EMPTY_THEMES, 0)
        run = scan.scan({"ledger": source}, {"live": True}, apply_tags=True)
        assert store.latest("ra_final", "sampleReady")["state"] == "READY"
        assert store.latest("tag_sync", "sampleReady")["state"] == "SYNCED"
        assert set(platform.tags) == {"Useful", "existing"}
        assert platform.name.startswith("SC ") and platform.name.endswith("PC 0.650")
        scan.sync_tags(run, apply_tags=True)
        assert len(platform.patches) == 1
        report = tmp_path / "ready.csv"
        assert export_csv(store, report, "ready") == 1
        with report.open(encoding="utf-8-sig") as handle:
            assert next(csv.DictReader(handle))["alpha_id"] == "sampleReady"


def test_existing_useful_with_missing_pnl_blocks_new_tag(tmp_path):
    class ExistingUsefulPlatform(RecordingPlatform):
        def get(self, endpoint, **kwargs):
            if kwargs.get("params", {}).get("tag") == "Useful":
                return response(200, {"results": [{"id": "oldUseful", "settings": SETTINGS, "tags": ["Useful"]}]})
            if endpoint == "/alphas/oldUseful/recordsets/pnl":
                return response(200, {"records": []})
            return super().get(endpoint, **kwargs)

    source = tmp_path / "source.db"
    make_ledger(source)
    platform = ExistingUsefulPlatform()
    with closing(ScreenStore(tmp_path / "screen.db")) as store, closing(LocalSCEngine(tmp_path / "cache.db")) as cache:
        scan = BatchScreen(store, ScreenEvidence(store, platform, cache, pace=0), EMPTY_THEMES, 0)
        scan.scan({"ledger": source}, {}, apply_tags=True)
        status = store.latest("ra_final", "sampleReady")
        assert status["state"] == "PENDING_POOL"
        assert status["reason"] == "CURRENT_USEFUL_PAIRWISE_EVIDENCE_MISSING"
        assert all("Useful" not in patch.get("tags", []) for patch in platform.patches)


def test_patch_without_verified_readback_stays_pending(tmp_path):
    source = tmp_path / "source.db"
    make_ledger(source)
    platform = RecordingPlatform()
    platform.fail_readback = True
    with closing(ScreenStore(tmp_path / "screen.db")) as store, closing(LocalSCEngine(tmp_path / "cache.db")) as cache:
        screen = BatchScreen(store, ScreenEvidence(store, platform, cache, pace=0), EMPTY_THEMES, 0)
        run = screen.scan({"ledger": source}, {"live": True}, apply_tags=True)
        assert store.latest("tag_sync", "sampleReady")["state"] == "PENDING_READBACK"
        screen.sync_tags(run, apply_tags=True)
        assert len(platform.patches) == 1


def test_stale_endpoint_evidence_blocks_tagging(tmp_path):
    source = tmp_path / "source.db"
    make_ledger(source)
    platform = RecordingPlatform()
    with closing(ScreenStore(tmp_path / "screen.db")) as store, closing(LocalSCEngine(tmp_path / "cache.db")) as cache:
        screen = BatchScreen(store, ScreenEvidence(store, platform, cache, pace=0), EMPTY_THEMES, 0)
        run = screen.scan({"ledger": source}, {"live": True}, apply_tags=False)
        assert store.latest("ra_final", "sampleReady")["state"] == "READY"
        with store.db:
            store.db.execute("UPDATE screen_reads SET observed_at_utc='2026-01-01T00:00:00+00:00' WHERE endpoint='pc'")
        screen.sync_tags(run, apply_tags=True)
        assert store.latest("tag_sync", "sampleReady")["reason"] == "TERMINAL_EVIDENCE_EXPIRED"
        assert not platform.patches


def test_serve_drains_more_than_250_alphas_before_waiting(monkeypatch, tmp_path):
    source = tmp_path / "source.db"
    dest = tmp_path / "screen.db"
    make_ledger(source)
    with closing(sqlite3.connect(source)) as conn, conn:
        conn.execute("""WITH RECURSIVE ids(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM ids WHERE n < 250)
            INSERT INTO sim_tasks (task_id,batch_id,payload_fingerprint,canonical_dedup_key,source_side,queue_type,
                region,universe,delay,simulation_mode,expression,settings_json,status,alpha_id,sharpe,fitness,margin,turnover,checks_json)
            SELECT 'x' || n,batch_id,'x' || n,'x' || n,source_side,queue_type,region,universe,delay,simulation_mode,
                   expression,settings_json,status,'sample' || n,sharpe,fitness,margin,turnover,checks_json
            FROM sim_tasks, ids WHERE task_id='a'""")

    class Platform:
        def get(self, endpoint, **_kwargs):
            alpha_id = endpoint.removeprefix("/alphas/")
            assert "/" not in alpha_id
            return response(200, {"id": alpha_id, "status": "UNSUBMITTED", "regular": {"code": "rank(close)"},
                "settings": SETTINGS, "is": {"sharpe": 0.8, "checks": [{"name": "LOW_SHARPE", "result": "FAIL"}]}})

        def close(self):
            pass

    def stop_when_idle(seconds):
        assert seconds == 600
        with closing(ScreenStore(dest, read_only=True)) as store:
            assert store.status()["run"]["phase"] == "DONE"
            assert store.db.execute("SELECT count(*) FROM screen_reads WHERE endpoint='detail'").fetchone()[0] == 251
        raise StopIteration

    monkeypatch.setattr(alpha_screen_cli, "BrainAuthSession", Platform)
    monkeypatch.setattr(alpha_screen_cli, "IS_WINDOWS", False)
    monkeypatch.setattr(alpha_screen_cli, "DEFAULT_CONTROL_PATH", tmp_path / "runtime_control.json")
    monkeypatch.setattr(alpha_screen_cli, "ScreenEvidence", lambda store, client, cache: ScreenEvidence(store, client, cache, pace=0))
    monkeypatch.setattr(alpha_screen_cli.time, "sleep", stop_when_idle)
    parser = argparse.ArgumentParser()
    alpha_screen_cli.add_actions(parser)
    args = parser.parse_args(["serve", "--live", "--db", str(dest), "--ledger", str(source), "--sc-cache", str(tmp_path / "sc.db")])
    with pytest.raises(StopIteration):
        alpha_screen_cli.screen_command(args)


def test_busy_delay_applies_to_other_endpoints_without_overlapping(monkeypatch, tmp_path):
    class Clock:
        now = 1000.0

        def monotonic(self):
            return self.now

        def sleep(self, seconds):
            self.now += seconds

    class Platform:
        calls = []

        def get(self, endpoint, **kwargs):
            self.calls.append((endpoint, clock.now))
            status = 429 if len(self.calls) == 1 else (503 if len(self.calls) == 2 else 200)
            reply = response(status, {})
            if status == 429:
                reply.headers["Retry-After"] = "420.0"
            if status == 503:
                raise BrainAuthenticationError(reply)
            return reply

    clock = Clock()
    monkeypatch.setattr("wq_research_v2.alpha_screen_evidence.time", clock)
    platform = Platform()
    with closing(ScreenStore(tmp_path / "screen.db")) as store, closing(LocalSCEngine(tmp_path / "cache.db")) as cache:
        transport = ScreenEvidence(store, platform, cache, pace=1.0)
        assert transport.get("/alphas/one").status_code == 429
        assert transport.get("/users/self/alphas").status_code == 503
        transport.get("/alphas/two")
        assert platform.calls == [("/alphas/one", 1000), ("/users/self/alphas", 1420), ("/alphas/two", 1430)]


def test_pnl_retries_empty_200_warmup_without_long_cooldown(monkeypatch, tmp_path):
    class Platform:
        def __init__(self):
            self.calls = 0

        def get(self, endpoint, **kwargs):
            self.calls += 1
            if endpoint == "/alphas/fresh1/recordsets/pnl":
                if self.calls == 1:
                    r = requests.Response()
                    r.status_code = 200
                    r._content = b""
                    return r
                dates = pd.date_range("2026-01-01", periods=80).strftime("%Y-%m-%d").tolist()
                return response(200, {"records": [[d, float(i)] for i, d in enumerate(dates)]})
            if endpoint == "/alphas/emptyRec/recordsets/pnl":
                return response(200, {"records": []})
            raise AssertionError(endpoint)

    sleeps = []
    from wq_research_v2 import alpha_screen_evidence as ase_mod

    base_now = datetime(2026, 12, 10, 6, 0, 0, tzinfo=timezone.utc)
    clock_state = {"offset": 0.0}

    class FakeDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            dt = base_now + timedelta(seconds=clock_state["offset"])
            return dt if tz is None else dt.astimezone(tz)

    def fake_sleep(seconds):
        sleeps.append(seconds)
        clock_state["offset"] += seconds

    monkeypatch.setattr(ase_mod, "datetime", FakeDatetime)
    monkeypatch.setattr(ase_mod.time, "sleep", fake_sleep)
    platform = Platform()
    with closing(ScreenStore(tmp_path / "screen.db")) as store, closing(LocalSCEngine(tmp_path / "cache.db")) as cache:
        ev = ScreenEvidence(store, platform, cache, pace=0)
        pnl = ev.pnl("fresh1", "rev1")
        assert pnl is not None and len(pnl) == 80
        assert len(sleeps) == 1 and 2.0 <= sleeps[0] <= 2.5
        # Explicit {"records": []} must NOT retry in a tight loop
        before = len(sleeps)
        assert ev.pnl("emptyRec", "rev1") is None
        assert len(sleeps) == before
