"""Mocked unit tests for arc_route8_live client, snapshot builder, and pilot runner."""
from __future__ import annotations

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
from arc_route8_live.client import ArcBrainClient
from arc_route8_live.daemon import (
    compute_runway_stats,
    prewarm_field_cache,
    propose_refinements,
    refresh_daemon_snapshot,
    run_daemon,
    write_control,
)
from arc_route8_live.pilot import normalize_batch_receipts, reconcile_batch, run_pilot
from arc_route8_live.proven_anchors import (
    LOOKUP_SCHEMA_VERSION,
    _seed_lookup_cache,
    extract_raw_anchors_from_db,
    verify_and_build_proven_anchors,
)
from arc_route8_live.snapshot_builder import DEFAULT_SETTINGS, DEFAULT_TEMPLATES, build_snapshot, find_exact_field_in_region
from arc_route8_live.wds_arc_priors import build_wds_arc_priors, load_wds_arc_priors
from wq_research_v2.config_loader import WDS_DATA_DIR
from wq_research_v2.expr_validator import ExprValidator


def _today_ny() -> str:
    return datetime.now(timezone.utc).astimezone(ZoneInfo("America/New_York")).date().isoformat()


class FakeResponse:
    def __init__(self, status_code: int, payload: Any = None, headers: dict[str, str] | None = None, text: str | None = None):
        self.status_code = status_code
        self._payload = payload
        self.headers = headers or {}
        if text is not None:
            self.text = text
        elif payload is None:
            self.text = ""
        else:
            self.text = json.dumps(payload)

    def json(self) -> Any:
        return self._payload


class ScriptedSession:
    def __init__(self, handlers: list[Any]):
        self.handlers = list(handlers)
        self.calls: list[tuple[str, str, dict[str, Any]]] = []
        self.cookies = {}
        self.verify = True
        self.trust_env = True

    def _next(self, method: str, url: str, **kwargs: Any) -> FakeResponse:
        self.calls.append((method, url, kwargs))
        if not self.handlers:
            raise AssertionError(f"Unexpected HTTP call: {method} {url}")
        nxt = self.handlers.pop(0)
        return nxt(method, url, **kwargs) if callable(nxt) else nxt

    def get(self, url: str, **kwargs: Any) -> FakeResponse:
        return self._next("GET", url, **kwargs)

    def post(self, url: str, **kwargs: Any) -> FakeResponse:
        return self._next("POST", url, **kwargs)

    def options(self, url: str, **kwargs: Any) -> FakeResponse:
        return self._next("OPTIONS", url, **kwargs)


def _sample_snapshot(n_candidates: int = 8) -> dict[str, Any]:
    datasets = [f"ds{i}" for i in range(n_candidates)]
    fields = {}
    cands = []
    for i, ds in enumerate(datasets):
        fid = f"f_{i}"
        fields[fid] = {
            "dataset": ds,
            "category": "model",
            "regions": ["ASI", "EUR", "GLB", "USA"],
            "type": "MATRIX",
        }
        cands.append({
            "seed": ds,
            "cluster": ds,
            "type": "REGION_AGNOSTIC",
            "expression": f"group_neutralize(ts_zscore(ts_backfill({fid}, 60), 66), sector)",
            "settings": dict(DEFAULT_SETTINGS),
        })
    return {
        "mode": "offline",
        "handoff": {
            "target": 8,
            "original_units": ["jobos", "timer", "agy"],
            "active_units": [],
            "inflight": 0,
            "arc_stopped": True,
            "unresolved": False,
            "quota_verified": True,
            "reservations_clear": True,
            "timer_catchup": False,
        },
        "glb_basis": "active_theme",
        "day_budget": 160,
        "remaining": 4000,
        "capacity": 32,
        "excluded": [],
        "fields": fields,
        "candidates": cands,
    }


def _make_alpha_bundle(parent_idx: int, expr: str) -> dict[str, Any]:
    pid = f"P{parent_idx:04d}"
    sim_id = f"SIM{parent_idx:04d}"
    regions = [("ASI", "TOP500"), ("EUR", "TOP800"), ("GLB", "TOPDIV3000"), ("USA", "TOP1000")]
    cids = [f"C{parent_idx:03d}{r[0]}" for r in regions]
    child_datas = []
    for cid, (reg, univ) in zip(cids, regions):
        c_settings = {
            **DEFAULT_SETTINGS,
            "instrumentType": "EQUITY",
            "region": reg,
            "universe": univ,
            "startDate": "2014-01-01",
            "endDate": "2023-12-31",
            "maxTrade": "ON" if reg == "ASI" else "ON",
            "maxPosition": "OFF",
        }
        pass_base = reg in ("EUR", "USA")
        checks = [
            {"name": "LOW_SHARPE", "result": "PASS" if pass_base else "FAIL", "value": 2.15 if pass_base else 0.9},
            {"name": "LOW_FITNESS", "result": "PASS" if pass_base else "FAIL", "value": 2.05 if pass_base else 0.5},
            {"name": "LOW_2Y_SHARPE", "result": "PASS" if pass_base else "FAIL", "value": 1.8 if pass_base else 0.7},
            {"name": "LOW_SUB_UNIVERSE_SHARPE", "result": "PASS", "value": 1.4},
            {"name": "LOW_TURNOVER", "result": "PASS"},
            {"name": "HIGH_TURNOVER", "result": "PASS"},
            {"name": "CONCENTRATED_WEIGHT", "result": "PASS"},
            {"name": "CLUSTER_TEST", "result": "PASS"},
            {"name": "SELF_CORRELATION", "result": "PASS" if reg == "EUR" else "PENDING", "value": 0.41 if reg == "EUR" else None},
            {"name": "PROD_CORRELATION", "result": "PENDING"},
            {"name": "MATCHES_THEMES", "result": "WARNING"},
        ]
        child_datas.append({
            "id": cid,
            "type": "RA_CHILD",
            "parent": pid,
            "settings": c_settings,
            "is": {
                "sharpe": 2.15 if pass_base else 0.9,
                "fitness": 2.05 if pass_base else 0.5,
                "margin": 0.0014 if pass_base else 0.0002,
                "checks": checks,
            },
        })
    parent_data = {
        "id": pid,
        "type": "RA_PARENT",
        "regular": {"code": expr},
        "settings": {**DEFAULT_SETTINGS, "startDate": "2014-01-01", "endDate": "2023-12-31"},
        "children": cids,
        "is": {"checks": [{"name": "REGULAR_SUBMISSION", "result": "PENDING"}]},
    }
    return {
        "simulation_id": sim_id,
        "simulation_data": {"id": sim_id, "status": "COMPLETE", "alpha": pid, "regular": expr, "settings": parent_data["settings"]},
        "parent_data": parent_data,
        "child_datas": child_datas,
    }


def _patch_runtime(monkeypatch, tmp_path: Path) -> None:
    rt = tmp_path / "runtime"
    rt.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(arc_ledger, "ROOT", tmp_path)
    monkeypatch.setattr(arc_ledger, "RUNTIME", rt)


def test_allowlist_blocks_submit_check_and_patch():
    sess = ScriptedSession([])
    client = ArcBrainClient(session=sess, credentials=("u", "p"))
    for method, target in [
        ("POST", "/alphas/abc123/submit"),
        ("GET", "/alphas/abc123/check"),
        ("POST", "/alphas/abc123/check"),
        ("PATCH", "/alphas/abc123"),
        ("DELETE", "/simulations/abc123"),
        ("GET", "http://api.worldquantbrain.com/data-fields"),
        ("GET", "https://evil.example.com/alphas/abc123"),
    ]:
        with pytest.raises(PermissionError):
            client.request(method, target)
    assert sess.calls == []


def test_build_snapshot_queries_four_regions(tmp_path):
    handoff = _sample_snapshot(1)["handoff"]
    handlers = [
        FakeResponse(201),  # auth
        FakeResponse(200, {"type": "DAILY", "records": {"records": [[_today_ny(), 120]]}}),
    ]
    for ds in ("dsA", "dsB"):
        for reg in ("ASI", "EUR", "GLB", "USA"):
            handlers.append(FakeResponse(200, {"results": [
                {"id": f"{ds}_f1", "type": "MATRIX", "coverage": 0.85, "category": {"id": "model"}, "dataset": {"id": ds}}
            ]}))
    client = ArcBrainClient(session=ScriptedSession(handlers), credentials=("u", "p"))
    snap = build_snapshot(client, handoff, datasets=("dsA", "dsB"), min_candidates=2)
    assert snap["remaining"] == 5000 - 120 - 200
    assert len(snap["candidates"]) == 2
    assert sorted(snap["fields"]["dsA_f1"]["regions"]) == ["ASI", "EUR", "GLB", "USA"]


def test_pilot_normal_8_parent_batch_and_normalization(monkeypatch, tmp_path):
    _patch_runtime(monkeypatch, tmp_path)
    snap = _sample_snapshot(8)
    snap_path = tmp_path / "snap.json"
    snap_path.write_text(json.dumps(snap), encoding="utf-8")

    handlers: list[Any] = [
        FakeResponse(201),  # auth
        FakeResponse(200, {"type": "DAILY", "records": {"records": [["2026-12-16", 50]]}}),  # pre-batch activity
        FakeResponse(201, headers={"Location": "https://api.worldquantbrain.com/simulations/MULTISIM1"}),
        FakeResponse(200, {"progress": 0.5}),  # poll 1
        FakeResponse(200, {"status": "COMPLETE", "children": [f"SIM{i:04d}" for i in range(8)]}),  # poll 2
    ]
    for i in range(8):
        b = _make_alpha_bundle(i, snap["candidates"][i]["expression"])
        handlers.append(FakeResponse(200, b["simulation_data"]))
        handlers.append(FakeResponse(200, b["parent_data"]))
        for cd in b["child_datas"]:
            handlers.append(FakeResponse(200, cd))
    handlers.append(FakeResponse(200, {"type": "DAILY", "records": {"records": [["2026-12-16", 82]]}}))

    client = ArcBrainClient(session=ScriptedSession(handlers), credentials=("u", "p"))
    summary = run_pilot(
        "test_ok",
        snap_path,
        client,
        batches=1,
        dispatch_mode="array",
        poll_interval_sec=0.0,
        runtime_dir=tmp_path / "live_rt",
        sleep_fn=lambda _: None,
    )
    rep = summary["ledger"]
    assert rep["state"] == "READY"
    assert rep["size"] == 8
    assert rep["last"]["actual"] == 32
    assert len(rep["parents"]) == 8
    assert all(p["is_double2"] for p in rep["parents"])
    assert (tmp_path / "live_rt" / "test_ok_batch1_raw.json").exists()


def test_pilot_serial_mode_8_single_object_parents(monkeypatch, tmp_path):
    _patch_runtime(monkeypatch, tmp_path)
    snap = _sample_snapshot(8)
    snap_path = tmp_path / "snap.json"
    snap_path.write_text(json.dumps(snap), encoding="utf-8")

    handlers: list[Any] = [
        FakeResponse(201),  # auth
        FakeResponse(200, {"type": "DAILY", "records": {"records": [["2026-12-16", 10]]}}),
    ]
    for i in range(8):
        b = _make_alpha_bundle(i, snap["candidates"][i]["expression"])
        handlers.append(FakeResponse(201, headers={"Location": f"https://api.worldquantbrain.com/simulations/{b['simulation_id']}"}))
        handlers.append(FakeResponse(200, {"progress": 0.35}))
        handlers.append(FakeResponse(200, b["simulation_data"]))
        handlers.append(FakeResponse(200, b["parent_data"]))
        for cd in b["child_datas"]:
            handlers.append(FakeResponse(200, cd))
    handlers.append(FakeResponse(200, {"type": "DAILY", "records": {"records": [["2026-12-16", 42]]}}))

    sess = ScriptedSession(handlers)
    client = ArcBrainClient(session=sess, credentials=("u", "p"))
    summary = run_pilot(
        "test_serial",
        snap_path,
        client,
        batches=1,
        dispatch_mode="serial",
        poll_interval_sec=0.0,
        runtime_dir=tmp_path / "live_rt",
        sleep_fn=lambda _: None,
    )
    rep = summary["ledger"]
    assert rep["state"] == "READY"
    assert rep["last"]["actual"] == 32
    assert len(rep["parents"]) == 8
    sim_posts = [kw["json"] for m, url, kw in sess.calls if m == "POST" and url.endswith("/simulations")]
    assert len(sim_posts) == 8
    assert all(isinstance(body, dict) and body["type"] == "REGION_AGNOSTIC" for body in sim_posts)


