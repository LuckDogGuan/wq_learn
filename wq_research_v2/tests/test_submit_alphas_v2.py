"""Unit tests for scripts/ops/提交因子/submit_alphas_v2.py and Route 1 <=2-category catalog checks."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SUBMIT_V2_PATH = REPO_ROOT / "scripts" / "ops" / "提交因子" / "submit_alphas_v2.py"
CATALOG_SCRIPT_DIR = REPO_ROOT / "wq_research_v2" / "scripts"


def _load_submit_v2():
    spec = importlib.util.spec_from_file_location("submit_alphas_v2", SUBMIT_V2_PATH)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules["submit_alphas_v2"] = mod
    spec.loader.exec_module(mod)
    return mod


class FakeResp:
    def __init__(self, status_code: int, payload: object = "", headers: dict[str, str] | None = None):
        self.status_code = status_code
        self.headers = headers or {}
        if isinstance(payload, (dict, list)):
            self.text = json.dumps(payload)
        else:
            self.text = str(payload)

    def json(self):
        return json.loads(self.text)


class FakeBrainSession:
    def __init__(self, routes: dict[tuple[str, str], list[FakeResp]]):
        self.routes = {k: list(v) for k, v in routes.items()}
        self.calls: list[tuple[str, str]] = []
        self._session = self

    def authenticate(self):
        return True

    def request(self, method: str, endpoint: str, timeout: int = 30, **kwargs):
        self.calls.append((method, endpoint))
        q = self.routes[(method, endpoint)]
        return q.pop(0) if len(q) > 1 else q[0]

    def post(self, url: str, timeout: int = 30):
        ep = "/" + url.split("/alphas/", 1)[1]
        ep = "/alphas" + ep
        return self.request("POST", ep, timeout=timeout)

    def get(self, url: str, timeout: int = 30):
        ep = "/" + url.split("/alphas/", 1)[1]
        ep = "/alphas" + ep
        return self.request("GET", ep, timeout=timeout)


class FakeSCEngine:
    def __init__(self, max_corr: float, peer: str = "PEER01"):
        self.max_corr = max_corr
        self.peer = peer

    def fetch_and_cache_pnl(self, bs, alpha_id: str):
        return [1.0, 2.0, 3.0]

    def evaluate_sc(self, alpha_id: str, region: str, pnl):
        return SimpleNamespace(
            max_corr=self.max_corr,
            max_peer_id=self.peer,
            peer_count=25,
            cache_os_count=105,
            sc_state="SC_READY_PASS" if self.max_corr < 0.65 else "SC_READY_HIGH",
        )


def test_stage0_blocks_over_2_categories():
    mod = _load_submit_v2()
    meta = {
        "id": "LL8o1xza",
        "stage": "IS",
        "status": "UNSUBMITTED",
        "settings": {"region": "EUR", "universe": "TOP1200", "delay": 1},
        "is": {
            "margin": 0.00159,
            "sharpe": 1.76,
            "fitness": 1.08,
            "checks": [
                {
                    "name": "MATCHES_PYRAMID",
                    "effective": 0,
                    "pyramids": [{"name": "EUR/D1/RISK"}, {"name": "EUR/D1/INSTITUTIONS"}, {"name": "EUR/D1/MODEL"}],
                }
            ],
        },
    }
    bs = FakeBrainSession({("GET", "/alphas/LL8o1xza"): [FakeResp(200, meta)]})
    m0, _ = mod.run_stage0_metadata(bs, "LL8o1xza")
    assert m0.status == "FAIL"
    assert "effective=0" in m0.detail


def test_stage3_parses_body_before_retry_after_and_catches_sc_error():
    mod = _load_submit_v2()
    # Even when Retry-After header is present, completed PASS body should PASS immediately!
    pass_body = {
        "is": {
            "checks": [
                {"name": "LOW_SHARPE", "result": "PASS", "value": 1.80, "limit": 1.58},
                {"name": "SELF_CORRELATION", "result": "PASS", "value": 0.42, "limit": 0.70},
                {"name": "PROD_CORRELATION", "result": "PASS", "value": 0.61, "limit": 0.70},
            ]
        }
    }
    bs_pass = FakeBrainSession({("GET", "/alphas/OK1/check"): [FakeResp(200, pass_body, headers={"Retry-After": "1.0"})]})
    m_pass = mod.run_stage3_remote_check(bs_pass, "OK1", timeout_sec=10, min_interval_sec=0.01)
    assert m_pass.status == "PASS"
    assert len(bs_pass.calls) == 1

    # SELF_CORRELATION=ERROR must surface immediately as ERROR, never swallowed as PENDING
    err_body = {
        "is": {
            "checks": [
                {"name": "LOW_SHARPE", "result": "PASS", "value": 1.76, "limit": 1.58},
                {"name": "SELF_CORRELATION", "result": "ERROR", "limit": 0.70},
                {"name": "PROD_CORRELATION", "result": "PENDING", "limit": 0.70},
            ]
        }
    }
    bs_err = FakeBrainSession({("GET", "/alphas/ERR1/check"): [FakeResp(200, err_body, headers={"Retry-After": "1.0"})]})
    m_err = mod.run_stage3_remote_check(bs_err, "ERR1", timeout_sec=10, min_interval_sec=0.01)
    assert m_err.status == "ERROR"
    assert "SELF_CORRELATION=ERROR" in m_err.detail


def test_full_4_stage_pipeline_check_only_and_mock_submit():
    mod = _load_submit_v2()
    meta_is = {
        "id": "WjYxmdWd",
        "stage": "IS",
        "status": "UNSUBMITTED",
        "settings": {"region": "EUR", "universe": "TOP1200", "delay": 1},
        "is": {
            "margin": 0.000912,
            "sharpe": 1.65,
            "fitness": 1.08,
            "checks": [
                {"name": "MATCHES_PYRAMID", "effective": 2, "pyramids": [{"name": "EUR/D1/EARNINGS"}, {"name": "EUR/D1/MODEL"}]}
            ],
        },
    }
    meta_os = {**meta_is, "stage": "OS", "status": "ACTIVE"}
    remote_sc_ok = {"min": -0.2, "max": 0.545, "records": [["A1", 0.545, 0.545]]}
    check_ok = {
        "is": {
            "checks": [
                {"name": "LOW_SHARPE", "result": "PASS", "value": 1.65, "limit": 1.58},
                {"name": "SELF_CORRELATION", "result": "PASS", "value": 0.545, "limit": 0.70},
                {"name": "PROD_CORRELATION", "result": "PASS", "value": 0.62, "limit": 0.70},
            ]
        }
    }

    # 1. check_only=True must run Stage 0..3 and NEVER POST /submit
    bs_ro = FakeBrainSession({
        ("GET", "/alphas/WjYxmdWd"): [FakeResp(200, meta_is)],
        ("GET", "/alphas/WjYxmdWd/correlations/self"): [FakeResp(200, remote_sc_ok)],
        ("GET", "/alphas/WjYxmdWd/check"): [FakeResp(200, check_ok)],
    })
    res_ro = mod.process_alpha(
        bs_ro, FakeSCEngine(0.545), "WjYxmdWd",
        check_only=True, poll_min_interval=0.01, remote_sc_timeout=5, check_timeout=5,
    )
    assert res_ro.final_status == "CHECK_PASSED"
    assert [s.name for s in res_ro.stages] == ["Stage0_元数据", "Stage1_本地SC", "Stage2_远端SC", "Stage3_远端Check", "Stage4_提交"]
    assert all(m != "POST" for m, _ in bs_ro.calls)

    # 2. check_only=False (mocked) runs Stage 0..4 and verifies OS
    bs_sub = FakeBrainSession({
        ("GET", "/alphas/WjYxmdWd"): [FakeResp(200, meta_is), FakeResp(200, meta_os)],
        ("GET", "/alphas/WjYxmdWd/correlations/self"): [FakeResp(200, remote_sc_ok)],
        ("GET", "/alphas/WjYxmdWd/check"): [FakeResp(200, check_ok)],
        ("POST", "/alphas/WjYxmdWd/submit"): [FakeResp(201, "", headers={"Retry-After": "0.01"})],
        ("GET", "/alphas/WjYxmdWd/submit"): [FakeResp(200, "")],
    })
    res_sub = mod.process_alpha(
        bs_sub, FakeSCEngine(0.545), "WjYxmdWd",
        check_only=False, poll_min_interval=0.01, remote_sc_timeout=5, check_timeout=5, submit_timeout=5,
    )
    assert res_sub.final_status == "SUBMITTED"
    assert ("POST", "/alphas/WjYxmdWd/submit") in bs_sub.calls


def test_route1_catalog_detect_all_categories():
    if str(CATALOG_SCRIPT_DIR) not in sys.path:
        sys.path.insert(0, str(CATALOG_SCRIPT_DIR))
    import build_eur_top1200_categorized_catalog as cat_mod

    # 3 categories (model + institutions + risk) -> must be detected as 3, exceeding limit 2
    expr_3cat = (
        "min(rank(min(rank(group_zscore(ts_backfill(mdl39_d1_val_mo_region_rank, 21), industry)), "
        "rank(group_zscore(ts_av_diff(ts_backfill(vec_avg(holding_value_distribution_score), 21), 66), subindustry)))), "
        "rank(reverse(group_zscore(ts_backfill(rsk70_mfm2_euetrd_shortint, 21), industry))))"
    )
    cats_3 = cat_mod.detect_all_categories(expr_3cat)
    assert set(cats_3) == {"institutions", "model", "risk"}
    assert len(cats_3) == 3

    # 2 categories (earnings + model) -> eligible
    expr_2cat = "min(rank(mdl39_d1_val_mo_region_rank), rank(sentiment_weighting_method2))"
    cats_2 = cat_mod.detect_all_categories(expr_2cat)
    assert set(cats_2) == {"earnings", "model"}
    assert len(cats_2) == 2

    # 2 categories (imbalance + macro via avg_days_job_posting_active)
    expr_job = "min(rank(imb5_score), rank(avg_days_job_posting_active))"
    cats_job = cat_mod.detect_all_categories(expr_job)
    assert set(cats_job) == {"imbalance", "macro"}
    assert len(cats_job) == 2
