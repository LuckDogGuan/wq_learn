#!/usr/bin/env python3
"""Shared schema, state machine, guards, and renderers for conversation & doc summary ledgers.

Design invariants:
- 8-state machine with explicit hard-skip guard so already-summarized,
  local-doc-covered, project-only, no-signal, duplicate-absorbed, or
  external-deferred entries are NEVER re-summarized unless:
    (a) their normalized content_sha256 changes materially (-> delta_pending), or
    (b) a rule conflict explicitly flips them to conflict_reopen.
- Strict separation between general transferable WorldQuant optimization logic
  and project-specific operational details (Guangzhou server, JobOS, Route 7/8,
  personal inventory/seats, local engineering refactors).
- Protected paths (Password/, auth.json, reference/, legacy_core/Core/runtime_data/)
  are strictly blocked.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

REPO_ROOT = Path(__file__).resolve().parents[2]
AUDIT_DIR = REPO_ROOT / "docs" / "整理与研究" / "因子研究经验" / "对话审计"
CONV_LEDGER_PATH = AUDIT_DIR / "对话总结账本.jsonl"
DOC_LEDGER_PATH = AUDIT_DIR / "文档总结账本.jsonl"
OVERVIEW_MD_PATH = AUDIT_DIR / "总结进度总览.md"
SPLIT_LIST_DIR = AUDIT_DIR / "清单"

# Allowed 8 summary statuses (+ delta_pending for grown summarized conversations)
SUMMARY_STATUSES: frozenset[str] = frozenset({
    "pending",
    "delta_pending",
    "summarized",
    "covered_by_local_doc",
    "screened_project_only",
    "screened_no_signal",
    "duplicate_absorbed",
    "external_deferred",
    "conflict_reopen",
})

HARD_SKIP_STATUSES: frozenset[str] = frozenset({
    "summarized",
    "covered_by_local_doc",
    "screened_project_only",
    "screened_no_signal",
    "duplicate_absorbed",
    "external_deferred",
})

SCOPE_CLASSES: frozenset[str] = frozenset({
    "general_optimization",
    "project_specific",
    "mixed",
    "external_corpus",
    "none",
    "unclassified",
})

CONV_REQUIRED_FIELDS: frozenset[str] = frozenset({
    "session_id",
    "system",
    "title",
    "created_at_utc",
    "updated_at_utc",
    "parent_session_id",
    "is_subagent",
    "step_or_record_count",
    "research_hit_count",
    "keyword_indexed",
    "content_sha256",
    "priority_tier",
    "summary_status",
    "scope_class",
    "skip_reason",
    "local_doc_refs",
    "summarized_at",
    "summarized_by",
    "contributed_rule_ids",
    "contributed_skill_sections",
    "conflict_rule_ids",
    "conflict_reopen_reason",
    "notes",
})

DOC_REQUIRED_FIELDS: frozenset[str] = frozenset({
    "rel_path",
    "dir_group",
    "doc_tier",
    "size_bytes",
    "content_sha256",
    "summary_status",
    "scope_class",
    "duplicate_of",
    "absorbed_into",
    "skip_reason",
    "summarized_at",
    "summarized_by",
    "conflict_rule_ids",
    "conflict_reopen_reason",
    "notes",
})

# Project-specific leakage patterns that MUST NOT enter general rules in .agents/skills
PROJECT_LEAKAGE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("guangzhou_server", re.compile(r"广州(?:服务器|主库|隔离库|同步|机|数据库|回执|全量)|synced_guangzhou|119\.\d+\.\d+\.\d+", re.I)),
    ("jobos_local_ops", re.compile(r"\bJobOS\b|jobos_|job_os_acceptance|systemd|systemctl|crontab|schtasks|WQ_AGY_Autopilot", re.I)),
    ("route7_route8_local", re.compile(r"路线\s*[⑥⑦⑧]|route\s*[678]|arc_route8|agy_os_autopilot_v1", re.I)),
    ("local_workspace_paths", re.compile(r"c:\\wq\\worldquant|\.scratch[\\/]|legacy_core|wq_research_v2|goal/run_config\.json", re.I)),
    ("personal_inventory_snapshot", re.compile(r"ACTIVE\s*OS\s*=\s*\d+|五席|13席|个人账户席位|SUBMITTABLE_ALPHA_INVENTORY", re.I)),
    ("credential_ref", re.compile(r"Password[\\/]|auth\.json|api[_-]?key|bearer\s+[a-z0-9]", re.I)),
)

# Conversation title/preview heuristics for deterministic L0 pre-screening
AGY_CLI_PROBE_RE = re.compile(
    r"AGY_QUOTA_OK|Reply with exactly|health\s*check|quota\s*probe",
    re.I,
)
AGY_CLI_AUTOPILOT_RE = re.compile(
    r"agy_os_autopilot_v1|路线\s*⑦|AGY\+JobOS\s*全自动锻造|主控\s*Agent",
    re.I,
)
GUARDIAN_RE = re.compile(r"guardian|thread_spawn.*guardian", re.I)
PROJECT_ONLY_TITLE_RE = re.compile(
    r"(?:git\s*(?:push|commit|status|init|merge)|分类提交|推送到\s*github|"
    r"广州服务器|磁盘空间|disk\s*space|ssh|systemd|crontab|定时任务|cron|"
    r"mcp\s*(?:install|配置|安装)|context\s*compress|上下文压缩|技能迁移|"
    r"环境检查|单元测试|pytest|重构|refactor|修复\s*bug|修复\s*notebook|"
    r"初始化并添加|安装依赖|npm\s*install|目录整理|文档归档|归属清单|"
    r"提交计划|submission\s*plan|交接文档|handoff|打磨.*skill|经验复用.*方案|"
    r"dsh|codex\s*cli|模型配置|权限|token|login|登录|网络代理|proxy)",
    re.I,
)
GENERAL_RESEARCH_TITLE_RE = re.compile(
    r"(?:alpha|因子|sharpe|fitness|margin|turnover|decay|neutraliz|中性化|"
    r"换层|算子|operator|dataset|数据集|vector|向量|pc|sc|相关性|降相关|"
    r"稳健|robust|sub.?universe|子池|双2|双二|骨架|skeleton|template|模板|"
    r"回测|optimization|优化|brainstorm|研究|策略|signal|信号|region|地区|"
    r"eur|usa|glb|gbr|ind|asi|kor|hkg|deu|amr|atom|ppa|ra\b|组合|combo|superalpha)",
    re.I,
)

# External deferred directories (Batch 2 per A1 decision)
EXTERNAL_DEFERRED_PREFIXES: tuple[str, ...] = (
    "data/forum_kb/",
    "docs/顾问课堂视频总结/",
    "docs/official_guides/",
    "docs/spc/",
)

# Protected paths that may never be read or written by ledger scripts
_PROTECTED_SUBPATHS: tuple[Path, ...] = (
    REPO_ROOT / "reference",
    REPO_ROOT / "legacy_core" / "Core" / "runtime_data",
)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def assert_safe_path(path: Path) -> Path:
    resolved = path.resolve()
    parts_lower = [p.lower() for p in resolved.parts]
    if "password" in parts_lower:
        raise ValueError(f"禁止访问受保护路径 (Password): {path}")
    if resolved.name.lower() == "auth.json":
        raise ValueError(f"禁止访问凭据文件 (auth.json): {path}")
    for prot in _PROTECTED_SUBPATHS:
        prot_res = prot.resolve()
        if resolved == prot_res or prot_res in resolved.parents:
            raise ValueError(f"禁止访问受保护路径: {path}")
    return resolved


def sha256_normalized(text: str) -> str:
    collapsed = re.sub(r"\s+", " ", (text or "").replace("\u3000", " ")).strip()
    return hashlib.sha256(collapsed.encode("utf-8", errors="replace")).hexdigest()


def should_skip_item(
    record: dict[str, Any],
    *,
    current_content_sha256: str | None = None,
) -> tuple[bool, str]:
    """Enforce the Hard-Skip & Conflict-Reopen invariant.

    Returns (skip: bool, reason: str).
    - conflict_reopen or non-empty conflict_rule_ids -> NEVER skip (must inspect).
    - pending / delta_pending -> NEVER skip.
    - HARD_SKIP_STATUSES:
        - if current_content_sha256 is provided and differs from stored hash
          on a previously summarized item -> do NOT skip (transition to delta_pending).
        - otherwise -> HARD SKIP.
    """
    status = str(record.get("summary_status", "pending"))
    conflicts = record.get("conflict_rule_ids") or []
    if status == "conflict_reopen" or len(conflicts) > 0:
        return False, "conflict_reopen_active"
    if status in {"pending", "delta_pending"}:
        return False, f"status={status}"
    if status in HARD_SKIP_STATUSES:
        old_hash = str(record.get("content_sha256") or "")
        if (
            status == "summarized"
            and current_content_sha256
            and old_hash
            and current_content_sha256 != old_hash
        ):
            return False, "content_changed_delta_pending"
        return True, f"hard_skip:{status}"
    return False, f"unknown_status:{status}"


def mark_conflict_reopen(
    record: dict[str, Any],
    rule_ids: Sequence[str],
    reason: str,
) -> dict[str, Any]:
    """Flip a ledger record into conflict_reopen for targeted re-inspection."""
    updated = dict(record)
    existing = list(updated.get("conflict_rule_ids") or [])
    merged = sorted({*existing, *(r for r in rule_ids if r)})
    if not merged:
        raise ValueError("mark_conflict_reopen requires at least one rule_id")
    updated["conflict_rule_ids"] = merged
    updated["conflict_reopen_reason"] = reason.strip()
    updated["summary_status"] = "conflict_reopen"
    return updated


def resolve_conflict_reopen(
    record: dict[str, Any],
    *,
    restore_status: str = "summarized",
    resolution_note: str = "",
) -> dict[str, Any]:
    """Close conflict_reopen after adjudication and append audit note."""
    if restore_status not in SUMMARY_STATUSES or restore_status == "conflict_reopen":
        raise ValueError(f"invalid restore_status: {restore_status}")
    updated = dict(record)
    prev_rules = updated.get("conflict_rule_ids") or []
    updated["summary_status"] = restore_status
    updated["conflict_rule_ids"] = []
    updated["conflict_reopen_reason"] = ""
    stamp = utc_now_iso()
    note_add = f"[conflict_resolved {stamp} rules={','.join(prev_rules)}] {resolution_note}".strip()
    prev_notes = str(updated.get("notes") or "").strip()
    updated["notes"] = f"{prev_notes} | {note_add}".strip(" |")
    return updated


def detect_project_leakage(text: str) -> list[str]:
    """Return list of project-specific leakage tags found in candidate general text."""
    hits: list[str] = []
    blob = text or ""
    for tag, pattern in PROJECT_LEAKAGE_PATTERNS:
        if pattern.search(blob):
            hits.append(tag)
    return hits


def is_external_deferred_path(rel_path: str) -> bool:
    norm = rel_path.replace("\\", "/").lstrip("./")
    return any(norm.startswith(prefix) for prefix in EXTERNAL_DEFERRED_PREFIXES)


def match_agy_cli_local_docs(
    title: str,
    preview: str,
    local_autopilot_docs: Sequence[str],
    desktop_ids: set[str],
    session_id: str,
) -> tuple[str | None, list[str], str]:
    """Deterministic L0 resolver mapping AGY CLI runs to already-saved local summaries.

    Returns (status_or_none, local_doc_refs, skip_reason).
    """
    t = (title or "").strip()
    p = (preview or "").strip()
    if AGY_CLI_PROBE_RE.search(p) or AGY_CLI_PROBE_RE.search(t):
        return "screened_no_signal", [], "agy_cli_probe_or_healthcheck"

    if AGY_CLI_AUTOPILOT_RE.search(p) or AGY_CLI_AUTOPILOT_RE.search(t):
        refs = [
            "docs/agy_os_autopilot/agy_os_autopilot_log.md",
            "docs/agents/OPTIMIZATION_LEDGER.json",
        ]
        # Attach any explicitly mentioned file path in preview
        for m in re.findall(r"(?:docs|staging|data)[/\\][A-Za-z0-9_.\-/\\]+\.(?:md|json)", p):
            norm = m.replace("\\", "/")
            if norm not in refs:
                refs.append(norm)
        return "covered_by_local_doc", refs[:8], "agy_cli_autopilot_saved_locally"

    if session_id in desktop_ids:
        return "covered_by_local_doc", [f"antigravity_desktop:{session_id}"], "mirrored_in_antigravity_desktop"

    # Explicit local file path cited in preview/title
    explicit_refs: list[str] = []
    for m in re.findall(r"(?:docs|staging|data|\.scratch)[/\\][A-Za-z0-9_.\-/\\]+\.(?:md|json)", p + " " + t):
        norm = m.replace("\\", "/")
        if norm in local_autopilot_docs or norm.startswith("docs/agy_os_autopilot/"):
            if norm not in explicit_refs:
                explicit_refs.append(norm)
    if explicit_refs:
        return "covered_by_local_doc", explicit_refs[:8], "agy_cli_local_doc_reference"

    return None, [], ""


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    out: list[dict[str, Any]] = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        s = line.strip()
        if not s:
            continue
        obj = json.loads(s)
        if not isinstance(obj, dict):
            raise ValueError(f"{path}:{lineno}: expected JSON object")
        out.append(obj)
    return out


def write_jsonl(path: Path, records: Sequence[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in records]
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")


def validate_conv_record(rec: dict[str, Any], label: str) -> list[str]:
    errs: list[str] = []
    missing = sorted(CONV_REQUIRED_FIELDS - rec.keys())
    if missing:
        errs.append(f"{label}: missing fields {missing}")
    if rec.get("summary_status") not in SUMMARY_STATUSES:
        errs.append(f"{label}: invalid summary_status={rec.get('summary_status')!r}")
    if rec.get("scope_class") not in SCOPE_CLASSES:
        errs.append(f"{label}: invalid scope_class={rec.get('scope_class')!r}")
    if rec.get("summary_status") == "conflict_reopen" and not rec.get("conflict_rule_ids"):
        errs.append(f"{label}: conflict_reopen requires non-empty conflict_rule_ids")
    return errs


def validate_doc_record(rec: dict[str, Any], label: str) -> list[str]:
    errs: list[str] = []
    missing = sorted(DOC_REQUIRED_FIELDS - rec.keys())
    if missing:
        errs.append(f"{label}: missing fields {missing}")
    if rec.get("summary_status") not in SUMMARY_STATUSES:
        errs.append(f"{label}: invalid summary_status={rec.get('summary_status')!r}")
    if rec.get("scope_class") not in SCOPE_CLASSES:
        errs.append(f"{label}: invalid scope_class={rec.get('scope_class')!r}")
    if rec.get("summary_status") == "conflict_reopen" and not rec.get("conflict_rule_ids"):
        errs.append(f"{label}: conflict_reopen requires non-empty conflict_rule_ids")
    return errs


def render_overview_and_split_lists(
    conv_records: Sequence[dict[str, Any]],
    doc_records: Sequence[dict[str, Any]],
    *,
    overview_path: Path = OVERVIEW_MD_PATH,
    split_dir: Path = SPLIT_LIST_DIR,
) -> dict[str, Any]:
    """Generate compact executive overview + categorized split lists (anti-bloat)."""
    split_dir.mkdir(parents=True, exist_ok=True)
    now = utc_now_iso()

    conv_by_sys: dict[str, Counter[str]] = {}
    for r in conv_records:
        sys_name = str(r.get("system", "unknown"))
        conv_by_sys.setdefault(sys_name, Counter())[str(r.get("summary_status", "pending"))] += 1

    doc_by_tier: dict[str, Counter[str]] = {}
    for r in doc_records:
        tier = str(r.get("doc_tier", "unknown"))
        doc_by_tier.setdefault(tier, Counter())[str(r.get("summary_status", "pending"))] += 1

    conv_totals = Counter(r["summary_status"] for r in conv_records)
    doc_totals = Counter(r["summary_status"] for r in doc_records)
    conflicts_conv = [r for r in conv_records if r["summary_status"] == "conflict_reopen" or r.get("conflict_rule_ids")]
    conflicts_doc = [r for r in doc_records if r["summary_status"] == "conflict_reopen" or r.get("conflict_rule_ids")]

    status_order = [
        "summarized",
        "covered_by_local_doc",
        "duplicate_absorbed",
        "screened_project_only",
        "screened_no_signal",
        "external_deferred",
        "pending",
        "delta_pending",
        "conflict_reopen",
    ]

    lines: list[str] = [
        "# WorldQuant Brain 对话与本地文档总结进度总览",
        "",
        f"- 更新时间（UTC）：`{now}`",
        "- 机器可读权威账本：[对话总结账本.jsonl](对话总结账本.jsonl) · [文档总结账本.jsonl](文档总结账本.jsonl)",
        "- 防重复纪律：处于 `summarized` / `covered_by_local_doc` / `duplicate_absorbed` / `screened_project_only` / `screened_no_signal` / `external_deferred` 且指纹未变者**永久跳过**；仅当发生规则冲突时触发 `conflict_reopen` 定向回查。",
        "",
        "## 一、全量对话状态分布",
        "",
        "| 来源 | 总计 | 已总结 | 本地已有总结 | 纯项目跳过 | 无信号跳过 | 待总结 | 增量待查 | 冲突重开 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for sys_name in sorted(conv_by_sys):
        c = conv_by_sys[sys_name]
        tot = sum(c.values())
        lines.append(
            f"| `{sys_name}` | {tot} | {c['summarized']} | {c['covered_by_local_doc']} | "
            f"{c['screened_project_only']} | {c['screened_no_signal']} | {c['pending']} | "
            f"{c['delta_pending']} | {c['conflict_reopen']} |"
        )
    lines.append(
        f"| **合计** | **{len(conv_records)}** | **{conv_totals['summarized']}** | "
        f"**{conv_totals['covered_by_local_doc']}** | **{conv_totals['screened_project_only']}** | "
        f"**{conv_totals['screened_no_signal']}** | **{conv_totals['pending']}** | "
        f"**{conv_totals['delta_pending']}** | **{conv_totals['conflict_reopen']}** |"
    )

    lines += [
        "",
        "## 二、全仓本地 Markdown 文档状态分布",
        "",
        "| 文档分层 `doc_tier` | 总计 | 已总结 | 重复已吸收 | 纯项目保留 | 无信号/归档 | 外部暂缓 | 待总结 | 冲突重开 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for tier in sorted(doc_by_tier):
        c = doc_by_tier[tier]
        tot = sum(c.values())
        lines.append(
            f"| `{tier}` | {tot} | {c['summarized']} | {c['duplicate_absorbed']} | "
            f"{c['screened_project_only']} | {c['screened_no_signal']} | {c['external_deferred']} | "
            f"{c['pending'] + c['delta_pending']} | {c['conflict_reopen']} |"
        )
    lines.append(
        f"| **合计** | **{len(doc_records)}** | **{doc_totals['summarized']}** | "
        f"**{doc_totals['duplicate_absorbed']}** | **{doc_totals['screened_project_only']}** | "
        f"**{doc_totals['screened_no_signal']}** | **{doc_totals['external_deferred']}** | "
        f"**{doc_totals['pending'] + doc_totals['delta_pending']}** | **{doc_totals['conflict_reopen']}** |"
    )

    lines += [
        "",
        "## 三、冲突重开告警（仅冲突时回查原对话/原文档）",
        "",
        f"- 冲突对话数：**{len(conflicts_conv)}**；冲突文档数：**{len(conflicts_doc)}**。",
    ]
    if conflicts_conv or conflicts_doc:
        lines.append("")
        lines.append("| 类型 | ID / 路径 | 冲突规则 | 触发原因 |")
        lines.append("|---|---|---|---|")
        for r in conflicts_conv[:50]:
            lines.append(f"| 对话 (`{r['system']}`) | `{r['session_id']}` | `{','.join(r.get('conflict_rule_ids', []))}` | {r.get('conflict_reopen_reason', '')} |")
        for r in conflicts_doc[:50]:
            lines.append(f"| 文档 | `{r['rel_path']}` | `{','.join(r.get('conflict_rule_ids', []))}` | {r.get('conflict_reopen_reason', '')} |")

    lines += [
        "",
        "## 四、按来源拆分的明细清单（防单体文档膨胀）",
        "",
        "- [Codex 对话明细清单](清单/清单_Codex.md)",
        "- [Antigravity Desktop 对话明细清单](清单/清单_AGY_Desktop.md)",
        "- [Antigravity CLI 本地关联与明细清单](清单/清单_AGY_CLI.md)",
        "- [本地核心文档筛选与去重清单](清单/清单_本地文档.md)",
        "",
    ]
    overview_path.write_text("\n".join(lines), encoding="utf-8")

    # Render split lists (capped cleanly per status bucket so each stays readable)
    _write_conv_split_list(
        split_dir / "清单_Codex.md",
        "Codex 对话总结状态清单",
        [r for r in conv_records if r["system"] == "codex"],
        status_order,
    )
    _write_conv_split_list(
        split_dir / "清单_AGY_Desktop.md",
        "Antigravity Desktop 对话总结状态清单",
        [r for r in conv_records if r["system"] == "antigravity_desktop"],
        status_order,
    )
    _write_conv_split_list(
        split_dir / "清单_AGY_CLI.md",
        "Antigravity CLI 对话本地关联与状态清单",
        [r for r in conv_records if r["system"] == "antigravity_cli"],
        status_order,
    )
    _write_doc_split_list(
        split_dir / "清单_本地文档.md",
        doc_records,
    )

    return {
        "conv_total": len(conv_records),
        "conv_by_status": dict(conv_totals),
        "doc_total": len(doc_records),
        "doc_by_status": dict(doc_totals),
        "conflicts": len(conflicts_conv) + len(conflicts_doc),
    }


def _esc(val: Any, limit: int = 72) -> str:
    s = re.sub(r"[\r\n|]+", " ", str(val or "")).strip()
    # Neutralize raw markdown link syntax in arbitrary conversation titles
    s = s.replace("[", "(").replace("]", ")")
    return s[:limit] + ("…" if len(s) > limit else "")


def _write_conv_split_list(
    out_path: Path,
    heading: str,
    rows: Sequence[dict[str, Any]],
    status_order: Sequence[str],
) -> None:
    counts = Counter(r["summary_status"] for r in rows)
    lines = [
        f"# {heading}",
        "",
        f"总计：**{len(rows)}** 条｜" + " · ".join(f"`{k}`: {counts[k]}" for k in status_order if counts[k]),
        "",
    ]
    for st in ("conflict_reopen", "summarized", "pending", "delta_pending", "covered_by_local_doc", "screened_project_only", "screened_no_signal"):
        subset = [r for r in rows if r["summary_status"] == st]
        if not subset:
            continue
        subset.sort(key=lambda x: (x.get("priority_tier", "Z"), -(x.get("research_hit_count") or 0), x.get("updated_at_utc") or ""), reverse=False)
        lines.append(f"## `{st}`（{len(subset)} 条）")
        lines.append("")
        if st in {"screened_no_signal", "covered_by_local_doc", "screened_project_only"} and len(subset) > 40:
            reason_cnt = Counter(r.get("skip_reason") or "unspecified" for r in subset)
            lines.append("按原因汇总：" + "；".join(f"`{k}`={v}" for k, v in reason_cnt.most_common(10)))
            lines.append("")
        lines.append("| Session ID | 档 | 命中 | 标题 | 归属/本地关联/跳过原因 | 贡献规则 |")
        lines.append("|---|---|---:|---|---|---|")
        cap = 120 if st in {"summarized", "pending", "delta_pending", "conflict_reopen"} else 35
        for r in subset[:cap]:
            info = r.get("skip_reason") or (",".join(r.get("local_doc_refs") or [])[:50]) or r.get("scope_class")
            rules = ",".join(r.get("contributed_rule_ids") or [])[:40]
            lines.append(
                f"| `{r['session_id'][:12]}` | {r.get('priority_tier','-')} | {r.get('research_hit_count',0)} | "
                f"{_esc(r.get('title') or '(无标题)', 48)} | {_esc(info, 56)} | {_esc(rules, 36)} |"
            )
        if len(subset) > cap:
            lines.append(f"\n> 其余 {len(subset) - cap} 条见 `对话总结账本.jsonl`。")
        lines.append("")
    out_path.write_text("\n".join(lines), encoding="utf-8")


def _write_doc_split_list(out_path: Path, rows: Sequence[dict[str, Any]]) -> None:
    counts = Counter(r["summary_status"] for r in rows)
    lines = [
        "# 本地 Markdown 文档筛选、去重与总结状态清单",
        "",
        f"总计：**{len(rows)}** 份｜" + " · ".join(f"`{k}`: {v}" for k, v in counts.most_common()),
        "",
    ]
    for st in ("conflict_reopen", "summarized", "pending", "duplicate_absorbed", "screened_project_only", "external_deferred", "screened_no_signal"):
        subset = [r for r in rows if r["summary_status"] == st]
        if not subset:
            continue
        lines.append(f"## `{st}`（{len(subset)} 份）")
        lines.append("")
        if st in {"external_deferred", "screened_project_only"} and len(subset) > 40:
            by_grp = Counter(r.get("dir_group", "") for r in subset)
            lines.append("按目录分组：" + "；".join(f"`{k}`={v}" for k, v in by_grp.most_common(12)))
            lines.append("")
        lines.append("| 路径 | 分层 | 归属 | 重复/吸收/跳过说明 |")
        lines.append("|---|---|---|---|")
        cap = 150 if st in {"summarized", "pending", "duplicate_absorbed", "conflict_reopen"} else 30
        for r in subset[:cap]:
            detail = r.get("duplicate_of") or (",".join(r.get("absorbed_into") or [])) or r.get("skip_reason") or ""
            lines.append(
                f"| `{_esc(r['rel_path'], 68)}` | `{r.get('doc_tier','')}` | `{r.get('scope_class','')}` | {_esc(detail, 56)} |"
            )
        if len(subset) > cap:
            lines.append(f"\n> 其余 {len(subset) - cap} 份见 `文档总结账本.jsonl`。")
        lines.append("")
    out_path.write_text("\n".join(lines), encoding="utf-8")