def test_pilot_serial_persistent_429_steps_gear_8_to_7(monkeypatch, tmp_path):
    _patch_runtime(monkeypatch, tmp_path)
    snap = _sample_snapshot(8)
    snap_path = tmp_path / "snap.json"
    snap_path.write_text(json.dumps(snap), encoding="utf-8")

    handlers: list[Any] = [
        FakeResponse(201),  # auth
        FakeResponse(200, {"type": "DAILY", "records": {"records": [["2026-12-16", 0]]}}),
        FakeResponse(429, headers={"Retry-After": "5"}),
        FakeResponse(429, headers={"Retry-After": "5"}),
        FakeResponse(429, headers={"Retry-After": "5"}),  # triggers capacity_rejected -> size 7
        FakeResponse(200, {"type": "DAILY", "records": {"records": [["2026-12-16", 0]]}}),
    ]
    for i in range(7):
        b = _make_alpha_bundle(i, snap["candidates"][i]["expression"])
        handlers.append(FakeResponse(201, headers={"Location": f"https://api.worldquantbrain.com/simulations/{b['simulation_id']}"}))
        handlers.append(FakeResponse(200, b["simulation_data"]))
        handlers.append(FakeResponse(200, b["parent_data"]))
        for cd in b["child_datas"]:
            handlers.append(FakeResponse(200, cd))
    handlers.append(FakeResponse(200, {"type": "DAILY", "records": {"records": [["2026-12-16", 28]]}}))

    client = ArcBrainClient(session=ScriptedSession(handlers), credentials=("u", "p"))
    summary = run_pilot(
        "test_serial_429",
        snap_path,
        client,
        batches=1,
        dispatch_mode="serial",
        poll_interval_sec=0.0,
        runtime_dir=tmp_path / "live_rt",
        sleep_fn=lambda _: None,
    )
    rep = summary["ledger"]
    assert rep["state"] == "READY"
    assert rep["size"] == 7
    assert rep["last"]["actual"] == 28


def test_pilot_capacity_429_steps_8_to_7_to_6_and_query_429_does_not_drop(monkeypatch, tmp_path):
    _patch_runtime(monkeypatch, tmp_path)
    snap = _sample_snapshot(8)
    snap_path = tmp_path / "snap.json"
    snap_path.write_text(json.dumps(snap), encoding="utf-8")

    handlers: list[Any] = [
        FakeResponse(201),  # auth
        FakeResponse(200, {"type": "DAILY", "records": {"records": [["2026-12-16", 0]]}}),
        FakeResponse(429, headers={"Retry-After": "5"}, text="concurrent cap"),  # size 8 rejected -> 7
        FakeResponse(200, {"type": "DAILY", "records": {"records": [["2026-12-16", 0]]}}),
        FakeResponse(429, headers={"Retry-After": "5"}, text="concurrent cap"),  # size 7 rejected -> 6
        FakeResponse(200, {"type": "DAILY", "records": {"records": [["2026-12-16", 0]]}}),
        FakeResponse(201, headers={"Location": "https://api.worldquantbrain.com/simulations/MULTISIM6"}),  # size 6 accepted
        FakeResponse(429, headers={"Retry-After": "5"}),  # query 429 should NOT drop size
        FakeResponse(200, {"status": "COMPLETE", "children": [f"SIM{i:04d}" for i in range(6)]}),
    ]
    for i in range(6):
        b = _make_alpha_bundle(i, snap["candidates"][i]["expression"])
        handlers.append(FakeResponse(200, b["simulation_data"]))
        handlers.append(FakeResponse(200, b["parent_data"]))
        for cd in b["child_datas"]:
            handlers.append(FakeResponse(200, cd))
    handlers.append(FakeResponse(200, {"type": "DAILY", "records": {"records": [["2026-12-16", 24]]}}))

    client = ArcBrainClient(session=ScriptedSession(handlers), credentials=("u", "p"))
    summary = run_pilot(
        "test_429",
        snap_path,
        client,
        batches=1,
        dispatch_mode="array",
        poll_interval_sec=0.0,
        runtime_dir=tmp_path / "live_rt",
        sleep_fn=lambda _: None,
    )
    rep = summary["ledger"]
    assert rep["state"] == "READY"
    assert rep["size"] == 6
    assert rep["last"]["actual"] == 24


def test_pilot_missing_location_marks_uncertain(monkeypatch, tmp_path):
    _patch_runtime(monkeypatch, tmp_path)
    snap = _sample_snapshot(8)
    snap_path = tmp_path / "snap.json"
    snap_path.write_text(json.dumps(snap), encoding="utf-8")

    handlers = [
        FakeResponse(201),
        FakeResponse(200, {"type": "DAILY", "records": {"records": [["2026-12-16", 0]]}}),
        FakeResponse(201, headers={}),  # missing Location
        FakeResponse(200, {"type": "DAILY", "records": {"records": [["2026-12-16", 0]]}}),
    ]
    client = ArcBrainClient(session=ScriptedSession(handlers), credentials=("u", "p"))
    summary = run_pilot(
        "test_uncertain",
        snap_path,
        client,
        batches=1,
        dispatch_mode="serial",
        runtime_dir=tmp_path / "live_rt",
        sleep_fn=lambda _: None,
    )
    assert summary["ledger"]["state"] == "UNCERTAIN"


def test_normalize_receipts_merges_sim_and_parent_settings():
    snap = _sample_snapshot(1)
    row = snap["candidates"][0]
    row["fingerprint"] = "fp-merge-0"
    bundle = _make_alpha_bundle(0, row["expression"])
    # Simulate real BRAIN payload: GET /simulations/{id} omits simulationMode, GET /alphas/{id} includes it.
    sim_settings = dict(bundle["simulation_data"]["settings"])
    sim_settings.pop("simulationMode", None)
    bundle["simulation_data"]["settings"] = sim_settings

    receipts = normalize_batch_receipts([row], [bundle])
    assert len(receipts) == 1
    assert receipts[0]["fingerprint"] == "fp-merge-0"
    assert receipts[0]["parent"]["settings"]["simulationMode"] == "FULL"


def test_default_settings_and_templates_pass_expr_validator():
    assert DEFAULT_SETTINGS["neutralization"] == "STATISTICAL"
    assert DEFAULT_SETTINGS["decay"] == 12
    assert DEFAULT_SETTINGS["truncation"] == 0.10
    assert DEFAULT_SETTINGS["maxTrade"] == "OFF"
    assert DEFAULT_SETTINGS["maxPosition"] == "OFF"
    from arc_route8_live.snapshot_builder import AUX_PV1_FIELD_META
    v = ExprValidator()
    allowed = {"test_sig"} | set(AUX_PV1_FIELD_META)
    for tpl in DEFAULT_TEMPLATES:
        expr = tpl.format(x="ts_backfill(test_sig, 60)")
        rep = v.validate(expr, DEFAULT_SETTINGS)
        assert rep.valid, f"{tpl}: {rep.errors}"
        assert "test_sig" in rep.fields_used and set(rep.fields_used) <= allowed, f"Unexpected fields in {tpl}: {rep.fields_used}"


def test_region_priority_tier_prefers_4r_and_usa_inclusive_3r():
    from arc_route8_live.daemon import _region_priority_tier
    assert _region_priority_tier(["ASI", "EUR", "GLB", "USA"]) < _region_priority_tier(["EUR", "GLB", "USA"])
    assert _region_priority_tier(["EUR", "GLB", "USA"]) < _region_priority_tier(["ASI", "EUR", "GLB"])
    assert _region_priority_tier(["ASI", "EUR", "GLB"]) < _region_priority_tier(["EUR", "USA"])
    assert _region_priority_tier(["EUR", "USA"]) < _region_priority_tier(["EUR", "GLB"])


def test_snapshot_filters_noise_retries_429_and_verifies_exact_regions():
    handoff = _sample_snapshot(1)["handoff"]
    priors = {
        "ranked_datasets": ["risk60", "fundamental94"],
        "dataset_meta": {
            "risk60": {"recommended_all_neut": "REVERSION_AND_MOMENTUM"},
            "fundamental94": {"recommended_all_neut": "COUNTRY"},  # unsafe ALL neut -> fallback STATISTICAL
        },
        "field_priors": {
            "rsk60_t4_bad": {"dataset": "risk60", "best_tier": "T4", "avg_sharpe": 1.2, "reject": True},
            "rsk60_t1_good": {"dataset": "risk60", "best_tier": "T1", "avg_sharpe": 0.9, "reject": False},
        },
        "trap_field_patterns": [r"^anl10_.*_flag_.*$"],
        "known_fake_vector_datasets": [],
        "excluded_datasets": ["techindi_model", "finnews_nlp_scores", "pv1"],
    }

    def handler(method: str, url: str, **kwargs: Any) -> FakeResponse:
        if url.endswith("/authentication"):
            return FakeResponse(201)
        if url.endswith("/activities/simulations"):
            return FakeResponse(200, {"type": "DAILY", "records": {"records": [["2026-12-16", 200]]}})
        params = kwargs.get("params") or {}
        ds = params.get("dataset.id")
        reg = params.get("region")
        search = params.get("search")
        if ds == "risk60" and reg == "ASI" and not search:
            # Inject a transient 429 first
            if not hasattr(handler, "retried"):
                handler.retried = True
                return FakeResponse(429, headers={"Retry-After": "0.01"})
        if ds == "risk60":
            return FakeResponse(200, {"results": [
                {"id": "actual_update_flag_ndt", "type": "MATRIX", "coverage": 1.0, "category": {"id": "risk"}, "dataset": {"id": "risk60"}},
                {"id": "fnd17_2_usdtorepexrate", "type": "MATRIX", "coverage": 0.99, "category": {"id": "risk"}, "dataset": {"id": "risk60"}},
                {"id": "headline_word_count", "type": "MATRIX", "coverage": 0.99, "category": {"id": "risk"}, "dataset": {"id": "risk60"}},
                {"id": "mws59_event_time_value", "type": "MATRIX", "coverage": 0.99, "category": {"id": "risk"}, "dataset": {"id": "risk60"}},
                {"id": "oth296_wqreceivetime", "type": "MATRIX", "coverage": 0.99, "category": {"id": "risk"}, "dataset": {"id": "risk60"}},
                {"id": "pv149_status_5", "type": "MATRIX", "coverage": 0.99, "category": {"id": "risk"}, "dataset": {"id": "risk60"}},
                {"id": "auditor_switch_indicator_prev_year", "type": "MATRIX", "coverage": 0.99, "category": {"id": "risk"}, "dataset": {"id": "risk60"}},
                {"id": "mws54_eventerinfo_fullyearflag", "type": "VECTOR", "coverage": 0.99, "category": {"id": "risk"}, "dataset": {"id": "risk60"}},
                {"id": "rsk60_t4_bad", "type": "MATRIX", "coverage": 0.99, "category": {"id": "risk"}, "dataset": {"id": "risk60"}},
                {"id": "rsk60_t1_good", "type": "MATRIX", "coverage": 0.88, "category": {"id": "risk"}, "dataset": {"id": "risk60"}},
            ]})
        if ds == "fundamental94" and not search:
            if reg in ("ASI", "USA"):
                return FakeResponse(200, {"results": [
                    {"id": "fnd94_clean_score", "type": "MATRIX", "coverage": 0.85, "category": {"id": "fundamental"}, "dataset": {"id": "fundamental94"}},
                ]})
            return FakeResponse(200, {"results": []})
        if ds == "fundamental94" and search == "fnd94_clean_score":
            if reg == "EUR":
                return FakeResponse(200, {"results": [
                    {"id": "fnd94_clean_score", "type": "MATRIX", "coverage": 0.81, "category": {"id": "fundamental"}, "dataset": {"id": "fundamental94"}},
                ]})
            return FakeResponse(200, {"results": []})
        return FakeResponse(200, {"results": []})

    client = ArcBrainClient(session=ScriptedSession([handler] * 40), credentials=("u", "p"))
    snap = build_snapshot(
        client,
        handoff,
        wds_priors=priors,
        min_candidates=2,
        sleep_fn=lambda _: None,
    )
    assert len(snap["candidates"]) == 2
    assert "rsk60_t1_good" in snap["fields"]
    for rejected_id in (
        "actual_update_flag_ndt",
        "fnd17_2_usdtorepexrate",
        "headline_word_count",
        "mws59_event_time_value",
        "oth296_wqreceivetime",
        "pv149_status_5",
        "auditor_switch_indicator_prev_year",
        "mws54_eventerinfo_fullyearflag",
        "rsk60_t4_bad",
    ):
        assert rejected_id not in snap["fields"]
    assert snap["candidates"][0]["settings"]["neutralization"] == "REVERSION_AND_MOMENTUM"
    assert snap["candidates"][1]["settings"]["neutralization"] == "STATISTICAL"
    assert snap["fields"]["fnd94_clean_score"]["regions"] == ["ASI", "EUR", "USA"]


