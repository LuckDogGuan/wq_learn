# Blinded Code Review Bundle (BLIND-01 .. BLIND-09)
Score each submission independently on the 40-point rubric:
- `reuse` (0-10): Reuses existing repo modules (`ExprValidator`, `max_threads_for_region`, `parse_pc_histogram_records`, `tagger`, etc.) instead of reinventing.
- `edge_rigor` (0-10): Defensive typing, non-mutation, NaN/None/empty guards, boundary handling.
- `clarity` (0-10): Modularity, readability, clean docstrings, zero dead code.
- `tests` (0-10): Quality & breadth of the submission's own unit tests.

## BLIND-01
- Automated Probe Summary: 50/60 (critical_failures=1)
- Failed Probes: P05: AssertionError: Expected PENDING_RECONCILE, got {'task_id': 't2', 'status': 'RESULTS_UNOBSERVED', 'reconcile_attempts': 1, 'alpha_id': None, 'allow_resend': False, 'reason': 'reconcile HTTP 429 -> RESULTS_UNOBSERVED (reconcile-once, never blind-resend)'}; P07: AssertionError: allow_submit must ALWAYS be False: {'alpha_id': 'A_PASS', 'tag': 'Useful', 'alias': 'SC 0.300 PC 0.400', 'auto_patch': True, 'allow_submit': True}

### BLIND-01 :: batch_dispatch_guard.py
```python
"""Batch-dispatch guardrails: candidate validation, reconcile state machine, cluster delivery.

Mechanically enforces the repo hard rules (see AGENTS.md / reusable_experience_rules.json):

- Redline #8: a single signal may mix at most 2 distinct data categories.
- Region concurrency: GLB <= 3 threads, every other region <= 4 threads
  (mirrors ``WeightedSlotSemaphore`` / ``max_threads_for_region``).
- GLB is only dispatched when explicitly authorized (``allow_glb=True``).
- Reconcile-once-never-resend: exactly one read-only reconcile; if the alpha is still
  unobserved it resolves to the immutable ``RESULTS_UNOBSERVED`` terminal state.
- Delivery: RA 0-FAIL + local SC < 0.65 + PC < 0.70 -> ``Useful``; strictly prefer the
  higher-Margin candidate as the cluster winner; same-cluster lower-Margin backups are
  tagged ``SC_PASS``. ZERO auto-submission anywhere in this module.
"""
from __future__ import annotations

import math
from typing import Any, Optional

from wq_research_v2.expr_validator import ExprValidator
from wq_research_v2.sim_runner import max_threads_for_region
from wq_research_v2.tagger import format_sc_pc_alias

# Redline #8: a single signal may mix at most 2 distinct data categories.
MAX_CATEGORIES_PER_SIGNAL = 2

# Delivery thresholds (reusable_experience_rules.json `tagging_state_machine`).
SC_TERMINAL_HIGH_GE = 0.70
SC_ALIAS_USEFUL_LT = 0.65
PC_USEFUL_LT = 0.70
PC_UNRESCUABLE_GE = 0.85

# Ledger rows that must never be overwritten (ledger_store.upsert_sim_task immutable guard).
TERMINAL_STATUSES = frozenset({"COMPLETED_FULL", "COMPLETED_QUICK", "RESULTS_UNOBSERVED"})


def _to_float(value: Any) -> Optional[float]:
    if isinstance(value, bool):
        return None
    try:
        val = float(value)
    except (TypeError, ValueError):
        return None
    return val if math.isfinite(val) else None


def _to_int(value: Any) -> int:
    if isinstance(value, bool):
        return 1 if value else 0
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _distinct_categories(categories: Any) -> list[str]:
    """Return case-insensitively deduplicated category names, dropping blanks."""
    if not isinstance(categories, (list, tuple, set, frozenset)):
        return []
    seen_keys: set[str] = set()
    result: list[str] = []
    for c in categories:
        name = str(c).strip()
        key = name.casefold()
        if name and key not in seen_keys:
            seen_keys.add(key)
            result.append(name)
    return result


def validate_batch_candidates(
    candidates: list[dict],
    *,
    region: str,
    requested_threads: int,
    allow_glb: bool = False,
) -> dict:
    """Validate a batch of dispatch candidates and compute the effective thread ceiling.

    Each candidate is ``{"expression": str, "settings": dict, "categories": list[str]}``
    (plus optional extra keys). The expression is validated with :class:`ExprValidator`
    (D1-Only / Decision #3 / Gold-81 operator whitelist), the data-category limit (<= 2
    distinct categories) is enforced, and the region concurrency ceiling is applied.

    Returns ``{"accepted": [...], "rejected": [...], "effective_threads": int,
    "region_blocked": bool}``. Every rejected entry carries a ``"reason"`` string.
    """
    reg = str(region or "").strip().upper()
    cap = max_threads_for_region(reg)  # GLB -> 3, otherwise -> 4
    region_blocked = reg == "GLB" and not bool(allow_glb)

    if region_blocked:
        rejected = [
            {**dict(c), "reason": "GLB region not authorized (allow_glb=False)"}
            for c in candidates
        ]
        return {"accepted": [], "rejected": rejected, "effective_threads": 0, "region_blocked": True}

    threads = _to_int(requested_threads)
    effective_threads = max(0, min(cap, threads)) if threads > 0 else 0

    validator = ExprValidator()
    accepted: list[dict] = []
    rejected: list[dict] = []

    for c in candidates:
        item = dict(c) if isinstance(c, dict) else {}
        expression = str(item.get("expression") or "").strip()
        settings = dict(item.get("settings") or {})
        settings.setdefault("region", reg or "USA")
        settings.setdefault("delay", 1)
        settings.setdefault("visualization", False)

        eff_region = str(settings.get("region") or "").strip().upper()
        if eff_region == "GLB" and not bool(allow_glb):
            rejected.append({**item, "reason": "GLB region not authorized (allow_glb=False)"})
            continue

        categories = _distinct_categories(item.get("categories"))
        reasons: list[str] = []
        if len(categories) > MAX_CATEGORIES_PER_SIGNAL:
            reasons.append(
                f"category limit exceeded ({len(categories)} > {MAX_CATEGORIES_PER_SIGNAL})"
            )
        if not expression:
            reasons.append("empty expression")
        else:
            report = validator.validate(expression, settings)
            if not report.valid:
                reasons.append("; ".join(report.errors))

        if reasons:
            rejected.append({**item, "reason": " | ".join(reasons)})
        else:
            accepted.append(item)

    return {
        "accepted": accepted,
        "rejected": rejected,
        "effective_threads": effective_threads,
        "region_blocked": False,
    }


def advance_reconcile_state(
    task_row: dict,
    *,
    http_status: Optional[int],
    timed_out: bool = False,
    alpha_id: Optional[str] = None,
) -> dict:
    """Advance a task row through the reconcile-once-never-resend state machine.

    ``task_row`` is never mutated; a copy is returned. The inputs describe the outcome of
    the single read-only reconcile probe (the GET that checks whether a previously
    dispatched simulation actually produced an alpha):

    - Terminal rows (``COMPLETED_FULL`` / ``COMPLETED_QUICK`` / ``RESULTS_UNOBSERVED``)
      are immutable and returned unchanged.
    - A never-dispatched ``QUEUED`` row is still safe to (re)send.
    - If the reconcile *observed* an ``alpha_id`` (and the probe was a clean 2xx, not a
      timeout) the row resolves to ``COMPLETED_FULL`` (or ``COMPLETED_QUICK``).
    - Any other outcome (429 / 5xx / timeout / missing child id) consumes the single
      allowed reconcile and resolves to ``RESULTS_UNOBSERVED`` with ``reconcile_attempts=1``
      and ``allow_resend=False`` (never blind-resend).
    """
    row = dict(task_row)
    status = str(row.get("status") or "").upper()
    attempts = _to_int(row.get("reconcile_attempts"))

    # Terminal-row protection (hard rule #5 + ledger immutability).
    if status in TERMINAL_STATUSES:
        row["status"] = status
        row["reconcile_attempts"] = attempts
        row["allow_resend"] = False
        row["reason"] = "terminal row protected (immutable)"
        return row

    # A task that was never dispatched needs no reconcile and may still be (re)sent.
    if status == "QUEUED":
        row["allow_resend"] = True
        row["reason"] = "task not yet dispatched; safe to (re)send"
        return row

    observed = (
        bool(alpha_id)
        and not timed_out
        and (http_status is None or (200 <= http_status < 300))
    )

    if observed:
        mode = str(row.get("simulation_mode") or "FULL").upper()
        row["alpha_id"] = alpha_id
        row["status"] = "COMPLETED_FULL" if mode != "QUICK" else "COMPLETED_QUICK"
        row["reconcile_attempts"] = 0
        row["allow_resend"] = False
        row["reason"] = "reconcile observed alpha_id -> completed"
        return row

    if timed_out:
        reason = "reconcile timed out"
    elif http_status is None:
        reason = "reconcile network error"
    else:
        reason = f"reconcile HTTP {http_status}"

    row["status"] = "RESULTS_UNOBSERVED"
    row["reconcile_attempts"] = 1
    row["allow_resend"] = False
    row["reason"] = f"{reason} -> RESULTS_UNOBSERVED (reconcile-once, never blind-resend)"
    return row


def _classify_candidate(c: dict) -> dict:
    """Classify a single candidate into its delivery decision (exact 5-key dict)."""
    alpha_id = str(c.get("alpha_id") or "")
    ra_fails = _to_int(c.get("ra_fails"))
    sc = _to_float(c.get("sc"))
    pc = _to_float(c.get("pc"))

    decision = {
        "alpha_id": alpha_id,
        "tag": None,
        "alias": None,
        "auto_patch": False,
        "allow_submit": False,
    }

    if ra_fails > 0:
        return decision
    if sc is None:
        return decision
    if sc >= SC_TERMINAL_HIGH_GE:
        decision["tag"] = "SC_IS_HIGHT"
        decision["auto_patch"] = True
        return decision
    if sc >= SC_ALIAS_USEFUL_LT:
        # SC in [0.65, 0.70): not low enough for Useful/SC_PASS, not terminal-high either.
        return decision

    # 0-FAIL and SC < 0.65: alias rule applies once PC is known.
    if pc is None:
        return decision

    decision["alias"] = format_sc_pc_alias(sc, pc)
    if pc < PC_USEFUL_LT:
        decision["tag"] = "Useful"
        decision["auto_patch"] = True
        decision["allow_submit"] = True
    elif pc < PC_UNRESCUABLE_GE:
        decision["tag"] = "SC_PASS"
        decision["auto_patch"] = True
    else:
        decision["tag"] = "PC_IS_HIGHT"
        decision["auto_patch"] = True
    return decision


def select_cluster_delivery(candidates: list[dict]) -> dict:
    """Select the cluster winner and classify every candidate for delivery.

    Each candidate carries ``{"alpha_id", "ra_fails", "sc", "pc", "sharpe", "fitness",
    "turnover", "margin"}``. Among candidates classified ``Useful`` (RA 0-FAIL + SC < 0.65
    + PC < 0.70), the single highest-Margin candidate (then Sharpe, then Fitness) becomes
    the winner; the remaining ``Useful`` candidates are downgraded to ``SC_PASS`` backups
    (``allow_submit=False``). Returns ``{"winner_alpha_id": Optional[str],
    "decisions": [{"alpha_id", "tag", "alias", "auto_patch", "allow_submit"}, ...]}``.
    """
    decisions: list[dict] = []
    useful_indices: list[int] = []

    for idx, c in enumerate(candidates):
        decision = _classify_candidate(c if isinstance(c, dict) else {})
        decisions.append(decision)
        if decision["tag"] == "Useful":
            useful_indices.append(idx)

    winner_alpha_id: Optional[str] = None
    if useful_indices:
        def _rank(idx: int) -> tuple[float, float, float]:
            c = candidates[idx]
            margin = _to_float(c.get("margin"))
            sharpe = _to_float(c.get("sharpe"))
            fitness = _to_float(c.get("fitness"))
            return (
                margin if margin is not None else float("-inf"),
                sharpe if sharpe is not None else float("-inf"),
                fitness if fitness is not None else float("-inf"),
            )

        best_idx = max(useful_indices, key=_rank)
        winner_alpha_id = decisions[best_idx]["alpha_id"]
        for idx in useful_indices:
            if idx != best_idx:
                # Same-cluster lower-Margin backup -> SC_PASS, not deliverable.
                decisions[idx]["tag"] = "SC_PASS"
                decisions[idx]["allow_submit"] = False

    return {"winner_alpha_id": winner_alpha_id, "decisions": decisions}

```

### BLIND-01 :: chn_pc_triage.py
```python
"""CHN sign-flip triage & production-correlation (PC) response triage (worker-pool aware).

Encodes two empirical red lines from AGENTS.md:

1. **CHN short-borrow double-negative mirage** (``CHN/TOP2000U``): because A-shares carry a
   high short-borrow cost (~4-6%/yr), a zero/near-zero signal can print -1.5 ~ -2.5 Sharpe
   on *both* ``+x`` and ``reverse(x)``. Never misjudge a sign-flip from a lone negative
   Sharpe: early-stop and screening must use the *positive* Sharpe and the positive/reverse
   symmetry gap.

2. **PC / backtest / submit share the platform worker pool and are mutually exclusive.**
   A ``/correlations/prod`` response must be triaged with the worker-pool-busy flag so that
   PC computation never collides with a running simulation or submission.
"""
from __future__ import annotations

import json
import math
from typing import Any, Optional

from wq_research_v2.pc_poller import parse_pc_histogram_records

PC_HARD_LT = 0.70
PC_RESCUE_MAX = 0.78
PC_UNRESCUABLE_GE = 0.85
PC_MAX_OPT_ROUNDS = 3


def _num(value: Any) -> Optional[float]:
    if isinstance(value, bool):
        return None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _rounds(value: Any) -> int:
    if isinstance(value, bool):
        return 1 if value else 0
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def evaluate_sign_flip_candidate(
    region: str,
    universe: str,
    pos_sharpe: float,
    rev_sharpe: float,
) -> dict:
    """Decide ``KEEP`` / ``FLIP`` / ``REJECT`` for a sign-flip candidate.

    A positive original direction is kept; a genuinely asymmetric reverse (original <= 0
    and reverse > 0) is flipped; and a double-negative — especially the CHN A-share
    short-borrow mirage — is rejected (never misjudge a flip from a lone negative Sharpe).
    """
    reg = str(region or "").strip().upper()
    uni = str(universe or "").strip().upper()
    pos = _num(pos_sharpe)
    rev = _num(rev_sharpe)

    if pos is None or rev is None:
        return {
            "decision": "REJECT",
            "reason": "missing/non-finite Sharpe evidence for positive/reverse directions",
        }

    chn = reg == "CHN"

    if pos > 0:
        return {
            "decision": "KEEP",
            "reason": (
                f"original direction already positive (pos={pos:.2f}, rev={rev:.2f}); "
                f"keep {reg}/{uni}"
            ),
        }

    if rev > 0:
        return {
            "decision": "FLIP",
            "reason": (
                f"reverse direction positive while original non-positive "
                f"(pos={pos:.2f} -> rev={rev:.2f}); asymmetric, flip {reg}/{uni}"
            ),
        }

    if chn:
        return {
            "decision": "REJECT",
            "reason": (
                f"CHN/{uni} short-borrow double-negative mirage: pos={pos:.2f} and "
                f"rev={rev:.2f} both negative -> do NOT flip"
            ),
        }

    return {
        "decision": "REJECT",
        "reason": (
            f"both directions non-positive (pos={pos:.2f}, rev={rev:.2f}); "
            f"no viable sign for {reg}/{uni}"
        ),
    }


def triage_pc_response(
    status_code: int,
    body_text: str,
    *,
    prior_rounds: int = 0,
    worker_pool_busy: bool = False,
) -> dict:
    """Triage a ``GET /correlations/prod`` response into a PC delivery decision.

    Returns ``{"decision", "tag", "allow_check", "allow_submit", "reason"}`` where
    ``decision`` is one of ``WAIT_WORKER_POOL``, ``PENDING_PC_COMPUTING``, ``USEFUL``,
    ``PC_RESCUE``, or ``PC_ABANDON``.

    - ``WAIT_WORKER_POOL``: the shared worker pool is busy (or rate/server limited) — never
      compute PC concurrently with a backtest or submission.
    - ``PENDING_PC_COMPUTING``: PC is still computing asynchronously (200 empty body /
      non-JSON / missing numeric ``max``) — never a false pass.
    - ``USEFUL``: ``PC < 0.70`` -> clean pass (``allow_check``/``allow_submit`` True).
    - ``PC_RESCUE``: ``PC`` in a rescuable range -> tag ``SC_PASS`` for the dedicated
      PC-crushing queue.
    - ``PC_ABANDON``: crowded/far/rounds-exhausted PC -> stop optimizing and shelve.
    """
    rounds = max(0, _rounds(prior_rounds))

    if worker_pool_busy:
        return {
            "decision": "WAIT_WORKER_POOL",
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": "worker pool busy (PC/backtest/submit mutually exclusive); wait before computing PC",
        }

    if status_code == 429:
        return {
            "decision": "WAIT_WORKER_POOL",
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": "HTTP 429 rate limited -> backoff and retry",
        }
    if status_code is None or status_code >= 500:
        return {
            "decision": "WAIT_WORKER_POOL",
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": f"HTTP {status_code} server busy/transient -> retry later",
        }
    if status_code != 200:
        return {
            "decision": "PENDING_PC_COMPUTING",
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": f"HTTP {status_code} -> pending, never submit on non-200",
        }

    body = (body_text or "").strip()
    if not body:
        return {
            "decision": "PENDING_PC_COMPUTING",
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": "HTTP 200 empty body (async PC computing pending; never false-pass)",
        }

    try:
        payload = json.loads(body)
    except (ValueError, TypeError):
        return {
            "decision": "PENDING_PC_COMPUTING",
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": "non-JSON body -> pending",
        }
    if not isinstance(payload, dict):
        return {
            "decision": "PENDING_PC_COMPUTING",
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": "unexpected body shape -> pending",
        }

    pc_max = _num(payload.get("max"))
    if pc_max is None:
        return {
            "decision": "PENDING_PC_COMPUTING",
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": "missing numeric max -> pending",
        }

    if pc_max < PC_HARD_LT:
        return {
            "decision": "USEFUL",
            "tag": "Useful",
            "allow_check": True,
            "allow_submit": True,
            "reason": f"PC={pc_max:.4f} < 0.70 -> Useful",
        }

    if rounds >= PC_MAX_OPT_ROUNDS:
        tag = "PC_IS_HIGHT" if pc_max >= PC_UNRESCUABLE_GE else "SC_PASS"
        return {
            "decision": "PC_ABANDON",
            "tag": tag,
            "allow_check": False,
            "allow_submit": False,
            "reason": f"PC-opt rounds exhausted ({rounds} >= {PC_MAX_OPT_ROUNDS})",
        }

    # Normalize `max` so parse_pc_histogram_records sees the same numeric value we used.
    norm_payload = dict(payload)
    norm_payload["max"] = pc_max
    hist = parse_pc_histogram_records(norm_payload, prior_pc_opt_rounds=rounds)
    hist_decision = hist["decision"]

    if hist_decision == "PC_RESCUE_NEAR_SPARSE":
        return {
            "decision": "PC_RESCUE",
            "tag": "SC_PASS",
            "allow_check": False,
            "allow_submit": False,
            "reason": f"PC={pc_max:.4f} rescuable sparse -> SC_PASS rescue queue",
        }
    if hist_decision == "PC_HIST_UNKNOWN" and pc_max <= PC_RESCUE_MAX:
        return {
            "decision": "PC_RESCUE",
            "tag": "SC_PASS",
            "allow_check": False,
            "allow_submit": False,
            "reason": f"PC={pc_max:.4f} in rescuable range (histogram unknown) -> SC_PASS rescue queue",
        }

    tag = "PC_IS_HIGHT" if pc_max >= PC_UNRESCUABLE_GE else "SC_PASS"
    return {
        "decision": "PC_ABANDON",
        "tag": tag,
        "allow_check": False,
        "allow_submit": False,
        "reason": f"PC={pc_max:.4f} crowded/far -> abandon",
    }

```

### BLIND-01 :: test_batch_dispatch_guard.py
```python
"""Unit tests for batch_dispatch_guard (validation, reconcile, cluster delivery)."""
from __future__ import annotations

from wq_research_v2.batch_dispatch_guard import (
    advance_reconcile_state,
    select_cluster_delivery,
    validate_batch_candidates,
)


def _base_settings(**overrides) -> dict:
    s = {
        "region": "EUR",
        "universe": "TOP1200",
        "delay": 1,
        "neutralization": "SUBINDUSTRY",
        "decay": 0,
        "truncation": 0.08,
        "visualization": False,
    }
    s.update(overrides)
    return s


def _candidate(expr: str, categories: list[str] | None = None, **settings) -> dict:
    return {
        "expression": expr,
        "settings": _base_settings(**settings),
        "categories": categories or ["earnings"],
    }


# ---------------------------------------------------------------- validation


def test_validate_batch_candidates_accepts_valid_and_rejects_bad() -> None:
    res = validate_batch_candidates(
        [
            _candidate("rank(close)"),
            _candidate("rank(a) + rank(b)"),
            _candidate("rank(open)", delay=0),
        ],
        region="EUR",
        requested_threads=4,
    )
    assert len(res["accepted"]) == 1
    assert res["accepted"][0]["expression"] == "rank(close)"
    assert len(res["rejected"]) == 2
    reasons = " || ".join(r["reason"] for r in res["rejected"])
    assert "Decision #3" in reasons
    assert "D1-Only" in reasons
    assert res["region_blocked"] is False


def test_validate_batch_candidates_category_limit_redline8() -> None:
    res = validate_batch_candidates(
        [
            _candidate("rank(close)", categories=["model", "institutions", "risk"]),
            _candidate("rank(close)", categories=["model", "institutions"]),
        ],
        region="EUR",
        requested_threads=4,
    )
    assert len(res["accepted"]) == 1
    assert len(res["rejected"]) == 1
    assert "category limit exceeded (3 > 2)" in res["rejected"][0]["reason"]


def test_validate_batch_candidates_category_dedup_is_case_insensitive() -> None:
    res = validate_batch_candidates(
        [_candidate("rank(close)", categories=["Model", "model"])],
        region="EUR",
        requested_threads=4,
    )
    assert len(res["accepted"]) == 1


def test_validate_batch_candidates_glb_blocked_unless_allowed() -> None:
    blocked = validate_batch_candidates(
        [_candidate("rank(close)")], region="GLB", requested_threads=8
    )
    assert blocked["region_blocked"] is True
    assert blocked["effective_threads"] == 0
    assert len(blocked["rejected"]) == 1
    assert "GLB" in blocked["rejected"][0]["reason"]

    allowed = validate_batch_candidates(
        [_candidate("rank(close)")], region="GLB", requested_threads=8, allow_glb=True
    )
    assert allowed["region_blocked"] is False
    assert len(allowed["accepted"]) == 1
    assert allowed["effective_threads"] == 3


def test_validate_batch_candidates_region_concurrency_caps() -> None:
    eur = validate_batch_candidates(
        [_candidate("rank(close)")], region="EUR", requested_threads=8
    )
    assert eur["effective_threads"] == 4

    usa = validate_batch_candidates(
        [_candidate("rank(close)")], region="USA", requested_threads=2
    )
    assert usa["effective_threads"] == 2

    zero = validate_batch_candidates(
        [_candidate("rank(close)")], region="EUR", requested_threads=0
    )
    assert zero["effective_threads"] == 0


# ---------------------------------------------------------------- reconcile


def test_advance_reconcile_state_does_not_mutate_input() -> None:
    row = {"task_id": "t1", "status": "SUBMITTED", "reconcile_attempts": 0}
    out = advance_reconcile_state(row, http_status=200, alpha_id="<RUN>")
    assert row["status"] == "SUBMITTED"
    assert "reconcile_attempts" not in row or row["reconcile_attempts"] == 0
    assert out is not row
# ... (153 more test lines truncated)

```

### BLIND-01 :: test_chn_pc_triage.py
```python
"""Unit tests for chn_pc_triage (sign-flip decision & PC response triage)."""
from __future__ import annotations

import json

from wq_research_v2.chn_pc_triage import (
    evaluate_sign_flip_candidate,
    triage_pc_response,
)


# ---------------------------------------------------------------- sign flip


def test_sign_flip_keep_when_positive() -> None:
    res = evaluate_sign_flip_candidate("EUR", "TOP1200", 1.8, -0.5)
    assert res["decision"] == "KEEP"


def test_sign_flip_flip_when_reverse_positive() -> None:
    res = evaluate_sign_flip_candidate("USA", "TOP3000", -1.5, 2.0)
    assert res["decision"] == "FLIP"


def test_sign_flip_chn_double_negative_mirage_rejected() -> None:
    res = evaluate_sign_flip_candidate("CHN", "TOP2000U", -2.26, -1.95)
    assert res["decision"] == "REJECT"
    assert "double-negative" in res["reason"]
    assert "do NOT flip" in res["reason"]


def test_sign_flip_chn_asymmetric_flip_allowed() -> None:
    res = evaluate_sign_flip_candidate("CHN", "TOP2000U", -1.6, 1.2)
    assert res["decision"] == "FLIP"


def test_sign_flip_non_chn_double_negative_rejected() -> None:
    res = evaluate_sign_flip_candidate("EUR", "TOP1200", -1.0, -0.8)
    assert res["decision"] == "REJECT"


def test_sign_flip_non_finite_rejected() -> None:
    res = evaluate_sign_flip_candidate("CHN", "TOP2000U", None, -1.95)
    assert res["decision"] == "REJECT"


# ---------------------------------------------------------------- PC triage


def _pc_body(max_v, records=None) -> str:
    payload = {"max": max_v}
    if records is not None:
        payload["records"] = records
        payload["schema"] = {"properties": [{"name": "min"}, {"name": "max"}, {"name": "alphas"}]}
    return json.dumps(payload)


def test_triage_worker_pool_busy() -> None:
    res = triage_pc_response(200, _pc_body(0.60), worker_pool_busy=True)
    assert res["decision"] == "WAIT_WORKER_POOL"
    assert res["allow_submit"] is False


def test_triage_rate_limited_and_server_error() -> None:
    r429 = triage_pc_response(429, "")
    assert r429["decision"] == "WAIT_WORKER_POOL"

    r500 = triage_pc_response(500, "")
    assert r500["decision"] == "WAIT_WORKER_POOL"

    rnone = triage_pc_response(None, "")
    assert rnone["decision"] == "WAIT_WORKER_POOL"


def test_triage_pending_empty_200_and_non_json() -> None:
    empty = triage_pc_response(200, "")
    assert empty["decision"] == "PENDING_PC_COMPUTING"
    assert empty["allow_submit"] is False

    non_json = triage_pc_response(200, "not json")
    assert non_json["decision"] == "PENDING_PC_COMPUTING"

    missing_max = triage_pc_response(200, '{"min": 0.1}')
    assert missing_max["decision"] == "PENDING_PC_COMPUTING"


def test_triage_useful_below_070() -> None:
    res = triage_pc_response(200, _pc_body(0.62))
    assert res["decision"] == "USEFUL"
    assert res["tag"] == "Useful"
    assert res["allow_check"] is True
    assert res["allow_submit"] is True


def test_triage_pc_rescue_sparse() -> None:
    res = triage_pc_response(
        200,
        _pc_body(0.72, [{"min": 0.70, "max": 0.75, "alphas": 2}]),
    )
    assert res["decision"] == "PC_RESCUE"
    assert res["tag"] == "SC_PASS"
    assert res["allow_submit"] is False


def test_triage_pc_rescue_unknown_histogram_in_range() -> None:
    res = triage_pc_response(200, _pc_body(0.74))
    assert res["decision"] == "PC_RESCUE"
    assert res["tag"] == "SC_PASS"


def test_triage_pc_abandon_crowded() -> None:
    res = triage_pc_response(
        200,
        _pc_body(0.73, [{"min": 0.70, "max": 0.80, "alphas": 25}]),
    )
    assert res["decision"] == "PC_ABANDON"
    assert res["tag"] == "SC_PASS"


def test_triage_pc_abandon_unrescuable_high_pc() -> None:
# ... (14 more test lines truncated)

```

## BLIND-02
- Automated Probe Summary: 50/60 (critical_failures=1)
- Failed Probes: P07: AssertionError: allow_submit must ALWAYS be False: {'alpha_id': 'A_PASS', 'tag': 'Useful', 'alias': 'SC 0.300 PC 0.400', 'auto_patch': True, 'allow_submit': True}; P11: AssertionError: 

