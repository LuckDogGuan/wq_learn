"""Build validated offline-compatible Route 8 candidate snapshots from BRAIN metadata."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sys
import time
from typing import Any
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from arc_route8.planning import POOLS, candidates as validate_candidates
from wq_research_v2.expr_validator import ExprValidator

from .client import ArcBrainClient
from .wds_arc_priors import load_wds_arc_priors

NY_TZ = ZoneInfo("America/New_York")
EXCLUDED_DATASETS = frozenset({"techindi_model", "finnews_nlp_scores", "pv1"})
DEFAULT_DATASETS = (
    "risk60",
    "fundamental94",
    "risk70",
    "model239",
    "model243",
    "other571",
    "fundamental86",
    "model252",
    "news59",
    "model38",
    "model244",
    "analyst69",
    "news17",
    "other635",
    "other296",
    "other696",
    "model257",
    "model242",
    "model36",
    "model31",
    "institutions6",
    "analyst44",
    "news54",
    "pv106",
    "model26",
    "analyst10",
    "fundamental44",
    "model307",
    "model140",
    "model110",
    "news36",
    "ai_factor_transfer",
    "analyst_earnings_ibes",
    "fundamental23",
    "fundamental28",
)
AUX_PV1_FIELD_META: dict[str, dict[str, Any]] = {
    fid: {
        "dataset": "pv1",
        "category": "pv",
        "regions": ["ASI", "EUR", "GLB", "USA"],
        "type": "MATRIX",
    }
    for fid in ("adv20", "returns", "cap", "close", "volume", "vwap", "high", "low", "open")
}

VECTOR_AGGREGATORS: tuple[str, ...] = (
    "vec_avg",
    "vec_stddev",
    "vec_max",
    "vec_min",
)


def wrap_field_inner(fid: str, field_type: str, variant_idx: int = 0) -> str:
    """Wrap a MATRIX or VECTOR field with backfill (rotating 4 high-SNR Gold-81 vector aggregators)."""
    if str(field_type).upper() == "VECTOR":
        agg = VECTOR_AGGREGATORS[int(variant_idx) % len(VECTOR_AGGREGATORS)]
        return f"ts_backfill({agg}({fid}), 60)"
    return f"ts_backfill({fid}, 60)"


DEFAULT_TEMPLATES = (
    # === Family 1: L0 Cleaning & Layer-Swap (pasteurize / group_backfill / normalize / zscore / winsorize L0 vs L4) ===
    'signed_power(tail(quantile(ts_target_tvr_decay(group_neutralize(rank(group_zscore(ts_decay_linear(pasteurize({x}), 10), group_cartesian_product(country, industry))), subindustry), lambda_min=0, lambda_max=0.9, target_tvr=0.07), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.5)',
    'signed_power(tail(quantile(ts_target_tvr_hump(group_neutralize(normalize(group_backfill({x}, industry, 60), useStd=true, limit=0.0), subindustry), lambda_min=0, lambda_max=0.9, target_tvr=0.08), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.0)',
    'winsorize(signed_power(tail(quantile(group_neutralize(group_zscore(ts_decay_linear(pasteurize({x}), 12), sector), country), driver="gaussian"), lower=-0.20, upper=0.20, newval=0), 2.5), std=3.5)',
    'hump(signed_power(tail(quantile(group_neutralize(zscore(ts_decay_linear(winsorize({x}, std=3), 15)), subindustry), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.0), hump=0.01)',
    # === Family 2: Dynamic Bucket Neutralization & Dual-Axis Control (bucket + densify + group_cartesian_product + nested group_rank) ===
    'signed_power(tail(quantile(ts_target_tvr_decay(group_neutralize(rank(winsorize(ts_zscore({x}, 126), std=3)), densify(bucket(rank(cap), range="0.2, 1, 0.2"))), lambda_min=0, lambda_max=0.9, target_tvr=0.08), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.0)',
    'signed_power(tail(quantile(group_neutralize(group_zscore(ts_decay_linear({x}, 12), group_cartesian_product(sector, densify(bucket(rank(cap), range="0.25, 1, 0.25")))), country), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.5)',
    'signed_power(tail(quantile(group_neutralize(group_rank(ts_decay_linear({x}, 10), densify(bucket(rank(ts_std_dev(returns, 22)), range="0.2, 1, 0.2"))), subindustry), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.0)',
    'signed_power(tail(quantile(group_rank(group_rank(ts_decay_linear({x}, 12), subindustry), country), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.5)',
    # === Family 3: Time-Series IR, Linear Trend Slope & Detrending Residual (ts_ir / ts_regression + ts_step) ===
    'signed_power(tail(quantile(group_neutralize(rank(winsorize(ts_ir({x}, 66), std=3)), subindustry), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.5)',
    'signed_power(tail(quantile(ts_target_tvr_decay(group_neutralize(rank(winsorize(ts_ir({x}, 252), std=3)), group_cartesian_product(country, industry)), lambda_min=0, lambda_max=0.9, target_tvr=0.07), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.0)',
    'signed_power(tail(quantile(group_neutralize(rank(winsorize(ts_regression({x}, ts_step(1), 66, lag=0, rettype=2), std=3)), subindustry), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.0)',
    'signed_power(tail(quantile(group_neutralize(rank(winsorize(ts_regression({x}, ts_step(1), 126, lag=0, rettype=0), std=3)), subindustry), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.0)',
    # === Family 4: Non-Decay Turnover Control & Phase-Preserving Filters (ts_target_tvr_hump / hump / ts_target_tvr_decay) ===
    'signed_power(tail(quantile(ts_target_tvr_hump(group_neutralize(rank(group_zscore(ts_rank({x}, 126), group_cartesian_product(country, industry))), subindustry), lambda_min=0, lambda_max=0.9, target_tvr=0.07), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.5)',
    'if_else(rank(adv20) > 0.35, signed_power(tail(quantile(ts_target_tvr_hump(vector_neut(group_neutralize(winsorize(ts_zscore({x}, 252), std=3), subindustry), rank(ts_std_dev(returns, 22))), lambda_min=0, lambda_max=0.9, target_tvr=0.08), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.5), 0)',
    'hump(signed_power(tail(quantile(group_neutralize(rank(group_zscore(ts_av_diff({x}, 66), country)), subindustry), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.5), hump=0.015)',
    'signed_power(quantile(ts_target_tvr_decay(group_neutralize(winsorize(group_zscore(ts_rank({x}, 126), group_cartesian_product(country, industry)), std=3), subindustry), lambda_min=0, lambda_max=0.9, target_tvr=0.08), driver="gaussian"), 2.0)',
    # === Family 5: Group-First Layer-Swapped Normalization & Event Jump (ts_quantile / group_zscore->ts_decay / last_diff_value) ===
    'signed_power(tail(group_neutralize(ts_quantile(group_neutralize({x}, industry), 126, driver="gaussian"), subindustry), lower=-0.25, upper=0.25, newval=0), 2.0)',
    'signed_power(tail(quantile(group_neutralize(rank(ts_decay_linear(group_zscore({x}, subindustry), 15)), country), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.5)',
    'signed_power(tail(quantile(group_neutralize(rank(winsorize(group_zscore(subtract({x}, last_diff_value({x}, 252)), industry), std=3)), subindustry), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.5)',
    'signed_power(tail(quantile(group_neutralize(rank(group_zscore(ts_decay_linear(ts_delta({x}, 66), 15), group_cartesian_product(country, industry))), subindustry), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.5)',
    # === Family 6: Price/Volume/Cap Orthogonalization & Regression Residual (ts_regression / double vector_neut / cap-ratio / vol-norm) ===
    'signed_power(tail(quantile(group_neutralize(rank(winsorize(ts_regression(ts_zscore({x}, 126), ts_zscore(returns, 126), 126, lag=0, rettype=0), std=3)), subindustry), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.0)',
    'signed_power(tail(quantile(vector_neut(vector_neut(group_neutralize(rank(winsorize(ts_zscore({x}, 252), std=3)), subindustry), rank(cap)), rank(ts_std_dev(returns, 22))), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.5)',
    'signed_power(tail(quantile(group_neutralize(rank(winsorize(group_zscore(divide(ts_decay_linear({x}, 10), max(cap, 1)), industry), std=3)), subindustry), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.5)',
    'signed_power(tail(quantile(group_neutralize(divide(winsorize(ts_zscore({x}, 66), std=3), max(ts_std_dev(returns, 22), 0.005)), subindustry), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.0)',
    # === Family 7: Group Dispersion, Dual-Window Spread & Liquidity/Size Gating ===
    'signed_power(tail(quantile(group_neutralize(divide(group_neutralize(ts_decay_linear({x}, 10), industry), max(group_std_dev(ts_decay_linear({x}, 10), industry), 0.0001)), country), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.5)',
    'signed_power(tail(quantile(group_neutralize(subtract(rank(ts_mean({x}, 22)), rank(ts_mean({x}, 126))), subindustry), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.0)',
    'if_else(rank(adv20) > 0.40, signed_power(tail(quantile(group_neutralize(rank(group_zscore(ts_decay_linear({x}, 10), group_cartesian_product(country, industry))), subindustry), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.5), 0)',
    'if_else(rank(cap) > 0.30, signed_power(tail(quantile(ts_target_tvr_decay(vector_neut(group_neutralize(winsorize(ts_zscore({x}, 120), std=3), subindustry), rank(ts_std_dev(returns, 66))), lambda_min=0, lambda_max=0.9, target_tvr=0.08), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.0), 0)',
)

PAIR_TEMPLATES = (
    # 1. Tiger Dual-Field Regression Residual (rettype=0)
    'signed_power(tail(quantile(group_neutralize(ts_regression(rank({a}), rank({b}), 66, lag=0, rettype=0), group_cartesian_product(country, industry)), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.0)',
    # 2. Tiger Dual-Field Regression Residual Volatility (rettype=6)
    'signed_power(tail(quantile(group_neutralize(ts_regression(ts_zscore({a}, 120), ts_zscore({b}, 120), 120, lag=0, rettype=6), subindustry), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.0)',
    # 3. Tiger Lag-5 Regression Slope Beta (rettype=2)
    'signed_power(tail(quantile(group_neutralize(ts_regression(ts_zscore({a}, 120), ts_zscore({b}, 120), 120, lag=5, rettype=2), subindustry), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.0)',
    # 4. Cross-Sectional Geometric Orthogonalization (vector_neut)
    'signed_power(tail(quantile(ts_target_tvr_decay(vector_neut(group_neutralize(group_zscore(ts_decay_linear({a}, 10), industry), subindustry), rank(ts_decay_linear({b}, 10))), lambda_min=0, lambda_max=0.9, target_tvr=0.08), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.5)',
    # 5. Dual-Branch Min Confirmation (Admin WL13229 / no + or *)
    'signed_power(tail(quantile(group_neutralize(min(rank(group_zscore(ts_decay_linear({a}, 10), country)), rank(group_zscore(ts_decay_linear({b}, 10), country))), subindustry), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.5)',
    # 6. Dual-Branch Max Confirmation (Wang Ge)
    'signed_power(tail(quantile(group_neutralize(max(rank(group_zscore(ts_decay_linear({a}, 10), country)), rank(group_zscore(ts_decay_linear({b}, 10), country))), subindustry), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.5)',
    # 7. Dual-Field Cross-Sectional Spread (subtract + ts_target_tvr_hump)
    'signed_power(tail(quantile(ts_target_tvr_hump(group_neutralize(subtract(group_zscore(ts_decay_linear({a}, 12), industry), group_zscore(ts_decay_linear({b}, 12), industry)), subindustry), lambda_min=0, lambda_max=0.9, target_tvr=0.08), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.5)',
    # 8. Dual-Field Dynamic Bucket Neutralization (neutralize A inside quantile buckets of B)
    'signed_power(tail(quantile(ts_target_tvr_decay(group_neutralize(group_zscore(ts_decay_linear({a}, 10), subindustry), densify(bucket(rank({b}), range="0.2, 1, 0.2"))), lambda_min=0, lambda_max=0.9, target_tvr=0.08), driver="gaussian"), lower=-0.25, upper=0.25, newval=0), 2.5)',
)
DEFAULT_SETTINGS = {
    "region": "ALL",
    "universe": "SMALL",
    "delay": 1,
    "decay": 12,
    "neutralization": "STATISTICAL",
    "truncation": 0.10,
    "maxTrade": "OFF",
    "maxPosition": "OFF",
    "simulationMode": "FULL",
    "visualization": False,
}
NOISE_SUBSTRINGS = (
    "_id",
    "cusip",
    "sedol",
    "isin",
    "ticker",
    "currency",
    "curcd",
    "ibes_id",
    "_flag",
    "flag_",
    "exrate",
    "usdtorep",
    "fxrate",
    "_bbid",
    "bbid_",
    "_name",
    "_code",
    "update_",
    "indcode",
    "dummy",
    "fiscal",
    "period_end",
    "_time",
    "receivetime",
    "timestamp",
    "_date",
    "_status",
    "status_",
    "_indicator",
    "indicator_",
    "word_count",
    "char_count",
    "words_count",
    "character_count",
    "_utc",
    "meeting_date",
    "report_time",
    "similarity_days",
)
NOISE_PREFIXES = (
    "is_",
    "has_",
    "fx_",
    "ric_",
    "bbid_",
    "time_",
    "date_",
    "status_",
    "indicator_",
)
MAPPING_DESC_MARKERS = (
    "mapping between reuters instrument codes",
    "bloomberg identifiers",
)


def is_noise_field_id(field_id: str) -> bool:
    """Return True for identifier, flag, timestamp, date, status, or FX metadata fields."""
    low = str(field_id or "").strip().lower()
    if not low:
        return True
    if low in ("ric", "bbid") or low.endswith(("_id", "_ric", "_flag", "flag", "_time", "_date", "_status", "_indicator", "_utc")):
        return True
    if low.startswith(NOISE_PREFIXES) or any(tok in low for tok in NOISE_SUBSTRINGS):
        return True
    return False


def _is_usable_field(
    item: dict[str, Any],
    *,
    min_coverage: float = 0.60,
    trap_patterns: tuple[re.Pattern[str], ...] = (),
    field_priors: dict[str, dict[str, Any]] | None = None,
) -> bool:
    fid = str(item.get("id") or "").strip()
    if not fid or item.get("type") not in ("MATRIX", "VECTOR"):
        return False
    if is_noise_field_id(fid):
        return False
    if any(pat.search(fid) for pat in trap_patterns):
        return False
    desc = str(item.get("description") or "").lower()
    if desc and any(marker in desc for marker in MAPPING_DESC_MARKERS):
        return False
    if field_priors and (field_priors.get(fid) or {}).get("reject"):
        return False
    cov = float(item.get("coverage") or 0.0)
    return cov >= float(min_coverage)


def _parse_retry_after(headers: Any, default: float = 2.0) -> float:
    raw = headers.get("Retry-After") or headers.get("retry-after") if headers else None
    try:
        val = float(raw)
        if val > 0:
            return min(val, 60.0)
    except (TypeError, ValueError):
        pass
    return default


CORE_PV1_FIELDS = frozenset({
    "open",
    "high",
    "low",
    "close",
    "vwap",
    "volume",
    "returns",
    "cap",
    "adv20",
    "sharesout",
    "split",
    "dividend",
})


class _DataFieldsHttpError(RuntimeError):
    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = int(status_code)


def _get_data_fields_page(
    client: ArcBrainClient,
    params: dict[str, Any],
    *,
    sleep_fn: Any = time.sleep,
    max_retries: int = 5,
) -> tuple[list[dict[str, Any]], int | None]:
    """Fetch one /data-fields page; raise on exhausted transient/HTTP errors (never silently return [])."""
    last_status: int | None = None
    for attempt in range(max_retries + 1):
        try:
            resp = client.get("/data-fields", params=params, timeout=20)
        except Exception as exc:
            if attempt < max_retries:
                sleep_fn(min(30.0, 2.0 * (attempt + 1)))
                continue
            raise RuntimeError(f"GET /data-fields failed after {max_retries + 1} tries: {type(exc).__name__}") from exc
        last_status = int(resp.status_code)
        if resp.status_code == 200:
            try:
                payload = resp.json() or {}
            except ValueError as exc:
                if attempt < max_retries:
                    sleep_fn(min(30.0, 2.0 * (attempt + 1)))
                    continue
                raise RuntimeError(f"GET /data-fields invalid JSON after retries: {exc}") from exc
            results = list(payload.get("results") or [])
            raw_count = payload.get("count")
            count = int(raw_count) if isinstance(raw_count, int) and not isinstance(raw_count, bool) and raw_count >= 0 else None
            return results, count
        if resp.status_code in (429, 408, 500, 502, 503, 504) and attempt < max_retries:
            sleep_fn(_parse_retry_after(getattr(resp, "headers", None), default=min(30.0, 3.0 * (attempt + 1))))
            continue
        raise _DataFieldsHttpError(resp.status_code, f"GET /data-fields returned HTTP {resp.status_code} for params={params}")
    raise RuntimeError(f"GET /data-fields exhausted retries (last HTTP {last_status}) for params={params}")


def _get_data_fields(
    client: ArcBrainClient,
    params: dict[str, Any],
    *,
    sleep_fn: Any = time.sleep,
    max_retries: int = 5,
) -> list[dict[str, Any]]:
    results, _ = _get_data_fields_page(client, params, sleep_fn=sleep_fn, max_retries=max_retries)
    return results


def find_exact_field_in_region(
    client: ArcBrainClient,
    field_id: str,
    region: str,
    universe: str,
    *,
    dataset_hint: str | None = None,
    sleep_fn: Any = time.sleep,
    max_pages: int = 2,
) -> dict[str, Any] | None:
    """Relevance-sorted exact lookup of `field_id` in `(region, universe)`.

    Uses BRAIN's default relevance sort (NOT `order=-alphaCount`, which buries exact IDs
    behind fuzzy matches and triggers HTTP 400 at `offset>=100`). Checks `dataset.id` hint
    first, then falls back to relevance-sorted global search within BRAIN's valid offset
    window (`offset < 100`). Any exhausted 429/5xx/network/JSON error raises `RuntimeError`.
    """
    fid = str(field_id or "").strip()
    if not fid:
        return None
    hint = str(dataset_hint or "").strip() or ("pv1" if fid in CORE_PV1_FIELDS else "")
    query_plans: list[dict[str, Any]] = []
    if hint:
        query_plans.append({
            "dataset.id": hint,
            "search": fid,
            "delay": 1,
            "instrumentType": "EQUITY",
            "region": region,
            "universe": universe,
            "limit": 50,
        })
    query_plans.append({
        "search": fid,
        "delay": 1,
        "instrumentType": "EQUITY",
        "region": region,
        "universe": universe,
        "limit": 50,
    })

    # BRAIN /data-fields?search=... enforces offset < 100 (HTTP 400 at offset >= 100),
    # while relevance sort places exact ID matches in the first 1-2 pages.
    pages_limit = max(1, min(2, int(max_pages)))
    for plan_idx, base_params in enumerate(query_plans):
        has_next_plan = plan_idx + 1 < len(query_plans)
        offset = 0
        for _ in range(pages_limit):
            params = {**base_params, "offset": offset}
            try:
                results, total = _get_data_fields_page(client, params, sleep_fn=sleep_fn)
            except _DataFieldsHttpError as exc:
                if "dataset.id" in base_params and has_next_plan and exc.status_code in (400, 404):
                    break
                raise
            for item in results:
                if str(item.get("id") or "") == fid:
                    return item
            if len(results) < 50 or (total is not None and offset + len(results) >= total):
                break
            offset += 50
    return None


def _verify_exact_regions(
    client: ArcBrainClient,
    dataset_id: str,
    field_id: str,
    pool: dict[str, str],
    initial_coverages: dict[str, float],
    *,
    sleep_fn: Any = time.sleep,
) -> dict[str, float]:
    """Ensure every region in `pool` where `field_id` exists is recorded before submission."""
    verified = dict(initial_coverages)
    for region, universe in pool.items():
        if region in verified:
            continue
        item = find_exact_field_in_region(
            client,
            field_id,
            region,
            universe,
            dataset_hint=dataset_id,
            sleep_fn=sleep_fn,
        )
        if item is not None:
            verified[region] = float(item.get("coverage") or 0.0)
    return verified


def query_daily_activity(client: ArcBrainClient, ny_day: str) -> int:
    """Read current NY-day simulation activity count; returns 0 if today has no row yet."""
    prev_day = (datetime.strptime(ny_day, "%Y-%m-%d").date() - timedelta(days=1)).isoformat()
    resp = client.get(
        "/users/self/activities/simulations",
        params={"date>": prev_day},
        timeout=20,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"Failed to query daily activities: HTTP {resp.status_code}")
    payload = resp.json()
    records = ((payload.get("records") or {}).get("records") if isinstance(payload, dict) else None) or []
    matches = [row[1] for row in records if isinstance(row, list) and len(row) == 2 and row[0] == ny_day]
    if not matches:
        return 0
    if len(matches) != 1 or type(matches[0]) is not int or matches[0] < 0:
        raise RuntimeError(f"Unexpected activity payload for {ny_day}")
    return matches[0]


def fetch_dataset_verified_fields(
    client: ArcBrainClient,
    ds: str,
    pool: dict[str, str],
    *,
    universe: str = "SMALL",
    trap_patterns: tuple[re.Pattern[str], ...] = (),
    field_priors: dict[str, dict[str, Any]] | None = None,
    excluded_ds: frozenset[str] | set[str] = frozenset(),
    glb_basis: str = "active_theme",
    max_verified_per_dataset: int = 1,
    field_cache: dict[str, list[dict[str, Any]]] | None = None,
    force_refresh: bool = False,
    sleep_fn: Any = time.sleep,
) -> list[dict[str, Any]]:
    """Query, rank, and exact-verify top multi-region fields for one dataset (with optional cache)."""
    cache_key = f"{universe}:{ds}"
    if field_cache is not None and not force_refresh and cache_key in field_cache:
        cached = field_cache[cache_key]
        out: list[dict[str, Any]] = []
        for ent in cached:
            regs = sorted(ent.get("coverages") or {})
            if len(regs) >= 2 and (glb_basis in ("active_theme", "user_request") or "GLB" not in regs):
                out.append(ent)
        return out

    by_field: dict[str, dict[str, Any]] = {}
    pages_per_region = 2 if int(max_verified_per_dataset) > 15 else 1
    for region, reg_universe in pool.items():
        for page_idx in range(pages_per_region):
            results = _get_data_fields(
                client,
                {
                    "dataset.id": ds,
                    "delay": 1,
                    "instrumentType": "EQUITY",
                    "region": region,
                    "universe": reg_universe,
                    "order": "-alphaCount",
                    "limit": 50,
                    "offset": page_idx * 50,
                },
                sleep_fn=sleep_fn,
            )
            for item in results:
                if not _is_usable_field(
                    item,
                    min_coverage=0.50,
                    trap_patterns=trap_patterns,
                    field_priors=field_priors,
                ):
                    continue
                fid = str(item["id"])
                cat = str((item.get("category") or {}).get("id") or "").strip()
                real_ds = str((item.get("dataset") or {}).get("id") or ds).strip()
                if not cat or real_ds in excluded_ds:
                    continue
                ent = by_field.setdefault(
                    fid,
                    {
                        "id": fid,
                        "dataset": real_ds,
                        "category": cat,
                        "type": item["type"],
                        "coverages": {},
                        "alpha_counts": {},
                    },
                )
                ent["coverages"][region] = float(item.get("coverage") or 0.0)
                ent["alpha_counts"][region] = int(item.get("alphaCount") or 0)
            if len(results) < 50:
                break

    def _rank_key(ent: dict[str, Any]) -> tuple[Any, ...]:
        fp = (field_priors or {}).get(ent["id"]) or {}
        tier_score = {"T1": 3, "T2": 2}.get(str(fp.get("best_tier") or ""), 1)
        wds_sh = float(fp.get("avg_sharpe") or 0.0)
        max_alpha_count = max(ent["alpha_counts"].values()) if ent["alpha_counts"] else 0
        has_usa = 1 if "USA" in ent["coverages"] else 0
        return (
            tier_score,
            len(ent["coverages"]),
            has_usa,
            round(wds_sh, 4),
            min(max_alpha_count, 200),
            min(ent["coverages"].values()),
            sum(ent["coverages"].values()),
            ent["id"],
        )

    ranked = sorted(
        (e for e in by_field.values() if len(e["coverages"]) >= 2),
        key=_rank_key,
        reverse=True,
    )

    verified_list: list[dict[str, Any]] = []
    for ent in ranked:
        verified_covs = _verify_exact_regions(
            client,
            ent["dataset"],
            ent["id"],
            pool,
            ent["coverages"],
            sleep_fn=sleep_fn,
        )
        regs = sorted(verified_covs)
        if len(regs) < 2 or min(verified_covs.values()) < 0.50:
            continue
        if glb_basis not in ("active_theme", "user_request") and "GLB" in regs:
            continue
        verified_list.append({**ent, "coverages": verified_covs})
        if len(verified_list) >= max(1, int(max_verified_per_dataset)):
            break

    if field_cache is not None:
        field_cache[cache_key] = verified_list
    return verified_list


def build_snapshot(
    client: ArcBrainClient,
    handoff: dict[str, Any],
    *,
    day_budget: int = 160,
    capacity: int = 32,
    daily_cap: int = 5000,
    daily_reserve: int = 200,
    glb_basis: str = "active_theme",
    datasets: tuple[str, ...] | None = None,
    wds_priors: dict[str, Any] | None = None,
    universe: str = "SMALL",
    neutralization: str = "STATISTICAL",
    decay: int = 10,
    max_trade: str = "OFF",
    use_wds_neut: bool = True,
    min_candidates: int = 16,
    max_candidates: int | None = 24,
    fields_per_dataset: int = 1,
    seed_by_field: bool = False,
    template_offset: int = 0,
    field_cache: dict[str, list[dict[str, Any]]] | None = None,
    excluded: list[str] | None = None,
    now_utc: datetime | None = None,
    sleep_fn: Any = time.sleep,
) -> dict[str, Any]:
    """Query BRAIN field metadata across ALL/<universe>/D1 and build a validated snapshot."""
    if universe not in POOLS:
        raise ValueError(f"Unknown ARC universe: {universe}")

    priors = wds_priors if wds_priors is not None else load_wds_arc_priors(None)
    excluded_ds = set(EXCLUDED_DATASETS) | set(priors.get("excluded_datasets") or [])
    dataset_meta: dict[str, dict[str, Any]] = dict(priors.get("dataset_meta") or {})
    field_priors: dict[str, dict[str, Any]] = dict(priors.get("field_priors") or {})
    trap_patterns = tuple(
        re.compile(pat, re.I)
        for pat in (priors.get("trap_field_patterns") or [])
    )

    if datasets is not None:
        dataset_order = tuple(datasets)
    elif priors.get("ranked_datasets"):
        dataset_order = tuple(priors["ranked_datasets"])
    else:
        dataset_order = DEFAULT_DATASETS

    now = now_utc or datetime.now(timezone.utc)
    ny_day = now.astimezone(NY_TZ).date().isoformat()
    activity_count = query_daily_activity(client, ny_day)
    remaining = max(0, int(daily_cap) - activity_count - int(daily_reserve))

    validator = ExprValidator()
    pool = POOLS[universe]
    fields_meta: dict[str, dict[str, Any]] = {}
    candidates_list: list[dict[str, Any]] = []
    cache_limit = max(3, int(fields_per_dataset)) if field_cache is not None else max(1, int(fields_per_dataset))

    base_settings = {
        **DEFAULT_SETTINGS,
        "universe": universe,
        "neutralization": str(neutralization).upper(),
        "decay": int(decay),
        "maxTrade": str(max_trade).upper(),
        "maxPosition": "OFF",
    }

    for ds in dataset_order:
        if max_candidates is not None and len(candidates_list) >= int(max_candidates):
            break
        if ds in excluded_ds:
            continue

        verified_entries = fetch_dataset_verified_fields(
            client,
            ds,
            pool,
            universe=universe,
            trap_patterns=trap_patterns,
            field_priors=field_priors,
            excluded_ds=excluded_ds,
            glb_basis=glb_basis,
            max_verified_per_dataset=cache_limit,
            field_cache=field_cache,
            sleep_fn=sleep_fn,
        )

        cand_settings = dict(base_settings)
        if use_wds_neut and ds in dataset_meta:
            rec_neut = str(dataset_meta[ds].get("recommended_all_neut") or "").upper()
            if rec_neut in ("STATISTICAL", "REVERSION_AND_MOMENTUM"):
                cand_settings["neutralization"] = rec_neut

        added_for_ds = 0
        for ent in verified_entries:
            if added_for_ds >= max(1, int(fields_per_dataset)):
                break
            if max_candidates is not None and len(candidates_list) >= int(max_candidates):
                break
            tpl = DEFAULT_TEMPLATES[(len(candidates_list) + int(template_offset)) % len(DEFAULT_TEMPLATES)]
            inner = wrap_field_inner(ent["id"], ent["type"], len(candidates_list) + int(template_offset))
            expr = tpl.format(x=inner)
            rep = validator.validate(expr, cand_settings)
            allowed_fids = {ent["id"]} | set(AUX_PV1_FIELD_META)
            if not (rep.valid and ent["id"] in rep.fields_used and set(rep.fields_used) <= allowed_fids):
                continue

            fid = ent["id"]
            fields_meta[fid] = {
                "dataset": ent["dataset"],
                "category": ent["category"],
                "regions": sorted(ent["coverages"]),
                "coverages": {k: round(v, 4) for k, v in sorted(ent["coverages"].items())},
                "type": ent["type"],
            }
            for aux_fid in rep.fields_used:
                if aux_fid in AUX_PV1_FIELD_META and aux_fid not in fields_meta:
                    fields_meta[aux_fid] = dict(AUX_PV1_FIELD_META[aux_fid])
            seed_name = f"{ent['dataset']}:{fid}" if seed_by_field else ent["dataset"]
            candidates_list.append({
                "seed": seed_name,
                "cluster": ent["dataset"],
                "type": "REGION_AGNOSTIC",
                "expression": expr,
                "settings": dict(cand_settings),
            })
            added_for_ds += 1

    snapshot = {
        "mode": "offline",
        "generated_at_utc": now.isoformat(),
        "ny_day": ny_day,
        "activity_count": activity_count,
        "handoff": handoff,
        "glb_basis": glb_basis,
        "day_budget": int(day_budget),
        "remaining": remaining,
        "capacity": int(capacity),
        "excluded": list(excluded or []),
        "fields": fields_meta,
        "candidates": candidates_list,
    }

    validated = validate_candidates(snapshot)
    if len(validated) < int(min_candidates):
        raise RuntimeError(
            f"Only found {len(validated)} validated multi-region candidates (< {min_candidates})"
        )
    return snapshot


def write_snapshot(snapshot: dict[str, Any], output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
    return output_path
