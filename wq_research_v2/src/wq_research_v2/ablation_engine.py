"""Single-axis ablation, expression-level dual-branch min(rank,rank), and Gate-3 stress test engine.

Strictly obeys Decision #3:
- ZERO +, *, add(), multiply(), trade_when()
- Dual-branch A-E sequence:
  A: rank(expr_a)
  B: rank(expr_b)
  C1: min(rank(expr_a), rank(expr_b))
  C2: reverse(min(rank(expr_a), rank(expr_b)))
  D: group_rank(min(rank(expr_a), rank(expr_b)), industry)
  E (optional): max(rank(expr_a), rank(expr_b))
- Auto sign-flip for Sharpe < -1.2 using reverse(...) with anti-recursion guard
- Gate-3 pre-submission stress test: Decay [0, 1, 3, 5, 10, 20] + 9 Neutralization sweep
"""
from __future__ import annotations

from dataclasses import replace
from typing import Any

from wq_research_v2.expr_validator import (
    BinOpNode, CallNode, ExprValidator, IdentNode, LiteralNode, UnaryOpNode, _Parser, tokenize,
)

DECAY_STRESS_SEQUENCE = (0, 1, 3, 5, 10, 20)
NEUT_STRESS_SEQUENCE = (
    "STATISTICAL",
    "CROWDING",
    "FAST",
    "SLOW",
    "MARKET",
    "SECTOR",
    "INDUSTRY",
    "SUBINDUSTRY",
    "REVERSION_AND_MOMENTUM",
)


def build_operator_ablations(
    expression: str, settings: dict, *, max_removed: int = 2, validator: ExprValidator | None = None,
) -> list[dict]:
    """Generate controlled FASTEXPR variants that retain the base set of fields."""
    validator = validator or ExprValidator()
    baseline = validator.validate(expression, settings)
    if not baseline.valid or not baseline.fields_used:
        return []
    root = _Parser(tokenize(expression)).parse()
    fields = set(baseline.fields_used)
    seen = {baseline.normalized_expr}
    trials = [(root, ())]
    items = []
    for _ in range(max_removed):
        next_trials = []
        for node, removed in trials:
            edits = sorted(_remove_one(node), key=lambda edit: edit[1] in {"ts_backfill", "group_backfill"})
            for variant, name in edits:
                candidate = _render(variant)
                report = validator.validate(candidate, settings)
                if not report.valid or set(report.fields_used) != fields or report.normalized_expr in seen:
                    continue
                seen.add(report.normalized_expr)
                operators = (*removed, name)
                next_trials.append((variant, operators))
                items.append({"expression": candidate, "removed_operators": list(operators)})
        trials = next_trials
    return items


def _remove_one(node):
    if isinstance(node, CallNode):
        if node.name.startswith("vec_") or node.name in {"group_cartesian_product", "densify", "convert", "inst_pnl"}:
            return
        # Group keys and conditional predicates are not signal operands.
        indices = range(len(node.args))
        if node.name.startswith("group_"):
            indices = indices[:1]
        elif node.name == "if_else":
            indices = indices[1:]
        for index in indices:
            for child, name in _remove_one(node.args[index]):
                yield replace(node, args=[*node.args[:index], child, *node.args[index + 1:]]), name
        if (node.name != "if_else" and node.args and not isinstance(node.args[0], LiteralNode)
                and all(_is_parameter(arg) for arg in (*node.args[1:], *node.kwargs.values()))):
            yield node.args[0], node.name
    elif isinstance(node, BinOpNode):
        for child, name in _remove_one(node.left):
            yield replace(node, left=child), name
        for child, name in _remove_one(node.right):
            yield replace(node, right=child), name
        if node.op in {"-", "/"} and not isinstance(node.left, LiteralNode) and _is_parameter(node.right):
            yield node.left, node.op
    elif isinstance(node, UnaryOpNode):
        for child, name in _remove_one(node.operand):
            yield replace(node, operand=child), name
        if node.op == "-" and not isinstance(node.operand, LiteralNode):
            yield node.operand, "unary -"


def _is_parameter(node):
    return isinstance(node, (IdentNode, LiteralNode)) or (
        isinstance(node, UnaryOpNode) and isinstance(node.operand, LiteralNode)
    )


def _render(node):
    if isinstance(node, CallNode):
        args = [_render(arg) for arg in node.args]
        args.extend(f"{name}={_render(value)}" for name, value in node.kwargs.items())
        return f"{node.name}({', '.join(args)})"
    if isinstance(node, BinOpNode):
        return f"({_render(node.left)} {node.op} {_render(node.right)})"
    if isinstance(node, UnaryOpNode):
        return f"{node.op}{_render(node.operand)}"
    if isinstance(node, IdentNode):
        return node.name
    return repr(node.value)