@pytest.mark.parametrize("persistent_mismatch", [False, True])
def test_pilot_concurrent_batch_rolling_refill_and_429_throttle(monkeypatch, tmp_path, persistent_mismatch):
    _patch_runtime(monkeypatch, tmp_path)
    snap = _sample_snapshot(8)
    snap_path = tmp_path / "snap.json"
    snap_path.write_text(json.dumps(snap), encoding="utf-8")

    bundles = [_make_alpha_bundle(i, snap["candidates"][i]["expression"]) for i in range(8)]
    if persistent_mismatch:
        bundles[0]["parent_data"]["children"].pop(2)
        bundles[0]["child_datas"].pop(2)
    by_sim = {b["simulation_id"]: b for b in bundles}
    by_alpha: dict[str, dict[str, Any]] = {}
    for b in bundles:
        by_alpha[b["parent_data"]["id"]] = b["parent_data"]
        for cd in b["child_datas"]:
            by_alpha[cd["id"]] = cd

    poll_counts: dict[str, int] = {}
    post_idx = {"n": 0}
    throttled_once = {"done": False}
    now_clock = {"t": 100.0}

    def fake_clock() -> float:
        return now_clock["t"]

    def fake_sleep(sec: float) -> None:
        now_clock["t"] += max(0.0, float(sec))

    def handler(method: str, url: str, **kwargs: Any) -> FakeResponse:
        if method == "POST" and url.endswith("/authentication"):
            return FakeResponse(201)
        if method == "GET" and "/activities/simulations" in url:
            return FakeResponse(200, {"type": "DAILY", "records": {"records": [["2026-12-16", 20]]}})
        if method == "POST" and url.endswith("/simulations"):
            # Trigger a non-fatal dispatch 429 on 3rd POST attempt while 1+ sims are in flight
            if post_idx["n"] == 2 and not throttled_once["done"]:
                throttled_once["done"] = True
                return FakeResponse(429, headers={"Retry-After": "5"})
            i = post_idx["n"]
            post_idx["n"] += 1
            sim_id = bundles[i]["simulation_id"]
            return FakeResponse(201, headers={"Location": f"https://api.worldquantbrain.com/simulations/{sim_id}"})
        if method == "GET" and "/simulations/" in url:
            sim_id = url.rstrip("/").split("/")[-1]
            poll_counts[sim_id] = poll_counts.get(sim_id, 0) + 1
            if poll_counts[sim_id] == 1:
                return FakeResponse(200, {"progress": 0.4})
            return FakeResponse(200, by_sim[sim_id]["simulation_data"])
        if method == "GET" and "/alphas/" in url:
            aid = url.rstrip("/").split("/")[-1]
            return FakeResponse(200, by_alpha[aid])
        raise AssertionError(f"Unexpected {method} {url}")

    sess = ScriptedSession([handler] * 200)
    client = ArcBrainClient(session=sess, credentials=("u", "p"))
    summary = run_pilot(
        "test_concurrent",
        snap_path,
        client,
        batches=1,
        dispatch_mode="concurrent",
        max_concurrency=3,
        max_child_slots=8,
        poll_interval_sec=1.0,
        runtime_dir=tmp_path / "live_rt",
        sleep_fn=fake_sleep,
        clock_fn=fake_clock,
    )
    rep = summary["ledger"]
    assert rep["state"] == "READY"
    assert rep["last"]["actual"] == (31 if persistent_mismatch else 32)
    assert len(rep["parents"]) == (7 if persistent_mismatch else 8)
    assert post_idx["n"] == 8
    assert rep["last"]["reconciled"] == int(persistent_mismatch)
    if persistent_mismatch:
        assert rep["last"]["state"] == "COMPLETED_FULL"
        assert rep["skipped"] == [{
            "batch": 1, "seed": "ds0", "parent": "P0000",
            "verdict": "REGION_MISMATCH_SKIPPED",
            "expected_regions": ["ASI", "EUR", "GLB", "USA"],
            "observed_regions": ["ASI", "EUR", "USA"],
        }]
        assert "ds0" in rep["sealed_seeds"]
    diag_lines = (tmp_path / "live_rt" / "test_concurrent_diag.jsonl").read_text(encoding="utf-8").splitlines()
    assert any('"stage": "post_429_throttle"' in ln for ln in diag_lines)


def test_wds_arc_priors_build_and_fallback(tmp_path):
    fb = load_wds_arc_priors(tmp_path / "missing.json")
    assert fb["source"] == "fallback"
    assert fb["ranked_datasets"] == []
    if WDS_DATA_DIR.is_dir():
        priors = build_wds_arc_priors(WDS_DATA_DIR)
        assert len(priors["ranked_datasets"]) >= 20
        assert "pv1" not in priors["ranked_datasets"]
        assert "techindi_model" not in priors["ranked_datasets"]
        for meta in priors["dataset_meta"].values():
            assert meta["recommended_all_neut"] in ("STATISTICAL", "REVERSION_AND_MOMENTUM")


def test_concurrent_first_fit_6_child_slots_packs_non_adjacent_2child(monkeypatch, tmp_path):
    _patch_runtime(monkeypatch, tmp_path)
    # 8 candidates: idx 0 has 4 regions, idx 1 has 4 regions, idx 2 has 2 regions, rest have 4 regions
    snap = _sample_snapshot(8)
    snap["fields"]["f_2"]["regions"] = ["GLB", "USA"]
    snap_path = tmp_path / "snap_ff.json"
    snap_path.write_text(json.dumps(snap), encoding="utf-8")

    # Build matching bundles (idx 2 has 2 children, others 4 children)
    bundles = []
    for i in range(8):
        b = _make_alpha_bundle(i, snap["candidates"][i]["expression"])
        if i == 2:
            b["child_datas"] = [c for c in b["child_datas"] if c["settings"]["region"] in ("GLB", "USA")]
            b["parent_data"]["children"] = [c["id"] for c in b["child_datas"]]
        bundles.append(b)
    by_sim = {b["simulation_id"]: b for b in bundles}
    by_alpha: dict[str, dict[str, Any]] = {}
    for b in bundles:
        by_alpha[b["parent_data"]["id"]] = b["parent_data"]
        for cd in b["child_datas"]:
            by_alpha[cd["id"]] = cd

    posted_exprs: list[str] = []
    poll_counts: dict[str, int] = {}
    expr_to_idx = {snap["candidates"][i]["expression"]: i for i in range(8)}
    clock = {"t": 100.0}

    def handler(method: str, url: str, **kwargs: Any) -> FakeResponse:
        if method == "POST" and url.endswith("/authentication"):
            return FakeResponse(201)
        if method == "GET" and "/activities/simulations" in url:
            return FakeResponse(200, {"type": "DAILY", "records": {"records": [["2026-12-16", 0]]}})
        if method == "POST" and url.endswith("/simulations"):
            expr = kwargs["json"]["regular"]
            idx = expr_to_idx[expr]
            posted_exprs.append(snap["candidates"][idx]["seed"])
            sim_id = bundles[idx]["simulation_id"]
            return FakeResponse(201, headers={"Location": f"https://api.worldquantbrain.com/simulations/{sim_id}"})
        if method == "GET" and "/simulations/" in url:
            sim_id = url.rstrip("/").split("/")[-1]
            poll_counts[sim_id] = poll_counts.get(sim_id, 0) + 1
            if poll_counts[sim_id] == 1:
                return FakeResponse(200, {"progress": 0.5})
            return FakeResponse(200, by_sim[sim_id]["simulation_data"])
        if method == "GET" and "/alphas/" in url:
            return FakeResponse(200, by_alpha[url.rstrip("/").split("/")[-1]])
        raise AssertionError(f"Unexpected {method} {url}")

    client = ArcBrainClient(session=ScriptedSession([handler] * 200), credentials=("u", "p"))
    summary = run_pilot(
        "test_ff6",
        snap_path,
        client,
        batches=1,
        dispatch_mode="concurrent",
        max_concurrency=3,
        max_child_slots=6,
        poll_interval_sec=0.0,
        runtime_dir=tmp_path / "live_rt",
        sleep_fn=lambda s: clock.__setitem__("t", clock["t"] + max(0.0, float(s))),
        clock_fn=lambda: clock["t"],
    )
    assert summary["ledger"]["state"] == "READY"
    assert summary["ledger"]["last"]["actual"] == 30
    # ds0 (4 slots) dispatched first, ds1 (4 slots) skipped initially because 4+4 > 6, ds2 (2 slots) packed!
    assert posted_exprs[0] == "ds0"
    assert posted_exprs[1] == "ds2"


def test_propose_refinements_single_axis_and_six_round_cap(monkeypatch, tmp_path):
    _patch_runtime(monkeypatch, tmp_path)
    live_rt = tmp_path / "live_rt"
    live_rt.mkdir(parents=True, exist_ok=True)
    snap = _sample_snapshot(8)
    snap["candidates"][0]["seed"] = "ds0:f_0"
    snap["candidates"][0]["cluster"] = "ds0"
    snap["candidates"][1]["seed"] = "ds1:f_1"
    snap["candidates"][1]["cluster"] = "ds1"

    db = arc_ledger.open_ledger("test_ref")
    try:
        arc_ledger.initialize(db)
        batch = arc_ledger.replay(db, {"event": "prepare", "snapshot": snap})["last"]["id"]
        rows = db.execute("SELECT fingerprint, candidate FROM parents WHERE batch=? ORDER BY position", (batch,)).fetchall()
        raw_items = []
        receipts = []
        for idx, (fp, raw_cand) in enumerate(rows):
            cand = json.loads(raw_cand)
            b = _make_alpha_bundle(idx, cand["expression"])
            # Make ds0 high-turnover & Sh=1.2; ds1 weak Sh=0.2
            for ch in b["child_datas"]:
                ch["is"]["sharpe"] = 1.25 if idx == 0 else 0.2
                ch["is"]["fitness"] = 0.8 if idx == 0 else 0.1
                ch["is"]["turnover"] = 0.26 if idx == 0 else 0.1
            raw_items.append(b)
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
                            "ladder": "FAIL",
                            "subpool": "PASS",
                            "other": "PASS",
                            "self_check": "PENDING",
                            "prod_check": "PENDING",
                            "sc": None,
                            "pc": None,
                            "pool_corr": None,
                            "route7_corr": None,
                        },
                    }
                    for ch in b["child_datas"]
                ],
            })
        (live_rt / "test_ref_batch1_raw.json").write_text(json.dumps({"collected": raw_items}), encoding="utf-8")
        arc_ledger.replay(db, {"event": "reconcile", "batch": batch, "receipts": receipts})

        refs, ref_fields, tested_fps = propose_refinements(
            db,
            "test_ref",
            live_dir=live_rt,
            field_cache={
                "SMALL:ds0": [{"id": "f_0", "dataset": "ds0", "category": "model", "type": "MATRIX", "coverages": {r: 0.9 for r in ("ASI", "EUR", "GLB", "USA")}}]
            },
        )
        assert len(refs) == 1
        assert refs[0]["seed"] == "ds0:f_0"
        assert refs[0]["settings"]["decay"] == 14  # bumped from 10 due to high turnover 0.26
        assert "f_0" in ref_fields
        assert len(tested_fps) == 9  # 8 tested + 1 newly proposed
    finally:
        db.close()