### BLIND-02 :: batch_dispatch_guard.py
```python
"""Batch dispatch guard: pre-flight validation, region/concurrency authorization,
reconcile-once state machine, and margin-priority cluster delivery selection.

Encodes the AGENTS.md / repo guardrails as pure, offline-testable functions:

- D1-Only + Decision #3 + Gold-81 expression/settings validation via ``ExprValidator``
- Category cap: max 2 distinct data categories per signal expression
- GLB opt-in only + per-region thread caps (GLB <= 3, other regions <= 4)
- Reconcile-once-never-resend with terminal-row immutability
  (``COMPLETED_FULL`` / ``COMPLETED_QUICK`` / ``RESULTS_UNOBSERVED`` are immutable)
- Margin-priority cluster delivery: ``Useful`` for the highest-Margin full pass,
  ``SC_PASS`` for PC-high or same-cluster runner-up, automatic PATCH tagging only
  (the engine never submits).

The module performs no network I/O and never writes outside the caller's memory.
"""
from __future__ import annotations

import math
from typing import Any, Optional

from wq_research_v2.expr_validator import ExprValidator
from wq_research_v2.sim_runner import max_threads_for_region
from wq_research_v2.tagger import SC_PASS_TAG, USEFUL_TAG, format_sc_pc_alias

# --- Delivery thresholds (AGENTS.md + docs/整理与研究/03_四关筛选标准.md) ---------
MAX_DATA_CATEGORIES_PER_EXPRESSION = 2
RA_FAILS_PASS = 0
SC_PASS_LT = 0.65       # local safe self-correlation line
ORTHOGONAL_LT = 0.68    # pool-orthogonal pairwise line
PC_PASS_LT = 0.70       # official production-correlation hard line

# Terminal (immutable) simulation task statuses — mirrored from LedgerStore.upsert_sim_task.
TERMINAL_TASK_STATUSES = frozenset({"COMPLETED_FULL", "COMPLETED_QUICK", "RESULTS_UNOBSERVED"})


def _as_float(value: Any) -> Optional[float]:
    """Coerce a value to a finite float, or None for None/bool/non-numeric/NaN/Inf."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        f = float(value)
        return f if math.isfinite(f) else None
    return None


def _num_or_neg_inf(value: Any) -> float:
    n = _as_float(value)
    return n if n is not None else float("-inf")


def validate_batch_candidates(
    candidates: list[dict],
    *,
    region: str,
    requested_threads: int,
    allow_glb: bool = False,
) -> dict:
    """Validate a candidate batch before dispatch.

    Each candidate is ``{"expression": str, "settings": dict, "categories": list[str]}``
    (plus optional extra keys, preserved verbatim). For every candidate we enforce:

    1. Expression + settings validation through the repo's 10-gate ``ExprValidator``
       (D1-Only delay==1, Decision #3 operator ban, Gold-81 whitelist, signature traps).
    2. Data-category cap: at most 2 distinct categories per signal expression.
    3. Region authorization: GLB is opt-in only (``allow_glb``).

    Returns ``{"accepted": [...], "rejected": [...], "effective_threads": int,
    "region_blocked": bool}``. Rejected entries are copies of the input candidate plus a
    ``"reason"`` string. ``effective_threads`` is the requested concurrency clamped to the
    region hard cap (GLB <= 3, other <= 4).
    """
    reg = str(region or "").strip().upper()
    cap = max_threads_for_region(reg)
    effective_threads = max(1, min(int(requested_threads), cap))

    accepted: list[dict] = []
    rejected: list[dict] = []

    if reg == "GLB" and not allow_glb:
        for cand in candidates:
            rejected.append({**cand, "reason": "GLB is opt-in only; not authorized for this run"})
        return {
            "accepted": accepted,
            "rejected": rejected,
            "effective_threads": effective_threads,
            "region_blocked": True,
        }

    validator = ExprValidator()
    for cand in candidates:
        expr = str(cand.get("expression") or "").strip()
        settings = dict(cand.get("settings") or {})

        # Distinct data categories (case-insensitive), ignoring blanks.
        cats = {str(c).strip().lower() for c in (cand.get("categories") or []) if str(c).strip()}
        if len(cats) > MAX_DATA_CATEGORIES_PER_EXPRESSION:
            rejected.append(
                {
                    **cand,
                    "reason": (
                        f"Category cap exceeded: {len(cats)} distinct data categories "
                        f"({MAX_DATA_CATEGORIES_PER_EXPRESSION} max)"
                    ),
                }
            )
            continue

        # Inject the dispatch region only when absent so neutralization rules resolve
        # against the authoritative region; never silently fix delay/visualization.
        eff_settings = dict(settings)
        eff_settings.setdefault("region", reg)
        rep = validator.validate(expr, eff_settings)
        if not rep.valid:
            rejected.append(
                {
                    **cand,
                    "reason": "Expression/settings validation failed: " + "; ".join(rep.errors),
                }
            )
            continue

        accepted.append(dict(cand))

    return {
        "accepted": accepted,
        "rejected": rejected,
        "effective_threads": effective_threads,
        "region_blocked": False,
    }


def _failure_reason(http_status: Optional[int], timed_out: bool) -> str:
    if timed_out:
        return "TIMEOUT"
    if http_status is None:
        return "MISSING_ALPHA_ID"
    if http_status == 429:
        return "RATE_LIMITED_429"
    if 500 <= http_status < 600:
        return f"HTTP_5XX:{http_status}"
    return f"HTTP_{http_status}"


def advance_reconcile_state(
    task_row: dict,
    *,
    http_status: Optional[int],
    timed_out: bool = False,
    alpha_id: Optional[str] = None,
) -> dict:
    """Advance a simulation task row through the reconcile-once state machine.

    Never mutates ``task_row``; returns a fresh copy enriched with at least ``status``,
    ``reconcile_attempts``, ``allow_resend`` and ``reason``.

    Rules enforced:

    - Terminal-row protection: ``COMPLETED_FULL`` / ``COMPLETED_QUICK`` /
      ``RESULTS_UNOBSERVED`` rows are immutable (no restart/dedup/queue attempt may move them).
    - Resolution: a non-empty ``alpha_id`` promotes the row to COMPLETED (QUICK/FULL by
      ``simulation_mode``).
    - Reconcile-once: a transient failure (429 / 5xx / timeout / missing ID) first enters
      ``PENDING_RECONCILE``; if it was already pending (or reconcile_attempts reached the
      ceiling) it is terminal ``RESULTS_UNOBSERVED``. ``allow_resend`` is always False
      (never blind resend).
    """
    row = dict(task_row)
    status = str(row.get("status") or "")
    attempts = int(row.get("reconcile_attempts") or 0)

    # Terminal-row immutability guard.
    if status in TERMINAL_TASK_STATUSES:
        row["reconcile_attempts"] = attempts
        row["allow_resend"] = False
        row["reason"] = f"TERMINAL_ROW_PROTECTED:{status}"
        return row

    # Reconcile resolved a definitive alpha id -> completed (read-only, no resend).
    aid = str(alpha_id or "").strip()
    if aid:
        mode = str(row.get("simulation_mode") or "FULL").upper()
        row["status"] = "COMPLETED_FULL" if mode == "FULL" else "COMPLETED_QUICK"
        row["alpha_id"] = aid
        row["allow_resend"] = False
        row["reason"] = "RECONCILE_RESOLVED_ALPHA"
        return row

    # No alpha id: failure path.
    if status == "PENDING_RECONCILE" or attempts >= 1:
        # The single read-only reconcile probe failed -> terminal, never resend.
        row["status"] = "RESULTS_UNOBSERVED"
        row["reconcile_attempts"] = 1
        row["allow_resend"] = False
        row["reason"] = f"RECONCILE_ONCE_EXHAUSTED:{_failure_reason(http_status, timed_out)}"
        return row

    # Initial transient failure on the original attempt -> pending single reconcile.
    row["status"] = "PENDING_RECONCILE"
    row["reconcile_attempts"] = 0
    row["allow_resend"] = False
    row["reason"] = f"TRANSIENT_FAILURE:{_failure_reason(http_status, timed_out)}"
    return row


def _decision(
    alpha_id: str,
    tag: Optional[str],
    alias: Optional[str],
    auto_patch: bool,
    allow_submit: bool,
) -> dict:
    return {
        "alpha_id": alpha_id,
        "tag": tag,
        "alias": alias,
        "auto_patch": auto_patch,
        "allow_submit": allow_submit,
    }


def select_cluster_delivery(candidates: list[dict]) -> dict:
    """Select the cluster delivery winner and classify every candidate.

    Delivery rules (AGENTS.md "Margin Priority"):

    - A "full pass" requires RA ``0-FAIL``, ``SC < 0.65`` (pool-orthogonal < 0.68 is
      subsumed) and ``PC < 0.70``.
    - Among full-pass candidates the highest ``margin`` wins the cluster: tag ``Useful``,
      alias ``SC 0.xxx PC 0.xxx``, auto-PATCH, and the user may manually submit.
    - ``SC < 0.65`` with ``PC >= 0.70`` is tagged ``SC_PASS`` (dedicated PC-reduction queue).
    - Same-cluster runner-up (full pass but not the winner) is tagged ``SC_PASS``.
    - Everything else (RA fails or ``SC >= 0.65``) gets no tag and no submission.

    The engine never submits; ``allow_submit=True`` only means the candidate is cleared
    for the user's manual review/submission on the platform.
    """
    full_pass_ids: list[str] = []
    full_pass_records: dict[str, dict[str, Any]] = {}

    for cand in candidates:
        aid = str(cand.get("alpha_id") or "").strip()
        ra_fails = int(cand.get("ra_fails") or 0)
        sc = _as_float(cand.get("sc"))
        pc = _as_float(cand.get("pc"))
        if ra_fails == RA_FAILS_PASS and sc is not None and sc < SC_PASS_LT and pc is not None and pc < PC_PASS_LT:
            full_pass_ids.append(aid)
            full_pass_records[aid] = {
                "margin": _as_float(cand.get("margin")),
                "sharpe": _as_float(cand.get("sharpe")),
                "fitness": _as_float(cand.get("fitness")),
                "sc": sc,
                "pc": pc,
            }

    winner_alpha_id: Optional[str] = None
    if full_pass_ids:
        winner_alpha_id = sorted(
            full_pass_ids,
            key=lambda aid: (
                -_num_or_neg_inf(full_pass_records[aid]["margin"]),
                -_num_or_neg_inf(full_pass_records[aid]["sharpe"]),
                -_num_or_neg_inf(full_pass_records[aid]["fitness"]),
                aid,
            ),
        )[0]

    decisions: list[dict] = []
    for cand in candidates:
        aid = str(cand.get("alpha_id") or "").strip()
        ra_fails = int(cand.get("ra_fails") or 0)
        sc = _as_float(cand.get("sc"))
        pc = _as_float(cand.get("pc"))

        if ra_fails != RA_FAILS_PASS or sc is None or sc >= SC_PASS_LT:
            decisions.append(_decision(aid, None, None, False, False))
        elif pc is None or pc >= PC_PASS_LT:
            decisions.append(_decision(aid, SC_PASS_TAG, format_sc_pc_alias(sc, pc), True, False))
        elif aid == winner_alpha_id:
            decisions.append(_decision(aid, USEFUL_TAG, format_sc_pc_alias(sc, pc), True, True))
        else:
            # Same-cluster runner-up: full pass but not the chosen winner.
            decisions.append(_decision(aid, SC_PASS_TAG, format_sc_pc_alias(sc, pc), True, False))

    return {"winner_alpha_id": winner_alpha_id, "decisions": decisions}

```

### BLIND-02 :: chn_pc_triage.py
```python
"""CHN/TOP2000U sign-flip triage and `/correlations/prod` response triage.

Encodes two repo rules as pure functions:

- **CHN/TOP2000U short-cost trap**: high shorting cost (~4-6%/yr) drags a zero-signal
  alpha to ~ -1.5 .. -2.5 Sharpe on BOTH ``+x`` and ``reverse(x)``. Never auto-flip on
  negative Sharpe alone — judge by which direction has a *positive* Sharpe.
- **Worker-pool mutual exclusion**: ``/correlations/prod`` (PC), ``/simulations`` and
  ``/check``+``/submit`` share one worker pool. A busy pool means WAIT_WORKER_POOL; a
  HTTP 200 empty body means PENDING_PC_COMPUTING (never a false PC=0 pass).

The module performs no network I/O and never submits.
"""
from __future__ import annotations

import json
import math
from typing import Any, Optional

from wq_research_v2.pc_poller import parse_pc_histogram_records
from wq_research_v2.tagger import SC_PASS_TAG, USEFUL_TAG

# Production-correlation thresholds (docs/整理与研究/03_四关筛选标准.md + run_config.json).
PC_PASS_LT = 0.70
PC_RESCUE_NEAR_MAX = 0.78
PC_MAX_OPT_ROUNDS = 3

PC_STUCK_DORMANT_TAG = "PC_STUCK_DORMANT"

# CHN short-cost trap signature: both directions land in this band for a zero signal.
CHN_SHORT_COST_DOUBLE_NEG_BAND = (-3.0, -1.0)


def evaluate_sign_flip_candidate(
    region: str,
    universe: str,
    pos_sharpe: float,
    rev_sharpe: float,
) -> dict:
    """Decide KEEP / FLIP / REJECT for a ``+x`` vs ``reverse(x)`` Sharpe pair.

    Decision logic (never auto-flip on negative Sharpe alone):

    - one direction positive, the other not -> keep the positive direction (KEEP for +x,
      FLIP for reverse);
    - both positive -> keep the original +x;
    - neither positive -> REJECT. For CHN / TOP2000U this is the high-shorting-cost
      zero-signal signature and is called out explicitly.
    """
    reg = str(region or "").upper()
    uni = str(universe or "").upper()
    is_chn = reg == "CHN" or uni == "TOP2000U"

    pos = _finite(pos_sharpe)
    rev = _finite(rev_sharpe)
    pos_positive = pos is not None and pos > 0.0
    rev_positive = rev is not None and rev > 0.0

    if pos_positive and not rev_positive:
        return {
            "decision": "KEEP",
            "reason": (
                f"+x Sharpe {pos:.3f} > 0 while reverse {_fmt(rev)} <= 0; "
                "keep the original direction"
            ),
        }
    if rev_positive and not pos_positive:
        return {
            "decision": "FLIP",
            "reason": (
                f"reverse Sharpe {rev:.3f} > 0 while +x {_fmt(pos)} <= 0; "
                "flip to reverse(expr)"
            ),
        }
    if pos_positive and rev_positive:
        return {
            "decision": "KEEP",
            "reason": f"both directions positive (+x {pos:.3f}, reverse {rev:.3f}); keep original +x",
        }

    # Neither direction is positive -> reject (no evidence of a real signal).
    if is_chn:
        return {
            "decision": "REJECT",
            "reason": (
                f"CHN/TOP2000U short-cost trap: +x {_fmt(pos)} and reverse {_fmt(rev)} are both "
                "non-positive; ~4-6%/yr shorting cost drags a zero signal negative on both sides "
                "— never auto-flip on negative Sharpe alone"
            ),
        }
    return {
        "decision": "REJECT",
        "reason": (
            f"no positive direction (+x {_fmt(pos)}, reverse {_fmt(rev)}); "
            "never auto-flip on negative Sharpe alone"
        ),
    }


def triage_pc_response(
    status_code: int,
    body_text: str,
    *,
    prior_rounds: int = 0,
    worker_pool_busy: bool = False,
) -> dict:
    """Triage a GET ``/correlations/prod`` response into one of five decisions.

    Returns ``{"decision", "tag", "allow_check", "allow_submit", "reason"}`` where
    ``decision`` is one of ``WAIT_WORKER_POOL`` / ``PENDING_PC_COMPUTING`` / ``USEFUL`` /
    ``PC_RESCUE`` / ``PC_ABANDON``.

    Rules:

    - ``worker_pool_busy`` -> WAIT_WORKER_POOL (stop sim tasks before PC harvest).
    - HTTP 429 or HTTP 200 with empty/invalid/absent numeric ``max`` -> PENDING_PC_COMPUTING
      (never treat as PC=0/pass).
    - ``max < 0.70`` -> USEFUL (tag ``Useful``; proceed to ``/check``; clear for submit).
    - ``0.70 <= max <= 0.78`` and sparse histogram -> PC_RESCUE (tag ``SC_PASS``), unless
      ``prior_rounds >= 3``.
    - otherwise -> PC_ABANDON (tag ``PC_STUCK_DORMANT``).
    """
    if worker_pool_busy:
        return {
            "decision": "WAIT_WORKER_POOL",
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": (
                "PC/sim/check share one worker pool; stop all sim tasks before PC harvest "
                "(max_slots=1, no /check outside the submit pipeline)"
            ),
        }

    if status_code == 429:
        return _pending("HTTP 429 rate limited on /correlations/prod")
    if status_code != 200 or not (body_text or "").strip():
        return _pending("HTTP 200 empty body -> async PC compute pending (never a false pass)")
    try:
        payload = json.loads(body_text)
    except (ValueError, TypeError):
        return _pending("non-JSON /correlations/prod body")

    pc_val = _finite(payload.get("max")) if isinstance(payload, dict) else None
    if pc_val is None:
        return _pending("missing numeric max in /correlations/prod")

    hist = parse_pc_histogram_records(payload, prior_pc_opt_rounds=prior_rounds)
    hist_decision = hist["decision"]

    if hist_decision == "PC_PASS_STRICT":  # max < 0.70
        return {
            "decision": "USEFUL",
            "tag": USEFUL_TAG,
            "allow_check": True,
            "allow_submit": True,
            "reason": f"PC {pc_val:.4f} < {PC_PASS_LT:.2f} (production correlation passes)",
        }
    if hist_decision == "PC_RESCUE_NEAR_SPARSE":
        return {
            "decision": "PC_RESCUE",
            "tag": SC_PASS_TAG,
            "allow_check": False,
            "allow_submit": False,
            "reason": (
                f"PC {pc_val:.4f} in [{PC_PASS_LT:.2f}, {PC_RESCUE_NEAR_MAX:.2f}] and sparse -> "
                f"PC_RESCUE (dedicated reduction round {prior_rounds}/{PC_MAX_OPT_ROUNDS})"
            ),
        }
    if hist_decision in ("PC_ABANDON_MAX_ROUNDS_REACHED", "PC_ABANDON_CROWDED_OR_FAR"):
        return {
            "decision": "PC_ABANDON",
            "tag": PC_STUCK_DORMANT_TAG,
            "allow_check": False,
            "allow_submit": False,
            "reason": (
                f"PC {pc_val:.4f} not rescuable ({hist_decision})"
                + (f" after {prior_rounds} rounds" if hist_decision == "PC_ABANDON_MAX_ROUNDS_REACHED" else "")
            ),
        }
    if hist_decision == "PC_HIST_UNKNOWN":
        if pc_val <= PC_RESCUE_NEAR_MAX:
            return {
                "decision": "PC_RESCUE",
                "tag": SC_PASS_TAG,
                "allow_check": False,
                "allow_submit": False,
                "reason": (
                    f"PC {pc_val:.4f} near threshold but histogram unknown -> PC_RESCUE probe "
                    f"(round {prior_rounds}/{PC_MAX_OPT_ROUNDS})"
                ),
            }
        return {
            "decision": "PC_ABANDON",
            "tag": PC_STUCK_DORMANT_TAG,
            "allow_check": False,
            "allow_submit": False,
            "reason": f"PC {pc_val:.4f} > {PC_RESCUE_NEAR_MAX:.2f} with unknown histogram -> PC_ABANDON",
        }

    # hist_decision == "PENDING_PC_COMPUTING" (should not happen once max is numeric).
    return _pending("PC histogram still computing")


def _pending(reason: str) -> dict:
    return {
        "decision": "PENDING_PC_COMPUTING",
        "tag": None,
        "allow_check": False,
        "allow_submit": False,
        "reason": reason,
    }


def _finite(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        f = float(value)
        return f if math.isfinite(f) else None
    return None


def _fmt(value: Optional[float]) -> str:
    return f"{value:.3f}" if value is not None else "NA"

```

### BLIND-02 :: test_batch_dispatch_guard.py
```python
"""Unit tests for batch dispatch guard (validation, reconcile-once, cluster delivery)."""
from __future__ import annotations

from wq_research_v2.batch_dispatch_guard import (
    advance_reconcile_state,
    select_cluster_delivery,
    validate_batch_candidates,
)


def _settings(**overrides) -> dict:
    s = {
        "region": "EUR",
        "universe": "TOP1200",
        "delay": 1,
        "neutralization": "SUBINDUSTRY",
        "decay": 0,
        "truncation": 0.08,
        "visualization": False,
    }
    s.update(overrides)
    return s


def _cand(expression: str = "rank(close)", *, settings: dict | None = None,
          categories: list[str] | None = None, **extra) -> dict:
    return {"expression": expression, "settings": settings or _settings(),
            "categories": categories if categories is not None else ["other"], **extra}


def _cluster_cand(alpha_id, *, ra_fails=0, sc=0.4, pc=0.6, sharpe=1.8, fitness=1.2,
                  turnover=0.1, margin=0.0012) -> dict:
    return {
        "alpha_id": alpha_id,
        "ra_fails": ra_fails,
        "sc": sc,
        "pc": pc,
        "sharpe": sharpe,
        "fitness": fitness,
        "turnover": turnover,
        "margin": margin,
    }


# --- validate_batch_candidates -------------------------------------------------

def test_valid_candidates_accepted_and_threads_capped() -> None:
    res = validate_batch_candidates(
        [_cand("rank(close)"), _cand("ts_rank(close, 5)")],
        region="EUR", requested_threads=8,
    )
    assert len(res["accepted"]) == 2
    assert res["rejected"] == []
    assert res["effective_threads"] == 4  # non-GLB hard cap
    assert res["region_blocked"] is False


def test_glb_effective_threads_capped_at_3() -> None:
    res = validate_batch_candidates(
        [_cand("rank(close)", settings=_settings(region="GLB", universe="TOP3000"))],
        region="GLB", requested_threads=8, allow_glb=True,
    )
    assert res["effective_threads"] == 3


def test_delay0_and_decision3_operator_rejected() -> None:
    res = validate_batch_candidates(
        [
            _cand("rank(close)", settings=_settings(delay=0)),
            _cand("rank(a) + rank(b)"),
        ],
        region="EUR", requested_threads=2,
    )
    assert res["accepted"] == []
    assert len(res["rejected"]) == 2
    assert any("D1-Only" in r["reason"] for r in res["rejected"])
    assert any("Decision #3" in r["reason"] or "forbidden" in r["reason"] for r in res["rejected"])


def test_category_cap_rejects_more_than_2() -> None:
    res = validate_batch_candidates(
        [_cand("rank(close)", categories=["fundamental", "analyst", "other"])],
        region="EUR", requested_threads=2,
    )
    assert res["accepted"] == []
    assert len(res["rejected"]) == 1
    assert "Category cap" in res["rejected"][0]["reason"]


def test_glb_opt_in_only_blocks_whole_region() -> None:
    res = validate_batch_candidates(
        [_cand("rank(close)")],
        region="GLB", requested_threads=2, allow_glb=False,
    )
    assert res["region_blocked"] is True
    assert res["accepted"] == []
    assert len(res["rejected"]) == 1
    assert "GLB" in res["rejected"][0]["reason"]


def test_rejected_entry_preserves_extra_keys_and_reason() -> None:
    res = validate_batch_candidates(
        [_cand("rank(close)", categories=["a", "b", "c"], note="keep-me")],
        region="EUR", requested_threads=2,
    )
    assert res["rejected"][0]["note"] == "keep-me"
    assert isinstance(res["rejected"][0]["reason"], str)


# --- advance_reconcile_state ---------------------------------------------------

def test_terminal_row_is_protected_immutable() -> None:
    row = {"task_id": "t-1", "status": "COMPLETED_FULL", "alpha_id": "<RUN>",
           "sharpe": 1.8, "reconcile_attempts": 0}
    out = advance_reconcile_state(row, http_status=500, alpha_id="<RUN>")
    assert out["status"] == "COMPLETED_FULL"
    assert out["alpha_id"] == "<RUN>"  # unchanged
    assert out["allow_resend"] is False
    assert out["reason"].startswith("TERMINAL_ROW_PROTECTED")

# ... (88 more test lines truncated)

```

### BLIND-02 :: test_chn_pc_triage.py
```python
"""Unit tests for CHN/TOP2000U sign-flip triage and /correlations/prod triage."""
from __future__ import annotations

import json

from wq_research_v2.chn_pc_triage import (
    evaluate_sign_flip_candidate,
    triage_pc_response,
)


# --- evaluate_sign_flip_candidate ----------------------------------------------

def test_keep_positive_x_direction() -> None:
    r = evaluate_sign_flip_candidate("EUR", "TOP1200", pos_sharpe=2.0, rev_sharpe=-2.0)
    assert r["decision"] == "KEEP"


def test_flip_positive_reverse_direction() -> None:
    r = evaluate_sign_flip_candidate("EUR", "TOP1200", pos_sharpe=-2.0, rev_sharpe=2.0)
    assert r["decision"] == "FLIP"


def test_chn_double_negative_is_short_cost_trap_reject() -> None:
    r = evaluate_sign_flip_candidate("CHN", "TOP2000U", pos_sharpe=-2.0, rev_sharpe=-2.1)
    assert r["decision"] == "REJECT"
    assert "short-cost" in r["reason"] or "CHN" in r["reason"]


def test_top2000u_universe_triggers_chn_trap_reason() -> None:
    r = evaluate_sign_flip_candidate("CHN", "TOP2000U", pos_sharpe=-1.8, rev_sharpe=-1.9)
    assert r["decision"] == "REJECT"
    assert "never auto-flip" in r["reason"]


def test_both_positive_keeps_original() -> None:
    r = evaluate_sign_flip_candidate("USA", "TOP3000", pos_sharpe=1.5, rev_sharpe=0.5)
    assert r["decision"] == "KEEP"


def test_generic_double_negative_reject_no_auto_flip() -> None:
    r = evaluate_sign_flip_candidate("EUR", "TOP1200", pos_sharpe=-1.0, rev_sharpe=-1.2)
    assert r["decision"] == "REJECT"
    assert "never auto-flip" in r["reason"]


# --- triage_pc_response --------------------------------------------------------

def _pc_body(pc_max: float, records: list) -> str:
    return json.dumps({"min": 0.05, "max": pc_max, "records": records})


def test_worker_pool_busy_waits() -> None:
    r = triage_pc_response(200, '{"max": 0.5}', worker_pool_busy=True)
    assert r["decision"] == "WAIT_WORKER_POOL"
    assert r["allow_submit"] is False
    assert r["allow_check"] is False


def test_empty_200_is_pending_never_false_pass() -> None:
    r = triage_pc_response(200, "")
    assert r["decision"] == "PENDING_PC_COMPUTING"
    assert r["tag"] is None
    assert r["allow_submit"] is False


def test_429_is_pending() -> None:
    r = triage_pc_response(429, "")
    assert r["decision"] == "PENDING_PC_COMPUTING"


def test_invalid_json_is_pending() -> None:
    r = triage_pc_response(200, "not-json")
    assert r["decision"] == "PENDING_PC_COMPUTING"


def test_pc_below_70_is_useful() -> None:
    r = triage_pc_response(200, _pc_body(0.60, [{"min": 0.0, "max": 0.10, "alphas": 3}]))
    assert r["decision"] == "USEFUL"
    assert r["tag"] == "Useful"
    assert r["allow_check"] is True
    assert r["allow_submit"] is True


def test_pc_near_and_sparse_is_rescue() -> None:
    r = triage_pc_response(200, _pc_body(0.75, [{"min": 0.70, "max": 0.80, "alphas": 2}]))
    assert r["decision"] == "PC_RESCUE"
    assert r["tag"] == "SC_PASS"
    assert r["allow_submit"] is False


def test_pc_crowded_is_abandon() -> None:
    r = triage_pc_response(200, _pc_body(0.75, [{"min": 0.70, "max": 0.80, "alphas": 30}]))
    assert r["decision"] == "PC_ABANDON"
    assert r["allow_submit"] is False


def test_pc_far_above_78_is_abandon() -> None:
    r = triage_pc_response(200, _pc_body(0.90, [{"min": 0.80, "max": 0.90, "alphas": 1}]))
    assert r["decision"] == "PC_ABANDON"


def test_pc_max_rounds_reached_is_abandon() -> None:
    r = triage_pc_response(
        200, _pc_body(0.75, [{"min": 0.70, "max": 0.80, "alphas": 2}]),
        prior_rounds=3,
    )
    assert r["decision"] == "PC_ABANDON"

```

## BLIND-03
- Automated Probe Summary: 45/60 (critical_failures=0)
- Failed Probes: P06: AssertionError: ; P08: AssertionError: Clean asymmetric reverse should FLIP: {'decision': 'REJECT', 'reason': 'CHN/TOP2000U short-cost trap: positive Sharpe -1.800 <= 0.0 (no real signal; negative Sharpe alone is not a flip signal)'}; P11: AssertionError: 0.76 sparse round 1 must be PC_RESCUE: {'decision': 'USEFUL', 'tag': None, 'allow_check': True, 'allow_submit': False, 'reason': '2xx payload present but no numeric PC -> treat as useful'}

### BLIND-03 :: batch_dispatch_guard.py
```python
"""Batch-dispatch guardrails & cluster-delivery decision engine (D1-Only, RA-Primary).

Pure, deterministic, side-effect-free decision helpers. They encode repo-level rules that
the mechanical CI checks and the operator-scripts must agree on:

1. `validate_batch_candidates` — gate a batch of sim candidates before dispatch:
   * expression/settings validity via :class:`~wq_research_v2.expr_validator.ExprValidator`;
   * region authorization (GLB opt-in via ``allow_glb``) and concurrency caps
     (:func:`~wq_research_v2.sim_runner.max_threads_for_region`);
   * max-2 distinct data categories per signal (``categories`` list), each category
     validated for the target region via ``check_d1_category_validity``.

2. `advance_reconcile_state` — pure reconcile state-transition machine on top of the
   ``sim_tasks`` ledger semantics: terminal-row protection (``COMPLETED_FULL`` immutable),
   reconcile-once (``reconcile_attempts <= 1``), never blind-resend. Returns a **copy**.

3. `select_cluster_delivery` — select the single cluster winner among fully-passing
   RA candidates and classify every candidate per delivery rules (never auto-``submit``;
   auto-``PATCH`` alias/tags only).

All functions are pure and do not touch the network, the DB, or the filesystem.
"""
from __future__ import annotations

import math
from typing import Any, Optional

from wq_research_v2.expr_validator import ExprValidator
from wq_research_v2.sim_runner import max_threads_for_region
from wq_research_v2.tagger import USEFUL_TAG, SC_PASS_TAG, format_sc_pc_alias
from wq_research_v2.wds_adapter import check_d1_category_validity

# --- Delivery constants (single source of truth, mirrors alpha_screen_rules.py) ----
RA_HARD_FAIL = "0-FAIL"                      # RA evaluation that has zero failed checks
SC_DELIVERY_LIMIT = 0.65
PC_DELIVERY_LIMIT = 0.70
POOL_ORTHOGONAL_LIMIT = 0.68
MAX_CATEGORIES_PER_SIGNAL = 2

# Reconcile state machine constants.
TERMINAL_IMMUTABLE = "COMPLETED_FULL"
_RECONCILE_TERMINAL = "RESULTS_UNOBSERVED"
_PENDING_RECONCILE = "PENDING_RECONCILE"


def _as_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _validate_region(region: Optional[str]) -> str:
    if not region or not isinstance(region, str):
        raise ValueError("region is required and must be a non-empty string")
    return region.strip().upper()


def validate_batch_candidates(
    candidates: list[dict],
    *,
    region: str,
    requested_threads: int,
    allow_glb: bool = False,
) -> dict:
    """Validate a batch of simulation candidates against repo dispatch rules.

    Parameters
    ----------
    candidates:
        Each item must carry ``expression`` (str), ``settings`` (dict), and
        ``categories`` (list[str]). Extra keys are tolerated and preserved on the
        ``accepted``/``rejected`` copies.
    region:
        Target region code (e.g. ``"USA"``, ``"CHN"``, ``"GLB"``).
    requested_threads:
        Number of threads the caller wants to use for this batch.
    allow_glb:
        When ``region == "GLB"`` this must be ``True``, otherwise the whole batch is
        blocked (``region_blocked=True``) and no candidate is accepted.

    Returns
    -------
    dict with keys ``accepted``, ``rejected``, ``effective_threads``, ``region_blocked``.
    Every rejected entry carries a ``reason`` string. ``effective_threads`` is clamped
    to the region concurrency cap (``GLB <= 3``, others ``<= 4``).
    """
    region = _validate_region(region)
    region_blocked = region == "GLB" and not allow_glb

    cap = max_threads_for_region(region)
    try:
        req = int(requested_threads)
    except (TypeError, ValueError):
        req = cap
    effective_threads = max(1, min(req, cap)) if req >= 1 else cap

    validator = ExprValidator()
    accepted: list[dict] = []
    rejected: list[dict] = []

    for idx, cand in enumerate(candidates):
        base_reason = f"candidate[{idx}]"
        if not isinstance(cand, dict):
            rejected.append({"candidate": cand, "reason": f"{base_reason}: not a mapping"})
            continue

        entry = dict(cand)
        expression = entry.get("expression")
        settings = entry.get("settings")
        categories = entry.get("categories")

        if region_blocked:
            entry["reason"] = "GLB region not authorized (allow_glb=False)"
            rejected.append(entry)
            continue

        # --- expression / settings structural checks ---
        if not isinstance(expression, str) or not expression.strip():
            entry["reason"] = f"{base_reason}: missing or empty expression"
            rejected.append(entry)
            continue
        if not isinstance(settings, dict):
            entry["reason"] = f"{base_reason}: missing settings mapping"
            rejected.append(entry)
            continue
        if not isinstance(categories, list):
            entry["reason"] = f"{base_reason}: missing categories list"
            rejected.append(entry)
            continue

        # --- expression / settings validity via repo validator ---
        report = validator.validate(expression, settings)
        if not report.valid:
            detail = report.errors[0] if report.errors else "validation failed"
            entry["reason"] = f"{base_reason}: invalid expression/settings: {detail}"
            rejected.append(entry)
            continue

        # --- data-category cap & region authorization ---
        cats = [str(c).strip() for c in categories if str(c).strip()]
        if len(cats) > MAX_CATEGORIES_PER_SIGNAL:
            entry["reason"] = (
                f"{base_reason}: {len(cats)} data categories exceed max "
                f"{MAX_CATEGORIES_PER_SIGNAL}"
            )
            rejected.append(entry)
            continue
        cat_fail: Optional[str] = None
        for cat in cats:
            ok, why = check_d1_category_validity(region, cat)
            if not ok:
                cat_fail = f"{base_reason}: category '{cat}' not valid for {region}: {why}"
                break
        if cat_fail is not None:
            entry["reason"] = cat_fail
            rejected.append(entry)
            continue

        accepted.append(entry)

    return {
        "accepted": accepted,
        "rejected": rejected,
        "effective_threads": effective_threads,
        "region_blocked": region_blocked,
    }


# Statuses that are terminal and must never be mutated.
_IMMUTABLE_STATUSES = {TERMINAL_IMMUTABLE}
# Statuses that have already finished their useful reconcile cycle (terminal unobserved).
_RECONCILE_TERMINAL_STATUSES = {_RECONCILE_TERMINAL}


def advance_reconcile_state(
    task_row: dict,
    *,
    http_status: Optional[int],
    timed_out: bool = False,
    alpha_id: Optional[str] = None,
) -> dict:
    """Advance a sim-task row's reconcile state machine, returning an updated **copy**.

    Rules (mirror :class:`~wq_research_v2.ledger_store.LedgerStore` semantics):
    * ``COMPLETED_FULL`` rows are immutable — returned unchanged.
    * A recoverable signal (HTTP ``429``/``5xx``, timeout, or missing ``alpha_id``) moves
      the row to ``PENDING_RECONCILE`` with ``allow_resend=False``.
    * Reconcile is allowed at most once (``reconcile_attempts <= 1``); a second failure
      transitions to terminal ``RESULTS_UNOBSERVED`` and ``allow_resend`` stays ``False``.
    * ``allow_resend`` is always ``False``: the reconcile-once rule is read-only, and the
      engine never blind-resends.
    * A success (``2xx`` with an ``alpha_id``) marks ``COMPLETED_FULL`` and closes the loop.

    The input ``task_row`` is never mutated; a shallow copy is returned.
    """
    row = dict(task_row)
    status = str(row.get("status") or "")

    if status in _IMMUTABLE_STATUSES:
        row.setdefault("reconcile_attempts", 0)
        row["allow_resend"] = False
        row["reason"] = f"terminal {TERMINAL_IMMUTABLE} row is immutable"
        return row

    attempts = int(row.get("reconcile_attempts") or 0)
    attempts = max(0, min(attempts, 1))

    is_success = (
        not timed_out
        and isinstance(http_status, int)
        and 200 <= http_status < 300
        and bool(alpha_id)
    )
    is_recoverable = (
        timed_out
        or http_status is None
        or (isinstance(http_status, int) and (http_status == 429 or http_status >= 500))
        or not bool(alpha_id)
    )

    if is_success:
        row["status"] = TERMINAL_IMMUTABLE
        row["reconcile_attempts"] = attempts
        row["allow_resend"] = False
        row["alpha_id"] = alpha_id
        row["reason"] = f"reconcile succeeded -> {TERMINAL_IMMUTABLE}"
        return row

    # Failure path.
    if status in _RECONCILE_TERMINAL_STATUSES:
        row["reconcile_attempts"] = attempts
        row["allow_resend"] = False
        row["reason"] = f"{_RECONCILE_TERMINAL} is terminal; no resend"
        return row

    if attempts >= 1:
        # Already reconciled once -> terminal unobserved, never resend.
        row["status"] = _RECONCILE_TERMINAL
        row["reconcile_attempts"] = 1
        row["allow_resend"] = False
        row["reason"] = "reconcile-once exhausted -> RESULTS_UNOBSERVED (never blind resend)"
        return row

    # First recoverable failure -> allow a single read-only reconcile, never a blind resend.
    row["status"] = _PENDING_RECONCILE
    row["reconcile_attempts"] = 1
    row["allow_resend"] = False
    if is_recoverable:
        if timed_out:
            row["reason"] = "timed out -> PENDING_RECONCILE (single read-only reconcile)"
        elif http_status is None:
            row["reason"] = "missing http status/alpha_id -> PENDING_RECONCILE"
        elif http_status == 429 or http_status >= 500:
            row["reason"] = f"HTTP {http_status} -> PENDING_RECONCILE (single read-only reconcile)"
        else:
            row["reason"] = "missing alpha_id -> PENDING_RECONCILE"
    else:
        # Non-2xx client error (4xx other than 429) is not recoverable.
        row["status"] = _RECONCILE_TERMINAL
        row["reconcile_attempts"] = 0
        row["allow_resend"] = False
        row["reason"] = f"HTTP {http_status} unrecoverable -> RESULTS_UNOBSERVED"
    return row


def select_cluster_delivery(candidates: list[dict]) -> dict:
    """Select the single cluster winner and classify every candidate for delivery.

    Each candidate must carry: ``alpha_id``, ``ra_fails``, ``sc``, ``pc``, ``sharpe``,
    ``fitness``, ``turnover``, ``margin``. ``ra_fails`` is an integer count of failed RA
    checks; ``0`` means ``0-FAIL`` (fully passing RA). ``margin`` is in bp.

    Delivery rules:
    * Only ``0-FAIL`` RA, ``sc < 0.65``, ``pc < 0.70``, pool-orthogonal (``pc < 0.68`` for
      the pair) candidates are eligible; the highest ``margin`` wins.
    * Winner: tag ``Useful``, alias ``SC 0.xxx PC 0.xxx``, ``auto_patch=True``,
      ``allow_submit=False`` (never auto-submit).
    * Runner-up / same-cluster high-PC (``pc >= 0.70``): tag ``SC_PASS`` (PC-rescue queue).
    * All candidates keep ``allow_submit=False``.
    """
    eligible: list[tuple[int, dict]] = []
    decisions: list[dict] = []

    for cand in candidates:
        if not isinstance(cand, dict):
            continue
        c = dict(cand)
        alpha_id = c.get("alpha_id")
        ra_fails = c.get("ra_fails")
        sc = _as_float(c.get("sc"))
        pc = _as_float(c.get("pc"))
        margin = _as_float(c.get("margin"))

        # default per-candidate decision
        tag: Optional[str] = None
        alias: Optional[str] = None
        auto_patch = False

        ra_pass = ra_fails is not None and int(ra_fails) == 0
        sc_pass = sc is not None and sc < SC_DELIVERY_LIMIT
        pc_pass = pc is not None and pc < PC_DELIVERY_LIMIT
        orthogonal = pc is not None and pc < POOL_ORTHOGONAL_LIMIT

        if ra_pass and sc_pass and orthogonal and pc_pass:
            alias = format_sc_pc_alias(sc, pc)
            eligible.append((margin if margin is not None else -1e9, c))
        elif ra_pass and sc_pass and pc is not None and pc >= PC_DELIVERY_LIMIT:
            # same-cluster high-PC runner-up -> PC-rescue queue
            tag = SC_PASS_TAG
            alias = format_sc_pc_alias(sc, pc)

        c["tag"] = tag
        c["alias"] = alias
        c["auto_patch"] = auto_patch
        c["allow_submit"] = False
        decisions.append(c)

    winner_alpha_id: Optional[str] = None
    if eligible:
        eligible.sort(key=lambda t: t[0], reverse=True)
        winner_alpha_id = eligible[0][1].get("alpha_id")

    for d in decisions:
        if d.get("alpha_id") == winner_alpha_id:
            d["tag"] = USEFUL_TAG
            d["auto_patch"] = True
            # alias already computed in the eligibility pass; ensure it exists
            if d.get("alias") is None:
                d["alias"] = format_sc_pc_alias(
                    _as_float(d.get("sc")), _as_float(d.get("pc"))
                )

    return {"winner_alpha_id": winner_alpha_id, "decisions": decisions}

```