def build_sign_flip_expression(expr: str) -> str:
    """Flip expression sign with reverse(...) while preventing reverse(reverse(...)) recursion."""
    s = expr.strip()
    if s.startswith("reverse(") and s.endswith(")"):
        return s[len("reverse(") : -1].strip()
    if s.startswith("-(") and s.endswith(")"):
        return s[2:-1].strip()
    if s.startswith("-") and "(" not in s[:2]:
        return s[1:].strip()
    return f"reverse({s})"


def build_dual_branch_ablation(
    expr_a: str,
    expr_b: str,
    *,
    region: str,
    universe: str,
    base_settings: dict[str, Any],
    include_max: bool = False,
    group_dim: str = "industry",
) -> list[dict[str, Any]]:
    """Build Decision #3 compliant expression-level A-E single-axis ablation items."""
    a = expr_a.strip()
    b = expr_b.strip()
    items = [
        {
            "step": "A",
            "single_changed_axis": "baseline_branch_a",
            "atlas_layer": "L4",
            "source_side": "ADMIN_ORIGINAL",
            "author_id": "WL13229",
            "canonical_post_id": "23906082201239",
            "expression": f"rank({a})",
        },
        {
            "step": "B",
            "single_changed_axis": "baseline_branch_b",
            "atlas_layer": "L4",
            "source_side": "ADMIN_ORIGINAL",
            "author_id": "WL13229",
            "canonical_post_id": "23906082201239",
            "expression": f"rank({b})",
        },
        {
            "step": "C1",
            "single_changed_axis": "dual_branch_min",
            "atlas_layer": "L1-L4",
            "source_side": "ADMIN_ORIGINAL",
            "author_id": "WL13229",
            "canonical_post_id": "23906082201239",
            "expression": f"min(rank({a}), rank({b}))",
        },
        {
            "step": "C2",
            "single_changed_axis": "dual_branch_reverse_min",
            "atlas_layer": "L1-L4",
            "source_side": "ADMIN_ORIGINAL",
            "author_id": "WL13229",
            "canonical_post_id": "23906082201239",
            "expression": f"reverse(min(rank({a}), rank({b})))",
        },
        {
            "step": "D",
            "single_changed_axis": f"outer_group_rank_{group_dim}",
            "atlas_layer": "L5",
            "source_side": "TOP100_2026Q4",
            "author_id": "SZ83096",
            "canonical_post_id": "42509573118999",
            "expression": f"group_rank(min(rank({a}), rank({b})), {group_dim})",
        },
    ]
    if include_max:
        items.append({
            "step": "E",
            "single_changed_axis": "single_side_max",
            "atlas_layer": "L1-L4",
            "source_side": "TOP100_2026Q4",
            "author_id": "ZS59763",
            "canonical_post_id": "wangge_atlas",
            "expression": f"max(rank({a}), rank({b}))",
        })

    validator = ExprValidator()
    settings = dict(base_settings)
    settings.update({"region": region.upper(), "universe": universe.upper(), "delay": 1, "visualization": False})
    for it in items:
        rep = validator.validate(it["expression"], settings)
        it["validation_ok"] = rep.valid
        it["validation_errors"] = rep.errors
        it["counted_ops"] = rep.total_counted_calls
    return items


def build_gate3_stress_sweep(
    expression: str,
    base_settings: dict[str, Any],
    *,
    region: str,
) -> dict[str, list[dict[str, Any]]]:
    """Wang Ge Gate-3 stability stress suite: separate Decay [0,1,3,5,10,20] & 9 Neut sweeps (no Cartesian product)."""
    reg = region.upper()
    s_base = dict(base_settings)
    s_base["region"] = reg
    s_base["delay"] = 1
    s_base["visualization"] = False

    decay_items = []
    for d in DECAY_STRESS_SEQUENCE:
        decay_items.append({
            "single_changed_axis": f"decay={d}",
            "atlas_layer": "L6",
            "source_side": "TOP100_2026Q4",
            "author_id": "ZS59763",
            "expression": expression,
            "settings_override": {"decay": d},
        })

    neuts = list(NEUT_STRESS_SEQUENCE)
    if reg == "AMR":
        neuts = ["STATISTICAL", "MARKET", "SECTOR", "INDUSTRY", "SUBINDUSTRY", "COUNTRY"]
    elif reg in ("GLB", "EUR", "ASI"):
        neuts.append("COUNTRY")

    neut_items = []
    for n in neuts:
        neut_items.append({
            "single_changed_axis": f"neutralization={n}",
            "atlas_layer": "L6",
            "source_side": "TOP100_2026Q4",
            "author_id": "ZS59763",
            "expression": expression,
            "settings_override": {"neutralization": n},
        })

    return {"decay_sweep": decay_items, "neutralization_sweep": neut_items}
