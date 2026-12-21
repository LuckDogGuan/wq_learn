"""Read-only full SPC API snapshot collector for repeatable local tracking."""
from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import requests

from legacy_core.pipelines.spc.maintain_spc import (
    BASE,
    PATH,
    Client,
    base_strategy_name,
    parse_model_catalog,
    save,
)
from legacy_core.pipelines.spc.segments import audit_portfolio_scoring


def now_bjt() -> str:
    return datetime.now(timezone(timedelta(hours=8))).isoformat()


def _safe_json(response) -> Any:
    try:
        return response.json()
    except ValueError:
        return {"non_json": True, "text": response.text[:500]}


def _fetch_paginated(
    session,
    url: str,
    params: dict[str, Any] | None = None,
    *,
    retries: int = 3,
    retry_delay_sec: float = 10.0,
) -> tuple[int, list[dict]]:
    rows: list[dict] = []
    offset = 0
    count: int | None = None
    base_params = dict(params or {})
    base_params.setdefault("limit", 100)
    while True:
        page_params = {**base_params, "offset": offset}
        resp = None
        last_exc: Exception | None = None
        for attempt in range(1, max(1, retries) + 1):
            try:
                resp = session.get(url, params=page_params, timeout=45)
                if resp.status_code == 200:
                    last_exc = None
                    break
                if resp.status_code in (429, 500, 502, 503, 504) and attempt < retries:
                    time.sleep(retry_delay_sec)
                    continue
                raise RuntimeError(f"GET {url} failed with HTTP {resp.status_code} at offset={offset}")
            except requests.RequestException as exc:
                last_exc = exc
                if attempt < retries:
                    time.sleep(retry_delay_sec)
                    continue
                raise RuntimeError(f"GET {url} network error at offset={offset}: {type(exc).__name__}") from None
        if last_exc is not None or resp is None:
            raise RuntimeError(f"GET {url} failed at offset={offset}")
        body = resp.json()
        if count is None:
            count = int(body.get("count", 0))
        batch = body.get("results") or []
        rows.extend(batch)
        if not body.get("next") or not batch:
            break
        offset += len(batch)
    return (count if count is not None else len(rows)), rows


def summarize_submissions(
    submissions: list[dict],
    *,
    weight_histories: dict[str, dict] | None = None,
    prev_weighted_ids: set[str] | None = None,
    prev_failed_ids: set[str] | None = None,
    observed_at_bjt: str | None = None,
) -> dict[str, Any]:
    """Build structured summary & status/model/frequency/horizon breakdowns."""
    histories = weight_histories or {}
    weighted = [r for r in submissions if float(r.get("weight") or 0) > 0]
    weighted.sort(key=lambda r: (base_strategy_name(r.get("name", "")), r.get("id", "")))

    horizon_ge_60: list[str] = []
    weighted_details: list[dict[str, Any]] = []
    by_model_status: dict[str, Counter] = {}
    by_freq_status: dict[str, Counter] = {}

    for row in weighted:
        sid = row["id"]
        horizons: list[int | float] = []
        try:
            sample = json.loads(row.get("sampleOutput") or "[]")
            horizons = [
                item["investment_horizon"]
                for item in sample
                if isinstance(item, dict) and isinstance(item.get("investment_horizon"), (int, float))
            ]
        except (TypeError, ValueError):
            horizons = []

        max_h = max(horizons) if horizons else None
        min_h = min(horizons) if horizons else None
        if max_h is not None and max_h >= 60:
            horizon_ge_60.append(sid)

        status = row.get("status") or "Unknown"
        model = row.get("modelFamily") or "Unknown"
        freq = row.get("updateFrequency") or "Unknown"
        by_model_status.setdefault(model, Counter())[status] += 1
        by_freq_status.setdefault(freq, Counter())[status] += 1

        h_info = histories.get(sid) or {}
        h_results = h_info.get("results") or []
        weighted_details.append(
            {
                "id": sid,
                "strategy": base_strategy_name(row.get("name", "")),
                "name": row.get("name", ""),
                "status": status,
                "weight": row.get("weight"),
                "modelFamily": model,
                "updateFrequency": freq,
                "lastModified": row.get("lastModified"),
                "sampleCount": len(horizons),
                "minHorizon": min_h,
                "maxHorizon": max_h,
                "was_failed_prev": (sid in prev_failed_ids) if prev_failed_ids is not None else None,
                "history_count": h_info.get("count"),
                "latest_history": h_results[0] if h_results else None,
            }
        )

    curr_ids = {d["id"] for d in weighted_details}
    scoring_audit = audit_portfolio_scoring(submissions)
    return {
        "observed_at_bjt": observed_at_bjt or now_bjt(),
        "total_submissions": len(submissions),
        "all_statuses": dict(Counter(r.get("status") or "Unknown" for r in submissions)),
        "weighted_count": len(weighted_details),
        "weighted_ids": sorted(curr_ids),
        "weighted_ids_match_prev": (curr_ids == prev_weighted_ids) if prev_weighted_ids is not None else None,
        "weighted_statuses": dict(Counter(d["status"] for d in weighted_details)),
        "weighted_frequencies": dict(Counter(d["updateFrequency"] for d in weighted_details)),
        "weighted_horizon_ge_60": horizon_ge_60,
        "by_model_status": {k: dict(v) for k, v in sorted(by_model_status.items())},
        "by_freq_status": {k: dict(v) for k, v in sorted(by_freq_status.items())},
        "failed_weighted": [d for d in weighted_details if d["status"] == "Failed"],
        "unstable_weighted": [d for d in weighted_details if d["status"] == "Unstable Output"],
        "segment_coverage": scoring_audit["segment_coverage"],
        "scoring_hygiene": scoring_audit["scoring_hygiene"],
        "weighted_details": weighted_details,
    }


