"""Unit tests for read-only bidirectional scripts/ops/route7_route8_synergy.py."""
from __future__ import annotations

import ast
from contextlib import closing
import importlib.util
import json
from pathlib import Path
import sqlite3
import sys

REPO_ROOT = Path(__file__).resolve().parents[2]
SYN_PATH = REPO_ROOT / "scripts" / "ops" / "route7_route8_synergy.py"
SPEC = importlib.util.spec_from_file_location("route7_route8_synergy", SYN_PATH)
assert SPEC and SPEC.loader
syn = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = syn
SPEC.loader.exec_module(syn)


def _create_r7_db(path: Path) -> Path:
    with closing(sqlite3.connect(path)) as conn:
        conn.execute(
            """
            CREATE TABLE sim_tasks (
                alpha_id TEXT, region TEXT, universe TEXT, delay INTEGER,
                dataset_id TEXT, sharpe REAL, fitness REAL, turnover REAL, margin REAL,
                settings_json TEXT, checks_json TEXT, expression TEXT
            )
            """
        )
        ok_checks = json.dumps([{"name": "LOW_SHARPE", "result": "PASS"}, {"name": "LOW_2Y_SHARPE", "result": "PASS"}])
        rows = [
            # 1) Valid unlit macro seed, high margin (14 bp), cached multi-region -> exported to anchors!
            ("R7_MAC_OK", "USA", "TOP3000", 1, "macro1", 2.1, 1.4, 0.12, 0.0014,
             json.dumps({"neutralization": "STATISTICAL", "decay": 5, "truncation": 0.08}),
             ok_checks, "group_rank(ts_backfill(mac_sig, 21), subindustry)"),
            # 2) Valid unlit news seed, high margin, NOT cached -> pending_verify_candidates!
            ("R7_NWS_PEND", "EUR", "TOP2500", 1, "news9", 1.9, 1.2, 0.10, 0.0015,
             json.dumps({"neutralization": "STATISTICAL", "decay": 5}),
             ok_checks, "group_rank(ts_backfill(nws_uncached, 21), subindustry)"),
            # 3) model seed -> excluded!
            ("R7_MDL_NO", "USA", "TOP3000", 1, "model31", 2.8, 1.6, 0.10, 0.0020,
             json.dumps({"neutralization": "STATISTICAL", "decay": 5}),
             ok_checks, "group_rank(ts_backfill(mdl_sig, 21), subindustry)"),
            # 4) fundamental seed, ALL regions lit -> excluded!
            ("R7_FND_LIT", "EUR", "TOP2500", 1, "fundamental94", 2.3, 1.5, 0.11, 0.0018,
             json.dumps({"neutralization": "STATISTICAL", "decay": 5}),
             ok_checks, "group_rank(ts_backfill(fnd_sig, 21), subindustry)"),
            # 5) low margin (4 bp < 10 bp) -> skipped!
            ("R7_LOW_M", "USA", "TOP3000", 1, "macro1", 2.0, 1.2, 0.25, 0.0004,
             json.dumps({"neutralization": "STATISTICAL", "decay": 5}),
             ok_checks, "rank(ts_backfill(mac_sig, 60))"),
        ]
        conn.executemany("INSERT INTO sim_tasks VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", rows)
        conn.commit()
    return path


def _child(cid: str, reg: str, univ: str, *, sh: float, fit: float, margin: float | None, ok: bool = True, max_trade: str = "ON") -> dict:
    return {
        "parent": "PX",
        "type": "RA_CHILD",
        "universe": univ,
        "maxTrade": max_trade,
        "maxPosition": "OFF",
        "evidence": {
            "id": cid,
            "region": reg,
            "sharpe": sh,
            "fitness": fit,
            "ladder": "PASS" if ok else "FAIL",
            "subpool": "PASS" if ok else "FAIL",
            "other": "PASS",
            "self_check": "PENDING",
            "prod_check": "PENDING",
            "sc": None,
            "pc": None,
            "pool_corr": None,
            "route7_corr": None,
            "margin": margin,
        },
    }