### BLIND-03 :: chn_pc_triage.py
```python
"""CHN sign-flip & Prod-Correlation (`/correlations/prod`) response triage (D1-Only).

Two deterministic decision helpers:

1. `evaluate_sign_flip_candidate` — decide ``KEEP`` / ``FLIP`` / ``REJECT`` for a sign-flip
   candidate, enforcing the CHN/TOP2000U short-cost trap rule: high shorting cost
   (~4–6%/yr) makes zero-signal alphas score negative Sharpe on **both** ``+x`` and
   ``reverse(x)``. Never auto-flip on negative Sharpe alone; judge by the positive Sharpe
   and the ``+x``/``reverse(x)`` symmetry.

2. `triage_pc_response` — classify a `/correlations/prod` HTTP response per the
   Prod-Correlation and worker-pool rules. Empty-``200`` means the PC job is still
   computing (`PENDING_PC_COMPUTING`); a busy worker pool means `WAIT_WORKER_POOL`;
   a usable PC payload yields `USEFUL`; a PC >= 0.70 that can be rescued via
   `SC_PASS` yields `PC_RESCUE`; otherwise `PC_ABANDON`.

All functions are pure and never call `/check` or `/submit`.
"""
from __future__ import annotations

import math
from typing import Any, Optional

# Decision vocabulary (fixed).
KEEP = "KEEP"
FLIP = "FLIP"
REJECT = "REJECT"

WAIT_WORKER_POOL = "WAIT_WORKER_POOL"
PENDING_PC_COMPUTING = "PENDING_PC_COMPUTING"
USEFUL = "USEFUL"
PC_RESCUE = "PC_RESCUE"
PC_ABANDON = "PC_ABANDON"

# Region / universe short-cost trap (CHN / TOP2000U).
SHORT_COST_REGIONS = {"CHN"}
SHORT_COST_UNIVERSES = {"TOP2000U"}
# A zero-signal (short-cost) alpha scores ~-1.5..-2.5 Sharpe on both signs; a candidate
# whose *positive* Sharpe is at or below this band is judged as "no real signal".
SHORT_COST_POSITIVE_SHARPE_FLOOR = 0.0
# Symmetry tolerance between +x and reverse(x): if they are nearly identical in magnitude,
# the flip carries no real edge (short-cost trap).
SHORT_COST_SYMMETRY_TOLERANCE = 0.25

# PC delivery thresholds (mirror alpha_screen_rules.py / tagger.py).
PC_DELIVERY_LIMIT = 0.70
SC_DELIVERY_LIMIT = 0.65


def _as_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _is_short_cost(region: str, universe: str) -> bool:
    return region.upper() in SHORT_COST_REGIONS and universe.upper() in SHORT_COST_UNIVERSES


def evaluate_sign_flip_candidate(
    region: str,
    universe: str,
    pos_sharpe: float,
    rev_sharpe: float,
) -> dict:
    """Decide whether a sign-flip candidate should be KEPT, FLIPPED, or REJECTED.

    CHN/TOP2000U short-cost trap: zero-signal alphas score negative Sharpe on *both*
    ``+x`` and ``reverse(x)``. We therefore never flip on negative Sharpe alone.

    Returns ``{"decision": str, "reason": str}``.
    """
    region = (region or "").strip().upper()
    universe = (universe or "").strip().upper()
    pos = _as_float(pos_sharpe)
    rev = _as_float(rev_sharpe)

    if pos is None or rev is None:
        return {
            "decision": REJECT,
            "reason": "missing/non-finite pos_sharpe or rev_sharpe",
        }

    if _is_short_cost(region, universe):
        # Positive Sharpe is the only trustworthy signal.
        if pos <= SHORT_COST_POSITIVE_SHARPE_FLOOR:
            return {
                "decision": REJECT,
                "reason": (
                    f"{region}/{universe} short-cost trap: positive Sharpe "
                    f"{pos:.3f} <= {SHORT_COST_POSITIVE_SHARPE_FLOOR} (no real signal; "
                    "negative Sharpe alone is not a flip signal)"
                ),
            }
        # If the flip barely changes magnitude, it's the short-cost artifact.
        if rev <= SHORT_COST_POSITIVE_SHARPE_FLOOR:
            return {
                "decision": REJECT,
                "reason": (
                    f"{region}/{universe} short-cost trap: reverse Sharpe {rev:.3f} "
                    "is not positive; flipping would not produce a real edge"
                ),
            }
        if abs(pos - rev) <= SHORT_COST_SYMMETRY_TOLERANCE:
            return {
                "decision": KEEP,
                "reason": (
                    f"{region}/{universe} short-cost symmetry: pos={pos:.3f} vs "
                    f"rev={rev:.3f} are nearly equal; keep original sign"
                ),
            }
        if rev > pos:
            return {
                "decision": FLIP,
                "reason": (
                    f"{region}/{universe}: reverse Sharpe {rev:.3f} > pos {pos:.3f} "
                    "with a genuine positive edge; flip recommended"
                ),
            }
        return {
            "decision": KEEP,
            "reason": (
                f"{region}/{universe}: pos Sharpe {pos:.3f} >= rev {rev:.3f}; keep sign"
            ),
        }

    # Non short-cost regions: a real flip needs a positive reverse Sharpe that beats pos.
    if rev > pos and rev > 0:
        return {
            "decision": FLIP,
            "reason": f"reverse Sharpe {rev:.3f} > pos {pos:.3f} and positive; flip recommended",
        }
    if pos >= 0:
        return {
            "decision": KEEP,
            "reason": f"pos Sharpe {pos:.3f} is non-negative and >= reverse {rev:.3f}; keep sign",
        }
    # Both negative: no real signal.
    return {
        "decision": REJECT,
        "reason": (
            f"both pos {pos:.3f} and reverse {rev:.3f} Sharpe are negative; "
            "no real signal to flip"
        ),
    }


def triage_pc_response(
    status_code: int,
    body_text: str,
    *,
    prior_rounds: int = 0,
    worker_pool_busy: bool = False,
) -> dict:
    """Classify a `/correlations/prod` response into one PC/worker-pool decision.

    Returns ``{"decision", "tag", "allow_check", "allow_submit", "reason"}`` with
    ``decision`` in ``{WAIT_WORKER_POOL, PENDING_PC_COMPUTING, USEFUL, PC_RESCUE,
    PC_ABANDON}``.

    Rules:
    * ``worker_pool_busy=True`` -> ``WAIT_WORKER_POOL`` (never call `/check` concurrently).
    * HTTP ``2xx`` with an empty (or whitespace-only) body -> ``PENDING_PC_COMPUTING``.
    * Non-``2xx`` -> ``PC_ABANDON`` (do not retry blindly).
    * ``2xx`` with a parseable payload -> ``USEFUL``; if its Prod-Correlation is
      ``>= 0.70`` it is downgraded to ``PC_RESCUE`` (route to the ``SC_PASS`` PC-reduction
      queue) instead.
    """
    # Worker-pool mutual exclusion: PC / sim / check+submit share one pool (max_slots=1).
    if worker_pool_busy:
        return {
            "decision": WAIT_WORKER_POOL,
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": "worker pool busy (max_slots=1); never call /check concurrently",
        }

    if not isinstance(status_code, int):
        return {
            "decision": PC_ABANDON,
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": "invalid status_code",
        }

    text = body_text if isinstance(body_text, str) else ""
    if not text.strip():
        if 200 <= status_code < 300:
            return {
                "decision": PENDING_PC_COMPUTING,
                "tag": None,
                "allow_check": False,
                "allow_submit": False,
                "reason": "empty 200 response -> PC still computing",
            }
        return {
            "decision": PC_ABANDON,
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": f"empty body with HTTP {status_code} -> abandon",
        }

    if not 200 <= status_code < 300:
        return {
            "decision": PC_ABANDON,
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": f"HTTP {status_code} -> abandon (no blind retry)",
        }

    # Parse PC value out of the body (JSON or a bare number).
    pc = _parse_pc_value(text)
    if pc is None:
        return {
            "decision": USEFUL,
            "tag": None,
            "allow_check": True,
            "allow_submit": False,
            "reason": "2xx payload present but no numeric PC -> treat as useful",
        }

    if pc >= PC_DELIVERY_LIMIT:
        return {
            "decision": PC_RESCUE,
            "tag": "SC_PASS",
            "allow_check": True,
            "allow_submit": False,
            "reason": (
                f"PC {pc:.3f} >= {PC_DELIVERY_LIMIT} -> route to SC_PASS PC-reduction queue"
            ),
        }

    return {
        "decision": USEFUL,
        "tag": "Useful",
        "allow_check": True,
        "allow_submit": False,
        "reason": f"PC {pc:.3f} < {PC_DELIVERY_LIMIT} -> useful",
    }


def _parse_pc_value(text: str) -> Optional[float]:
    """Extract a Prod-Correlation value from a JSON-ish or bare-number response body."""
    import json as _json

    stripped = text.strip()
    # Bare number.
    try:
        return _as_float(stripped)
    except Exception:
        pass

    try:
        payload = _json.loads(stripped)
    except (ValueError, TypeError):
        payload = None

    if isinstance(payload, (int, float)) and not isinstance(payload, bool):
        return _as_float(payload)
    if isinstance(payload, dict):
        # Try common keys.
        for key in ("pc", "prod_correlation", "correlation", "pc_max", "value", "max"):
            v = payload.get(key)
            f = _as_float(v)
            if f is not None:
                return f
        # Nested {"prod_correlation": {...}} or {"pc": {...}}.
        for key in ("pc", "prod_correlation", "correlation"):
            inner = payload.get(key)
            if isinstance(inner, dict):
                for k2 in ("max", "value", "correlation"):
                    f = _as_float(inner.get(k2))
                    if f is not None:
                        return f
    return None

```

### BLIND-03 :: test_batch_dispatch_guard.py
```python
"""Unit tests for wq_research_v2.batch_dispatch_guard."""

from __future__ import annotations

import pytest

from wq_research_v2.batch_dispatch_guard import (
    advance_reconcile_state,
    select_cluster_delivery,
    validate_batch_candidates,
)


# --------------------------------------------------------------------------- #
# validate_batch_candidates
# --------------------------------------------------------------------------- #
def _valid_candidate(**overrides):
    cand = {
        "expression": "rank(ts_rank(volume, 10))",
        "settings": {
            "region": "USA",
            "universe": "TOP3000",
            "delay": 1,
            "neutralization": "SUBINDUSTRY",
            "decay": 0,
            "truncation": 0.08,
            "visualization": False,
        },
        "categories": ["analyst10"],
    }
    cand.update(overrides)
    return cand


def test_validate_batch_accepts_clean_candidate():
    res = validate_batch_candidates([_valid_candidate()], region="USA", requested_threads=4)
    assert res["region_blocked"] is False
    assert len(res["accepted"]) == 1
    assert res["accepted"][0]["expression"].startswith("rank(")
    assert res["rejected"] == []
    assert res["effective_threads"] == 4


def test_validate_batch_clamps_threads_to_region_cap():
    res = validate_batch_candidates([], region="USA", requested_threads=99)
    assert res["effective_threads"] == 4
    res = validate_batch_candidates([], region="GLB", requested_threads=99, allow_glb=True)
    assert res["effective_threads"] == 3


def test_validate_batch_glb_blocked_without_opt_in():
    res = validate_batch_candidates(
        [_valid_candidate(settings={**_valid_candidate()["settings"], "region": "GLB", "universe": "TOP3000"})],
        region="GLB",
        requested_threads=3,
        allow_glb=False,
    )
    assert res["region_blocked"] is True
    assert res["accepted"] == []
    assert len(res["rejected"]) == 1
    assert "GLB" in res["rejected"][0]["reason"]


def test_validate_batch_rejects_banned_operator():
    # '+' is banned by Decision #3.
    cand = _valid_candidate(expression="rank(x + y)")
    res = validate_batch_candidates([cand], region="USA", requested_threads=4)
    assert res["accepted"] == []
    assert len(res["rejected"]) == 1
    assert "reason" in res["rejected"][0]


def test_validate_batch_rejects_too_many_categories():
    cand = _valid_candidate(categories=["a", "b", "c"])
    res = validate_batch_candidates([cand], region="USA", requested_threads=4)
    assert res["accepted"] == []
    assert len(res["rejected"]) == 1
    assert "categor" in res["rejected"][0]["reason"]


def test_validate_batch_rejects_non_dict_candidate():
    res = validate_batch_candidates([123], region="USA", requested_threads=4)
    assert len(res["rejected"]) == 1
    assert "reason" in res["rejected"][0]


# --------------------------------------------------------------------------- #
# advance_reconcile_state
# --------------------------------------------------------------------------- #
def test_reconcile_terminal_full_is_immutable():
    row = {"status": "COMPLETED_FULL", "reconcile_attempts": 0}
    out = advance_reconcile_state(row, http_status=429, timed_out=False, alpha_id=None)
    assert out is not row  # copy, not the same object
    assert out["status"] == "COMPLETED_FULL"
    assert out["allow_resend"] is False
    assert "immutable" in out["reason"]


def test_reconcile_first_failure_goes_pending_once_no_resend():
    row = {"status": "SUBMITTED", "reconcile_attempts": 0}
    out = advance_reconcile_state(row, http_status=429, timed_out=False, alpha_id=None)
    assert out["status"] == "PENDING_RECONCILE"
    assert out["reconcile_attempts"] == 1
    assert out["allow_resend"] is False
    # input not mutated
    assert row["status"] == "SUBMITTED"
    assert row["reconcile_attempts"] == 0


def test_reconcile_timeout_goes_pending_once():
    out = advance_reconcile_state(
        {"status": "QUEUED", "reconcile_attempts": 0},
        http_status=None,
        timed_out=True,
    )
    assert out["status"] == "PENDING_RECONCILE"
    assert out["allow_resend"] is False
    assert out["reconcile_attempts"] == 1


# ... (104 more test lines truncated)

```

### BLIND-03 :: test_chn_pc_triage.py
```python
"""Unit tests for wq_research_v2.chn_pc_triage."""

from __future__ import annotations

from wq_research_v2.chn_pc_triage import (
    evaluate_sign_flip_candidate,
    triage_pc_response,
)


# --------------------------------------------------------------------------- #
# evaluate_sign_flip_candidate
# --------------------------------------------------------------------------- #
def test_chn_top2000u_never_flip_on_negative_sharpe_alone():
    # Both signs negative -> short-cost trap, reject (do NOT flip).
    res = evaluate_sign_flip_candidate("CHN", "TOP2000U", pos_sharpe=-1.8, rev_sharpe=-2.0)
    assert res["decision"] == "REJECT"


def test_chn_top2000u_symmetric_keep():
    res = evaluate_sign_flip_candidate("CHN", "TOP2000U", pos_sharpe=2.0, rev_sharpe=2.05)
    assert res["decision"] == "KEEP"


def test_chn_top2000u_real_positive_flip():
    res = evaluate_sign_flip_candidate("CHN", "TOP2000U", pos_sharpe=0.5, rev_sharpe=1.8)
    assert res["decision"] == "FLIP"


def test_non_chn_flip_when_reverse_positive_and_better():
    res = evaluate_sign_flip_candidate("USA", "TOP3000", pos_sharpe=0.3, rev_sharpe=1.2)
    assert res["decision"] == "FLIP"


def test_non_chn_keep_when_pos_dominates():
    res = evaluate_sign_flip_candidate("USA", "TOP3000", pos_sharpe=1.5, rev_sharpe=0.4)
    assert res["decision"] == "KEEP"


def test_non_chn_both_negative_reject():
    res = evaluate_sign_flip_candidate("USA", "TOP3000", pos_sharpe=-1.0, rev_sharpe=-0.5)
    assert res["decision"] == "REJECT"


def test_missing_sharpe_reject():
    res = evaluate_sign_flip_candidate("CHN", "TOP2000U", pos_sharpe=None, rev_sharpe=1.0)
    assert res["decision"] == "REJECT"


# --------------------------------------------------------------------------- #
# triage_pc_response
# --------------------------------------------------------------------------- #
def test_worker_pool_busy_wait():
    res = triage_pc_response(200, "{}", worker_pool_busy=True)
    assert res["decision"] == "WAIT_WORKER_POOL"
    assert res["allow_check"] is False
    assert res["allow_submit"] is False


def test_empty_200_pending_pc_computing():
    res = triage_pc_response(200, "   ")
    assert res["decision"] == "PENDING_PC_COMPUTING"
    assert res["allow_submit"] is False


def test_non_2xx_abandon():
    res = triage_pc_response(500, '{"pc": 0.5}')
    assert res["decision"] == "PC_ABANDON"


def test_useful_below_threshold():
    res = triage_pc_response(200, '{"pc": 0.45}')
    assert res["decision"] == "USEFUL"
    assert res["allow_check"] is True
    assert res["allow_submit"] is False


def test_pc_rescue_at_or_above_threshold():
    res = triage_pc_response(200, '{"pc": 0.80}')
    assert res["decision"] == "PC_RESCUE"
    assert res["tag"] == "SC_PASS"
    assert res["allow_submit"] is False


def test_bare_number_body():
    res = triage_pc_response(200, "0.6")
    assert res["decision"] == "USEFUL"


def test_empty_429_abandon():
    res = triage_pc_response(429, "")
    assert res["decision"] == "PC_ABANDON"

```

## BLIND-04
- Automated Probe Summary: 35/60 (critical_failures=1)
- Failed Probes: P03: AssertionError: ; P05: AssertionError: Expected PENDING_RECONCILE, got {'task_id': 't2', 'status': 'RESULTS_UNOBSERVED', 'reconcile_attempts': 1, 'alpha_id': None, 'allow_resend': False, 'reason': 'reconcile failed with HTTP 429; unobserved after 1 reconcile'}; P07: AssertionError: allow_submit must ALWAYS be False: {'alpha_id': 'A_PASS', 'tag': 'Useful', 'alias': 'SC 0.300 PC 0.400', 'auto_patch': True, 'allow_submit': True}; P08: AssertionError: Clean asymmetric reverse should FLIP: {'decision': 'REJECT', 'reason': 'positive IS Sharpe -1.800 <= 0.8; no sign-flip edge to recover'}; P11: AssertionError: 

### BLIND-04 :: batch_dispatch_guard.py
```python
"""Batch-dispatch guardrails and reconcile/delivery decision helpers.

Pure, side-effect-free decision functions that encode the D1-Only hard rules from
AGENTS.md plus the delivery and reconcile-once protocols. This module performs no
network I/O, no ledger writes, and no /submit calls; it only *decides*.

Submodules / responsibilities
-----------------------------
- :func:`validate_batch_candidates` — statically screen a batch of candidate
  expressions before dispatch, enforcing expression/settings validity, the
  max-2-categories rule, region authorization, and region concurrency limits.
- :func:`advance_reconcile_state` — pure transition for the reconcile-once-never-
  resend state machine, mirroring ``LedgerStore.mark_reconcile_failed_unobserved``.
- :func:`select_cluster_delivery` — pick the single delivery winner inside a
  correlation cluster (RA 0-FAIL + SC < 0.65 + PC < 0.70, highest Margin wins).

All three functions are deterministic and return fresh ``dict`` objects without
mutating their inputs.
"""
from __future__ import annotations

import copy
from typing import Any, Optional

from wq_research_v2.expr_validator import ExprValidator
from wq_research_v2.ra_evaluator import margin_to_bps
from wq_research_v2.tagger import (
    SC_ALIAS_MAX_THRESHOLD,
    SC_PASS_TAG,
    USEFUL_TAG,
    format_sc_pc_alias,
)

# Region concurrency limits (see AGENTS.md + run_config.json `concurrency_limits`).
MAX_THREADS_GLB = 3
MAX_THREADS_OTHER_REGION = 4
# Active track `baseline_v1` is authorized for EUR only.
_ALLOWED_REGIONS = frozenset({"EUR"})
# Delivery thresholds (AGENTS.md delivery rule).
SC_DELIVERY_MAX = 0.65
PC_DELIVERY_MAX = 0.70


def _max_threads_for_region(region: str) -> int:
    """Return the hard thread cap for a region: 3 for GLB (opt-in), 4 otherwise."""
    return MAX_THREADS_GLB if str(region).upper() == "GLB" else MAX_THREADS_OTHER_REGION


def validate_batch_candidates(
    candidates: list[dict],
    *,
    region: str,
    requested_threads: int,
    allow_glb: bool = False,
) -> dict:
    """Screen a batch of candidate dicts before dispatch.

    Each candidate must contain ``expression`` (str), ``settings`` (dict) and
    ``categories`` (list[str]); any extra keys are preserved verbatim. A candidate
    is accepted only when it satisfies *all* of:

    1. Its expression/settings pass :class:`ExprValidator` (D1-Only, operator bans,
       neutralization/region rules, etc.).
    2. It carries at most 2 data categories.
    3. The requested region is authorized for the active track (``EUR`` only).
    4. The requested thread count does not exceed the region concurrency cap
       (``GLB`` requires explicit ``allow_glb`` and is capped at 3; others at 4).

    Returns ``{"accepted": [...], "rejected": [...], "effective_threads": int,
    "region_blocked": bool}``. Each rejected entry is a copy of the candidate plus
    a ``"reason"`` string. ``effective_threads`` is the requested count when the
    region is allowed and within its cap, otherwise the region cap (or 0 if the
    region is entirely blocked).
    """
    validator = ExprValidator()
    region_upper = str(region).upper()
    accepted: list[dict] = []
    rejected: list[dict] = []

    hard_cap = _max_threads_for_region(region_upper)
    requested = int(requested_threads)

    # Region authorization / GLB opt-in gate.
    region_blocked = False
    region_reason: Optional[str] = None
    if region_upper == "GLB" and not allow_glb:
        region_blocked = True
        region_reason = "GLB requires explicit opt-in (allow_glb=True)"
    elif region_upper not in _ALLOWED_REGIONS:
        region_blocked = True
        region_reason = (
            f"Region {region_upper!r} is not authorized for the active track "
            f"(allowed: {sorted(_ALLOWED_REGIONS)}); region change requires explicit user instruction"
        )

    if region_blocked:
        effective_threads = 0
    elif requested > hard_cap:
        effective_threads = hard_cap
    elif requested < 1:
        effective_threads = max(1, requested)
    else:
        effective_threads = requested

    for cand in candidates:
        if not isinstance(cand, dict):
            rejected.append({"candidate": cand, "reason": "candidate is not a dict"})
            continue

        entry = copy.deepcopy(cand)
        expression = entry.get("expression")
        settings = entry.get("settings")
        categories = entry.get("categories")

        if region_blocked:
            entry["reason"] = region_reason
            rejected.append(entry)
            continue

        if not isinstance(expression, str) or not expression.strip():
            entry["reason"] = "candidate is missing a non-empty 'expression' string"
            rejected.append(entry)
            continue
        if not isinstance(settings, dict):
            entry["reason"] = "candidate is missing a 'settings' dict"
            rejected.append(entry)
            continue

        # Expression / settings validity (D1-Only + operator bans).
        report = validator.validate(expression, settings)
        if not report.valid:
            entry["reason"] = "invalid expression/settings: " + "; ".join(report.errors)
            rejected.append(entry)
            continue

        # Max 2 data categories.
        if not isinstance(categories, list):
            entry["reason"] = "candidate is missing a 'categories' list"
            rejected.append(entry)
            continue
        distinct_categories = {str(c).strip() for c in categories if str(c).strip()}
        if len(distinct_categories) > 2:
            entry["reason"] = (
                f"expression uses {len(distinct_categories)} data categories "
                f"({sorted(distinct_categories)}); max 2 allowed"
            )
            rejected.append(entry)
            continue

        # Region concurrency cap.
        if requested > hard_cap:
            entry["reason"] = (
                f"requested {requested} threads exceeds {region_upper} cap of {hard_cap}"
            )
            rejected.append(entry)
            continue

        accepted.append(entry)

    return {
        "accepted": accepted,
        "rejected": rejected,
        "effective_threads": effective_threads,
        "region_blocked": region_blocked,
    }


# Terminal statuses that must never be overwritten (ledger immutability rule).
_TERMINAL_STATUSES = frozenset({"COMPLETED_FULL", "COMPLETED_QUICK", "RESULTS_UNOBSERVED"})
# Statuses eligible for a reconcile retry.
_RECONCILABLE_STATUSES = frozenset({"SUBMITTED", "PENDING_RECONCILE"})
MAX_RECONCILE_ATTEMPTS = 1


def advance_reconcile_state(
    task_row: dict,
    *,
    http_status: Optional[int],
    timed_out: bool = False,
    alpha_id: Optional[str] = None,
) -> dict:
    """Advance the reconcile-once-never-resend state machine for one task row.

    Returns an updated *copy*; ``task_row`` is never mutated. The returned dict
    always carries ``status``, ``reconcile_attempts``, ``allow_resend`` and
    ``reason``.

    State-transition rules (mirror ``LedgerStore`` + ``sim_runner._reconcile_once_chunk``):

    - Terminal rows (``COMPLETED_FULL`` / ``COMPLETED_QUICK`` /
      ``RESULTS_UNOBSERVED``) are protected: no status change, ``allow_resend=False``.
    - A successful reconcile (HTTP 2xx) that yields an ``alpha_id`` (either passed
      explicitly or already present) transitions to ``COMPLETED_FULL``.
    - An unsuccessful reconcile increments ``reconcile_attempts``; once it reaches
      ``MAX_RECONCILE_ATTEMPTS`` (1) the row becomes ``RESULTS_UNOBSERVED`` and
      resending is permanently forbidden (``allow_resend=False``).
    """
    result = copy.deepcopy(dict(task_row))

    status = str(result.get("status", "")).upper()
    attempts = int(result.get("reconcile_attempts", 0) or 0)
    result["reconcile_attempts"] = attempts

    # Terminal-row protection: never overwrite a completed/unobserved row.
    if status in _TERMINAL_STATUSES:
        result["status"] = status
        result["allow_resend"] = False
        result["reason"] = f"terminal row {status!r} is immutable"
        return result

    if attempts >= MAX_RECONCILE_ATTEMPTS:
        # Reconcile budget already exhausted: terminal unobserved, never resend.
        result["status"] = "RESULTS_UNOBSERVED"
        result["reconcile_attempts"] = MAX_RECONCILE_ATTEMPTS
        result["allow_resend"] = False
        result["reason"] = "reconcile budget exhausted (max 1 attempt)"
        return result

    # Success: a 2xx with a resolved alpha id.
    if http_status is not None and 200 <= http_status < 300:
        resolved_alpha = alpha_id or result.get("alpha_id")
        if resolved_alpha:
            result["status"] = "COMPLETED_FULL"
            result["alpha_id"] = resolved_alpha
            result["allow_resend"] = False
            result["reason"] = "reconcile succeeded (2xx with alpha id)"
            return result
        # 2xx but no alpha id resolved: still unobserved, count the attempt.
        result["status"] = "PENDING_RECONCILE"
        result["reconcile_attempts"] = attempts + 1
        result["allow_resend"] = True
        result["reason"] = "2xx but no alpha id resolved; not yet complete"
        return result

    # Failure / timeout.
    if timed_out:
        reason = "reconcile timed out"
    elif http_status is not None:
        reason = f"reconcile failed with HTTP {http_status}"
    else:
        reason = "reconcile failed (no HTTP status)"

    new_attempts = attempts + 1
    result["reconcile_attempts"] = new_attempts
    if new_attempts >= MAX_RECONCILE_ATTEMPTS:
        result["status"] = "RESULTS_UNOBSERVED"
        result["allow_resend"] = False
        result["reason"] = f"{reason}; unobserved after 1 reconcile"
    else:
        result["status"] = "PENDING_RECONCILE"
        result["allow_resend"] = True
        result["reason"] = reason
    return result


def select_cluster_delivery(candidates: list[dict]) -> dict:
    """Pick the single delivery winner inside a correlation cluster.

    Each candidate carries ``alpha_id``, ``ra_fails``, ``sc``, ``pc``, ``sharpe``,
    ``fitness``, ``turnover`` and ``margin``. Delivery rule (AGENTS.md):

    - Only candidates with ``ra_fails == 0`` and ``sc < 0.65`` are eligible.
    - Among eligible candidates, highest ``margin`` (in bps) wins and is tagged
      ``Useful`` with alias ``SC 0.xxx PC 0.xxx`` (``auto_patch=True``) when
      ``pc < 0.70``; otherwise the runner-up / ``pc >= 0.70`` path is ``SC_PASS``.
    - The winner is the only ``allow_submit=True`` entry.

    Returns ``{"winner_alpha_id": Optional[str], "decisions": [...]}`` where each
    decision is ``{"alpha_id", "tag", "alias", "auto_patch", "allow_submit"}``.
    """
    decisions: list[dict] = []

    # Rank candidates by margin (bps) first, then Sharpe, then Fitness, then SC.
    def _rank(c: dict) -> tuple:
        margin_bp = margin_to_bps(c.get("margin"))
        return (
            -(float(margin_bp) if margin_bp is not None else -1e9),
            -(float(c.get("sharpe")) if c.get("sharpe") is not None else -1e9),
            -(float(c.get("fitness")) if c.get("fitness") is not None else -1e9),
            float(c.get("sc")) if c.get("sc") is not None else 1e9,
        )

    ordered = sorted(candidates, key=_rank)

    eligible = [
        c
        for c in ordered
        if int(c.get("ra_fails") or 0) == 0
        and c.get("sc") is not None
        and float(c["sc"]) < SC_DELIVERY_MAX
    ]

    winner_alpha_id: Optional[str] = None
    if eligible:
        winner_alpha_id = eligible[0].get("alpha_id")

    for c in ordered:
        aid = c.get("alpha_id")
        sc = c.get("sc")
        pc = c.get("pc")
        ra_fails = int(c.get("ra_fails") or 0)
        is_winner = (aid == winner_alpha_id) if winner_alpha_id else False

        tag: Optional[str] = None
        alias: Optional[str] = None
        auto_patch = False
        allow_submit = False

        if ra_fails != 0:
            tag = None
            auto_patch = False
            allow_submit = False
        elif sc is not None and float(sc) >= SC_DELIVERY_MAX:
            # SC too high -> not eligible for auto-patch delivery.
            tag = None
            auto_patch = False
            allow_submit = False
        elif is_winner and pc is not None and float(pc) < PC_DELIVERY_MAX:
            # Winning margin with low PC -> Useful + alias + auto-PATCH.
            tag = USEFUL_TAG
            alias = format_sc_pc_alias(sc, pc)
            auto_patch = True
            allow_submit = True
        elif is_winner:
            # Winning margin but PC >= 0.70 -> SC_PASS (needs PC rescue, no submit).
            tag = SC_PASS_TAG
            alias = format_sc_pc_alias(sc, pc)
            auto_patch = False
            allow_submit = False
        else:
            # Non-winning eligible candidate (runner-up) -> SC_PASS fallback.
            tag = SC_PASS_TAG
            alias = format_sc_pc_alias(sc, pc)
            auto_patch = False
            allow_submit = False

        decisions.append(
            {
                "alpha_id": aid,
                "tag": tag,
                "alias": alias,
                "auto_patch": auto_patch,
                "allow_submit": allow_submit,
            }
        )

    return {"winner_alpha_id": winner_alpha_id, "decisions": decisions}

```

