#!/usr/bin/env python3
"""新版手动提交 Alpha 工具（基于 wq_research_v2 API，不依赖 legacy_core）。

严格四阶段串行流水线，每阶段均打印实测值与耗时（秒）：
  Stage 0 · 元数据与金字塔核验（GET /alphas/{id}，校验 MATCHES_PYRAMID.effective >= 1 / <=2 类）
  Stage 1 · 本地 SC（wq_research_v2.sc_local.LocalSCEngine 对齐最新全量 OS 缓存）
  Stage 2 · 远端 SC（GET /alphas/{id}/correlations/self，遵守 Retry-After 与 15 分钟上限）
  Stage 3 · 远端 Check（GET /alphas/{id}/check，先解析 body 再看 Retry-After，显式识别 ERROR/FAIL）
  Stage 4 · 提交（仅在非 --check-only 且前三阶段全通过时发送单次 POST /alphas/{id}/submit 并轮询确认）

注意：
  - 本脚本保留 BrainAuthSession 对代理路径的 /submit 写保护，仅在人工手动执行且非 --check-only 时
    通过已认证 session 发送单次 POST /alphas/{id}/submit，遇 429/5xx/超时绝不盲重发。
  - 计算 PC、回测、提交严禁同时进行；运行前请确保本地及远程广州服务器无回测或 PC 采集在跑。
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shlex
import subprocess
import sys
import time
from dataclasses import dataclass, field
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Optional

REPO_ROOT = Path(__file__).resolve().parents[3]
V2_SRC = REPO_ROOT / "wq_research_v2" / "src"
if str(V2_SRC) not in sys.path:
    sys.path.insert(0, str(V2_SRC))

from wq_research_v2.auth_session import (  # noqa: E402
    API_BASE_URL,
    BrainAuthSession,
    BrainAuthenticationError,
)
from wq_research_v2.pc_poller import classify_readonly_check_payload  # noqa: E402
from wq_research_v2.sc_local import LocalSCEngine  # noqa: E402
from wq_research_v2.runtime_control import PLATFORM_LOCK_FILENAME, WorkerPoolBusyError, exclusive_platform_worker  # noqa: E402

# 默认留空，建议通过命令行传入 Alpha ID；也可手动填入后直接运行。
ALPHA_IDS: list[str] = []

DEFAULT_SC_CACHE_DB = REPO_ROOT / "data" / "sc_cache_v2" / "os_pnl_cache.db"
EXIT_OK = 0
EXIT_PENDING = 2
EXIT_FAILED = 3
EXIT_AUTH_ERROR = 4


@dataclass
class StageMetric:
    name: str
    status: str  # PASS | FAIL | ERROR | PENDING | SKIPPED
    value_summary: str
    elapsed_sec: float
    detail: str = ""


@dataclass
class AlphaPipelineResult:
    alpha_id: str
    final_status: str  # SUBMITTED | ALREADY_SUBMITTED | CHECK_PASSED | FAILED | ERROR | PENDING | PENDING_RECONCILE
    stages: list[StageMetric] = field(default_factory=list)
    total_elapsed_sec: float = 0.0
    reason: str = ""


def parse_ids(values: list[str]) -> list[str]:
    raw = values or ALPHA_IDS
    ids: list[str] = []
    for value in raw:
        ids.extend(
            part.strip()
            for part in value.replace("，", ",").replace(";", ",").split(",")
        )
    result = list(dict.fromkeys(aid for aid in ids if aid))
    if not result:
        raise ValueError("请通过命令行或在脚本 ALPHA_IDS 中提供至少一个 Alpha ID。")
    return result


def parse_retry_after_seconds(resp: Any, default_sec: float, min_sec: float = 0.0) -> float:
    """Parse numeric or HTTP-date Retry-After header safely; enforce min_sec floor."""
    headers = getattr(resp, "headers", None) or {}
    raw = headers.get("Retry-After")
    if raw is None:
        raw = headers.get("retry-after")
    parsed: Optional[float] = None
    if raw is not None:
        text = str(raw).strip()
        try:
            val = float(text)
            if math.isfinite(val) and val > 0:
                parsed = val
        except (TypeError, ValueError):
            try:
                dt = parsedate_to_datetime(text)
                diff = dt.timestamp() - time.time()
                if math.isfinite(diff) and diff > 0:
                    parsed = diff
            except Exception:
                parsed = None
    base = parsed if parsed is not None else float(default_sec)
    return max(float(min_sec), base)


def safe_get(
    bs: BrainAuthSession,
    endpoint: str,
    *,
    timeout: int = 30,
    network_sleep_sec: float = 8.0,
) -> Any:
    try:
        r = bs.request("GET", endpoint, timeout=timeout)
        if r.status_code == 401:
            bs.authenticate()
            r = bs.request("GET", endpoint, timeout=timeout)
        return r
    except Exception as exc:
        print(f"    [NET-WARN] GET {endpoint} 异常 ({type(exc).__name__}: {exc})，{network_sleep_sec:.0f}s 后重试鉴权")
        time.sleep(network_sleep_sec)
        try:
            bs.authenticate()
        except Exception:
            pass
        return None


def extract_key_checks(checks: list[dict[str, Any]]) -> dict[str, str]:
    wanted = (
        "LOW_SHARPE",
        "LOW_FITNESS",
        "IS_LADDER_SHARPE",
        "LOW_2Y_SHARPE",
        "SELF_CORRELATION",
        "PROD_CORRELATION",
        "MATCHES_PYRAMID",
        "REGULAR_SUBMISSION",
    )
    out: dict[str, str] = {}
    for c in checks:
        if not isinstance(c, dict):
            continue
        nm = str(c.get("name") or "")
        if nm in wanted or str(c.get("result") or "").upper() in ("FAIL", "ERROR", "FAILED"):
            res = str(c.get("result") or "")
            val = c.get("value")
            lim = c.get("limit")
            if nm == "MATCHES_PYRAMID":
                eff = c.get("effective")
                pyrs = [p.get("name") for p in (c.get("pyramids") or []) if isinstance(p, dict)]
                out[nm] = f"{res}(eff={eff}, n={len(pyrs)})"
            elif val is not None and lim is not None:
                out[nm] = f"{res}({val}/{lim})"
            elif val is not None:
                out[nm] = f"{res}({val})"
            else:
                out[nm] = res
    return out


def run_stage0_metadata(
    bs: BrainAuthSession,
    alpha_id: str,
    *,
    allow_zero_pyramid: bool = False,
) -> tuple[StageMetric, dict[str, Any]]:
    t0 = time.monotonic()
    r = safe_get(bs, f"/alphas/{alpha_id}")
    if r is None or r.status_code != 200 or not (r.text or "").strip():
        code = getattr(r, "status_code", None)
        m = StageMetric("Stage0_元数据", "ERROR", f"HTTP {code}", time.monotonic() - t0, "无法读取 Alpha 元数据")
        return m, {}
    data = r.json()
    stage = str(data.get("stage") or "")
    status = str(data.get("status") or "")
    settings = data.get("settings") or {}
    is_m = data.get("is") or {}
    checks = is_m.get("checks") or []
    mp = next((c for c in checks if isinstance(c, dict) and c.get("name") == "MATCHES_PYRAMID"), None)
    pyrs = [p.get("name") for p in (mp.get("pyramids") or []) if isinstance(p, dict)] if mp else []
    eff = mp.get("effective") if isinstance(mp, dict) else None
    mgn = round((is_m.get("margin") or 0.0) * 10000.0, 2)
    summary = (
        f"region={settings.get('region')} univ={settings.get('universe')} "
        f"mgn={mgn}bp Sh={is_m.get('sharpe')} Fit={is_m.get('fitness')} "
        f"pyrs={pyrs} eff={eff}"
    )
    elapsed = time.monotonic() - t0

    if stage == "OS" or status == "ACTIVE":
        return StageMetric("Stage0_元数据", "SKIPPED", f"已提交({stage}/{status}) | {summary}", elapsed, "ALREADY_SUBMITTED"), data

    if settings.get("delay") != 1:
        return StageMetric("Stage0_元数据", "FAIL", summary, elapsed, f"硬红线拦截: delay={settings.get('delay')} != 1"), data

    if not allow_zero_pyramid and ((eff is not None and int(eff) < 1) or len(pyrs) > 2):
        return (
            StageMetric(
                "Stage0_元数据",
                "FAIL",
                summary,
                elapsed,
                f"红线#8拦截: 混用 {len(pyrs)} 个类别且 effective={eff}（最多 2 类；如需强行跳过请加 --allow-zero-pyramid）",
            ),
            data,
        )
    return StageMetric("Stage0_元数据", "PASS", summary, elapsed), data


def run_stage1_local_sc(
    bs: BrainAuthSession,
    sc_engine: LocalSCEngine,
    alpha_id: str,
    region: str,
    *,
    sc_limit: float = 0.70,
    sc_warn: float = 0.65,
) -> StageMetric:
    t0 = time.monotonic()
    pnl = sc_engine.fetch_and_cache_pnl(bs, alpha_id)
    if pnl is None:
        return StageMetric("Stage1_本地SC", "ERROR", "NO_PNL", time.monotonic() - t0, "无法获取 PnL 序列")
    res = sc_engine.evaluate_sc(alpha_id, region, pnl)
    elapsed = time.monotonic() - t0
    sc_val = res.max_corr
    if sc_val is None:
        return StageMetric(
            "Stage1_本地SC",
            "ERROR",
            f"state={res.sc_state}",
            elapsed,
            f"本地 SC 无法计算 ({res.sc_state})",
        )
    summary = f"local_sc={sc_val:.4f} (peer={res.max_peer_id}, peers={res.peer_count}, os={res.cache_os_count})"
    if sc_val >= sc_limit:
        return StageMetric("Stage1_本地SC", "FAIL", summary, elapsed, f"local_sc={sc_val:.4f} >= {sc_limit:.2f}")
    note = f"注意: local_sc >= {sc_warn:.2f}" if sc_val >= sc_warn else ""
    return StageMetric("Stage1_本地SC", "PASS", summary, elapsed, note)


def run_stage2_remote_sc(
    bs: BrainAuthSession,
    alpha_id: str,
    *,
    sc_limit: float = 0.70,
    timeout_sec: float = 900.0,
    min_interval_sec: float = 10.0,
    throttle_429_sec: float = 30.0,
) -> StageMetric:
    t0 = time.monotonic()
    deadline = t0 + max(1.0, float(timeout_sec))
    last_log = 0.0
    attempts = 0

    while True:
        attempts += 1
        r = safe_get(bs, f"/alphas/{alpha_id}/correlations/self")
        now = time.monotonic()
        elapsed = now - t0

        if r is not None:
            if r.status_code == 429:
                wait_s = parse_retry_after_seconds(r, throttle_429_sec, min_sec=throttle_429_sec)
                print(f"    [Stage2 远端SC] HTTP 429 -> 退避 {wait_s:.1f}s (已耗时 {elapsed:.1f}s)")
                if now + wait_s > deadline:
                    return StageMetric("Stage2_远端SC", "PENDING", "HTTP 429 超时", elapsed, "达到远端 SC 等待上限")
                time.sleep(wait_s)
                continue

            if r.status_code == 200 and (r.text or "").strip():
                try:
                    j = r.json()
                    if j.get("max") is not None:
                        sc_max = float(j["max"])
                        sc_min = j.get("min")
                        recs = j.get("records") or []
                        props = [str((p or {}).get("name") or "").lower() for p in ((j.get("schema") or {}).get("properties") or [])]
                        corr_idx = props.index("correlation") if "correlation" in props else 2
                        ge70 = sum(
                            1
                            for row in recs
                            if isinstance(row, list) and len(row) > corr_idx and isinstance(row[corr_idx], (int, float)) and float(row[corr_idx]) >= 0.70
                        )
                        summary = f"remote_sc={sc_max:.4f} (min={sc_min}, peers={len(recs)}, >=0.70={ge70}, tries={attempts})"
                        if sc_max >= sc_limit:
                            return StageMetric("Stage2_远端SC", "FAIL", summary, elapsed, f"remote_sc={sc_max:.4f} >= {sc_limit:.2f}")
                        return StageMetric("Stage2_远端SC", "PASS", summary, elapsed)
                except ValueError:
                    pass
            elif 400 <= r.status_code < 500:
                return StageMetric("Stage2_远端SC", "ERROR", f"HTTP {r.status_code}", elapsed, (r.text or "")[:200])

        if now >= deadline:
            return StageMetric("Stage2_远端SC", "PENDING", f"空体超时 ({attempts}次)", elapsed, f"超过 {timeout_sec:.0f}s 上限")

        wait_s = parse_retry_after_seconds(r, min_interval_sec, min_sec=min_interval_sec) if r is not None else min_interval_sec
        if elapsed - last_log >= 30.0 or attempts == 1:
            last_log = elapsed
            code = getattr(r, "status_code", None)
            blen = len(r.text) if r is not None and r.text is not None else -1
            print(f"    [Stage2 远端SC] 计算中 (HTTP {code} len={blen}, 第{attempts}次, 已耗时 {elapsed:.0f}s/{timeout_sec:.0f}s)，{wait_s:.0f}s 后重试")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return StageMetric("Stage2_远端SC", "PENDING", f"空体超时 ({attempts}次)", time.monotonic() - t0, f"超过 {timeout_sec:.0f}s 上限")
        time.sleep(min(wait_s, remaining))


def run_stage3_remote_check(
    bs: BrainAuthSession,
    alpha_id: str,
    *,
    timeout_sec: float = 900.0,
    min_interval_sec: float = 10.0,
    throttle_429_sec: float = 30.0,
    retry_on_check_error: bool = False,
) -> StageMetric:
    """Poll GET /alphas/{id}/check: ALWAYS parse body BEFORE looking at Retry-After."""
    t0 = time.monotonic()
    deadline = t0 + max(1.0, float(timeout_sec))
    last_log = 0.0
    attempts = 0

    while True:
        attempts += 1
        r = safe_get(bs, f"/alphas/{alpha_id}/check")
        now = time.monotonic()
        elapsed = now - t0

        if r is not None:
            if r.status_code == 429:
                wait_s = parse_retry_after_seconds(r, throttle_429_sec, min_sec=throttle_429_sec)
                print(f"    [Stage3 远端Check] HTTP 429 -> 退避 {wait_s:.1f}s (已耗时 {elapsed:.1f}s)")
                if now + wait_s > deadline:
                    return StageMetric("Stage3_远端Check", "PENDING", "HTTP 429 超时", elapsed, "达到 Check 等待上限")
                time.sleep(wait_s)
                continue

            # CRITICAL FIX vs legacy D2: classify body FIRST even if Retry-After is present!
            cls_status, failures, msg = classify_readonly_check_payload(r.status_code, r.text or "")
            key_checks: dict[str, str] = {}
            if r.status_code == 200 and (r.text or "").strip():
                try:
                    j = r.json()
                    raw_checks = j.get("checks")
                    if raw_checks is None and isinstance(j.get("is"), dict):
                        raw_checks = j["is"].get("checks")
                    if isinstance(raw_checks, list):
                        key_checks = extract_key_checks(raw_checks)
                except ValueError:
                    pass

            summary_str = ", ".join(f"{k}={v}" for k, v in key_checks.items()) if key_checks else msg

            if cls_status == "PASS":
                return StageMetric("Stage3_远端Check", "PASS", f"{summary_str} (tries={attempts})", elapsed)

            if cls_status == "ERROR":
                is_only_check_error = bool(failures) and all(
                    item.endswith("=ERROR") or item.endswith("=FAILED") for item in failures
                )
                if is_only_check_error and retry_on_check_error and now < deadline:
                    wait_s = parse_retry_after_seconds(r, max(min_interval_sec, 20.0), min_sec=max(min_interval_sec, 20.0))
                    print(f"    [Stage3 远端Check] 平台检查暂态报错 ({msg})，{wait_s:.0f}s 后重试 (已耗时 {elapsed:.0f}s)")
                    time.sleep(min(wait_s, max(0.0, deadline - time.monotonic())))
                    continue
                st = "FAIL" if any("=" in f and not f.endswith(("=ERROR", "=FAILED")) for f in failures) else "ERROR"
                return StageMetric("Stage3_远端Check", st, summary_str, elapsed, msg)

        if now >= deadline:
            return StageMetric("Stage3_远端Check", "PENDING", f"超时 ({attempts}次)", elapsed, f"超过 {timeout_sec:.0f}s 上限")

        wait_s = parse_retry_after_seconds(r, min_interval_sec, min_sec=min_interval_sec) if r is not None else min_interval_sec
        if elapsed - last_log >= 30.0 or attempts == 1:
            last_log = elapsed
            code = getattr(r, "status_code", None)
            blen = len(r.text) if r is not None and r.text is not None else -1
            print(f"    [Stage3 远端Check] 计算中 (HTTP {code} len={blen}, 第{attempts}次, 已耗时 {elapsed:.0f}s/{timeout_sec:.0f}s)，{wait_s:.0f}s 后重试")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return StageMetric("Stage3_远端Check", "PENDING", f"超时 ({attempts}次)", time.monotonic() - t0, f"超过 {timeout_sec:.0f}s 上限")
        time.sleep(min(wait_s, remaining))


def _manual_post_submit_once(bs: BrainAuthSession, alpha_id: str, timeout: int = 30) -> Any:
    """Manual human-invoked single POST /alphas/{id}/submit (never loops or resends)."""
    url = f"{API_BASE_URL}/alphas/{alpha_id}/submit"
    return bs._session.post(url, timeout=timeout)  # noqa: SLF001


def _manual_get_submit(bs: BrainAuthSession, alpha_id: str, timeout: int = 30) -> Any:
    url = f"{API_BASE_URL}/alphas/{alpha_id}/submit"
    return bs._session.get(url, timeout=timeout)  # noqa: SLF001


def run_stage4_submit(
    bs: BrainAuthSession,
    alpha_id: str,
    *,
    check_only: bool = True,
    submit_timeout_sec: float = 300.0,
    min_interval_sec: float = 5.0,
) -> StageMetric:
    t0 = time.monotonic()
    if check_only:
        return StageMetric("Stage4_提交", "SKIPPED", "--check-only 未发送提交请求", time.monotonic() - t0)

    try:
        r_post = _manual_post_submit_once(bs, alpha_id, timeout=30)
    except Exception as exc:
        return StageMetric(
            "Stage4_提交",
            "PENDING",
            f"POST 异常 ({type(exc).__name__})",
            time.monotonic() - t0,
            f"PENDING_RECONCILE: {exc}（绝不盲重发，请稍后用 --check-only 对账）",
        )

    code = r_post.status_code
    if code == 429 or code >= 500 or code == 401:
        return StageMetric(
            "Stage4_提交",
            "PENDING",
            f"POST HTTP {code}",
            time.monotonic() - t0,
            "PENDING_RECONCILE: 遇 401/429/5xx 绝不盲重发，请稍后用 --check-only 核验状态",
        )
    if code == 403:
        return StageMetric("Stage4_提交", "FAIL", "POST HTTP 403 拒绝", time.monotonic() - t0, (r_post.text or "")[:300])
    if code not in (200, 201, 202):
        return StageMetric("Stage4_提交", "ERROR", f"POST HTTP {code}", time.monotonic() - t0, (r_post.text or "")[:300])

    # Poll GET /alphas/{id}/submit until terminal state
    deadline = t0 + max(5.0, float(submit_timeout_sec))
    attempts = 0
    while True:
        wait_s = parse_retry_after_seconds(r_post if attempts == 0 else r_poll, min_interval_sec, min_sec=min_interval_sec)  # type: ignore[name-defined]
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return StageMetric(
                "Stage4_提交",
                "PENDING",
                f"轮询超时 ({attempts}次)",
                time.monotonic() - t0,
                "POST 已受理但 GET /submit 超时，切勿重发，请稍后 --check-only 复核",
            )
        time.sleep(min(wait_s, remaining))
        attempts += 1
        try:
            r_poll = _manual_get_submit(bs, alpha_id, timeout=30)
        except Exception as exc:
            return StageMetric("Stage4_提交", "PENDING", f"GET /submit 异常: {exc}", time.monotonic() - t0, "PENDING_RECONCILE")

        elapsed = time.monotonic() - t0
        if r_poll.status_code == 403:
            return StageMetric("Stage4_提交", "FAIL", "GET /submit HTTP 403 拒绝", elapsed, (r_poll.text or "")[:300])
        if r_poll.status_code == 404:
            # Verify via GET /alphas/{id}
            r_meta = safe_get(bs, f"/alphas/{alpha_id}")
            if r_meta is not None and r_meta.status_code == 200 and (r_meta.text or "").strip():
                st = (r_meta.json() or {}).get("stage")
                if st == "OS":
                    return StageMetric("Stage4_提交", "PASS", "SUBMITTED (stage=OS)", elapsed)
            return StageMetric("Stage4_提交", "ERROR", "GET /submit HTTP 404", elapsed, "提交任务超时失效且未入库 OS")
        if r_poll.status_code == 200 and not r_poll.headers.get("Retry-After"):
            # Double-verify stage == OS
            r_meta = safe_get(bs, f"/alphas/{alpha_id}")
            st = (r_meta.json() or {}).get("stage") if (r_meta is not None and r_meta.status_code == 200 and (r_meta.text or "").strip()) else None
            if st == "OS":
                return StageMetric("Stage4_提交", "PASS", f"SUBMITTED (stage=OS, tries={attempts})", elapsed)
            return StageMetric("Stage4_提交", "PENDING", f"HTTP 200 但 stage={st}", elapsed, "请稍后 --check-only 复核")


def process_alpha(
    bs: BrainAuthSession,
    sc_engine: LocalSCEngine,
    alpha_id: str,
    *,
    check_only: bool = True,
    sc_limit: float = 0.70,
    remote_sc_timeout: float = 900.0,
    check_timeout: float = 900.0,
    submit_timeout: float = 300.0,
    poll_min_interval: float = 10.0,
    throttle_429_sec: float = 30.0,
    allow_zero_pyramid: bool = False,
    retry_on_check_error: bool = False,
    skip_remote_sc: bool = False,
    fallback_remote_sc_to_check: bool = True,
) -> AlphaPipelineResult:
    t_total = time.monotonic()
    stages: list[StageMetric] = []

    def emit(m: StageMetric) -> None:
        stages.append(m)
        extra = f" | {m.detail}" if m.detail else ""
        print(f"  [{m.name}] {m.status:7s} | {m.value_summary} | 耗时 {m.elapsed_sec:.2f}s{extra}", flush=True)

    # Stage 0: Metadata & Pyramid
    m0, meta = run_stage0_metadata(bs, alpha_id, allow_zero_pyramid=allow_zero_pyramid)
    emit(m0)
    if m0.status == "SKIPPED" and m0.detail == "ALREADY_SUBMITTED":
        return AlphaPipelineResult(alpha_id, "ALREADY_SUBMITTED", stages, time.monotonic() - t_total, "已处于 OS/ACTIVE")
    if m0.status != "PASS":
        return AlphaPipelineResult(alpha_id, "FAILED" if m0.status == "FAIL" else "ERROR", stages, time.monotonic() - t_total, m0.detail)

    region = str(((meta.get("settings") or {}).get("region")) or "EUR").upper()

    # Stage 1: Local SC
    m1 = run_stage1_local_sc(bs, sc_engine, alpha_id, region, sc_limit=sc_limit)
    emit(m1)
    if m1.status != "PASS":
        return AlphaPipelineResult(alpha_id, "FAILED" if m1.status == "FAIL" else "ERROR", stages, time.monotonic() - t_total, m1.detail)

    # Stage 2: Remote SC
    if skip_remote_sc:
        emit(StageMetric("Stage2_远端SC", "SKIPPED", "--skip-remote-sc 已跳过（由本地SC+Stage3 Check把关）", 0.0))
    else:
        m2 = run_stage2_remote_sc(
            bs,
            alpha_id,
            sc_limit=sc_limit,
            timeout_sec=remote_sc_timeout,
            min_interval_sec=poll_min_interval,
            throttle_429_sec=throttle_429_sec,
        )
        emit(m2)
        if m2.status == "PENDING" and fallback_remote_sc_to_check:
            print("    [Stage2->Stage3 回退] /correlations/self 空体超时，改由 Stage 3 /check 官方 SELF_CORRELATION 核验", flush=True)
        elif m2.status != "PASS":
            final = "PENDING" if m2.status == "PENDING" else ("FAILED" if m2.status == "FAIL" else "ERROR")
            return AlphaPipelineResult(alpha_id, final, stages, time.monotonic() - t_total, m2.detail)

    # Stage 3: Remote /check
    m3 = run_stage3_remote_check(
        bs,
        alpha_id,
        timeout_sec=check_timeout,
        min_interval_sec=poll_min_interval,
        throttle_429_sec=throttle_429_sec,
        retry_on_check_error=retry_on_check_error,
    )
    emit(m3)
    if m3.status != "PASS":
        final = "PENDING" if m3.status == "PENDING" else ("FAILED" if m3.status == "FAIL" else "ERROR")
        return AlphaPipelineResult(alpha_id, final, stages, time.monotonic() - t_total, m3.detail)

    # Stage 4: Submit
    m4 = run_stage4_submit(
        bs,
        alpha_id,
        check_only=check_only,
        submit_timeout_sec=submit_timeout,
        min_interval_sec=min(poll_min_interval, 5.0),
    )
    emit(m4)
    total_s = time.monotonic() - t_total
    if m4.status == "SKIPPED":
        return AlphaPipelineResult(alpha_id, "CHECK_PASSED", stages, total_s, "全阶段预检通过（--check-only）")
    if m4.status == "PASS":
        return AlphaPipelineResult(alpha_id, "SUBMITTED", stages, total_s, "提交成功")
    if m4.status == "PENDING":
        return AlphaPipelineResult(alpha_id, "PENDING_RECONCILE", stages, total_s, m4.detail)
    return AlphaPipelineResult(alpha_id, "FAILED" if m4.status == "FAIL" else "ERROR", stages, total_s, m4.detail)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="新版 Alpha 校验与提交工具（本地SC → 远端SC → 远端Check → Submit，打印各阶段值与耗时）"
    )
    p.add_argument("ids", nargs="*", help="Alpha ID，支持空格、逗号或分号分隔")
    p.add_argument("--check-only", action="store_true", help="只读完成 Stage 0~3（本地SC + 远端SC + Check），不发送 POST /submit")
    p.add_argument("--sc-limit", type=float, default=0.70, help="SC 硬拦截阈值（默认 0.70）")
    p.add_argument("--remote-sc-timeout", type=float, default=60.0, help="远端 SC 明细端点最长等待秒数（默认 60s，超时自动回退由 Stage 3 /check 官方 SC 把关）")
    p.add_argument("--check-timeout", type=float, default=900.0, help="远端 /check 最长等待秒数（默认 900s = 15 分钟）")
    p.add_argument("--submit-timeout", type=float, default=300.0, help="GET /submit 轮询最长等待秒数（默认 300s）")
    p.add_argument("--poll-min-interval", type=float, default=10.0, help="轮询最小间隔秒数（默认 10s，防 1s 刷屏）")
    p.add_argument("--throttle-sleep", type=float, default=30.0, help="HTTP 429 最小退避秒数（默认 30s）")
    p.add_argument("--sc-db", type=Path, default=DEFAULT_SC_CACHE_DB, help="本地 OS PnL 缓存数据库路径")
    p.add_argument("--skip-os-sync", action="store_true", help="跳过启动时的增量 OS 缓存同步")
    p.add_argument("--strict-remote-sc", action="store_true", help="强制要求 Stage 2 /correlations/self 出值，不允许空体超时回退至 Stage 3 /check")
    p.add_argument("--allow-zero-pyramid", action="store_true", help="允许 effective=0 / 混用>=3类别的因子继续（默认拦截）")
    p.add_argument("--retry-on-check-error", action="store_true", help="遇 SELF_CORRELATION=ERROR 等检查项报错时在预算内重试（默认立即报错退出）")
    p.add_argument("--json-out", type=Path, default=None, help="可选：将完整阶段值与耗时结果保存为 JSON")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    arguments = list(sys.argv[1:] if argv is None else argv)
    args = parser.parse_args(arguments)
    try:
        alpha_ids = parse_ids(args.ids)
    except ValueError as exc:
        print(f"[参数错误] {exc}", file=sys.stderr)
        return EXIT_FAILED

    if os.name == "nt":
        path = "scripts/ops/提交因子/submit_alphas_v2.py"
        command = ('release=$(systemctl show worldquant-route1-eur.service -p WorkingDirectory --value) && '
                   'test -n "$release" && cd "$release" && '
                   f'exec /root/miniconda3/bin/python {shlex.quote(path)} ' + shlex.join(arguments))
        return subprocess.run(["ssh", "-o", "BatchMode=yes", "guangzhou", command], check=False).returncode
    root = REPO_ROOT / "data" / "job_os"
    try:
        with exclusive_platform_worker(root / PLATFORM_LOCK_FILENAME):
            return _run_manual_pipeline(args, alpha_ids)
    except WorkerPoolBusyError as exc:
        print(f"[互斥] 广州 JobOS worker 尚未收口。{exc}", file=sys.stderr)
        return EXIT_PENDING


def _run_manual_pipeline(args: argparse.Namespace, alpha_ids: list[str]) -> int:

    mode_label = "只读四阶预检 (--check-only)" if args.check_only else "完整四阶校验并提交 (v2)"
    print(f"=== {mode_label} | 数量={len(alpha_ids)} | ID={', '.join(alpha_ids)} ===", flush=True)
    print("提示：请确认本地 PC 采集与远程广州服务器回测均已暂停，避免抢占 worker 池。", flush=True)

    t_auth = time.monotonic()
    bs = BrainAuthSession()
    try:
        bs.authenticate()
    except BrainAuthenticationError as exc:
        print(f"[鉴权失败] {exc}", file=sys.stderr)
        return EXIT_AUTH_ERROR
    print(f"[登录] 成功 | 耗时 {time.monotonic() - t_auth:.2f}s", flush=True)

    sc_engine = LocalSCEngine(args.sc_db)
    try:
        if not args.skip_os_sync:
            t_sync = time.monotonic()
            sync_info = sc_engine.sync_os_alphas(bs)
            print(
                f"[OS同步] total={sync_info.get('total_cached_os')} newly_synced={sync_info.get('newly_synced')} | 耗时 {time.monotonic() - t_sync:.2f}s",
                flush=True,
            )

        results: list[AlphaPipelineResult] = []
        for idx, aid in enumerate(alpha_ids, start=1):
            print(f"\n[{idx}/{len(alpha_ids)}] 开始处理 {aid}", flush=True)
            res = process_alpha(
                bs,
                sc_engine,
                aid,
                check_only=args.check_only,
                sc_limit=args.sc_limit,
                remote_sc_timeout=args.remote_sc_timeout,
                check_timeout=args.check_timeout,
                submit_timeout=args.submit_timeout,
                poll_min_interval=args.poll_min_interval,
                throttle_429_sec=args.throttle_sleep,
                allow_zero_pyramid=args.allow_zero_pyramid,
                retry_on_check_error=args.retry_on_check_error,
                skip_remote_sc=False,
                fallback_remote_sc_to_check=not args.strict_remote_sc,
            )
            print(f"  => [{aid}] 最终状态={res.final_status} | 总耗时 {res.total_elapsed_sec:.2f}s | {res.reason}", flush=True)
            results.append(res)
    finally:
        sc_engine.close()

    print("\n=== 汇总报告 ===")
    for res in results:
        stage_brief = " -> ".join(f"{s.name}:{s.status}({s.elapsed_sec:.1f}s)" for s in res.stages)
        print(f"  {res.alpha_id} | {res.final_status:17s} | 总耗时 {res.total_elapsed_sec:6.2f}s | {stage_brief}")

    if args.json_out:
        payload = [
            {
                "alpha_id": r.alpha_id,
                "final_status": r.final_status,
                "total_elapsed_sec": round(r.total_elapsed_sec, 3),
                "reason": r.reason,
                "stages": [
                    {
                        "name": s.name,
                        "status": s.status,
                        "value_summary": s.value_summary,
                        "elapsed_sec": round(s.elapsed_sec, 3),
                        "detail": s.detail,
                    }
                    for s in r.stages
                ],
            }
            for r in results
        ]
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"已保存汇总 JSON: {args.json_out}")

    if all(r.final_status in ("SUBMITTED", "ALREADY_SUBMITTED", "CHECK_PASSED") for r in results):
        return EXIT_OK
    if any(r.final_status in ("PENDING", "PENDING_RECONCILE") for r in results) and not any(
        r.final_status in ("FAILED", "ERROR") for r in results
    ):
        return EXIT_PENDING
    return EXIT_FAILED


if __name__ == "__main__":
    raise SystemExit(main())
