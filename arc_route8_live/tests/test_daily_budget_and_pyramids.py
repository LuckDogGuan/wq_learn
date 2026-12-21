"""Unit tests for Route 8 daily 1,000 budget handback, lit pyramids exclusion, and deadzone Margin lift."""
from __future__ import annotations

from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from typing import Any
from zoneinfo import ZoneInfo

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from arc_route8 import ledger as arc_ledger
from arc_route8_live import __main__ as cli_main
from arc_route8_live.client import ArcBrainClient
from arc_route8_live.daemon import (
    DEFAULT_EXCLUDE_CATEGORIES,
    DEFAULT_PRIORITY_CATEGORIES,
    compute_route8_daily_usage,
    load_lit_pyramids,
    propose_refinements,
    read_control,
    read_daily_budget_state,
    refresh_daemon_snapshot,
    run_daemon,
    sync_daily_budget_state,
)
from arc_route8_live.snapshot_builder import DEFAULT_SETTINGS
from wq_research_v2.expr_validator import ExprValidator


def _today_ny() -> str:
    return datetime.now(timezone.utc).astimezone(ZoneInfo("America/New_York")).date().isoformat()


class _FakeResp:
    def __init__(self, status_code: int, payload: Any = None, headers: dict[str, str] | None = None):
        self.status_code = status_code
        self._payload = payload
        self.headers = headers or {}
        self.text = "" if payload is None else json.dumps(payload)

    def json(self) -> Any:
        return self._payload


class _ScriptedSession:
    def __init__(self, handlers: list[Any]):
        self.handlers = list(handlers)
        self.calls: list[tuple[str, str, dict[str, Any]]] = []
        self.cookies = {}
        self.verify = True
        self.trust_env = True

    def _next(self, method: str, url: str, **kwargs: Any) -> _FakeResp:
        self.calls.append((method, url, kwargs))
        nxt = self.handlers.pop(0)
        return nxt(method, url, **kwargs) if callable(nxt) else nxt

    def get(self, url: str, **kwargs: Any) -> _FakeResp:
        return self._next("GET", url, **kwargs)

    def post(self, url: str, **kwargs: Any) -> _FakeResp:
        return self._next("POST", url, **kwargs)

    def options(self, url: str, **kwargs: Any) -> _FakeResp:
        return self._next("OPTIONS", url, **kwargs)


def _patch_runtime(monkeypatch, tmp_path: Path) -> None:
    rt = tmp_path / "runtime"
    rt.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(arc_ledger, "ROOT", tmp_path)
    monkeypatch.setattr(arc_ledger, "RUNTIME", rt)


def _handoff() -> dict[str, Any]:
    return {
        "target": 8,
        "original_units": ["jobos", "timer", "agy"],
        "active_units": [],
        "inflight": 0,
        "arc_stopped": True,
        "unresolved": False,
        "quota_verified": True,
        "reservations_clear": True,
        "timer_catchup": False,
    }


def _make_bundle(parent_idx: int, expr: str, settings: dict[str, Any], *, margin: float = 0.0014, sharpe: float = 1.65) -> dict[str, Any]:
    pid = f"PB{parent_idx:04d}"
    sim_id = f"SB{parent_idx:04d}"
    regions = [("ASI", "MINVOL1M"), ("EUR", "TOP2500"), ("GLB", "MINVOL1M"), ("USA", "TOP3000")]
    cids = [f"CB{parent_idx:03d}{r[0]}" for r in regions]
    child_datas = []
    for cid, (reg, univ) in zip(cids, regions):
        checks = [
            {"name": "LOW_SHARPE", "result": "PASS", "value": sharpe},
            {"name": "LOW_FITNESS", "result": "PASS", "value": 1.2},
            {"name": "LOW_2Y_SHARPE", "result": "PASS", "value": 1.5},
            {"name": "LOW_SUB_UNIVERSE_SHARPE", "result": "PASS", "value": 1.2},
            {"name": "LOW_TURNOVER", "result": "PASS"},
            {"name": "HIGH_TURNOVER", "result": "PASS"},
            {"name": "CONCENTRATED_WEIGHT", "result": "PASS"},
            {"name": "CLUSTER_TEST", "result": "PASS"},
            {"name": "SELF_CORRELATION", "result": "PENDING"},
            {"name": "PROD_CORRELATION", "result": "PENDING"},
        ]
        child_datas.append({
            "id": cid,
            "type": "RA_CHILD",
            "parent": pid,
            "settings": {**settings, "instrumentType": "EQUITY", "region": reg, "universe": univ, "maxTrade": "ON", "maxPosition": "OFF"},
            "is": {"sharpe": sharpe, "fitness": 1.2, "turnover": 0.14, "margin": margin, "checks": checks},
        })
    p_settings = {**settings, "startDate": "2014-01-01", "endDate": "2023-12-31"}
    return {
        "simulation_id": sim_id,
        "simulation_data": {"id": sim_id, "status": "COMPLETE", "alpha": pid, "regular": expr, "settings": p_settings},
        "parent_data": {"id": pid, "type": "RA_PARENT", "regular": {"code": expr}, "settings": p_settings, "children": cids, "is": {"checks": [{"name": "REGULAR_SUBMISSION", "result": "PENDING"}]}},
        "child_datas": child_datas,
    }


