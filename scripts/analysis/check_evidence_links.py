#!/usr/bin/env python3
"""V1 evidence-link check for the worldquant-experience-reuse Skill.

Reads ``rules.jsonl`` and ``source-index.jsonl`` (defaults under
``.agents/skills/worldquant-experience-reuse/references/``) and validates:

* every non-empty JSONL line parses as a JSON object;
* repository-local file references exist (``docs/...``, ``scripts/...`` ...);
* ``cnhkmcp`` path references exist;
* external read-only history paths (for example ``C:\\Users\\...`` or the
  historical ``D:\\code\\WorldQuant Brain`` project root) are classified as
  ``external_ref`` instead of being reported as missing.

Default exit codes: 0 when parse/links are valid, 1 on parse errors or missing
local/cnhkmcp paths. ``--strict`` also exits 1 when warnings are present.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

DEFAULT_REFERENCES_REL = Path(".agents/skills/worldquant-experience-reuse/references")

REPO_TOP_LEVEL_HINTS = {
    ".agents",
    ".workbuddy",
    "arc_route8",
    "arc_route8_live",
    "config",
    "data",
    "doc",
    "docs",
    "goal",
    "legacy_core",
    "reference",
    "scripts",
    "staging",
    "tests",
    "todo",
    "wq_research_v2",
}

FILE_EXTENSIONS = (
    "markdown|jsonl|sqlite|parquet|xlsx|json|ipynb|yaml|yml|toml|csv|txt|"
    "md|py|db|zst|log|ps1|sh|cfg|ini"
)

DRIVE_RE = re.compile(r"^[A-Za-z]:[\\/]")
WIN_EXT_PATH_RE = re.compile(
    r"[A-Za-z]:[\\/][^<>:\"|?*\r\n]+?\.(?:" + FILE_EXTENSIONS + r")\b",
    re.IGNORECASE,
)
WIN_SPACELESS_RE = re.compile(r"[A-Za-z]:[\\/][^\s\"'<>|，。；、`()\[\]]+")
WIN_CNHKMCP_RE = re.compile(
    r"(?i)[A-Za-z]:[\\/][^<>:\"|?*\r\n]*?cnhkmcp[^\s\"'<>|，。；、`()\[\]]*"
)
CNHKMCP_TOKEN_RE = re.compile(
    r"(?i)(?:[A-Za-z]:[\\/]|~[\\/]|\.{1,2}[\\/])?[^\s\"'<>|，。；、`()\[\]]*cnhkmcp[^\s\"'<>|，。；、`()\[\]]*"
)
REL_PATH_RE = re.compile(
    r"(?<![A-Za-z0-9_.:/\-])(?:\.{1,2}[\\/])?[^\s\"'<>|，。；、`()\[\]]+[\\/][^\s\"'<>|，。；、`()\[\]]*"
)

TRAILING_PUNCTUATION = ".,;:，。；：、"

REFERENCE_FIELD_NAMES = {
    "source", "sources", "locator", "locators", "path", "paths",
    "file", "files", "file_path", "source_path", "evidence_path",
    "reference", "references",
}


def _is_reference_field(field_name: str) -> bool:
    name = field_name.lower()
    return name in REFERENCE_FIELD_NAMES or name.endswith(
        ("_path", "_paths", "_file", "_files", "_locator", "_locators")
    )


def _clean_token(value: str) -> str:
    value = value.strip().strip("`\"'")
    while value and value[-1] in TRAILING_PUNCTUATION:
        value = value[:-1]
    return value


def _repo_top_levels(repo_root: Path) -> set[str]:
    levels = set(REPO_TOP_LEVEL_HINTS)
    try:
        for entry in repo_root.iterdir():
            levels.add(entry.name.lower())
    except OSError:
        pass
    return levels


def _looks_like_path(value: str, repo_top_levels: set[str]) -> bool:
    s = value.strip()
    if not s or "\n" in s or "\r" in s:
        return False
    if DRIVE_RE.match(s) or s.startswith(("\\\\", "//", "~/", "~\\", "./", ".\\", "../", "..\\")):
        return True
    if "/" in s or "\\" in s:
        first = re.split(r"[\\/]", s, maxsplit=1)[0].lower()
        if first in repo_top_levels:
            return True
        if "cnhkmcp" in s.lower():
            return True
    return False


def _is_cnhkmcp_path(value: str) -> bool:
    lower = value.lower()
    if "cnhkmcp" not in lower:
        return False
    if "/" in value or "\\" in value:
        return True
    return bool(re.search(r"\.[A-Za-z0-9]{1,8}$", value))


def _exact_field_path(field_name: str, value: str, repo_top_levels: set[str]) -> str | None:
    s = value.strip()
    if not s or "\n" in s or "\r" in s:
        return None
    if field_name == "path" and _looks_like_path(s, repo_top_levels):
        return s
    if field_name == "source":
        if DRIVE_RE.match(s) and (
            " " not in s or re.search(r"\.[A-Za-z0-9]{1,8}$", s)
        ):
            return s
        if " " not in s and _looks_like_path(s, repo_top_levels):
            return s
    return None


def extract_path_candidates(
    value: str,
    field_name: str = "",
    repo_top_levels: set[str] | None = None,
) -> list[str]:
    """Extract path-like references from one string value.

    Relative tokens are accepted only when they start with a known repository
    top-level segment (or ``./`` / ``../``) so phrases such as ``brain/task.md``
    or ``2Y/RN`` are not misreported as repository paths.
    """
    levels = repo_top_levels if repo_top_levels is not None else set(REPO_TOP_LEVEL_HINTS)
    exact = _exact_field_path(field_name, value, levels)
    if exact is not None:
        return [exact]

    spans: list[tuple[int, int, str]] = []
    for regex in (WIN_EXT_PATH_RE, WIN_CNHKMCP_RE, WIN_SPACELESS_RE):
        for match in regex.finditer(value):
            raw = _clean_token(match.group(0))
            if not raw:
                continue
            if regex is WIN_CNHKMCP_RE and not _is_cnhkmcp_path(raw):
                continue
            spans.append((match.start(), match.start() + len(match.group(0)), raw))

    for match in CNHKMCP_TOKEN_RE.finditer(value):
        raw = _clean_token(match.group(0))
        if raw and _is_cnhkmcp_path(raw):
            spans.append((match.start(), match.start() + len(match.group(0)), raw))

    for match in REL_PATH_RE.finditer(value):
        raw = _clean_token(match.group(0))
        if not raw or "://" in raw or DRIVE_RE.match(raw) or ":" in raw:
            continue
        normalized = raw.replace("\\", "/")
        first = normalized.split("/", 1)[0].lower()
        is_relative_local = normalized.startswith(("./", "../")) or first in levels
        if not (is_relative_local or _is_cnhkmcp_path(raw)):
            continue
        spans.append((match.start(), match.start() + len(match.group(0)), raw))

    if not spans:
        return []
    spans.sort(key=lambda item: (item[0], -(item[1] - item[0])))
    kept: list[tuple[int, int, str]] = []
    for start, end, raw in spans:
        if any(start >= k_start and end <= k_end for k_start, k_end, _ in kept):
            continue
        kept.append((start, end, raw))
    kept.sort(key=lambda item: item[0])

    result: list[str] = []
    seen: set[tuple[int, int]] = set()
    for start, end, raw in kept:
        if (start, end) in seen:
            continue
        seen.add((start, end))
        result.append(raw)
    return result


def iter_string_leaves(value, path: str = ""):
    """Yield ``(field_name, string, subpath)`` for all string leaves."""
    if isinstance(value, str):
        field_name = path.rsplit(".", 1)[-1].split("[", 1)[0] if path else ""
        yield field_name, value, path
    elif isinstance(value, dict):
        for key, child in value.items():
            child_path = f"{path}.{key}" if path else str(key)
            yield from iter_string_leaves(child, child_path)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from iter_string_leaves(child, f"{path}[{index}]")


def _load_jsonl(path: Path, parse_errors: list[dict]) -> list[dict]:
    records: list[dict] = []
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        parse_errors.append({"path": str(path), "line": None, "message": f"cannot read file: {exc}"})
        return records
    for line_number, raw in enumerate(text.splitlines(), 1):
        if not raw.strip():
            continue
        try:
            value = json.loads(raw)
        except json.JSONDecodeError as exc:
            parse_errors.append({
                "path": str(path),
                "line": line_number,
                "message": f"invalid JSON: {exc.msg} (column {exc.colno})",
            })
            continue
        if not isinstance(value, dict):
            parse_errors.append({
                "path": str(path),
                "line": line_number,
                "message": "expected a JSON object per line",
            })
            continue
        records.append(value)
    return records


def _is_within_repo(path: Path, repo_root: Path) -> bool:
    try:
        path.resolve().relative_to(repo_root.resolve())
        return True
    except (OSError, ValueError):
        return False


def classify_reference(
    raw: str,
    repo_root: Path,
) -> tuple[str, Path, bool]:
    """Return ``(kind, resolved_path, exists)``.

    ``kind`` is one of ``local``, ``cnhkmcp`` or ``external``. External paths
    are never treated as missing even when absent from the current machine.
    """
    expanded = os.path.expandvars(os.path.expanduser(raw.strip()))
    is_cnhkmcp = _is_cnhkmcp_path(expanded)

    if DRIVE_RE.match(expanded) or expanded.startswith(("\\\\", "//")) or os.path.isabs(expanded):
        path = Path(expanded)
        if is_cnhkmcp:
            return "cnhkmcp", path, path.exists()
        if _is_within_repo(path, repo_root):
            return "local", path.resolve(), path.exists()
        return "external", path, path.exists()

    relative = expanded.replace("\\", "/")
    resolved = (repo_root / relative).resolve()
    if is_cnhkmcp:
        return "cnhkmcp", resolved, resolved.exists()
    return "local", resolved, resolved.exists()


def _record_reference(
    raw: str,
    origin: str,
    repo_root: Path,
    refs: list[dict],
    counts: dict[str, int],
) -> None:
    kind, resolved, exists = classify_reference(raw, repo_root)
    if kind == "local" and any(ch in raw for ch in "*?[") and not Path(raw.replace("\\", "/")).is_absolute():
        pattern = raw.replace("\\", "/")
        resolved = repo_root / pattern
        try:
            matches = list(repo_root.glob(pattern))
        except (OSError, ValueError):
            matches = []
        exists = bool(matches)
    if kind == "external":
        status = "external_ref"
        counts["external_ref"] += 1
        if exists:
            counts["external_present"] += 1
    elif kind == "cnhkmcp":
        if exists:
            status = "ok"
            counts["ok"] += 1
        else:
            status = "missing_cnhkmcp"
            counts["missing_cnhkmcp"] += 1
    else:
        if exists:
            status = "ok"
            counts["ok"] += 1
        else:
            status = "missing_local"
            counts["missing_local"] += 1
    counts["total"] += 1
    counts["by_kind"][kind] = counts["by_kind"].get(kind, 0) + 1
    refs.append({
        "raw": raw,
        "kind": kind,
        "status": status,
        "exists": exists,
        "resolved": str(resolved),
        "origin": origin,
    })


def _scan_evidence_item(
    item: dict,
    origin_prefix: str,
    repo_root: Path,
    repo_top_levels: set[str],
    refs: list[dict],
    counts: dict[str, int],
) -> None:
    for field_name, text, subpath in iter_string_leaves(item):
        if not _is_reference_field(field_name):
            continue
        for raw in extract_path_candidates(text, field_name, repo_top_levels):
            origin = f"{origin_prefix}.{subpath}" if subpath else origin_prefix
            _record_reference(raw, origin, repo_root, refs, counts)


def check_evidence_links(
    rules_path: Path,
    sources_path: Path,
    repo_root: Path,
    strict: bool = False,
    skill_md_path: Path | None = None,
) -> dict:
    repo_root = Path(repo_root).resolve()
    rules_path = Path(rules_path)
    sources_path = Path(sources_path)
    repo_top_levels = _repo_top_levels(repo_root)

    parse_errors: list[dict] = []
    warnings: list[dict] = []
    refs: list[dict] = []
    counts = {
        "total": 0,
        "ok": 0,
        "missing_local": 0,
        "missing_cnhkmcp": 0,
        "external_ref": 0,
        "external_present": 0,
        "by_kind": {},
    }

    rules = _load_jsonl(rules_path, parse_errors)
    sources = _load_jsonl(sources_path, parse_errors)

    for label, path, records in (
        ("rules", rules_path, rules),
        ("source-index", sources_path, sources),
    ):
        if path.is_file() and not records and not any(
            error.get("path") == str(path) for error in parse_errors
        ):
            warnings.append({
                "code": "empty_file",
                "origin": f"{label}:{path}",
                "message": f"{label} file contains no JSONL records",
            })

    for index, rule in enumerate(rules, 1):
        rule_id = str(rule.get("id") or f"rule[{index}]")
        origin = f"rule:{rule_id}"
        evidence = rule.get("evidence")
        if evidence is None:
            warnings.append({
                "code": "missing_evidence",
                "origin": origin,
                "message": "rule has no evidence field",
            })
            continue
        if not isinstance(evidence, list):
            warnings.append({
                "code": "invalid_evidence_type",
                "origin": origin,
                "message": "rule evidence must be a list",
            })
            continue
        if not evidence:
            warnings.append({
                "code": "empty_evidence",
                "origin": origin,
                "message": "rule evidence list is empty",
            })
            continue
        for evidence_index, item in enumerate(evidence, 1):
            if not isinstance(item, dict):
                warnings.append({
                    "code": "invalid_evidence_item",
                    "origin": f"{origin}.evidence[{evidence_index}]",
                    "message": "evidence item must be an object",
                })
                continue
            _scan_evidence_item(
                item,
                f"{origin}.evidence[{evidence_index}]",
                repo_root,
                repo_top_levels,
                refs,
                counts,
            )

    for index, source in enumerate(sources, 1):
        source_id = str(source.get("source_id") or f"source[{index}]")
        origin = f"source-index:{source_id}"
        for field_name, text, subpath in iter_string_leaves(source):
            if not _is_reference_field(field_name):
                continue
            for raw in extract_path_candidates(text, field_name, repo_top_levels):
                field_origin = f"{origin}.{subpath}" if subpath else origin
                _record_reference(raw, field_origin, repo_root, refs, counts)

    if skill_md_path is not None:
        skill_md_path = Path(skill_md_path)
        if skill_md_path.is_file():
            text = skill_md_path.read_text(encoding="utf-8-sig")
            for raw in extract_path_candidates(text, "", repo_top_levels):
                _record_reference(raw, f"skill-md:{skill_md_path.name}", repo_root, refs, counts)
        else:
            warnings.append({
                "code": "skill_md_missing",
                "origin": f"skill-md:{skill_md_path}",
                "message": "optional SKILL.md file not found",
            })

    if counts["total"] == 0:
        warnings.append({
            "code": "no_path_references",
            "origin": "report",
            "message": "no path-like references were discovered in the inputs",
        })

    failed = bool(
        parse_errors
        or counts["missing_local"]
        or counts["missing_cnhkmcp"]
        or (strict and warnings)
    )
    report = {
        "check": "v1-evidence-links",
        "status": "failed" if failed else "ok",
        "strict": bool(strict),
        "repo_root": str(repo_root),
        "rules_path": str(rules_path),
        "sources_path": str(sources_path),
        "total": counts["total"],
        "ok": counts["ok"],
        "missing_local": counts["missing_local"],
        "missing_cnhkmcp": counts["missing_cnhkmcp"],
        "external_ref": counts["external_ref"],
        "external_present": counts["external_present"],
        "warnings": warnings,
        "warning_count": len(warnings),
        "parse_errors": parse_errors,
        "by_kind": counts["by_kind"],
        "refs": refs,
    }
    if skill_md_path is not None:
        report["skill_md_path"] = str(skill_md_path)
    return report


def format_text(report: dict) -> str:
    lines = [
        f"V1 evidence link check: {report['status'].upper()}"
        + (" (strict)" if report.get("strict") else ""),
        f"repo_root: {report['repo_root']}",
        f"rules: {report['rules_path']}",
        f"sources: {report['sources_path']}",
        (
            "total={total} ok={ok} missing_local={missing_local} "
            "missing_cnhkmcp={missing_cnhkmcp} external_ref={external_ref} "
            "warnings={warning_count} parse_errors={parse_errors}"
        ).format(
            total=report["total"],
            ok=report["ok"],
            missing_local=report["missing_local"],
            missing_cnhkmcp=report["missing_cnhkmcp"],
            external_ref=report["external_ref"],
            warning_count=report["warning_count"],
            parse_errors=len(report["parse_errors"]),
        ),
    ]
    for ref in report["refs"]:
        if ref["status"] != "ok":
            lines.append(f"  [{ref['status']}] {ref['raw']}  <- {ref['origin']}")
    for warning in report["warnings"]:
        lines.append(f"  [warning:{warning['code']}] {warning['message']}  <- {warning['origin']}")
    for error in report["parse_errors"]:
        location = f":{error['line']}" if error.get("line") else ""
        lines.append(f"  [parse_error] {error['path']}{location}: {error['message']}")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Verify V1 evidence path references in worldquant-experience-reuse JSONL files."
    )
    parser.add_argument("--rules", type=Path, default=None, help="Path to rules.jsonl")
    parser.add_argument("--sources", type=Path, default=None, help="Path to source-index.jsonl")
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=None,
        help="Repository root used to resolve repo-relative paths (default: two levels above this script)",
    )
    parser.add_argument(
        "--skill-md",
        type=Path,
        default=None,
        help="Optional SKILL.md to additionally scan for path references",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat warnings (empty evidence, etc.) as failures; external_ref stays informational",
    )
    parser.add_argument("--format", choices=("json", "text"), default="json", help="Output format")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repo_root = (
        args.repo_root if args.repo_root is not None else Path(__file__).resolve().parents[2]
    ).resolve()
    default_ref_dir = repo_root / DEFAULT_REFERENCES_REL

    if args.rules is not None:
        rules_path = args.rules.resolve()
    elif args.sources is not None:
        rules_path = (args.sources.parent / "rules.jsonl").resolve()
    else:
        rules_path = (default_ref_dir / "rules.jsonl").resolve()

    if args.sources is not None:
        sources_path = args.sources.resolve()
    elif args.rules is not None:
        sources_path = (args.rules.parent / "source-index.jsonl").resolve()
    else:
        sources_path = (default_ref_dir / "source-index.jsonl").resolve()

    skill_md = args.skill_md.resolve() if args.skill_md is not None else None
    report = check_evidence_links(
        rules_path,
        sources_path,
        repo_root,
        strict=args.strict,
        skill_md_path=skill_md,
    )
    if args.format == "text":
        print(format_text(report))
    else:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())