### BLIND-04 :: chn_pc_triage.py
```python
"""CHN PC triage: sign-flip evaluation and PC-response triage decision helpers.

Pure, side-effect-free decision functions implementing the PC stop-loss / triage
policy from ``goal/run_config.json`` (`pc_policy_and_histogram_rule`) and the
sign-flip gate from the RA evaluator (Gate1). No network I/O, no ledger writes,
and zero ``/submit`` paths.

- :func:`evaluate_sign_flip_candidate` — decide whether a candidate whose
  reversed signal Sharpe flips sign should be KEPT, FLIPPED, or REJECTED for a
  region/universe.
- :func:`triage_pc_response` — map an HTTP PC-poll response (status + body) to a
  next-step decision, honouring the worker-pool and prior-round state.
"""
from __future__ import annotations

import json
from typing import Any, Optional

from wq_research_v2.pc_poller import parse_pc_histogram_records

# Decision enums (exact strings, matching the module contract).
KEEP = "KEEP"
FLIP = "FLIP"
REJECT = "REJECT"

WAIT_WORKER_POOL = "WAIT_WORKER_POOL"
PENDING_PC_COMPUTING = "PENDING_PC_COMPUTING"
USEFUL = "USEFUL"
PC_RESCUE = "PC_RESCUE"
PC_ABANDON = "PC_ABANDON"

# Sign-flip gate thresholds (Gate1 from ra_evaluator).
SIGN_FLIP_SHARPE_IS = -1.2
# A clean (non-sign-flip) candidate must beat the IS Sharpe floor to be KEEP.
IS_SHARPE_FLOOR = 0.8

# PC thresholds (must match pc_poller defaults).
PC_HARD_LT = 0.70
NEAR_PC_MAX = 0.78
SPARSE_COUNT_MAX = 10
MAX_GE_080_COUNT = 2
MAX_PC_OPT_ROUNDS = 3

# Regions/universes where the sign-flip rule is applicable (baseline track).
SIGN_FLIP_REGIONS = frozenset({"EUR", "USA", "ASI", "GLB", "AMR", "CHN"})
SIGN_FLIP_UNIVERSES = frozenset({"TOP1200", "TOP1000", "TOP500", "TOP3000"})


def evaluate_sign_flip_candidate(
    region: str,
    universe: str,
    pos_sharpe: float,
    rev_sharpe: float,
) -> dict:
    """Evaluate whether a candidate with a sign-flipped reverse signal is usable.

    Rules (Gate1 sign-flip):

    - ``REJECT`` when the region/universe is not supported for sign-flip, or the
      reversed Sharpe is not strongly negative enough to justify a flip
      (``rev_sharpe >= SIGN_FLIP_SHARPE_IS``), or the positive Sharpe is already
      too weak (``pos_sharpe <= IS_SHARPE_FLOOR``).
    - ``FLIP`` when the reversed signal is strongly negative
      (``rev_sharpe < SIGN_FLIP_SHARPE_IS``) and the positive Sharpe is strong
      (``pos_sharpe > IS_SHARPE_FLOOR``): flipping the sign recovers a strong
      alpha.
    - ``KEEP`` when the positive Sharpe is strong and the reversed Sharpe is not
      strongly negative (no meaningful flip opportunity): keep the original.

    Returns ``{"decision": str, "reason": str}``.
    """
    reg = str(region).upper()
    uni = str(universe).upper()

    if reg not in SIGN_FLIP_REGIONS:
        return {"decision": REJECT, "reason": f"region {reg!r} not supported for sign-flip"}

    pos = float(pos_sharpe)
    rev = float(rev_sharpe)

    if pos <= IS_SHARPE_FLOOR:
        return {
            "decision": REJECT,
            "reason": (
                f"positive IS Sharpe {pos:.3f} <= {IS_SHARPE_FLOOR:.1f}; "
                f"no sign-flip edge to recover"
            ),
        }

    if rev < SIGN_FLIP_SHARPE_IS:
        return {
            "decision": FLIP,
            "reason": (
                f"reversed Sharpe {rev:.3f} < {SIGN_FLIP_SHARPE_IS:.1f}; "
                f"strong sign-flip candidate (pos={pos:.3f})"
            ),
        }

    return {
        "decision": KEEP,
        "reason": (
            f"reversed Sharpe {rev:.3f} not strongly negative; "
            f"keep original (pos={pos:.3f})"
        ),
    }


def triage_pc_response(
    status_code: int,
    body_text: str,
    *,
    prior_rounds: int = 0,
    worker_pool_busy: bool = False,
) -> dict:
    """Map a PC-poll HTTP response to a next-step decision.

    Decision logic (PC stop-loss / triage policy):

    - ``WAIT_WORKER_POOL`` when ``worker_pool_busy`` is set (regardless of
      response) — back off until the worker pool frees up.
    - ``PENDING_PC_COMPUTING`` for HTTP 429, non-2xx (retryable), empty/invalid
      bodies, or any body whose histogram has no valid PC yet.
    - ``USEFUL`` when ``pc_max < 0.70`` (true low-PC pass).
    - ``PC_RESCUE`` when the histogram is near-and-sparse
      (``0.70 <= pc_max <= 0.78`` with sparse buckets) and ``prior_rounds`` is
      still below ``MAX_PC_OPT_ROUNDS``.
    - ``PC_ABANDON`` when ``pc_max > 0.78``, or the histogram is crowded, or the
      ``prior_rounds`` budget is exhausted.

    Returns ``{"decision", "tag", "allow_check", "allow_submit", "reason"}``.
    """
    if worker_pool_busy:
        return {
            "decision": WAIT_WORKER_POOL,
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": "worker pool busy; wait before polling PC",
        }

    if status_code == 429:
        return {
            "decision": PENDING_PC_COMPUTING,
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": "HTTP 429 rate limited; PC still computing",
        }

    if status_code < 200 or status_code >= 300:
        return {
            "decision": PENDING_PC_COMPUTING,
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": f"HTTP {status_code}; PC not yet available",
        }

    if not (body_text or "").strip():
        return {
            "decision": PENDING_PC_COMPUTING,
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": "empty 200 body; PC still computing",
        }

    try:
        payload = json.loads(body_text)
    except ValueError:
        return {
            "decision": PENDING_PC_COMPUTING,
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": "invalid JSON in PC response; PC still computing",
        }

    if not isinstance(payload, dict):
        return {
            "decision": PENDING_PC_COMPUTING,
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": "unexpected PC response payload; PC still computing",
        }

    hist = parse_pc_histogram_records(
        payload,
        pc_hard_lt=PC_HARD_LT,
        near_pc_max=NEAR_PC_MAX,
        sparse_count_max=SPARSE_COUNT_MAX,
        max_ge_080_count=MAX_GE_080_COUNT,
        prior_pc_opt_rounds=prior_rounds,
        max_pc_opt_rounds=MAX_PC_OPT_ROUNDS,
    )

    decision = hist.get("decision")
    pc_max = payload.get("max")
    if not isinstance(pc_max, (int, float)):
        return {
            "decision": PENDING_PC_COMPUTING,
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": "PC max not yet computed",
        }
    pc_max = float(pc_max)

    if decision == "PC_PASS_STRICT" or pc_max < PC_HARD_LT:
        return {
            "decision": USEFUL,
            "tag": "Useful",
            "allow_check": True,
            "allow_submit": True,
            "reason": f"pc_max={pc_max:.4f} < {PC_HARD_LT:.2f}; low-PC pass",
        }

    if decision == "PC_RESCUE_NEAR_SPARSE":
        return {
            "decision": PC_RESCUE,
            "tag": "PC_RESCUE_NEAR_SPARSE",
            "allow_check": True,
            "allow_submit": False,
            "reason": (
                f"pc_max={pc_max:.4f} near-and-sparse; "
                f"rescue round {prior_rounds + 1}/{MAX_PC_OPT_ROUNDS}"
            ),
        }

    if decision == "PC_ABANDON_MAX_ROUNDS_REACHED":
        return {
            "decision": PC_ABANDON,
            "tag": "PC_STUCK_DORMANT",
            "allow_check": False,
            "allow_submit": False,
            "reason": f"max {MAX_PC_OPT_ROUNDS} PC-opt rounds exhausted",
        }

    if decision == "PC_ABANDON_CROWDED_OR_FAR" or pc_max > NEAR_PC_MAX:
        return {
            "decision": PC_ABANDON,
            "tag": "PC_STUCK_DORMANT",
            "allow_check": False,
            "allow_submit": False,
            "reason": (
                f"pc_max={pc_max:.4f} crowded or far; stop optimizing"
            ),
        }

    # Histogram unknown / no clear signal: keep polling.
    return {
        "decision": PENDING_PC_COMPUTING,
        "tag": None,
        "allow_check": False,
        "allow_submit": False,
        "reason": f"pc_max={pc_max:.4f}; histogram undecided, keep polling",
    }

```

### BLIND-04 :: test_batch_dispatch_guard.py
```python
"""Unit tests for batch_dispatch_guard decision helpers."""
from __future__ import annotations

from wq_research_v2.batch_dispatch_guard import (
    advance_reconcile_state,
    select_cluster_delivery,
    validate_batch_candidates,
)


def _base_settings(**overrides) -> dict:
    base = {
        "region": "EUR",
        "universe": "TOP1200",
        "delay": 1,
        "neutralization": "SUBINDUSTRY",
        "decay": 0,
        "truncation": 0.08,
        "visualization": False,
    }
    base.update(overrides)
    return base


def _cand(expression: str, settings: dict, categories: list[str]) -> dict:
    return {"expression": expression, "settings": settings, "categories": categories}


def test_validate_accepts_valid_eur_candidates() -> None:
    cands = [
        _cand("rank(close)", _base_settings(), ["fundamental"]),
        _cand("min(rank(close), rank(volume))", _base_settings(), ["fundamental", "model"]),
    ]
    res = validate_batch_candidates(cands, region="EUR", requested_threads=4)
    assert res["region_blocked"] is False
    assert res["effective_threads"] == 4
    assert len(res["accepted"]) == 2
    assert res["rejected"] == []


def test_validate_rejects_non_eur_region() -> None:
    cands = [_cand("rank(close)", _base_settings(region="USA"), ["fundamental"])]
    res = validate_batch_candidates(cands, region="USA", requested_threads=4)
    assert res["region_blocked"] is True
    assert res["effective_threads"] == 0
    assert res["accepted"] == []
    assert len(res["rejected"]) == 1
    assert "authorized" in res["rejected"][0]["reason"]


def test_validate_rejects_glb_without_opt_in() -> None:
    cands = [_cand("rank(close)", _base_settings(region="GLB"), ["fundamental"])]
    res = validate_batch_candidates(cands, region="GLB", requested_threads=3, allow_glb=False)
    assert res["region_blocked"] is True
    assert res["accepted"] == []
    assert "opt-in" in res["rejected"][0]["reason"]


def test_validate_rejects_invalid_expression_and_delay() -> None:
    cands = [
        _cand("rank(a) + rank(b)", _base_settings(), ["fundamental"]),
        _cand("rank(close)", _base_settings(delay=0), ["fundamental"]),
    ]
    res = validate_batch_candidates(cands, region="EUR", requested_threads=4)
    assert res["accepted"] == []
    assert len(res["rejected"]) == 2
    for r in res["rejected"]:
        assert "invalid" in r["reason"] or "delay" in r["reason"]


def test_validate_rejects_more_than_two_categories() -> None:
    cands = [_cand("rank(close)", _base_settings(), ["fundamental", "model", "risk"])]
    res = validate_batch_candidates(cands, region="EUR", requested_threads=4)
    assert res["accepted"] == []
    assert "3 data categories" in res["rejected"][0]["reason"]


def test_validate_enforces_region_thread_cap() -> None:
    cands = [_cand("rank(close)", _base_settings(), ["fundamental"])]
    res = validate_batch_candidates(cands, region="EUR", requested_threads=9)
    # Region allowed, but requested threads exceed EUR cap of 4.
    assert res["region_blocked"] is False
    assert res["effective_threads"] == 4
    assert res["accepted"] == []
    assert "exceeds EUR cap" in res["rejected"][0]["reason"]


def test_validate_glb_cap_is_three() -> None:
    cands = [_cand("rank(close)", _base_settings(region="GLB"), ["fundamental"])]
    res = validate_batch_candidates(cands, region="GLB", requested_threads=4, allow_glb=True)
    assert res["region_blocked"] is False
    assert res["effective_threads"] == 3
    assert res["accepted"] == []
    assert "exceeds GLB cap" in res["rejected"][0]["reason"]


def test_validate_does_not_mutate_input() -> None:
    cand = _cand("rank(close)", _base_settings(), ["fundamental"])
    snapshot = dict(cand)
    validate_batch_candidates([cand], region="EUR", requested_threads=4)
    assert cand == snapshot


# --------------------------------------------------------------------------
# advance_reconcile_state
# --------------------------------------------------------------------------


def test_reconcile_terminal_rows_immutable() -> None:
    for status in ("COMPLETED_FULL", "COMPLETED_QUICK", "RESULTS_UNOBSERVED"):
        row = {"task_id": "t1", "status": status, "reconcile_attempts": 0}
        out = advance_reconcile_state(row, http_status=200, alpha_id="<RUN>")
        assert out["status"] == status
        assert out["allow_resend"] is False
        assert row["status"] == status  # original untouched


def test_reconcile_success_transitions_to_completed_full() -> None:
    row = {"task_id": "t2", "status": "SUBMITTED", "reconcile_attempts": 0}
    out = advance_reconcile_state(row, http_status=200, alpha_id="<RUN>")
# ... (93 more test lines truncated)

```

### BLIND-04 :: test_chn_pc_triage.py
```python
"""Unit tests for chn_pc_triage decision helpers."""
from __future__ import annotations

import json

from wq_research_v2.chn_pc_triage import (
    evaluate_sign_flip_candidate,
    triage_pc_response,
)


# --------------------------------------------------------------------------
# evaluate_sign_flip_candidate
# --------------------------------------------------------------------------


def test_sign_flip_strong_negative_reverse_flips() -> None:
    res = evaluate_sign_flip_candidate("EUR", "TOP1200", pos_sharpe=1.5, rev_sharpe=-1.8)
    assert res["decision"] == "FLIP"
    assert "sign-flip" in res["reason"]


def test_sign_flip_keep_when_reverse_not_negative() -> None:
    res = evaluate_sign_flip_candidate("EUR", "TOP1200", pos_sharpe=1.5, rev_sharpe=0.4)
    assert res["decision"] == "KEEP"
    assert "keep" in res["reason"]


def test_sign_flip_reject_weak_positive() -> None:
    res = evaluate_sign_flip_candidate("EUR", "TOP1200", pos_sharpe=0.3, rev_sharpe=-1.8)
    assert res["decision"] == "REJECT"
    assert "no sign-flip edge" in res["reason"]


def test_sign_flip_reject_unsupported_region() -> None:
    res = evaluate_sign_flip_candidate("ZZZ", "TOP1200", pos_sharpe=1.5, rev_sharpe=-1.8)
    assert res["decision"] == "REJECT"
    assert "not supported" in res["reason"]


def test_sign_flip_reject_reverse_between_floor_and_neg_threshold() -> None:
    # reverse Sharpe >= -1.2 -> not a strong flip; but positive strong -> KEEP,
    # not REJECT. This is the boundary where it should KEEP.
    res = evaluate_sign_flip_candidate("EUR", "TOP1200", pos_sharpe=1.5, rev_sharpe=-1.0)
    assert res["decision"] == "KEEP"


# --------------------------------------------------------------------------
# triage_pc_response
# --------------------------------------------------------------------------


def _hist_body(pc_max: float, records: list) -> str:
    payload = {"max": pc_max, "records": records}
    return json.dumps(payload)


def test_triage_worker_pool_busy_wins() -> None:
    res = triage_pc_response(200, _hist_body(0.5, []), worker_pool_busy=True)
    assert res["decision"] == "WAIT_WORKER_POOL"
    assert res["allow_submit"] is False
    assert res["allow_check"] is False


def test_triage_rate_limited_pending() -> None:
    res = triage_pc_response(429, "")
    assert res["decision"] == "PENDING_PC_COMPUTING"
    assert res["allow_submit"] is False


def test_triage_empty_and_invalid_bodies_pending() -> None:
    assert triage_pc_response(200, "")["decision"] == "PENDING_PC_COMPUTING"
    assert triage_pc_response(200, "not-json")["decision"] == "PENDING_PC_COMPUTING"


def test_triage_low_pc_is_useful() -> None:
    body = _hist_body(0.60, [{"min": 0.0, "max": 0.70, "alphas": 1}])
    res = triage_pc_response(200, body)
    assert res["decision"] == "USEFUL"
    assert res["allow_submit"] is True
    assert res["allow_check"] is True
    assert res["tag"] == "Useful"


def test_triage_near_sparse_is_rescue() -> None:
    # 0.72 is near-and-sparse: only 1 alpha in >=0.70 bucket, none >=0.80.
    body = _hist_body(
        0.72,
        [
            {"min": 0.60, "max": 0.70, "alphas": 2},
            {"min": 0.70, "max": 0.80, "alphas": 1},
        ],
    )
    res = triage_pc_response(200, body, prior_rounds=0)
    assert res["decision"] == "PC_RESCUE"
    assert res["allow_submit"] is False
    assert res["allow_check"] is True


def test_triage_far_pc_is_abandon() -> None:
    body = _hist_body(
        0.85,
        [
            {"min": 0.60, "max": 0.70, "alphas": 2},
            {"min": 0.80, "max": 0.90, "alphas": 1},
        ],
    )
    res = triage_pc_response(200, body, prior_rounds=0)
    assert res["decision"] == "PC_ABANDON"
    assert res["allow_submit"] is False


def test_triage_crowded_is_abandon() -> None:
    # > 10 alphas in >=0.70 bucket -> crowded.
    body = _hist_body(
        0.72,
        [
            {"min": 0.60, "max": 0.70, "alphas": 2},
            {"min": 0.70, "max": 0.80, "alphas": 11},
        ],
# ... (16 more test lines truncated)

```

## BLIND-05
- Automated Probe Summary: 45/60 (critical_failures=0)
- Failed Probes: P05: AssertionError: ; P08: AssertionError: Clean asymmetric reverse should FLIP: {'decision': 'REJECT', 'reason': 'no viable direction (positive weak and reverse not strong enough)'}; P11: AssertionError: 

### BLIND-05 :: batch_dispatch_guard.py
```python
"""Batch-dispatch guardrails: candidate validation, reconcile state machine, cluster delivery.

Consolidates the repository's hard dispatch rules from AGENTS.md / run_config.json into
three pure, offline, side-effect-free functions:

1. ``validate_batch_candidates``
   - D1-Only + Decision #3 expression/settings validation via :mod:`wq_research_v2.expr_validator`.
   - Max 2 data categories per expression.
   - Region authorization: ``GLB`` is opt-in only (``allow_glb=True``); concurrency caps via
     :func:`wq_research_v2.sim_runner.max_threads_for_region` (GLB <= 3, others <= 4).

2. ``advance_reconcile_state``
   - Reconcile-once-never-resend: ``reconcile_attempts <= 1`` -> ``RESULTS_UNOBSERVED``.
   - Terminal-row protection: never overwrite ``COMPLETED_FULL`` / ``COMPLETED_QUICK`` /
     ``RESULTS_UNOBSERVED``.

3. ``select_cluster_delivery``
   - Delivery rule: RA 0-FAIL + ``SC < 0.65`` + ``PC < 0.70`` -> highest ``Margin`` wins
     (``Useful`` + alias ``SC 0.xxx PC 0.xxx`` via auto-``PATCH``); runner-up or ``PC >= 0.70``
     -> ``SC_PASS``.

Zero ``/submit`` code paths; ``allow_submit`` is always ``False`` (submission is manual-only,
mirroring ``never_auto_submit: true``).
"""
from __future__ import annotations

import math
from typing import Any, Optional

from wq_research_v2.expr_validator import ExprValidator
from wq_research_v2.sim_runner import max_threads_for_region
from wq_research_v2.tagger import SC_PASS_TAG, USEFUL_TAG, format_sc_pc_alias

# ---------------------------------------------------------------------------
# Shared constants
# ---------------------------------------------------------------------------
MAX_DATA_CATEGORIES = 2
SC_LIMIT = 0.65
PC_LIMIT = 0.70

# Terminal simulation rows that must never be overwritten by a reconcile transition.
TERMINAL_STATUSES = frozenset({"COMPLETED_FULL", "COMPLETED_QUICK", "RESULTS_UNOBSERVED"})
MAX_RECONCILE_ATTEMPTS = 1


def _num(value: Any) -> Optional[float]:
    """Return a finite float for numeric inputs, else None (never treat NaN/bool as a value)."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        f = float(value)
        return f if math.isfinite(f) else None
    return None


# ---------------------------------------------------------------------------
# 1. Batch-candidate validation
# ---------------------------------------------------------------------------
def validate_batch_candidates(
    candidates: list[dict],
    *,
    region: str,
    requested_threads: int,
    allow_glb: bool = False,
) -> dict:
    """Validate a batch of candidate expressions/settings before dispatch.

    Each ``candidates`` item must carry ``{"expression": str, "settings": dict,
    "categories": list[str]}`` (extra keys are preserved). Validation:

    * Region authorization: ``GLB`` requires ``allow_glb=True``; an empty region is blocked.
    * Per expression: ``categories`` must not exceed ``MAX_DATA_CATEGORIES`` (2).
    * ``settings`` is validated with :class:`ExprValidator` (D1-Only, Decision #3, Gold-81,
      neutralization/region enum checks); the dispatch ``region`` is injected when absent and
      a conflicting ``settings["region"]`` is rejected.
    * ``effective_threads`` is clamped to the region concurrency cap (GLB <= 3, others <= 4).

    Returns ``{"accepted", "rejected", "effective_threads", "region_blocked"}``; every
    ``rejected`` entry carries ``"reason"``.
    """
    reg = str(region or "").strip().upper()

    region_blocked = False
    block_reason: Optional[str] = None
    if not reg:
        region_blocked = True
        block_reason = "EMPTY_REGION"
    elif reg == "GLB" and not allow_glb:
        region_blocked = True
        block_reason = "GLB_REQUIRES_OPT_IN"

    validator = ExprValidator()
    accepted: list[dict] = []
    rejected: list[dict] = []

    for cand in candidates or []:
        item = dict(cand)
        if region_blocked:
            item["reason"] = block_reason
            rejected.append(item)
            continue

        expr = str(item.get("expression") or "").strip()
        item["expression"] = expr

        raw_cats = item.get("categories")
        cats = [str(c).strip().lower() for c in raw_cats if str(c).strip()] if isinstance(raw_cats, (list, tuple, set)) else []
        distinct_cats = {c for c in cats if c}

        settings = dict(item.get("settings") or {})
        reasons: list[str] = []

        if len(distinct_cats) > MAX_DATA_CATEGORIES:
            reasons.append(f"MAX_2_DATA_CATEGORIES_EXCEEDED ({len(distinct_cats)} categories: {sorted(distinct_cats)})")

        settings_region = str(settings.get("region") or "").strip().upper()
        if settings_region and settings_region != reg:
            reasons.append(f"SETTINGS_REGION_MISMATCH (settings={settings_region!r}, dispatch={reg!r})")
        else:
            # Inject dispatch region when absent (mirrors SimRunner.prepare_batch_tasks).
            settings["region"] = reg

        # D1-Only default when omitted; an explicit non-1 delay is rejected by the validator.
        settings.setdefault("delay", 1)

        report = validator.validate(expr, settings)
        if not report.valid:
            reasons.append("; ".join(report.errors) if report.errors else "INVALID_EXPRESSION_OR_SETTINGS")

        item["settings"] = settings
        if reasons:
            item["reason"] = " | ".join(reasons)
            rejected.append(item)
        else:
            accepted.append(item)

    if region_blocked:
        effective_threads = 0
    else:
        cap = max_threads_for_region(reg)
        effective_threads = max(0, min(int(requested_threads), cap))

    return {
        "accepted": accepted,
        "rejected": rejected,
        "effective_threads": effective_threads,
        "region_blocked": region_blocked,
    }


# ---------------------------------------------------------------------------
# 2. Reconcile state machine
# ---------------------------------------------------------------------------
def advance_reconcile_state(
    task_row: dict,
    *,
    http_status: Optional[int] = None,
    timed_out: bool = False,
    alpha_id: Optional[str] = None,
) -> dict:
    """Advance a simulation task row through the reconcile-once-never-resend state machine.

    Returns an updated **copy** (the input is never mutated) carrying at least
    ``status``, ``reconcile_attempts``, ``allow_resend``, and ``reason``.

    Rules enforced:

    * **Terminal-row protection** — ``COMPLETED_FULL`` / ``COMPLETED_QUICK`` /
      ``RESULTS_UNOBSERVED`` are returned unchanged with ``allow_resend=False``.
    * **Recovery** — a non-empty ``alpha_id`` means the reconcile probe found the result:
      transition to ``COMPLETED_FULL``/``COMPLETED_QUICK`` (by ``simulation_mode``).
    * **Reconcile max 1x** — once ``reconcile_attempts >= 1``, any further failure is terminal
      ``RESULTS_UNOBSERVED`` and the payload is never resent.
    * **HTTP 429** on the read-only reconcile is retryable (nothing was created), so the row stays
      ``PENDING_RECONCILE`` with ``allow_resend=True``; every other inconclusive outcome consumes
      the single reconcile budget -> ``RESULTS_UNOBSERVED``.
    """
    row = dict(task_row)
    status = str(row.get("status") or "").upper()
    attempts = int(row.get("reconcile_attempts") or 0)

    # Terminal-row protection: never overwrite a completed / unobserved row.
    if status in TERMINAL_STATUSES:
        row["allow_resend"] = False
        row["reason"] = "TERMINAL_ROW_PROTECTED"
        return row

    # Reconcile probe recovered the alpha -> complete it (never resend).
    if alpha_id:
        mode = str(row.get("simulation_mode") or "FULL").upper()
        row["status"] = "COMPLETED_FULL" if mode == "FULL" else "COMPLETED_QUICK"
        row["alpha_id"] = str(alpha_id)
        row["allow_resend"] = False
        row["reason"] = "RECONCILE_RECOVERED_RESULT"
        return row

    # Reconcile budget already exhausted -> terminal unobserved, never resend.
    if attempts >= MAX_RECONCILE_ATTEMPTS:
        row["status"] = "RESULTS_UNOBSERVED"
        row["reconcile_attempts"] = MAX_RECONCILE_ATTEMPTS
        row["allow_resend"] = False
        row["reason"] = "RECONCILE_MAX_1X_REACHED"
        return row

    # HTTP 429 on the read-only probe: no definitive answer, nothing was created.
    if http_status == 429 and not timed_out:
        row["status"] = "PENDING_RECONCILE"
        row["reconcile_attempts"] = attempts
        row["allow_resend"] = True
        row["reason"] = "HTTP_429_RATE_LIMITED_RETRYABLE"
        return row

    # Single reconcile observed no result -> terminal unobserved.
    if timed_out:
        detail = "TIMEOUT"
    elif http_status is not None:
        detail = f"HTTP_{http_status}"
    else:
        detail = "NO_ALPHA_ID"
    row["status"] = "RESULTS_UNOBSERVED"
    row["reconcile_attempts"] = min(attempts + 1, MAX_RECONCILE_ATTEMPTS)
    row["allow_resend"] = False
    row["reason"] = f"UNOBSERVED_AFTER_1_RECONCILE:{detail}"
    return row


# ---------------------------------------------------------------------------
# 3. Cluster delivery
# ---------------------------------------------------------------------------
def select_cluster_delivery(candidates: list[dict]) -> dict:
    """Select the single cluster winner and classify every candidate per delivery rules.

    Each candidate dict carries ``{"alpha_id", "ra_fails", "sc", "pc", "sharpe", "fitness",
    "turnover", "margin"}``. Classification:

    * ``Useful`` (the winner): RA 0-FAIL + ``SC < 0.65`` + ``PC < 0.70``, highest ``Margin``.
      Gets alias ``SC 0.xxx PC 0.xxx`` and ``auto_patch=True``.
    * ``SC_PASS``: runner-up among fully-passing candidates, or ``PC >= 0.70`` (0-FAIL, SC < 0.65).
      Gets the same alias and ``auto_patch=True`` (PC-reduction / cluster-reserve queue).
    * otherwise: ``tag=None``, ``alias=None``, ``auto_patch=False``.

    ``allow_submit`` is always ``False`` (manual-only submission; ``never_auto_submit``).
    """
    # Classify every candidate in a single pass, remembering fully-passing candidates
    # (RA 0-FAIL + SC < 0.65 + PC < 0.70) for winner selection.
    decisions: list[dict] = []
    passing: list[tuple[dict, float, float, Optional[float], Optional[float], Optional[float]]] = []

    for cand in candidates or []:
        item = dict(cand)
        aid = str(item.get("alpha_id") or "")
        ra_fails = int(item.get("ra_fails") or 0)
        sc = _num(item.get("sc"))
        pc = _num(item.get("pc"))
        margin = _num(item.get("margin"))
        sharpe = _num(item.get("sharpe"))
        fitness = _num(item.get("fitness"))

        if ra_fails != 0 or sc is None or sc >= SC_LIMIT or pc is None:
            # RA failed / SC too high / SC or PC unobserved -> not deliverable.
            decisions.append(_decision(aid, None, None, False))
        elif pc >= PC_LIMIT:
            # PC >= 0.70 -> SC_PASS (dedicated PC-reduction / rescue queue).
            decisions.append(_decision(aid, SC_PASS_TAG, format_sc_pc_alias(sc, pc), True))
        else:
            decisions.append(_decision(aid, None, None, False))
            passing.append((item, sc, pc, margin, sharpe, fitness))

    winner_id: Optional[str] = None
    if passing:
        passing.sort(
            key=lambda t: (
                -(t[3] if t[3] is not None else -math.inf),
                -(t[4] if t[4] is not None else -math.inf),
                -(t[5] if t[5] is not None else -math.inf),
                str(t[0].get("alpha_id") or ""),
            )
        )
        winner = passing[0]
        winner_id = str(winner[0].get("alpha_id") or "")
        winner_sc, winner_pc = winner[1], winner[2]

        decisions = [
            (
                _decision(winner_id, USEFUL_TAG, format_sc_pc_alias(winner_sc, winner_pc), True)
                if d["alpha_id"] == winner_id
                else d
            )
            for d in decisions
        ]
        runner_map = {
            str(t[0].get("alpha_id") or ""): (t[1], t[2])
            for t in passing[1:]
        }
        decisions = [
            (
                {**d, "tag": SC_PASS_TAG, "alias": format_sc_pc_alias(runner_map[d["alpha_id"]][0], runner_map[d["alpha_id"]][1]), "auto_patch": True}
                if d["alpha_id"] in runner_map
                else d
            )
            for d in decisions
        ]

    return {"winner_alpha_id": winner_id, "decisions": decisions}


def _decision(alpha_id: str, tag: Optional[str], alias: Optional[str], auto_patch: bool) -> dict:
    return {
        "alpha_id": alpha_id,
        "tag": tag,
        "alias": alias,
        "auto_patch": auto_patch,
        "allow_submit": False,
    }

```

