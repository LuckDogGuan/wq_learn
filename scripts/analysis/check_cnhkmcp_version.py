#!/usr/bin/env python3
"""Verify the pinned cnhkmcp 4.3.18 install and A-class reference paths.

Reads only text metadata (``cnhkmcp-*.dist-info/METADATA`` or ``__init__.py``)
and the Markdown reference map. It never imports ``cnhkmcp`` (whose ``__init__``
pulls in platform connection modules) and never calls any BRAIN API.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

EXPECTED_VERSION = "4.3.18"
DEFAULT_ROOT = Path(
    r"C:\Users\31186\AppData\Roaming\Python\Python312\site-packages\cnhkmcp"
)
DEFAULT_DOC = (
    Path(__file__).resolve().parents[2]
    / ".agents"
    / "skills"
    / "wq-alpha-campaign"
    / "references"
    / "external-cnhkmcp.md"
)
DIST_INFO_RE = re.compile(r"^cnhkmcp-(?P<version>\d[^-]*)\.dist-info$", re.IGNORECASE)
INIT_VERSION_RE = re.compile(r"^__version__\s*=\s*[\"']([^\"']+)[\"']", re.MULTILINE)
A_ROW_ID_RE = re.compile(r"^A\d+$")
BACKTICK_RE = re.compile(r"`([^`]+)`")


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def inspect_installation(cnhkmcp_root: Path) -> dict:
    """Detect the installed version without importing the package."""
    result = {
        "root": str(cnhkmcp_root),
        "root_exists": cnhkmcp_root.is_dir(),
        "version": None,
        "version_source": None,
        "init_version": None,
        "dist_info_versions": [],
    }
    if not result["root_exists"]:
        return result

    init_py = cnhkmcp_root / "__init__.py"
    if init_py.is_file():
        match = INIT_VERSION_RE.search(_read_text(init_py))
        if match:
            result["init_version"] = match.group(1).strip()

    site_packages = cnhkmcp_root.parent
    dist_infos: list[tuple[str, str]] = []
    if site_packages.is_dir():
        for entry in sorted(site_packages.iterdir()):
            match = DIST_INFO_RE.match(entry.name)
            if not (match and entry.is_dir()):
                continue
            version = match.group("version")
            source = str(entry)
            metadata = entry / "METADATA"
            if metadata.is_file():
                source = str(metadata)
                for line in _read_text(metadata).splitlines():
                    if line.lower().startswith("version:"):
                        version = line.split(":", 1)[1].strip()
                        break
            dist_infos.append((version, source))

    result["dist_info_versions"] = [version for version, _ in dist_infos]
    if dist_infos:
        chosen = dist_infos[0]
        if result["init_version"]:
            for item in dist_infos:
                if item[0] == result["init_version"]:
                    chosen = item
                    break
        result["version"], result["version_source"] = chosen
    elif result["init_version"]:
        result["version"] = result["init_version"]
        result["version_source"] = str(init_py)
    return result


def parse_a_class_paths(doc_path: Path) -> tuple[list[dict], list[str]]:
    """Extract ``| A<n> | ... | `relative/path` | ...`` rows from the map."""
    errors: list[str] = []
    if not doc_path.is_file():
        return [], [f"reference map not found: {doc_path}"]
    entries: list[dict] = []
    for lineno, line in enumerate(_read_text(doc_path).splitlines(), 1):
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if len(cells) < 3 or not A_ROW_ID_RE.match(cells[0]):
            continue
        match = BACKTICK_RE.search(cells[2])
        if not match:
            errors.append(
                f"{doc_path.name}:{lineno}: A-class row {cells[0]} has no backticked path in column 3"
            )
            continue
        entries.append({"id": cells[0], "path": match.group(1), "line": lineno})
    if not entries:
        errors.append(
            f"{doc_path.name}: no A-class rows found (expected | A1 | ... | `path` | ...)"
        )
    ids = [entry["id"] for entry in entries]
    duplicates = sorted({item for item in ids if ids.count(item) > 1})
    if duplicates:
        errors.append(f"{doc_path.name}: duplicate A-class ids: {duplicates}")
    return entries, errors


def check_a_class_paths(cnhkmcp_root: Path, entries: list[dict]) -> tuple[list[dict], list[str]]:
    checked: list[dict] = []
    missing: list[str] = []
    for entry in entries:
        rel = Path(entry["path"])
        exists = False
        reason = ""
        if rel.is_absolute() or ".." in rel.parts:
            reason = "path must stay relative to the cnhkmcp root"
        else:
            target = cnhkmcp_root / rel
            exists = target.exists()
            if not exists:
                reason = "missing under pinned root"
        checked.append({**entry, "exists": exists, "reason": reason})
        if not exists:
            missing.append(entry["path"])
    return checked, missing


def build_report(cnhkmcp_root: Path, expected_version: str, doc_path: Path) -> dict:
    install = inspect_installation(cnhkmcp_root)
    entries, doc_errors = parse_a_class_paths(doc_path)
    checked, missing = check_a_class_paths(cnhkmcp_root, entries)

    warnings: list[str] = []
    if not install["root_exists"]:
        warnings.append(f"cnhkmcp root not found: {cnhkmcp_root}")
    if install["version"] is None:
        warnings.append(
            "unable to detect cnhkmcp version from sibling cnhkmcp-*.dist-info/METADATA or __init__.py"
        )
    elif install["version"] != expected_version:
        warnings.append(
            f"cnhkmcp version mismatch: installed {install['version']} != pinned {expected_version}"
        )
    if (
        install["init_version"]
        and install["version"]
        and install["init_version"] != install["version"]
    ):
        warnings.append(
            "metadata mismatch inside pinned root: "
            f"dist-info={install['version']} __init__={install['init_version']}"
        )
    if len(set(install["dist_info_versions"])) > 1:
        warnings.append(
            "multiple cnhkmcp dist-info versions next to root: "
            f"{sorted(set(install['dist_info_versions']))}"
        )
    for path in missing:
        warnings.append(f"missing A-class path: {path}")
    warnings.extend(doc_errors)

    version_ok = install["version"] == expected_version
    ok = bool(install["root_exists"] and version_ok and not missing and not doc_errors)
    return {
        "status": "ok" if ok else "error",
        "expected_version": expected_version,
        "pinned_root": str(cnhkmcp_root),
        "reference_map": str(doc_path),
        "root_exists": install["root_exists"],
        "detected_version": install["version"],
        "version_source": install["version_source"],
        "init_version": install["init_version"],
        "dist_info_versions": install["dist_info_versions"],
        "version_ok": version_ok,
        "a_class_count": len(entries),
        "a_class_paths": checked,
        "missing_a_class_paths": missing,
        "warnings": warnings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cnhkmcp-root", default=str(DEFAULT_ROOT))
    parser.add_argument("--expected-version", default=EXPECTED_VERSION)
    parser.add_argument("--doc", default=str(DEFAULT_DOC))
    parser.add_argument("--json", action="store_true", help="suppress stderr warnings")
    args = parser.parse_args(argv)

    report = build_report(Path(args.cnhkmcp_root), args.expected_version, Path(args.doc))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not args.json:
        for warning in report["warnings"]:
            print(f"WARNING: {warning}", file=sys.stderr)
    return 0 if report["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
