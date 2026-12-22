#!/usr/bin/env python3
"""Stage 4 aggregator, project-leakage firewall, conflict detector & ledger applier.

Collects all DSH worker JSON outputs from `.scratch/dsh_extract_out/*.json`,
enforces strict general-vs-project separation (`detect_project_leakage`),
deduplicates claims, flags rule conflicts (triggering `conflict_reopen` on
backing historical records), and optionally updates the persistent ledgers
(`对话总结账本.jsonl`, `文档总结账本.jsonl`) and overview dashboards.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import summary_ledger_lib as sll  # noqa: E402

REPO_ROOT = sll.REPO_ROOT
DEFAULT_OUT_ROOT = REPO_ROOT / ".scratch" / "dsh_extract_out"
DEFAULT_REPORT_PATH = REPO_ROOT / ".scratch" / "dsh_summary_batches" / "merged_proposals.json"

ALLOWED_EXTRACTOR_STATUSES = frozenset({
    "summarized",
    "screened_project_only",
    "screened_no_signal",
    "duplicate_absorbed",
    "covered_by_local_doc",
})


def load_worker_outputs(out_dir: Path = DEFAULT_OUT_ROOT) -> tuple[list[dict[str, Any]], list[str]]:
    items: list[dict[str, Any]] = []
    errors: list[str] = []
    if not out_dir.is_dir():
        return items, [f"output dir missing: {out_dir}"]
    for jp in sorted(out_dir.glob("*.json")):
        try:
            data = json.loads(jp.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"{jp.name}: JSON parse error: {exc}")
            continue
        batch_items = data.get("items") if isinstance(data, dict) else (data if isinstance(data, list) else None)
        if not isinstance(batch_items, list):
            errors.append(f"{jp.name}: missing list `items`")
            continue
        for row in batch_items:
            if not isinstance(row, dict) or not row.get("item_id"):
                errors.append(f"{jp.name}: malformed item entry")
                continue
            row["_batch_file"] = jp.name
            items.append(row)
    return items, errors


def filter_and_dedupe_claims(
    worker_items: list[dict[str, Any]],
) -> dict[str, Any]:
    accepted_claims: list[dict[str, Any]] = []
    rejected_leakage: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []
    seen_claim_fps: set[str] = set()
    status_counts: Counter[str] = Counter()

    for item in worker_items:
        st = str(item.get("recommended_status") or "screened_no_signal")
        if st not in ALLOWED_EXTRACTOR_STATUSES:
            st = "screened_no_signal"
        status_counts[st] += 1
        for claim in item.get("candidate_claims") or []:
            if not isinstance(claim, dict):
                continue
            text_blob = " ".join(
                str(claim.get(k) or "")
                for k in ("claim", "rule", "preconditions", "expected_effect", "tradeoffs", "reuse_instruction")
            )
            leaks = sll.detect_project_leakage(text_blob)
            entry = {
                "source_item_id": item["item_id"],
                "batch_file": item.get("_batch_file", ""),
                **claim,
            }
            if leaks:
                entry["leakage_tags"] = leaks
                rejected_leakage.append(entry)
                continue
            rel = str(claim.get("relation_to_existing") or "new").lower()
            if rel == "conflicts":
                conflicts.append(entry)
                continue
            fp = sll.sha256_normalized(str(claim.get("claim") or claim.get("rule") or ""))
            if fp in seen_claim_fps:
                continue
            seen_claim_fps.add(fp)
            accepted_claims.append(entry)

    return {
        "worker_items_total": len(worker_items),
        "recommended_status_counts": dict(status_counts),
        "accepted_general_claims": accepted_claims,
        "rejected_project_leakage": rejected_leakage,
        "conflict_candidates": conflicts,
    }


def apply_worker_results_to_ledgers(
    worker_items: list[dict[str, Any]],
    *,
    summarized_by: str = "dsh-flash:high",
    conv_ledger_path: Path = sll.CONV_LEDGER_PATH,
    doc_ledger_path: Path = sll.DOC_LEDGER_PATH,
    render_overview: bool = True,
) -> dict[str, Any]:
    conv_rows = sll.read_jsonl(conv_ledger_path)
    doc_rows = sll.read_jsonl(doc_ledger_path)
    conv_map = {f"{r['system']}:{r['session_id']}": r for r in conv_rows}
    doc_map = {r["rel_path"]: r for r in doc_rows}
    now = sll.utc_now_iso()

    updated_conv = 0
    updated_doc = 0
    reopened = 0

    for item in worker_items:
        iid = str(item.get("item_id") or "")
        st = str(item.get("recommended_status") or "")
        if st not in ALLOWED_EXTRACTOR_STATUSES:
            continue
        scope = str(item.get("scope_class") or "unclassified")
        if scope not in sll.SCOPE_CLASSES:
            scope = "unclassified"
        skip_reason = str(item.get("skip_reason") or "").strip()
        dup_of = str(item.get("duplicate_of") or "").strip()
        note = str(item.get("summary_note") or item.get("project_only_omitted_summary") or "").strip()[:180]
        rel_rules = sorted({
            rid
            for c in (item.get("candidate_claims") or [])
            if isinstance(c, dict)
            for rid in (c.get("related_rule_ids") or [])
            if rid
        })
        conflict_rules = sorted({
            rid
            for c in (item.get("candidate_claims") or [])
            if isinstance(c, dict) and str(c.get("relation_to_existing") or "").lower() == "conflicts"
            for rid in (c.get("related_rule_ids") or [])
            if rid
        })

        if iid in conv_map:
            row = conv_map[iid]
            row["summary_status"] = st
            row["scope_class"] = scope
            if skip_reason:
                row["skip_reason"] = skip_reason
            if st == "summarized":
                row["summarized_at"] = now
                row["summarized_by"] = summarized_by
            if rel_rules:
                row["contributed_rule_ids"] = sorted({*(row.get("contributed_rule_ids") or []), *rel_rules})
            if note:
                row["notes"] = (f"{row.get('notes','')} | {note}").strip(" |")[:260]
            if conflict_rules:
                conv_map[iid] = sll.mark_conflict_reopen(row, conflict_rules, f"worker_detected_conflict:{iid}")
                reopened += 1
            updated_conv += 1
        elif iid in doc_map:
            row = doc_map[iid]
            row["summary_status"] = st
            row["scope_class"] = scope
            if skip_reason:
                row["skip_reason"] = skip_reason
            if dup_of:
                row["duplicate_of"] = dup_of
            if st in {"summarized", "duplicate_absorbed"}:
                row["summarized_at"] = now
                row["summarized_by"] = summarized_by
            if rel_rules:
                row["absorbed_into"] = sorted({*(row.get("absorbed_into") or []), *(f"worldquant-experience-reuse:{r}" for r in rel_rules)})
            if note:
                row["notes"] = (f"{row.get('notes','')} | {note}").strip(" |")[:260]
            if conflict_rules:
                doc_map[iid] = sll.mark_conflict_reopen(row, conflict_rules, f"worker_detected_conflict:{iid}")
                reopened += 1
            updated_doc += 1

    # Also trigger conflict_reopen on any existing historical record backing conflicted rule_ids
    all_conflicted_rules = {
        rid
        for item in worker_items
        for c in (item.get("candidate_claims") or [])
        if isinstance(c, dict) and str(c.get("relation_to_existing") or "").lower() == "conflicts"
        for rid in (c.get("related_rule_ids") or [])
        if rid
    }
    if all_conflicted_rules:
        for k, row in list(conv_map.items()):
            overlap = sorted(all_conflicted_rules & set(row.get("contributed_rule_ids") or []))
            if overlap and row["summary_status"] == "summarized":
                conv_map[k] = sll.mark_conflict_reopen(row, overlap, "new_evidence_conflicts_with_backed_rule")
                reopened += 1

    new_conv = sorted(conv_map.values(), key=lambda r: (r["system"], r["session_id"]))
    new_doc = sorted(doc_map.values(), key=lambda r: r["rel_path"])
    sll.write_jsonl(conv_ledger_path, new_conv)
    sll.write_jsonl(doc_ledger_path, new_doc)
    if render_overview:
        sll.render_overview_and_split_lists(new_conv, new_doc)

    return {
        "updated_conv": updated_conv,
        "updated_doc": updated_doc,
        "conflict_reopened": reopened,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Merge, filter & apply DSH summary extraction outputs.")
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_ROOT)
    ap.add_argument("--report", type=Path, default=DEFAULT_REPORT_PATH)
    ap.add_argument("--apply-ledger", action="store_true", help="Write verified worker dispositions into ledgers.")
    args = ap.parse_args(argv)

    items, errs = load_worker_outputs(args.out_dir)
    merged = filter_and_dedupe_claims(items)
    merged["parse_errors"] = errs
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")

    summary_out: dict[str, Any] = {
        "worker_items_total": merged["worker_items_total"],
        "parse_errors": len(errs),
        "recommended_status_counts": merged["recommended_status_counts"],
        "accepted_general_claims": len(merged["accepted_general_claims"]),
        "rejected_project_leakage": len(merged["rejected_project_leakage"]),
        "conflict_candidates": len(merged["conflict_candidates"]),
    }
    if args.apply_ledger and not errs:
        summary_out["ledger_update"] = apply_worker_results_to_ledgers(items)

    print(json.dumps(summary_out, ensure_ascii=False, indent=2))
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