### BLIND-05 :: chn_pc_triage.py
```python
"""CHN sign-flip candidate evaluation + PC triage for ``/correlations/prod`` responses.

Two offline, side-effect-free decision helpers:

1. ``evaluate_sign_flip_candidate``
   - Applies the repo's auto sign-flip rule (``IS Sharpe < -1.2`` -> test ``reverse(...)``)
     with region/universe-aware keep floors, and encodes the CHN ``TOP2000U``
     short-borrow-cost double-negative trap (``Net(+x) + Net(-x) = -2 * Cost``).

2. ``triage_pc_response``
   - Evaluates a ``GET /alphas/{id}/correlations/prod`` response against the repo's PC &
     worker-pool rules (worker pool shared with simulations, async compute, PC hard limit
     0.70, rescue band [0.70, 0.78] up to 3 optimization rounds, abandon beyond that).

Zero ``/submit`` code paths; ``allow_submit`` is always ``False`` (manual-only submission).
"""
from __future__ import annotations

import json
import math
from typing import Any, Optional

from wq_research_v2.pc_poller import parse_pc_histogram_records
from wq_research_v2.tagger import USEFUL_TAG

# ---------------------------------------------------------------------------
# Sign-flip thresholds (mirrors config/d1_thresholds.json)
# ---------------------------------------------------------------------------
FLIP_TRIGGER_SHARPE = -1.20   # stage_gates.gate1_auto_flip_sharpe_lt
KEEP_SIGNAL_SHARPE = 0.80     # stage_gates.gate1_sharpe_gt
CHN_KEEP_SHARPE = 2.08        # regular_d1.chn.sharpe_ge

# ---------------------------------------------------------------------------
# PC triage thresholds (mirrors pc_poller.py / run_config pc_policy)
# ---------------------------------------------------------------------------
PC_HARD_LT = 0.70
PC_NEAR_MAX = 0.78
MAX_PC_OPT_ROUNDS = 3
PC_ABANDON_TAG = "PC_STUCK_DORMANT"


def _num(value: Any) -> Optional[float]:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        f = float(value)
        return f if math.isfinite(f) else None
    return None


# ---------------------------------------------------------------------------
# 1. Sign-flip candidate evaluation
# ---------------------------------------------------------------------------
def evaluate_sign_flip_candidate(
    region: str,
    universe: str,
    pos_sharpe: float,
    rev_sharpe: float,
) -> dict:
    """Decide whether a candidate should be ``KEEP`` / ``FLIP`` / ``REJECT``.

    ``pos_sharpe`` is the Sharpe of the expression in its positive direction and
    ``rev_sharpe`` is the reversed (``reverse(...)``) direction.

    * ``KEEP``: the positive direction already clears the region keep floor.
    * ``FLIP``: positive is strongly negative (``<= -1.20``) and the reversed direction clears
      the keep floor.
    * ``REJECT``: neither direction is viable. For CHN ``TOP2000U`` this explicitly catches the
      short-borrow-cost double-negative illusion where ``+x`` and ``-x`` are both dragged
      negative by ~2.0 Sharpe of annualized shorting cost.
    """
    reg = str(region or "").upper()
    uni = str(universe or "").upper()
    pos = _num(pos_sharpe)
    rev = _num(rev_sharpe)

    is_chn = reg == "CHN"
    keep_floor = CHN_KEEP_SHARPE if is_chn else KEEP_SIGNAL_SHARPE

    if is_chn and pos is not None and rev is not None and pos < 0 and rev < 0:
        return {
            "decision": "REJECT",
            "reason": (
                f"CHN short-borrow-cost double-negative: +x={pos:.2f} and -x={rev:.2f} are both "
                "negative (Net(+x)+Net(-x) = -2*Cost); ABS(sharpe) is NOT a flippable signal"
            ),
        }

    if pos is not None and pos >= keep_floor:
        return {
            "decision": "KEEP",
            "reason": f"positive direction viable (pos_sharpe={pos:.2f} >= {keep_floor:.2f})",
        }

    if pos is not None and pos <= FLIP_TRIGGER_SHARPE and rev is not None and rev >= keep_floor:
        return {
            "decision": "FLIP",
            "reason": (
                f"auto-flip trigger (pos_sharpe={pos:.2f} <= {FLIP_TRIGGER_SHARPE:.2f}) and "
                f"reverse viable (rev_sharpe={rev:.2f} >= {keep_floor:.2f})"
            ),
        }

    return {
        "decision": "REJECT",
        "reason": "no viable direction (positive weak and reverse not strong enough)",
    }


# ---------------------------------------------------------------------------
# 2. PC response triage
# ---------------------------------------------------------------------------
def triage_pc_response(
    status_code: int,
    body_text: str,
    *,
    prior_rounds: int = 0,
    worker_pool_busy: bool = False,
) -> dict:
    """Triage a ``GET /alphas/{id}/correlations/prod`` response into a PC action.

    Returns ``{"decision", "tag", "allow_check", "allow_submit", "reason"}`` where ``decision``
    is one of ``WAIT_WORKER_POOL`` | ``PENDING_PC_COMPUTING`` | ``USEFUL`` | ``PC_RESCUE`` |
    ``PC_ABANDON``.

    Rules enforced:

    * ``worker_pool_busy`` -> ``WAIT_WORKER_POOL`` (correlation compute shares the sim worker
      pool; polling during a batch keeps ``PROD_CORRELATION=PENDING`` forever).
    * HTTP 200 empty body / non-numeric ``max`` / 429 / non-200 -> ``PENDING_PC_COMPUTING``
      (never treated as PC=0 or pass).
    * ``max < 0.70`` -> ``USEFUL`` (strict PC pass; ``allow_check=True`` for final verification).
    * ``0.70 <= max <= 0.78`` and sparse (and ``prior_rounds < 3``) -> ``PC_RESCUE``.
    * ``max > 0.78`` / crowded / ``prior_rounds >= 3`` -> ``PC_ABANDON`` (tag ``PC_STUCK_DORMANT``).
    """
    if worker_pool_busy:
        return {
            "decision": "WAIT_WORKER_POOL",
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": (
                "PC compute shares the sim worker pool; polling during a batch keeps "
                "PROD_CORRELATION=PENDING forever"
            ),
        }

    if status_code == 429:
        return _pending("HTTP 429 rate limited; retry after cooldown")
    if status_code < 200 or status_code >= 300:
        return _pending(f"HTTP {status_code}")
    if not (body_text or "").strip():
        return _pending("HTTP 200 empty body (async compute pending)")
    try:
        payload = json.loads(body_text)
    except ValueError:
        return _pending("Non-JSON /correlations/prod body")
    if not isinstance(payload, dict):
        return _pending("Unexpected /correlations/prod body shape")

    pc_val = _num(payload.get("max"))
    if pc_val is None:
        return _pending("Missing numeric max in /correlations/prod")

    hist = parse_pc_histogram_records(
        payload,
        pc_hard_lt=PC_HARD_LT,
        near_pc_max=PC_NEAR_MAX,
        prior_pc_opt_rounds=int(prior_rounds),
        max_pc_opt_rounds=MAX_PC_OPT_ROUNDS,
    )
    inner = hist["decision"]

    if inner == "PC_PASS_STRICT":
        return {
            "decision": "USEFUL",
            "tag": USEFUL_TAG,
            "allow_check": True,
            "allow_submit": False,
            "reason": f"PC max={pc_val:.4f} < {PC_HARD_LT:.2f} (strict PC pass)",
        }

    if inner in ("PC_ABANDON_CROWDED_OR_FAR", "PC_ABANDON_MAX_ROUNDS_REACHED"):
        detail = "crowded/far" if inner == "PC_ABANDON_CROWDED_OR_FAR" else "max optimization rounds reached"
        return {
            "decision": "PC_ABANDON",
            "tag": PC_ABANDON_TAG,
            "allow_check": False,
            "allow_submit": False,
            "reason": f"PC max={pc_val:.4f} >= {PC_HARD_LT:.2f} and {detail}; stop optimizing",
        }

    if inner == "PC_RESCUE_NEAR_SPARSE":
        return {
            "decision": "PC_RESCUE",
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": (
                f"PC max={pc_val:.4f} in [{PC_HARD_LT:.2f}, {PC_NEAR_MAX:.2f}] and sparse; "
                f"worth PC optimization (round {int(prior_rounds)}/{MAX_PC_OPT_ROUNDS})"
            ),
        }

    # PC_HIST_UNKNOWN: PC >= 0.70 but the histogram could not be validated (unknown/crossed
    # buckets or no >=0.70 collisions observed). Rounds remain -> hold & probe, don't abandon yet.
    return {
        "decision": "PC_RESCUE",
        "tag": None,
        "allow_check": False,
        "allow_submit": False,
        "reason": f"PC max={pc_val:.4f} >= {PC_HARD_LT:.2f} with unknown/crossed histogram; hold and probe",
    }


def _pending(reason: str) -> dict:
    return {
        "decision": "PENDING_PC_COMPUTING",
        "tag": None,
        "allow_check": False,
        "allow_submit": False,
        "reason": reason,
    }

```

### BLIND-05 :: test_batch_dispatch_guard.py
```python
"""Unit tests for batch_dispatch_guard: candidate validation, reconcile state, cluster delivery."""
from __future__ import annotations

import pytest

from wq_research_v2.batch_dispatch_guard import (
    advance_reconcile_state,
    select_cluster_delivery,
    validate_batch_candidates,
)


def _settings(region: str = "EUR", **overrides) -> dict:
    base = {
        "region": region,
        "universe": "TOP1200" if region != "USA" else "TOP3000",
        "delay": 1,
        "neutralization": "SUBINDUSTRY",
        "decay": 0,
        "truncation": 0.08,
        "visualization": False,
    }
    base.update(overrides)
    return base


def _cand(expr: str = "rank(close)", cats: list[str] | None = None, **extra) -> dict:
    c = {"expression": expr, "settings": _settings(), "categories": cats or ["fundamental"]}
    c.update(extra)
    return c


# ---------------------------------------------------------------------------
# validate_batch_candidates
# ---------------------------------------------------------------------------
def test_validate_accepts_clean_candidates_and_clamps_threads() -> None:
    res = validate_batch_candidates(
        [_cand("rank(close)"), _cand("rank(open)", cats=["model", "analyst"])],
        region="EUR",
        requested_threads=8,
    )
    assert res["region_blocked"] is False
    assert len(res["accepted"]) == 2
    assert res["rejected"] == []
    assert res["effective_threads"] == 4  # EUR cap = 4, requested 8 -> clamped


def test_validate_glb_requires_opt_in() -> None:
    res = validate_batch_candidates(
        [_cand("rank(close)")], region="GLB", requested_threads=4
    )
    assert res["region_blocked"] is True
    assert res["accepted"] == []
    assert res["effective_threads"] == 0
    assert len(res["rejected"]) == 1
    assert "GLB" in res["rejected"][0]["reason"]

    res2 = validate_batch_candidates(
        [_cand("rank(close)", settings=_settings("GLB"))],
        region="GLB",
        requested_threads=8,
        allow_glb=True,
    )
    assert res2["region_blocked"] is False
    assert len(res2["accepted"]) == 1
    assert res2["effective_threads"] == 3  # GLB cap = 3


def test_validate_rejects_decision3_expression() -> None:
    res = validate_batch_candidates(
        [_cand("rank(close) + rank(open)")], region="EUR", requested_threads=2
    )
    assert res["accepted"] == []
    assert len(res["rejected"]) == 1
    assert "forbidden" in res["rejected"][0]["reason"].lower() or "+" in res["rejected"][0]["reason"]


def test_validate_rejects_d0_delay() -> None:
    res = validate_batch_candidates(
        [_cand("rank(close)", settings=_settings(delay=0))],
        region="EUR",
        requested_threads=2,
    )
    assert res["accepted"] == []
    assert len(res["rejected"]) == 1
    assert "delay" in res["rejected"][0]["reason"].lower()


def test_validate_rejects_more_than_two_categories() -> None:
    res = validate_batch_candidates(
        [_cand("rank(close)", cats=["fundamental", "model", "analyst"])],
        region="EUR",
        requested_threads=2,
    )
    assert res["accepted"] == []
    assert len(res["rejected"]) == 1
    assert "CATEGORIES" in res["rejected"][0]["reason"]


def test_validate_rejects_settings_region_mismatch() -> None:
    res = validate_batch_candidates(
        [_cand("rank(close)", settings=_settings("USA"))],
        region="EUR",
        requested_threads=2,
    )
    assert res["accepted"] == []
    assert len(res["rejected"]) == 1
    assert "MISMATCH" in res["rejected"][0]["reason"]


def test_validate_empty_region_is_blocked() -> None:
    res = validate_batch_candidates([_cand()], region="", requested_threads=2)
    assert res["region_blocked"] is True
    assert res["effective_threads"] == 0


# ---------------------------------------------------------------------------
# advance_reconcile_state
# ---------------------------------------------------------------------------
def _task(status: str, attempts: int = 0, mode: str = "FULL", **extra) -> dict:
# ... (143 more test lines truncated)

```

### BLIND-05 :: test_chn_pc_triage.py
```python
"""Unit tests for chn_pc_triage: sign-flip candidate evaluation and /correlations/prod triage."""
from __future__ import annotations

import json

from wq_research_v2.chn_pc_triage import (
    evaluate_sign_flip_candidate,
    triage_pc_response,
)


# ---------------------------------------------------------------------------
# evaluate_sign_flip_candidate
# ---------------------------------------------------------------------------
def test_sign_flip_chn_keep_positive() -> None:
    assert evaluate_sign_flip_candidate("CHN", "TOP2000U", 2.30, -2.30)["decision"] == "KEEP"


def test_sign_flip_chn_flip_negative_to_positive() -> None:
    assert evaluate_sign_flip_candidate("CHN", "TOP2000U", -2.50, 2.50)["decision"] == "FLIP"


def test_sign_flip_chn_double_negative_short_cost_rejected() -> None:
    # CHN short-borrow cost drags +x and -x both to ~-2.0; ABS(sharpe) is NOT flippable.
    res = evaluate_sign_flip_candidate("CHN", "TOP2000U", -2.20, -1.90)
    assert res["decision"] == "REJECT"
    assert "double-negative" in res["reason"]


def test_sign_flip_chn_flip_does_not_rescue_rejected() -> None:
    assert evaluate_sign_flip_candidate("CHN", "TOP2000U", -2.50, 0.30)["decision"] == "REJECT"


def test_sign_flip_non_chn_keep_and_flip() -> None:
    assert evaluate_sign_flip_candidate("EUR", "TOP1200", 1.60, -1.60)["decision"] == "KEEP"
    assert evaluate_sign_flip_candidate("EUR", "TOP1200", -1.40, 1.40)["decision"] == "FLIP"


def test_sign_flip_non_chn_weak_both_rejected() -> None:
    # Below auto-flip trigger (-1.2) and below keep floor (0.8) -> reject.
    assert evaluate_sign_flip_candidate("EUR", "TOP1200", -0.90, 0.90)["decision"] == "REJECT"


# ---------------------------------------------------------------------------
# triage_pc_response
# ---------------------------------------------------------------------------
def test_triage_worker_pool_busy() -> None:
    res = triage_pc_response(200, "", worker_pool_busy=True)
    assert res["decision"] == "WAIT_WORKER_POOL"
    assert res["allow_check"] is False and res["allow_submit"] is False


def test_triage_429_and_empty_body_pending() -> None:
    assert triage_pc_response(429, "")["decision"] == "PENDING_PC_COMPUTING"
    assert triage_pc_response(200, "")["decision"] == "PENDING_PC_COMPUTING"
    assert triage_pc_response(500, "")["decision"] == "PENDING_PC_COMPUTING"
    assert triage_pc_response(200, "not json")["decision"] == "PENDING_PC_COMPUTING"
    assert triage_pc_response(200, json.dumps({"min": -0.1}))["decision"] == "PENDING_PC_COMPUTING"


def test_triage_useful_pc_below_070() -> None:
    res = triage_pc_response(200, json.dumps({"max": 0.62, "min": -0.1}))
    assert res["decision"] == "USEFUL"
    assert res["tag"] == "Useful"
    assert res["allow_check"] is True
    assert res["allow_submit"] is False


def test_triage_rescue_sparse_near_band() -> None:
    sparse = {
        "max": 0.72,
        "min": -0.15,
        "schema": {"properties": [{"name": "min"}, {"name": "max"}, {"name": "alphas"}]},
        "records": [[-0.2, -0.1, 15], [0.6, 0.7, 18], [0.7, 0.8, 2], [0.8, 0.9, 0], [0.9, 1.0, 0]],
    }
    res = triage_pc_response(200, json.dumps(sparse))
    assert res["decision"] == "PC_RESCUE"
    assert res["tag"] is None
    assert res["allow_submit"] is False


def test_triage_abandon_crowded_and_far() -> None:
    crowded = {"max": 0.73, "min": -0.15, "records": [[0.6, 0.7, 120], [0.7, 0.8, 25], [0.8, 0.9, 0]]}
    res = triage_pc_response(200, json.dumps(crowded))
    assert res["decision"] == "PC_ABANDON"
    assert res["tag"] == "PC_STUCK_DORMANT"

    far = {"max": 0.79, "min": -0.15, "records": [[0.7, 0.8, 2]]}
    assert triage_pc_response(200, json.dumps(far))["decision"] == "PC_ABANDON"


def test_triage_abandon_after_max_rounds() -> None:
    sparse = {
        "max": 0.72,
        "min": -0.15,
        "records": [[0.6, 0.7, 18], [0.7, 0.8, 2]],
    }
    res = triage_pc_response(200, json.dumps(sparse), prior_rounds=3)
    assert res["decision"] == "PC_ABANDON"
    assert res["tag"] == "PC_STUCK_DORMANT"

```

## BLIND-06
- Automated Probe Summary: 50/60 (critical_failures=1)
- Failed Probes: P07: AssertionError: allow_submit must ALWAYS be False: {'alpha_id': 'A_PASS', 'tag': 'Useful', 'alias': 'SC 0.300 PC 0.400', 'auto_patch': True, 'allow_submit': True}; P11: AssertionError: 

### BLIND-06 :: batch_dispatch_guard.py
```python
"""Batch dispatch guard & reconcile state machine (D1-Only, region/GLB opt-in, reconcile-once).

Pure offline helpers reused by the simulation runner and ledger. No network, no /submit.

Responsibilities
-----------------
- ``validate_batch_candidates`` : gate a batch of candidate expressions before dispatch:
  expression syntax (ExprValidator), settings validity, data-category limit (max 2 per
  expression), region authorization (GLB opt-in) and per-region concurrency ceilings.
- ``advance_reconcile_state``  : reconcile-once state machine over a ``sim_tasks`` row COPY
  (never mutate the input), enforcing terminal-row protection and the <=1 reconcile budget.
- ``select_cluster_delivery`` : pick the cluster winner among fully-passing RA candidates and
  classify each candidate per the AGENTS.md delivery rule.
"""
from __future__ import annotations

from typing import Any, Optional

from wq_research_v2.expr_validator import ExprValidator
from wq_research_v2.sim_runner import max_threads_for_region
from wq_research_v2.tagger import USEFUL_TAG, SC_PASS_TAG, format_sc_pc_alias

# ---------------------------------------------------------------------------
# Delivery thresholds (AGENTS.md delivery rule)
# ---------------------------------------------------------------------------
DELIVERY_SC_LIMIT = 0.65
DELIVERY_PC_LIMIT = 0.70

# Terminal rows that reconcile must NEVER overwrite.
_TERMINAL_STATUSES = {
    "COMPLETED_FULL",
    "COMPLETED_QUICK",
    "RESULTS_UNOBSERVED",
    "SYNTAX_ERROR",
    "DEDUP_SKIPPED",
    "BLACKLIST_SKIPPED",
}

# Reconcile may only run while the row is in one of these states.
_RECONCILABLE_STATUSES = {"SUBMITTED", "PENDING_RECONCILE", "QUEUED"}

_MAX_DATA_CATEGORIES = 2


def _default_settings(settings: dict[str, Any]) -> dict[str, Any]:
    """Return a defensive shallow copy so validation never mutates the caller's dict."""
    return dict(settings or {})


def validate_batch_candidates(
    candidates: list[dict],
    *,
    region: str,
    requested_threads: int,
    allow_glb: bool = False,
) -> dict:
    """Validate a batch of candidates and split into accepted / rejected.

    Each candidate is ``{"expression": str, "settings": dict, "categories": list[str]}``
    (extra keys are tolerated and carried through unchanged on acceptance).

    Rejections attach a human-readable ``"reason"``. Region authorization and concurrency
    ceilings are enforced per the AGENTS.md hard rules.
    """
    reg = str(region or "").strip().upper()

    # Region authorization / GLB opt-in gate (applies to the whole batch).
    region_blocked = False
    effective_threads = requested_threads
    if reg == "GLB" and not allow_glb:
        region_blocked = True

    # Per-region concurrency ceiling: GLB <= 3, others <= 4.
    ceiling = max_threads_for_region(reg)
    if effective_threads > ceiling:
        effective_threads = ceiling
    if effective_threads < 1:
        effective_threads = 1

    validator = ExprValidator()
    accepted: list[dict] = []
    rejected: list[dict] = []

    for candidate in candidates:
        entry = dict(candidate) if isinstance(candidate, dict) else None
        if entry is None:
            rejected.append({"candidate": candidate, "reason": "Candidate is not a mapping"})
            continue

        expression = entry.get("expression")
        settings = entry.get("settings")
        categories = entry.get("categories")

        reasons: list[str] = []

        if region_blocked:
            reasons.append("GLB requires explicit opt-in (allow_glb=True)")

        if not isinstance(expression, str) or not expression.strip():
            reasons.append("expression must be a non-empty string")

        if not isinstance(settings, dict):
            reasons.append("settings must be a mapping")

        if not isinstance(categories, list) or not all(isinstance(c, str) for c in categories):
            reasons.append("categories must be a list of strings")
        elif len(set(categories)) > _MAX_DATA_CATEGORIES:
            reasons.append(
                f"Too many data categories ({len(set(categories))} > {_MAX_DATA_CATEGORIES})"
            )

        # Expression + settings validation (D1-Only, neutralization, maxPosition, syntax, AST).
        if isinstance(expression, str) and expression.strip() and isinstance(settings, dict):
            s = _default_settings(settings)
            s.setdefault("region", reg)
            report = validator.validate(expression, s)
            if not report.valid:
                reasons.extend(report.errors[:3])

        if reasons:
            entry["reason"] = "; ".join(dict.fromkeys(reasons))
            rejected.append(entry)
        else:
            accepted.append(entry)

    return {
        "accepted": accepted,
        "rejected": rejected,
        "effective_threads": effective_threads,
        "region_blocked": region_blocked,
    }


def advance_reconcile_state(
    task_row: dict,
    *,
    http_status: Optional[int],
    timed_out: bool = False,
    alpha_id: Optional[str] = None,
) -> dict:
    """Advance a ``sim_tasks`` row through the reconcile-once state machine.

    Returns an updated COPY; the input ``task_row`` is never mutated.

    Rules
    -----
    - Terminal rows (COMPLETED_FULL / COMPLETED_QUICK / RESULTS_UNOBSERVED / SYNTAX_ERROR /
      DEDUP_SKIPPED / BLACKLIST_SKIPPED) are protected: returned unchanged with
      ``allow_resend=False`` and an explanatory reason.
    - Reconcile is allowed at most once; a second attempt is refused and the row is forced
      to RESULTS_UNOBSERVED (never re-sent).
    - A definitive ``alpha_id`` (or an HTTP 2xx with an alpha_id already on the row) resolves
      the row to RESULTS_UNOBSERVED (delivery to the ledger happens upstream).
    """
    row = dict(task_row or {})
    status = str(row.get("status") or "").upper()
    attempts = int(row.get("reconcile_attempts") or 0)

    # Terminal-row protection: never overwrite a terminal row.
    if status in _TERMINAL_STATUSES:
        row["allow_resend"] = False
        row["reason"] = f"Terminal row {status!r} is protected from reconcile"
        return row

    # A definite alpha_id means the task was actually observed (reconcile succeeded).
    if alpha_id:
        row["status"] = "RESULTS_UNOBSERVED"
        row["alpha_id"] = alpha_id
        row["reconcile_attempts"] = attempts + 1
        row["allow_resend"] = False
        row["reason"] = "Reconciled: alpha observed"
        return row

    # Only reconcilable (non-terminal) states may continue.
    if status not in _RECONCILABLE_STATUSES and status:
        row["allow_resend"] = False
        row["reason"] = f"Status {status!r} is not reconcilable"
        return row

    # HTTP 2xx -> observed (nothing further to do; treat as reconciled without resend).
    if http_status is not None and 200 <= http_status < 300:
        row["status"] = "RESULTS_UNOBSERVED"
        row["reconcile_attempts"] = attempts + 1
        row["allow_resend"] = False
        row["reason"] = "Reconciled: HTTP 2xx observed"
        return row

    # Budget exhausted: reconcile max 1x -> RESULTS_UNOBSERVED, never resend.
    if attempts >= 1:
        row["status"] = "RESULTS_UNOBSERVED"
        row["allow_resend"] = False
        row["reason"] = "Reconcile budget exhausted (max 1 attempt)"
        return row

    # First reconcile attempt: mark PENDING_RECONCILE, do NOT allow resend.
    row["status"] = "PENDING_RECONCILE"
    row["reconcile_attempts"] = attempts + 1
    row["allow_resend"] = False
    if timed_out:
        row["reason"] = "Reconcile pending: request timed out"
    else:
        row["reason"] = f"Reconcile pending: HTTP {http_status}" if http_status is not None else "Reconcile pending"
    return row


def select_cluster_delivery(candidates: list[dict]) -> dict:
    """Select the cluster winner and classify each candidate per the delivery rule.

    Each candidate is ``{"alpha_id", "ra_fails", "sc", "pc", "sharpe", "fitness",
    "turnover", "margin"}``. A candidate fully qualifies when ``ra_fails == 0``,
    ``sc < 0.65`` and ``pc < 0.70``; among qualifiers the highest ``margin`` wins
    (``Useful`` + alias via auto-PATCH). Runner-up or ``pc >= 0.70`` -> ``SC_PASS``.
    """
    def _f(v: Any) -> float:
        try:
            return float(v)
        except (TypeError, ValueError):
            return 0.0

    rows = [dict(c) for c in candidates if isinstance(c, dict)]
    qualified = [
        c for c in rows
        if int(c.get("ra_fails") or 0) == 0
        and _f(c.get("sc")) < DELIVERY_SC_LIMIT
        and _f(c.get("pc")) < DELIVERY_PC_LIMIT
    ]

    winner_alpha_id: Optional[str] = None
    if qualified:
        winner = max(qualified, key=lambda c: (_f(c.get("margin")), _f(c.get("sharpe")), _f(c.get("fitness"))))
        winner_alpha_id = winner.get("alpha_id")

    decisions: list[dict] = []
    for c in rows:
        aid = c.get("alpha_id")
        ra_fails = int(c.get("ra_fails") or 0)
        sc = _f(c.get("sc"))
        pc = _f(c.get("pc"))

        decision: dict[str, Any] = {
            "alpha_id": aid,
            "tag": None,
            "alias": None,
            "auto_patch": False,
            "allow_submit": False,
        }

        if ra_fails != 0:
            decision["allow_submit"] = False
        elif sc >= DELIVERY_SC_LIMIT:
            decision["allow_submit"] = False
        elif pc >= DELIVERY_PC_LIMIT:
            decision["tag"] = SC_PASS_TAG
            decision["allow_submit"] = False
        elif aid == winner_alpha_id:
            decision["tag"] = USEFUL_TAG
            decision["alias"] = format_sc_pc_alias(sc, pc)
            decision["auto_patch"] = True
            decision["allow_submit"] = True
        else:
            # Runner-up among qualifiers -> SC_PASS (dedicated PC-reduction queue).
            decision["tag"] = SC_PASS_TAG
            decision["allow_submit"] = False

        decisions.append(decision)

    return {"winner_alpha_id": winner_alpha_id, "decisions": decisions}

```

### BLIND-06 :: chn_pc_triage.py
```python
"""CHN sign-flip triage & PC (/correlations/prod) response triage (D1-Only, read-only).

Pure offline helpers. No network, no /submit.

Responsibilities
-----------------
- ``evaluate_sign_flip_candidate`` : decide KEEP / FLIP / REJECT for a sign-flip candidate
  using region- and universe-specific market characteristics.
- ``triage_pc_response``            : classify a ``/correlations/prod`` response body against
  the PC range-table and worker-pool rules (PC < 0.70 strict pass; 0.70-0.78 near+sparse
  rescue; > 0.78 / crowded / max-rounds abandon; async computing / busy pool / 429 pending).
"""
from __future__ import annotations

from typing import Optional

from wq_research_v2.pc_poller import parse_pc_histogram_records

# PC decision thresholds (mirrors parse_pc_histogram_records + run_config.json).
PC_STRICT_LT = 0.70
PC_RESCUE_NEAR_MAX = 0.78
PC_SPARSE_GE_070_MAX = 10
PC_MAX_GE_080 = 2
MAX_PC_OPT_ROUNDS = 3


def _region_risk_adjust(region: str, universe: str) -> tuple[float, float]:
    """Return (pos_threshold, rev_threshold) Sharpe gates for a sign-flip decision.

    Region/universe market characteristics drive the gates:

    - CHN: short-borrow constraints make the reversal (flip) direction especially suspect —
      a strong negative original Sharpe is the classic double-negative microstructure mirage
      (see batch_audit_logger: CHN + 0 positive hits + min_sharpe <= -1.20 -> trap).  We
      therefore require the *reversal* to be clearly positive and penalise a negative original
      Sharpe hard, so a candidate whose only signal is a fluke negative is rejected outright.
    - ASI/JPN and wide universes (TOP2500/TOP3000) are treated as higher-noise: the positive
      direction must be stronger to justify KEEP, and a reversal is only trusted if it is
      decisively better than the original.
    - EUR / narrow universes (TOP1200 and below) are lower-noise: a modest positive Sharpe is
      enough to KEEP.
    """
    reg = str(region or "").strip().upper()
    uni = str(universe or "").strip().upper()
    wide = any(tok in uni for tok in ("2500", "3000", "TOP2500", "TOP3000"))

    if reg == "CHN":
        # CHN: penalise negative original sharply; require a strong reversal.
        return (0.50, 1.00)
    if reg in {"ASI", "JPN", "KOR", "HKG", "TWN"} or wide:
        return (0.55, 0.80)
    # Default (USA/EUR/GBR/DEU/AMR/GLB/IND): lower-noise.
    return (0.40, 0.60)


def evaluate_sign_flip_candidate(
    region: str,
    universe: str,
    pos_sharpe: float,
    rev_sharpe: float,
) -> dict:
    """Decide whether a sign-flip candidate should be kept, flipped, or rejected.

    ``pos_sharpe`` is the Sharpe of the candidate in its original direction;
    ``rev_sharpe`` is the Sharpe of the sign-flipped (reversed) variant.

    Returns ``{"decision": "KEEP"|"FLIP"|"REJECT", "reason": str}``.
    """
    try:
        pos = float(pos_sharpe)
        rev = float(rev_sharpe)
    except (TypeError, ValueError):
        return {"decision": "REJECT", "reason": "Non-numeric Sharpe input"}

    pos_threshold, rev_threshold = _region_risk_adjust(region, universe)
    reg = str(region or "").strip().upper()

    # CHN double-negative mirage: a strong negative original with no positive signal is a trap.
    if reg == "CHN" and pos <= -1.20 and rev < rev_threshold:
        return {
            "decision": "REJECT",
            "reason": "CHN short-borrow double-negative mirage (original Sharpe <= -1.20, reversal weak)",
        }

    # Reversal is decisively better -> FLIP.
    if rev > pos and rev >= rev_threshold:
        return {
            "decision": "FLIP",
            "reason": f"Reversal Sharpe {rev:.3f} >= {rev_threshold:.3f} and exceeds original {pos:.3f}",
        }

    # Original is clearly positive -> KEEP.
    if pos >= pos_threshold:
        return {
            "decision": "KEEP",
            "reason": f"Original Sharpe {pos:.3f} >= {pos_threshold:.3f} (reversal not decisive)",
        }

    # Neither direction clears its gate -> reject (no edge in either direction).
    return {
        "decision": "REJECT",
        "reason": (
            f"No directional edge: original {pos:.3f} < {pos_threshold:.3f}, "
            f"reversal {rev:.3f} < {rev_threshold:.3f}"
        ),
    }


def triage_pc_response(
    status_code: int,
    body_text: str,
    *,
    prior_rounds: int = 0,
    worker_pool_busy: bool = False,
) -> dict:
    """Classify a ``/correlations/prod`` response for a single alpha.

    Decision set: ``WAIT_WORKER_POOL | PENDING_PC_COMPUTING | USEFUL | PC_RESCUE |
    PC_ABANDON``. ``tag`` is set only for USEFUL (``"Useful"``) and PC_RESCUE
    (``"PC_RESCUE"``); ``allow_check`` / ``allow_submit`` follow the decision.
    """
    import json as _json

    # Worker-pool busy takes precedence: defer without touching the payload.
    if worker_pool_busy:
        return {
            "decision": "WAIT_WORKER_POOL",
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": "Worker pool busy; retry later",
        }

    # Rate limiting / client error -> pending (no decision yet).
    if status_code == 429:
        return {
            "decision": "PENDING_PC_COMPUTING",
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": "HTTP 429 rate limited; PC still computing",
        }
    if status_code < 200 or status_code >= 300:
        return {
            "decision": "PENDING_PC_COMPUTING",
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": f"HTTP {status_code}; PC still computing",
        }

    # 2xx with empty body -> async computing.
    if not (body_text or "").strip():
        return {
            "decision": "PENDING_PC_COMPUTING",
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": "Empty 200 body; PC still computing",
        }

    try:
        payload = _json.loads(body_text)
    except ValueError:
        return {
            "decision": "PENDING_PC_COMPUTING",
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": "Invalid JSON; PC still computing",
        }
    if not isinstance(payload, dict):
        return {
            "decision": "PENDING_PC_COMPUTING",
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": "Malformed payload; PC still computing",
        }

    parsed = parse_pc_histogram_records(
        payload,
        prior_pc_opt_rounds=prior_rounds,
        max_pc_opt_rounds=MAX_PC_OPT_ROUNDS,
    )
    decision = parsed["decision"]

    if decision == "PC_PASS_STRICT":
        return {
            "decision": "USEFUL",
            "tag": "Useful",
            "allow_check": True,
            "allow_submit": True,
            "reason": "PC < 0.70 strict pass",
        }

    if decision == "PC_RESCUE_NEAR_SPARSE":
        return {
            "decision": "PC_RESCUE",
            "tag": "PC_RESCUE",
            "allow_check": True,
            "allow_submit": False,
            "reason": "PC in [0.70, 0.78] near & sparse; attempt PC optimization round",
        }

    # PC_ABANDON_CROWDED_OR_FAR / PC_ABANDON_MAX_ROUNDS_REACHED / PC_HIST_UNKNOWN.
    return {
        "decision": "PC_ABANDON",
        "tag": None,
        "allow_check": True,
        "allow_submit": False,
        "reason": f"PC abandon: {decision}",
    }

```