def test_daily_budget_state_persists_same_ny_day_and_resets_new_day(monkeypatch, tmp_path):
    _patch_runtime(monkeypatch, tmp_path)
    live_rt = tmp_path / "live_rt"
    s1 = sync_daily_budget_state("2026-12-20", 1800, live_rt)
    assert s1["route8_day_start_activity"] == 1800
    # Restart later on the same NY day keeps original baseline (1800)
    s2 = sync_daily_budget_state("2026-12-20", 2400, live_rt)
    assert s2["route8_day_start_activity"] == 1800
    # New NY day resets baseline
    s3 = sync_daily_budget_state("2026-12-21", 50, live_rt)
    assert s3["route8_day_start_activity"] == 50
    assert s3["handback_ny_day"] is None


def test_daily_budget_1000_handback_by_ledger_and_platform_delta(monkeypatch, tmp_path):
    _patch_runtime(monkeypatch, tmp_path)
    live_rt = tmp_path / "live_rt"
    live_rt.mkdir(parents=True, exist_ok=True)
    ny_day = _today_ny()

    # Case 1: Ledger SUM(actual) already reached 1000 (even when platform_activity delta is 0)
    with closing(arc_ledger.open_ledger("exp_b_ledger")) as db:
        arc_ledger.initialize(db)
        db.execute(
            "INSERT INTO batches(id,state,size,day,started,progress,reserved,actual) VALUES(1,'COMPLETED_FULL',8,?,'t','t',1000,1000)",
            (ny_day,),
        )
        db.commit()
    handback_calls: list[tuple[str, dict[str, Any]]] = []

    def fake_orch(day: str, usage: dict[str, Any]) -> tuple[bool, list[str]]:
        handback_calls.append((day, usage))
        return True, ["worldquant-route1-eur.service"]

    c1 = ArcBrainClient(
        session=_ScriptedSession([
            _FakeResp(201),
            _FakeResp(200, {"type": "DAILY", "records": {"records": [[ny_day, 500]]}}),
        ]),
        credentials=("u", "p"),
    )
    hb1 = run_daemon(
        "exp_b_ledger",
        _handoff(),
        c1,
        route8_daily_sim_budget=1000,
        route7_check_fn=lambda: (True, []),
        orchestrator_handback_fn=fake_orch,
        runtime_dir=live_rt,
        max_cycles=2,
        sleep_fn=lambda _: None,
    )
    assert hb1["status"] == "HANDBACK_TO_ROUTE7"
    assert hb1["reason"] == "daily_budget_1000_handback_route7"
    assert hb1["handback_ny_day"] == ny_day
    assert hb1["route8_daily_used"] == 1000
    ctrl1 = read_control(live_rt)
    assert ctrl1["paused"] is True
    assert ctrl1["reason"] == "daily_budget_1000_handback_route7"
    assert ctrl1["handback_ny_day"] == ny_day
    assert read_daily_budget_state(live_rt)["handback_ny_day"] == ny_day
    assert len(handback_calls) == 1

    # Case 2: Platform delta hits 1000 after running 1 batch (ledger_actual < 1000)
    live_rt2 = tmp_path / "live_rt2"
    live_rt2.mkdir(parents=True, exist_ok=True)
    sync_daily_budget_state(ny_day, 200, live_rt2)
    priors_path = tmp_path / "priors.json"
    priors_path.write_text(json.dumps({
        "ranked_datasets": [f"macro{i}" for i in range(8)],
        "dataset_meta": {},
        "field_priors": {},
        "trap_field_patterns": [],
        "excluded_datasets": [],
    }), encoding="utf-8")
    cache = {
        f"LARGE:macro{i}": [{
            "id": f"m_f{i}", "dataset": f"macro{i}", "category": "macro", "type": "MATRIX",
            "coverages": {"ASI": 0.9, "EUR": 0.9, "GLB": 0.9, "USA": 0.9},
        }]
        for i in range(8)
    }
    (live_rt2 / "daemon_field_cache.json").write_text(json.dumps(cache), encoding="utf-8")

    sim_map: dict[str, dict[str, Any]] = {}
    alpha_map: dict[str, dict[str, Any]] = {}
    counter = {"n": 0}
    activity = {"val": 200}

    def handler(method: str, url: str, **kwargs: Any) -> _FakeResp:
        if method == "POST" and url.endswith("/authentication"):
            return _FakeResp(201)
        if method == "GET" and "/activities/simulations" in url:
            return _FakeResp(200, {"type": "DAILY", "records": {"records": [[ny_day, activity["val"]]]}})
        if method == "POST" and url.endswith("/simulations"):
            counter["n"] += 1
            b = _make_bundle(counter["n"], kwargs["json"]["regular"], kwargs["json"]["settings"])
            sim_map[b["simulation_id"]] = b
            alpha_map[b["parent_data"]["id"]] = b["parent_data"]
            for cd in b["child_datas"]:
                alpha_map[cd["id"]] = cd
            # Jump activity past start+1000 on final sim
            activity["val"] = 1205
            return _FakeResp(201, headers={"Location": f"https://api.worldquantbrain.com/simulations/{b['simulation_id']}"})
        if method == "GET" and "/simulations/" in url:
            return _FakeResp(200, sim_map[url.rstrip("/").split("/")[-1]]["simulation_data"])
        if method == "GET" and "/alphas/" in url:
            return _FakeResp(200, alpha_map[url.rstrip("/").split("/")[-1]])
        raise AssertionError(f"Unexpected {method} {url}")

    handback_calls.clear()
    c2 = ArcBrainClient(session=_ScriptedSession([handler] * 300), credentials=("u", "p"))
    hb2 = run_daemon(
        "exp_b_delta",
        _handoff(),
        c2,
        wds_priors_path=priors_path,
        universes=("LARGE",),
        route8_daily_sim_budget=1000,
        exclude_categories=("model",),
        route7_check_fn=lambda: (True, []),
        orchestrator_handback_fn=fake_orch,
        poll_interval_sec=0.0,
        runtime_dir=live_rt2,
        max_cycles=3,
        sleep_fn=lambda _: None,
    )
    assert hb2["status"] == "HANDBACK_TO_ROUTE7"
    assert hb2["route8_platform_delta_today"] == 1005
    assert hb2["route8_ledger_actual_today"] == 32
    assert hb2["route8_daily_used"] == 1005
    assert len(handback_calls) == 1