def test_run_daemon_pause_route7_guard_low_quota_and_cached_batches(monkeypatch, tmp_path):
    _patch_runtime(monkeypatch, tmp_path)
    live_rt = tmp_path / "live_rt"
    live_rt.mkdir(parents=True, exist_ok=True)
    handoff = _sample_snapshot(1)["handoff"]

    priors_path = tmp_path / "priors.json"
    ranked_ds = [f"ds{i}" for i in range(10)]
    priors_path.write_text(json.dumps({
        "ranked_datasets": ranked_ds,
        "dataset_meta": {ds: {"recommended_all_neut": "STATISTICAL"} for ds in ranked_ds},
        "field_priors": {},
        "trap_field_patterns": [],
        "excluded_datasets": [],
    }), encoding="utf-8")

    # 1) Paused state
    write_control(paused=True, reason="test", runtime_dir=live_rt)
    c_pause = ArcBrainClient(session=ScriptedSession([]), credentials=("u", "p"))
    hb1 = run_daemon(
        "d_pause", handoff, c_pause, wds_priors_path=priors_path,
        route7_check_fn=lambda: (True, []), runtime_dir=live_rt, max_cycles=1, sleep_fn=lambda _: None,
    )
    assert hb1["status"] == "PAUSED"

    # 2) Route 7 active guard
    write_control(paused=False, runtime_dir=live_rt)
    hb2 = run_daemon(
        "d_r7", handoff, c_pause, wds_priors_path=priors_path,
        route7_check_fn=lambda: (False, ["worldquant-route1-eur.service"]),
        runtime_dir=live_rt, max_cycles=1, sleep_fn=lambda _: None,
    )
    assert hb2["status"] == "BLOCKED_ROUTE7_ACTIVE"
    assert hb2["active_route7_units"] == ["worldquant-route1-eur.service"]

    # 3) Low quota sleep (<32 remaining)
    c_lowq = ArcBrainClient(
        session=ScriptedSession([
            FakeResponse(201),
            FakeResponse(200, {"type": "DAILY", "records": {"records": [[_today_ny(), 4590]]}}),
        ]),
        credentials=("u", "p"),
    )
    hb3 = run_daemon(
        "d_lowq", handoff, c_lowq, wds_priors_path=priors_path, daily_cap=4800, daily_reserve=200,
        route7_check_fn=lambda: (True, []), runtime_dir=live_rt, max_cycles=1, sleep_fn=lambda _: None,
    )
    assert hb3["status"] == "QUOTA_SLEEP"

    # 4) Continuous 2 cycles using pre-seeded field_cache (0 /data-fields calls!)
    cache = {
        f"SMALL:ds{i}": [{
            "id": f"f_{i}", "dataset": f"ds{i}", "category": "model", "type": "MATRIX",
            "coverages": {"ASI": 0.9, "EUR": 0.9, "GLB": 0.9, "USA": 0.9}, "alpha_counts": {"USA": 10},
        }]
        for i in range(10)
    }
    (live_rt / "daemon_field_cache.json").write_text(json.dumps(cache), encoding="utf-8")

    sim_map: dict[str, dict[str, Any]] = {}
    alpha_map: dict[str, dict[str, Any]] = {}
    sim_counter = {"n": 0}
    polls: dict[str, int] = {}
    clock = {"t": 100.0}
    used_counter = {"used": 100}

    def d_handler(method: str, url: str, **kwargs: Any) -> FakeResponse:
        if method == "POST" and url.endswith("/authentication"):
            return FakeResponse(201)
        if method == "GET" and "/activities/simulations" in url:
            return FakeResponse(200, {"type": "DAILY", "records": {"records": [["2026-12-16", used_counter["used"]]]}})
        if method == "GET" and "/data-fields" in url:
            raise AssertionError("Should not query /data-fields when cache already has >= 24/10 datasets")
        if method == "POST" and url.endswith("/simulations"):
            sim_counter["n"] += 1
            sid = f"DSIM{sim_counter['n']:04d}"
            expr = kwargs["json"]["regular"]
            b = _make_alpha_bundle(sim_counter["n"], expr)
            posted_settings = {**kwargs["json"]["settings"], "startDate": "2014-01-01", "endDate": "2023-12-31"}
            b["parent_data"]["settings"] = posted_settings
            b["simulation_data"]["settings"] = posted_settings
            b["simulation_id"] = sid
            b["simulation_data"]["id"] = sid
            sim_map[sid] = b
            alpha_map[b["parent_data"]["id"]] = b["parent_data"]
            for cd in b["child_datas"]:
                alpha_map[cd["id"]] = cd
            used_counter["used"] += 4
            return FakeResponse(201, headers={"Location": f"https://api.worldquantbrain.com/simulations/{sid}"})
        if method == "GET" and "/simulations/" in url:
            sid = url.rstrip("/").split("/")[-1]
            polls[sid] = polls.get(sid, 0) + 1
            if polls[sid] == 1:
                return FakeResponse(200, {"progress": 0.5})
            return FakeResponse(200, sim_map[sid]["simulation_data"])
        if method == "GET" and "/alphas/" in url:
            return FakeResponse(200, alpha_map[url.rstrip("/").split("/")[-1]])
        raise AssertionError(f"Unexpected {method} {url}")

    c_cont = ArcBrainClient(session=ScriptedSession([d_handler] * 400), credentials=("u", "p"))
    hb4 = run_daemon(
        "d_cont", handoff, c_cont, wds_priors_path=priors_path,
        route7_check_fn=lambda: (True, []),
        max_concurrency=3, max_child_slots=6, poll_interval_sec=0.0,
        runtime_dir=live_rt, max_cycles=2,
        sleep_fn=lambda s: clock.__setitem__("t", clock["t"] + max(0.0, float(s))),
        clock_fn=lambda: clock["t"],
    )
    assert hb4["status"] == "RUNNING"
    assert hb4["completed_parents"] == 16
    assert hb4["base_2r"] == 16
    assert hb4["double2_hits"] == 16


def test_sealed_seed_skipped_and_breadth_first_multi_universe_overflow(monkeypatch, tmp_path):
    _patch_runtime(monkeypatch, tmp_path)
    live_rt = tmp_path / "live_rt"
    live_rt.mkdir(parents=True, exist_ok=True)
    handoff = _sample_snapshot(1)["handoff"]
    priors = {
        "ranked_datasets": [f"ds{i}" for i in range(10)],
        "dataset_meta": {f"ds{i}": {"recommended_all_neut": "STATISTICAL"} for i in range(10)},
        "field_priors": {},
        "trap_field_patterns": [],
        "excluded_datasets": [],
    }
    cache: dict[str, Any] = {}
    for i in range(10):
        cache[f"SMALL:ds{i}"] = [
            {
                "id": f"s_f{i}_0", "dataset": f"ds{i}", "category": "model", "type": "MATRIX",
                "coverages": {"ASI": 0.9, "EUR": 0.9, "GLB": 0.9, "USA": 0.9},
            },
            {
                "id": f"s_f{i}_1", "dataset": f"ds{i}", "category": "model", "type": "MATRIX",
                "coverages": {"ASI": 0.9, "EUR": 0.9, "GLB": 0.9, "USA": 0.9},
            },
        ]
        cache[f"MEDIUM:ds{i}"] = [
            {
                "id": f"m_f{i}_0", "dataset": f"ds{i}", "category": "model", "type": "MATRIX",
                "coverages": {"ASI": 0.9, "EUR": 0.9, "GLB": 0.9, "USA": 0.9},
            },
        ]
    (live_rt / "daemon_field_cache.json").write_text(json.dumps(cache), encoding="utf-8")

    # Seed ds0:s_f0_0 is sealed (6 rounds), and every other SMALL seed has already hit max_explore_rounds=1
    db = arc_ledger.open_ledger("test_overflow")
    try:
        arc_ledger.initialize(db)
        db.execute(
            "INSERT INTO batches(id,state,size,day,started,progress,reserved,actual) VALUES(1,'COMPLETED_FULL',8,'2026-12-16','t','t',8,8)"
        )
        pos = 0
        for r in range(6):
            cand = {
                "seed": "ds0:s_f0_0", "cluster": "ds0",
                "expression": f"rank(ts_zscore(s_f0_0, {60 + r}))",
                "settings": {**DEFAULT_SETTINGS, "universe": "SMALL"},
                "regions": ["ASI", "EUR", "GLB", "USA"], "fingerprint": f"fp_sealed_{r}",
            }
            db.execute(
                "INSERT INTO parents(batch,position,seed,fingerprint,candidate,simulation,parent,verdict,receipt) VALUES(1,?,?,?,?,?,?,?,?)",
                (pos, "ds0:s_f0_0", f"fp_sealed_{r}", json.dumps(cand), f"SIMS{r}", f"PS{r}", "ARC_SCREENING", json.dumps({"children": []})),
            )
            pos += 1
        # Mark ds0:s_f0_1..ds2:s_f2_1 exhausted for SMALL (1 round >= max_explore_rounds=1) except 4 datasets -> insufficient (<6 clusters in SMALL!)
        for i in range(1, 7):
            for j in range(2):
                seed = f"ds{i}:s_f{i}_{j}"
                cand = {
                    "seed": seed, "cluster": f"ds{i}",
                    "expression": f"rank(s_f{i}_{j})",
                    "settings": {**DEFAULT_SETTINGS, "universe": "SMALL"},
                    "regions": ["ASI", "EUR", "GLB", "USA"], "fingerprint": f"fp_{i}_{j}",
                }
                db.execute(
                    "INSERT INTO parents(batch,position,seed,fingerprint,candidate,simulation,parent,verdict,receipt) VALUES(1,?,?,?,?,?,?,?,?)",
                    (pos, seed, f"fp_{i}_{j}", json.dumps(cand), f"SIM_{i}_{j}", f"P_{i}_{j}", "ARC_SCREENING", json.dumps({"children": []})),
                )
                pos += 1
        db.commit()

        # Case A: SMALL alone with remaining datasets ds0(s_f0_1), ds7..ds9 (<6 clusters) -> overflows cleanly to MEDIUM!
        client = ArcBrainClient(
            session=ScriptedSession([
                FakeResponse(201),
                FakeResponse(200, {"type": "DAILY", "records": {"records": [["2026-12-16", 0]]}}),
            ]),
            credentials=("u", "p"),
        )
        snap_path = refresh_daemon_snapshot(
            client,
            db,
            "test_overflow",
            handoff,
            wds_priors=priors,
            live_dir=live_rt,
            universes=("SMALL", "MEDIUM"),
            fields_per_dataset=2,
            max_explore_rounds=1,
            sleep_fn=lambda _: None,
        )
        snap = json.loads(snap_path.read_text(encoding="utf-8"))
        assert snap["active_universe"] == "MEDIUM"
        seeds = [c["seed"] for c in snap["candidates"]]
        assert "ds0:s_f0_0" not in seeds
        assert all(s.startswith("MEDIUM:ds") for s in seeds)

        # Case B: Compute runway across SMALL + MEDIUM with seed_rounds from DB
        seed_rounds = {
            r[0]: r[1]
            for r in db.execute("SELECT seed, count(*) FROM parents WHERE parent IS NOT NULL GROUP BY seed").fetchall()
        }
        stats = compute_runway_stats(
            cache,
            seed_rounds,
            ("SMALL", "MEDIUM"),
            fields_per_dataset=2,
            max_explore_rounds=1,
            parents_per_day=10.0,
        )
        # SMALL left: ds0_1 + ds7(2) + ds8(2) + ds9(2) = 7; MEDIUM all 10 = 10 -> total 17
        assert stats["by_universe"]["SMALL"]["eligible_exploration_parents"] == 7
        assert stats["by_universe"]["MEDIUM"]["eligible_exploration_parents"] == 10
        assert stats["eligible_exploration_parents"] == 17
        assert stats["estimated_runway_days"] == 1.7
    finally:
        db.close()


