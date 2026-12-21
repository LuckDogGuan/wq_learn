#!/usr/bin/env python3
"""Incremental, read-only conversation scan and proposal builder (S6).

This CLI discovers candidate conversations from a declared source index (or the
live Codex / Antigravity indices), filters them by WorldQuant workspace, idle
threshold, watermark and exclusions, deterministically extracts reusable clue
candidates (no LLM / no network), deduplicates by normalized SHA-256 text
fingerprints and emits a Markdown proposal with one case card per session.

Hard safety rules:
- raw session containers are opened read-only and never modified;
- ``Password/`` and ``auth.json`` are never read or written;
- ``rules.jsonl`` is never written and L1 is never auto-merged;
- no network / platform API calls are made;
- dry-run is the default; the watermark only advances with an explicit
  ``--advance-watermark`` flag;
- no scheduler / cron / Windows task is created or modified.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import re
import sqlite3
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

# Reuse the read-only container readers and injection stripper from the
# existing audit script instead of duplicating protocol parsing logic.
import factor_history_audit as fha  # noqa: E402

REPO_ROOT = _SCRIPT_DIR.parents[1]
DEFAULT_SOURCES_JSON = (
    REPO_ROOT
    / "docs"
    / "整理与研究"
    / "因子研究经验"
    / "对话审计"
    / "对话来源索引.jsonl"
)
DEFAULT_WATERMARK_JSON = (
    REPO_ROOT
    / "docs"
    / "整理与研究"
    / "因子研究经验"
    / "对话审计"
    / "增量水位.json"
)
DEFAULT_OUTPUT_DIR = REPO_ROOT / "docs" / "agy_os_autopilot" / "learn_proposals"

SCHEMA_VERSION = 1
DEFAULT_IDLE_THRESHOLD_HOURS = 2.0
DEFAULT_MAX_SESSIONS = 200

SYSTEM_CODEX = "codex"
SYSTEM_AGY_DESKTOP = "antigravity_desktop"
SYSTEM_AGY_CLI = "antigravity_cli"
KNOWN_SYSTEMS = (SYSTEM_CODEX, SYSTEM_AGY_DESKTOP, SYSTEM_AGY_CLI)

_PROTECTED_SUBPATHS = (
    REPO_ROOT / "reference",
    REPO_ROOT / "legacy_core" / "Core" / "runtime_data",
)

# ---------------------------------------------------------------------------
# Safety guards
# ---------------------------------------------------------------------------


def assert_safe_path(path: Path, *, for_write: bool = False) -> Path:
    """Reject protected credential / runtime paths and L1 rule writes."""
    resolved = path.resolve()
    lower_parts = [p.lower() for p in resolved.parts]
    if "password" in lower_parts:
        raise ValueError(f"禁止访问受保护路径（Password）: {path}")
    if resolved.name.lower() == "auth.json":
        raise ValueError(f"禁止访问凭据文件 auth.json: {path}")
    if for_write and resolved.name.lower() in {"rules.jsonl", "rules.json"}:
        raise ValueError("禁止写入 L1 规则库 rules.jsonl")
    for protected in _PROTECTED_SUBPATHS:
        protected_resolved = protected.resolve()
        if resolved == protected_resolved or protected_resolved in resolved.parents:
            raise ValueError(f"禁止访问受保护路径: {path}")
    return resolved


# ---------------------------------------------------------------------------
# Time helpers
# ---------------------------------------------------------------------------


def parse_timestamp(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(float(value), tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    text = str(value).strip()
    if not text:
        return None
    text = text.replace("Z", "+00:00")
    match = re.match(
        r"^(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2}:\d{2})(?:\.(\d+))?(.*)$",
        text,
    )
    if match:
        date_part, time_part, frac, rest = match.groups()
        frac = ((frac or "")[:6]).ljust(6, "0")
        rest = (rest or "").strip() or "+00:00"
        normalized = f"{date_part}T{time_part}.{frac}{rest}"
        try:
            dt = datetime.fromisoformat(normalized)
        except ValueError:
            return None
    else:
        try:
            dt = datetime.fromisoformat(text)
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def format_timestamp(value: datetime | None) -> str | None:
    if value is None:
        return None
    dt = value.astimezone(timezone.utc)
    if dt.microsecond:
        return dt.isoformat(timespec="microseconds")
    return dt.isoformat(timespec="seconds")


def normalize_system(value: Any) -> str:
    raw = str(value or "").strip().lower().replace("-", "_").replace(" ", "_")
    if raw in {"codex"}:
        return SYSTEM_CODEX
    if raw in {"antigravity", "antigravity_desktop", "agy_desktop", "antigravity_desktop_app"}:
        return SYSTEM_AGY_DESKTOP
    if raw in {"antigravity_cli", "agy_cli", "antigravitycli"}:
        return SYSTEM_AGY_CLI
    if "cli" in raw and "antigravity" in raw:
        return SYSTEM_AGY_CLI
    if "antigravity" in raw:
        return SYSTEM_AGY_DESKTOP
    if "codex" in raw:
        return SYSTEM_CODEX
    return raw or "unknown"


# ---------------------------------------------------------------------------
# Text cleaning, redaction, fingerprinting
# ---------------------------------------------------------------------------

_ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\ufeff\x00]")
_INJECTION_BLOCK_RE = re.compile(
    r"<(environment_context|skills_instructions|permissions instructions|"
    r"user_instructions|system-reminder|INSTRUCTIONS)>.*?</\1>",
    re.I | re.S,
)
_INJECTION_HEADER_LINE_RE = re.compile(r"(?im)^\s*#\s*AGENTS\.md\s+instructions.*$")
_INJECTION_TAG_LINE_RE = re.compile(
    r"(?im)^\s*</?(?:INSTRUCTIONS|environment_context|skills_instructions|"
    r"permissions instructions|user_instructions|system-reminder)[^>]*>.*$"
)

_REDACTIONS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?i)\b(Bearer)\s+[A-Za-z0-9._\-]{6,}"), r"\1 [REDACTED]"),
    (
        re.compile(r"(?i)\b([A-Z0-9_]*PASSWORD[A-Z0-9_]*)\s*[:=]\s*[^\s,，。;；]+"),
        r"\1=[REDACTED]",
    ),
    (
        re.compile(
            r"(?i)\b(password|passwd|pwd|passcode|secret|client[_-]?secret|token|"
            r"api[_-]?key|access[_-]?token|refresh[_-]?token|authorization|cookie)"
            r"\s*[:=：]\s*[^\s,，。;；]{2,}"
        ),
        r"\1=[REDACTED]",
    ),
    (
        re.compile(r"(密码|口令|密钥|令牌)\s*(?:是|为|[:=：])\s*[^\s,，。;；]{2,}"),
        r"\1=[REDACTED]",
    ),
    (
        re.compile(r"(?i)\b(?:sk|ghp|gho|ghu|ghs|github_pat|xox[baprs])[-_][A-Za-z0-9_\-]{8,}\b"),
        "[REDACTED_TOKEN]",
    ),
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "[REDACTED_EMAIL]"),
    (re.compile(r"https?://[^/\s:@]+:[^/\s@]+@[^\s]+"), "[REDACTED_URL]"),
    (
        re.compile(
            r"(?i)(?:[A-Za-z]:[\\/]|/)[^\"'<>|\n\r，。；;、()（）]{0,200}?[\\/](?:Password|auth\.json)"
            r"(?:[\\/][A-Za-z0-9_.\-\\/~]*)?"
        ),
        "[REDACTED_PATH]",
    ),
    (re.compile(r"(?i)(?:^|[\s(（])Password[\\/][A-Za-z0-9_.\-\\/~]*"), "[REDACTED_PATH]"),
    (re.compile(r"(?i)\bauth\.json\b"), "[REDACTED_FILE]"),
)


def redact_sensitive(text: str) -> str:
    out = text or ""
    for pattern, replacement in _REDACTIONS:
        out = pattern.sub(replacement, out)
    return out


def clean_message_text(text: str, role: str) -> str:
    """Filter system / AGENTS injections and normalize whitespace."""
    if role not in {"user", "assistant"} or not isinstance(text, str):
        return ""
    cleaned = _ZERO_WIDTH_RE.sub("", text)
    if role == "user" and re.match(r"^\s*#\s*AGENTS\.md\s+instructions", cleaned, re.I):
        cleaned = fha.strip_injected(cleaned)
    cleaned = _INJECTION_BLOCK_RE.sub(" ", cleaned)
    lines: list[str] = []
    for line in cleaned.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if _INJECTION_HEADER_LINE_RE.match(line) or _INJECTION_TAG_LINE_RE.match(line):
            continue
        lines.append(line)
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def normalize_for_fingerprint(text: str) -> str:
    collapsed = re.sub(r"\s+", " ", (text or "").replace("\u3000", " ")).strip()
    return collapsed.casefold()


def fingerprint_text(text: str) -> str:
    return hashlib.sha256(normalize_for_fingerprint(text).encode("utf-8")).hexdigest()


def truncate_text(text: str, limit: int) -> str:
    collapsed = re.sub(r"\s+", " ", (text or "")).strip()
    if len(collapsed) <= limit:
        return collapsed
    return collapsed[: max(1, limit - 1)].rstrip() + "…"


def split_sentences(text: str) -> list[str]:
    sentences: list[str] = []
    for block in re.split(r"\n+", text):
        block = block.strip()
        if not block:
            continue
        for part in re.split(r"(?<=[。！？；;!?])\s*", block):
            part = part.strip().lstrip("-*•").strip()
            part = re.sub(r"^#{1,6}\s*", "", part)
            part = re.sub(r"\s+", " ", part).strip()
            if part:
                sentences.append(part)
    return sentences


# ---------------------------------------------------------------------------
# Source index loading and live discovery
# ---------------------------------------------------------------------------


def _first_present(raw: dict, keys: Sequence[str]) -> Any:
    for key in keys:
        value = raw.get(key)
        if value not in (None, ""):
            return value
    return None


def normalize_session_entry(
    raw: dict,
    *,
    index_path: Path | None,
    doc_scope: str | None = None,
) -> dict:
    session_id = str(_first_present(raw, ("id", "conversation_id", "session_id")) or "").strip()
    system = normalize_system(_first_present(raw, ("system", "source_system", "app")))
    ts_raw = _first_present(
        raw,
        ("last_event_timestamp", "updated_at_utc", "last_modified", "updated_at", "timestamp"),
    )
    last_ts = parse_timestamp(ts_raw)
    inline_events = None
    if isinstance(raw.get("events"), list):
        inline_events = raw["events"]
    elif isinstance(raw.get("messages"), list):
        inline_events = raw["messages"]
    if last_ts is None and inline_events:
        event_times = [
            parse_timestamp(ev.get("timestamp") or ev.get("time") or ev.get("created_at"))
            for ev in inline_events
            if isinstance(ev, dict)
        ]
        event_times = [x for x in event_times if x is not None]
        if event_times:
            last_ts = max(event_times)
    workspace = str(
        _first_present(raw, ("workspace", "workspace_uris", "workspace_uri", "cwd", "project_path"))
        or ""
    )
    if workspace:
        is_worldquant = "worldquant" in workspace.casefold()
    else:
        is_worldquant = (
            raw.get("worldquant") is True
            or str(raw.get("scope") or "").casefold() == "worldquant"
            or (doc_scope or "").casefold() == "worldquant"
            or (index_path is not None and index_path.name == "对话来源索引.jsonl")
        )
    source = str(
        _first_present(raw, ("source", "path", "container", "source_path", "rollout_path")) or ""
    )
    return {
        "id": session_id,
        "system": system,
        "title": redact_sensitive(fha.safe_title(str(raw.get("title") or ""))),
        "source": source,
        "last_event_timestamp": last_ts,
        "created_at": parse_timestamp(raw.get("created_at_utc") or raw.get("created_at")),
        "workspace": workspace,
        "is_worldquant": is_worldquant,
        "index_status": str(raw.get("status") or ""),
        "excluded": bool(raw.get("excluded")) or raw.get("status") == "excluded_current_audit",
        "inline_events": inline_events,
        "raw": raw,
    }


def load_source_sessions(path: Path) -> list[dict]:
    resolved = assert_safe_path(path)
    if not resolved.is_file():
        raise ValueError(f"来源索引不存在: {path}")
    text = resolved.read_text(encoding="utf-8-sig")
    raw_sessions: list[dict] = []
    doc_scope: str | None = None
    if resolved.suffix.lower() == ".jsonl":
        for line_no, line in enumerate(text.splitlines(), 1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"来源索引第 {line_no} 行不是合法 JSON: {exc}") from exc
            if isinstance(obj, dict):
                raw_sessions.append(obj)
    else:
        doc: Any = None
        try:
            doc = json.loads(text)
        except json.JSONDecodeError:
            doc = None
        if isinstance(doc, dict) and isinstance(doc.get("sessions"), list):
            doc_scope = str(doc.get("scope") or "") or None
            raw_sessions = [item for item in doc["sessions"] if isinstance(item, dict)]
        elif isinstance(doc, list):
            raw_sessions = [item for item in doc if isinstance(item, dict)]
        else:
            for line in text.splitlines():
                line = line.strip()
                if not line:
                    continue
                obj = json.loads(line)
                if isinstance(obj, dict):
                    raw_sessions.append(obj)
    sessions = [
        normalize_session_entry(raw, index_path=resolved, doc_scope=doc_scope)
        for raw in raw_sessions
    ]
    return [session for session in sessions if session["id"]]


def discover_live_sessions(home: Path | None = None) -> list[dict]:
    """Read-only discovery from local Codex / Antigravity indices."""
    home = home or Path.home()
    raw_entries: list[dict] = []

    codex_base = home / ".codex"
    state_db = codex_base / "state_5.sqlite"
    if state_db.is_file():
        try:
            assert_safe_path(state_db)
            with contextlib.closing(fha.ro(state_db)) as conn:
                rows = conn.execute(
                    "select id, rollout_path, title, created_at, updated_at, cwd, git_origin_url "
                    "from threads where lower(coalesce(cwd,'')) like '%worldquant%' "
                    "or lower(coalesce(git_origin_url,'')) like '%worldquant%'"
                ).fetchall()
            path_by_id: dict[str, Path] = {}
            for folder in (codex_base / "sessions", codex_base / "archived_sessions"):
                if folder.is_dir():
                    for candidate in folder.rglob("rollout-*"):
                        ids = fha.UUID.findall(candidate.name)
                        if ids:
                            path_by_id[ids[-1]] = candidate
            for cid, rollout_path, title, created, updated, cwd, origin in rows:
                source = path_by_id.get(cid) or (Path(rollout_path) if rollout_path else None)
                raw_entries.append(
                    {
                        "id": cid,
                        "system": SYSTEM_CODEX,
                        "title": title or "",
                        "source": str(source) if source else "",
                        "created_at_utc": (
                            datetime.fromtimestamp(created, tz=timezone.utc).isoformat()
                            if created
                            else None
                        ),
                        "updated_at_utc": (
                            datetime.fromtimestamp(updated, tz=timezone.utc).isoformat()
                            if updated
                            else None
                        ),
                        "workspace": str(cwd or origin or "worldquant"),
                        "worldquant": True,
                    }
                )
        except (sqlite3.Error, ValueError, OSError):
            pass

    gemini_base = home / ".gemini"
    for system_name, app_dir in (
        (SYSTEM_AGY_DESKTOP, "antigravity"),
        (SYSTEM_AGY_CLI, "antigravity-cli"),
    ):
        meta = gemini_base / app_dir / "conversation_summaries.db"
        if not meta.is_file():
            continue
        try:
            assert_safe_path(meta)
            with contextlib.closing(fha.ro(meta)) as conn:
                rows = conn.execute(
                    "select conversation_id, app_data_dir, title, step_count, "
                    "last_modified_time, workspace_uris from conversation_summaries "
                    "where lower(coalesce(workspace_uris,'')) like '%worldquant%'"
                ).fetchall()
            for cid, app_data_dir, title, step_count, modified, workspaces in rows:
                root = gemini_base / (app_data_dir or app_dir)
                db_path = root / "conversations" / f"{cid}.db"
                pb_path = db_path.with_suffix(".pb")
                raw_entries.append(
                    {
                        "id": cid,
                        "system": system_name,
                        "title": title or "",
                        "source": str(db_path if db_path.is_file() else pb_path),
                        "last_modified": modified,
                        "summary_step_count": step_count,
                        "workspace_uris": workspaces or "worldquant",
                        "worldquant": True,
                    }
                )
        except (sqlite3.Error, ValueError, OSError):
            pass

    return [
        normalize_session_entry(raw, index_path=None, doc_scope="worldquant")
        for raw in raw_entries
    ]


# ---------------------------------------------------------------------------
# Session event loading (read-only)
# ---------------------------------------------------------------------------


def _event_from_raw(
    raw_event: dict,
    fallback_ts: datetime | None,
    default_locator: str,
) -> dict | None:
    role = str(raw_event.get("role") or raw_event.get("type") or "").strip().lower()
    if role not in {"user", "assistant"}:
        return None
    text = raw_event.get("text")
    if text is None:
        text = raw_event.get("content")
    if isinstance(text, list):
        text = fha.codex_text(text)
    if not isinstance(text, str) or not text.strip():
        return None
    timestamp = (
        parse_timestamp(
            raw_event.get("timestamp") or raw_event.get("time") or raw_event.get("created_at")
        )
        or fallback_ts
    )
    locator = str(raw_event.get("locator") or default_locator)
    return {
        "role": role,
        "text": text,
        "timestamp": timestamp,
        "locator": locator,
        "origin": str(raw_event.get("origin") or "fixture"),
    }


def _load_sqlite_events(db_path: Path, fallback_ts: datetime | None) -> list[dict]:
    events: list[dict] = []
    with contextlib.closing(fha.ro(db_path)) as conn:
        try:
            rows = conn.execute(
                "select idx, step_type, step_payload from steps "
                "where step_type in (14, 15) order by idx"
            ).fetchall()
        except sqlite3.Error:
            return []
    for idx, step_type, payload in rows:
        if not payload:
            continue
        try:
            for role, text, origin in fha.pb_messages(payload, step_type):
                if role not in {"user", "assistant"} or not text:
                    continue
                events.append(
                    {
                        "role": role,
                        "text": text,
                        "timestamp": fallback_ts,
                        "locator": f"step:{idx}",
                        "origin": origin,
                    }
                )
        except (ValueError, UnicodeDecodeError):
            continue
    return events


def _load_jsonl_events(source: Path, fallback_ts: datetime | None) -> list[dict]:
    events: list[dict] = []
    stream = fha.codex_stream(source) if source.suffix.lower() == ".zst" else source.open("rb")
    with stream as handle:
        for line_no, raw_line in enumerate(handle, 1):
            if isinstance(raw_line, bytes):
                line = raw_line.decode("utf-8", errors="replace").strip()
            else:
                line = str(raw_line).strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(obj, dict):
                continue
            locator = f"jsonl:{line_no}"
            if "role" in obj and ("text" in obj or "content" in obj) and obj.get("type") != "response_item":
                event = _event_from_raw(obj, fallback_ts, locator)
                if event:
                    events.append(event)
                continue
            if obj.get("type") == "response_item":
                payload = obj.get("payload") or {}
                if payload.get("type") == "message" and payload.get("role") in {"user", "assistant"}:
                    text = fha.codex_text(payload.get("content"))
                    if text:
                        events.append(
                            {
                                "role": payload["role"],
                                "text": text,
                                "timestamp": parse_timestamp(obj.get("timestamp")) or fallback_ts,
                                "locator": locator,
                                "origin": "conversation_message",
                            }
                        )
    return events


def _load_json_events(source: Path, fallback_ts: datetime | None) -> list[dict]:
    doc = json.loads(source.read_text(encoding="utf-8-sig"))
    raw_list: list = []
    if isinstance(doc, dict):
        for key in ("events", "messages", "items"):
            if isinstance(doc.get(key), list):
                raw_list = doc[key]
                break
    elif isinstance(doc, list):
        raw_list = doc
    events: list[dict] = []
    for idx, raw_event in enumerate(raw_list):
        if not isinstance(raw_event, dict):
            continue
        event = _event_from_raw(raw_event, fallback_ts, f"event:{idx}")
        if event:
            events.append(event)
    return events


def _load_pb_fts_events(session: dict, fallback_ts: datetime | None) -> list[dict]:
    source = Path(session.get("source") or "")
    app_dir = source.parent.parent.name if len(source.parents) >= 2 else "antigravity"
    meta = Path.home() / ".gemini" / (app_dir or "antigravity") / "conversation_summaries.db"
    if not meta.is_file():
        return []
    try:
        assert_safe_path(meta)
    except ValueError:
        return []
    try:
        with contextlib.closing(fha.ro(meta)) as conn:
            rows = conn.execute(
                "select chunk_index, chunk_first_step, chunk_last_step, user_body, agent_body "
                "from conversations_fts where conversation_id=? order by chunk_index",
                (session["id"],),
            ).fetchall()
    except sqlite3.Error:
        return []
    events: list[dict] = []
    for chunk, first, last, user_body, agent_body in rows:
        loc = f"fts:{chunk}:steps:{first}-{last}"
        if user_body:
            events.append(
                {
                    "role": "user",
                    "text": user_body,
                    "timestamp": fallback_ts,
                    "locator": loc,
                    "origin": "fts_summary_chunk",
                }
            )
        if agent_body:
            events.append(
                {
                    "role": "assistant",
                    "text": agent_body,
                    "timestamp": fallback_ts,
                    "locator": loc,
                    "origin": "fts_summary_chunk",
                }
            )
    return events


def load_session_events(session: dict) -> tuple[list[dict], dict]:
    fallback_ts = session.get("last_event_timestamp")
    events: list[dict] = []
    meta = {"event_error": "", "raw_message_count": 0}
    inline = session.get("inline_events")
    if inline:
        for idx, raw_event in enumerate(inline):
            if isinstance(raw_event, dict):
                event = _event_from_raw(raw_event, fallback_ts, f"inline:{idx}")
                if event:
                    events.append(event)
    else:
        source_str = session.get("source") or ""
        if not source_str:
            meta["event_error"] = "missing_source"
        else:
            source = Path(source_str)
            try:
                assert_safe_path(source)
            except ValueError as exc:
                meta["event_error"] = str(exc)
                return [], meta
            if not source.is_file():
                meta["event_error"] = "source_not_found"
            else:
                suffix = source.suffix.lower()
                try:
                    if suffix in {".db", ".sqlite", ".sqlite3"}:
                        events.extend(_load_sqlite_events(source, fallback_ts))
                    elif suffix in {".jsonl", ".zst"}:
                        events.extend(_load_jsonl_events(source, fallback_ts))
                    elif suffix == ".json":
                        events.extend(_load_json_events(source, fallback_ts))
                    elif suffix == ".pb":
                        events.extend(_load_pb_fts_events(session, fallback_ts))
                        if not events:
                            meta["event_error"] = "unsupported_pb_container"
                    else:
                        meta["event_error"] = f"unsupported_source_suffix:{suffix}"
                except (OSError, sqlite3.Error, ValueError, ImportError) as exc:
                    meta["event_error"] = f"{type(exc).__name__}:{exc}"

    cleaned_events: list[dict] = []
    for event in events:
        cleaned = clean_message_text(event["text"], event["role"])
        if not cleaned:
            continue
        cleaned_events.append(
            {
                "role": event["role"],
                "text": redact_sensitive(cleaned),
                "timestamp": event.get("timestamp") or fallback_ts,
                "locator": event.get("locator") or "?",
                "origin": event.get("origin") or "",
            }
        )
    meta["raw_message_count"] = len(cleaned_events)
    return cleaned_events, meta


# ---------------------------------------------------------------------------
# Deterministic clue extraction
# ---------------------------------------------------------------------------

ALPHA_ID_RE = re.compile(
    r"(?<![A-Za-z0-9])(?=[A-Za-z0-9]{8}(?![A-Za-z0-9]))"
    r"(?=[A-Za-z0-9]*[A-Z])(?=[A-Za-z0-9]*[a-z])(?=[A-Za-z0-9]*\d)"
    r"[A-Za-z0-9]{8}(?![A-Za-z0-9])"
)
CORRECTION_CUE = re.compile(
    r"不要|不是|不对|别再|禁止|不能|不准|不看|排除|改为|改成|应该|而是|只保留|限制|"
    r"先不|暂停|忽略|必须|切勿|避免|别急|勿|注意|不需要|不用|只看|优先|放弃|保留|标记|"
    r"don't|do not|should not|must not|instead|avoid|exclude|never|only\s+(?:use|keep)|stop\b",
    re.I,
)
CONSTRAINT_CUE = re.compile(
    r"不要|禁止|不能|不准|不看|排除|改为|改成|只保留|只能|限制|必须|先不|暂停|忽略|"
    r"不允许|上限|预算|只看|唯一|避免|must|should|only|exclude|avoid|limit|require",
    re.I,
)
DIRECTIVE_CUE = re.compile(
    r"改|看|不要|先|用|加|删|停|开|关|提交|保留|放弃|标记|查询|运行|继续|暂停|同意|可以|不行|"
    r"按|来|做|换|降|升|放|等|慢|快",
    re.I,
)
EFFECTIVE_CUE = re.compile(
    r"有效|成功|通过|命中|达标|0[- ]?FAIL|双\s*2|双二|提升|改善|斩获|突破|确认|稳定|优于|高于|"
    r"新增|收口|PASS(?:ED)?\b|IMPROV(?:ED|EMENT)\b|EFFECTIVE\b|WORKS?\b|SUCCESS",
    re.I,
)
INEFFECTIVE_CUE = re.compile(
    r"无效|失败|未通过|不通过|没通过|不可用|排除|淘汰|退化|变差|下降|超时|报错|异常|禁止|"
    r"不适用|未达标|不达标|不足|放弃|剔除|剪掉|FAIL(?:ED|URE)?\b|BLOCK(?:ED)?\b|"
    r"REJECT(?:ED)?\b|ERROR\b|TIMEOUT\b|WORSE\b|DEGRAD(?:E|ED|ATION)\b|LOWER\b",
    re.I,
)
RULE_CUE = re.compile(
    r"必须|应该|应当|不要|禁止|只能|默认|优先|建议|规则|门槛|阈值|不得|避免|只需|就要|一律|"
    r"凡是|标准|must|should|shall|avoid|only\b|rule|threshold|default|require",
    re.I,
)
DOMAIN_TERM = re.compile(
    r"(?i)alpha|sharpe|fitness|margin|turnover|tvr|\bsc\b|\bpc\b|2y|full|quick|atom|ppa|\bra\b|"
    r"算子|字段|数据集|模板|因子|回测|换手|夏普|适应度|边际|相关性|中性化|层级|换层|宇宙|"
    r"股票池|地区|区间|提交|候选|晋级|门槛|信号|表达式|参数",
)
METRIC_HINT = re.compile(
    r"(?i)(?:\b(?:sharpe|fitness|margin|returns?|turnover|tvr|sc|pc|2y|drawdown|dd|mgn|fit|sh)\b|"
    r"(?:^|[\s,，(（])[SFM]\s*=|\u53cc\s*2|0[- ]?FAIL|\d+(?:\.\d+)?\s*(?:bp|%))"
)
NUMBER_VALUE = re.compile(
    r"(?i)(?:\b(?:sharpe|fitness|margin|returns?|turnover|tvr|sc|pc|2y|drawdown|mgn|fit|sh)\b"
    r"[^\d\n]{0,12}[-+]?\d+(?:\.\d+)?%?|"
    r"\b[SFM]\s*=\s*\*{0,2}\s*[-+]?\d+(?:\.\d+)?%?|"
    r"[-+]?\d+(?:\.\d+)?\s*(?:bp|%))"
)

DISPLAY_LIMITS = {
    "corrections": 8,
    "constraints": 6,
    "effective": 8,
    "ineffective": 8,
    "rules": 6,
    "metrics": 10,
}
DISPLAY_ALPHA_IDS = 20
MAX_RAW_PER_CATEGORY = 4000
MAX_SENTENCES_PER_MESSAGE = 300


def _clue(text: str, locator: str, role: str) -> dict:
    collapsed = re.sub(r"\s+", " ", text).strip()
    return {
        "text": truncate_text(collapsed, 280),
        "locator": locator,
        "role": role,
        "fingerprint": fingerprint_text(collapsed),
    }


def extract_session_case(session: dict, events: list[dict]) -> dict:
    categories: dict[str, list[dict]] = {name: [] for name in DISPLAY_LIMITS}
    raw_counts: Counter[str] = Counter()
    alpha_ids: dict[str, dict] = {}
    evidence_locators: list[str] = []
    evidence_seen: set[str] = set()
    first_user_text = ""
    first_user_locator = ""
    user_index = 0

    def add_evidence(locator: str) -> None:
        full = f"{session['system']}:{session['id']}@{locator}"
        if full not in evidence_seen:
            evidence_seen.add(full)
            evidence_locators.append(full)

    def record(name: str, sentence: str, locator: str, role: str) -> None:
        raw_counts[name] += 1
        bucket = categories[name]
        if len(bucket) < MAX_RAW_PER_CATEGORY:
            bucket.append(_clue(sentence, locator, role))
        add_evidence(locator)

    for event in events:
        role = event.get("role")
        text = event.get("text") or ""
        locator = event.get("locator") or "?"
        if not text:
            continue
        if role == "user":
            if not first_user_text:
                first_user_text = truncate_text(text, 300)
                first_user_locator = locator
                add_evidence(locator)
            sentences = split_sentences(text)
            if len(sentences) > MAX_SENTENCES_PER_MESSAGE:
                sentences = sentences[:MAX_SENTENCES_PER_MESSAGE]
            for sentence in sentences:
                if not (4 <= len(sentence) <= 320):
                    continue
                is_correction = bool(CORRECTION_CUE.search(sentence)) or (
                    user_index > 0
                    and len(sentence) <= 180
                    and bool(DIRECTIVE_CUE.search(sentence))
                )
                if is_correction:
                    record("corrections", sentence, locator, role)
                if CONSTRAINT_CUE.search(sentence):
                    record("constraints", sentence, locator, role)
            user_index += 1

        for match in ALPHA_ID_RE.finditer(text):
            alpha_id = match.group(0)
            if alpha_id in alpha_ids:
                continue
            before = text[max(0, match.start() - 70):match.start()]
            after = text[match.end():match.end() + 100]
            context = truncate_text(
                re.sub(r"\s+", " ", (before + alpha_id + after)).strip(), 180
            )
            alpha_ids[alpha_id] = {
                "id": alpha_id,
                "context": context,
                "locator": locator,
                "role": role,
                "status": "待台账核实",
                "context_fingerprint": fingerprint_text(context),
            }
            add_evidence(locator)

        if role != "assistant":
            continue
        sentences = split_sentences(text)
        if len(sentences) > MAX_SENTENCES_PER_MESSAGE:
            sentences = sentences[:MAX_SENTENCES_PER_MESSAGE]
        for sentence in sentences:
            if not (8 <= len(sentence) <= 360):
                continue
            has_domain = bool(DOMAIN_TERM.search(sentence)) or (
                bool(METRIC_HINT.search(sentence)) and bool(NUMBER_VALUE.search(sentence))
            )
            if not has_domain:
                continue
            eff = EFFECTIVE_CUE.search(sentence)
            ineff = INEFFECTIVE_CUE.search(sentence)
            if ineff and (not eff or ineff.start() <= eff.start()):
                record("ineffective", sentence, locator, role)
            elif eff:
                record("effective", sentence, locator, role)
            if RULE_CUE.search(sentence):
                record("rules", sentence, locator, role)
            if METRIC_HINT.search(sentence) and NUMBER_VALUE.search(sentence):
                record("metrics", sentence, locator, role)

    category_summary: dict[str, dict] = {}
    total_raw = 0
    total_unique = 0
    total_dupes = 0
    for name, items in categories.items():
        seen: set[str] = set()
        unique: list[dict] = []
        dupes = 0
        for item in items:
            fp = item["fingerprint"]
            if fp in seen:
                dupes += 1
                continue
            seen.add(fp)
            unique.append(item)
        raw_n = raw_counts[name]
        category_summary[name] = {
            "items": unique[: DISPLAY_LIMITS[name]],
            "raw_count": raw_n,
            "unique_count": len(unique),
            "duplicates_removed": dupes,
        }
        total_raw += raw_n
        total_unique += len(unique)
        total_dupes += dupes

    alpha_list = list(alpha_ids.values())
    return {
        "session_id": session["id"],
        "system": session["system"],
        "title": session["title"],
        "source": session["source"],
        "workspace": session["workspace"],
        "created_at": format_timestamp(session.get("created_at")),
        "last_event_timestamp": format_timestamp(session.get("last_event_timestamp")),
        "start_state": first_user_text or "（未找到首条用户消息，待人工补全起点）",
        "start_state_locator": first_user_locator,
        "message_count": len(events),
        "user_message_count": sum(1 for event in events if event.get("role") == "user"),
        "assistant_message_count": sum(1 for event in events if event.get("role") == "assistant"),
        "categories": category_summary,
        "alpha_ids": alpha_list,
        "alpha_id_count": len(alpha_list),
        "evidence_locators": evidence_locators,
        "dedup": {
            "raw_candidates": total_raw,
            "unique_items": total_unique,
            "duplicates_removed": total_dupes,
        },
    }


# ---------------------------------------------------------------------------
# Watermark handling and filtering
# ---------------------------------------------------------------------------


def load_watermark(path: Path) -> dict:
    resolved = assert_safe_path(path)
    if not resolved.is_file():
        return {
            "schema_version": SCHEMA_VERSION,
            "updated_at": None,
            "idle_threshold_hours": DEFAULT_IDLE_THRESHOLD_HOURS,
            "schedule_enabled": False,
            "excluded_session_ids": [],
            "sources": {},
        }
    data = json.loads(resolved.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError(f"水位文件格式错误（应为 JSON 对象）: {path}")
    data.setdefault("schema_version", SCHEMA_VERSION)
    data.setdefault("idle_threshold_hours", DEFAULT_IDLE_THRESHOLD_HOURS)
    data.setdefault("schedule_enabled", False)
    data.setdefault("excluded_session_ids", [])
    raw_sources = data.get("sources")
    if not isinstance(raw_sources, dict):
        data["sources"] = {}
    else:
        normalized: dict[str, dict] = {}
        for key, value in raw_sources.items():
            if isinstance(value, dict):
                normalized[normalize_system(key)] = value
        data["sources"] = normalized
    return data


def _watermark_source_info(watermark: dict, system: str) -> tuple[datetime | None, set[str]]:
    entry = (watermark.get("sources") or {}).get(system) or {}
    wm_ts = parse_timestamp(entry.get("last_event_timestamp"))
    processed = {str(item) for item in (entry.get("processed_session_ids") or [])}
    return wm_ts, processed


def filter_sessions(
    sessions: list[dict],
    watermark: dict,
    *,
    now: datetime,
    idle_threshold_hours: float,
    exclude_ids: set[str],
    include_ids: set[str],
    source_systems: set[str] | None = None,
) -> tuple[list[dict], list[dict]]:
    selected: list[dict] = []
    decisions: list[dict] = []
    wm_excluded = {str(item) for item in (watermark.get("excluded_session_ids") or [])}

    for session in sessions:
        decision = {
            "id": session["id"],
            "system": session["system"],
            "title": session["title"],
            "timestamp": format_timestamp(session.get("last_event_timestamp")),
            "selected": False,
            "reason": "",
            "trial_override": False,
        }
        decisions.append(decision)

        if source_systems and session["system"] not in source_systems:
            decision["reason"] = "source_filtered"
            continue
        if (
            session["id"] in exclude_ids
            or session["id"] in wm_excluded
            or session.get("excluded")
        ):
            decision["reason"] = "excluded_id"
            continue
        if not session.get("is_worldquant"):
            decision["reason"] = "not_worldquant"
            continue

        ts = session.get("last_event_timestamp")
        if ts is None:
            decision["reason"] = "missing_timestamp"
            continue
        idle_hours = (now - ts).total_seconds() / 3600.0
        decision["idle_hours"] = round(idle_hours, 2)
        if idle_hours < idle_threshold_hours:
            decision["reason"] = "not_idle"
            continue

        if session["id"] in include_ids:
            decision["selected"] = True
            decision["trial_override"] = True
            decision["reason"] = "trial_override"
            session["_trial_override"] = True
            session["_idle_hours"] = round(idle_hours, 2)
            selected.append(session)
            continue

        wm_ts, processed_ids = _watermark_source_info(watermark, session["system"])
        if session["id"] in processed_ids and (wm_ts is None or ts <= wm_ts):
            decision["reason"] = "processed_not_updated"
            continue
        if wm_ts is not None and ts <= wm_ts:
            decision["reason"] = "below_watermark"
            continue

        decision["selected"] = True
        decision["reason"] = "new_or_updated"
        session["_trial_override"] = False
        session["_idle_hours"] = round(idle_hours, 2)
        selected.append(session)

    selected.sort(
        key=lambda item: (
            item.get("last_event_timestamp")
            or datetime.min.replace(tzinfo=timezone.utc),
            item["id"],
        )
    )
    return selected, decisions


def _digest_ids(ids: Sequence[str]) -> str:
    return hashlib.sha256("\n".join(sorted(ids)).encode("utf-8")).hexdigest()


def advance_watermark_data(
    watermark: dict,
    processed_sessions: Sequence[dict],
    *,
    now: datetime,
) -> dict:
    updated = json.loads(json.dumps(watermark))
    updated["schema_version"] = SCHEMA_VERSION
    if "schedule_enabled" not in updated:
        updated["schedule_enabled"] = False
    updated["updated_at"] = format_timestamp(now)
    sources = updated.setdefault("sources", {})
    for session in processed_sessions:
        system = session["system"]
        entry = sources.setdefault(system, {})
        entry.setdefault("last_event_timestamp", None)
        ids = [str(item) for item in (entry.get("processed_session_ids") or [])]
        if session["id"] not in ids:
            ids.append(session["id"])
        ids = sorted(ids)
        entry["processed_session_ids"] = ids
        entry["processed_session_count"] = len(ids)
        entry["processed_session_ids_sha256"] = _digest_ids(ids)
        ts = session.get("last_event_timestamp")
        old_ts = parse_timestamp(entry.get("last_event_timestamp"))
        if ts is not None and (old_ts is None or ts > old_ts):
            entry["last_event_timestamp"] = format_timestamp(ts)
    return updated


def _watermark_summary(watermark: dict) -> dict:
    summary: dict[str, Any] = {}
    for system, entry in (watermark.get("sources") or {}).items():
        if not isinstance(entry, dict):
            continue
        ids = entry.get("processed_session_ids") or []
        summary[system] = {
            "last_event_timestamp": entry.get("last_event_timestamp"),
            "processed_session_count": entry.get("processed_session_count", len(ids)),
        }
    summary["schedule_enabled"] = bool(watermark.get("schedule_enabled", False))
    return summary


# ---------------------------------------------------------------------------
# Markdown proposal rendering
# ---------------------------------------------------------------------------


def _md_escape(value: Any) -> str:
    return str(value or "").replace("|", "\\|").replace("\n", " ")


def _render_clue_lines(
    items: Sequence[dict],
    empty: str = "（无匹配；需人工回看原会话）",
) -> list[str]:
    if not items:
        return [f"- {empty}"]
    lines: list[str] = []
    for item in items:
        fp = (item.get("fingerprint") or "")[:12]
        lines.append(f"- {item['text']}（`{item['locator']}`，fp:`{fp}`）")
    return lines


def _render_case_card(index: int, case: dict) -> list[str]:
    cats = case["categories"]
    title = case.get("title") or "（无标题）"
    if case.get("trial_override"):
        trial_note = "是（低于/等于当前水位，仅 dry-run 试跑纳入）"
    else:
        trial_note = "否（按水位筛选命中）"
    lines = [
        f"### 案例卡 {index}：{_md_escape(title)}（`{case['session_id']}`）",
        "",
        "| 元数据 | 值 |",
        "| --- | --- |",
        f"| 来源 | `{case['system']}` |",
        f"| 会话 ID | `{case['session_id']}` |",
        f"| 最后事件 (UTC) | `{case['last_event_timestamp']}` |",
        f"| 空闲时长 | {case.get('idle_hours')} h |",
        f"| 消息统计 | user {case['user_message_count']} / assistant {case['assistant_message_count']}（总 {case['message_count']}） |",
        f"| 原始定位 | `{_md_escape(case.get('source') or '（内联事件）')}` |",
        f"| 试跑覆盖 | {trial_note} |",
        f"| 指纹去重 | 原始 {case['dedup']['raw_candidates']} → 去重后 {case['dedup']['unique_items']}（移除 {case['dedup']['duplicates_removed']}） |",
    ]
    if case.get("created_at"):
        lines.append(f"| 创建时间 (UTC) | `{case['created_at']}` |")
    if case.get("event_error"):
        lines.append(f"| 读取说明 | `{_md_escape(case['event_error'])}` |")

    lines.extend(["", "#### 起点状态", "", case.get("start_state") or "（无）"])
    if case.get("start_state_locator"):
        lines.extend(["", f"定位：`{case['start_state_locator']}`"])
    lines.append("")

    lines.append("#### 用户约束")
    lines.extend(_render_clue_lines(cats["constraints"]["items"]))
    lines.append("")
    lines.append("#### 用户纠正（原话线索）")
    lines.extend(_render_clue_lines(cats["corrections"]["items"]))
    lines.append("")
    lines.append("#### 有效动作线索")
    lines.extend(_render_clue_lines(cats["effective"]["items"]))
    lines.append("")
    lines.append("#### 无效动作线索")
    lines.extend(_render_clue_lines(cats["ineffective"]["items"]))
    lines.append("")
    lines.append("#### 规则候选线索（未入 L1）")
    lines.extend(_render_clue_lines(cats["rules"]["items"]))
    lines.append("")
    BT = chr(96)
    lines.append("#### 指标与 ID 线索")
    alpha_ids = case.get("alpha_ids") or []
    if alpha_ids:
        lines.append("**Alpha ID（待台账核实）**：")
        for alpha in alpha_ids[:DISPLAY_ALPHA_IDS]:
            lines.append(f"- {BT}{alpha['id']}{BT}（{alpha['status']}；{BT}{alpha['locator']}{BT}）上下文：{alpha['context']}")
        if len(alpha_ids) > DISPLAY_ALPHA_IDS:
            lines.append(f"- （另有 {len(alpha_ids) - DISPLAY_ALPHA_IDS} 个 Alpha ID 线索，未在卡片中展开）")
    else:
        lines.append("**Alpha ID**：（未匹配到 8 位字母数字 Alpha ID 线索；如涉及回测请人工补充）")
    lines.append("")
    lines.append("**指标片段**：")
    lines.extend(_render_clue_lines(cats["metrics"]["items"], empty="（未匹配到指标片段）"))
    lines.append("")
    lines.append("#### 证据定位")
    evidence = case.get("evidence_locators") or []
    if evidence:
        for locator in evidence[:24]:
            lines.append(f"- {BT}{locator}{BT}")
        if len(evidence) > 24:
            lines.append(f"- （共 {len(evidence)} 条证据定位，此处展示前 24 条）")
    else:
        lines.append("- （无可定位证据）")
    lines.append("")
    lines.append("#### 待人工审阅确认项")
    lines.append(f"- [ ] {len(alpha_ids)} 个 Alpha ID 线索逐一到台账核实（卡片内均标注 待台账核实）。")
    lines.append("- [ ] 有效/无效动作线索仅为文本片段，需对照原始回测或任务记录确认因果关系。")
    lines.append("- [ ] 规则候选需人工拆分原子 claim、确认抽象层与适用范围后，再决定是否提交 L1 审批。")
    lines.append("- [ ] 用户纠正原话需回看上下文，区分通用约束与一次性指令。")
    if case["dedup"]["duplicates_removed"]:
        lines.append(f"- [ ] 已按标准化 SHA-256 指纹合并 {case['dedup']['duplicates_removed']} 条重复线索，请确认无信息丢失。")
    lines.append("- [ ] 本卡片未合入 L1，也未推进水位。")
    lines.append("")
    return lines


def render_proposal_markdown(result: dict) -> str:
    now = result.get("now_utc") or result.get("generated_at_utc") or ""
    date_str = now[:10] if now else "unknown"
    trial = bool(result.get("trial_override_ids"))
    is_dry = bool(result.get("dry_run"))

    if is_dry and trial:
        title = f"# 经验增量扫描试跑提案（{date_str}）"
        status_line = "> **状态标注**：试跑提案，未合入 L1，未推进水位。"
    elif is_dry:
        title = f"# 经验增量扫描提案（{date_str}）"
        status_line = "> **状态标注**：提案草案（dry-run），未合入 L1，未推进水位。"
    else:
        title = f"# 经验增量扫描提案（{date_str}）"
        status_line = "> **状态标注**：已按 `--advance-watermark` 推进水位；仍未合入 L1（未写 `rules.jsonl`）。"

    lines = [
        title,
        "",
        status_line,
        "> **抽取方式**：确定性规则抽取（无外部 LLM、无网络请求、无平台接口调用、原始会话只读）。",
        f"> **来源索引**：`{result.get('sources_path')}`",
        f"> **水位文件**：`{result.get('watermark_path')}`（`schedule_enabled=false`；未创建或修改任何定时任务）",
        f"> **空闲门槛**：{result.get('idle_threshold_hours')} 小时；**本次水位推进**：{'是' if result.get('watermark_advanced') else '否'}",
        "",
        "## 1. 运行摘要",
        "",
        f"- 生成时间（UTC）：`{now}`",
        f"- 候选会话总数：{result['input']['total_sessions']}；命中：{result['input']['selected']}；跳过：{result['input']['skipped']}",
        f"- 试跑覆盖会话数（低于/等于水位，仅 dry-run 纳入）：{len(result.get('trial_override_ids') or [])}",
        f"- 文本线索：原始 {result['dedup']['raw_items']} 条 → 去重后 {result['dedup']['unique_items']} 条（SHA-256 标准化指纹移除 {result['dedup']['duplicates_removed']} 条重复）",
    ]
    if result.get("trial_override_ids"):
        lines.append("- 试跑指定会话：")
        for session_id in result["trial_override_ids"]:
            lines.append(f"  - `{session_id}`")
    if result["input"].get("skip_reasons"):
        lines.append("- 跳过原因统计：")
        for reason, count in sorted(result["input"]["skip_reasons"].items()):
            lines.append(f"  - `{reason}`：{count}")
    lines.extend([
        "",
        "### 1.1 水位快照",
        "",
        "| 来源 | 水位 last_event_timestamp | 已处理会话数 | 本次是否推进 |",
        "| --- | --- | ---: | --- |",
    ])
    wm = result.get("watermark_after") if result.get("watermark_advanced") else result.get("watermark_before")
    for system in KNOWN_SYSTEMS:
        entry = (wm or {}).get(system) or {}
        note = "是" if result.get("watermark_advanced") else "否（dry-run）"
        lines.append(
            f"| `{system}` | `{_md_escape(entry.get('last_event_timestamp') or '（未配置）')}` | "
            f"{entry.get('processed_session_count', 0)} | {note} |"
        )
    lines.extend([
        "",
        "### 1.2 会话命中与去重统计",
        "",
        "| 会话 ID | 来源 | 标题 | 最后事件 (UTC) | 空闲(h) | 消息(user/assistant) | 纠正 | 有效 | 无效 | 规则候选 | Alpha ID | 指标 | 原始→去重 |",
        "| --- | --- | --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ])
    for case in result["sessions"]:
        cats = case["categories"]
        lines.append(
            f"| `{case['session_id']}` | `{case['system']}` | {_md_escape(case['title'])} | "
            f"`{case['last_event_timestamp']}` | {case.get('idle_hours', '')} | "
            f"{case['user_message_count']}/{case['assistant_message_count']} | "
            f"{cats['corrections']['unique_count']} | {cats['effective']['unique_count']} | "
            f"{cats['ineffective']['unique_count']} | {cats['rules']['unique_count']} | "
            f"{case.get('alpha_id_count', 0)} | {cats['metrics']['unique_count']} | "
            f"{case['dedup']['raw_candidates']}→{case['dedup']['unique_items']} |"
        )
    if not result["sessions"]:
        lines.append("| （无） | - | - | - | - | - | - | - | - | - | - | - | - |")
    lines.extend(["", "## 2. 会话案例卡", ""])
    if not result["sessions"]:
        lines.append("（本次扫描没有命中任何会话；请检查水位、空闲门槛、排除列表或来源索引。）")
    for index, case in enumerate(result["sessions"], 1):
        lines.extend(_render_case_card(index, case))
    lines.extend([
        "",
        "## 3. 人工审批与后续动作（均未执行）",
        "",
        "- [ ] 人工逐条审阅案例卡，对 Alpha ID 与指标线索回查原始台账/回测记录。",
        "- [ ] 仅将确认后的原子规则候选另行提交 L1 审批；本工具不写 `rules.jsonl`、不自动合入 L1。",
        "- [ ] 水位推进需人工确认后显式运行 `--advance-watermark`（本次未执行）。",
        "- [ ] 用户明确决策：暂不开启 Windows 计划任务、cron、automation 或任何 scheduler（`schedule_enabled=false`）。",
        "",
    ])
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------


def run_scan(
    *,
    sources_path: Path | None,
    live_discovery: bool,
    watermark_path: Path,
    output_path: Path,
    dry_run: bool = True,
    idle_threshold_hours: float | None = None,
    exclude_ids: Iterable[str] = (),
    include_session_ids: Iterable[str] = (),
    source_systems: Iterable[str] = (),
    now: datetime | None = None,
    max_sessions: int = DEFAULT_MAX_SESSIONS,
    write_output: bool = True,
) -> dict:
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    now = now.astimezone(timezone.utc)

    output_resolved = assert_safe_path(output_path, for_write=True)
    watermark_resolved = assert_safe_path(watermark_path, for_write=not dry_run)

    if live_discovery:
        sessions = discover_live_sessions()
        sources_label = "live:codex+antigravity"
    else:
        resolved_sources = sources_path or DEFAULT_SOURCES_JSON
        sessions = load_source_sessions(resolved_sources)
        sources_label = str(resolved_sources)

    watermark = load_watermark(watermark_resolved)
    threshold = (
        float(idle_threshold_hours)
        if idle_threshold_hours is not None
        else float(watermark.get("idle_threshold_hours") or DEFAULT_IDLE_THRESHOLD_HOURS)
    )
    exclude_set = {str(item) for item in exclude_ids if str(item)}
    include_set = {str(item) for item in include_session_ids if str(item)}
    system_filter = {normalize_system(item) for item in source_systems if str(item)}
    if not dry_run and include_set:
        raise ValueError("--include-session-id 仅用于 dry-run 试跑，不能与 --advance-watermark 同用")

    selected_all, decisions = filter_sessions(
        sessions,
        watermark,
        now=now,
        idle_threshold_hours=threshold,
        exclude_ids=exclude_set,
        include_ids=include_set,
        source_systems=system_filter or None,
    )
    truncated_count = max(0, len(selected_all) - max_sessions)
    selected = selected_all[:max_sessions]
    cases: list[dict] = []
    total_raw = 0
    total_unique = 0
    total_dupes = 0
    for session in selected:
        events, event_meta = load_session_events(session)
        case = extract_session_case(session, events)
        case["trial_override"] = bool(session.get("_trial_override"))
        case["idle_hours"] = session.get("_idle_hours")
        case["event_error"] = event_meta.get("event_error", "")
        cases.append(case)
        total_raw += case["dedup"]["raw_candidates"]
        total_unique += case["dedup"]["unique_items"]
        total_dupes += case["dedup"]["duplicates_removed"]

    skipped = [decision for decision in decisions if not decision["selected"]]
    skip_reasons: dict[str, int] = dict(Counter(decision["reason"] for decision in skipped))
    if truncated_count:
        skip_reasons["truncated_by_max_sessions"] = (
            skip_reasons.get("truncated_by_max_sessions", 0) + truncated_count
        )

    watermark_before = _watermark_summary(watermark)
    watermark_after = watermark_before
    watermark_advanced = False
    if not dry_run and cases:
        updated_watermark = advance_watermark_data(watermark, selected, now=now)
        watermark_resolved.write_text(
            json.dumps(updated_watermark, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        watermark_advanced = True
        watermark_after = _watermark_summary(updated_watermark)
    result = {
        "ok": True,
        "dry_run": dry_run,
        "watermark_advanced": watermark_advanced,
        "generated_at_utc": format_timestamp(now),
        "now_utc": format_timestamp(now),
        "idle_threshold_hours": threshold,
        "sources_path": sources_label,
        "watermark_path": str(watermark_resolved),
        "output_path": str(output_resolved),
        "input": {
            "total_sessions": len(sessions),
            "selected": len(cases),
            "selected_before_cap": len(selected_all),
            "truncated_by_max_sessions": truncated_count,
            "skipped": len(skipped) + truncated_count,
            "skip_reasons": skip_reasons,
            "source_filter": sorted(system_filter),
            "max_sessions": max_sessions,
        },
        "trial_override_ids": sorted(include_set & {case["session_id"] for case in cases}),
        "decisions": decisions,
        "watermark_before": watermark_before,
        "watermark_after": watermark_after,
        "sessions": cases,
        "dedup": {
            "raw_items": total_raw,
            "unique_items": total_unique,
            "duplicates_removed": total_dupes,
        },
        "safety": {
            "raw_sessions_modified": False,
            "l1_rules_written": False,
            "network_calls": False,
            "scheduler_created": False,
            "password_or_auth_accessed": False,
        },
    }
    result["markdown"] = render_proposal_markdown(result)
    if write_output:
        output_resolved.write_text(result["markdown"], encoding="utf-8")
    return result


def compact_summary(result: dict) -> dict:
    return {
        "ok": result["ok"],
        "dry_run": result["dry_run"],
        "watermark_advanced": result["watermark_advanced"],
        "generated_at_utc": result["generated_at_utc"],
        "idle_threshold_hours": result["idle_threshold_hours"],
        "sources_path": result["sources_path"],
        "watermark_path": result["watermark_path"],
        "output_path": result["output_path"],
        "input": result["input"],
        "trial_override_ids": result["trial_override_ids"],
        "sessions": [
            {
                "id": case["session_id"],
                "system": case["system"],
                "title": case["title"],
                "last_event_timestamp": case["last_event_timestamp"],
                "idle_hours": case.get("idle_hours"),
                "trial_override": case.get("trial_override"),
                "message_count": case["message_count"],
                "raw_items": case["dedup"]["raw_candidates"],
                "unique_items": case["dedup"]["unique_items"],
                "duplicates_removed": case["dedup"]["duplicates_removed"],
                "alpha_id_count": case.get("alpha_id_count", 0),
                "category_unique_counts": {
                    name: payload["unique_count"]
                    for name, payload in case["categories"].items()
                },
                "event_error": case.get("event_error") or "",
            }
            for case in result["sessions"]
        ],
        "dedup": result["dedup"],
        "watermark_before": result["watermark_before"],
        "watermark_after": result["watermark_after"],
        "safety": result["safety"],
    }


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "WorldQuant 经验沉淀增量扫描（只读、默认 dry-run）。"
            "绝不修改原始会话、不写 rules.jsonl、不调用平台接口、不创建定时任务。"
        )
    )
    parser.add_argument("--sources-json", type=Path, default=None, help="来源索引（JSON/JSONL；默认使用既有 对话来源索引.jsonl）")
    parser.add_argument("--live-discovery", action="store_true", help="从本机 Codex state_5.sqlite / Antigravity conversation_summaries.db 只读发现会话")
    parser.add_argument("--watermark", type=Path, default=DEFAULT_WATERMARK_JSON, help="增量水位 JSON 路径")
    parser.add_argument("--output", type=Path, required=True, help="提案 Markdown 输出路径")
    parser.add_argument("--dry-run", action="store_true", help="只读试跑（默认行为）；与 --advance-watermark 互斥")
    parser.add_argument("--advance-watermark", action="store_true", help="显式推进水位（仅此标志会写入水位文件）")
    parser.add_argument("--idle-threshold-hours", type=float, default=None, help="会话空闲门槛（小时，默认读取水位或 2.0）")
    parser.add_argument("--exclude-id", action="append", default=[], help="排除的会话 ID（可重复；用于排除当前审计会话等）")
    parser.add_argument("--include-session-id", action="append", default=[], help="试跑指定会话 ID（可重复；仅 dry-run；可低于水位）")
    parser.add_argument("--source-system", action="append", default=[], help="仅处理指定来源：codex / antigravity_desktop / antigravity_cli（可重复）")
    parser.add_argument("--now", default=None, help="覆盖当前时间（ISO8601，便于确定性复现/测试）")
    parser.add_argument("--max-sessions", type=int, default=DEFAULT_MAX_SESSIONS, help=f"单次最多处理会话数（默认 {DEFAULT_MAX_SESSIONS}）")
    parser.add_argument("--print-markdown", action="store_true", help="在 JSON 摘要后同时输出 Markdown（调试用）")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    if args.advance_watermark and args.dry_run:
        parser.error("--dry-run 与 --advance-watermark 互斥")
    if args.advance_watermark and args.include_session_id:
        parser.error("--include-session-id 仅用于 dry-run 试跑，不能与 --advance-watermark 同用")
    if args.live_discovery and args.sources_json:
        parser.error("--live-discovery 与 --sources-json 互斥")
    now = parse_timestamp(args.now) if args.now else datetime.now(timezone.utc)
    if args.now and now is None:
        parser.error(f"--now 无法解析: {args.now}")
    dry_run = not args.advance_watermark
    try:
        result = run_scan(
            sources_path=args.sources_json,
            live_discovery=args.live_discovery,
            watermark_path=args.watermark,
            output_path=args.output,
            dry_run=dry_run,
            idle_threshold_hours=args.idle_threshold_hours,
            exclude_ids=args.exclude_id,
            include_session_ids=args.include_session_id,
            source_systems=args.source_system,
            now=now,
            max_sessions=args.max_sessions,
        )
    except (ValueError, OSError, sqlite3.Error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(compact_summary(result), ensure_ascii=False, indent=2))
    if args.print_markdown:
        print(result["markdown"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