def test_uncertain_ledger_refuses_handback_even_when_budget_reached(monkeypatch, tmp_path):
    _patch_runtime(monkeypatch, tmp_path)
    live_rt = tmp_path / "live_rt"
    live_rt.mkdir(parents=True, exist_ok=True)
    ny_day = _today_ny()

    with closing(arc_ledger.open_ledger("exp_unc")) as db:
        arc_ledger.initialize(db)
        db.execute(
            "INSERT INTO batches(id,state,size,day,started,progress,reserved,actual) VALUES(1,'COMPLETED_FULL',8,?,'t','t',1000,1000)",
            (ny_day,),
        )
        db.execute(
            "INSERT INTO batches(id,state,size,day,started,progress,reserved,actual) VALUES(2,'UNCERTAIN',8,?,'t','t',32,NULL)",
            (ny_day,),
        )
        db.commit()

    called = {"hb": 0}
    c = ArcBrainClient(session=_ScriptedSession([]), credentials=("u", "p"))
    hb = run_daemon(
        "exp_unc",
        _handoff(),
        c,
        route8_daily_sim_budget=1000,
        route7_check_fn=lambda: (True, []),
        orchestrator_handback_fn=lambda *_: (called.__setitem__("hb", called["hb"] + 1) or True, []),
        runtime_dir=live_rt,
        max_cycles=1,
        sleep_fn=lambda _: None,
    )
    assert hb["status"] == "HALTED_UNCERTAIN"
    assert hb["alert"] == "ROUTE8_UNCERTAIN_NO_AUTO_HANDBACK"
    assert called["hb"] == 0
    assert read_control(live_rt)["paused"] is False