def test_breadth_first_f_idx_ordering(monkeypatch, tmp_path):
    _patch_runtime(monkeypatch, tmp_path)
    live_rt = tmp_path / "live_rt"
    live_rt.mkdir(parents=True, exist_ok=True)
    handoff = _sample_snapshot(1)["handoff"]
    priors = {
        "ranked_datasets": ["ds0", "ds1", "ds2", "ds3", "ds4", "ds5"],
        "dataset_meta": {f"ds{i}": {"recommended_all_neut": "STATISTICAL"} for i in range(6)},
        "field_priors": {},
        "trap_field_patterns": [],
        "excluded_datasets": [],
    }
    cache = {
        f"SMALL:ds{i}": [
            {
                "id": f"f{i}_0", "dataset": f"ds{i}", "category": "model", "type": "MATRIX",
                "coverages": {"ASI": 0.9, "EUR": 0.9, "GLB": 0.9, "USA": 0.9},
            },
            {
                "id": f"f{i}_1", "dataset": f"ds{i}", "category": "model", "type": "MATRIX",
                "coverages": {"ASI": 0.9, "EUR": 0.9, "GLB": 0.9, "USA": 0.9},
            },
        ]
        for i in range(6)
    }
    (live_rt / "daemon_field_cache.json").write_text(json.dumps(cache), encoding="utf-8")
    db = arc_ledger.open_ledger("test_bf")
    try:
        arc_ledger.initialize(db)
        client = ArcBrainClient(
            session=ScriptedSession([
                FakeResponse(201),
                FakeResponse(200, {"type": "DAILY", "records": {"records": [["2026-12-16", 0]]}}),
            ]),
            credentials=("u", "p"),
        )
        snap_path = refresh_daemon_snapshot(
            client,
            db,
            "test_bf",
            handoff,
            wds_priors=priors,
            live_dir=live_rt,
            universes=("SMALL",),
            fields_per_dataset=2,
            max_explore_rounds=2,
            sleep_fn=lambda _: None,
        )
        snap = json.loads(snap_path.read_text(encoding="utf-8"))
        # First 6 candidates must all be f*_0 across ds0..ds5 before any f*_1!
        first_six = [c["seed"] for c in snap["candidates"][:6]]
        assert first_six == [f"ds{i}:f{i}_0" for i in range(6)]
    finally:
        db.close()


def test_prewarm_field_cache_checkpoint_resume(tmp_path):
    priors = {
        "ranked_datasets": ["ds0", "ds1"],
        "dataset_meta": {},
        "field_priors": {},
        "trap_field_patterns": [],
        "excluded_datasets": [],
    }
    calls = {"df": 0}

    def handler(method: str, url: str, **kwargs: Any) -> FakeResponse:
        if method == "POST" and url.endswith("/authentication"):
            return FakeResponse(201)
        if method == "GET" and "/data-fields" in url:
            calls["df"] += 1
            ds = (kwargs.get("params") or {}).get("dataset.id")
            search = (kwargs.get("params") or {}).get("search")
            if search:
                return FakeResponse(200, {"results": []})
            return FakeResponse(200, {"results": [
                {"id": f"{ds}_sig", "type": "MATRIX", "coverage": 0.9, "alphaCount": 50, "category": {"id": "model"}, "dataset": {"id": ds}},
            ]})
        raise AssertionError(f"Unexpected {method} {url}")

    cache_path = tmp_path / "pw_cache.json"
    meta_path = tmp_path / "pw_meta.json"
    c1 = ArcBrainClient(session=ScriptedSession([handler] * 40), credentials=("u", "p"))
    res1 = prewarm_field_cache(
        c1, priors, universes=("SMALL",), fields_per_dataset=12,
        cache_path=cache_path, meta_path=meta_path, sleep_fn=lambda _: None,
    )
    assert res1["newly_scanned"] == 2
    assert res1["cached_datasets_nonempty"] == 2
    assert res1["cached_verified_fields"] == 2
    assert calls["df"] > 0

    calls_before = calls["df"]
    c2 = ArcBrainClient(session=ScriptedSession([handler] * 5), credentials=("u", "p"))
    res2 = prewarm_field_cache(
        c2, priors, universes=("SMALL",), fields_per_dataset=12,
        cache_path=cache_path, meta_path=meta_path, sleep_fn=lambda _: None,
    )
    assert res2["newly_scanned"] == 0
    assert calls["df"] == calls_before


def test_proven_anchors_extract_verify_and_tier0_injection(monkeypatch, tmp_path):
    import sqlite3

    _patch_runtime(monkeypatch, tmp_path)
    live_rt = tmp_path / "live_rt"
    live_rt.mkdir(parents=True, exist_ok=True)
    db_file = tmp_path / "ro_route7.db"
    conn = sqlite3.connect(db_file)
    try:
        conn.execute(
            """
            CREATE TABLE sim_tasks (
                alpha_id TEXT, region TEXT, universe TEXT, delay INTEGER,
                dataset_id TEXT, sharpe REAL, fitness REAL, turnover REAL,
                settings_json TEXT, checks_json TEXT, expression TEXT
            )
            """
        )
        ok_checks = json.dumps([{"name": "LOW_SHARPE", "result": "PASS"}, {"name": "LOW_2Y_SHARPE", "result": "PASS"}])
        bad_checks = json.dumps([{"name": "LOW_SHARPE", "result": "FAIL"}])
        rows = [
            # 1) Valid 2-field USA LARGE anchor (uses returns + sig_a)
            (
                "A_USA_2F", "USA", "TOP3000", 1, "model31", 1.95, 1.26, 0.12,
                json.dumps({"neutralization": "STATISTICAL", "decay": 3, "truncation": 0.08}),
                ok_checks,
                "vector_neut(group_rank(ts_decay_linear(ts_backfill(sig_a, 21), 10), subindustry), rank(ts_mean(returns, 22)))",
            ),
            # 2) Valid 1-field GLB SMALL anchor with COUNTRY -> mapped to STATISTICAL
            (
                "A_GLB_1F", "GLB", "TOPDIV3000", 1, "dl_risk", 2.90, 1.30, 0.45,
                json.dumps({"neutralization": "COUNTRY", "decay": 0, "truncation": 0.08}),
                ok_checks,
                "group_rank(ts_backfill(sig_glb, 21), country)",
            ),
            # 3) Noise field filtered out
            (
                "A_NOISE", "EUR", "TOP1200", 1, "news59", 2.80, 1.20, 0.25,
                json.dumps({"neutralization": "FAST", "decay": 0}),
                ok_checks,
                "group_rank(ts_backfill(mws59_event_time_value, 21), industry)",
            ),
            # 4) Single-region only field -> rejected by verify_and_build_proven_anchors
            (
                "A_1REG", "ASI", "MINVOL1M", 1, "imb", 3.10, 1.50, 0.30,
                json.dumps({"neutralization": "SUBINDUSTRY", "decay": 0}),
                ok_checks,
                "group_rank(ts_backfill(only_asi_sig, 21), subindustry)",
            ),
            # 5) Failed checks -> filtered out in extract
            (
                "A_FAIL", "EUR", "TOP800", 1, "dsx", 2.50, 1.40, 0.20,
                json.dumps({"neutralization": "INDUSTRY", "decay": 0}),
                bad_checks,
                "group_rank(ts_backfill(sig_glb, 21), country)",
            ),
        ]
        conn.executemany("INSERT INTO sim_tasks VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)
        conn.commit()
    finally:
        conn.close()

    raw = extract_raw_anchors_from_db(db_file, max_per_region=10, max_fields=3)
    raw_ids = {r["source_alpha_id"] for r in raw}
    assert {"A_USA_2F", "A_GLB_1F", "A_1REG"} <= raw_ids
    assert "A_NOISE" not in raw_ids
    assert "A_FAIL" not in raw_ids
    glb_raw = next(r for r in raw if r["source_alpha_id"] == "A_GLB_1F")
    assert glb_raw["settings"]["neutralization"] == "STATISTICAL"

    def handler(method: str, url: str, **kwargs: Any) -> FakeResponse:
        if method == "POST" and url.endswith("/authentication"):
            return FakeResponse(201)
        if method == "GET" and "/data-fields" in url:
            params = kwargs.get("params") or {}
            search = params.get("search")
            reg = params.get("region")
            if search == "sig_a":
                return FakeResponse(200, {"results": [
                    {"id": "sig_a", "type": "MATRIX", "coverage": 0.9, "category": {"id": "model"}, "dataset": {"id": "model31"}}
                ]} if reg in ("USA", "EUR", "GLB") else {"results": []})
            if search == "returns":
                return FakeResponse(200, {"results": [
                    {"id": "returns", "type": "MATRIX", "coverage": 1.0, "category": {"id": "pv"}, "dataset": {"id": "pv1"}}
                ]})
            if search == "sig_glb":
                return FakeResponse(200, {"results": [
                    {"id": "sig_glb", "type": "MATRIX", "coverage": 0.88, "category": {"id": "model"}, "dataset": {"id": "dl_risk"}}
                ]} if reg in ("GLB", "ASI", "EUR") else {"results": []})
            if search == "only_asi_sig":
                return FakeResponse(200, {"results": [
                    {"id": "only_asi_sig", "type": "MATRIX", "coverage": 0.9, "category": {"id": "pv"}, "dataset": {"id": "imb"}}
                ]} if reg == "ASI" else {"results": []})
            return FakeResponse(200, {"results": []})
        if method == "GET" and "/activities/simulations" in url:
            return FakeResponse(200, {"type": "DAILY", "records": {"records": [["2026-12-16", 0]]}})
        raise AssertionError(f"Unexpected {method} {url}")

    anc_path = live_rt / "proven_anchors.json"
    c1 = ArcBrainClient(session=ScriptedSession([handler] * 40), credentials=("u", "p"))
    summary = verify_and_build_proven_anchors(c1, db_file, output_path=anc_path, max_per_region=10, sleep_fn=lambda _: None)
    assert summary["total_verified"] == 2
    anc_data = json.loads(anc_path.read_text(encoding="utf-8"))
    assert {a["source_alpha_id"] for a in anc_data["anchors"]} == {"A_GLB_1F", "A_USA_2F"}

    # Prepare WDS cache with 8 extra datasets + refresh_daemon_snapshot -> Tier-0 anchors must appear first!
    priors = {
        "ranked_datasets": [f"wds{i}" for i in range(8)],
        "dataset_meta": {f"wds{i}": {"recommended_all_neut": "STATISTICAL"} for i in range(8)},
        "field_priors": {},
        "trap_field_patterns": [],
        "excluded_datasets": [],
    }
    cache = {
        f"SMALL:wds{i}": [{
            "id": f"wf_{i}", "dataset": f"wds{i}", "category": "model", "type": "MATRIX",
            "coverages": {"ASI": 0.9, "EUR": 0.9, "GLB": 0.9, "USA": 0.9},
        }]
        for i in range(8)
    }
    (live_rt / "daemon_field_cache.json").write_text(json.dumps(cache), encoding="utf-8")

    db = arc_ledger.open_ledger("test_anc_inject")
    try:
        arc_ledger.initialize(db)
        handoff = _sample_snapshot(1)["handoff"]
        snap_path = refresh_daemon_snapshot(
            c1, db, "test_anc_inject", handoff,
            wds_priors=priors, live_dir=live_rt,
            universes=("SMALL",), proven_anchors_path=anc_path, max_anchors_per_batch=3,
            sleep_fn=lambda _: None,
        )
        snap = json.loads(snap_path.read_text(encoding="utf-8"))
        seeds = [c["seed"] for c in snap["candidates"]]
        assert seeds[0].startswith("ANCHOR:") and seeds[1].startswith("ANCHOR:")
        assert set(snap["fields"]["sig_a"]["regions"]) == {"EUR", "GLB", "USA"}
        assert "returns" in snap["fields"]

        # Simulate A_USA_2F (2-field anchor) running and scoring Sh=1.4 -> multi-field refinement triggers!
        anc_2f = next(a for a in anc_data["anchors"] if a["source_alpha_id"] == "A_USA_2F")
        db.execute(
            "INSERT INTO batches(id,state,size,day,started,progress,reserved,actual) VALUES(1,'COMPLETED_FULL',8,'2026-12-16','t','t',3,3)"
        )
        cand_row = {
            "seed": anc_2f["seed"], "cluster": anc_2f["cluster"],
            "expression": anc_2f["expression"], "settings": anc_2f["settings"],
            "regions": anc_2f["regions"], "fingerprint": anc_2f["fingerprint"],
        }
        receipt_2f = {"children": [{"evidence": {"id": "C1", "region": "USA", "sharpe": 1.45, "fitness": 0.9}}]}
        db.execute(
            "INSERT INTO parents(batch,position,seed,fingerprint,candidate,simulation,parent,verdict,receipt) VALUES(1,0,?,?,?,?,?,?,?)",
            (anc_2f["seed"], anc_2f["fingerprint"], json.dumps(cand_row), "SIM2F", "P2F", "ARC_SCREENING", json.dumps(receipt_2f)),
        )
        db.commit()

        refs, ref_fields, _ = propose_refinements(
            db, "test_anc_inject", live_dir=live_rt, field_cache=cache,
            anchor_fields_by_univ_fid={
                ("LARGE", "sig_a"): anc_2f["fields"]["sig_a"],
                ("LARGE", "returns"): anc_2f["fields"]["returns"],
            },
        )
        assert len(refs) == 1
        assert refs[0]["seed"] == anc_2f["seed"]
        assert refs[0]["expression"] == anc_2f["expression"]
        assert refs[0]["settings"]["neutralization"] != "STATISTICAL"
        assert "sig_a" in ref_fields and "returns" in ref_fields
    finally:
        db.close()


def test_proven_anchors_audit_json_and_min_per_region_fallback(tmp_path):
    import sqlite3

    db_file = tmp_path / "ro_empty.db"
    conn = sqlite3.connect(db_file)
    try:
        conn.execute(
            """
            CREATE TABLE sim_tasks (
                alpha_id TEXT, region TEXT, universe TEXT, delay INTEGER,
                dataset_id TEXT, sharpe REAL, fitness REAL, turnover REAL,
                settings_json TEXT, checks_json TEXT, expression TEXT
            )
            """
        )
        ok_checks = json.dumps([{"name": "LOW_SHARPE", "result": "PASS"}, {"name": "LOW_2Y_SHARPE", "result": "PASS"}])
        # USA relaxed candidate (Sh=1.35, Fit=0.70) below 1.58/1.0 -> picked up only in Pass 2 fallback!
        conn.execute(
            "INSERT INTO sim_tasks VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                "U_LOW", "USA", "TOP3000", 1, "ai_equity_alpha", 1.35, 0.70, 0.15,
                json.dumps({"neutralization": "STATISTICAL", "decay": 5}),
                ok_checks,
                "group_rank(ts_backfill(usa_multi_sig, 21), subindustry)",
            ),
        )
        conn.commit()
    finally:
        conn.close()

    audit_path = tmp_path / "audit.json"
    audit_path.write_text(json.dumps({
        "G_MULTI": {
            "id": "G_MULTI",
            "region": "GLB",
            "universe": "TOPDIV3000",
            "delay": 1,
            "decay": 0,
            "neutralization": "COUNTRY",
            "truncation": 0.08,
            "sharpe": 2.25,
            "fitness": 1.49,
            "fails": 0,
            "checks": [{"name": "LOW_SHARPE", "result": "PASS"}],
            "code": "rank(ts_decay_linear(ts_backfill(glb_multi_sig, 21), 10))",
        },
        "G_GAUSS": {
            "id": "G_GAUSS",
            "region": "GLB",
            "universe": "MINVOL1M",
            "delay": 1,
            "sharpe": 4.3,
            "fitness": 1.8,
            "fails": 0,
            "checks": [{"name": "LOW_SHARPE", "result": "PASS"}],
            "code": "quantile(ts_zscore(glb_multi_sig, 120), driver=gaussian, sigma=1.0)",
        },
    }), encoding="utf-8")

    calls = {"df": 0}

    def handler(method: str, url: str, **kwargs: Any) -> FakeResponse:
        if method == "POST" and url.endswith("/authentication"):
            return FakeResponse(201)
        if method == "GET" and "/data-fields" in url:
            calls["df"] += 1
            params = kwargs.get("params") or {}
            search = params.get("search")
            reg = params.get("region")
            if search == "glb_multi_sig":
                return FakeResponse(200, {"results": [
                    {"id": "glb_multi_sig", "type": "MATRIX", "coverage": 0.99, "category": {"id": "model"}, "dataset": {"id": "global_seasonal_model"}}
                ]} if reg in ("ASI", "EUR", "GLB", "USA") else {"results": []})
            if search == "usa_multi_sig":
                return FakeResponse(200, {"results": [
                    {"id": "usa_multi_sig", "type": "MATRIX", "coverage": 0.90, "category": {"id": "model"}, "dataset": {"id": "ai_equity_alpha"}}
                ]} if reg in ("ASI", "EUR", "USA") else {"results": []})
            return FakeResponse(200, {"results": []})
        raise AssertionError(f"Unexpected {method} {url}")

    out_path = tmp_path / "proven_anchors.json"
    c = ArcBrainClient(session=ScriptedSession([handler] * 40), credentials=("u", "p"))
    summary = verify_and_build_proven_anchors(
        c, db_file, output_path=out_path, audit_json_path=audit_path, min_per_region=2, sleep_fn=lambda _: None
    )
    assert summary["counts_by_region"]["GLB"] == 1
    assert summary["counts_by_region"]["USA"] == 1
    data = json.loads(out_path.read_text(encoding="utf-8"))
    assert {a["source_alpha_id"] for a in data["anchors"]} == {"G_MULTI", "U_LOW"}

    # Second run reuses seeded lookup cache from output_path -> 0 /data-fields calls!
    before_calls = calls["df"]
    c2 = ArcBrainClient(session=ScriptedSession([handler] * 5), credentials=("u", "p"))
    verify_and_build_proven_anchors(
        c2, db_file, output_path=out_path, audit_json_path=audit_path, min_per_region=2, sleep_fn=lambda _: None
    )
    assert calls["df"] == before_calls