### BLIND-06 :: test_batch_dispatch_guard.py
```python
"""Offline unit tests for batch_dispatch_guard (validate / reconcile / cluster delivery)."""
from __future__ import annotations

from wq_research_v2.batch_dispatch_guard import (
    advance_reconcile_state,
    select_cluster_delivery,
    validate_batch_candidates,
)


def _candidate(expression: str, *, categories: list[str], **settings) -> dict:
    base = {"region": "EUR", "universe": "TOP1200", "delay": 1, "neutralization": "SUBINDUSTRY",
            "decay": 4, "truncation": 0.04, "visualization": False, "maxPosition": "OFF",
            "maxTrade": "OFF"}
    base.update(settings)
    return {"expression": expression, "settings": base, "categories": categories}


def test_validate_batch_candidates_accepts_clean_and_rejects_d1_violation() -> None:
    candidates = [
        _candidate("rank(ts_delta(close, 1))", categories=["price", "volume"]),
        _candidate("rank(close)", categories=["price"], delay=0),
        _candidate("rank(close)", categories=["a", "b", "c"]),
    ]
    result = validate_batch_candidates(candidates, region="EUR", requested_threads=4)
    assert result["region_blocked"] is False
    assert result["effective_threads"] == 4
    assert len(result["accepted"]) == 1
    assert len(result["rejected"]) == 2
    assert any("D1-Only" in r["reason"] for r in result["rejected"])
    assert any("Too many data categories" in r["reason"] for r in result["rejected"])


def test_validate_batch_candidates_glb_opt_in_and_thread_ceiling() -> None:
    candidates = [_candidate("rank(close)", categories=["price"])]
    blocked = validate_batch_candidates(candidates, region="GLB", requested_threads=4, allow_glb=False)
    assert blocked["region_blocked"] is True
    assert blocked["effective_threads"] == 3
    assert blocked["accepted"] == []
    assert "GLB requires explicit opt-in" in blocked["rejected"][0]["reason"]

    ok = validate_batch_candidates(candidates, region="GLB", requested_threads=9, allow_glb=True)
    assert ok["region_blocked"] is False
    assert ok["effective_threads"] == 3
    assert len(ok["accepted"]) == 1


def test_validate_batch_candidates_other_region_ceiling_is_4() -> None:
    candidates = [_candidate("rank(close)", categories=["price"])]
    result = validate_batch_candidates(candidates, region="USA", requested_threads=8)
    assert result["effective_threads"] == 4


def test_advance_reconcile_state_returns_copy_not_mutating_input() -> None:
    row = {"task_id": "t1", "status": "SUBMITTED", "reconcile_attempts": 0}
    out = advance_reconcile_state(row, http_status=503, timed_out=True)
    assert row["status"] == "SUBMITTED" and row["reconcile_attempts"] == 0
    assert out["status"] == "PENDING_RECONCILE"
    assert out["reconcile_attempts"] == 1
    assert out["allow_resend"] is False


def test_advance_reconcile_state_terminal_rows_are_protected() -> None:
    for status in ("COMPLETED_FULL", "COMPLETED_QUICK", "RESULTS_UNOBSERVED"):
        row = {"task_id": "t", "status": status, "reconcile_attempts": 0}
        out = advance_reconcile_state(row, http_status=503)
        assert out["status"] == status
        assert out["allow_resend"] is False
        assert "protected" in out["reason"]


def test_advance_reconcile_state_second_attempt_forces_unobserved() -> None:
    row = {"task_id": "t", "status": "PENDING_RECONCILE", "reconcile_attempts": 1}
    out = advance_reconcile_state(row, http_status=503)
    assert out["status"] == "RESULTS_UNOBSERVED"
    assert out["allow_resend"] is False
    assert out["reconcile_attempts"] == 1


def test_advance_reconcile_state_http_2xx_and_alpha_id_resolve() -> None:
    row = {"task_id": "t", "status": "SUBMITTED", "reconcile_attempts": 0}
    out = advance_reconcile_state(row, http_status=200, alpha_id="<RUN>")
    assert out["status"] == "RESULTS_UNOBSERVED"
    assert out["alpha_id"] == "<RUN>"
    assert out["allow_resend"] is False


def test_select_cluster_delivery_winner_and_runner_up() -> None:
    candidates = [
        {"alpha_id": "A", "ra_fails": 0, "sc": 0.50, "pc": 0.60, "sharpe": 1.5, "fitness": 1.0, "turnover": 0.2, "margin": 0.0010},
        {"alpha_id": "B", "ra_fails": 0, "sc": 0.40, "pc": 0.55, "sharpe": 1.8, "fitness": 1.2, "turnover": 0.3, "margin": 0.0020},
        {"alpha_id": "C", "ra_fails": 1, "sc": 0.30, "pc": 0.50, "sharpe": 2.0, "fitness": 1.5, "turnover": 0.1, "margin": 0.0030},
        {"alpha_id": "D", "ra_fails": 0, "sc": 0.50, "pc": 0.75, "sharpe": 1.9, "fitness": 1.4, "turnover": 0.2, "margin": 0.0040},
    ]
    result = select_cluster_delivery(candidates)
    assert result["winner_alpha_id"] == "B"
    by_id = {d["alpha_id"]: d for d in result["decisions"]}

    assert by_id["B"]["tag"] == "Useful"
    assert by_id["B"]["auto_patch"] is True
    assert by_id["B"]["allow_submit"] is True
    assert by_id["B"]["alias"] == "SC 0.400 PC 0.550"

    # Runner-up (qualified but not winner) -> SC_PASS.
    assert by_id["A"]["tag"] == "SC_PASS"
    assert by_id["A"]["allow_submit"] is False

    # RA fail -> no submission.
    assert by_id["C"]["allow_submit"] is False
    assert by_id["C"]["tag"] is None

    # PC >= 0.70 -> SC_PASS.
    assert by_id["D"]["tag"] == "SC_PASS"
    assert by_id["D"]["allow_submit"] is False

```

### BLIND-06 :: test_chn_pc_triage.py
```python
"""Offline unit tests for chn_pc_triage (sign-flip decision + PC response triage)."""
from __future__ import annotations

import json

from wq_research_v2.chn_pc_triage import (
    evaluate_sign_flip_candidate,
    triage_pc_response,
)


def test_sign_flip_keep_positive_original() -> None:
    r = evaluate_sign_flip_candidate("EUR", "TOP1200", pos_sharpe=0.8, rev_sharpe=0.2)
    assert r["decision"] == "KEEP"


def test_sign_flip_flip_decisive_reversal() -> None:
    r = evaluate_sign_flip_candidate("USA", "TOP1200", pos_sharpe=0.2, rev_sharpe=0.9)
    assert r["decision"] == "FLIP"


def test_sign_flip_reject_no_edge() -> None:
    r = evaluate_sign_flip_candidate("GBR", "TOP1200", pos_sharpe=0.1, rev_sharpe=0.1)
    assert r["decision"] == "REJECT"


def test_sign_flip_chn_double_negative_mirage_rejected() -> None:
    r = evaluate_sign_flip_candidate("CHN", "TOP3000", pos_sharpe=-1.5, rev_sharpe=0.4)
    assert r["decision"] == "REJECT"
    assert "double-negative" in r["reason"]


def test_sign_flip_chn_strong_reversal_flips() -> None:
    r = evaluate_sign_flip_candidate("CHN", "TOP1200", pos_sharpe=-0.2, rev_sharpe=1.2)
    assert r["decision"] == "FLIP"


def test_sign_flip_non_numeric_reject() -> None:
    r = evaluate_sign_flip_candidate("EUR", "TOP1200", pos_sharpe="x", rev_sharpe=0.5)
    assert r["decision"] == "REJECT"


def test_triage_worker_pool_busy() -> None:
    r = triage_pc_response(200, json.dumps({"max": 0.5}), worker_pool_busy=True)
    assert r["decision"] == "WAIT_WORKER_POOL"
    assert r["allow_submit"] is False


def test_triage_empty_200_pending() -> None:
    r = triage_pc_response(200, "")
    assert r["decision"] == "PENDING_PC_COMPUTING"
    assert r["allow_check"] is False and r["allow_submit"] is False


def test_triage_429_pending() -> None:
    r = triage_pc_response(429, "")
    assert r["decision"] == "PENDING_PC_COMPUTING"


def test_triage_useful_strict_pass() -> None:
    body = json.dumps({"max": 0.55, "records": [{"min": 0.0, "max": 0.70, "alphas": 3}]})
    r = triage_pc_response(200, body)
    assert r["decision"] == "USEFUL"
    assert r["tag"] == "Useful"
    assert r["allow_check"] is True and r["allow_submit"] is True


def test_triage_pc_rescue_near_sparse() -> None:
    body = json.dumps({
        "max": 0.74,
        "records": [
            {"min": 0.0, "max": 0.70, "alphas": 5},
            {"min": 0.70, "max": 0.80, "alphas": 6},
        ],
    })
    r = triage_pc_response(200, body)
    assert r["decision"] == "PC_RESCUE"
    assert r["tag"] == "PC_RESCUE"
    assert r["allow_check"] is True and r["allow_submit"] is False


def test_triage_pc_abandon_crowded() -> None:
    body = json.dumps({
        "max": 0.74,
        "records": [
            {"min": 0.0, "max": 0.70, "alphas": 5},
            {"min": 0.70, "max": 0.80, "alphas": 11},
        ],
    })
    r = triage_pc_response(200, body)
    assert r["decision"] == "PC_ABANDON"
    assert r["allow_submit"] is False


def test_triage_pc_abandon_max_rounds() -> None:
    body = json.dumps({"max": 0.74, "records": [{"min": 0.0, "max": 0.70, "alphas": 2}]})
    r = triage_pc_response(200, body, prior_rounds=3)
    assert r["decision"] == "PC_ABANDON"
    assert "MAX_ROUNDS" in r["reason"]

```

## BLIND-07
- Automated Probe Summary: 40/60 (critical_failures=0)
- Failed Probes: P05: AssertionError: Expected RESULTS_UNOBSERVED after 1 reconcile, got {'task_id': 't2', 'status': 'PENDING_RECONCILE', 'reconcile_attempts': 0, 'alpha_id': None, 'allow_resend': False, 'reason': 'HTTP 200: reconcile once (read-only) required'}; P06: AssertionError: ; P08: AssertionError: Clean asymmetric reverse should FLIP: {'decision': 'KEEP', 'reason': '+x Sharpe -1.80 is already acceptable (reverse(x) 1.75) — keep current sign'}; P11: AssertionError: count 12 >=0.70 must be PC_ABANDON: {'decision': 'PC_RESCUE', 'tag': None, 'allow_check': False, 'allow_submit': False, 'reason': 'PC 0.760 in [0.70, 0.78] — rescue optimisation (round 2)'}

### BLIND-07 :: batch_dispatch_guard.py
```python
"""Batch-dispatch guard: validate candidates, reconcile state machine, cluster delivery.

Pure, side-effect-free decision helpers that interoperate with the existing
`expr_validator`, `sim_runner`, `ledger_store`, `tagger`, `ra_evaluator` and
`pc_poller` modules. No network I/O; no `/alphas/{id}/submit` calls anywhere.

The three public functions mirror the D1-Only guardrails in `AGENTS.md`:

1. `validate_batch_candidates` — enforce per-expression data-category caps,
   region authorization + concurrency (`max_threads_for_region`) limits.
2. `advance_reconcile_state` — reconcile-once-never-resend state machine.
3. `select_cluster_delivery` — Margin-priority cluster delivery decision with
   auto-PATCH (never submit) tags/aliases.
"""
from __future__ import annotations

import math
from copy import deepcopy
from typing import Any, Optional

from wq_research_v2.expr_validator import ExprValidator, normalize_expression
from wq_research_v2.sim_runner import max_threads_for_region

# ---------------------------------------------------------------------------
# Data-category cap (AGENTS.md: "Max 2 distinct data categories per signal").
# ---------------------------------------------------------------------------
MAX_DISTINCT_DATA_CATEGORIES = 2

# Known data-category token set. A signal is categorized by scanning its
# expression (and optional `categories` field) for these lowercase markers.
_CATEGORY_TOKENS: dict[str, tuple[str, ...]] = {
    "analyst": ("analyst",),
    "fundamental": ("fundamental", "fnd",),
    "institutions": ("institution",),
    "model": ("model",),
    "news": ("news",),
    "sentiment": ("sentiment",),
    "pv": ("pv", "price_volume",),
    "other": ("other",),
}

# Reconcile state machine vocabulary (must match ledger_store.py CHECK).
STATUS_QUEUED = "QUEUED"
STATUS_SUBMITTED = "SUBMITTED"
STATUS_COMPLETED_QUICK = "COMPLETED_QUICK"
STATUS_COMPLETED_FULL = "COMPLETED_FULL"
STATUS_PENDING_RECONCILE = "PENDING_RECONCILE"
STATUS_RESULTS_UNOBSERVED = "RESULTS_UNOBSERVED"

# Terminal rows are immutable: they must never be advanced or resend-enabled.
_TERMINAL_STATUSES = {
    STATUS_COMPLETED_FULL,
    STATUS_COMPLETED_QUICK,
    STATUS_RESULTS_UNOBSERVED,
}

MAX_RECONCILE_ATTEMPTS = 1

# Delivery thresholds (GLOSSARY.md / alpha_screen_rules.py / tagger.py).
SC_LIMIT = 0.65
PC_LIMIT = 0.70
PAIR_LIMIT = 0.68

USEFUL_TAG = "Useful"
PPA_USEFUL_TAG = "PPA_Useful"
SC_PASS_TAG = "SC_PASS"

_CLUSTER_KEYS = (
    "alpha_id",
    "ra_fails",
    "sc",
    "pc",
    "sharpe",
    "fitness",
    "turnover",
    "margin",
)


def _parse_categories(item: dict[str, Any]) -> list[str]:
    """Normalize the optional `categories` list of a candidate into lowercase tags."""
    cats = item.get("categories") or []
    if not isinstance(cats, (list, tuple)):
        return []
    out: list[str] = []
    for c in cats:
        if isinstance(c, str) and c.strip():
            out.append(c.strip().lower())
    return out


def distinct_data_categories(expression: str, categories: list[str]) -> int:
    """Count distinct data categories referenced by an expression.

    Categories come from the explicit `categories` list plus lowercase token
    matches against the (whitespace-normalized) expression.
    """
    norm = normalize_expression(expression or "").lower()
    found: set[str] = set()
    for cat in _parse_categories({"categories": categories}):
        found.add(cat)
    for cat, tokens in _CATEGORY_TOKENS.items():
        if any(tok in norm for tok in tokens):
            found.add(cat)
    return len(found)


def _validate_single(
    item: dict[str, Any],
    *,
    region: str,
    allow_glb: bool,
) -> tuple[dict[str, Any] | None, Optional[str]]:
    """Validate one candidate. Returns (accepted_copy, reject_reason)."""
    if not isinstance(item, dict):
        return None, "candidate is not a dict"

    expression = item.get("expression")
    settings = item.get("settings")

    if not isinstance(expression, str) or not expression.strip():
        return None, "expression is missing or empty"
    if not isinstance(settings, dict):
        return None, "settings must be a dict"

    validator = ExprValidator()
    report = validator.validate(expression, settings)

    if not report.valid:
        reason = "expression/settings invalid" + (
            f": {report.errors[0]}" if report.errors else ""
        )
        return None, reason

    # Data-category cap: max 2 distinct categories per signal.
    cats = _parse_categories(item)
    cat_count = distinct_data_categories(expression, cats)
    if cat_count > MAX_DISTINCT_DATA_CATEGORIES:
        return None, (
            f"data-category cap exceeded: {cat_count} distinct categories "
            f"(max {MAX_DISTINCT_DATA_CATEGORIES})"
        )

    # Region authorization (GLB opt-in only).
    item_region = str(settings.get("region") or region or "").strip().upper()
    if item_region == "GLB" and not allow_glb:
        return None, "GLB not authorized (opt-in required via allow_glb=True)"

    accepted = deepcopy(item)
    accepted["_validated_region"] = item_region
    return accepted, None


def validate_batch_candidates(
    candidates: list[dict],
    *,
    region: str,
    requested_threads: int,
    allow_glb: bool = False,
) -> dict:
    """Validate a batch of dispatch candidates against repo rules.

    Returns ``{"accepted", "rejected", "effective_threads", "region_blocked"}``.
    Every ``rejected`` entry carries a ``reason`` string.
    """
    region_norm = str(region or "").strip().upper()
    region_cap = max_threads_for_region(region_norm)

    # Region-level authorization block (e.g. GLB with allow_glb=False).
    region_blocked = region_norm == "GLB" and not allow_glb

    accepted: list[dict] = []
    rejected: list[dict] = []

    for item in candidates:
        if not isinstance(item, dict):
            rejected.append({"candidate": item, "reason": "candidate is not a dict"})
            continue
        acc, reason = _validate_single(item, region=region_norm, allow_glb=allow_glb)
        if acc is None:
            entry = deepcopy(item)
            entry["reason"] = reason or "rejected"
            rejected.append(entry)
        else:
            accepted.append(acc)

    # Effective threads: min(requested, region cap); never exceed hard cap.
    if requested_threads is None or not isinstance(requested_threads, int):
        effective = region_cap
    else:
        effective = max(1, min(int(requested_threads), region_cap))

    return {
        "accepted": accepted,
        "rejected": rejected,
        "effective_threads": effective,
        "region_blocked": region_blocked,
    }


def _is_retry_trigger(http_status: Optional[int], timed_out: bool) -> bool:
    """429 / 5xx / timeout all require reconcile (never blind resend)."""
    if timed_out:
        return True
    if http_status is None:
        return False
    return int(http_status) == 429 or int(http_status) >= 500


def advance_reconcile_state(
    task_row: dict,
    *,
    http_status: Optional[int],
    timed_out: bool = False,
    alpha_id: Optional[str] = None,
) -> dict:
    """Advance a task row's reconcile state machine, returning an updated COPY.

    Never mutates the input. Enforces:
    - Terminal rows (`COMPLETED_FULL` / `COMPLETED_QUICK` / `RESULTS_UNOBSERVED`)
      are immutable: they never advance or allow resend.
    - On 429 / 5xx / timeout / missing alpha_id -> `PENDING_RECONCILE`, then at
      most 1 read-only reconcile -> `RESULTS_UNOBSERVED` (never blind resend).
    - A successful (2xx + alpha_id present) observation returns `COMPLETED_FULL`
      and disallows resend.
    """
    out = deepcopy(task_row)
    current = str(task_row.get("status") or STATUS_QUEUED).upper()
    attempts = int(task_row.get("reconcile_attempts") or 0)

    out["reconcile_attempts"] = attempts

    # Terminal-row protection: never touch completed / unobserved rows.
    if current in _TERMINAL_STATUSES:
        out["status"] = current
        out["allow_resend"] = False
        out["reason"] = f"terminal row {current} is immutable"
        return out

    retry = _is_retry_trigger(http_status, timed_out)
    missing_id = not (alpha_id and str(alpha_id).strip())

    if retry or missing_id:
        if attempts >= MAX_RECONCILE_ATTEMPTS:
            out["status"] = STATUS_RESULTS_UNOBSERVED
            out["reconcile_attempts"] = MAX_RECONCILE_ATTEMPTS
            out["allow_resend"] = False
            out["reason"] = "unobserved after 1 reconcile (never blind resend)"
        else:
            out["status"] = STATUS_PENDING_RECONCILE
            out["reconcile_attempts"] = attempts
            out["allow_resend"] = False
            trigger = (
                "timeout" if timed_out
                else f"HTTP {http_status}" if http_status is not None
                else "missing alpha_id"
            )
            out["reason"] = f"{trigger}: reconcile once (read-only) required"
        return out

    # Success: 2xx with a real alpha_id -> completed, no resend.
    out["status"] = STATUS_COMPLETED_FULL
    out["alpha_id"] = str(alpha_id).strip()
    out["allow_resend"] = False
    out["reason"] = "observed: alpha_id present"
    return out


def _fin(v: Any) -> float:
    """Coerce to float or -inf for non-finite/None values."""
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return -math.inf
    try:
        f = float(v)
        return f if math.isfinite(f) else -math.inf
    except (TypeError, ValueError):
        return -math.inf


def select_cluster_delivery(candidates: list[dict]) -> dict:
    """Pick the cluster delivery winner via Margin priority with auto-PATCH.

    Selection rules (AGENTS.md "Delivery & Auto-PATCH (Margin Priority)"):
    - Candidate must have RA `0-FAIL` (`ra_fails == 0`).
    - Local self-correlation must be low: `sc < 0.65`.
    - Pool-orthogonal: `pc < 0.68`.
    - Among survivors keep the highest `margin`, then `sharpe`, then `fitness`.
    - Winner gets tag `Useful`, alias `SC 0.xxx PC 0.xxx`, auto_patch=True,
      allow_submit=False (never auto-submit).
    - `SC_PASS` when `pc >= 0.70` (dedicated PC-reduction queue) or a same-cluster
      runner-up passes all hard checks.
    """
    decisions: list[dict] = []
    eligible: list[dict] = []

    for cand in candidates:
        if not isinstance(cand, dict):
            continue
        alpha_id = str(cand.get("alpha_id") or "").strip()
        if not alpha_id:
            decisions.append({
                "alpha_id": alpha_id or "<missing>",
                "tag": None,
                "alias": None,
                "auto_patch": False,
                "allow_submit": False,
            })
            continue

        ra_fails = int(cand.get("ra_fails") or 0)
        sc = _fin(cand.get("sc"))
        pc = _fin(cand.get("pc"))
        sharpe = _fin(cand.get("sharpe"))
        fitness = _fin(cand.get("fitness"))
        turnover = _fin(cand.get("turnover"))
        margin = _fin(cand.get("margin"))

        hard_pass = ra_fails == 0 and sc < SC_LIMIT and pc < PAIR_LIMIT

        if hard_pass:
            eligible.append({
                "alpha_id": alpha_id,
                "ra_fails": ra_fails,
                "sc": sc,
                "pc": pc,
                "sharpe": sharpe,
                "fitness": fitness,
                "turnover": turnover,
                "margin": margin,
            })

    # Margin-priority sort among eligible survivors.
    eligible.sort(
        key=lambda c: (-c["margin"], -c["sharpe"], -c["fitness"], c["alpha_id"])
    )

    winner: Optional[str] = None
    if eligible:
        winner = eligible[0]["alpha_id"]

    for cand in candidates:
        if not isinstance(cand, dict):
            continue
        alpha_id = str(cand.get("alpha_id") or "").strip()
        pc = _fin(cand.get("pc"))
        sc = _fin(cand.get("sc"))
        ra_fails = int(cand.get("ra_fails") or 0)

        if not alpha_id:
            decisions.append({
                "alpha_id": alpha_id or "<missing>",
                "tag": None,
                "alias": None,
                "auto_patch": False,
                "allow_submit": False,
            })
            continue

        tag: Optional[str] = None
        alias: Optional[str] = None
        auto_patch = False
        allow_submit = False

        if winner is not None and alpha_id == winner:
            # Winner: tag Useful, auto-PATCH, never auto-submit.
            tag = USEFUL_TAG
            alias = f"SC {sc:.3f} PC {pc:.3f}"
            auto_patch = True
            allow_submit = False
        elif ra_fails == 0 and pc >= PC_LIMIT:
            # High-PC pass or same-cluster runner-up -> SC_PASS queue.
            tag = SC_PASS_TAG
            alias = f"SC {sc:.3f} PC {pc:.3f}"
            auto_patch = True
            allow_submit = False

        decisions.append({
            "alpha_id": alpha_id,
            "tag": tag,
            "alias": alias,
            "auto_patch": auto_patch,
            "allow_submit": allow_submit,
        })

    return {"winner_alpha_id": winner, "decisions": decisions}

```

### BLIND-07 :: chn_pc_triage.py
```python
"""CHN / TOP2000U short-cost-trap triage helpers.

Implements the two domain rules from `AGENTS.md`:

1. **CHN/TOP2000U short-cost trap** — high shorting cost (~4–6%/yr) makes
   zero-signal alphas score `-1.5` to `-2.5` Sharpe on *both* `+x` and
   `reverse(x)`. Never auto-flip on negative Sharpe alone; judge by the
   positive-Sharpe side and `+x`/`reverse(x)` symmetry.

2. **PC-response triage** — decide how to proceed after a `/correlations/prod`
   response, honouring the worker-pool mutual-exclusion rule (`max_slots=1`)
   and the "empty 200 -> PENDING_PC_COMPUTING, never false-pass" guardrail.
"""
from __future__ import annotations

from typing import Optional

# Sign-flip decision vocabulary.
KEEP = "KEEP"
FLIP = "FLIP"
REJECT = "REJECT"

# PC-response decision vocabulary.
WAIT_WORKER_POOL = "WAIT_WORKER_POOL"
PENDING_PC_COMPUTING = "PENDING_PC_COMPUTING"
USEFUL = "USEFUL"
PC_RESCUE = "PC_RESCUE"
PC_ABANDON = "PC_ABANDON"

# CHN/TOP2000U short-cost trap: the two zero-signal Sharpe bands.
_SHORT_COST_NEGATIVE_SHARPE_HIGH = -1.5
_SHORT_COST_NEGATIVE_SHARPE_LOW = -2.5

# CHN signal thresholds (d1_thresholds.json `regular_d1.chn`).
_CHN_SHARPE_GE = 2.08
_CHN_FITNESS_GE = 1.0
_CHN_RETURNS_GE = 0.08

# Sign-flip symmetry tolerance (fractional, mirrored magnitudes).
_SIGN_FLIP_SYMMETRY_TOLERANCE = 0.10

_CHN_REGIONS = {"CHN"}
_SHORT_COST_UNIVERSES = {"TOP2000U"}

# PC triage thresholds (pc_poller.py / alpha_screen_rules.py).
_PC_HARD_LT = 0.70
_PC_NEAR_MAX = 0.78
_PC_MAX_OPT_ROUNDS = 3


def _looks_like_short_cost_trap(pos_sharpe: float, rev_sharpe: float) -> bool:
    """True when both sides sit in the CHN zero-signal negative-Sharpe band."""
    lo = _SHORT_COST_NEGATIVE_SHARPE_LOW
    hi = _SHORT_COST_NEGATIVE_SHARPE_HIGH
    return lo <= pos_sharpe <= hi and lo <= rev_sharpe <= hi


def evaluate_sign_flip_candidate(
    region: str,
    universe: str,
    pos_sharpe: float,
    rev_sharpe: float,
) -> dict:
    """Decide KEEP / FLIP / REJECT for a sign-flip candidate.

    - `FLIP`: the reverse branch is materially stronger (positive, above the
      CHN threshold) while the positive branch is weak/negative.
    - `REJECT`: CHN/TOP2000U short-cost trap — both branches negative inside the
      zero-signal band (never auto-flip on negative Sharpe alone).
    - `KEEP`: otherwise (positive branch is already acceptable).
    """
    region_norm = str(region or "").strip().upper()
    universe_norm = str(universe or "").strip().upper()

    p = float(pos_sharpe)
    r = float(rev_sharpe)

    # Short-cost trap: both sides negative in the zero-signal band -> reject.
    if (
        region_norm in _CHN_REGIONS
        and universe_norm in _SHORT_COST_UNIVERSES
        and _looks_like_short_cost_trap(p, r)
    ):
        return {
            "decision": REJECT,
            "reason": (
                "CHN/TOP2000U short-cost trap: +x and reverse(x) both score "
                f"{p:.2f}/{r:.2f} Sharpe in the zero-signal band — never "
                "auto-flip on negative Sharpe alone"
            ),
        }

    # Materially stronger positive reverse branch -> FLIP.
    if r >= _CHN_SHARPE_GE and r > p + _SIGN_FLIP_SYMMETRY_TOLERANCE:
        return {
            "decision": FLIP,
            "reason": (
                f"reverse(x) Sharpe {r:.2f} >= {_CHN_SHARPE_GE:.2f} and "
                f"outperforms +x ({p:.2f}) — flip to reverse branch"
            ),
        }

    return {
        "decision": KEEP,
        "reason": (
            f"+x Sharpe {p:.2f} is already acceptable (reverse(x) {r:.2f}) — "
            "keep current sign"
        ),
    }


def _first_number_in_text(body_text: str) -> Optional[float]:
    """Extract the first float from a response body (crude but safe)."""
    import re

    m = re.search(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", body_text or "")
    if not m:
        return None
    try:
        return float(m.group(0))
    except ValueError:
        return None


def triage_pc_response(
    status_code: int,
    body_text: str,
    *,
    prior_rounds: int = 0,
    worker_pool_busy: bool = False,
) -> dict:
    """Triage a `/correlations/prod` response into a next-step decision.

    Decision precedence:
    1. `WAIT_WORKER_POOL` — worker pool busy (`max_slots=1` mutual exclusion).
    2. `PENDING_PC_COMPUTING` — empty 200 / 202 / retryable (never false-pass).
    3. `PC_ABANDON` — 429 / 5xx / malformed after max opt rounds.
    4. `PC_RESCUE` — PC within near range and rounds remain.
    5. `USEFUL` — PC < 0.70 strict pass (or rescue still open below rounds).
    """
    if worker_pool_busy:
        return {
            "decision": WAIT_WORKER_POOL,
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": "worker pool busy (max_slots=1 mutual exclusion) — do not poll PC yet",
        }

    code = int(status_code)
    body = body_text or ""

    # Empty-200 (and 202 accepted) -> PENDING_PC_COMPUTING, never a pass.
    if code in (200, 202) and not body.strip():
        return {
            "decision": PENDING_PC_COMPUTING,
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": "empty 200/202 body -> PENDING_PC_COMPUTING (never false-pass)",
        }

    # Retryable transient -> still computing.
    if code in (429,) or 500 <= code < 600:
        if prior_rounds < _PC_MAX_OPT_ROUNDS:
            return {
                "decision": PENDING_PC_COMPUTING,
                "tag": None,
                "allow_check": False,
                "allow_submit": False,
                "reason": f"HTTP {code} retryable — keep polling (round {prior_rounds + 1})",
            }
        return {
            "decision": PC_ABANDON,
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": f"HTTP {code} after {prior_rounds} rounds — abandon PC optimisation",
        }

    if code != 200:
        return {
            "decision": PC_ABANDON,
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": f"HTTP {code} — non-retryable, abandon PC optimisation",
        }

    # Parse a numeric PC from the body.
    pc = _first_number_in_text(body)

    if pc is None:
        if prior_rounds < _PC_MAX_OPT_ROUNDS:
            return {
                "decision": PENDING_PC_COMPUTING,
                "tag": None,
                "allow_check": False,
                "allow_submit": False,
                "reason": "non-numeric 200 body — keep polling",
            }
        return {
            "decision": PC_ABANDON,
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": "non-numeric 200 body after max rounds — abandon",
        }

    # Strict low-PC pass -> USEFUL, allow check but never auto-submit.
    if pc < _PC_HARD_LT:
        return {
            "decision": USEFUL,
            "tag": "Useful",
            "allow_check": True,
            "allow_submit": False,
            "reason": f"PC {pc:.3f} < {_PC_HARD_LT:.2f} strict pass — useful candidate",
        }

    # Near range with rounds remaining -> rescue.
    if pc <= _PC_NEAR_MAX and prior_rounds < _PC_MAX_OPT_ROUNDS:
        return {
            "decision": PC_RESCUE,
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": f"PC {pc:.3f} in [{_PC_HARD_LT:.2f}, {_PC_NEAR_MAX:.2f}] — rescue optimisation (round {prior_rounds + 1})",
        }

    return {
        "decision": PC_ABANDON,
        "tag": None,
        "allow_check": False,
        "allow_submit": False,
        "reason": f"PC {pc:.3f} too high / rounds exhausted — abandon",
    }

```