def test_exclude_model_dynamic_lit_pyramids_and_priority_ordering(monkeypatch, tmp_path):
    _patch_runtime(monkeypatch, tmp_path)
    live_rt = tmp_path / "live_rt"
    live_rt.mkdir(parents=True, exist_ok=True)
    ny_day = _today_ny()

    lit_path = live_rt / "lit_pyramids.json"
    lit_path.write_text(json.dumps({
        "by_region": {
            "ASI": ["fundamental", "analyst"],
            "EUR": ["fundamental"],
            "GLB": ["fundamental"],
            "USA": ["fundamental"],
        },
        "global_excluded": ["pv"],
    }), encoding="utf-8")
    lit = load_lit_pyramids(lit_path)
    assert "fundamental" in lit["EUR"] and "pv" in lit["ALL"]

    priors = {
        "ranked_datasets": ["model10", "fund1", "other1", "analyst1", "social1", "macro1", "news1", "risk1"],
        "dataset_meta": {},
        "field_priors": {},
        "trap_field_patterns": [],
        "excluded_datasets": [],
    }
    cache = {
        "LARGE:model10": [{"id": "mdl_f", "dataset": "model10", "category": "model", "type": "MATRIX", "coverages": {"ASI": 0.9, "EUR": 0.9, "GLB": 0.9, "USA": 0.9}}],
        "LARGE:fund1": [{"id": "fnd_f", "dataset": "fund1", "category": "fundamental", "type": "MATRIX", "coverages": {"ASI": 0.9, "EUR": 0.9, "GLB": 0.9, "USA": 0.9}}],
        "LARGE:other1": [{"id": "oth_f", "dataset": "other1", "category": "other", "type": "MATRIX", "coverages": {"ASI": 0.9, "EUR": 0.9, "GLB": 0.9, "USA": 0.9}}],
        "LARGE:analyst1": [{"id": "anl_f", "dataset": "analyst1", "category": "analyst", "type": "MATRIX", "coverages": {"ASI": 0.9, "EUR": 0.9, "GLB": 0.9, "USA": 0.9}}],  # ASI lit -> partially lit!
        "LARGE:social1": [{"id": "soc_f", "dataset": "social1", "category": "socialmedia", "type": "MATRIX", "coverages": {"ASI": 0.9, "EUR": 0.9, "GLB": 0.9, "USA": 0.9}}],
        "LARGE:macro1": [{"id": "mac_f", "dataset": "macro1", "category": "macro", "type": "MATRIX", "coverages": {"ASI": 0.9, "EUR": 0.9, "GLB": 0.9, "USA": 0.9}}],
        "LARGE:news1": [{"id": "nws_f", "dataset": "news1", "category": "news", "type": "MATRIX", "coverages": {"ASI": 0.9, "EUR": 0.9, "GLB": 0.9, "USA": 0.9}}],
        "LARGE:risk1": [{"id": "rsk_f", "dataset": "risk1", "category": "risk", "type": "MATRIX", "coverages": {"ASI": 0.9, "EUR": 0.9, "GLB": 0.9, "USA": 0.9}}],
    }
    (live_rt / "daemon_field_cache.json").write_text(json.dumps(cache), encoding="utf-8")

    # Anchor with model category must be excluded; macro anchor must be kept
    anc_path = live_rt / "anchors.json"
    anc_path.write_text(json.dumps({
        "anchors": [
            {
                "seed": "ANCHOR:LARGE:USA:model10:11111111",
                "cluster": "model10",
                "expression": "rank(ts_backfill(mdl_f, 21))",
                "settings": {**DEFAULT_SETTINGS, "universe": "LARGE"},
                "regions": ["ASI", "EUR", "GLB", "USA"],
                "fingerprint": "fp-anc-mdl",
                "fields": {"mdl_f": {"dataset": "model10", "category": "model", "regions": ["ASI", "EUR", "GLB", "USA"], "type": "MATRIX"}},
            },
            {
                "seed": "ANCHOR:LARGE:USA:macro1:22222222",
                "cluster": "macro1",
                "expression": "rank(ts_backfill(mac_f, 21))",
                "settings": {**DEFAULT_SETTINGS, "universe": "LARGE"},
                "regions": ["ASI", "EUR", "GLB", "USA"],
                "fingerprint": "fp-anc-mac",
                "fields": {"mac_f": {"dataset": "macro1", "category": "macro", "regions": ["ASI", "EUR", "GLB", "USA"], "type": "MATRIX"}},
            },
        ]
    }), encoding="utf-8")

    c = ArcBrainClient(
        session=_ScriptedSession([
            _FakeResp(201),
            _FakeResp(200, {"type": "DAILY", "records": {"records": [[ny_day, 0]]}}),
        ]),
        credentials=("u", "p"),
    )
    with closing(arc_ledger.open_ledger("exp_prio")) as db:
        arc_ledger.initialize(db)
        snap_path = refresh_daemon_snapshot(
            c, db, "exp_prio", _handoff(),
            wds_priors=priors,
            live_dir=live_rt,
            universes=("LARGE",),
            proven_anchors_path=anc_path,
            max_anchors_per_batch=3,
            max_explore_rounds=1,
            exclude_categories=DEFAULT_EXCLUDE_CATEGORIES,
            priority_categories=DEFAULT_PRIORITY_CATEGORIES,
            lit_pyramids_path=lit_path,
            sleep_fn=lambda _: None,
        )
    snap = json.loads(snap_path.read_text(encoding="utf-8"))
    seeds = [cand["seed"] for cand in snap["candidates"]]
    assert not any("model10" in s for s in seeds)
    assert not any("fund1" in s for s in seeds)  # ALL 4 regions lit for fundamental
    assert seeds[0].startswith("ANCHOR:LARGE:USA:macro1")
    # Exploration order: fully unlit priority categories (macro, socialmedia, news, risk, other) before partially lit analyst!
    exp_seeds = [s for s in seeds if not s.startswith("ANCHOR:")]
    assert exp_seeds.index("LARGE:macro1:mac_f") < exp_seeds.index("LARGE:social1:soc_f")
    assert exp_seeds.index("LARGE:social1:soc_f") < exp_seeds.index("LARGE:news1:nws_f")
    assert exp_seeds.index("LARGE:news1:nws_f") < exp_seeds.index("LARGE:risk1:rsk_f")
    assert exp_seeds.index("LARGE:risk1:rsk_f") < exp_seeds.index("LARGE:other1:oth_f")
    assert exp_seeds.index("LARGE:other1:oth_f") < exp_seeds.index("LARGE:analyst1:anl_f")


