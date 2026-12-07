#!/usr/bin/env python3
"""Fetch GLB / TOPDIV3000 / D1 Theme fields (official theme=true 3x + 10 approved datasets).

Read-only metadata collection via BrainAuthSession (/data-fields only).
Excludes techindi_model (official announcement) and finnews_nlp_scores (<46.2% coverage, observation pool).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "wq_research_v2" / "src"))

from wq_research_v2.auth_session import BrainAuthSession
from wq_research_v2.field_screener import FieldScreener
from wq_research_v2.multiday_queue import load_field_metadata

REGION = "GLB"
UNIVERSE = "TOPDIV3000"
EXCLUDED_DATASETS = {"techindi_model", "finnews_nlp_scores"}

# Ordered by user recommendation & expected merged multiplier (1 + (theme-1) + (pyramid-1))
APPROVED_DATASETS = (
    "analyst10",        # Top-5 rec · Analyst · Pyramid 1.4x -> 2.4x / 3.4x
    "news36",           # Top-5 rec · News    · Pyramid 1.3x -> 2.3x / 3.3x
    "model307",         # Top-5 rec · Model   · Pyramid 1.3x -> 2.3x / 3.3x
    "other327",         # Top-5 rec · Other   · Pyramid 1.2x -> 2.2x / 3.2x
    "other546",         # Top-5 rec · Other   · Pyramid 1.2x -> 2.2x / 3.2x
    "fundamental44",    # Control   · Fund    · Pyramid 1.4x -> 2.4x / 3.4x
    "model140",         # Baseline  · Model   · Pyramid 1.3x -> 2.3x / 3.3x
    "model170",         # Baseline  · Model   · Pyramid 1.3x -> 2.3x / 3.3x
    "other635",         # Baseline  · Other   · Pyramid 1.2x -> 2.2x / 3.2x
    "stock_cluster_dl", # Baseline  · Other   · Pyramid 1.2x -> 2.2x / 3.2x
)

ANCHOR_FIELDS = (
    "anl10_cpsfy2_pred_surps_v1_6286",
    "mws36_sentiment_positive_confidence",
    "mdl307_sales_pct_eu_30",
    "oth327_sirc_sl",
    "oth546_busnet_strength",
    "fnd44_working_capital_accruals",
    "mdl140_qes_sinc_neut",
    "mdl140_qes_sinc_comp",
    "recent_earnings_momentum_score",
    "price_position_within_annual_range",
    "headline_sentiment_score",
    "principal_component_features_12",
)


def _get_json(bs: BrainAuthSession, endpoint: str, *, max_retries: int = 4) -> dict[str, Any]:
    for attempt in range(max_retries):
        resp = bs.request("GET", endpoint, timeout=30)
        if resp.status_code == 429:
            wait = float(resp.headers.get("Retry-After") or (4.0 * (attempt + 1)))
            time.sleep(min(max(wait, 2.0), 30.0))
            continue
        if resp.status_code >= 500:
            time.sleep(min(3.0 * (attempt + 1), 15.0))
            continue
        if resp.status_code != 200 or not (resp.text or "").strip():
            return {}
        return resp.json()
    return {}


def compute_expected_merged_multiplier(row: dict[str, Any]) -> float:
    """Merged multiplier: 1 + (theme_mult - 1) + (pyramid_mult - 1)."""
    official_3x = bool(row.get("officialTheme3x") or row.get("themes"))
    theme_mult = 3.0 if official_3x else 2.0
    pyr = float(row.get("pyramidMultiplier") or 1.0)
    return round(1.0 + max(0.0, theme_mult - 1.0) + max(0.0, pyr - 1.0), 3)


def filter_and_enrich_theme_rows(
    raw_rows: list[dict[str, Any]],
    *,
    official_3x_ids: set[str],
    screener: FieldScreener | None = None,
    min_coverage: float = 0.75,
    min_date_coverage: float = 0.60,
) -> list[dict[str, Any]]:
    screener = screener or FieldScreener()
    by_id: dict[str, dict[str, Any]] = {}
    for row in raw_rows:
        fid = str(row.get("id") or "").strip()
        if not fid:
            continue
        if (row.get("region"), row.get("universe"), row.get("delay")) != (REGION, UNIVERSE, 1):
            continue
        if str(row.get("type") or "").upper() not in {"MATRIX", "VECTOR"}:
            continue
        ds_id = str(((row.get("dataset") or {}).get("id")) or row.get("dataset_id") or "").strip()
        cat_id = str(((row.get("category") or {}).get("id")) or row.get("category_id") or "").strip().lower()
        if not ds_id or not cat_id or ds_id in EXCLUDED_DATASETS:
            continue
        if screener.is_dataset_blacklisted(REGION, ds_id)[0] or screener.is_trap_field(fid):
            continue
        cov = float(row.get("coverage") or 0.0)
        dcov = float(row.get("dateCoverage") or 0.0)
        if cov < min_coverage or dcov < min_date_coverage:
            continue
        enriched = dict(row)
        enriched["officialTheme3x"] = bool(fid in official_3x_ids or row.get("officialTheme3x") or row.get("themes"))
        enriched["expectedMergedMultiplier"] = compute_expected_merged_multiplier(enriched)
        enriched["isUserAnchor"] = fid in ANCHOR_FIELDS
        prev = by_id.get(fid)
        if prev is None or (enriched["officialTheme3x"] and not prev.get("officialTheme3x")):
            by_id[fid] = enriched

    anchor_rank = {fid: idx for idx, fid in enumerate(ANCHOR_FIELDS)}
    ds_rank = {ds: idx for idx, ds in enumerate(APPROVED_DATASETS)}

    def _sort_key(r: dict[str, Any]) -> tuple[Any, ...]:
        fid = str(r["id"])
        ds_id = str(((r.get("dataset") or {}).get("id")) or r.get("dataset_id") or "")
        return (
            0 if fid in anchor_rank else 1,
            anchor_rank.get(fid, 999),
            -float(r.get("expectedMergedMultiplier") or 0.0),
            0 if r.get("officialTheme3x") else 1,
            ds_rank.get(ds_id, 500),
            int(r.get("alphaCount") or 0),
            -float(r.get("coverage") or 0.0),
            fid,
        )

    return sorted(by_id.values(), key=_sort_key)


def fetch_glb_topdiv_theme_fields(
    bs: BrainAuthSession,
    *,
    max_pages_per_approved_ds: int = 5,
    max_global_theme_pages: int = 16,
    max_extra_theme_per_ds: int = 24,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    raw_rows: list[dict[str, Any]] = []
    official_3x_ids: set[str] = set()

    # 1) Fetch all 10 user-approved datasets (both full D1 fields and theme=true check per dataset)
    for ds_id in APPROVED_DATASETS:
        tp = _get_json(
            bs,
            f"/data-fields?instrumentType=EQUITY&region={REGION}&universe={UNIVERSE}"
            f"&delay=1&dataset.id={ds_id}&theme=true&limit=50&offset=0",
        )
        for row in tp.get("results") or []:
            fid = str(row.get("id") or "").strip()
            if fid:
                official_3x_ids.add(fid)
                raw_rows.append(row)
        time.sleep(0.15)

        for page_idx in range(max_pages_per_approved_ds):
            offset = page_idx * 50
            payload = _get_json(
                bs,
                f"/data-fields?instrumentType=EQUITY&region={REGION}&universe={UNIVERSE}"
                f"&delay=1&dataset.id={ds_id}&limit=50&offset={offset}",
            )
            page = payload.get("results") or []
            if not page:
                break
            raw_rows.extend(page)
            if len(page) < 50:
                break
            time.sleep(0.18)

    # 2) Discover high-coverage official theme=true (3x) fields globally on GLB/TOPDIV3000/D1
    extra_per_ds: Counter[str] = Counter()
    global_theme_total = 0
    for page_idx in range(max_global_theme_pages):
        offset = page_idx * 50
        payload = _get_json(
            bs,
            f"/data-fields?instrumentType=EQUITY&region={REGION}&universe={UNIVERSE}"
            f"&delay=1&theme=true&limit=50&offset={offset}",
        )
        if page_idx == 0:
            global_theme_total = int(payload.get("count") or 0)
        page = payload.get("results") or []
        if not page:
            break
        for row in page:
            fid = str(row.get("id") or "").strip()
            ds_id = str(((row.get("dataset") or {}).get("id")) or "").strip()
            if not fid or not ds_id or ds_id in EXCLUDED_DATASETS:
                continue
            cov = float(row.get("coverage") or 0.0)
            dcov = float(row.get("dateCoverage") or 0.0)
            if cov < 0.75 or dcov < 0.60:
                continue
            if ds_id not in APPROVED_DATASETS and extra_per_ds[ds_id] >= max_extra_theme_per_ds:
                continue
            extra_per_ds[ds_id] += 1
            official_3x_ids.add(fid)
            raw_rows.append(row)
        if len(page) < 50:
            break
        time.sleep(0.2)

    enriched = filter_and_enrich_theme_rows(raw_rows, official_3x_ids=official_3x_ids)
    by_ds: Counter[str] = Counter()
    by_cat: Counter[str] = Counter()
    by_mult: Counter[str] = Counter()
    official_3x_kept = 0
    anchors_found = []
    for r in enriched:
        ds_id = str(((r.get("dataset") or {}).get("id")) or r.get("dataset_id") or "")
        cat_id = str(((r.get("category") or {}).get("id")) or r.get("category_id") or "").lower()
        by_ds[ds_id] += 1
        by_cat[cat_id] += 1
        by_mult[f"{r['expectedMergedMultiplier']:.1f}x"] += 1
        if r.get("officialTheme3x"):
            official_3x_kept += 1
        if r.get("isUserAnchor"):
            anchors_found.append(r["id"])

    summary = {
        "region": REGION,
        "universe": UNIVERSE,
        "delay": 1,
        "global_theme_api_count": global_theme_total,
        "eligible_fields_total": len(enriched),
        "official_theme_3x_eligible_fields": official_3x_kept,
        "anchors_verified": anchors_found,
        "by_expected_merged_multiplier": dict(sorted(by_mult.items(), reverse=True)),
        "by_dataset": dict(by_ds.most_common()),
        "by_category": dict(by_cat.most_common()),
        "excluded_datasets": sorted(EXCLUDED_DATASETS),
    }
    return enriched, summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-root", type=Path, default=REPO_ROOT / "data" / "job_os")
    parser.add_argument("--max-pages-per-approved-ds", type=int, default=5)
    parser.add_argument("--max-global-theme-pages", type=int, default=16)
    args = parser.parse_args(argv)

    bs = BrainAuthSession()
    bs.authenticate()
    try:
        fields, summary = fetch_glb_topdiv_theme_fields(
            bs,
            max_pages_per_approved_ds=args.max_pages_per_approved_ds,
            max_global_theme_pages=args.max_global_theme_pages,
        )
    finally:
        bs.close()

    date_tag = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    meta_dir = args.out_root / "metadata"
    meta_dir.mkdir(parents=True, exist_ok=True)
    out_path = meta_dir / f"{REGION}-{UNIVERSE}.json"
    source = (
        f"BRAIN /data-fields GLB/TOPDIV3000/D1 (10 approved datasets + official theme=true 3x filter) "
        f"export {date_tag}"
    )
    tmp = out_path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(
            {"region": REGION, "universe": UNIVERSE, "delay": 1, "source": source, "fields": fields},
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    tmp.replace(out_path)
    validated = load_field_metadata(args.out_root, REGION, UNIVERSE)
    summary["validated_metadata_fields"] = len(validated)
    summary["snapshot_path"] = str(out_path)
    summary_path = meta_dir / f"glb_topdiv3000_theme_summary_{date_tag.replace('-', '')}.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    return 0 if validated else 1


if __name__ == "__main__":
    raise SystemExit(main())