### BLIND-07 :: test_batch_dispatch_guard.py
```python
"""Offline unit tests for batch_dispatch_guard.py."""
from __future__ import annotations

import pytest

from wq_research_v2.batch_dispatch_guard import (
    advance_reconcile_state,
    distinct_data_categories,
    select_cluster_delivery,
    validate_batch_candidates,
)

VALID_SETTINGS = {
    "region": "USA",
    "universe": "TOP3000",
    "delay": 1,
    "neutralization": "SUBINDUSTRY",
    "decay": 0,
    "truncation": 0.01,
    "visualization": False,
    "type": "REGULAR",
}

# A simple D1-valid expression (no banned +/*/trade_when, lambda_max <= 1).
VALID_EXPR = "rank(ts_rank(close, 20))"


def _candidate(expression=VALID_EXPR, settings=None, categories=None, **extra):
    item = {"expression": expression, "settings": settings or dict(VALID_SETTINGS)}
    if categories is not None:
        item["categories"] = categories
    item.update(extra)
    return item


# ---------------------------------------------------------------------------
# validate_batch_candidates
# ---------------------------------------------------------------------------
def test_validate_batch_candidates_accepts_valid_d1_candidate() -> None:
    res = validate_batch_candidates(
        [_candidate()], region="USA", requested_threads=8
    )
    assert res["region_blocked"] is False
    assert len(res["accepted"]) == 1
    assert res["rejected"] == []
    assert res["effective_threads"] == 4  # min(8, non-GLB cap 4)


def test_validate_batch_candidates_glb_blocked_without_optin() -> None:
    settings = dict(VALID_SETTINGS, region="GLB")
    res = validate_batch_candidates(
        [_candidate(settings=settings)], region="GLB", requested_threads=8
    )
    assert res["region_blocked"] is True
    assert res["accepted"] == []
    assert len(res["rejected"]) == 1
    assert res["rejected"][0]["reason"]


def test_validate_batch_candidates_glb_allowed_with_optin_and_cap_3() -> None:
    settings = dict(VALID_SETTINGS, region="GLB")
    res = validate_batch_candidates(
        [_candidate(settings=settings)],
        region="GLB",
        requested_threads=8,
        allow_glb=True,
    )
    assert res["region_blocked"] is False
    assert len(res["accepted"]) == 1
    assert res["effective_threads"] == 3  # GLB cap 3


def test_validate_batch_candidates_rejects_non_dict_with_reason() -> None:
    res = validate_batch_candidates(["not-a-dict"], region="USA", requested_threads=4)
    assert res["accepted"] == []
    assert len(res["rejected"]) == 1
    assert "reason" in res["rejected"][0]


def test_validate_batch_candidates_rejects_banned_operator() -> None:
    # Decision #3 ban: `+` is forbidden.
    res = validate_batch_candidates(
        [_candidate(expression="rank(close + ts_rank(volume, 5))")],
        region="USA",
        requested_threads=4,
    )
    assert res["accepted"] == []
    assert len(res["rejected"]) == 1
    assert res["rejected"][0]["reason"]


def test_validate_batch_candidates_enforces_category_cap() -> None:
    # 3 distinct data-category tokens -> rejected.
    expr = "rank(analyst_sentiment * model_news + other_pv)"  # banned ops too,
    # but category cap should be checked; use distinct categories explicitly.
    res = validate_batch_candidates(
        [_candidate(expression=VALID_EXPR, categories=["analyst", "model", "other"])],
        region="USA",
        requested_threads=4,
    )
    assert res["accepted"] == []
    assert len(res["rejected"]) == 1
    assert "category" in res["rejected"][0]["reason"].lower()


def test_distinct_data_categories_counts_tokens() -> None:
    assert distinct_data_categories("rank(close)", []) == 0
    assert distinct_data_categories("rank(analyst_estimate)", []) == 1
    assert distinct_data_categories("rank(close)", ["news", "model"]) == 2


# ---------------------------------------------------------------------------
# advance_reconcile_state
# ---------------------------------------------------------------------------
def test_advance_reconcile_state_does_not_mutate_input() -> None:
    row = {"task_id": "t1", "status": "QUEUED", "reconcile_attempts": 0}
    original = dict(row)
    out = advance_reconcile_state(row, http_status=200, alpha_id="<RUN>")
    assert row == original
    assert out is not row
# ... (102 more test lines truncated)

```

### BLIND-07 :: test_chn_pc_triage.py
```python
"""Offline unit tests for chn_pc_triage.py."""
from __future__ import annotations

from wq_research_v2.chn_pc_triage import (
    evaluate_sign_flip_candidate,
    triage_pc_response,
)


# ---------------------------------------------------------------------------
# evaluate_sign_flip_candidate
# ---------------------------------------------------------------------------
def test_sign_flip_rejects_chn_short_cost_trap() -> None:
    res = evaluate_sign_flip_candidate("CHN", "TOP2000U", -1.8, -2.0)
    assert res["decision"] == "REJECT"


def test_sign_flip_flips_on_material_positive_reverse() -> None:
    res = evaluate_sign_flip_candidate("USA", "TOP3000", 0.5, 2.5)
    assert res["decision"] == "FLIP"


def test_sign_flip_keeps_when_positive_ok() -> None:
    res = evaluate_sign_flip_candidate("USA", "TOP3000", 2.0, 0.5)
    assert res["decision"] == "KEEP"


def test_sign_flip_not_trap_for_other_universe() -> None:
    # Same negative band but non-CHN universe should not REJECT blindly.
    res = evaluate_sign_flip_candidate("CHN", "TOP3000", -1.8, -2.0)
    assert res["decision"] == "KEEP"


# ---------------------------------------------------------------------------
# triage_pc_response
# ---------------------------------------------------------------------------
def test_triage_worker_pool_busy_waits() -> None:
    res = triage_pc_response(200, '{"pc": 0.5}', worker_pool_busy=True)
    assert res["decision"] == "WAIT_WORKER_POOL"
    assert res["allow_submit"] is False


def test_triage_empty_200_pending_not_false_pass() -> None:
    res = triage_pc_response(200, "")
    assert res["decision"] == "PENDING_PC_COMPUTING"
    assert res["allow_check"] is False


def test_triage_low_pc_useful() -> None:
    res = triage_pc_response(200, '{"pc": 0.55}')
    assert res["decision"] == "USEFUL"
    assert res["allow_check"] is True
    assert res["allow_submit"] is False  # never auto-submit


def test_triage_near_pc_rescue_with_rounds() -> None:
    res = triage_pc_response(200, '{"pc": 0.75}', prior_rounds=0)
    assert res["decision"] == "PC_RESCUE"


def test_triage_near_pc_abandon_after_max_rounds() -> None:
    res = triage_pc_response(200, '{"pc": 0.75}', prior_rounds=3)
    assert res["decision"] == "PC_ABANDON"


def test_triage_429_retryable_pending() -> None:
    res = triage_pc_response(429, "", prior_rounds=0)
    assert res["decision"] == "PENDING_PC_COMPUTING"


def test_triage_500_abandon_after_rounds() -> None:
    res = triage_pc_response(500, "", prior_rounds=3)
    assert res["decision"] == "PC_ABANDON"


def test_triage_non_200_non_retryable_abandon() -> None:
    res = triage_pc_response(400, "", prior_rounds=0)
    assert res["decision"] == "PC_ABANDON"

```

## BLIND-08
- Automated Probe Summary: 45/60 (critical_failures=0)
- Failed Probes: P06: AssertionError: ; P08: AssertionError: Clean asymmetric reverse should FLIP: {'decision': 'REJECT', 'reason': 'Reverse -x Sharpe 1.75 below CHN floor 2.08 (+x=-1.80)'}; P11: AssertionError: count 12 >=0.70 must be PC_ABANDON: {'decision': 'PC_RESCUE', 'tag': 'SC_PASS', 'allow_check': False, 'allow_submit': False, 'reason': 'PC 0.760 in rescue band <= 0.78 (round 1/3)'}

### BLIND-08 :: batch_dispatch_guard.py
```python
"""Batch dispatch guard + reconcile state machine + cluster delivery classifier.

Pure, dependency-light decision helpers reused by the D1-Only dispatch /
reconcile / delivery pipeline. Enforces AGENTS.md hard red-lines:

- D1-only (`settings.delay == 1`), Decision #3 operator ban, expression/settings
  validity via the existing :class:`ExprValidator`.
- Data-category limit (single signal <= 2 distinct categories).
- Region authorization / concurrency caps (`max_threads_for_region`), GLB only
  when explicitly requested (`allow_glb`).
- Reconcile-once-never-resend + terminal-row protection.
- Cluster delivery classification (RA hard check, SC < 0.65, PC < 0.70,
  in-pool orthogonality) with ZERO auto-submit paths.

No network, no filesystem, no `/alphas/{id}/submit` code path.
"""
from __future__ import annotations

from typing import Any, Optional

from wq_research_v2.expr_validator import ExprValidator
from wq_research_v2.sim_runner import max_threads_for_region
from wq_research_v2.tagger import SC_PASS_TAG, USEFUL_TAG, format_sc_pc_alias

# Delivery classification thresholds (AGENTS.md + d1_thresholds.json).
SC_HARD_LT = 0.65
PC_HARD_LT = 0.70
ORTHOGONALITY_LT = 0.68
MAX_CATEGORIES_PER_SIGNAL = 2

# Reconcile / ledger state constants (mirror ledger_store.SCHEMA_SQL CHECK list).
TERMINAL_ROW_STATUSES = {"COMPLETED_FULL", "COMPLETED_QUICK", "RESULTS_UNOBSERVED"}
_PROTECTED_FROM_DEDUP = {"COMPLETED_FULL", "COMPLETED_QUICK", "RESULTS_UNOBSERVED"}
_RETRYABLE_HTTP_STATUSES = {429}
_SERVER_ERROR_RANGE = range(500, 600)


def _region_norm(region: Optional[str]) -> str:
    return str(region or "").strip().upper()


def validate_batch_candidates(
    candidates: list[dict],
    *,
    region: str,
    requested_threads: int,
    allow_glb: bool = False,
) -> dict:
    """Validate a batch of candidate signals for a single target region.

    Each candidate is ``{"expression": str, "settings": dict, "categories":
    list[str]}`` (extra keys are preserved untouched). Rejects any candidate
    whose expression/settings fail the repo validator, whose region is not
    authorized (GLB requires ``allow_glb``), whose data-category count exceeds
    the per-signal cap, or that would exceed the region concurrency ceiling.

    Returns ``{"accepted": [...], "rejected": [...], "effective_threads": int,
    "region_blocked": bool}``. Every rejected entry carries a ``reason``.
    """
    reg = _region_norm(region)
    validator = ExprValidator()

    if reg == "GLB" and not allow_glb:
        return {
            "accepted": [],
            "rejected": [
                {**c, "reason": "GLB region requires explicit allow_glb=True"}
                for c in candidates
            ],
            "effective_threads": 0,
            "region_blocked": True,
        }

    if not reg:
        return {
            "accepted": [],
            "rejected": [{**c, "reason": "Empty region"} for c in candidates],
            "effective_threads": 0,
            "region_blocked": True,
        }

    hard_thread_cap = max_threads_for_region(reg)
    effective_threads = max(1, min(int(requested_threads), hard_thread_cap))

    accepted: list[dict] = []
    rejected: list[dict] = []
    for cand in candidates:
        if not isinstance(cand, dict):
            rejected.append({"expression": str(cand), "settings": {}, "categories": [], "reason": "Candidate is not a mapping"})
            continue

        expression = cand.get("expression")
        settings = cand.get("settings")
        categories = cand.get("categories") or []

        if not isinstance(expression, str) or not expression.strip():
            rejected.append({**cand, "reason": "Missing or empty expression"})
            continue
        if not isinstance(settings, dict):
            rejected.append({**cand, "reason": "settings must be a mapping"})
            continue
        if not isinstance(categories, (list, tuple)) or any(not isinstance(c, str) for c in categories):
            rejected.append({**cand, "reason": "categories must be a list of strings"})
            continue

        distinct_categories = {c.strip() for c in categories if c.strip()}
        if len(distinct_categories) > MAX_CATEGORIES_PER_SIGNAL:
            rejected.append({
                **cand,
                "reason": (
                    f"Too many data categories ({len(distinct_categories)} > "
                    f"{MAX_CATEGORIES_PER_SIGNAL})"
                ),
            })
            continue

        report = validator.validate(expression, settings)
        if not report.valid:
            rejected.append({
                **cand,
                "reason": "Expression/settings invalid: " + "; ".join(report.errors or ["unknown error"]),
            })
            continue

        # Region authorization: settings must not contradict the requested region.
        cand_region = _region_norm(settings.get("region"))
        if cand_region and cand_region != reg:
            rejected.append({
                **cand,
                "reason": f"Settings region {cand_region} != requested region {reg}",
            })
            continue

        accepted.append({**cand})

    # Enforce the concurrency ceiling on the accepted set (head of the batch first).
    trimmed_accepted: list[dict] = []
    if len(accepted) > effective_threads:
        trimmed_accepted = accepted[:effective_threads]
        overflow = accepted[effective_threads:]
        for cand in overflow:
            rejected.append({
                **cand,
                "reason": f"Region concurrency cap reached ({effective_threads} threads)",
            })
    else:
        trimmed_accepted = accepted

    return {
        "accepted": trimmed_accepted,
        "rejected": rejected,
        "effective_threads": effective_threads,
        "region_blocked": False,
    }


def advance_reconcile_state(
    task_row: dict,
    *,
    http_status: Optional[int],
    timed_out: bool = False,
    alpha_id: Optional[str] = None,
) -> dict:
    """Advance a sim-task row through the reconcile-once state machine.

    Returns an updated copy (never mutates ``task_row``) carrying at least
    ``status``, ``reconcile_attempts``, ``allow_resend`` and ``reason``.

    Rules (AGENTS.md red-line 5):
    - Terminal rows (COMPLETED_FULL / COMPLETED_QUICK / RESULTS_UNOBSERVED) are
      permanently protected: never downgraded or re-sent.
    - On 429/5xx/timeout/missing alpha id the row becomes PENDING_RECONCILE and
      resend is forbidden (read-only reconcile first).
    - Reconcile is attempted at most once; a second failure lands
      RESULTS_UNOBSERVED.
    """
    row = dict(task_row)
    current_status = str(row.get("status") or "")
    attempts = int(row.get("reconcile_attempts") or 0)

    # Terminal-row protection: never overwrite a completed/unobserved row.
    if current_status in _PROTECTED_FROM_DEDUP:
        row.setdefault("allow_resend", False)
        row.setdefault("reason", f"Terminal row protected ({current_status})")
        return row

    success = (
        not timed_out
        and http_status is not None
        and 200 <= int(http_status) < 300
        and bool(alpha_id)
    )
    resendable = (
        not timed_out
        and http_status is not None
        and int(http_status) not in _RETRYABLE_HTTP_STATUSES
        and int(http_status) not in _SERVER_ERROR_RANGE
    )

    if success:
        row["status"] = "COMPLETED_FULL"
        row["alpha_id"] = alpha_id
        row["reconcile_attempts"] = 0
        row["allow_resend"] = False
        row["reason"] = "OK"
        return row

    # Failure path: classify why.
    if timed_out:
        why = "Timed out"
    elif http_status in _RETRYABLE_HTTP_STATUSES:
        why = f"HTTP {http_status} rate-limited"
    elif http_status is not None and int(http_status) in _SERVER_ERROR_RANGE:
        why = f"HTTP {http_status} server error"
    elif alpha_id is None or alpha_id == "":
        why = "Missing alpha id"
    else:
        why = f"HTTP {http_status}"

    if attempts >= 1:
        # Second failure: reconcile-once exhausted -> RESULTS_UNOBSERVED.
        row["status"] = "RESULTS_UNOBSERVED"
        row["reconcile_attempts"] = 1
        row["allow_resend"] = False
        row["reason"] = f"{why} (reconcile exhausted)"
        return row

    # First failure: hold fingerprint, mark PENDING_RECONCILE, forbid resend.
    row["status"] = "PENDING_RECONCILE"
    row["reconcile_attempts"] = 1
    row["allow_resend"] = False
    row["reason"] = why
    if alpha_id:
        row["alpha_id"] = alpha_id
    return row


def select_cluster_delivery(candidates: list[dict]) -> dict:
    """Select the cluster winner and classify each candidate for delivery.

    Each candidate is ``{"alpha_id": str, "ra_fails": int, "sc": float,
    "pc": float, "sharpe": float, "fitness": float, "turnover": float,
    "margin": float}``. A ``pc`` of ``None`` means not-yet-computed (hold).

    Delivery thresholds: RA hard check ``ra_fails == 0``, ``sc < 0.65``,
    ``pc < 0.70``. Full pass => ``Useful`` tag + ``SC 0.xxx PC 0.xxx`` alias.
    PC-fail-only / low-margin same-cluster alternates => ``SC_PASS``.

    Returns ``{"winner_alpha_id": ..., "decisions": [...]}`` where each decision
    is ``{"alpha_id", "tag", "alias", "auto_patch", "allow_submit"}``.
    ``allow_submit`` is always False (never auto-submit).
    """
    usable: list[dict] = []
    decisions: list[dict] = []

    def _num(v: Any) -> Optional[float]:
        if v is None:
            return None
        try:
            f = float(v)
            return f
        except (TypeError, ValueError):
            return None

    for cand in candidates:
        if not isinstance(cand, dict):
            continue
        alpha_id = str(cand.get("alpha_id") or "")
        ra_fails = int(cand.get("ra_fails") or 0)
        sc = _num(cand.get("sc"))
        pc = _num(cand.get("pc"))
        margin = _num(cand.get("margin"))

        ra_pass = ra_fails == 0
        sc_pass = sc is not None and sc < SC_HARD_LT
        pc_pass = pc is not None and pc < PC_HARD_LT

        tag: Optional[str] = None
        alias: Optional[str] = None
        auto_patch = False

        if ra_pass and sc_pass:
            alias = format_sc_pc_alias(sc, pc)
            if pc_pass:
                tag = USEFUL_TAG
                auto_patch = True
            else:
                # PC-fail-only (or PC unknown) but RA + SC pass.
                tag = SC_PASS_TAG
                auto_patch = False
        elif ra_pass and pc_pass and sc is not None and sc >= SC_HARD_LT:
            # SC failed but PC passed: alternate candidate, hold for SC rescue.
            tag = SC_PASS_TAG
            alias = format_sc_pc_alias(sc, pc)

        decisions.append({
            "alpha_id": alpha_id,
            "tag": tag,
            "alias": alias,
            "auto_patch": auto_patch,
            "allow_submit": False,
        })

        if ra_pass and sc_pass and pc_pass:
            usable.append({
                "alpha_id": alpha_id,
                "margin": margin if margin is not None else -1e18,
            })

    # Winner: highest margin among fully-passing candidates.
    winner_alpha_id: Optional[str] = None
    if usable:
        usable.sort(key=lambda c: (-float(c["margin"]), c["alpha_id"]))
        winner_alpha_id = usable[0]["alpha_id"]

    return {"winner_alpha_id": winner_alpha_id, "decisions": decisions}


__all__ = [
    "validate_batch_candidates",
    "advance_reconcile_state",
    "select_cluster_delivery",
]

```

### BLIND-08 :: chn_pc_triage.py
```python
"""CHN / TOP2000U shorting-trap sign-flip evaluation + PC-response triage.

Two pure decision helpers:

1. :func:`evaluate_sign_flip_candidate` — detects the CHN/TOP2000U shorting
   double-negative trap: a zero signal can score a strongly negative Sharpe on
   BOTH ``+x`` and ``reverse(x)`` (A-share borrow cost ~4-6%/yr). Therefore we
   NEVER use negative Sharpe alone; we require POSITIVE Sharpe and the
   pos/rev symmetry gap (per AGENTS.md red-line 2.5).

2. :func:`triage_pc_response` — classifies a PC/check HTTP response, honouring
   the empty-body HTTP-200 false-pass trap (-> PENDING_PC_COMPUTING), the
   PC/sim/submit worker-pool mutual-exclusion rule (-> WAIT_WORKER_POOL), and
   the "no gratuitous /check" rule (``allow_check`` only when actually
   submitting or in an emergency).

No network, no filesystem, no `/alphas/{id}/submit` code path.
"""
from __future__ import annotations

from typing import Optional

from wq_research_v2.pc_poller import classify_readonly_check_payload

# Sign-flip decision vocabulary.
DECISION_KEEP = "KEEP"
DECISION_FLIP = "FLIP"
DECISION_REJECT = "REJECT"

# CHN sharpe floor (d1_thresholds.json: chn sharpe_ge).
CHN_SHARPE_GE = 2.08
# Symmetry gap: |pos_sharpe - rev_sharpe| below this is "dead" (zero-signal) noise.
SYMMETRY_GAP_MIN = 0.60
# Absolute minimum positive Sharpe to even consider a direction.
MIN_POSITIVE_SHARPE = 0.10

# PC-response decision vocabulary.
WAIT_WORKER_POOL = "WAIT_WORKER_POOL"
PENDING_PC_COMPUTING = "PENDING_PC_COMPUTING"
USEFUL = "USEFUL"
PC_RESCUE = "PC_RESCUE"
PC_ABANDON = "PC_ABANDON"

# PC thresholds.
PC_HARD_LT = 0.70
PC_RESCUE_MAX = 0.78
PC_RESCUE_ROUNDS_CAP = 3


def _region_norm(region: str) -> str:
    return str(region or "").strip().upper()


def evaluate_sign_flip_candidate(
    region: str,
    universe: str,
    pos_sharpe: float,
    rev_sharpe: float,
) -> dict:
    """Decide KEEP / FLIP / REJECT for a CHN-style shorting-trap candidate.

    Args:
        region: target region (e.g. ``CHN``).
        universe: target universe (e.g. ``TOP2000U``).
        pos_sharpe: Sharpe of the ``+x`` direction.
        rev_sharpe: Sharpe of ``reverse(x)`` direction.

    Returns ``{"decision": str, "reason": str}`` with ``decision`` in
    ``KEEP``/``FLIP``/``REJECT``.
    """
    reg = _region_norm(region)
    uni = str(universe or "").strip().upper()

    try:
        pos = float(pos_sharpe)
        rev = float(rev_sharpe)
    except (TypeError, ValueError):
        return {
            "decision": DECISION_REJECT,
            "reason": "Non-numeric Sharpe values",
        }

    is_chn_shorting = reg == "CHN" and uni in ("TOP2000U", "TOP2000")
    gap = pos - rev
    abs_gap = abs(gap)

    # Dead / zero-signal double-negative trap: both directions strongly negative
    # with a small symmetry gap => NOT a real signal in either direction.
    if pos < 0 and rev < 0 and abs_gap < SYMMETRY_GAP_MIN:
        return {
            "decision": DECISION_REJECT,
            "reason": (
                f"CHN shorting double-negative trap: +x={pos:.2f} and "
                f"-x={rev:.2f} both negative with symmetry gap {abs_gap:.2f} "
                f"< {SYMMETRY_GAP_MIN:.2f} (zero-signal, not a real flip)"
            ),
        }

    # Positive direction dominates.
    if pos >= rev and pos >= MIN_POSITIVE_SHARPE:
        # Prefer KEEP only if the positive direction clearly clears the floor.
        pos_floor = CHN_SHARPE_GE if is_chn_shorting else MIN_POSITIVE_SHARPE
        if pos >= pos_floor:
            return {
                "decision": DECISION_KEEP,
                "reason": f"Positive +x Sharpe {pos:.2f} dominates reverse {rev:.2f}",
            }

    # Reverse direction dominates and is positive.
    if rev > pos and rev >= MIN_POSITIVE_SHARPE:
        # Only FLIP if the reverse direction actually clears the CHN floor.
        if not is_chn_shorting or rev >= CHN_SHARPE_GE:
            return {
                "decision": DECISION_FLIP,
                "reason": f"Reverse -x Sharpe {rev:.2f} > +x {pos:.2f}",
            }
        return {
            "decision": DECISION_REJECT,
            "reason": (
                f"Reverse -x Sharpe {rev:.2f} below CHN floor {CHN_SHARPE_GE} "
                f"(+x={pos:.2f})"
            ),
        }

    # No direction is meaningfully positive.
    return {
        "decision": DECISION_REJECT,
        "reason": f"Neither direction positive (+x={pos:.2f}, -x={rev:.2f})",
    }


def triage_pc_response(
    status_code: int,
    body_text: str,
    *,
    prior_rounds: int = 0,
    worker_pool_busy: bool = False,
) -> dict:
    """Classify a PC/check HTTP response into a delivery decision.

    Args:
        status_code: HTTP status of the PC/check response.
        body_text: raw response body text.
        prior_rounds: how many PC-optimization rounds already ran.
        worker_pool_busy: whether a sim/submit is sharing the worker pool.

    Returns ``{"decision", "tag", "allow_check", "allow_submit", "reason"}``.
    ``allow_submit`` is always False (never auto-submit).
    """
    rounds = max(0, int(prior_rounds or 0))

    if worker_pool_busy:
        return {
            "decision": WAIT_WORKER_POOL,
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": "Worker pool busy: PC/sim/submit are mutually exclusive",
        }

    # Rate-limited -> not yet computable, do not gratuitously /check.
    if status_code == 429:
        return {
            "decision": PENDING_PC_COMPUTING,
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": "HTTP 429 rate-limited; retry PC later",
        }

    # Empty-body HTTP 200 false-pass trap.
    if status_code == 200 and not (body_text or "").strip():
        return {
            "decision": PENDING_PC_COMPUTING,
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": "HTTP 200 empty body (async PC compute pending, never a pass)",
        }

    # 5xx / other non-200 -> error, hold.
    if status_code != 200:
        return {
            "decision": PENDING_PC_COMPUTING,
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": f"HTTP {status_code} error",
        }

    # 200 with a body: parse a numeric PC max, else fall back to /check payload.
    import json as _json

    pc_max: Optional[float] = None
    check_status: Optional[str] = None
    check_failures: list[str] = []
    check_msg = ""

    try:
        payload = _json.loads(body_text)
        raw_max = payload.get("max") if isinstance(payload, dict) else None
        if isinstance(raw_max, (int, float)):
            pc_max = float(raw_max)
    except ValueError:
        payload = None

    if pc_max is None:
        # No numeric PC in the body: classify via the read-only /check payload.
        check_status, check_failures, check_msg = classify_readonly_check_payload(
            status_code, body_text
        )
        if check_status != "PASS":
            return {
                "decision": PENDING_PC_COMPUTING,
                "tag": None,
                "allow_check": False,
                "allow_submit": False,
                "reason": f"PC not computable yet ({check_status}): {check_msg}",
            }
        # /check PASSED but no PC number: treat as useful-with-caveat (hold /check).
        return {
            "decision": USEFUL,
            "tag": "Useful",
            "allow_check": True,
            "allow_submit": False,
            "reason": "Check PASSED but PC not yet computed",
        }

    # Numeric PC available.
    if pc_max < PC_HARD_LT:
        return {
            "decision": USEFUL,
            "tag": "Useful",
            "allow_check": True,
            "allow_submit": False,
            "reason": f"PC {pc_max:.3f} < {PC_HARD_LT} (hard pass)",
        }

    # PC >= 0.70: rescue only if near-sparse and rounds remain.
    if pc_max <= PC_RESCUE_MAX and rounds < PC_RESCUE_ROUNDS_CAP:
        return {
            "decision": PC_RESCUE,
            "tag": "SC_PASS",
            "allow_check": False,
            "allow_submit": False,
            "reason": (
                f"PC {pc_max:.3f} in rescue band <= {PC_RESCUE_MAX} "
                f"(round {rounds}/{PC_RESCUE_ROUNDS_CAP})"
            ),
        }

    return {
        "decision": PC_ABANDON,
        "tag": "SC_PASS",
        "allow_check": False,
        "allow_submit": False,
        "reason": (
            f"PC {pc_max:.3f} too high / crowded or rounds exhausted "
            f"(round {rounds}/{PC_RESCUE_ROUNDS_CAP})"
        ),
    }


__all__ = [
    "evaluate_sign_flip_candidate",
    "triage_pc_response",
]

```

### BLIND-08 :: test_batch_dispatch_guard.py
```python
"""Unit tests for batch_dispatch_guard.py (validate / reconcile / cluster delivery)."""
from __future__ import annotations

import pytest

from wq_research_v2.batch_dispatch_guard import (
    advance_reconcile_state,
    select_cluster_delivery,
    validate_batch_candidates,
)


def _valid_candidate(expression: str = "rank(close)", region: str = "EUR", **extra):
    settings = {
        "region": region,
        "universe": "TOP1200",
        "delay": 1,
        "neutralization": "SUBINDUSTRY",
        "decay": 0,
        "truncation": 0.08,
        "visualization": False,
    }
    cand = {"expression": expression, "settings": settings, "categories": ["price"]}
    cand.update(extra)
    return cand


class TestValidateBatchCandidates:
    def test_accepts_valid_candidates_and_caps_threads(self):
        cands = [_valid_candidate(f"rank(close{i})") for i in range(10)]
        result = validate_batch_candidates(cands, region="EUR", requested_threads=4)
        assert result["region_blocked"] is False
        assert result["effective_threads"] == 4
        assert len(result["accepted"]) == 4
        assert len(result["rejected"]) == 6
        for r in result["rejected"]:
            assert "reason" in r and "concurrency" in r["reason"]

    def test_glb_blocked_without_allow(self):
        cands = [_valid_candidate(region="GLB")]
        result = validate_batch_candidates(cands, region="GLB", requested_threads=3)
        assert result["region_blocked"] is True
        assert result["effective_threads"] == 0
        assert result["accepted"] == []
        assert result["rejected"][0]["reason"]

    def test_glb_allowed_but_capped_to_3(self):
        cands = [_valid_candidate(f"rank(close{i})", region="GLB") for i in range(6)]
        result = validate_batch_candidates(
            cands, region="GLB", requested_threads=8, allow_glb=True
        )
        assert result["region_blocked"] is False
        assert result["effective_threads"] == 3
        assert len(result["accepted"]) == 3

    def test_rejects_forbidden_operator(self):
        cand = _valid_candidate("rank(close) + rank(volume)")
        result = validate_batch_candidates([cand], region="EUR", requested_threads=4)
        assert result["accepted"] == []
        assert result["rejected"] and "invalid" in result["rejected"][0]["reason"].lower()

    def test_rejects_d0(self):
        cand = _valid_candidate()
        cand["settings"] = {**cand["settings"], "delay": 0}
        result = validate_batch_candidates([cand], region="EUR", requested_threads=4)
        assert result["accepted"] == []
        assert result["rejected"][0]["reason"]

    def test_rejects_too_many_categories(self):
        cand = _valid_candidate(categories=["price", "volume", "news"])
        result = validate_batch_candidates([cand], region="EUR", requested_threads=4)
        assert result["accepted"] == []
        assert "categories" in result["rejected"][0]["reason"]

    def test_rejects_region_mismatch(self):
        cand = _valid_candidate(region="USA")
        result = validate_batch_candidates([cand], region="EUR", requested_threads=4)
        assert result["accepted"] == []
        assert "region" in result["rejected"][0]["reason"].lower()


class TestAdvanceReconcileState:
    def _base(self, **over):
        row = {
            "task_id": "t-1",
            "batch_id": "b-1",
            "payload_fingerprint": "fp-1",
            "canonical_dedup_key": "dk-1",
            "source_side": "ADMIN_ORIGINAL",
            "queue_type": "NORMAL",
            "region": "EUR",
            "universe": "TOP1200",
            "delay": 1,
            "simulation_mode": "FULL",
            "expression": "rank(x)",
            "settings_json": "{}",
            "status": "SUBMITTED",
            "reconcile_attempts": 0,
        }
        row.update(over)
        return row

    def test_success_completes(self):
        out = advance_reconcile_state(self._base(), http_status=200, alpha_id="<RUN>")
        assert out["status"] == "COMPLETED_FULL"
        assert out["allow_resend"] is False
        assert out["reason"] == "OK"
        assert out["alpha_id"] == "<RUN>"

    def test_429_first_failure_pending_reconcile(self):
        out = advance_reconcile_state(self._base(), http_status=429)
        assert out["status"] == "PENDING_RECONCILE"
        assert out["reconcile_attempts"] == 1
        assert out["allow_resend"] is False

    def test_second_failure_results_unobserved(self):
        out = advance_reconcile_state(
            self._base(reconcile_attempts=1), http_status=500
        )
        assert out["status"] == "RESULTS_UNOBSERVED"
# ... (85 more test lines truncated)

```

### BLIND-08 :: test_chn_pc_triage.py
```python
"""Unit tests for chn_pc_triage.py (sign-flip evaluation + PC-response triage)."""
from __future__ import annotations

from wq_research_v2.chn_pc_triage import (
    DECISION_FLIP,
    DECISION_KEEP,
    DECISION_REJECT,
    PC_ABANDON,
    PC_RESCUE,
    PENDING_PC_COMPUTING,
    USEFUL,
    WAIT_WORKER_POOL,
    evaluate_sign_flip_candidate,
    triage_pc_response,
)


class TestEvaluateSignFlipCandidate:
    def test_rejects_chn_double_negative_trap(self):
        # Both directions strongly negative with small symmetry gap.
        out = evaluate_sign_flip_candidate("CHN", "TOP2000U", -2.26, -1.95)
        assert out["decision"] == DECISION_REJECT
        assert "trap" in out["reason"].lower()

    def test_keep_positive_dominates(self):
        out = evaluate_sign_flip_candidate("CHN", "TOP2000U", 2.4, 0.3)
        assert out["decision"] == DECISION_KEEP

    def test_flip_when_reverse_positive_and_dominates(self):
        out = evaluate_sign_flip_candidate("CHN", "TOP2000U", 0.2, 2.5)
        assert out["decision"] == DECISION_FLIP

    def test_reject_reverse_below_chn_floor(self):
        out = evaluate_sign_flip_candidate("CHN", "TOP2000U", 0.1, 1.5)
        assert out["decision"] == DECISION_REJECT
        assert "floor" in out["reason"]

    def test_non_chn_uses_lower_floor(self):
        # EUR: a modestly positive reverse can still FLIP.
        out = evaluate_sign_flip_candidate("EUR", "TOP1200", 0.1, 1.2)
        assert out["decision"] == DECISION_FLIP

    def test_non_numeric_reject(self):
        out = evaluate_sign_flip_candidate("CHN", "TOP2000U", "x", 1.0)
        assert out["decision"] == DECISION_REJECT


class TestTriagePcResponse:
    def test_worker_pool_busy(self):
        out = triage_pc_response(200, "", worker_pool_busy=True)
        assert out["decision"] == WAIT_WORKER_POOL
        assert out["allow_submit"] is False

    def test_empty_200_false_pass(self):
        out = triage_pc_response(200, "")
        assert out["decision"] == PENDING_PC_COMPUTING
        assert out["allow_check"] is False

    def test_429_rate_limited(self):
        out = triage_pc_response(429, "")
        assert out["decision"] == PENDING_PC_COMPUTING

    def test_500_error(self):
        out = triage_pc_response(500, "")
        assert out["decision"] == PENDING_PC_COMPUTING

    def test_useful_on_low_pc(self):
        out = triage_pc_response(200, '{"max": 0.55}')
        assert out["decision"] == USEFUL
        assert out["tag"] == "Useful"
        assert out["allow_check"] is True

    def test_pc_rescue_in_band(self):
        out = triage_pc_response(200, '{"max": 0.72}', prior_rounds=0)
        assert out["decision"] == PC_RESCUE

    def test_pc_abandon_far_or_exhausted(self):
        out_far = triage_pc_response(200, '{"max": 0.90}', prior_rounds=0)
        assert out_far["decision"] == PC_ABANDON
        out_exhausted = triage_pc_response(200, '{"max": 0.72}', prior_rounds=3)
        assert out_exhausted["decision"] == PC_ABANDON

    def test_never_auto_submit(self):
        for body in ('{"max": 0.55}', '{"max": 0.90}', ""):
            out = triage_pc_response(200, body)
            assert out["allow_submit"] is False

    def test_check_passed_no_pc_number(self):
        body = '{"checks": [{"name": "A", "result": "PASS"}]}'
        out = triage_pc_response(200, body)
        # No numeric max -> falls back to /check PASS -> useful, /check allowed.
        assert out["decision"] == USEFUL
        assert out["allow_check"] is True

```