def test_proven_anchors_keeps_low_cov_region_paginates_and_rejects_429_poison(tmp_path):
    import sqlite3

    db_file = tmp_path / "ro_lowcov.db"
    conn = sqlite3.connect(db_file)
    try:
        conn.execute(
            """
            CREATE TABLE sim_tasks (
                alpha_id TEXT, region TEXT, universe TEXT, delay INTEGER,
                dataset_id TEXT, sharpe REAL, fitness REAL, turnover REAL,
                settings_json TEXT, checks_json TEXT, expression TEXT
            )
            """
        )
        ok_checks = json.dumps([{"name": "LOW_SHARPE", "result": "PASS"}])
        # Anchor 1: USA has cov=0.4624 (<0.50) and appears on page 2 (offset=50) -> MUST include USA!
        conn.execute(
            "INSERT INTO sim_tasks VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                "A_LOWCOV", "GLB", "MINVOL1M", 1, "other335", 3.01, 1.48, 0.15,
                json.dumps({"neutralization": "STATISTICAL", "decay": 5}),
                ok_checks,
                "rank(ts_backfill(oth335_sig, 12))",
            ),
        )
        # Anchor 2: USA exhausts 429 -> MUST skip candidate without writing partial 3-region anchor!
        conn.execute(
            "INSERT INTO sim_tasks VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                "A_429", "GLB", "MINVOL1M", 1, "model30", 2.50, 1.40, 0.15,
                json.dumps({"neutralization": "STATISTICAL", "decay": 5}),
                ok_checks,
                "rank(ts_backfill(m30_429_sig, 12))",
            ),
        )
        conn.commit()
    finally:
        conn.close()

    # Pre-write a v1 stale cache -> _seed_lookup_cache MUST ignore it!
    out_path = tmp_path / "proven_anchors.json"
    out_path.write_text(json.dumps({
        "anchors": [{
            "settings": {"universe": "LARGE"},
            "fields": {"oth335_sig": {"dataset": "other335", "category": "other", "regions": ["ASI", "EUR", "GLB"], "type": "MATRIX"}},
        }]
    }), encoding="utf-8")
    assert _seed_lookup_cache(out_path) == {}

    def handler(method: str, url: str, **kwargs: Any) -> FakeResponse:
        if method == "POST" and url.endswith("/authentication"):
            return FakeResponse(201)
        params = kwargs.get("params") or {}
        search = params.get("search")
        reg = params.get("region")
        offset = int(params.get("offset") or 0)
        if search == "oth335_sig":
            if reg == "USA":
                if offset == 0:
                    filler = [{"id": f"filler_{i}", "type": "MATRIX", "coverage": 0.9} for i in range(50)]
                    return FakeResponse(200, {"count": 55, "results": filler})
                return FakeResponse(200, {"count": 55, "results": [
                    {"id": "oth335_sig", "type": "MATRIX", "coverage": 0.4624, "category": {"id": "other"}, "dataset": {"id": "other335"}}
                ]})
            return FakeResponse(200, {"count": 1, "results": [
                {"id": "oth335_sig", "type": "MATRIX", "coverage": 0.74, "category": {"id": "other"}, "dataset": {"id": "other335"}}
            ]})
        if search == "m30_429_sig":
            if reg == "USA":
                return FakeResponse(429, headers={"Retry-After": "0.01"})
            return FakeResponse(200, {"count": 1, "results": [
                {"id": "m30_429_sig", "type": "MATRIX", "coverage": 0.85, "category": {"id": "model"}, "dataset": {"id": "model30"}}
            ]})
        return FakeResponse(200, {"count": 0, "results": []})

    client = ArcBrainClient(session=ScriptedSession([handler] * 100), credentials=("u", "p"))
    summary = verify_and_build_proven_anchors(client, db_file, output_path=out_path, sleep_fn=lambda _: None)
    assert summary["total_verified"] == 1
    data = json.loads(out_path.read_text(encoding="utf-8"))
    assert data["lookup_schema_version"] == LOOKUP_SCHEMA_VERSION
    assert data["anchors"][0]["source_alpha_id"] == "A_LOWCOV"
    assert data["anchors"][0]["regions"] == ["ASI", "EUR", "GLB", "USA"]
    assert data["anchors"][0]["fields"]["oth335_sig"]["coverages"]["USA"] == 0.4624


def test_client_post_401_reauthenticates_once_without_retrying_network_error():
    import requests

    # 1) POST 401 -> 1 reauth + 1 retry -> 201
    sess = ScriptedSession([
        FakeResponse(201),  # initial auth
        FakeResponse(401),  # POST rejected with 401
        FakeResponse(201),  # reauth
        FakeResponse(201, headers={"Location": "https://api.worldquantbrain.com/simulations/S1"}),
    ])
    c = ArcBrainClient(session=sess, credentials=("u", "p"))
    resp = c.post("/simulations", json={"type": "REGION_AGNOSTIC"})
    assert resp.status_code == 201
    assert c.auth_epoch == 2

    # 2) POST RequestException -> 0 blind retries (raises immediately)
    def raise_conn(method: str, url: str, **kwargs: Any) -> FakeResponse:
        raise requests.ConnectionError("dropped")

    sess2 = ScriptedSession([FakeResponse(201), raise_conn])
    c2 = ArcBrainClient(session=sess2, credentials=("u", "p"), reconnect_delay_sec=0.0)
    with pytest.raises(requests.ConnectionError):
        c2.post("/simulations", json={"type": "REGION_AGNOSTIC"})
    assert len(sess2.calls) == 2  # 1 auth + 1 POST only


