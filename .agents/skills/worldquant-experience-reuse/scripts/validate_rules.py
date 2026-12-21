#!/usr/bin/env python3
"""Validate the compact WorldQuant experience JSONL library."""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

GENERALITY = {"universal_by_definition", "cross_region_observed", "same_region_transferable", "scope_specific", "time_sensitive", "hypothesis", "conflicted"}
BASIS = {"formal_definition", "controlled_comparison", "observational", "secondary_claim"}
CONFIDENCE = {"high", "medium", "low", "unknown"}
STATUS = {"active", "time_sensitive", "hypothesis", "conflicted", "superseded"}
RELATION = {"SUPPORTS", "CONTRADICTS", "NEUTRAL", "INCONCLUSIVE"}
OBSERVABILITY = {"OBSERVED_COMPLETE", "OBSERVED_PARTIAL", "RESULTS_UNOBSERVED", "RECONCILED_NONE", "LATE_RESULTS_FOUND"}
RULE_FIELDS = {"id", "category", "rule", "claim_kind", "generality", "scope", "basis", "confidence", "transfer_grade", "status", "preconditions", "expected_effect", "tradeoffs", "counterexamples", "evidence", "reuse_instruction", "updated_at"}
EVIDENCE_FIELDS = {"evidence_id", "root_evidence_id", "independence_group", "dedupe_key", "container", "origin_type", "authority", "source", "locator", "observed_at", "observability", "relation", "summary"}
SOURCE_FIELDS = {"source_id", "container", "kind", "path", "window", "candidate_count", "reviewed_count", "coverage", "authority", "duplicate_of", "note"}


def read_jsonl(path: Path) -> list[dict]:
    records: list[dict] = []
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        try:
            value = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path.name}:{number}: invalid JSON: {exc}") from exc
        if not isinstance(value, dict):
            raise ValueError(f"{path.name}:{number}: expected object")
        records.append(value)
    return records


def require(record: dict, fields: set[str], label: str, errors: list[str]) -> None:
    missing = sorted(fields - record.keys())
    if missing:
        errors.append(f"{label}: missing {', '.join(missing)}")


def main() -> int:
    skill_dir = Path(__file__).resolve().parents[1]
    rules = read_jsonl(skill_dir / "references" / "rules.jsonl")
    sources = read_jsonl(skill_dir / "references" / "source-index.jsonl")
    errors: list[str] = []
    source_ids = [source.get("source_id") for source in sources]
    for index, source in enumerate(sources, 1):
        require(source, SOURCE_FIELDS, f"source[{index}]", errors)
    duplicate_sources = [key for key, count in Counter(source_ids).items() if key and count > 1]
    if duplicate_sources:
        errors.append(f"duplicate source_id: {duplicate_sources}")
    known_sources = set(source_ids)

    rule_ids: list[str] = []
    evidence_ids: list[str] = []
    all_evidence: list[dict] = []
    for index, rule in enumerate(rules, 1):
        label = f"rule[{index}]"
        require(rule, RULE_FIELDS, label, errors)
        rule_id = rule.get("id")
        rule_ids.append(rule_id)
        if not isinstance(rule_id, str) or not rule_id or rule_id.lower() != rule_id:
            errors.append(f"{label}: id must be non-empty lowercase text")
        if rule.get("generality") not in GENERALITY:
            errors.append(f"{label}: invalid generality {rule.get('generality')!r}")
        if rule.get("basis") not in BASIS:
            errors.append(f"{label}: invalid basis {rule.get('basis')!r}")
        if rule.get("confidence") not in CONFIDENCE:
            errors.append(f"{label}: invalid confidence {rule.get('confidence')!r}")
        if rule.get("status") not in STATUS:
            errors.append(f"{label}: invalid status {rule.get('status')!r}")
        if rule.get("transfer_grade") not in {"A", "B", "C", "D", "U"}:
            errors.append(f"{label}: invalid transfer_grade")
        if not isinstance(rule.get("scope"), dict):
            errors.append(f"{label}: scope must be an object")
        evidence = rule.get("evidence")
        if not isinstance(evidence, list) or not evidence:
            errors.append(f"{label}: evidence must be a non-empty list")
            continue
        for evidence_index, item in enumerate(evidence, 1):
            evidence_label = f"{label}.evidence[{evidence_index}]"
            if not isinstance(item, dict):
                errors.append(f"{evidence_label}: expected object")
                continue
            require(item, EVIDENCE_FIELDS, evidence_label, errors)
            evidence_ids.append(item.get("evidence_id"))
            all_evidence.append(item)
            if item.get("relation") not in RELATION:
                errors.append(f"{evidence_label}: invalid relation")
            if item.get("observability") not in OBSERVABILITY:
                errors.append(f"{evidence_label}: invalid observability")
            source = str(item.get("source", ""))
            if source not in known_sources and not source.startswith("D:\\"):
                errors.append(f"{evidence_label}: unknown source {source!r}")
            for field in ("root_evidence_id", "independence_group", "dedupe_key", "summary"):
                if not item.get(field):
                    errors.append(f"{evidence_label}: {field} must be non-empty")

    duplicate_rules = [key for key, count in Counter(rule_ids).items() if key and count > 1]
    duplicate_evidence = [key for key, count in Counter(evidence_ids).items() if key and count > 1]
    if duplicate_rules:
        errors.append(f"duplicate rule id: {duplicate_rules}")
    if duplicate_evidence:
        errors.append(f"duplicate evidence_id: {duplicate_evidence}")
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1

    regions = {region for rule in rules for region in rule.get("scope", {}).get("region", [])}
    datasets = {dataset for rule in rules for dataset in rule.get("scope", {}).get("dataset", [])}
    unique_roots = {item["root_evidence_id"] for item in all_evidence}
    unique_families = {item["independence_group"] for item in all_evidence}
    by_generality = Counter(rule["generality"] for rule in rules)
    print(json.dumps({"rules": len(rules), "sources": len(sources), "evidence_items": len(all_evidence), "unique_root_evidence": len(unique_roots), "unique_independence_families": len(unique_families), "regions": sorted(regions), "datasets": sorted(datasets), "by_generality": dict(sorted(by_generality.items()))}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