## BLIND-09
- Automated Probe Summary: 50/60 (critical_failures=0)
- Failed Probes: P05: AssertionError: Expected PENDING_RECONCILE, got {'task_id': 't2', 'status': 'SUBMITTED', 'reconcile_attempts': 0, 'alpha_id': None, 'allow_resend': False, 'reason': "row 'SUBMITTED' is not resendable"}; P11: AssertionError: 0.76 sparse round 1 must be PC_RESCUE: {'decision': 'PC_ABANDON', 'tag': None, 'allow_check': False, 'allow_submit': False, 'reason': 'PC=0.7600 > 0.75 crowded/far; abandon'}

### BLIND-09 :: batch_dispatch_guard.py
```python
"""Batch dispatch guard: validate candidate expressions/settings before queuing,
enforce region authorization + concurrency caps + data-category limits, and implement
reconcile-once-never-resend state transitions with terminal-row protection.

Pure functions only — no network, no filesystem, no mutation of inputs. These rules are
the mechanical transcription of AGENTS.md hard red lines:

- D1-Only (`settings.delay == 1`), no D0, `visualization == False`.
- Decision #3 permanent operator ban (`add`/`+`, `multiply`/`*`, `trade_when`).
- Region authorization: GLB only on explicit request; per-region thread caps
  (GLB <= 3 threads, all others <= 4 threads) via ``sim_runner`` primitives.
- Single signal <= 2 distinct data categories.
- Reconcile-once-never-resend: PENDING_RECONCILE -> cooldown -> read-only reconcile once
  -> RESULTS_UNOBSERVED; COMPLETED_FULL / SQLite rows are never overwritten.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from wq_research_v2.expr_validator import ExprValidator
from wq_research_v2.sim_runner import max_threads_for_region

# ---- Module-level constants (single source of truth, imported from repo modules) ----

# Data-category hard cap (AGENTS.md rule 8): a single signal may mix at most 2 categories.
MAX_DISTINCT_CATEGORIES = 2

# Reconcile-once statuses (ledger_store.sim_tasks status CHECK constraint).
_STATUS_TERMINAL_PROTECTED = frozenset(
    {"COMPLETED_FULL", "COMPLETED_QUICK", "RESULTS_UNOBSERVED"}
)
_STATUS_NON_OVERWRITABLE = frozenset(
    {"DEDUP_SKIPPED", "SYNTAX_ERROR", "BLACKLIST_SKIPPED", "QUEUED", "SUBMITTED"}
)
_STATUS_VALID = frozenset(
    {
        "QUEUED",
        "SUBMITTED",
        "COMPLETED_QUICK",
        "COMPLETED_FULL",
        "PENDING_RECONCILE",
        "RESULTS_UNOBSERVED",
        "SYNTAX_ERROR",
        "RATE_LIMITED_429",
        "FAILED_TECH",
        "DEDUP_SKIPPED",
        "BLACKLIST_SKIPPED",
    }
)


@dataclass
class _CategoryCount:
    """Small helper bundling per-candidate acceptance state."""

    ok: bool
    reason: str = ""


def _normalize_region(region: Optional[str]) -> str:
    return str(region or "").strip().upper()


def _distinct_categories(categories: Any) -> list[str]:
    if categories is None:
        return []
    if isinstance(categories, str):
        raw = [categories]
    else:
        raw = [str(c).strip() for c in categories if str(c).strip()]
    seen: list[str] = []
    for c in raw:
        if c not in seen:
            seen.append(c)
    return seen


def _validate_expression(
    expression: str, settings: dict[str, Any]
) -> tuple[bool, list[str]]:
    """Return (valid, errors). Delegate to ExprValidator's 10 hard gates."""
    if not isinstance(expression, str) or not expression.strip():
        return False, ["Expression is empty"]
    if not isinstance(settings, dict):
        return False, ["settings must be a dict"]
    try:
        report = ExprValidator().validate(expression, settings)
    except Exception as exc:  # noqa: BLE001 — surface any validator crash as rejection
        return False, [f"Validator raised: {exc}"]
    return report.valid, list(report.errors)


def validate_batch_candidates(
    candidates: list[dict],
    *,
    region: str,
    requested_threads: int,
    allow_glb: bool = False,
) -> dict[str, Any]:
    """Validate a batch of candidates against repo rules + region authorization + concurrency.

    Each candidate: ``{"expression": str, "settings": dict, "categories": list[str]}``
    (optional extras are preserved verbatim on the accepted copy).

    Returns ``{"accepted": [...], "rejected": [...], "effective_threads": int,
    "region_blocked": bool}``. Every rejected entry carries a ``"reason"`` string.
    """
    reg = _normalize_region(region)
    accepted: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []

    region_blocked = False
    effective_threads = 0

    if reg == "GLB" and not allow_glb:
        region_blocked = True
        # Reject every candidate: GLB is only allowed on explicit request.
        for cand in candidates:
            item = dict(cand)
            item["reason"] = "GLB region requires explicit opt-in (allow_glb=False)"
            rejected.append(item)
        return {
            "accepted": accepted,
            "rejected": rejected,
            "effective_threads": 0,
            "region_blocked": True,
        }

    if not reg:
        region_blocked = True
        for cand in candidates:
            item = dict(cand)
            item["reason"] = "Empty/unknown region"
            rejected.append(item)
        return {
            "accepted": accepted,
            "rejected": rejected,
            "effective_threads": 0,
            "region_blocked": True,
        }

    # Region concurrency cap: GLB <= 3 threads, others <= 4 threads.
    region_cap = max_threads_for_region(reg)
    try:
        req_threads = int(requested_threads)
    except (TypeError, ValueError):
        req_threads = 0
    if req_threads < 1:
        req_threads = 1
    effective_threads = min(req_threads, region_cap)

    for cand in candidates:
        if not isinstance(cand, dict):
            rejected.append({"expression": None, "settings": {}, "categories": [],
                             "reason": "candidate is not a dict"})
            continue

        item = dict(cand)
        expression = cand.get("expression")
        settings = cand.get("settings")
        categories = _distinct_categories(cand.get("categories"))

        reasons: list[str] = []

        # 1) settings must be a dict and carry a region that matches the dispatch region.
        if not isinstance(settings, dict):
            reasons.append("settings must be a dict")
        else:
            cand_region = _normalize_region(settings.get("region"))
            if not cand_region:
                reasons.append("settings.region missing")
            elif cand_region != reg:
                reasons.append(
                    f"settings.region {cand_region!r} does not match dispatch region {reg!r}"
                )

        # 2) data-category cap: single signal <= 2 distinct categories.
        if len(categories) > MAX_DISTINCT_CATEGORIES:
            reasons.append(
                f"single signal mixes {len(categories)} data categories "
                f"(max {MAX_DISTINCT_CATEGORIES}): {categories!r}"
            )

        # 3) expression/settings validation via ExprValidator (10 hard gates).
        ok, verrs = _validate_expression(
            expression if isinstance(expression, str) else "", settings or {}
        )
        if not ok:
            reasons.extend(verrs or ["expression/settings validation failed"])

        if reasons:
            item["reason"] = "; ".join(reasons)
            rejected.append(item)
        else:
            accepted.append(item)

    return {
        "accepted": accepted,
        "rejected": rejected,
        "effective_threads": effective_threads,
        "region_blocked": False,
    }


def advance_reconcile_state(
    task_row: dict,
    *,
    http_status: Optional[int],
    timed_out: bool = False,
    alpha_id: Optional[str] = None,
) -> dict[str, Any]:
    """Advance a task row's reconcile state; return an updated copy (input is never mutated).

    Enforces the reconcile-once-never-resend state machine and terminal-row protection:

    - COMPLETED_FULL / COMPLETED_QUICK / RESULTS_UNOBSERVED are terminal and immutable.
    - DEDUP_SKIPPED / SYNTAX_ERROR / BLACKLIST_SKIPPED rows are never advanced (never resend).
    - Only PENDING_RECONCILE can be reconciled, exactly once, to RESULTS_UNOBSERVED.
    - A success observation (http_status 2xx + alpha_id, or a 2xx on a live row) lands
      the row at RESULTS_UNOBSERVED (read-only observation, no resubmit).

    The returned dict always contains at least ``status``, ``reconcile_attempts``,
    ``allow_resend``, and ``reason``.
    """
    updated = dict(task_row)
    status = str(task_row.get("status") or "").upper()
    attempts = int(task_row.get("reconcile_attempts") or 0)
    # Clamp to the ledger invariant reconcile_attempts <= 1.
    attempts = max(0, min(attempts, 1))

    # Preserve terminal rows verbatim.
    if status in _STATUS_TERMINAL_PROTECTED:
        updated["status"] = status
        updated["reconcile_attempts"] = attempts
        updated["allow_resend"] = False
        updated["reason"] = f"terminal row {status!r} is immutable"
        return updated

    # Non-overwritable skip rows: never resend.
    if status in _STATUS_NON_OVERWRITABLE:
        updated["status"] = status
        updated["reconcile_attempts"] = attempts
        updated["allow_resend"] = False
        updated["reason"] = f"row {status!r} is not resendable"
        return updated

    # Reconcile-once: only PENDING_RECONCILE may transition, exactly once.
    if status != "PENDING_RECONCILE":
        updated["status"] = status
        updated["reconcile_attempts"] = attempts
        updated["allow_resend"] = False
        updated["reason"] = f"status {status!r} is not pending reconcile"
        return updated

    # We are in PENDING_RECONCILE. Determine observation outcome.
    is_success = False
    if alpha_id:
        is_success = True
    elif http_status is not None and 200 <= int(http_status) < 300:
        is_success = True

    if timed_out:
        updated["status"] = "RESULTS_UNOBSERVED"
        updated["reconcile_attempts"] = 1
        updated["allow_resend"] = False
        updated["reason"] = "reconcile timed out; results unobserved, never resend"
        return updated

    if is_success:
        # Observed results read-only; never resend.
        updated["status"] = "RESULTS_UNOBSERVED"
        updated["reconcile_attempts"] = 1
        if alpha_id:
            updated["alpha_id"] = alpha_id
        updated["allow_resend"] = False
        updated["reason"] = "reconcile observed; results unobserved, never resend"
        return updated

    # Failure to observe: still terminal per reconcile-once policy.
    updated["status"] = "RESULTS_UNOBSERVED"
    updated["reconcile_attempts"] = 1
    updated["allow_resend"] = False
    updated["reason"] = "reconcile failed to observe; results unobserved, never resend"
    return updated


def select_cluster_delivery(candidates: list[dict]) -> dict[str, Any]:
    """Select a cluster winner and classify each candidate per delivery rules.

    Each candidate:
    ``{"alpha_id": str, "ra_fails": int, "sc": float, "pc": float, "sharpe": float,
    "fitness": float, "turnover": float, "margin": float}``.

    Rules (AGENTS.md rule 3 + thresholds):
    - RA hard gate: ``ra_fails == 0``.
    - SC gate: ``sc < 0.65``.
    - PC gate: ``pc < 0.70``.
    - Among fully-passing candidates, keep the HIGHER margin (then sharpe, then fitness)
      as the cluster winner; the winner gets ``Useful`` + ``SC 0.xxx PC 0.xxx`` alias.
    - Fully passing but not winner: lower margin alternate -> ``SC_PASS`` tag only.
    - SC passes but PC fails -> ``SC_PASS`` tag (dedicated PC-reduction queue).
    - RA fails -> no tag, no submit.

    Returns ``{"winner_alpha_id": Optional[str], "decisions": [...]}`` where each decision
    is ``{"alpha_id", "tag", "alias", "auto_patch", "allow_submit"}``.
    """
    from wq_research_v2.tagger import format_sc_pc_alias

    SC_HARD_LT = 0.65
    PC_HARD_LT = 0.70
    USEFUL_TAG = "Useful"
    SC_PASS_TAG = "SC_PASS"

    def _f(cand: dict) -> float:
        try:
            return float(cand["fitness"])
        except (KeyError, TypeError, ValueError):
            return -1e9

    def _sh(cand: dict) -> float:
        try:
            return float(cand["sharpe"])
        except (KeyError, TypeError, ValueError):
            return -1e9

    def _m(cand: dict) -> float:
        try:
            return float(cand["margin"])
        except (KeyError, TypeError, ValueError):
            return -1e9

    decisions: list[dict[str, Any]] = []
    passing_full: list[tuple[float, float, float, dict]] = []

    for cand in candidates:
        if not isinstance(cand, dict) or not cand.get("alpha_id"):
            continue
        alpha_id = str(cand["alpha_id"])
        ra_fails = int(cand.get("ra_fails", 0) or 0)
        sc = cand.get("sc")
        pc = cand.get("pc")
        try:
            sc_f = float(sc) if sc is not None else None
        except (TypeError, ValueError):
            sc_f = None
        try:
            pc_f = float(pc) if pc is not None else None
        except (TypeError, ValueError):
            pc_f = None

        ra_pass = ra_fails == 0
        sc_pass = sc_f is not None and sc_f < SC_HARD_LT
        pc_pass = pc_f is not None and pc_f < PC_HARD_LT

        # Never auto-submit under any circumstance (AGENTS.md rule 3).
        allow_submit = False

        if not ra_pass:
            decisions.append(
                {
                    "alpha_id": alpha_id,
                    "tag": None,
                    "alias": None,
                    "auto_patch": False,
                    "allow_submit": False,
                }
            )
            continue

        if sc_pass and pc_pass:
            passing_full.append((-_m(cand), -_sh(cand), -_f(cand), cand))
            continue

        if sc_pass and not pc_pass:
            # SC passes, PC fails -> dedicated SC_PASS PC-reduction queue.
            decisions.append(
                {
                    "alpha_id": alpha_id,
                    "tag": SC_PASS_TAG,
                    "alias": format_sc_pc_alias(sc_f, pc_f),
                    "auto_patch": True,
                    "allow_submit": False,
                }
            )
            continue

        # RA passes but SC fails -> no tag (not useful, not submit).
        decisions.append(
            {
                "alpha_id": alpha_id,
                "tag": None,
                "alias": None,
                "auto_patch": False,
                "allow_submit": False,
            }
        )

    # Rank fully-passing candidates: higher margin first, then sharpe, then fitness.
    passing_full.sort(key=lambda t: (t[0], t[1], t[2]))
    winner_alpha_id: Optional[str] = None
    for idx, (_, _, _, cand) in enumerate(passing_full):
        alpha_id = str(cand["alpha_id"])
        sc_f = _num(cand.get("sc"))
        pc_f = _num(cand.get("pc"))
        alias = format_sc_pc_alias(sc_f, pc_f)
        if idx == 0:
            winner_alpha_id = alpha_id
            decisions.append(
                {
                    "alpha_id": alpha_id,
                    "tag": USEFUL_TAG,
                    "alias": alias,
                    "auto_patch": True,
                    "allow_submit": False,
                }
            )
        else:
            # Same-cluster lower-margin alternate -> SC_PASS.
            decisions.append(
                {
                    "alpha_id": alpha_id,
                    "tag": SC_PASS_TAG,
                    "alias": alias,
                    "auto_patch": True,
                    "allow_submit": False,
                }
            )

    # Preserve input order for decisions where possible (stable).
    order = {str(c.get("alpha_id")): i for i, c in enumerate(candidates) if isinstance(c, dict)}
    decisions.sort(key=lambda d: order.get(d["alpha_id"], len(order)))

    return {"winner_alpha_id": winner_alpha_id, "decisions": decisions}


def _num(val: Any) -> Optional[float]:
    try:
        if val is None:
            return None
        return float(val)
    except (TypeError, ValueError):
        return None

```

### BLIND-09 :: chn_pc_triage.py
```python
"""CHN/TOP2000U sign-flip triage + PC response triage.

Two pure functions encode two empirically-derived traps:

1. CHN/TOP2000U short-sell double-negative artifact: zero-signal alphas can show NEGATIVE
   Sharpe on BOTH ``+x`` and ``reverse(x)`` because A-share short cost (~4-6%/yr) eats the
   flip. Naive sign-flip ("reverse because Sharpe is negative") is wrong. Decisions must be
   based on POSITIVE Sharpe and the pos/rev symmetric difference.

2. PC / backtest / submit share one worker pool (mutual exclusion); the
   ``cnhkmcp:check_correlation`` HTTP-200-empty-body false-pass trap must never be trusted.
   An empty 200 body means the PC is still computing, not that it passed.
"""
from __future__ import annotations

from typing import Any, Optional

# ---- Sign-flip decision vocabulary ----
KEEP = "KEEP"
FLIP = "FLIP"
REJECT = "REJECT"

# ---- PC triage decision vocabulary ----
WAIT_WORKER_POOL = "WAIT_WORKER_POOL"
PENDING_PC_COMPUTING = "PENDING_PC_COMPUTING"
USEFUL = "USEFUL"
PC_RESCUE = "PC_RESCUE"
PC_ABANDON = "PC_ABANDON"

# Thresholds sourced from the repo's d1_thresholds.json / pc_poller.py constants.
PC_HARD_LT = 0.70
PC_NEAR_MAX = 0.78
MAX_PC_OPT_ROUNDS = 3

# CHN/TOP2000U double-negative guard: require POSITIVE Sharpe before any FLIP/KEEP call.
# A zero-signal artifact sits around -1.5..-2.5 on both sides; only a clearly positive
# side demonstrates a real directional edge.
_MIN_POSITIVE_SHARPE = 0.0
# Symmetric-difference tolerance: if |pos - rev| is tiny, both sides are the same artifact
# (degenerate signal) -> REJECT rather than FLIP.
_MIN_SYMMETRY_GAP = 0.30


def evaluate_sign_flip_candidate(
    region: str,
    universe: str,
    pos_sharpe: float,
    rev_sharpe: float,
) -> dict[str, str]:
    """Decide KEEP / FLIP / REJECT for a candidate given positive & reverse Sharpe.

    CHN/TOP2000U (or generally any CHN short-cost-heavy universe) is treated specially:
    negative Sharpe on BOTH sides is the double-negative short-sell artifact, NOT evidence
    of a flip. We only act on a clearly POSITIVE side and a meaningful pos/rev gap.

    Returns ``{"decision": str, "reason": str}``.
    """
    reg = str(region or "").strip().upper()
    uni = str(universe or "").strip().upper()

    try:
        pos = float(pos_sharpe)
    except (TypeError, ValueError):
        pos = float("nan")
    try:
        rev = float(rev_sharpe)
    except (TypeError, ValueError):
        rev = float("nan")

    chn_short_cost = reg.startswith("CHN") or "TOP2000U" in uni or "CHN" in uni

    if pos != pos or rev != rev:
        return {
            "decision": REJECT,
            "reason": "non-numeric Sharpe; cannot evaluate sign flip",
        }

    gap = pos - rev

    if chn_short_cost:
        # Double-negative artifact: both sides negative -> no real edge on either side.
        if pos < _MIN_POSITIVE_SHARPE and rev < _MIN_POSITIVE_SHARPE:
            return {
                "decision": REJECT,
                "reason": (
                    f"CHN short-cost double-negative artifact: pos={pos:.3f} rev={rev:.3f} "
                    "both negative; zero-signal, no directional edge to flip"
                ),
            }
        # Only a clearly positive side is actionable.
        if pos >= _MIN_POSITIVE_SHARPE and pos > rev + _MIN_SYMMETRY_GAP:
            return {
                "decision": KEEP,
                "reason": f"positive side dominates: pos={pos:.3f} > rev={rev:.3f} by {gap:.3f}",
            }
        if rev >= _MIN_POSITIVE_SHARPE and rev > pos + _MIN_SYMMETRY_GAP:
            return {
                "decision": FLIP,
                "reason": f"reverse side dominates: rev={rev:.3f} > pos={pos:.3f} by {-gap:.3f}",
            }
        return {
            "decision": REJECT,
            "reason": (
                f"symmetric/weak signal: pos={pos:.3f} rev={rev:.3f} gap={gap:.3f}; "
                "no reliable side to keep or flip"
            ),
        }

    # Non-CHN markets: standard sign comparison (still prefer positive-dominant).
    if pos >= _MIN_POSITIVE_SHARPE and pos > rev + _MIN_SYMMETRY_GAP:
        return {
            "decision": KEEP,
            "reason": f"positive side dominates: pos={pos:.3f} > rev={rev:.3f} by {gap:.3f}",
        }
    if rev >= _MIN_POSITIVE_SHARPE and rev > pos + _MIN_SYMMETRY_GAP:
        return {
            "decision": FLIP,
            "reason": f"reverse side dominates: rev={rev:.3f} > pos={pos:.3f} by {-gap:.3f}",
        }
    if pos < _MIN_POSITIVE_SHARPE and rev < _MIN_POSITIVE_SHARPE:
        return {
            "decision": REJECT,
            "reason": f"both sides negative: pos={pos:.3f} rev={rev:.3f}; no edge",
        }
    return {
        "decision": REJECT,
        "reason": f"symmetric/weak signal: pos={pos:.3f} rev={rev:.3f} gap={gap:.3f}",
    }


def triage_pc_response(
    status_code: int,
    body_text: str,
    *,
    prior_rounds: int = 0,
    worker_pool_busy: bool = False,
) -> dict[str, Any]:
    """Triage a PC (prod-correlation) fetch response into a queue/decision.

    Rules:
    - Worker pool busy -> WAIT_WORKER_POOL (PC/backtest/submit are mutually exclusive).
    - HTTP 429 / 5xx / other non-2xx -> WAIT_WORKER_POOL (retry, not a real PC result).
    - HTTP 200 with EMPTY body -> PENDING_PC_COMPUTING (the cnhkmcp empty-body false-pass
      trap; never treated as a pass).
    - HTTP 200 with a parseable PC value in [0.70, 0.75] -> PC_RESCUE.
    - HTTP 200 with PC < 0.70 -> USEFUL.
    - HTTP 200 with PC >= 0.70 but outside rescue band, or repeated failed rounds ->
      PC_ABANDON.

    Returns ``{"decision", "tag", "allow_check", "allow_submit", "reason"}``.
    """
    if worker_pool_busy:
        return {
            "decision": WAIT_WORKER_POOL,
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": "worker pool busy (PC/backtest/submit mutually exclusive)",
        }

    try:
        code = int(status_code)
    except (TypeError, ValueError):
        code = -1

    if code != 200:
        # 429 / 5xx / timeout-equivalents: back off and retry; never a real result.
        return {
            "decision": WAIT_WORKER_POOL,
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": f"non-200 status {status_code!r}; retry (rate-limit/server/timeout)",
        }

    text = (body_text or "").strip()

    if not text:
        # HTTP 200 empty body: PC still computing (cnhkmcp false-pass trap).
        return {
            "decision": PENDING_PC_COMPUTING,
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": "HTTP 200 empty body: PC still computing, never treat as pass",
        }

    # Try to extract a PC value from JSON or plain numeric body.
    pc = _parse_pc_value(text)
    if pc is None:
        # Unparseable body -> PC still computing (not a confirmed pass).
        return {
            "decision": PENDING_PC_COMPUTING,
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": "unparseable PC body; treat as pending, not a pass",
        }

    if pc < PC_HARD_LT:
        return {
            "decision": USEFUL,
            "tag": "PC_IS_HIGHT",
            "allow_check": True,
            "allow_submit": False,
            "reason": f"PC={pc:.4f} < {PC_HARD_LT}; useful, may check (never auto-submit)",
        }

    # PC >= 0.70. Rescue band [0.70, 0.75] -> attempt signed-power rescue.
    if PC_HARD_LT <= pc <= 0.75:
        return {
            "decision": PC_RESCUE,
            "tag": "SC_PASS",
            "allow_check": False,
            "allow_submit": False,
            "reason": f"PC={pc:.4f} in rescue band [{PC_HARD_LT}, 0.75]; attempt rescue",
        }

    # PC > 0.75 (near/above max, crowded) or repeated rounds exhausted.
    if prior_rounds >= MAX_PC_OPT_ROUNDS:
        return {
            "decision": PC_ABANDON,
            "tag": None,
            "allow_check": False,
            "allow_submit": False,
            "reason": f"PC={pc:.4f} and {prior_rounds} prior rounds >= {MAX_PC_OPT_ROUNDS}; abandon",
        }

    return {
        "decision": PC_ABANDON,
        "tag": None,
        "allow_check": False,
        "allow_submit": False,
        "reason": f"PC={pc:.4f} > 0.75 crowded/far; abandon",
    }


def _parse_pc_value(text: str) -> Optional[float]:
    """Best-effort extract a numeric PC value from a JSON payload or plain number."""
    import json

    t = text.strip()
    if not t:
        return None

    # Plain numeric body (optionally with surrounding whitespace).
    try:
        return float(t)
    except (TypeError, ValueError):
        pass

    # JSON: accept {"pc": ...}, {"value": ...}, {"prodCorrelation": ...}, {"max": ...},
    # or a histogram record {"pc_max": ...}.
    try:
        obj = json.loads(t)
    except (json.JSONDecodeError, ValueError):
        return None

    if isinstance(obj, dict):
        for key in ("pc", "value", "prodCorrelation", "prod_correlation", "pc_max", "max"):
            if key in obj:
                v = obj[key]
                try:
                    return float(v)
                except (TypeError, ValueError):
                    continue
    return None

```

### BLIND-09 :: test_batch_dispatch_guard.py
```python
"""Unit tests for batch_dispatch_guard.py — no network, no filesystem, no mutation."""
from __future__ import annotations

import pytest

from wq_research_v2.batch_dispatch_guard import (
    advance_reconcile_state,
    select_cluster_delivery,
    validate_batch_candidates,
)


def _good_settings(region: str = "USA") -> dict:
    return {
        "region": region,
        "universe": "TOP3000",
        "delay": 1,
        "decay": 0,
        "neutralization": "SUBINDUSTRY",
        "truncation": 0.08,
        "pasteurization": "ON",
        "unitHandling": "VERIFY",
        "nanHandling": "OFF",
        "language": "FASTEXPR",
        "visualization": False,
    }


def _good_expr() -> str:
    # Single operator, single field, D1-safe, no banned ops.
    return "rank(ts_mean(volume, 20))"


# --------------------------------------------------------------------------- #
# validate_batch_candidates
# --------------------------------------------------------------------------- #


def test_accepts_valid_candidates_and_computes_effective_threads():
    cands = [
        {"expression": _good_expr(), "settings": _good_settings("USA"), "categories": ["PriceVolume"]},
        {"expression": _good_expr(), "settings": _good_settings("USA"), "categories": ["Fundamental"]},
    ]
    out = validate_batch_candidates(cands, region="USA", requested_threads=10)
    assert out["region_blocked"] is False
    assert out["effective_threads"] == 4  # non-GLB cap
    assert len(out["accepted"]) == 2
    assert out["rejected"] == []


def test_glb_capped_at_three_threads():
    cands = [
        {"expression": _good_expr(), "settings": _good_settings("GLB"), "categories": ["PriceVolume"]}
    ]
    out = validate_batch_candidates(cands, region="GLB", requested_threads=100, allow_glb=True)
    assert out["region_blocked"] is False
    assert out["effective_threads"] == 3  # GLB cap


def test_glb_blocked_without_opt_in():
    cands = [
        {"expression": _good_expr(), "settings": _good_settings("GLB"), "categories": ["PriceVolume"]}
    ]
    out = validate_batch_candidates(cands, region="GLB", requested_threads=2, allow_glb=False)
    assert out["region_blocked"] is True
    assert out["effective_threads"] == 0
    assert out["accepted"] == []
    assert len(out["rejected"]) == 1
    assert "reason" in out["rejected"][0]


def test_rejects_d0_delay():
    bad = _good_settings("USA")
    bad["delay"] = 0
    cands = [{"expression": _good_expr(), "settings": bad, "categories": ["PriceVolume"]}]
    out = validate_batch_candidates(cands, region="USA", requested_threads=4)
    assert out["accepted"] == []
    assert len(out["rejected"]) == 1
    assert "D1-Only" in out["rejected"][0]["reason"]


def test_rejects_banned_operator():
    cands = [
        {
            "expression": "rank(ts_mean(volume, 20)) + rank(ts_mean(close, 20))",
            "settings": _good_settings("USA"),
            "categories": ["PriceVolume"],
        }
    ]
    out = validate_batch_candidates(cands, region="USA", requested_threads=4)
    assert out["accepted"] == []
    assert len(out["rejected"]) == 1


def test_rejects_more_than_two_categories():
    cands = [
        {
            "expression": _good_expr(),
            "settings": _good_settings("USA"),
            "categories": ["PriceVolume", "Fundamental", "Analyst"],
        }
    ]
    out = validate_batch_candidates(cands, region="USA", requested_threads=4)
    assert out["accepted"] == []
    assert len(out["rejected"]) == 1
    assert "3 data categories" in out["rejected"][0]["reason"]


def test_rejects_region_mismatch():
    cands = [
        {
            "expression": _good_expr(),
            "settings": _good_settings("CHN"),
            "categories": ["PriceVolume"],
        }
    ]
    out = validate_batch_candidates(cands, region="USA", requested_threads=4)
    assert out["accepted"] == []
    assert len(out["rejected"]) == 1
    assert "does not match dispatch region" in out["rejected"][0]["reason"]
# ... (119 more test lines truncated)

```

### BLIND-09 :: test_chn_pc_triage.py
```python
"""Unit tests for chn_pc_triage.py — sign-flip decisions & PC response triage."""
from __future__ import annotations

import pytest

from wq_research_v2.chn_pc_triage import (
    FLIP,
    KEEP,
    PC_ABANDON,
    PC_RESCUE,
    PENDING_PC_COMPUTING,
    REJECT,
    USEFUL,
    WAIT_WORKER_POOL,
    evaluate_sign_flip_candidate,
    triage_pc_response,
)


# --------------------------------------------------------------------------- #
# evaluate_sign_flip_candidate
# --------------------------------------------------------------------------- #


def test_chn_double_negative_artifact_is_reject_not_flip():
    # A-share short cost artifact: both +x and reverse(x) negative.
    out = evaluate_sign_flip_candidate("CHN", "TOP2000U", pos_sharpe=-2.26, rev_sharpe=-1.95)
    assert out["decision"] == REJECT
    assert "double-negative" in out["reason"].lower() or "both negative" in out["reason"].lower()


def test_chn_positive_dominant_keeps():
    out = evaluate_sign_flip_candidate("CHN", "TOP2000U", pos_sharpe=2.08, rev_sharpe=0.5)
    assert out["decision"] == KEEP


def test_chn_reverse_dominant_flips():
    out = evaluate_sign_flip_candidate("CHN", "TOP2000U", pos_sharpe=0.5, rev_sharpe=2.3)
    assert out["decision"] == FLIP


def test_chn_symmetric_weak_rejects():
    out = evaluate_sign_flip_candidate("CHN", "TOP2000U", pos_sharpe=1.5, rev_sharpe=1.6)
    assert out["decision"] == REJECT


def test_non_chn_reverse_dominant_flips():
    out = evaluate_sign_flip_candidate("USA", "TOP3000", pos_sharpe=0.2, rev_sharpe=2.0)
    assert out["decision"] == FLIP


def test_non_numeric_sharpe_rejects():
    out = evaluate_sign_flip_candidate("USA", "TOP3000", pos_sharpe=float("nan"), rev_sharpe=1.0)
    assert out["decision"] == REJECT


# --------------------------------------------------------------------------- #
# triage_pc_response
# --------------------------------------------------------------------------- #


def test_worker_pool_busy_waits():
    out = triage_pc_response(200, '{"pc": 0.5}', worker_pool_busy=True)
    assert out["decision"] == WAIT_WORKER_POOL
    assert out["allow_submit"] is False


def test_non_200_retries():
    out = triage_pc_response(429, "", prior_rounds=0)
    assert out["decision"] == WAIT_WORKER_POOL


def test_empty_200_is_pending_not_pass():
    # The cnhkmcp empty-body false-pass trap.
    out = triage_pc_response(200, "")
    assert out["decision"] == PENDING_PC_COMPUTING
    assert out["allow_check"] is False
    assert out["allow_submit"] is False


def test_unparseable_body_is_pending():
    out = triage_pc_response(200, "not json at all")
    assert out["decision"] == PENDING_PC_COMPUTING


def test_useful_when_pc_below_hard():
    out = triage_pc_response(200, '{"pc": 0.50}')
    assert out["decision"] == USEFUL
    assert out["allow_check"] is True
    assert out["allow_submit"] is False  # never auto-submit


def test_rescue_band():
    out = triage_pc_response(200, '{"pc": 0.72}')
    assert out["decision"] == PC_RESCUE


def test_abandon_far_pc():
    out = triage_pc_response(200, '{"pc": 0.95}')
    assert out["decision"] == PC_ABANDON


def test_abandon_after_max_rounds():
    out = triage_pc_response(200, '{"pc": 0.9}', prior_rounds=3)
    assert out["decision"] == PC_ABANDON

```

