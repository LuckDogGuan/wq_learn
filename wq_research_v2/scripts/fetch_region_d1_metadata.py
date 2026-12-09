#!/usr/bin/env python3
"""Fetch real D1 field metadata snapshots from WorldQuant BRAIN API for JobOS rolling refill.

Read-only metadata collection via BrainAuthSession (/data-sets and /data-fields only).
Never calls /simulations, /check, /correlations, or /submit.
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
from wq_research_v2.multiday_queue import DEFAULT_REGION_ORDER, REGION_UNIVERSES, load_field_metadata

CATEGORY_PRIORITY = [
    "news",
    "sentiment",
    "earnings",
    "socialmedia",
    "macro",
    "institutions",
    "insiders",
    "imbalance",
    "analyst",
    "option",
    "model",
    "fundamental",
    "other",
    "risk",
    "pv",
]


def _get_json_with_retry(bs: BrainAuthSession, endpoint: str, *, timeout: int = 30, max_retries: int = 4) -> dict[str, Any]:
    for attempt in range(max_retries):
        resp = bs.request("GET", endpoint, timeout=timeout)
        if resp.status_code == 429:
            retry_after = float(resp.headers.get("Retry-After") or (4.0 * (attempt + 1)))
            time.sleep(min(max(retry_after, 2.0), 30.0))
            continue
        if resp.status_code >= 500:
            time.sleep(min(3.0 * (attempt + 1), 15.0))
            continue
        if resp.status_code != 200 or not (resp.text or "").strip():
            return {}
        return resp.json()
    return {}


def select_diverse_datasets(
    dataset_rows: list[dict[str, Any]],
    *,
    region: str,
    screener: FieldScreener | None = None,
    max_datasets: int = 36,
    min_dataset_coverage: float = 0.60,
) -> list[dict[str, Any]]:
    """Select balanced, non-blacklisted, high-value D1 datasets across categories."""
    screener = screener or FieldScreener()
    by_category: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in dataset_rows:
        ds_id = str(row.get("id") or "").strip()
        if not ds_id:
            continue
        if screener.is_dataset_blacklisted(region, ds_id)[0]:
            continue
        field_count = int(row.get("fieldCount") or 0)
        coverage = float(row.get("coverage") or 0.0)
        if field_count < 2 or coverage < min_dataset_coverage:
            continue
        cat_id = str(((row.get("category") or {}).get("id")) or "").strip().lower()
        if not cat_id:
            continue
        by_category[cat_id].append(row)

    for rows in by_category.values():
        rows.sort(
            key=lambda r: (
                -float(r.get("pyramidMultiplier") or 0.0),
                -float(r.get("valueScore") or 0.0),
                -float(r.get("coverage") or 0.0),
                -int(r.get("fieldCount") or 0),
                str(r.get("id") or ""),
            )
        )

    ordered_cats = [c for c in CATEGORY_PRIORITY if c in by_category]
    ordered_cats.extend(sorted(c for c in by_category if c not in ordered_cats))

    selected: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    round_idx = 0
    while len(selected) < max_datasets:
        progressed = False
        for cat in ordered_cats:
            rows = by_category[cat]
            if round_idx < len(rows):
                row = rows[round_idx]
                ds_id = str(row["id"])
                if ds_id not in seen_ids:
                    seen_ids.add(ds_id)
                    selected.append(row)
                    progressed = True
                    if len(selected) >= max_datasets:
                        break
        if not progressed:
            break
        round_idx += 1
    return selected


def discover_region_datasets(bs: BrainAuthSession, region: str, universe: str, *, max_offset: int = 800) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for offset in range(0, max_offset, 50):
        ep = (
            f"/data-sets?instrumentType=EQUITY&region={region}&universe={universe}"
            f"&delay=1&limit=50&offset={offset}"
        )
        payload = _get_json_with_retry(bs, ep)
        page = payload.get("results") or []
        if not page:
            break
        rows.extend(page)
        if len(page) < 50:
            break
        time.sleep(0.25)
    return rows


def fetch_fields_for_datasets(
    bs: BrainAuthSession,
    datasets: list[dict[str, Any]],
    *,
    region: str,
    universe: str,
    max_pages_per_dataset: int = 3,
    min_eligible_target: int = 320,
    screener: FieldScreener | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    screener = screener or FieldScreener()
    seen_field_ids: set[str] = set()
    collected: list[dict[str, Any]] = []
    eligible_count = 0
    eligible_datasets: set[str] = set()
    eligible_categories: Counter[str] = Counter()

    for idx, ds in enumerate(datasets, start=1):
        ds_id = str(ds["id"])
        for page_idx in range(max_pages_per_dataset):
            offset = page_idx * 50
            ep = (
                f"/data-fields?instrumentType=EQUITY&region={region}&universe={universe}"
                f"&delay=1&dataset.id={ds_id}&limit=50&offset={offset}"
            )
            payload = _get_json_with_retry(bs, ep)
            page = payload.get("results") or []
            if not page:
                break
            for row in page:
                fid = str(row.get("id") or "").strip()
                if not fid or fid in seen_field_ids:
                    continue
                if row.get("delay") != 1 or row.get("region") != region or row.get("universe") != universe:
                    continue
                if str(row.get("type") or "").upper() not in {"MATRIX", "VECTOR"}:
                    continue
                seen_field_ids.add(fid)
                collected.append(row)
                cov = float(row.get("coverage") or 0.0)
                dcov = float(row.get("dateCoverage") or 0.0)
                cat_id = str(((row.get("category") or {}).get("id")) or "").strip().lower()
                if cov >= 0.75 and dcov >= 0.60 and cat_id and not screener.is_dataset_blacklisted(region, ds_id)[0]:
                    eligible_count += 1
                    eligible_datasets.add(ds_id)
                    eligible_categories[cat_id] += 1
            if len(page) < 50:
                break
            time.sleep(0.2)
        time.sleep(0.15)
        if eligible_count >= min_eligible_target and len(eligible_datasets) >= 12 and len(eligible_categories) >= 5 and idx >= 18:
            break

    stats = {
        "region": region,
        "universe": universe,
        "delay": 1,
        "datasets_queried": min(idx, len(datasets)) if datasets else 0,
        "raw_fields_collected": len(collected),
        "eligible_fields_cov75_dcov60": eligible_count,
        "eligible_datasets": len(eligible_datasets),
        "eligible_by_category": dict(eligible_categories.most_common()),
    }
    return collected, stats


def write_region_metadata_snapshot(
    out_root: Path,
    *,
    region: str,
    universe: str,
    fields: list[dict[str, Any]],
    source: str,
) -> tuple[Path, int]:
    meta_dir = out_root / "metadata"
    meta_dir.mkdir(parents=True, exist_ok=True)
    path = meta_dir / f"{region}.json"
    tmp = path.with_suffix(".tmp")
    payload = {
        "region": region,
        "universe": universe,
        "delay": 1,
        "source": source,
        "fields": fields,
    }
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)
    validated = load_field_metadata(out_root, region, universe)
    return path, len(validated)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--regions", default="USA,GLB,GBR,IND,ASI", help="Comma-separated regions in priority order")
    parser.add_argument("--out-root", type=Path, default=REPO_ROOT / "data" / "job_os")
    parser.add_argument("--max-datasets", type=int, default=36)
    parser.add_argument("--max-pages-per-dataset", type=int, default=3)
    parser.add_argument("--min-eligible-target", type=int, default=360)
    parser.add_argument("--summary-out", type=Path, default=None)
    args = parser.parse_args(argv)

    regions = [r.strip().upper() for r in args.regions.split(",") if r.strip()]
    for r in regions:
        if r not in REGION_UNIVERSES:
            parser.error(f"Unsupported region {r!r}; expected subset of {DEFAULT_REGION_ORDER}")

    bs = BrainAuthSession()
    bs.authenticate()
    screener = FieldScreener()
    date_tag = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    summaries: list[dict[str, Any]] = []

    for region in regions:
        universe = REGION_UNIVERSES[region]
        print(f"[{region}/{universe}] Discovering D1 datasets...", flush=True)
        all_ds = discover_region_datasets(bs, region, universe)
        chosen = select_diverse_datasets(all_ds, region=region, screener=screener, max_datasets=args.max_datasets)
        print(
            f"[{region}/{universe}] Discovered {len(all_ds)} datasets, selected {len(chosen)} diverse datasets",
            flush=True,
        )
        fields, stats = fetch_fields_for_datasets(
            bs,
            chosen,
            region=region,
            universe=universe,
            max_pages_per_dataset=args.max_pages_per_dataset,
            min_eligible_target=args.min_eligible_target,
            screener=screener,
        )
        source = f"BRAIN data-fields {region}/{universe}/D1 export {date_tag} via BrainAuthSession"
        out_path, validated_count = write_region_metadata_snapshot(
            args.out_root,
            region=region,
            universe=universe,
            fields=fields,
            source=source,
        )
        stats["total_datasets_discovered"] = len(all_ds)
        stats["selected_datasets"] = len(chosen)
        stats["validated_metadata_fields"] = validated_count
        stats["snapshot_path"] = str(out_path)
        stats["source"] = source
        summaries.append(stats)
        print(
            f"[{region}/{universe}] Saved {validated_count} validated fields "
            f"(eligible={stats['eligible_fields_cov75_dcov60']}, cats={len(stats['eligible_by_category'])}) -> {out_path}",
            flush=True,
        )

    summary_path = args.summary_out or (args.out_root / "metadata" / f"fetch_summary_{date_tag.replace('-', '')}.json")
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "regions": summaries,
    }
    summary_path.write_text(json.dumps(summary_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Summary written -> {summary_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
