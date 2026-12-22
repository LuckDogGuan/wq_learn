#!/usr/bin/env python3
"""Stage 1 deterministic builder & verifier for conversation + document summary ledgers.

Read-only against all raw conversation containers (Codex SQLite, Antigravity Desktop/CLI
SQLite), existing audit indexes, and repository Markdown files.

Key guarantees:
1. Idempotent merge: NEVER overwrites an existing `summarized` / `conflict_reopen` record
   unless its normalized content fingerprint changed (triggers `delta_pending`).
2. AGY CLI local-first resolver: maps route-7 autopilot runs, probe pings, and Desktop
   mirrors to `covered_by_local_doc` / `screened_no_signal` without re-parsing trajectories.
3. Local document deduplication: exact-content SHA-256 duplicate detection + immutable LOG
   preservation + external corpus deferral (`external_deferred` for forum_kb/视频总结/official/spc).
4. Zero writes to Password/, reference/, legacy_core/Core/runtime_data/, or platform APIs.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import summary_ledger_lib as sll  # noqa: E402

REPO_ROOT = sll.REPO_ROOT
AUDIT_DIR = sll.AUDIT_DIR
HOME_DIR = Path.home()

SOURCE_INDEX_AUDIT_JSONL = AUDIT_DIR / "对话来源索引.jsonl"
DOC_MANIFEST_CSV = REPO_ROOT / "docs" / "整理与研究" / "因子研究经验" / "文档归属清单.csv"
RULES_JSONL = REPO_ROOT / ".agents" / "skills" / "worldquant-experience-reuse" / "references" / "rules.jsonl"
SKILL_SOURCES_JSONL = REPO_ROOT / ".agents" / "skills" / "worldquant-experience-reuse" / "references" / "source-index.jsonl"

EXCLUDED_MD_DIRS = frozenset({
    ".git",
    "reference",
    "legacy_core",
    ".scratch",
    "node_modules",
    "__pycache__",
    ".venv",
    ".pytest_cache",
})

# Project-only local directories/patterns (keep in place, do not summarize into general skills)
PROJECT_ONLY_DOC_PREFIXES: tuple[str, ...] = (
    "docs/adr/",
    "docs/agy_os_autopilot/handoffs/",
    "docs/agy_os_autopilot/specs/",
    "docs/agy_os_autopilot/learn_proposals/",
    "docs/整理与研究/因子研究经验/对话审计/",
    "docs/整理与研究/因子研究经验/基准案例/",
    "docs/整理与研究/因子研究经验/数据目录/",
    "docs/整理与研究/因子研究经验/地区研究/",
    "docs/整理与研究/因子研究经验/全局覆盖/",
    "data/jobos_test_rotation/",
    "data/snapshots/",
    "data/synced_guangzhou/",
    "config/",
    "goal/",
    "wq_research_v2/",
    "arc_route8/",
    "arc_route8_live/",
    "scripts/",
    "WebDataScope-",
    "_route6_staging/",
)

PROJECT_ONLY_FILENAME_RE = re.compile(
    r"(?:handoff|checkpoint|status|inventory|calendar|log|ledger|scoreboard|"
    r"manifest|audit|delivery_plan|readme|index|proposal|quota|cron|systemd|"
    r"acceptance|deploy|migration|benchmark|baseline|v[123]_)",
    re.I,
)

# Current audit / meta conversations to exclude from optimization summarization
SELF_AUDIT_EXCLUDED_IDS = frozenset({
    "01a286b0-2f2a-75e3-858f-3e34e09837d4",
    "01a286bb-d788-7273-af79-53526a3e7580",
    "01a286bc-100e-7e11-9ca3-cb999407266a",
    "01a286bc-327a-7e00-8cfd-7b61b8e34fed",
    "c6f6d0ce-cbaa-4e3f-bda6-bf44f7ed2b99",
})


def _ro_sqlite(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def _fmt_ts(val: Any) -> str:
    if val is None or val == "":
        return ""
    if isinstance(val, (int, float)):
        # Handle milliseconds vs seconds
        num = float(val)
        if num > 1e12:
            num /= 1000.0
        try:
            return datetime.fromtimestamp(num, tz=timezone.utc).isoformat(timespec="seconds")
        except (OverflowError, OSError, ValueError):
            return ""
    return str(val).strip()


def _load_existing_skill_citations() -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """Map session_id / repo rel_path -> list of existing rule_ids already backed by them."""
    conv_rules: dict[str, set[str]] = defaultdict(set)
    doc_rules: dict[str, set[str]] = defaultdict(set)
    uuid_re = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)

    sources_by_id: dict[str, dict[str, Any]] = {}
    for s in sll.read_jsonl(SKILL_SOURCES_JSONL):
        sid = str(s.get("source_id") or "")
        if sid:
            sources_by_id[sid] = s

    for rule in sll.read_jsonl(RULES_JSONL):
        rid = str(rule.get("id") or "")
        if not rid:
            continue
        for ev in rule.get("evidence") or []:
            blobs = [str(ev.get("locator") or ""), str(ev.get("source") or "")]
            src_obj = sources_by_id.get(str(ev.get("source") or ""))
            if src_obj:
                blobs.append(str(src_obj.get("path") or ""))
            joined = " ".join(blobs)
            for uid in uuid_re.findall(joined):
                conv_rules[uid.lower()].add(rid)
            for m in re.findall(r"(?:docs|doc|staging|data|\.workbuddy|\.agents)[/\\][^\s|;:,\"'`)]+\.md", joined):
                norm = m.replace("\\", "/")
                doc_rules[norm].add(rid)

    return (
        {k: sorted(v) for k, v in conv_rules.items()},
        {k: sorted(v) for k, v in doc_rules.items()},
    )


def _load_audit_index_by_id() -> dict[tuple[str, str], dict[str, Any]]:
    idx: dict[tuple[str, str], dict[str, Any]] = {}
    for row in sll.read_jsonl(SOURCE_INDEX_AUDIT_JSONL):
        sys_raw = str(row.get("system") or "").lower().replace(" ", "_").replace("-", "_")
        if "cli" in sys_raw:
            sys_norm = "antigravity_cli"
        elif "antigravity" in sys_raw:
            sys_norm = "antigravity_desktop"
        else:
            sys_norm = "codex"
        cid = str(row.get("id") or "")
        if cid:
            idx[(sys_norm, cid)] = row
    return idx


def _load_doc_manifest() -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    if not DOC_MANIFEST_CSV.is_file():
        return out
    with DOC_MANIFEST_CSV.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            p = str(row.get("path") or "").replace("\\", "/").lstrip("./")
            if p:
                out[p] = row
    return out


def _collect_local_autopilot_docs() -> set[str]:
    base = REPO_ROOT / "docs" / "agy_os_autopilot"
    if not base.is_dir():
        return set()
    return {
        p.relative_to(REPO_ROOT).as_posix()
        for p in base.rglob("*")
        if p.is_file() and p.suffix.lower() in {".md", ".json"}
    }


def _classify_conversation_l0(
    *,
    system: str,
    session_id: str,
    title: str,
    preview: str,
    source_meta: str,
    is_subagent: bool,
    step_or_record_count: int,
    research_hit_count: int,
    existing_rule_ids: list[str],
    local_autopilot_docs: set[str],
    desktop_ids: set[str],
) -> tuple[str, str, str, list[str], str]:
    """Deterministic L0 triage.

    Returns (summary_status, scope_class, skip_reason, local_doc_refs, priority_tier).
    """
    if session_id in SELF_AUDIT_EXCLUDED_IDS:
        return "screened_project_only", "project_specific", "self_audit_or_planning_session", [], "Z"

    # 1. AGY CLI local-artifact shortcut (user requirement #1)
    if system == "antigravity_cli":
        st, refs, reason = sll.match_agy_cli_local_docs(
            title=title,
            preview=preview,
            local_autopilot_docs=sorted(local_autopilot_docs),
            desktop_ids=desktop_ids,
            session_id=session_id,
        )
        if st:
            sc = "project_specific" if st == "covered_by_local_doc" else "none"
            return st, sc, reason, refs, "Z"
        if step_or_record_count <= 2:
            return "screened_no_signal", "none", "agy_cli_short_step_le_2", [], "Z"

    # 2. Guardian / automated review subthreads
    if sll.GUARDIAN_RE.search(source_meta) or sll.GUARDIAN_RE.search(title):
        return "screened_no_signal", "none", "guardian_review_subthread", [], "Z"

    # 3. Very short / empty sessions with no research hits
    if step_or_record_count <= 2 and research_hit_count == 0:
        return "screened_no_signal", "none", "short_or_empty_session", [], "Z"

    # 4. Child subagents with negligible signal (main conversation already captures output)
    if is_subagent and research_hit_count < 8:
        return "screened_no_signal", "none", "child_subagent_low_signal", [], "Z"

    # 5. Pure project ops/git/infra title without general research terms and low research hits
    t_blob = f"{title} {preview[:200]}"
    has_proj = bool(sll.PROJECT_ONLY_TITLE_RE.search(title))
    has_gen = bool(sll.GENERAL_RESEARCH_TITLE_RE.search(t_blob))
    if has_proj and not has_gen and research_hit_count < 15:
        return "screened_project_only", "project_specific", "project_ops_or_engineering_title", [], "Z"

    # 6. Zero research hits in 12-18 audit AND no general keywords in title/preview
    if research_hit_count == 0 and not has_gen and step_or_record_count < 15:
        return "screened_no_signal", "none", "no_general_optimization_keywords", [], "Z"

    # 7. Priority tier for pending queue
    if research_hit_count >= 25 or (has_gen and step_or_record_count >= 40):
        tier = "A"
    elif research_hit_count >= 6 or (has_gen and step_or_record_count >= 12):
        tier = "B"
    else:
        tier = "C"

    scope = "mixed" if (has_proj and has_gen) else ("general_optimization" if has_gen else "unclassified")
    return "pending", scope, "", [], tier


def build_conversation_records(
    existing_by_key: dict[tuple[str, str], dict[str, Any]],
    audit_by_key: dict[tuple[str, str], dict[str, Any]],
    existing_conv_rules: dict[str, list[str]],
    local_autopilot_docs: set[str],
    *,
    home_dir: Path = HOME_DIR,
) -> list[dict[str, Any]]:
    raw_items: list[dict[str, Any]] = []
    desktop_ids: set[str] = set()

    # --- Source A: Antigravity Desktop ---
    agyd_db = home_dir / ".gemini" / "antigravity" / "conversation_summaries.db"
    if agyd_db.is_file():
        with _ro_sqlite(agyd_db) as conn:
            rows = conn.execute(
                """
                select conversation_id, title, preview, step_count, last_modified_time,
                       parent_conversation_id, nesting_depth, source
                from conversation_summaries
                where lower(workspace_uris) like '%worldquant%'
                order by last_modified_time desc
                """
            ).fetchall()
        for cid, title, preview, step_cnt, mtime, parent_id, depth, src in rows:
            desktop_ids.add(cid)
            raw_items.append({
                "system": "antigravity_desktop",
                "session_id": cid,
                "title": (title or "").strip()[:180],
                "preview": (preview or "").strip()[:400],
                "created_at_utc": "",
                "updated_at_utc": _fmt_ts(mtime),
                "parent_session_id": parent_id or None,
                "is_subagent": bool(parent_id or (depth or 0) > 0),
                "step_or_record_count": int(step_cnt or 0),
                "source_meta": str(src or ""),
            })

    # --- Source B: Antigravity CLI ---
    agyc_db = home_dir / ".gemini" / "antigravity-cli" / "conversation_summaries.db"
    if agyc_db.is_file():
        with _ro_sqlite(agyc_db) as conn:
            rows = conn.execute(
                """
                select conversation_id, title, preview, step_count, last_modified_time,
                       parent_conversation_id, nesting_depth, source
                from conversation_summaries
                where lower(workspace_uris) like '%worldquant%'
                order by last_modified_time desc
                """
            ).fetchall()
        for cid, title, preview, step_cnt, mtime, parent_id, depth, src in rows:
            raw_items.append({
                "system": "antigravity_cli",
                "session_id": cid,
                "title": (title or "").strip()[:180],
                "preview": (preview or "").strip()[:400],
                "created_at_utc": "",
                "updated_at_utc": _fmt_ts(mtime),
                "parent_session_id": parent_id or None,
                "is_subagent": bool(parent_id or (depth or 0) > 0),
                "step_or_record_count": int(step_cnt or 0),
                "source_meta": str(src or ""),
            })

    # --- Source C: Codex ---
    codex_db = home_dir / ".codex" / "state_5.sqlite"
    if codex_db.is_file():
        with _ro_sqlite(codex_db) as conn:
            rows = conn.execute(
                """
                select id, title, first_user_message, preview, created_at, updated_at,
                       source, attached_thread_parent_id, tokens_used
                from threads
                where lower(cwd) like '%worldquant%' or lower(git_origin_url) like '%worldquant%'
                order by updated_at desc
                """
            ).fetchall()
        for cid, title, first_msg, preview, ctime, utime, src, parent_id, tokens in rows:
            src_str = str(src or "")
            is_sub = bool(parent_id) or ("subagent" in src_str.lower())
            prev_text = (preview or first_msg or "").strip()[:400]
            raw_items.append({
                "system": "codex",
                "session_id": cid,
                "title": (title or "").strip()[:180],
                "preview": prev_text,
                "created_at_utc": _fmt_ts(ctime),
                "updated_at_utc": _fmt_ts(utime),
                "parent_session_id": parent_id or None,
                "is_subagent": is_sub,
                "step_or_record_count": int(tokens or 0) // 1000,
                "source_meta": src_str,
            })

    records: list[dict[str, Any]] = []
    for item in raw_items:
        key = (item["system"], item["session_id"])
        audit_row = audit_by_key.get(key)
        keyword_indexed = audit_row is not None
        research_hits = int((audit_row or {}).get("unique_research_records") or 0)
        audit_records = int((audit_row or {}).get("records") or 0)
        step_cnt = max(item["step_or_record_count"], audit_records if item["system"] == "codex" else item["step_or_record_count"])
        created = item["created_at_utc"] or str((audit_row or {}).get("created_at_utc") or "")
        updated = item["updated_at_utc"] or str((audit_row or {}).get("updated_at_utc") or "")

        # Deterministic metadata+preview fingerprint (stable across runs, changes if session grows)
        fp_basis = f"{item['system']}|{item['session_id']}|{updated}|{step_cnt}|{item['title']}|{item['preview'][:240]}"
        content_sha = sll.sha256_normalized(fp_basis)

        prior = existing_by_key.get(key)
        if prior is not None:
            skip, skip_why = sll.should_skip_item(prior, current_content_sha256=content_sha)
            merged = dict(prior)
            merged["updated_at_utc"] = updated or merged.get("updated_at_utc", "")
            merged["step_or_record_count"] = step_cnt
            merged["research_hit_count"] = max(research_hits, int(merged.get("research_hit_count") or 0))
            merged["keyword_indexed"] = keyword_indexed or bool(merged.get("keyword_indexed"))
            if not skip and skip_why == "content_changed_delta_pending":
                merged["summary_status"] = "delta_pending"
                merged["content_sha256"] = content_sha
                merged["notes"] = (str(merged.get("notes") or "") + " | 检测到新增长内容转入 delta_pending").strip(" |")
            records.append(merged)
            continue

        cited_rules = existing_conv_rules.get(item["session_id"].lower(), [])
        status, scope, skip_reason, local_refs, tier = _classify_conversation_l0(
            system=item["system"],
            session_id=item["session_id"],
            title=item["title"],
            preview=item["preview"],
            source_meta=item["source_meta"],
            is_subagent=item["is_subagent"],
            step_or_record_count=step_cnt,
            research_hit_count=research_hits,
            existing_rule_ids=cited_rules,
            local_autopilot_docs=local_autopilot_docs,
            desktop_ids=desktop_ids,
        )

        # If already explicitly backed in current rules.jsonl and from a completed historical case,
        # keep pending ONLY if high-hit & may contain further unextracted general logic, else note citations.
        notes = ""
        if cited_rules:
            notes = f"已有规则引用({len(cited_rules)}条): {','.join(cited_rules[:4])}"

        records.append({
            "session_id": item["session_id"],
            "system": item["system"],
            "title": item["title"],
            "created_at_utc": created,
            "updated_at_utc": updated,
            "parent_session_id": item["parent_session_id"],
            "is_subagent": item["is_subagent"],
            "step_or_record_count": step_cnt,
            "research_hit_count": research_hits,
            "keyword_indexed": keyword_indexed,
            "content_sha256": content_sha,
            "priority_tier": tier,
            "summary_status": status,
            "scope_class": scope,
            "skip_reason": skip_reason,
            "local_doc_refs": local_refs,
            "summarized_at": "",
            "summarized_by": "",
            "contributed_rule_ids": cited_rules,
            "contributed_skill_sections": [],
            "conflict_rule_ids": [],
            "conflict_reopen_reason": "",
            "notes": notes,
        })

    records.sort(key=lambda r: (r["system"], r["session_id"]))
    return records


def build_document_records(
    existing_by_path: dict[str, dict[str, Any]],
    manifest_by_path: dict[str, dict[str, str]],
    existing_doc_rules: dict[str, list[str]],
    *,
    repo_root: Path = REPO_ROOT,
) -> list[dict[str, Any]]:
    md_files: list[Path] = []
    for p in repo_root.rglob("*.md"):
        rel = p.relative_to(repo_root)
        if any(part in EXCLUDED_MD_DIRS for part in rel.parts):
            continue
        md_files.append(p)
    md_files.sort(key=lambda x: x.relative_to(repo_root).as_posix())

    # Pass 1: hash all files for exact duplicate detection
    file_hashes: dict[str, str] = {}
    file_sizes: dict[str, int] = {}
    file_heads: dict[str, str] = {}
    sha_to_canonical: dict[str, str] = {}

    for p in md_files:
        sll.assert_safe_path(p)
        rel = p.relative_to(repo_root).as_posix()
        text = p.read_text(encoding="utf-8", errors="replace")
        h = sll.sha256_normalized(text)
        file_hashes[rel] = h
        file_sizes[rel] = p.stat().st_size
        file_heads[rel] = text[:1200]
        # Prefer .agents/skills or docs/整理与研究/因子研究经验 as canonical owner
        if h not in sha_to_canonical:
            sha_to_canonical[h] = rel
        else:
            cur = sha_to_canonical[h]
            if rel.startswith(".agents/skills/") and not cur.startswith(".agents/skills/"):
                sha_to_canonical[h] = rel
            elif rel.startswith("docs/整理与研究/因子研究经验/") and not cur.startswith((".agents/skills/", "docs/整理与研究/因子研究经验/")):
                sha_to_canonical[h] = rel

    records: list[dict[str, Any]] = []
    for p in md_files:
        rel = p.relative_to(repo_root).as_posix()
        parts = rel.split("/")
        dir_group = "/".join(parts[:2]) if len(parts) > 2 else (parts[0] if len(parts) == 2 else "(root)")
        content_sha = file_hashes[rel]
        size_bytes = file_sizes[rel]
        head = file_heads[rel]

        prior = existing_by_path.get(rel)
        if prior is not None:
            merged = dict(prior)
            merged["size_bytes"] = size_bytes
            if rel.startswith(".agents/skills/"):
                # Primary skill authority stays summarized when we update it directly
                merged["doc_tier"] = "skill_authority"
                merged["summary_status"] = "summarized"
                merged["content_sha256"] = content_sha
                records.append(merged)
                continue
            skip, skip_why = sll.should_skip_item(prior, current_content_sha256=content_sha)
            if not skip and skip_why == "content_changed_delta_pending":
                merged["summary_status"] = "delta_pending"
                merged["content_sha256"] = content_sha
                merged["notes"] = (str(merged.get("notes") or "") + " | 文档内容变化转入 delta_pending").strip(" |")
            records.append(merged)
            continue

        manifest = manifest_by_path.get(rel) or {}
        m_class = str(manifest.get("class") or "").upper()
        cited_rules = existing_doc_rules.get(rel, [])

        # Classify doc_tier & initial summary_status
        duplicate_of = ""
        absorbed_into: list[str] = []
        skip_reason = ""
        notes = ""

        if rel.startswith(".agents/skills/"):
            doc_tier = "skill_authority"
            status = "summarized"
            scope = "general_optimization"
            skip_reason = "primary_skill_authority"
        elif rel.startswith("docs/archive/"):
            doc_tier = "archive_pointer"
            status = "screened_no_signal"
            scope = "none"
            skip_reason = "archived_superseded_doc"
        elif m_class == "SUPERSEDED" or (size_bytes < 400 and ("已归档" in head or "docs/archive/" in head)):
            doc_tier = "archive_pointer"
            status = "duplicate_absorbed"
            scope = "none"
            duplicate_of = str(manifest.get("replaced_by") or "docs/archive/")
            skip_reason = "superseded_pointer_stub"
        elif m_class == "LOG" or rel.startswith("docs/整理与研究/records/"):
            doc_tier = "log_immutable"
            status = "screened_project_only"
            scope = "project_specific"
            skip_reason = "immutable_historical_log_keep"
        elif sll.is_external_deferred_path(rel):
            doc_tier = "external_deferred"
            status = "external_deferred"
            scope = "external_corpus"
            skip_reason = "batch2_external_corpus_deferred"
        elif sha_to_canonical.get(content_sha) != rel:
            doc_tier = "core_candidate"
            status = "duplicate_absorbed"
            scope = "general_optimization"
            duplicate_of = sha_to_canonical[content_sha]
            skip_reason = "exact_sha256_duplicate_keep_in_place"
        elif any(rel.startswith(pref) for pref in PROJECT_ONLY_DOC_PREFIXES):
            doc_tier = "project_only_doc"
            status = "screened_project_only"
            scope = "project_specific"
            skip_reason = "project_specific_directory_keep"
        elif rel.startswith(("data/q4_review_local/", "data/alphaforge_v4_runs/")):
            doc_tier = "project_only_doc"
            status = "screened_project_only"
            scope = "project_specific"
            skip_reason = "run_snapshot_keep_for_region_aggregator"
        else:
            doc_tier = "core_candidate"
            fname = Path(rel).name
            has_gen = bool(sll.GENERAL_RESEARCH_TITLE_RE.search(rel + " " + head[:500]))
            is_proj_name = bool(PROJECT_ONLY_FILENAME_RE.search(fname))
            if is_proj_name and not has_gen:
                status = "screened_project_only"
                scope = "project_specific"
                skip_reason = "project_ops_or_index_doc_keep"
            else:
                status = "pending"
                scope = "mixed" if is_proj_name else "general_optimization"
                if cited_rules:
                    absorbed_into = [f"worldquant-experience-reuse:{r}" for r in cited_rules]
                    notes = f"已有规则引用({len(cited_rules)}条)"

        records.append({
            "rel_path": rel,
            "dir_group": dir_group,
            "doc_tier": doc_tier,
            "size_bytes": size_bytes,
            "content_sha256": content_sha,
            "summary_status": status,
            "scope_class": scope,
            "duplicate_of": duplicate_of,
            "absorbed_into": absorbed_into,
            "skip_reason": skip_reason,
            "summarized_at": sll.utc_now_iso() if status == "summarized" else "",
            "summarized_by": "primary_authority" if status == "summarized" else "",
            "conflict_rule_ids": [],
            "conflict_reopen_reason": "",
            "notes": notes,
        })

    return records


def verify_ledgers(
    conv_path: Path = sll.CONV_LEDGER_PATH,
    doc_path: Path = sll.DOC_LEDGER_PATH,
) -> tuple[bool, list[str], dict[str, Any]]:
    errors: list[str] = []
    conv = sll.read_jsonl(conv_path)
    docs = sll.read_jsonl(doc_path)

    seen_conv: set[tuple[str, str]] = set()
    for i, r in enumerate(conv, 1):
        errors.extend(sll.validate_conv_record(r, f"conv[{i}]"))
        k = (str(r.get("system")), str(r.get("session_id")))
        if k in seen_conv:
            errors.append(f"conv[{i}]: duplicate key {k}")
        seen_conv.add(k)
        # Ensure no credential strings leaked into title/notes
        for field in ("title", "notes", "skip_reason"):
            if re.search(r"(?i)(?:password|passwd|api[_-]?key|bearer\s+\S{8,})", str(r.get(field) or "")):
                errors.append(f"conv[{i}]: potential secret in {field}")

    seen_doc: set[str] = set()
    for i, r in enumerate(docs, 1):
        errors.extend(sll.validate_doc_record(r, f"doc[{i}]"))
        p = str(r.get("rel_path"))
        if p in seen_doc:
            errors.append(f"doc[{i}]: duplicate rel_path {p}")
        seen_doc.add(p)

    stats = {
        "conv_count": len(conv),
        "conv_status": dict(Counter(r["summary_status"] for r in conv)),
        "doc_count": len(docs),
        "doc_status": dict(Counter(r["summary_status"] for r in docs)),
        "errors": len(errors),
    }
    return len(errors) == 0, errors, stats


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build or verify conversation & document summary ledgers.")
    ap.add_argument("--verify-only", action="store_true", help="Only validate existing ledger files.")
    ap.add_argument("--conv-ledger", type=Path, default=sll.CONV_LEDGER_PATH)
    ap.add_argument("--doc-ledger", type=Path, default=sll.DOC_LEDGER_PATH)
    args = ap.parse_args(argv)

    if args.verify_only:
        ok, errs, stats = verify_ledgers(args.conv_ledger, args.doc_ledger)
        print(json.dumps(stats, ensure_ascii=False, indent=2))
        if not ok:
            for e in errs[:30]:
                print(f"ERROR: {e}", file=sys.stderr)
            return 1
        return 0

    existing_conv = {
        (r["system"], r["session_id"]): r
        for r in sll.read_jsonl(args.conv_ledger)
    }
    existing_doc = {
        r["rel_path"]: r
        for r in sll.read_jsonl(args.doc_ledger)
    }
    audit_by_key = _load_audit_index_by_id()
    manifest_by_path = _load_doc_manifest()
    conv_rules, doc_rules = _load_existing_skill_citations()
    autopilot_docs = _collect_local_autopilot_docs()

    conv_records = build_conversation_records(
        existing_conv,
        audit_by_key,
        conv_rules,
        autopilot_docs,
    )
    doc_records = build_document_records(
        existing_doc,
        manifest_by_path,
        doc_rules,
    )

    sll.write_jsonl(args.conv_ledger, conv_records)
    sll.write_jsonl(args.doc_ledger, doc_records)
    summary = sll.render_overview_and_split_lists(conv_records, doc_records)

    ok, errs, stats = verify_ledgers(args.conv_ledger, args.doc_ledger)
    out = {"summary": summary, "verify_ok": ok, "verify_stats": stats}
    print(json.dumps(out, ensure_ascii=False, indent=2))
    if not ok:
        for e in errs[:20]:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