def _create_r8_ledger(path: Path) -> Path:
    with closing(sqlite3.connect(path)) as conn:
        conn.execute(
            "CREATE TABLE parents (batch INTEGER, position INTEGER, seed TEXT, fingerprint TEXT, candidate TEXT, simulation TEXT, parent TEXT, verdict TEXT, receipt TEXT)"
        )
        base_settings = {"region": "ALL", "universe": "LARGE", "delay": 1, "decay": 12, "neutralization": "STATISTICAL", "truncation": 0.10, "maxTrade": "OFF", "maxPosition": "OFF", "simulationMode": "FULL", "visualization": False}
        rows = [
            # 1) Strictly 1 region PASS (USA), unlit macro, D2 & Margin 15bp -> DOUBLE2_READY_RA!
            (1, 0, "LARGE:macro1:mac_sig", "fp1", json.dumps({"cluster": "macro1", "expression": "rank(ts_backfill(mac_sig, 21))", "settings": base_settings}),
             "S1", "P1", "ARC_SCREENING", json.dumps({"children": [
                 _child("C1_USA", "USA", "TOP3000", sh=2.2, fit=2.1, margin=0.0015, ok=True),
                 _child("C1_EUR", "EUR", "TOP2500", sh=0.9, fit=0.5, margin=0.0003, ok=False),
             ]})),
            # 2) Strictly 1 region PASS (EUR), unlit news, Margin 6bp -> MARGIN_OPT_CANDIDATE!
            (1, 1, "LARGE:news1:nws_sig", "fp2", json.dumps({"cluster": "news1", "expression": "rank(ts_backfill(nws_sig, 21))", "settings": base_settings}),
             "S2", "P2", "ARC_SCREENING", json.dumps({"children": [
                 _child("C2_EUR", "EUR", "TOP2500", sh=1.75, fit=1.15, margin=0.0006, ok=True),
                 _child("C2_USA", "USA", "TOP3000", sh=0.5, fit=0.2, margin=0.0001, ok=False),
             ]})),
            # 3) 2 regions PASS -> ARC hit, NOT single-region -> excluded!
            (1, 2, "LARGE:macro2:mac2_sig", "fp3", json.dumps({"cluster": "macro2", "expression": "rank(ts_backfill(mac2_sig, 21))", "settings": base_settings}),
             "S3", "P3", "ARC_FINAL_PENDING", json.dumps({"children": [
                 _child("C3_USA", "USA", "TOP3000", sh=1.9, fit=1.3, margin=0.0015, ok=True),
                 _child("C3_EUR", "EUR", "TOP2500", sh=1.8, fit=1.2, margin=0.0014, ok=True),
             ]})),
            # 4) 1 region PASS, but category=model -> excluded!
            (1, 3, "LARGE:model31:mdl_sig", "fp4", json.dumps({"cluster": "model31", "expression": "rank(ts_backfill(mdl_sig, 21))", "settings": base_settings}),
             "S4", "P4", "ARC_SCREENING", json.dumps({"children": [
                 _child("C4_USA", "USA", "TOP3000", sh=2.4, fit=2.2, margin=0.0020, ok=True),
                 _child("C4_EUR", "EUR", "TOP2500", sh=0.4, fit=0.2, margin=0.0001, ok=False),
             ]})),
            # 5) 1 region PASS (EUR), fundamental lit in EUR -> excluded!
            (1, 4, "LARGE:fundamental94:fnd_sig", "fp5", json.dumps({"cluster": "fundamental94", "expression": "rank(ts_backfill(fnd_sig, 21))", "settings": base_settings}),
             "S5", "P5", "ARC_SCREENING", json.dumps({"children": [
                 _child("C5_EUR", "EUR", "TOP2500", sh=2.0, fit=1.4, margin=0.0018, ok=True),
                 _child("C5_USA", "USA", "TOP3000", sh=0.3, fit=0.1, margin=0.0001, ok=False),
             ]})),
            # 6) ASI child with maxTrade=OFF -> does NOT count as ASI pass -> excluded!
            (1, 5, "LARGE:macro1:mac_asi", "fp6", json.dumps({"cluster": "macro1", "expression": "rank(ts_backfill(mac_sig, 60))", "settings": base_settings}),
             "S6", "P6", "ARC_SCREENING", json.dumps({"children": [
                 _child("C6_ASI", "ASI", "MINVOL1M", sh=2.1, fit=1.5, margin=0.0015, ok=True, max_trade="OFF"),
                 _child("C6_USA", "USA", "TOP3000", sh=0.4, fit=0.2, margin=0.0001, ok=False),
             ]})),
        ]
        conn.executemany("INSERT INTO parents VALUES (?,?,?,?,?,?,?,?,?)", rows)
        conn.commit()
    return path


