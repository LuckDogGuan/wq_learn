#!/usr/bin/env python3
"""Stage 2 batch preparer for dsh-flash (effort=high) small-batch semantic extraction.

Reads ONLY `pending` / `delta_pending` / `conflict_reopen` entries from:
- `docs/整理与研究/因子研究经验/对话审计/对话总结账本.jsonl`
- `docs/整理与研究/因子研究经验/对话审计/文档总结账本.jsonl`

Extracts redacted, bounded digests into `.scratch/dsh_summary_batches/inputs/`
(never committed to Git), attaches a compact index of the current `.agents/skills`
rules, and pre-creates disjoint `.scratch/dsh_cwd/<batch_id>/` directories to avoid
DSH cwd advisory lock collisions.
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import experience_incremental_scan as eis  # noqa: E402
import factor_history_audit as fha  # noqa: E402
import summary_ledger_lib as sll  # noqa: E402

REPO_ROOT = sll.REPO_ROOT
HOME_DIR = Path.home()
RULES_JSONL = REPO_ROOT / ".agents" / "skills" / "worldquant-experience-reuse" / "references" / "rules.jsonl"
DEFAULT_BATCH_ROOT = REPO_ROOT / ".scratch" / "dsh_summary_batches"
DEFAULT_CWD_ROOT = REPO_ROOT / ".scratch" / "dsh_cwd"
DEFAULT_OUT_ROOT = REPO_ROOT / ".scratch" / "dsh_extract_out"

UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)


def build_compact_rules_index(rules_path: Path = RULES_JSONL) -> list[dict[str, Any]]:
    compact: list[dict[str, Any]] = []
    for r in sll.read_jsonl(rules_path):
        compact.append({
            "id": r.get("id", ""),
            "category": r.get("category", ""),
            "generality": r.get("generality", ""),
            "status": r.get("status", ""),
            "rule": str(r.get("rule") or "")[:180],
        })
    return compact


def _index_codex_rollout_paths(home_dir: Path = HOME_DIR) -> dict[str, Path]:
    paths: dict[str, Path] = {}
    base = home_dir / ".codex"
    for folder in (base / "sessions", base / "archived_sessions"):
        if not folder.is_dir():
            continue
        for p in folder.rglob("rollout-*"):
            ids = UUID_RE.findall(p.name)
            if ids:
                paths[ids[-1].lower()] = p
    return paths


def _extract_codex_digest(rollout_path: Path, max_chars: int = 4500) -> str:
    snippets: list[str] = []
    total = 0
    try:
        with fha.codex_stream(rollout_path) as fh:
            for raw_line in fh:
                if total >= max_chars:
                    break
                try:
                    obj = json.loads(raw_line)
                except Exception:
                    continue
                if not isinstance(obj, dict) or obj.get("type") != "response_item":
                    continue
                payload = obj.get("payload") or {}
                if not isinstance(payload, dict) or payload.get("type") != "message":
                    continue
                role = payload.get("role")
                if role not in {"user", "assistant"}:
                    continue
                txt = fha.codex_text(payload.get("content"))
                cleaned = eis.clean_message_text(txt, role)
                if not cleaned or len(cleaned) < 12:
                    continue
                if role == "assistant" and not sll.GENERAL_RESEARCH_TITLE_RE.search(cleaned):
                    continue
                redacted = eis.redact_sensitive(cleaned)
                chunk = f"[{role}] {redacted[:700]}"
                snippets.append(chunk)
                total += len(chunk)
    except Exception as exc:
        return f"[read_error: {type(exc).__name__}]"
    return "\n".join(snippets)[:max_chars]


def _extract_agy_digest(system: str, session_id: str, home_dir: Path = HOME_DIR, max_chars: int = 4500) -> str:
    sub = ".gemini/antigravity" if system == "antigravity_desktop" else ".gemini/antigravity-cli"
    base = home_dir / sub
    snippets: list[str] = []
    total = 0

    # 1. Try trajectory .db (verified schema in factor_history_audit.py)
    db_p = base / "conversations" / f"{session_id}.db"
    if db_p.is_file():
        try:
            with sqlite3.connect(db_p.resolve().as_uri() + "?mode=ro", uri=True) as conn:
                for _idx, step_type, payload in conn.execute(
                    "select idx, step_type, step_payload from steps where step_type in (14,15,101) order by idx"
                ):
                    if total >= max_chars or not payload:
                        break
                    try:
                        for role, text, _ in fha.pb_messages(payload, step_type):
                            if role not in {"user", "assistant"}:
                                continue
                            cleaned = eis.clean_message_text(text, role)
                            if not cleaned or len(cleaned) < 12:
                                continue
                            if role == "assistant" and not sll.GENERAL_RESEARCH_TITLE_RE.search(cleaned):
                                continue
                            chunk = f"[{role}] {eis.redact_sensitive(cleaned)[:700]}"
                            snippets.append(chunk)
                            total += len(chunk)
                    except ValueError:
                        continue
        except Exception:
            pass

    # 2. Fallback to conversation_summaries.db FTS (user_body / agent_body)
    if not snippets:
        sum_db = base / "conversation_summaries.db"
        if sum_db.is_file():
            try:
                with sqlite3.connect(sum_db.resolve().as_uri() + "?mode=ro", uri=True) as conn:
                    row = conn.execute(
                        "select title, preview from conversation_summaries where conversation_id = ?",
                        (session_id,),
                    ).fetchone()
                    if row:
                        snippets.append(f"[title] {eis.redact_sensitive(str(row[0] or ''))}")
                        snippets.append(f"[preview] {eis.redact_sensitive(str(row[1] or ''))[:1000]}")
                    for user_body, agent_body in conn.execute(
                        "select user_body, agent_body from conversations_fts where conversation_id = ? order by chunk_index limit 10",
                        (session_id,),
                    ).fetchall():
                        if total >= max_chars:
                            break
                        for role, body in (("user", user_body), ("assistant", agent_body)):
                            cleaned = eis.redact_sensitive(str(body or "")).strip()
                            if len(cleaned) >= 16 and (role == "user" or sll.GENERAL_RESEARCH_TITLE_RE.search(cleaned)):
                                chunk = f"[fts:{role}] {cleaned[:700]}"
                                snippets.append(chunk)
                                total += len(chunk)
            except Exception as exc:
                snippets.append(f"[fts_error: {type(exc).__name__}]")

    # 3. Supplement with brain markdown artifacts if still under budget
    brain_dir = base / "brain" / session_id
    if brain_dir.is_dir() and total < max_chars:
        for md in sorted(brain_dir.glob("*.md"))[:2]:
            if md.name.startswith("."):
                continue
            try:
                txt = eis.redact_sensitive(md.read_text(encoding="utf-8", errors="replace"))[:1200]
                snippets.append(f"[artifact:{md.name}] {txt}")
                total += len(txt)
            except Exception:
                pass

    return "\n".join(snippets)[:max_chars]


def _extract_doc_digest(rel_path: str, max_chars: int = 5000) -> str:
    p = REPO_ROOT / rel_path
    sll.assert_safe_path(p)
    if not p.is_file():
        return "[missing_file]"
    raw = p.read_text(encoding="utf-8", errors="replace")
    redacted = eis.redact_sensitive(raw)
    if len(redacted) <= max_chars:
        return redacted
    head = redacted[: int(max_chars * 0.7)]
    tail = redacted[-int(max_chars * 0.28) :]
    return f"{head}\n\n...[truncated {len(redacted) - max_chars} chars]...\n\n{tail}"


def prepare_batches(
    *,
    conv_batch_size: int = 6,
    doc_batch_size: int = 8,
    tiers: tuple[str, ...] = ("A", "B"),
    batch_root: Path = DEFAULT_BATCH_ROOT,
    cwd_root: Path = DEFAULT_CWD_ROOT,
    out_root: Path = DEFAULT_OUT_ROOT,
) -> dict[str, Any]:
    inputs_dir = batch_root / "inputs"
    inputs_dir.mkdir(parents=True, exist_ok=True)
    cwd_root.mkdir(parents=True, exist_ok=True)
    out_root.mkdir(parents=True, exist_ok=True)

    rules_index = build_compact_rules_index()
    (batch_root / "existing_rules_compact.json").write_text(
        json.dumps(rules_index, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    conv_rows = sll.read_jsonl(sll.CONV_LEDGER_PATH)
    doc_rows = sll.read_jsonl(sll.DOC_LEDGER_PATH)
    codex_paths = _index_codex_rollout_paths()

    # Select pending / delta_pending / conflict_reopen conversations in requested tiers
    pending_convs = [
        r for r in conv_rows
        if not sll.should_skip_item(r)[0]
        and (r["summary_status"] == "conflict_reopen" or r.get("priority_tier") in tiers)
    ]
    pending_convs.sort(
        key=lambda r: (
            0 if r["summary_status"] == "conflict_reopen" else 1,
            r.get("priority_tier", "Z"),
            -(r.get("research_hit_count") or 0),
            r.get("system", ""),
        )
    )

    pending_docs = [r for r in doc_rows if not sll.should_skip_item(r)[0]]
    pending_docs.sort(key=lambda r: (r.get("dir_group", ""), r.get("rel_path", "")))

    batches: list[dict[str, Any]] = []

    # Build doc batches (group by dir_group for topical coherence)
    for idx in range(0, len(pending_docs), doc_batch_size):
        chunk = pending_docs[idx : idx + doc_batch_size]
        bid = f"doc_b{(idx // doc_batch_size) + 1:02d}"
        items = []
        for r in chunk:
            items.append({
                "item_type": "doc",
                "item_id": r["rel_path"],
                "dir_group": r["dir_group"],
                "size_bytes": r["size_bytes"],
                "current_scope": r["scope_class"],
                "existing_absorbed_into": r.get("absorbed_into") or [],
                "digest": _extract_doc_digest(r["rel_path"]),
            })
        in_path = inputs_dir / f"{bid}.json"
        out_path = out_root / f"{bid}.json"
        cwd_path = cwd_root / bid
        cwd_path.mkdir(parents=True, exist_ok=True)
        in_path.write_text(json.dumps({"batch_id": bid, "kind": "doc", "items": items}, ensure_ascii=False, indent=2), encoding="utf-8")
        batches.append({
            "batch_id": bid,
            "kind": "doc",
            "count": len(items),
            "input_path": str(in_path),
            "output_path": str(out_path),
            "cwd_path": str(cwd_path),
        })

    # Build conversation batches
    for idx in range(0, len(pending_convs), conv_batch_size):
        chunk = pending_convs[idx : idx + conv_batch_size]
        bid = f"conv_b{(idx // conv_batch_size) + 1:02d}"
        items = []
        for r in chunk:
            sys_name = r["system"]
            sid = r["session_id"]
            if sys_name == "codex":
                rp = codex_paths.get(sid.lower())
                digest = _extract_codex_digest(rp) if rp else "[rollout_not_found]"
            else:
                digest = _extract_agy_digest(sys_name, sid)
            items.append({
                "item_type": "conversation",
                "item_id": f"{sys_name}:{sid}",
                "system": sys_name,
                "session_id": sid,
                "title": r.get("title", ""),
                "priority_tier": r.get("priority_tier", ""),
                "research_hit_count": r.get("research_hit_count", 0),
                "existing_rule_ids": r.get("contributed_rule_ids") or [],
                "digest": digest,
            })
        in_path = inputs_dir / f"{bid}.json"
        out_path = out_root / f"{bid}.json"
        cwd_path = cwd_root / bid
        cwd_path.mkdir(parents=True, exist_ok=True)
        in_path.write_text(json.dumps({"batch_id": bid, "kind": "conversation", "items": items}, ensure_ascii=False, indent=2), encoding="utf-8")
        batches.append({
            "batch_id": bid,
            "kind": "conversation",
            "count": len(items),
            "input_path": str(in_path),
            "output_path": str(out_path),
            "cwd_path": str(cwd_path),
        })

    manifest = {
        "tiers": list(tiers),
        "pending_docs_total": len(pending_docs),
        "pending_convs_selected": len(pending_convs),
        "doc_batches": sum(1 for b in batches if b["kind"] == "doc"),
        "conv_batches": sum(1 for b in batches if b["kind"] == "conversation"),
        "existing_rules_path": str(batch_root / "existing_rules_compact.json"),
        "batches": batches,
    }
    (batch_root / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Prepare redacted small batches for dsh-flash extraction.")
    ap.add_argument("--conv-batch-size", type=int, default=6)
    ap.add_argument("--doc-batch-size", type=int, default=8)
    ap.add_argument("--tiers", default="A,B", help="Comma-separated priority tiers to batch (e.g. A,B or A,B,C)")
    args = ap.parse_args(argv)
    tiers = tuple(t.strip().upper() for t in args.tiers.split(",") if t.strip())
    manifest = prepare_batches(
        conv_batch_size=args.conv_batch_size,
        doc_batch_size=args.doc_batch_size,
        tiers=tiers,
    )
    print(json.dumps({k: v for k, v in manifest.items() if k != "batches"}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