def test_propose_refinements_deadzone_margin_lift_for_sub_10bp_seed(monkeypatch, tmp_path):
    _patch_runtime(monkeypatch, tmp_path)
    live_rt = tmp_path / "live_rt"
    live_rt.mkdir(parents=True, exist_ok=True)
    base_settings = {**DEFAULT_SETTINGS, "universe": "LARGE", "decay": 10, "truncation": 0.08}
    base_expr = "group_neutralize(ts_zscore(ts_backfill(mac_f, 60), 66), sector)"
    snap = {
        "mode": "offline",
        "handoff": _handoff(),
        "glb_basis": "active_theme",
        "day_budget": 1000,
        "remaining": 4000,
        "capacity": 32,
        "excluded": [],
        "fields": {
            f"mac_{i}": {"dataset": f"macro{i}", "category": "macro", "regions": ["ASI", "EUR", "GLB", "USA"], "type": "MATRIX"}
            for i in range(8)
        },
        "candidates": [
            {
                "seed": f"LARGE:macro{i}:mac_{i}",
                "cluster": f"macro{i}",
                "type": "REGION_AGNOSTIC",
                "expression": f"group_neutralize(ts_zscore(ts_backfill(mac_{i}, 60), 66), sector)",
                "settings": dict(base_settings),
            }
            for i in range(8)
        ],
    }
    with closing(arc_ledger.open_ledger("exp_margin_lift")) as db:
        arc_ledger.initialize(db)
        batch = arc_ledger.replay(db, {"event": "prepare", "snapshot": snap})["last"]["id"]
        rows = db.execute("SELECT fingerprint, candidate FROM parents WHERE batch=? ORDER BY position", (batch,)).fetchall()
        receipts = []
        for idx, (fp, raw_cand) in enumerate(rows):
            cand = json.loads(raw_cand)
            b = _make_bundle(idx, cand["expression"], cand["settings"], margin=0.0005 if idx == 0 else 0.0002, sharpe=1.55 if idx == 0 else 0.2)
            receipts.append({
                "fingerprint": fp,
                "simulation": b["simulation_id"],
                "status": "COMPLETE",
                "parent": {
                    "id": b["parent_data"]["id"],
                    "type": "RA_PARENT",
                    "expression": cand["expression"],
                    "settings": cand["settings"],
                    "final": "PENDING",
                    "children": b["parent_data"]["children"],
                },
                "children": [
                    {
                        "parent": b["parent_data"]["id"],
                        "type": "RA_CHILD",
                        "universe": ch["settings"]["universe"],
                        "maxTrade": ch["settings"]["maxTrade"],
                        "maxPosition": ch["settings"]["maxPosition"],
                        "evidence": {
                            "id": ch["id"],
                            "region": ch["settings"]["region"],
                            "sharpe": ch["is"]["sharpe"],
                            "fitness": ch["is"]["fitness"],
                            "ladder": "PASS",
                            "subpool": "PASS",
                            "other": "PASS",
                            "self_check": "PENDING",
                            "prod_check": "PENDING",
                            "sc": None,
                            "pc": None,
                            "pool_corr": None,
                            "route7_corr": None,
                            "margin": ch["is"]["margin"],
                        },
                    }
                    for ch in b["child_datas"]
                ],
            })
        arc_ledger.replay(db, {"event": "reconcile", "batch": batch, "receipts": receipts})
        refs, ref_fields, _ = propose_refinements(
            db,
            "exp_margin_lift",
            live_dir=live_rt,
            field_cache={
                "LARGE:macro0": [{"id": "mac_0", "dataset": "macro0", "category": "macro", "type": "MATRIX", "coverages": {r: 0.9 for r in ("ASI", "EUR", "GLB", "USA")}}]
            },
            exclude_categories=("model",),
        )
        assert len(refs) == 1
        expr = refs[0]["expression"]
        assert "if_else(greater(abs(" in expr and ", 0.75)," in expr
        assert "ts_target_tvr_hump(" in expr and "lambda_min=0, lambda_max=0.9, target_tvr=0.07" in expr
        vrep = ExprValidator().validate(expr, refs[0]["settings"])
        assert vrep.valid, vrep.errors
        assert "mac_0" in ref_fields


def test_cli_daemon_defaults_exclude_model_and_budget_1000():
    # Inspect argparse defaults without touching network or starting a daemon
    import argparse

    captured: dict[str, Any] = {}
    orig_parse = argparse.ArgumentParser.parse_args

    def spy_parse(self, args=None, namespace=None):
        ns = orig_parse(self, args, namespace)
        captured["ns"] = ns
        raise SystemExit(0)

    from unittest.mock import patch
    with patch.object(argparse.ArgumentParser, "parse_args", spy_parse):
        with pytest.raises(SystemExit):
            cli_main.main(["daemon", "exp_x", "--handoff", "h.json"])
    ns = captured["ns"]
    assert ns.route8_daily_sim_budget == 1000
    assert ns.exclude_categories == "model"
    assert "macro" in ns.priority_categories and "other" in ns.priority_categories
