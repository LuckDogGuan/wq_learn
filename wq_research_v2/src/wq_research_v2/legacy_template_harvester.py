"""Read-only import of distinct Gold templates into the blind ring."""
from __future__ import annotations

import ast
import hashlib
import json
import re
from pathlib import Path

from wq_research_v2.expr_validator import ExprValidator

_WINDOW = re.compile(r"(\bts_decay_linear\([^,()]+,\s*)(\d+)(\s*\))")
_TOKENS = re.compile(r"[A-Za-z_]\w*|\d+(?:\.\d+)?|[^\w\s]")
_BLOCKLIST_PATH = Path(__file__).resolve().parents[2] / "config" / "buggy_templates_blocklist.json"

# Semantic/meaningless patterns that produce cross-sectional constants, domain NaNs,
# double backfills, hardcoded magic thresholds, or zero-directionality noise.
_SEMANTIC_BLOCK_RE = re.compile(
    r"\b(?:group_mean|group_count|group_std_dev|group_sum|group_max|group_min"
    r"|log|sqrt|inverse|bucket|days_from_last_change|ts_count_nans|ts_backfill)\s*\("
    r"|\brank\s*\(\s*group_rank\s*\("
    r"|[<>]=?\s*-?\d+(?:\.\d+)?"
    r"|,\s*(?:[5-9]\d{2}|[1-9]\d{3,})\s*\)",
    re.IGNORECASE,
)


def _load_blocked_expressions() -> set[str]:
    if not _BLOCKLIST_PATH.is_file():
        return set()
    try:
        data = json.loads(_BLOCKLIST_PATH.read_text(encoding="utf-8"))
        return {re.sub(r"\s+", "", s.replace("{field}", "{x}")).lower() for s in data.get("blocked_normalized_expressions", [])}
    except Exception:
        return set()


def _signature(formula: str) -> set[str]:
    tokens = ["#" if token[0].isdigit() else token for token in _TOKENS.findall(formula)]
    return set(tokens) | {f"{left} {right}" for left, right in zip(tokens, tokens[1:])}


def _operator_formulas(path: Path):
    for declaration in ast.parse(path.read_text(encoding="utf-8")).body:
        if not isinstance(declaration, ast.FunctionDef) or not declaration.args.args:
            continue
        names = [arg.arg for arg in declaration.args.args]
        required = len(names) - len(declaration.args.defaults)
        returned = declaration.body[-1]
        if required != 1 or not isinstance(returned, ast.Return) or not isinstance(returned.value, ast.JoinedStr):
            continue
        values = {names[0]: "{x}"}
        for name, node in zip(names[1:], declaration.args.defaults):
            if isinstance(node, ast.Constant):
                values[name] = str(node.value)
        parts = []
        for part in returned.value.values:
            if isinstance(part, ast.Constant):
                parts.append(part.value)
            elif isinstance(part, ast.FormattedValue) and isinstance(part.value, ast.Name) and part.value.id in values:
                parts.append(values[part.value.id])
            else:
                break
        else:
            yield declaration.name, "".join(parts)


def harvest_legacy_templates(legacy_templates: Path, ring: dict, validator: ExprValidator | None = None) -> list[dict]:
    validator = validator or ExprValidator()
    catalog = legacy_templates / "forum_catalog" / "分类模板" / "待验证"
    formulas = [(entry["template_id"], entry["formula"])
                for file in sorted(catalog.glob("*/templates.json"))
                for entry in json.loads(file.read_text(encoding="utf-8"))["templates"]
                if 1 in entry.get("stages", ())]
    operators = legacy_templates / "all_operator_templates.py"
    if operators.is_file():
        formulas.extend(_operator_formulas(operators))
    known = [_signature(row["fmt"]) for key in ("good_ring", "unverified_ring", "stage3_excluded")
             for row in ring.get(key, []) if "fmt" in row]
    known.extend(_signature(row["skeleton"]) for row in ring.get("blacklisted_templates", {}).values())
    known.extend(_signature(fmt) for fmt in ring.get("stage3_excluded_fmts", []))
    blocked_exprs = _load_blocked_expressions()
    accepted = []
    for source, formula in formulas:
        fmt = formula.strip().replace("{field}", "{x}")
        fmt, changed = _WINDOW.subn(lambda m: f"{m[1]}{min((5, 10, 20), key=lambda n: abs(n - int(m[2])))}{m[3]}", fmt)
        if changed != len(re.findall(r"\bts_decay_linear\s*\(", fmt)):
            continue
        if source in ring.get("stage3_refiner_only_ids", ()) or "{x}" not in fmt or re.search(r"[+*]|\b(add|multiply|trade_when)\s*\(", fmt, re.I):
            continue
        if _SEMANTIC_BLOCK_RE.search(fmt) or re.sub(r"\s+", "", fmt).lower() in blocked_exprs:
            continue
        probe = validator.validate(fmt.replace("{x}", "jobos_probe"), {"delay": 1, "region": "EUR"})
        if not probe.valid or probe.fields_used != ["jobos_probe"]:
            continue
        signature = _signature(fmt)
        if max((len(signature & prior) / len(signature | prior) for prior in known), default=0) >= 0.65:
            continue
        known.append(signature)
        identity = hashlib.sha256(fmt.encode()).hexdigest()[:12]
        accepted.append({"id": f"JOS-L-{identity}", "side": "LEGACY_UNVERIFIED", "fmt": fmt, "source": source})
    return accepted