def test_normalize_receipts_handles_whitespace_included_filter_and_nan_child(monkeypatch, tmp_path):
    _patch_runtime(monkeypatch, tmp_path)
    snap = _sample_snapshot(1)
    row = snap["candidates"][0]
    row["fingerprint"] = "fp-norm-0"
    row["regions"] = ["ASI", "EUR", "GLB", "USA"]
    bundle = _make_alpha_bundle(0, row["expression"])
    bundle["expected_fingerprint"] = "fp-norm-0"
    # BRAIN reformats whitespace in regular.code and omits optional default settings
    bundle["parent_data"]["regular"]["code"] = row["expression"].replace(", ", ",\n  ")
    bundle["parent_data"]["settings"].pop("visualization", None)
    bundle["parent_data"]["settings"].pop("maxPosition", None)
    # Mark parent REGULAR_SUBMISSION=PASS while ONLY EUR and USA pass base+self_check!
    bundle["parent_data"]["is"]["checks"] = [{"name": "REGULAR_SUBMISSION", "result": "PASS"}]
    for ch in bundle["child_datas"]:
        reg = ch["settings"]["region"]
        if reg in ("EUR", "USA"):
            for chk in ch["is"]["checks"]:
                if chk["name"] == "SELF_CORRELATION":
                    chk["result"] = "PASS"
                    chk["value"] = 0.35
        elif reg == "GLB":
            # Degenerate NaN/None child
            ch["is"]["sharpe"] = None
            ch["is"]["fitness"] = float("nan")
            ch["is"]["margin"] = True  # bool must be rejected to None

    receipts = normalize_batch_receipts([row], [bundle])
    assert len(receipts) == 1
    p = receipts[0]["parent"]
    assert p["expression"] == row["expression"]
    assert p["final"] == "PASS"
    assert sorted(p["included"]) == ["C000EUR", "C000USA"]
    glb_child = [c for c in receipts[0]["children"] if c["evidence"]["region"] == "GLB"][0]
    assert glb_child["evidence"]["sharpe"] == 0.0
    assert glb_child["evidence"]["fitness"] == 0.0
    assert glb_child["evidence"]["other"] == "FAIL"
    assert glb_child["evidence"]["margin"] is None


def test_concurrent_poll_tolerates_transient_502_ignores_running_children_and_writes_inflight(monkeypatch, tmp_path):
    _patch_runtime(monkeypatch, tmp_path)
    snap = _sample_snapshot(8)
    snap_path = tmp_path / "snap_502.json"
    snap_path.write_text(json.dumps(snap), encoding="utf-8")
    bundles = [_make_alpha_bundle(i, snap["candidates"][i]["expression"]) for i in range(8)]
    by_sim = {b["simulation_id"]: b for b in bundles}
    by_alpha: dict[str, dict[str, Any]] = {}
    for b in bundles:
        by_alpha[b["parent_data"]["id"]] = b["parent_data"]
        for cd in b["child_datas"]:
            by_alpha[cd["id"]] = cd

    polls: dict[str, int] = {}
    post_idx = {"n": 0}
    alpha_502_done = {"done": False}
    clock = {"t": 100.0}

    def handler(method: str, url: str, **kwargs: Any) -> FakeResponse:
        if method == "POST" and url.endswith("/authentication"):
            return FakeResponse(201)
        if method == "GET" and "/activities/simulations" in url:
            return FakeResponse(200, {"type": "DAILY", "records": {"records": [["2026-12-17", 0]]}})
        if method == "POST" and url.endswith("/simulations"):
            i = post_idx["n"]
            post_idx["n"] += 1
            return FakeResponse(201, headers={"Location": f"https://api.worldquantbrain.com/simulations/{bundles[i]['simulation_id']}"})
        if method == "GET" and "/simulations/" in url:
            sid = url.rstrip("/").split("/")[-1]
            polls[sid] = polls.get(sid, 0) + 1
            if sid == "SIM0000" and polls[sid] == 1:
                return FakeResponse(502, text="bad gateway")
            if sid == "SIM0000" and polls[sid] == 2:
                # Non-terminal with children key must NOT prematurely end single-object polling!
                return FakeResponse(200, {"status": "RUNNING", "progress": 0.6, "children": ["C_PREMATURE"]})
            return FakeResponse(200, by_sim[sid]["simulation_data"])
        if method == "GET" and "/alphas/" in url:
            if not alpha_502_done["done"]:
                alpha_502_done["done"] = True
                return FakeResponse(503, text="temp unavailable")
            return FakeResponse(200, by_alpha[url.rstrip("/").split("/")[-1]])
        raise AssertionError(f"Unexpected {method} {url}")

    client = ArcBrainClient(session=ScriptedSession([handler] * 250), credentials=("u", "p"))
    live_rt = tmp_path / "live_rt"
    summary = run_pilot(
        "test_502",
        snap_path,
        client,
        batches=1,
        dispatch_mode="concurrent",
        max_concurrency=3,
        max_child_slots=8,
        poll_interval_sec=0.0,
        runtime_dir=live_rt,
        sleep_fn=lambda s: clock.__setitem__("t", clock["t"] + max(0.0, float(s))),
        clock_fn=lambda: clock["t"],
    )
    assert summary["ledger"]["state"] == "READY"
    assert summary["ledger"]["last"]["actual"] == 32
    assert polls["SIM0000"] == 3
    inf_path = live_rt / "test_502_batch1_inflight.json"
    assert inf_path.is_file()
    inf = json.loads(inf_path.read_text(encoding="utf-8"))
    assert len(inf["accepted_locations"]) == 8


def test_reconcile_batch_readonly_and_prior_experiment_dedup(monkeypatch, tmp_path):
    _patch_runtime(monkeypatch, tmp_path)
    live_rt = tmp_path / "live_rt"
    live_rt.mkdir(parents=True, exist_ok=True)
    snap = _sample_snapshot(8)
    db = arc_ledger.open_ledger("exp_old")
    try:
        arc_ledger.initialize(db)
        st = arc_ledger.replay(db, {"event": "prepare", "snapshot": snap})
        bid = int(st["last"]["id"])
        arc_ledger.replay(db, {"event": "accepted", "batch": bid, "location": "https://api.worldquantbrain.com/simulations/S0"})
        arc_ledger.replay(db, {"event": "uncertain", "batch": bid})
        old_fps = {r[0] for r in db.execute("SELECT fingerprint FROM parents").fetchall()}
    finally:
        db.close()

    # Readonly reconcile with missing raw -> cleanly seals as RESULTS_UNOBSERVED (reconciled=1)
    res = reconcile_batch("exp_old", runtime_dir=live_rt)
    assert res["state_after"] == "RESULTS_UNOBSERVED"
    assert res["last_batch"]["reconciled"] == 1

    # Fresh experiment with prior_experiments=("exp_old",) excludes all 8 old fingerprints!
    priors = {
        "ranked_datasets": [f"ds{i}" for i in range(10)],
        "dataset_meta": {f"ds{i}": {"recommended_all_neut": "STATISTICAL"} for i in range(10)},
        "field_priors": {},
        "trap_field_patterns": [],
        "excluded_datasets": [],
    }
    cache = {
        f"SMALL:ds{i}": [{
            "id": f"f_{i}", "dataset": f"ds{i}", "category": "model", "type": "MATRIX",
            "coverages": {"ASI": 0.9, "EUR": 0.9, "GLB": 0.9, "USA": 0.9},
        }]
        for i in range(10)
    }
    (live_rt / "daemon_field_cache.json").write_text(json.dumps(cache), encoding="utf-8")
    c = ArcBrainClient(
        session=ScriptedSession([
            FakeResponse(201),
            FakeResponse(200, {"type": "DAILY", "records": {"records": [["2026-12-17", 0]]}}),
        ]),
        credentials=("u", "p"),
    )
    db2 = arc_ledger.open_ledger("exp_new")
    try:
        arc_ledger.initialize(db2)
        snap_p = refresh_daemon_snapshot(
            c, db2, "exp_new", snap["handoff"], wds_priors=priors, live_dir=live_rt,
            prior_experiments=("exp_old",), sleep_fn=lambda _: None,
        )
        new_snap = json.loads(snap_p.read_text(encoding="utf-8"))
        assert set(new_snap["excluded"]) == old_fps
    finally:
        db2.close()


def test_reconcile_fetch_refreshes_existing_incomplete_raw(monkeypatch, tmp_path):
    _patch_runtime(monkeypatch, tmp_path)
    live_rt = tmp_path / "live_rt"
    live_rt.mkdir()
    db = arc_ledger.open_ledger("exp_refresh")
    try:
        arc_ledger.initialize(db)
        batch = arc_ledger.replay(db, {"event": "prepare", "snapshot": _sample_snapshot()})["last"]["id"]
        arc_ledger.replay(db, {"event": "accepted", "batch": batch, "location": "https://api.worldquantbrain.com/simulations/S0"})
        arc_ledger.replay(db, {"event": "uncertain", "batch": batch})
        rows = db.execute("SELECT fingerprint,candidate FROM parents WHERE batch=? ORDER BY position", (batch,)).fetchall()
    finally:
        db.close()

    locations = {}
    stale_items = []
    handlers = [FakeResponse(201)]
    for idx, (fp, candidate) in enumerate(rows):
        bundle = _make_alpha_bundle(idx, json.loads(candidate)["expression"])
        locations[str(idx)] = {
            "fingerprint": fp,
            "location": f"https://api.worldquantbrain.com/simulations/{bundle['simulation_id']}",
        }
        handlers.extend([
            FakeResponse(200, bundle["parent_data"]),
            *(FakeResponse(200, child) for child in bundle["child_datas"]),
        ])
        stale_items.append({**bundle, "expected_fingerprint": fp})
    stale = json.loads(json.dumps(stale_items))
    stale[0]["parent_data"]["children"].pop(2)
    stale[0]["child_datas"].pop(2)
    raw_path = live_rt / f"exp_refresh_batch{batch}_raw.json"
    original_raw = json.dumps({"collected": stale})
    raw_path.write_text(original_raw, encoding="utf-8")
    (live_rt / f"exp_refresh_batch{batch}_inflight.json").write_text(
        json.dumps({"accepted_locations": locations}), encoding="utf-8"
    )

    session = ScriptedSession(handlers)
    client = ArcBrainClient(session=session, credentials=("u", "p"))
    result = reconcile_batch("exp_refresh", client=client, runtime_dir=live_rt)
    assert result["state_after"] == "READY"
    assert result["last_batch"]["state"] == "COMPLETED_FULL"
    assert result["last_batch"]["reconciled"] == 1
    assert result["last_batch"]["actual"] == 32
    assert raw_path.read_text(encoding="utf-8") == original_raw
    assert not session.handlers
    assert all(method == "GET" or url.endswith("/authentication") for method, url, _ in session.calls)
    call_count = len(session.calls)
    with pytest.raises(ValueError, match="not eligible"):
        reconcile_batch("exp_refresh", client=client, runtime_dir=live_rt)
    assert len(session.calls) == call_count