def test_synergy_both_directions_and_guardrails(tmp_path: Path):
    r7_db = _create_r7_db(tmp_path / "wq_v2_ledger.db")
    r8_led = _create_r8_ledger(tmp_path / "arc_daemon_v4.sqlite3")
    cache_path = tmp_path / "daemon_field_cache.json"
    cache_path.write_text(json.dumps({
        "LARGE:macro1": [{"id": "mac_sig", "dataset": "macro1", "category": "macro", "type": "MATRIX", "coverages": {"ASI": 0.9, "EUR": 0.9, "GLB": 0.9, "USA": 0.9}}],
        "LARGE:news1": [{"id": "nws_sig", "dataset": "news1", "category": "news", "type": "MATRIX", "coverages": {"EUR": 0.9, "USA": 0.9}}],
        "LARGE:model31": [{"id": "mdl_sig", "dataset": "model31", "category": "model", "type": "MATRIX", "coverages": {"EUR": 0.9, "USA": 0.9}}],
        "LARGE:fundamental94": [{"id": "fnd_sig", "dataset": "fundamental94", "category": "fundamental", "type": "MATRIX", "coverages": {"EUR": 0.9, "USA": 0.9}}],
    }), encoding="utf-8")
    lit_path = tmp_path / "lit_pyramids.json"
    lit_path.write_text(json.dumps({"by_region": {"EUR": ["fundamental"], "USA": ["fundamental"], "ASI": ["fundamental"], "GLB": ["fundamental"]}}), encoding="utf-8")

    out_dir = tmp_path / "synergy_out"
    rc = syn.main([
        "both",
        "--route7-db", str(r7_db),
        "--route8-ledger", str(r8_led),
        "--field-cache", str(cache_path),
        "--lit-pyramids", str(lit_path),
        "--output-dir", str(out_dir),
    ])
    assert rc == 0

    fwd = json.loads((out_dir / "r7_to_r8_proven_anchors.json").read_text(encoding="utf-8"))
    assert [a["source_alpha_id"] for a in fwd["anchors"]] == ["R7_MAC_OK"]
    assert [p["source_alpha_id"] for p in fwd["pending_verify_candidates"]] == ["R7_NWS_PEND"]
    assert fwd["skipped_stats"]["model_or_excluded"] >= 1
    assert fwd["skipped_stats"]["lit_pyramid"] >= 1
    assert fwd["skipped_stats"]["low_margin"] >= 1

    rev = json.loads((out_dir / "r8_to_r7_single_region_ra.json").read_text(encoding="utf-8"))
    assert [r["child_alpha_id"] for r in rev["ready_ra_candidates"]] == ["C1_USA"]
    assert rev["ready_ra_candidates"][0]["tier"] == "DOUBLE2_READY_RA"
    assert [r["child_alpha_id"] for r in rev["margin_opt_candidates"]] == ["C2_EUR"]
    assert rev["skipped_stats"]["model_or_excluded"] == 1
    assert rev["skipped_stats"]["lit_pyramid"] == 1
    md = (out_dir / "synergy_summary.md").read_text(encoding="utf-8")
    assert "C1_USA" in md and "C2_EUR" in md and "DOUBLE2_READY_RA" in md

    # Static guardrail check on synergy script
    src = SYN_PATH.read_text(encoding="utf-8")
    assert "verify=False" not in src and "127.0.0.1:7897" not in src
    for node in ast.walk(ast.parse(src, filename=str(SYN_PATH))):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            assert not any(x in node.value.lower() for x in ("/submit", "/check", "password/config.yaml"))
        if isinstance(node, ast.Call):
            name = getattr(node.func, "id", getattr(node.func, "attr", ""))
            assert name not in {"patch", "submit_alpha", "_post_planned_alpha_once"}