def collect_snapshot(
    log_dir: str | Path,
    *,
    board: str,
    prev_summary_path: str | Path | None = None,
    include_weight_histories: bool = True,
    export_docs_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Run full read-only SPC API snapshot and write JSON artifacts to log_dir."""
    out_dir = Path(log_dir)
    client = Client(out_dir)
    session = client.session
    ts = now_bjt()

    # 1. Self profile & user competitions
    r_self = session.get(f"{BASE}/users/self", timeout=45)
    me = _safe_json(r_self)
    user_id = me.get("id") if isinstance(me, dict) else None
    save(out_dir / "user_self.json", {"observed_at_bjt": ts, "status_code": r_self.status_code, "body": me})

    r_ucomp = session.get(f"{BASE}/users/self/competitions", timeout=45)
    save(out_dir / "user_competitions.json", _safe_json(r_ucomp))

    # 2. SPC agreement & submission OPTIONS/model catalog
    r_ag = session.get(f"{BASE}/competitions/spc/agreement", timeout=45)
    save(out_dir / "agreement.json", {"observed_at_bjt": ts, "status_code": r_ag.status_code, "body": _safe_json(r_ag)})

    opts = client.options()
    catalog = parse_model_catalog(opts)
    save(out_dir / "options.json", opts)
    save(out_dir / "model_catalog.json", catalog)

    # 3. Board OPTIONS & full leaderboard for requested month (graceful fallback on 5xx timeout)
    r_bopt = session.options(f"{BASE}/consultant/boards/spc", timeout=45)
    save(out_dir / "board_options.json", _safe_json(r_bopt))

    board_count: int | None = None
    board_rows: list[dict] = []
    board_error: str | None = None
    try:
        board_count, board_rows = _fetch_paginated(
            session, f"{BASE}/consultant/boards/spc", {"board": board, "aggregate": "user"}, retries=2, retry_delay_sec=10.0
        )
        save(
            out_dir / f"board_{board}_full.json",
            {"observed_at_bjt": ts, "board": board, "count": board_count, "results": board_rows},
        )
        save(
            out_dir / f"board_{board}_top20.json",
            {"observed_at_bjt": ts, "board": board, "count": board_count, "results": board_rows[:20]},
        )
    except RuntimeError as exc:
        board_error = str(exc)
        save(
            out_dir / f"board_{board}_error.json",
            {"observed_at_bjt": ts, "board": board, "error": board_error},
        )
    self_board_row = next((r for r in board_rows if user_id and r.get("user") == user_id), None)

    # 4. Full submissions paginated listing
    submissions = client.listing()
    snap_name = f"snapshot_{datetime.now(timezone(timedelta(hours=8))).strftime('%Y%m%d_%H%M%S')}.json"
    save(out_dir / snap_name, submissions)

    # 5. Weight histories for weighted submissions
    histories: dict[str, dict] = {}
    if include_weight_histories:
        for row in submissions:
            if float(row.get("weight") or 0) <= 0:
                continue
            sid = row["id"]
            h_count, h_rows = _fetch_paginated(session, f"{BASE}{PATH}/{sid}")
            histories[sid] = {"count": h_count, "results": h_rows}
        save(out_dir / "weighted_weight_histories.json", histories)

    prev_ids: set[str] | None = None
    prev_failed: set[str] | None = None
    if prev_summary_path:
        prev_data = json.loads(Path(prev_summary_path).read_text(encoding="utf-8"))
        if "weighted_ids" in prev_data:
            prev_ids = set(prev_data["weighted_ids"])
        if "weighted_failures" in prev_data and isinstance(prev_data["weighted_failures"], dict):
            prev_failed = set(prev_data["weighted_failures"].keys())
        elif "failed_weighted" in prev_data and isinstance(prev_data["failed_weighted"], list):
            prev_failed = {item["id"] for item in prev_data["failed_weighted"] if isinstance(item, dict) and "id" in item}

    summary = summarize_submissions(
        submissions,
        weight_histories=histories,
        prev_weighted_ids=prev_ids,
        prev_failed_ids=prev_failed,
        observed_at_bjt=ts,
    )
    summary["snapshot_file"] = snap_name
    summary["model_catalog_count"] = len(catalog)
    summary["board"] = {
        "board": board,
        "count": board_count,
        "error": board_error,
        "self_user": user_id,
        "self_row": self_board_row,
        "top5": board_rows[:5],
    }
    save(out_dir / "spc_summary.json", summary)

    if export_docs_dir:
        docs_dir = Path(export_docs_dir)
        date_tag = datetime.now(timezone(timedelta(hours=8))).strftime("%Y%m%d")
        save(docs_dir / f"spc_summary_{date_tag}.json", summary)
        if board_rows:
            save(
                docs_dir / f"board_{board}_top20.json",
                {"observed_at_bjt": ts, "board": board, "count": board_count, "results": board_rows[:20]},
            )
        elif board_error:
            save(
                docs_dir / f"board_{board}_error.json",
                {"observed_at_bjt": ts, "board": board, "error": board_error},
            )
        save(docs_dir / "board_options.json", _safe_json(r_bopt))
        save(docs_dir / "model_catalog.json", catalog)

    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only full SPC API snapshot collector")
    parser.add_argument("--board", default=datetime.now(timezone(timedelta(hours=8))).strftime("%Y%m"))
    parser.add_argument("--log", required=True, help="Output folder under data/spc_logs/")
    parser.add_argument("--prev", default=None, help="Optional previous summary/audit JSON for diff")
    parser.add_argument("--export-docs", default=None, help="Optional docs/spc/snapshots/<YYYYMMDD> folder for lightweight git-tracked JSONs")
    parser.add_argument("--skip-histories", action="store_true", help="Skip per-submission weight history calls")
    args = parser.parse_args()

    summary = collect_snapshot(
        args.log,
        board=args.board,
        prev_summary_path=args.prev,
        include_weight_histories=not args.skip_histories,
        export_docs_dir=args.export_docs,
    )
    compact = {
        "observed_at_bjt": summary["observed_at_bjt"],
        "board": summary["board"]["board"],
        "board_count": summary["board"]["count"],
        "self_row": summary["board"]["self_row"],
        "total_submissions": summary["total_submissions"],
        "weighted_count": summary["weighted_count"],
        "weighted_statuses": summary["weighted_statuses"],
        "by_freq_status": summary["by_freq_status"],
        "model_catalog_count": summary["model_catalog_count"],
        "segment_coverage_all": summary["segment_coverage"]["all_weighted_covered_count"],
        "segment_coverage_active": summary["segment_coverage"]["active_only_covered_count"],
        "segment_missing_active": summary["segment_coverage"]["active_only_missing"],
        "stale_identifier_prompts": summary["scoring_hygiene"]["stale_identifier_prompt_count"],
    }
    print(json.dumps(compact, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