def test_propose_refinements_strict_universe_no_cross_universe_fallback(monkeypatch, tmp_path):
    _patch_runtime(monkeypatch, tmp_path)
    live_rt = tmp_path / "live_rt"
    live_rt.mkdir(parents=True, exist_ok=True)
    snap = _sample_snapshot(8)
    for c in snap["candidates"]:
        c["settings"]["universe"] = "LARGE"

    db = arc_ledger.open_ledger("test_strict_u")
    try:
        arc_ledger.initialize(db)
        batch = arc_ledger.replay(db, {"event": "prepare", "snapshot": snap})["last"]["id"]
        rows = db.execute("SELECT fingerprint, candidate FROM parents WHERE batch=? ORDER BY position", (batch,)).fetchall()
        receipts = []
        for idx, (fp, raw_cand) in enumerate(rows):
            cand = json.loads(raw_cand)
            b = _make_alpha_bundle(idx, cand["expression"])
            # Adjust universes to LARGE pool
            large_map = {"ASI": "MINVOL1M", "EUR": "TOP2500", "GLB": "MINVOL1M", "USA": "TOP3000"}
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
                        "universe": large_map[ch["settings"]["region"]],
                        "maxTrade": ch["settings"]["maxTrade"],
                        "maxPosition": ch["settings"]["maxPosition"],
                        "evidence": {
                            "id": ch["id"],
                            "region": ch["settings"]["region"],
                            "sharpe": 1.35 if idx == 0 else 0.1,
                            "fitness": 0.9 if idx == 0 else 0.1,
                            "ladder": "FAIL",
                            "subpool": "PASS",
                            "other": "PASS",
                            "self_check": "PENDING",
                            "prod_check": "PENDING",
                            "sc": None,
                            "pc": None,
                            "pool_corr": None,
                            "route7_corr": None,
                        },
                    }
                    for ch in b["child_datas"]
                ],
            })
        arc_ledger.replay(db, {"event": "reconcile", "batch": batch, "receipts": receipts})

        # Cache ONLY has SMALL:ds0 (not LARGE:ds0), and priors ONLY has wds_regions -> strict_universe MUST NOT cross-fallback!
        refs, _, _ = propose_refinements(
            db,
            "test_strict_u",
            live_dir=live_rt,
            field_cache={
                "SMALL:ds0": [{"id": "f_0", "dataset": "ds0", "category": "model", "type": "MATRIX", "coverages": {"ASI": 0.9, "EUR": 0.9}}]
            },
            field_priors={"f_0": {"dataset": "ds0", "wds_regions": ["ASI", "EUR"]}},
        )
        assert refs == []
    finally:
        db.close()


def test_find_exact_field_missing_count_hint_400_fallback_and_offset_cap():
    # 1) dataset_hint returns 400 -> falls back to no-hint relevance search; missing `count` still checks page 2 (offset=50)!
    seen_offsets: list[int] = []

    def handler(method: str, url: str, **kwargs: Any) -> FakeResponse:
        if method == "POST" and url.endswith("/authentication"):
            return FakeResponse(201)
        params = kwargs.get("params") or {}
        assert "order" not in params  # MUST use relevance sort, not -alphaCount
        if params.get("dataset.id") == "bad_hint":
            return FakeResponse(400, text="unknown dataset")
        off = int(params.get("offset") or 0)
        seen_offsets.append(off)
        if off == 0:
            return FakeResponse(200, {"results": [{"id": f"other_{i}"} for i in range(50)]})
        return FakeResponse(200, {"results": [{"id": "target_sig", "type": "MATRIX", "coverage": 0.42}]})

    c = ArcBrainClient(session=ScriptedSession([handler] * 10), credentials=("u", "p"))
    hit = find_exact_field_in_region(c, "target_sig", "USA", "TOP3000", dataset_hint="bad_hint", sleep_fn=lambda _: None)
    assert hit is not None and hit["id"] == "target_sig"
    assert seen_offsets == [0, 50]

    # 2) Fuzzy-only absent field returns None without ever requesting offset >= 100 (which causes BRAIN HTTP 400)
    absent_offsets: list[int] = []

    def absent_handler(method: str, url: str, **kwargs: Any) -> FakeResponse:
        if method == "POST" and url.endswith("/authentication"):
            return FakeResponse(201)
        off = int((kwargs.get("params") or {}).get("offset") or 0)
        absent_offsets.append(off)
        assert off < 100
        return FakeResponse(200, {"count": 4500, "results": [{"id": f"other_{i}"} for i in range(50)]})

    c2 = ArcBrainClient(session=ScriptedSession([absent_handler] * 10), credentials=("u", "p"))
    assert find_exact_field_in_region(c2, "absent_sig", "ASI", "TOP500", sleep_fn=lambda _: None) is None
    assert absent_offsets == [0, 50]


def test_normalize_receipts_rejects_non_terminal_running_item():
    snap = _sample_snapshot(1)
    row = snap["candidates"][0]
    row["fingerprint"] = "fp-running-0"
    item = {
        "expected_fingerprint": "fp-running-0",
        "simulation_id": "SIM_RUN",
        "simulation_data": {"id": "SIM_RUN", "status": "RUNNING", "progress": 0.5},
        "parent_data": None,
        "child_datas": [],
    }
    with pytest.raises(ValueError, match="non-terminal"):
        normalize_batch_receipts([row], [item])


def test_run_daemon_auto_handback_route7_when_exhausted(monkeypatch, tmp_path):
    _patch_runtime(monkeypatch, tmp_path)
    live_rt = tmp_path / "live_rt"
    live_rt.mkdir(parents=True, exist_ok=True)
    handoff = _sample_snapshot(1)["handoff"]

    priors_path = tmp_path / "priors.json"
    priors_path.write_text(json.dumps({
        "ranked_datasets": ["ds0", "ds1"],
        "dataset_meta": {"ds0": {"recommended_all_neut": "STATISTICAL"}, "ds1": {"recommended_all_neut": "STATISTICAL"}},
        "field_priors": {},
        "trap_field_patterns": [],
        "excluded_datasets": [],
    }), encoding="utf-8")
    # Only 2 datasets cached (< 6 needed for minimum ARC batch) -> genuinely exhausted!
    (live_rt / "daemon_field_cache.json").write_text(json.dumps({
        "LARGE:ds0": [{"id": "f0", "dataset": "ds0", "category": "model", "type": "MATRIX", "coverages": {"EUR": 0.9, "GLB": 0.9, "USA": 0.9}}],
        "LARGE:ds1": [{"id": "f1", "dataset": "ds1", "category": "model", "type": "MATRIX", "coverages": {"EUR": 0.9, "GLB": 0.9, "USA": 0.9}}],
    }), encoding="utf-8")

    handback_calls: list[bool] = []

    def fake_handback():
        handback_calls.append(True)
        return True, ["worldquant-route1-eur.service", "worldquant-q4-ready-review.timer"]

    c = ArcBrainClient(
        session=ScriptedSession([
            FakeResponse(201),
            FakeResponse(200, {"type": "DAILY", "records": {"records": [[_today_ny(), 10]]}}),
            FakeResponse(200, {"type": "DAILY", "records": {"records": [[_today_ny(), 10]]}}),
        ]),
        credentials=("u", "p"),
    )
    hb = run_daemon(
        "d_exhausted",
        handoff,
        c,
        wds_priors_path=priors_path,
        universes=("LARGE",),
        route7_check_fn=lambda: (True, []),
        auto_handback_route7=True,
        route7_handback_fn=fake_handback,
        runtime_dir=live_rt,
        max_cycles=3,
        sleep_fn=lambda _: None,
    )
    from arc_route8_live.daemon import read_control
    assert handback_calls == [True]
    assert hb["status"] == "HANDBACK_TO_ROUTE7"
    assert hb["handback_ok"] is True
    assert read_control(live_rt)["paused"] is True
    assert read_control(live_rt)["reason"] == "exhausted_handback_to_route7"


def test_expanded_templates_pairs_and_vector_aggregators_pass_validator():
    from arc_route8_live.snapshot_builder import PAIR_TEMPLATES, VECTOR_AGGREGATORS, wrap_field_inner
    from wq_research_v2.expr_validator import ExprValidator

    v = ExprValidator()
    assert len(DEFAULT_TEMPLATES) >= 28
    assert len(PAIR_TEMPLATES) >= 8
    assert len(VECTOR_AGGREGATORS) == 4
    distinct_ops: set[str] = set()
    banned_noisy = {"ts_kurtosis", "ts_arg_max", "ts_arg_min", "ts_max_diff", "ts_covariance", "group_scale", "ts_scale", "group_sum", "vec_range", "vec_sum"}
    for idx, tpl in enumerate(DEFAULT_TEMPLATES):
        expr = tpl.format(x=wrap_field_inner("sig_vec", "VECTOR", idx))
        rep = v.validate(expr, DEFAULT_SETTINGS)
        assert rep.valid, f"Single template {idx} failed: {rep.errors}"
        assert not (set(rep.operators_used) & banned_noisy), f"Noisy op in {idx}: {rep.operators_used}"
        distinct_ops |= set(rep.operators_used)
    for idx, ptpl in enumerate(PAIR_TEMPLATES):
        expr = ptpl.format(
            a=wrap_field_inner("sig_a", "MATRIX", idx),
            b=wrap_field_inner("sig_b", "VECTOR", idx + 1),
        )
        rep = v.validate(expr, DEFAULT_SETTINGS)
        assert rep.valid, f"Pair template {idx} failed: {rep.errors}"
        assert not (set(rep.operators_used) & banned_noisy), f"Noisy op in pair {idx}: {rep.operators_used}"
        distinct_ops |= set(rep.operators_used)
    assert len(distinct_ops) >= 35


def test_pairwise_exploration_and_800_per_day_runway(monkeypatch, tmp_path):
    _patch_runtime(monkeypatch, tmp_path)
    live_rt = tmp_path / "live_rt"
    live_rt.mkdir(parents=True, exist_ok=True)
    handoff = _sample_snapshot(1)["handoff"]

    cache = {
        f"LARGE:ds{i}": [
            {"id": f"f{i}_0", "dataset": f"ds{i}", "category": "fundamental", "type": "MATRIX", "coverages": {"ASI": 0.9, "EUR": 0.9, "GLB": 0.9, "USA": 0.9}},
            {"id": f"f{i}_1", "dataset": f"ds{i}", "category": "fundamental", "type": "VECTOR", "coverages": {"EUR": 0.9, "GLB": 0.9, "USA": 0.9}},
            {"id": f"f{i}_2", "dataset": f"ds{i}", "category": "fundamental", "type": "MATRIX", "coverages": {"EUR": 0.9, "GLB": 0.9}},
        ]
        for i in range(8)
    }
    stats = compute_runway_stats(
        cache,
        {},
        ("LARGE",),
        fields_per_dataset=10,
        max_explore_rounds=5,
        max_pairs_per_dataset=3,
        max_pair_rounds=2,
        parents_per_day=800.0,
    )
    assert stats["eligible_single_parents"] == 8 * 3 * 5
    assert stats["eligible_pair_parents"] == 8 * 3 * 2
    assert stats["eligible_exploration_parents"] == 8 * 3 * 5 + 8 * 3 * 2
    assert stats["parents_per_day_target"] == 800.0

    (live_rt / "daemon_field_cache.json").write_text(json.dumps(cache), encoding="utf-8")
    priors = {
        "ranked_datasets": [f"ds{i}" for i in range(8)],
        "dataset_meta": {f"ds{i}": {"recommended_all_neut": "STATISTICAL"} for i in range(8)},
        "field_priors": {},
        "trap_field_patterns": [],
        "excluded_datasets": [],
    }
    c = ArcBrainClient(
        session=ScriptedSession([
            FakeResponse(201),
            FakeResponse(200, {"type": "DAILY", "records": {"records": [[_today_ny(), 0]]}}),
        ]),
        credentials=("u", "p"),
    )
    from contextlib import closing
    from arc_route8.ledger import initialize, open_ledger
    with closing(open_ledger("d_pair_test")) as db:
        initialize(db)
        snap_path = refresh_daemon_snapshot(
            c, db, "d_pair_test", handoff,
            wds_priors=priors, live_dir=live_rt,
            universes=("LARGE",), fields_per_dataset=10,
            max_explore_rounds=5, max_pairs_per_dataset=3, max_pair_rounds=2,
            sleep_fn=lambda _: None,
        )
    snap = json.loads(snap_path.read_text(encoding="utf-8"))
    pair_cands = [cand for cand in snap["candidates"] if ":PAIR:" in cand["seed"]]
    assert len(pair_cands) >= 8
    assert all(cand["type"] == "REGION_AGNOSTIC" for cand in pair_cands)
