"""Offline tests for portable LocalSCEngine (zero false-0.0, self-exclusion, N×N matrix) & PCPoller (200 empty body)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from wq_research_v2.ledger_store import LedgerStore
from wq_research_v2.pc_poller import PCPoller, classify_readonly_check_payload, parse_pc_histogram_records
from wq_research_v2.sc_local import LocalSCEngine


def _make_pnl(seed: int, n: int = 300) -> tuple[list[str], list[float]]:
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2022-01-03", periods=n, freq="B").strftime("%Y-%m-%d").tolist()
    pnls = np.cumsum(rng.normal(0.001, 0.01, size=n)).tolist()
    return dates, pnls


def test_local_sc_never_returns_false_zero_and_excludes_self(tmp_path: Path) -> None:
    eng = LocalSCEngine(tmp_path / "sc_cache.db")
    dates, p1 = _make_pnl(1)
    _, p2 = _make_pnl(2)
    s1 = pd.Series(p1, index=dates)

    # Empty cache -> CACHE_STALE, max_corr=None (NEVER 0.0!)
    r_stale = eng.evaluate_sc("CAND1", "GBR", s1)
    assert r_stale.sc_state == "CACHE_STALE" and r_stale.max_corr is None

    # Populate USA OS alpha, query DEU -> NO_PEERS_IN_REGION, max_corr=None
    eng.upsert_os_alpha(
        alpha_id="OS_USA_1", region="USA", universe="TOP3000", delay=1,
        is_ppa=False, sharpe=2.1, date_submitted="2026-09-01", dates=dates, pnls=p1,
    )
    r_deu = eng.evaluate_sc("CAND1", "DEU", s1)
    assert r_deu.sc_state == "NO_PEERS_IN_REGION" and r_deu.max_corr is None

    # Self-exclusion: querying OS_USA_1 against USA with only itself -> NO_PEERS_IN_REGION
    r_self = eng.evaluate_sc("OS_USA_1", "USA", s1)
    assert r_self.sc_state == "NO_PEERS_IN_REGION"

    # Add identical series under OS_USA_2 -> SC_READY_HIGH (~1.0)
    eng.upsert_os_alpha(
        alpha_id="OS_USA_2", region="USA", universe="TOP3000", delay=1,
        is_ppa=True, sharpe=1.9, date_submitted="2026-09-02", dates=dates, pnls=p2,
    )
    r_high = eng.evaluate_sc("CAND_DUP", "USA", s1, pool_mode="REGULAR_ALL")
    assert r_high.sc_state == "SC_READY_HIGH" and r_high.max_corr is not None and r_high.max_corr > 0.99

    # Non-overlapping dates -> PENDING_NO_OVERLAP, max_corr=None
    s_old = pd.Series(p1, index=pd.date_range("2010-01-01", periods=len(p1), freq="B").strftime("%Y-%m-%d"))
    r_no_ov = eng.evaluate_sc("CAND_OLD", "USA", s_old, pool_mode="REGULAR_ALL")
    assert r_no_ov.sc_state == "PENDING_NO_OVERLAP" and r_no_ov.max_corr is None

    # Pairwise N×N matrix & greedy orthogonal subset
    s2 = pd.Series(p2, index=dates)
    s1_near = pd.Series([v * 1.01 for v in p1], index=dates)
    mat = eng.compute_pairwise_matrix({"A": s1, "A_DUP": s1_near, "B": s2})
    kept, pruned = eng.select_orthogonal_subset(["A", "A_DUP", "B"], mat, max_pairwise_corr=0.68)
    assert kept == ["A", "B"]
    assert len(pruned) == 1 and pruned[0]["alpha_id"] == "A_DUP"
    eng.close()


def test_local_sc_uses_each_pool_and_refreshes_changed_pnl(tmp_path: Path) -> None:
    path = tmp_path / "sc_cache.db"
    eng = LocalSCEngine(path)
    writer = LocalSCEngine(path)
    dates, pnls = _make_pnl(3)
    target = pd.Series(pnls, index=dates)
    for alpha_id, is_ppa in (("Z_FIRST", False), ("A_PPA", True)):
        writer.upsert_os_alpha(alpha_id=alpha_id, region="EUR", universe="TOP1200", delay=1,
                               is_ppa=is_ppa, sharpe=1.8, date_submitted=None, dates=dates, pnls=pnls)

    all_os = eng.evaluate_sc("CAND", "EUR", target, raw_precision=True)
    regular = eng.evaluate_sc("CAND", "EUR", target, pool_mode="REGULAR_NO_PPA", raw_precision=True)
    ppa = eng.evaluate_sc("CAND", "EUR", target, pool_mode="PPAC_ONLY", raw_precision=True)
    assert (all_os.max_peer_id, all_os.peer_count) == ("Z_FIRST", 2)
    assert (regular.max_peer_id, regular.peer_count) == ("Z_FIRST", 1)
    assert (ppa.max_peer_id, ppa.peer_count) == ("A_PPA", 1)
    assert all_os.max_corr == regular.max_corr == ppa.max_corr

    writer.save_pnl("A_PPA", dates, [-value for value in pnls], kind="OS")
    updated = eng.evaluate_sc("CAND", "EUR", target, pool_mode="PPAC_ONLY", raw_precision=True)
    assert updated.max_corr == pytest.approx(-1.0) and updated.sc_state == "SC_READY_PASS"

    writer._conn.execute("DELETE FROM pnl_series WHERE alpha_id='A_PPA'")
    writer._conn.commit()
    missing = eng.evaluate_sc("CAND", "EUR", target, pool_mode="PPAC_ONLY")
    assert (missing.sc_state, missing.max_corr, missing.peer_count) == ("PENDING_NO_OVERLAP", None, 1)
    writer.close()
    eng.close()


@pytest.mark.parametrize(("threshold", "pool_mode"), [(0.70, "REGULAR_ALL"), (0.50, "PPAC_ONLY")])
def test_local_sc_preserves_exact_correlation_and_overlap(tmp_path: Path, threshold: float, pool_mode: str) -> None:
    eng = LocalSCEngine(tmp_path / "sc_cache.db")
    dates, _ = _make_pnl(3, 65)
    x = np.tile([1.0, -1.0, 1.0, -1.0], 16)
    z = np.tile([1.0, 1.0, -1.0, -1.0], 16)
    target = pd.Series(np.r_[0.0, np.cumsum(x)], index=dates)

    for alpha_id, rho in (("A_BELOW", threshold - 1e-12), ("Z_ABOVE", threshold + 1e-12)):
        peer = rho * x + np.sqrt(1 - rho * rho) * z
        peer_pnl = np.r_[0.0, np.cumsum(peer)]
        eng.upsert_os_alpha(alpha_id=alpha_id, region="EUR", universe="TOP1200", delay=1,
                            is_ppa=pool_mode == "PPAC_ONLY", sharpe=1.8, date_submitted=None,
                            dates=dates, pnls=peer_pnl.tolist())

    r = eng.evaluate_sc("CAND", "EUR", target, pool_mode=pool_mode, raw_precision=True)
    expected = target.diff().dropna().corr(eng.get_cached_pnl("Z_ABOVE").diff().dropna())
    assert r.max_corr == expected and r.max_peer_id == "Z_ABOVE" and r.sc_state == "SC_READY_HIGH"

    short = eng.evaluate_sc("CAND", "EUR", target.iloc[:60], pool_mode=pool_mode)
    overlap = eng.evaluate_sc("CAND", "EUR", target.iloc[:61], pool_mode=pool_mode)
    flat = eng.evaluate_sc("CAND", "EUR", pd.Series(range(len(dates)), index=dates), pool_mode=pool_mode)
    assert short.sc_state == flat.sc_state == "PENDING_NO_OVERLAP"
    assert overlap.overlap_days == 60 and overlap.max_corr is not None
    eng.close()


def test_local_sc_preserves_existing_unordered_and_duplicate_date_behavior(tmp_path: Path) -> None:
    eng = LocalSCEngine(tmp_path / "sc_cache.db")
    dates, pnls = _make_pnl(5, 65)
    eng.upsert_os_alpha(alpha_id="OS", region="EUR", universe="TOP1200", delay=1, is_ppa=False,
                        sharpe=1.8, date_submitted=None, dates=dates[:60][::-1], pnls=pnls[:60][::-1])
    target = pd.Series(pnls, index=dates)
    assert eng.evaluate_sc("CAND", "EUR", target).sc_state == "PENDING_NO_OVERLAP"

    eng.save_pnl("OS", dates[:61][::-1], pnls[:61][::-1], kind="OS")
    result = eng.evaluate_sc("CAND", "EUR", target)
    assert result.overlap_days == 60 and result.max_corr == pytest.approx(1.0)

    duplicate = [*dates[:8], dates[7], *dates[8:-1]]
    eng.save_pnl("OS", duplicate, pnls, kind="OS")
    with pytest.raises(ValueError, match="duplicate"):
        eng.evaluate_sc("CAND", "EUR", target)
    eng.close()


class _PCMockClient:
    def __init__(self, prod_code: int, prod_body: str, check_code: int = 200, check_body: str = "") -> None:
        self.prod_code = prod_code
        self.prod_body = prod_body
        self.check_code = check_code
        self.check_body = check_body

    def get(self, endpoint: str, **kwargs):
        class _R:
            def __init__(self, c, t):
                self.status_code = c
                self.text = t
        if endpoint.endswith("/correlations/prod"):
            return _R(self.prod_code, self.prod_body)
        return _R(self.check_code, self.check_body)


def test_pc_poller_handles_200_empty_body_and_rescue_band(tmp_path: Path) -> None:
    ledger = LedgerStore(tmp_path / "ledger.db")

    # 200 empty body -> PENDING_PC_COMPUTING (never 0!)
    p1 = PCPoller(_PCMockClient(200, ""), ledger).poll_once("AID1", "GBR")
    assert p1.status == "PENDING_PC_COMPUTING" and p1.pc_max is None

    # Empty checks -> PENDING (never PASS!)
    st, _, _ = classify_readonly_check_payload(200, json.dumps({"is": {"checks": []}}))
    assert st == "PENDING"

    # PC=0.62 + checks PASS -> PC_READY_PASS
    chk_ok = json.dumps({"is": {"checks": [{"name": "LOW_SHARPE", "result": "PASS", "value": 2.1}]}})
    p2 = PCPoller(_PCMockClient(200, json.dumps({"max": 0.62, "min": -0.1}), 200, chk_ok), ledger).poll_once("AID2", "GBR")
    assert p2.status == "PC_READY_PASS" and p2.check_status == "PASS"

    # PC=0.72 with sparse [0.7, 0.8] bucket (only 2 alphas) -> PC_RESCUE_NEAR_SPARSE + RESCUE_CANDIDATE_SIGNED_POWER
    sparse_payload = {
        "max": 0.72,
        "min": -0.15,
        "schema": {"properties": [{"name": "min"}, {"name": "max"}, {"name": "alphas"}]},
        "records": [[-0.2, -0.1, 15], [0.6, 0.7, 18], [0.7, 0.8, 2], [0.8, 0.9, 0], [0.9, 1.0, 0]],
    }
    p3 = PCPoller(_PCMockClient(200, json.dumps(sparse_payload), 200, chk_ok), ledger).poll_once("AID3", "GBR")
    assert p3.status == "PC_READY_HIGH"
    assert p3.rescue_hint == "RESCUE_CANDIDATE_SIGNED_POWER"
    assert p3.pc_table_decision == "PC_RESCUE_NEAR_SPARSE"
    assert p3.alphas_ge_070 == 2 and p3.alphas_in_070_080 == 2 and p3.alphas_ge_080 == 0

    # PC=0.76 with moderate [0.7, 0.8] bucket (8 alphas <= 10, 1 in >=0.8 <= 2) -> PC_RESCUE_NEAR_SPARSE (relaxed!)
    moderate_payload = {
        "max": 0.76,
        "min": -0.15,
        "records": [[0.6, 0.7, 40], [0.7, 0.8, 7], [0.8, 0.9, 1]],
    }
    p3b = PCPoller(_PCMockClient(200, json.dumps(moderate_payload), 200, chk_ok), ledger).poll_once("AID3B", "GBR")
    assert p3b.pc_table_decision == "PC_RESCUE_NEAR_SPARSE"

    # PC=0.73 with crowded [0.7, 0.8] bucket (25 alphas > 10) -> PC_ABANDON_CROWDED_OR_FAR
    crowded_payload = {
        "max": 0.73,
        "min": -0.15,
        "records": [[0.6, 0.7, 120], [0.7, 0.8, 25], [0.8, 0.9, 0]],
    }
    p4 = PCPoller(_PCMockClient(200, json.dumps(crowded_payload), 200, chk_ok), ledger).poll_once("AID4", "GBR")
    assert p4.pc_table_decision == "PC_ABANDON_CROWDED_OR_FAR"
    assert p4.alphas_ge_070 == 25

    # Relaxed max rounds = 3 (allows 1 extra optimization round at prior_pc_opt_rounds=2!)
    h_extra_round = parse_pc_histogram_records(sparse_payload, prior_pc_opt_rounds=2)
    assert h_extra_round["decision"] == "PC_RESCUE_NEAR_SPARSE"
    h_stalled = parse_pc_histogram_records(sparse_payload, prior_pc_opt_rounds=3)
    assert h_stalled["decision"] == "PC_ABANDON_MAX_ROUNDS_REACHED"
    ledger.close()


def test_pc_histogram_rejects_missing_empty_and_cross_threshold_buckets() -> None:
    # 1. Missing records at max=0.74 -> PC_HIST_UNKNOWN (never PC_RESCUE_NEAR_SPARSE!)
    h_missing = parse_pc_histogram_records({"max": 0.74, "min": -0.2})
    assert h_missing["decision"] == "PC_HIST_UNKNOWN"

    # 2. Empty records at max=0.74 -> PC_HIST_UNKNOWN
    h_empty = parse_pc_histogram_records({"max": 0.74, "min": -0.2, "records": []})
    assert h_empty["decision"] == "PC_HIST_UNKNOWN"

    # 3. Cross-0.70 bucket [0.69, 0.75, 30] at max=0.74 -> PC_HIST_UNKNOWN
    h_cross = parse_pc_histogram_records({"max": 0.74, "min": -0.2, "records": [[0.69, 0.75, 30]]})
    assert h_cross["decision"] == "PC_HIST_UNKNOWN"

    # 4. Aligned sparse bucket [0.70, 0.75, 3] at max=0.74 -> PC_RESCUE_NEAR_SPARSE
    h_sparse = parse_pc_histogram_records({"max": 0.74, "min": -0.2, "records": [[0.60, 0.70, 20], [0.70, 0.75, 3]]})
    assert h_sparse["decision"] == "PC_RESCUE_NEAR_SPARSE"

    # 5. Aligned crowded bucket [0.70, 0.75, 30] at max=0.74 -> PC_ABANDON_CROWDED_OR_FAR
    h_crowded = parse_pc_histogram_records({"max": 0.74, "min": -0.2, "records": [[0.70, 0.75, 30]]})
    assert h_crowded["decision"] == "PC_ABANDON_CROWDED_OR_FAR"


def test_classify_readonly_check_payload_self_correlation_error() -> None:
    error_body = json.dumps({"is": {"checks": [{"name": "SELF_CORRELATION", "result": "ERROR"}]}})
    status, failures, detail = classify_readonly_check_payload(200, error_body)
    assert status == "ERROR"
    assert "SELF_CORRELATION=ERROR" in detail
    assert any("SELF_CORRELATION=ERROR" in item for item in failures)

    mixed_body = json.dumps({"is": {"checks": [
        {"name": "LOW_SHARPE", "result": "FAIL", "value": 0.9},
        {"name": "SELF_CORRELATION", "result": "ERROR"},
    ]}})
    status2, failures2, detail2 = classify_readonly_check_payload(200, mixed_body)
    assert status2 == "ERROR"
    assert "LOW_SHARPE=0.9" in detail2
    assert "SELF_CORRELATION=ERROR" in detail2
    assert any("LOW_SHARPE=0.9" in item for item in failures2)
