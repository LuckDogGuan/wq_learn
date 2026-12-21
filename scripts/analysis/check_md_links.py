# -*- coding: utf-8 -*-
"""One-off relative Markdown link checker for the migrated knowledge base.

Default scope: docs/整理与研究, docs/archive, doc, README.md, AGENTS.md,
GLOSSARY.md and goal/START_HERE.md.  When docs/整理与研究/因子研究经验/文档归属清单.csv
is present, LOG-class historical evidence files are skipped by default because
they are append-only and must not be edited (use --include-logs to audit them).
--all scans every Markdown file in the repository except protected/ignored dirs.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path
from urllib.parse import unquote

SKIP_PARTS = {
    "Password", "reference", ".git", ".gitnexus", ".scratch",
    ".pytest_cache", "__pycache__", "data", "staging", "_route6_staging",
    "WebDataScope-1.0.6", ".agents",
}
DEFAULT_ROOTS = [
    "docs/整理与研究", "docs/archive", "doc",
    "README.md", "AGENTS.md", "GLOSSARY.md", "goal/START_HERE.md",
]
MANIFEST_REL = "docs/整理与研究/因子研究经验/文档归属清单.csv"
SCHEME_RE = re.compile(r"^(?:#|https?://|mailto:|tel:|data:|file:|ftp:|//)", re.I)
DRIVE_RE = re.compile(r"^[A-Za-z]:[\\/]")
TITLE_RE = re.compile(r'\s+"[^"]*"\s*$')


def load_manifest(root: Path) -> dict[str, str]:
    path = root / MANIFEST_REL
    if not path.exists():
        return {}
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return {row["path"]: row["class"] for row in csv.DictReader(handle) if row.get("path")}


def _mask_inline_code(line: str) -> str:
    chars = list(line)
    for match in re.finditer(r"`[^`]*`", line):
        for idx in range(match.start(), match.end()):
            chars[idx] = "\x00"
    return "".join(chars)


def extract_relative_targets(text: str) -> list[tuple[int, str]]:
    """Return (1-based line number, raw target) for inline Markdown links."""
    results: list[tuple[int, str]] = []
    in_fence = False
    for lineno, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        masked = _mask_inline_code(line)
        pos = 0
        while True:
            marker = masked.find("](", pos)
            if marker < 0:
                break
            k = marker + 2
            while k < len(masked) and masked[k] in " \t":
                k += 1
            if k < len(masked) and masked[k] == "<":
                end = masked.find(">", k + 1)
                if end < 0:
                    pos = marker + 2
                    continue
                raw = line[k + 1:end].strip()
                parse_end = end + 1
            else:
                depth = 0
                end = k
                while end < len(masked):
                    ch = masked[end]
                    if ch == "(":
                        depth += 1
                    elif ch == ")":
                        if depth == 0:
                            break
                        depth -= 1
                    end += 1
                raw = line[k:end].strip()
                raw = TITLE_RE.sub("", raw).strip()
                parse_end = end + 1
            if raw:
                results.append((lineno, raw))
            pos = parse_end
    return results


def is_relative_target(target: str) -> bool:
    if not target or SCHEME_RE.match(target) or DRIVE_RE.match(target):
        return False
    if target.startswith("/") or any(ch in target for ch in "{}*"):
        return False
    return True


def check_markdown_file(path: Path, root: Path) -> list[dict]:
    broken: list[dict] = []
    text = path.read_text(encoding="utf-8", errors="replace")
    for lineno, target in extract_relative_targets(text):
        if not is_relative_target(target):
            continue
        path_part = re.split(r"[?#]", target, maxsplit=1)[0]
        if not path_part:
            continue
        decoded = unquote(path_part)
        resolved = (path.parent / decoded).resolve()
        if not resolved.exists():
            try:
                rel_file = path.resolve().relative_to(root).as_posix()
            except ValueError:
                rel_file = path.as_posix()
            try:
                rel_target = resolved.relative_to(root).as_posix()
            except ValueError:
                rel_target = resolved.as_posix()
            broken.append({
                "file": rel_file,
                "line": lineno,
                "target": target,
                "resolved": rel_target,
            })
    return broken


def iter_markdown_files(root: Path, scan_all: bool = False) -> list[Path]:
    roots = [root] if scan_all else [root / item for item in DEFAULT_ROOTS]
    seen: set[Path] = set()
    files: list[Path] = []
    for base in roots:
        if not base.exists():
            continue
        candidates = base.rglob("*.md") if base.is_dir() else [base]
        for path in candidates:
            if not path.is_file():
                continue
            rel_parts = path.resolve().relative_to(root).parts
            if set(rel_parts) & SKIP_PARTS:
                continue
            if "legacy_core" in rel_parts and "runtime_data" in rel_parts:
                continue
            if path not in seen:
                seen.add(path)
                files.append(path)
    return sorted(files)


def check_repository(root: Path, scan_all: bool = False, include_logs: bool = False) -> dict:
    root = root.resolve()
    manifest = load_manifest(root)
    files = iter_markdown_files(root, scan_all=scan_all)
    checked_files = 0
    link_count = 0
    broken: list[dict] = []
    for path in files:
        try:
            rel = path.resolve().relative_to(root).as_posix()
        except ValueError:
            rel = path.as_posix()
        if not include_logs and manifest.get(rel) in {"LOG", "DUP"}:
            continue
        checked_files += 1
        text = path.read_text(encoding="utf-8", errors="replace")
        link_count += sum(1 for _, t in extract_relative_targets(text) if is_relative_target(t))
        broken.extend(check_markdown_file(path, root))
    return {
        "files": checked_files,
        "links": link_count,
        "broken": broken,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--all", action="store_true", help="scan all Markdown files in repo")
    parser.add_argument("--include-logs", action="store_true", help="also audit LOG-class files")
    parser.add_argument("--json", action="store_true", help="emit JSON summary")
    args = parser.parse_args()
    result = check_repository(args.root, scan_all=args.all, include_logs=args.include_logs)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"checked {result['files']} markdown files, {result['links']} relative links, broken {len(result['broken'])}")
        for item in result["broken"]:
            print(f"{item['file']}:{item['line']} -> {item['target']} (missing {item['resolved']})")
    return 1 if result["broken"] else 0


if __name__ == "__main__":
    raise SystemExit(main())