"""Deterministic D1 inventory screening. Evidence acquisition lives in the runner."""

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from numbers import Real

from wq_research_v2.config_loader import load_d1_thresholds
from wq_research_v2.ra_evaluator import BLOCKING_WARNING_CHECKS

RULE_VERSION = "d1-screen-v4"
SC_LIMIT = 0.60
PC_LIMIT = 0.70
PAIR_LIMIT = 0.68
MIN_SHARPE = 0.5
MIN_ACTIVE_YEARS = 8
MAX_FLAT_STREAK_DAYS = 200
# 终态排除集：这些 disposition 完全由历史证据（sharpe/厂字型/表达式/已提交状态）决定，
# 只要 payload 的 revision 不变，结论即可跨 run 复用，无需重新拉取 detail/check。
TERMINAL_EXCLUDED = {"EXCLUDED_LOW_SHARPE", "EXCLUDED_FACTORY", "EXCLUDED_EXPRESSION", "ALREADY_SUBMITTED_OR_ARCHIVED"}
ATOM_GROUPS = {"country", "exchange", "market", "sector", "industry", "subindustry"}
PPA_GROUPS = ATOM_GROUPS | {"currency"}
ATOM_CLASS = "DATA_USAGE:SINGLE_DATA_SET"
PPA_CLASS = "POWER_POOL:POWER_POOL_ELIGIBLE"
QUALITY_REQUIRED = {"LOW_SHARPE", "LOW_FITNESS", "LOW_TURNOVER", "HIGH_TURNOVER", "CONCENTRATED_WEIGHT", "LOW_SUB_UNIVERSE_SHARPE"}
PPA_REQUIRED = {"LOW_SHARPE", "LOW_TURNOVER", "HIGH_TURNOVER", "LOW_SUB_UNIVERSE_SHARPE"}
CHECK_ALIASES = {"LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO": "LOW_ROBUST_UNIVERSE_SHARPE"}
_D1_THRESHOLDS = load_d1_thresholds()
REGION_REQUIRED = {
    region: set(profile["required_checks"]) for region, profile in _D1_THRESHOLDS["region_profiles"].items()
}
ADVISORY = {
    "MATCHES_COMPETITION", "MATCHES_THEMES", "MATCHES_PYRAMID", "OSMOSIS_ALLOCATION",
    "CLUSTER_TEST", "POOL_ORTHOGONAL", "MATCHES_CLASSIFICATION", "REVERSION_COMPONENT", "UNITS",
}
PRE_CHECK_PENDING_CHECKS = {"DATA_DIVERSITY"}
HIGH_TURNOVER_CHECK_PREFIX = "HT_"
CORRELATION = {"SELF_CORRELATION", "PROD_CORRELATION", "POWER_POOL_CORRELATION"}
PPA_CHECKS = {"POWER_POOL_SUBMISSION", "POWER_POOL_CORRELATION"}
ATOM_CHECKS = {"ATOM_SUBMISSION", "SINGLE_DATA_SET_SUBMISSION"}


@dataclass(frozen=True)
class Decision:
    state: str
    reason: str
    evidence: dict = field(default_factory=dict)
    tags: tuple[str, ...] = ()


@dataclass(frozen=True)
class AlphaTypeResolution:
    alpha_type: str | None
    source: str
    conflict_reason: str | None
    votes: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Structure:
    fields: tuple[str, ...]
    operators: tuple[str, ...]

    @property
    def counted_ops(self) -> list[str]:
        return [op for op in self.operators if op not in {"ts_backfill", "group_backfill"}]


def number(value):
    return float(value) if isinstance(value, Real) and not isinstance(value, bool) and math.isfinite(value) else None


def check_rows(payload: dict) -> list[dict]:
    rows = payload.get("checks", (payload.get("is") or {}).get("checks"))
    return [row for row in rows if isinstance(row, dict) and row.get("name")] if isinstance(rows, list) else []


def classes(detail: dict) -> set[str]:
    return {item["id"] for item in (detail.get("classifications") or []) if isinstance(item, dict) and item.get("id")}


def canonical_check_name(name: str) -> str:
    return CHECK_ALIASES.get(name, name)


def infer_alpha_type(
    checks: list[dict] | None = None,
    *,
    detail: dict | None = None,
    datasets: dict[str, str] | None = None,
    operators: list[str] | tuple[str, ...] | set[str] | None = None,
    fields: list[str] | tuple[str, ...] | set[str] | None = None,
) -> str:
    """Infer whether a D1 Regular alpha is single-dataset ``ATOM`` or multi-dataset ``RA``.

    Priority:
      1) Authoritative platform classification ``DATA_USAGE:SINGLE_DATA_SET``.
      2) Mutually exclusive platform stability check signature (``LOW_2Y_SHARPE`` vs ``IS_LADDER_SHARPE``).
      3) Structural expression/dataset fallback (non-group fields from 1 dataset & no ``inst_pnl``/``convert``).
    """
    if isinstance(detail, dict) and ATOM_CLASS in classes(detail):
        return "ATOM"
    names = {row.get("name") for row in (checks or []) if isinstance(row, dict) and row.get("name")}
    has_2y = "LOW_2Y_SHARPE" in names
    has_ladder = "IS_LADDER_SHARPE" in names
    if has_2y and not has_ladder:
        return "ATOM"
    if has_ladder and not has_2y:
        return "RA"
    if operators and (set(operators) & {"inst_pnl", "convert"}):
        return "RA"
    if datasets:
        candidate_fields = sorted((set(fields) if fields is not None else set(datasets)) - ATOM_GROUPS)
        if candidate_fields:
            mapped = [datasets.get(field) for field in candidate_fields]
            known = {val for val in mapped if val}
            if len(known) == 1 and all(val for val in mapped):
                return "ATOM"
            if len(known) > 1:
                return "RA"
    return "RA"


def resolve_alpha_type_evidence(
    checks: list[dict] | None = None,
    *,
    detail: dict | None = None,
    declared_alpha_type: str | None = None,
) -> AlphaTypeResolution:
    """Resolve authoritative ATOM vs RA classification strictly from platform evidence.

    Only three authoritative sources may vote:
      1) ``detail["classifications"]`` (when explicitly present as a list)
      2) Mutually exclusive stability check signature (``LOW_2Y_SHARPE`` vs ``IS_LADDER_SHARPE``)
      3) ``declared_alpha_type`` (``"ATOM"`` or ``"RA"``)

    Single-field or single-dataset heuristics are never used as an ATOM fallback.
    """
    votes: dict[str, str] = {}
    if isinstance(detail, dict) and "classifications" in detail and isinstance(detail.get("classifications"), list):
        votes["detail_classification"] = "ATOM" if ATOM_CLASS in classes(detail) else "RA"
    names = {
        canonical_check_name(row["name"])
        for row in (checks or [])
        if isinstance(row, dict) and row.get("name")
    }
    has_2y = "LOW_2Y_SHARPE" in names
    has_ladder = "IS_LADDER_SHARPE" in names
    if has_2y and not has_ladder:
        votes["check_signature"] = "ATOM"
    elif has_ladder and not has_2y:
        votes["check_signature"] = "RA"
    if declared_alpha_type is not None:
        declared = str(declared_alpha_type).strip().upper()
        if declared in {"ATOM", "RA"}:
            votes["declared_alpha_type"] = declared
    if len(set(votes.values())) > 1:
        return AlphaTypeResolution(
            alpha_type=None,
            source="conflict",
            conflict_reason="ALPHA_TYPE_EVIDENCE_CONFLICT",
            votes=votes,
        )
    for source in ("detail_classification", "check_signature", "declared_alpha_type"):
        if source in votes:
            return AlphaTypeResolution(
                alpha_type=votes[source],
                source=source,
                conflict_reason=None,
                votes=votes,
            )
    return AlphaTypeResolution(
        alpha_type="RA",
        source="default_ra_unconfirmed",
        conflict_reason=None,
        votes={},
    )


def evaluate_ra_hard(
    checks: list[dict],
    *,
    region: str,
    detail: dict | None = None,
    declared_alpha_type: str | None = None,
    precheck: bool = True,
) -> tuple[Decision, AlphaTypeResolution]:
    """Resolve authoritative alpha type and evaluate hard RA/ATOM quality checks."""
    res = resolve_alpha_type_evidence(checks, detail=detail, declared_alpha_type=declared_alpha_type)
    if res.conflict_reason:
        return (
            Decision(
                "PENDING",
                "ALPHA_TYPE_EVIDENCE_CONFLICT",
                {
                    "checks": checks,
                    "failures": [],
                    "missing": ["ALPHA_TYPE_EVIDENCE_CONFLICT"],
                    "alpha_type": None,
                    "alpha_type_source": "conflict",
                    "alpha_type_votes": dict(res.votes),
                },
            ),
            res,
        )
    return ra_hard(checks, atom=(res.alpha_type == "ATOM"), region=region, precheck=precheck), res


def get_d1_profile(region: str, alpha_type: str = "RA", universe: str = "") -> dict:
    """Return merged D1 thresholds, required checks, and parameter constraints for (region, alpha_type, universe)."""
    cfg = _D1_THRESHOLDS
    reg = str(region or "USA").strip().upper()
    uni = str(universe or "").strip().upper()
    atype = "ATOM" if str(alpha_type or "RA").strip().upper() == "ATOM" else "RA"
    region_profiles = cfg.get("region_profiles") or {}
    base = dict(region_profiles.get(reg) or region_profiles.get("EUR") or {})
    type_profiles = cfg.get("alpha_type_profiles") or {}
    tprof = dict(type_profiles.get(atype) or {})
    margin_floor = float((cfg.get("regional_margin_floor_decimal") or {}).get(reg, 0.0010))
    forbidden_by_uni = base.get("forbidden_neutralizations_by_universe") or {}
    forbidden_neuts = tuple(forbidden_by_uni.get(uni, ()))
    required = set(QUALITY_REQUIRED) | {tprof.get("stability_check", "LOW_2Y_SHARPE" if atype == "ATOM" else "IS_LADDER_SHARPE")}
    required |= REGION_REQUIRED.get(reg, set())
    return {
        "region": reg,
        "universe": uni or base.get("default_universe", ""),
        "alpha_type": atype,
        "is_atom": atype == "ATOM",
        "sharpe_min": float(base.get("sharpe_min", 1.58)),
        "fitness_min": float(base.get("fitness_min", 1.0)),
        "returns_min": base.get("returns_min"),
        "turnover_min": float(base.get("turnover_min", 0.01)),
        "turnover_max": float(base.get("turnover_max", 0.70)),
        "margin_floor_decimal": margin_floor,
        "stage2_quick_sharpe_min": float(base.get("stage2_quick_sharpe_min", 1.25)),
        "max_batch_size": int(base.get("max_batch_size", 4 if reg == "GLB" else 8)),
        "require_max_trade": bool(base.get("require_max_trade", False)),
        "forbid_hump": bool(base.get("forbid_hump", False)),
        "allow_blind_sign_flip": bool(base.get("allow_blind_sign_flip", reg != "CHN")),
        "stability_check": tprof.get("stability_check", "LOW_2Y_SHARPE" if atype == "ATOM" else "IS_LADDER_SHARPE"),
        "required_checks": frozenset(required),
        "forbidden_neutralizations": forbidden_neuts,
        "preferred_neutralizations": tuple(base.get("preferred_neutralizations") or ("SUBINDUSTRY", "SECTOR", "MARKET")),
        "ready_tags": tuple(tprof.get("ready_tags") or (("Useful", "ATOM_Useful", "RA_READY") if atype == "ATOM" else ("Useful", "RA_READY"))),
    }


def ra_hard(checks: list[dict], *, atom: bool | None = None, region: str, precheck: bool = True) -> Decision:
    reg = str(region or "").strip().upper()
    is_atom = (infer_alpha_type(checks) == "ATOM") if atom is None else bool(atom)
    profile = _D1_THRESHOLDS["alpha_type_profiles"]["ATOM" if is_atom else "RA"]
    required = QUALITY_REQUIRED | {profile["stability_check"]} | REGION_REQUIRED.get(reg, set())
    omitted = ADVISORY | CORRELATION | PPA_CHECKS | ATOM_CHECKS | {"REGULAR_SUBMISSION"}
    omitted.add(profile["omitted_stability_check"])
    return quality_checks(checks, required, omitted, precheck=precheck)


def quality_checks(checks: list[dict], required: set[str], omitted: set[str], *, precheck: bool = True) -> Decision:
    canonical_required = {canonical_check_name(name) for name in required}
    canonical_blocking = canonical_required | {canonical_check_name(name) for name in BLOCKING_WARNING_CHECKS}
    applicable = [
        row for row in checks
        if row["name"] not in omitted and not row["name"].startswith(HIGH_TURNOVER_CHECK_PREFIX)
    ]
    observed = {canonical_check_name(row["name"]) for row in applicable}
    failures = [row for row in applicable if row.get("result") == "FAIL" or (
        row.get("result") == "WARNING" and canonical_check_name(row["name"]) in canonical_blocking
    )]
    missing = sorted(canonical_required - observed) + [
        row["name"] for row in applicable
        if row.get("result") not in {"PASS", "FAIL", "WARNING"}
        and not (precheck and row["name"] in PRE_CHECK_PENDING_CHECKS and row.get("result") == "PENDING")
    ]
    evidence = {"checks": applicable, "failures": failures, "missing": missing}
    if failures:
        return Decision("FAIL", ", ".join(dict.fromkeys(row["name"] for row in failures)), evidence)
    if missing or not applicable:
        return Decision("PENDING", "REQUIRED_CHECKS_UNOBSERVED", evidence)
    return Decision("PASS", "APPLICABLE_CHECKS_PASS", evidence)


def prescreen(detail: dict) -> Decision | None:
    """低成本预筛：全段夏普 < 0.5 或厂字型（Flat-PnL）直接排除，返回 Decision 或 None。

    依据：王哥 skill + 管理员发帖 + 社区共识（JR23144「自动剔除厂 Alpha」、ZS59763「批量隐藏厂」、
    JG21054「近两年 Sharpe 为 0 即厂」）与项目 ra_evaluator Gate 0（active_years<8 / flat streak>=200）。
      - 全段 Sharpe < 0.5                       → EXCLUDED_LOW_SHARPE
      - 厂字型（近两年 Sharpe 为 0 / 有效年份<8 / 平坦≥200天） → EXCLUDED_FACTORY
    """
    isd = detail.get("is") or {}
    sharpe = number(isd.get("sharpe"))
    if sharpe is not None and sharpe < MIN_SHARPE:
        return Decision("EXCLUDED_LOW_SHARPE", "SHARPE_BELOW_0.5", {"sharpe": sharpe})
    two_year = next((row for row in check_rows(detail) if row.get("name") == "LOW_2Y_SHARPE"), None)
    if two_year is not None and number(two_year.get("value")) == 0:
        return Decision("EXCLUDED_FACTORY", "TWO_YEAR_SHARPE_ZERO", {"two_year_sharpe": 0})
    active_years = detail.get("active_years")
    if isinstance(active_years, int) and active_years < MIN_ACTIVE_YEARS:
        return Decision("EXCLUDED_FACTORY", "FLAT_ACTIVE_YEARS", {"active_years": active_years})
    max_flat = detail.get("max_flat_streak_days")
    if isinstance(max_flat, int) and max_flat >= MAX_FLAT_STREAK_DAYS:
        return Decision("EXCLUDED_FACTORY", "FLAT_PNL_STREAK", {"max_flat_streak_days": max_flat})
    return None


def correlation(value, limit: float, evidence: dict) -> Decision:
    value = number(value)
    evidence = {**evidence, "value": value, "limit": limit}
    if value is None:
        return Decision("PENDING", "CORRELATION_UNOBSERVED", evidence)
    if value >= limit:
        return Decision("FAIL", "CORRELATION_ABOVE_LIMIT", evidence)
    return Decision("PASS", "CORRELATION_BELOW_LIMIT", evidence)


def ra_final(checks: list[dict], hard: Decision, sc: Decision, pc: Decision, *, atom: bool = False) -> Decision:
    evidence = {"sc": sc.evidence.get("value"), "pc": pc.evidence.get("value"), "checks": checks,
                "alpha_type": "ATOM" if atom else "RA"}
    if hard.state != "PASS":
        return Decision("OPTIMIZE_HARD" if hard.state == "FAIL" else "PENDING_HARD", hard.reason, evidence)
    if sc.state != "PASS":
        return Decision("SC_FAILED" if sc.state == "FAIL" else "PENDING_SC", sc.reason, evidence)
    if pc.state == "PENDING":
        return Decision("PENDING_PC", pc.reason, evidence)
    rows = {row["name"]: row for row in checks if row["name"] in CORRELATION | ATOM_CHECKS | {"REGULAR_SUBMISSION"}}
    if rows.get("SELF_CORRELATION", {}).get("result") == "FAIL":
        return Decision("SC_FAILED", "OFFICIAL_SELF_CORRELATION_FAIL", evidence)
    if rows.get("SELF_CORRELATION", {}).get("result") != "PASS":
        return Decision("PENDING_FINAL", "OFFICIAL_SC_UNCONFIRMED", evidence)
    prod = rows.get("PROD_CORRELATION", {}).get("result")
    atom_results = [rows[name].get("result") for name in sorted(ATOM_CHECKS) if name in rows]
    regular = (
        "PASS" if (atom and (rows.get("REGULAR_SUBMISSION", {}).get("result") == "PASS" or "PASS" in atom_results))
        else ("FAIL" if (atom and "FAIL" in atom_results and rows.get("REGULAR_SUBMISSION", {}).get("result") != "PASS")
              else rows.get("REGULAR_SUBMISSION", {}).get("result"))
    )
    if pc.state == "FAIL" and ((prod == "PASS" and regular == "PASS") or (
        prod == "FAIL" and regular == "PASS"
        and rows.get("POWER_POOL_CORRELATION", {}).get("result") not in {"FAIL", "PENDING", "ERROR"}
    )):
        return Decision("PC_RESCUE", "ONLY_PC_ABOVE_PROJECT_LIMIT", evidence, ("SC_PASS",))
    if regular == "FAIL" or prod == "FAIL":
        if pc.state == "FAIL" and regular == "FAIL" and prod == "FAIL":
            return Decision("PENDING_FINAL", "REGULAR_FAILURE_CAUSE_UNCONFIRMED", evidence)
        if rows.get("POWER_POOL_CORRELATION", {}).get("result") in {"FAIL", "PENDING", "ERROR"}:
            return Decision("PENDING_FINAL", "PPA_FIRST_ATTRIBUTION_UNCONFIRMED", evidence)
        return Decision("FINAL_BLOCKED", "OFFICIAL_REGULAR_OR_PROD_FAILED", evidence)
    if pc.state != "PASS" or prod != "PASS" or regular != "PASS":
        return Decision("PENDING_FINAL", "OFFICIAL_RA_FINAL_UNCONFIRMED", evidence)
    return Decision("POOL_CHECK", "ATOM_FINAL_PASSED" if atom else "RA_FINAL_PASSED", evidence)


def atom_precheck(structure: Structure, datasets: dict[str, str], detail: dict, checks: list[dict]) -> Decision:
    fields = sorted(set(structure.fields) - ATOM_GROUPS)
    by_field = {name: datasets.get(name) for name in fields}
    evidence = {"fields": by_field}
    if set(structure.operators) & {"inst_pnl", "convert"} or not fields:
        return Decision("STRUCTURE_FAILED", "ATOM_DISALLOWED_DATA_USAGE", evidence)
    known = {value for value in by_field.values() if value}
    confirmed = ATOM_CLASS in classes(detail)
    if len(known) > 1:
        return Decision("PENDING_STRUCTURE" if confirmed else "STRUCTURE_FAILED", "MULTIPLE_DATASETS", evidence)
    if not confirmed or any(value is None for value in by_field.values()):
        return Decision("PENDING_STRUCTURE", "SINGLE_DATASET_NOT_CONFIRMED", evidence)
    two_year = next((row for row in checks if row["name"] == "LOW_2Y_SHARPE"), {})
    evidence["two_year"] = two_year
    if number(two_year.get("value")) is None or number(two_year.get("limit")) is None:
        return Decision("PENDING_2Y", "ATOM_2Y_EVIDENCE_MISSING", evidence)
    if two_year.get("result") in {"FAIL", "WARNING"}:
        return Decision("OPTIMIZE_2Y", "ATOM_2Y_BELOW_LIMIT", evidence)
    if two_year.get("result") != "PASS":
        return Decision("PENDING_2Y", "ATOM_2Y_UNCONFIRMED", evidence)
    return Decision("ATOM_CHECK", "SINGLE_DATASET_AND_2Y_CONFIRMED", evidence)


def atom_final(pre: Decision, hard: Decision, sc: Decision, pc: Decision, checks: list[dict]) -> Decision:
    if pre.state != "ATOM_CHECK":
        return pre
    evidence = {**pre.evidence, "hard": hard.evidence, "sc": sc.evidence, "pc": pc.evidence, "checks": checks}
    if hard.state != "PASS":
        return Decision("OPTIMIZE_HARD" if hard.state == "FAIL" else "PENDING_HARD", hard.reason, evidence)
    if sc.state != "PASS" or pc.state != "PASS":
        return Decision("CORRELATION_FAILED" if "FAIL" in {sc.state, pc.state} else "PENDING_CORRELATION",
                        "ATOM_SC_OR_PC_NOT_PASSED", evidence)
    rows = {row["name"]: row.get("result") for row in checks}
    route = [rows[name] for name in sorted(ATOM_CHECKS) if name in rows] or [rows.get("REGULAR_SUBMISSION")]
    if set(route) == {"PASS"} and all(rows.get(name) == "PASS" for name in {"SELF_CORRELATION", "PROD_CORRELATION"}):
        return Decision("READY", "ATOM_FINAL_PASSED", evidence, ("ATOM_Useful",))
    if "FAIL" in route or any(rows.get(name) == "FAIL" for name in {"SELF_CORRELATION", "PROD_CORRELATION"}):
        return Decision("FINAL_BLOCKED", "OFFICIAL_ATOM_TEST_FAILED", evidence)
    return Decision("PENDING_FINAL", "OFFICIAL_ATOM_FINAL_UNCONFIRMED", evidence)


def ppa_precheck(structure: Structure, detail: dict, checks: list[dict], themes: list[dict], now: datetime) -> Decision:
    fields = sorted(set(structure.fields) - PPA_GROUPS)
    ops = structure.counted_ops
    evidence = {"fields": fields, "total_ops": len(ops), "unique_ops": len(set(ops))}
    sharpe = number((detail.get("is") or {}).get("sharpe"))
    if len(ops) > 8 or len(fields) > 3 or (sharpe is not None and sharpe < 1.0):
        return Decision("STRUCTURE_FAILED", "PPA_OPERATOR_FIELD_OR_SHARPE_LIMIT", evidence)
    if sharpe is None:
        return Decision("PENDING_HARD", "PPA_SHARPE_UNOBSERVED", evidence)
    active = [theme for theme in themes if theme["starts_at"] <= now < theme["ends_at"]]
    if not active:
        return Decision("PENDING_THEME", "ACTIVE_THEME_UNVERIFIED", evidence)
    settings = detail.get("settings") or {}
    matches = [theme for theme in active if settings.get("region") in theme["regions"] and (
        not theme["universes"] or settings.get("universe") in theme["universes"]
    )]
    if not matches:
        return Decision("THEME_MISMATCH", "THEME_REGION_OR_UNIVERSE_MISMATCH", evidence)
    matching_ids = {theme["id"] for theme in matches}
    observed = [(theme["id"], row.get("result")) for row in checks if row["name"] == "MATCHES_THEMES"
                for theme in (row.get("themes") or []) if isinstance(theme, dict) and theme.get("id") in matching_ids]
    passed = sorted({theme_id for theme_id, result in observed if result == "PASS"})
    evidence["theme_checks"] = observed
    if not passed:
        if matching_ids == {theme_id for theme_id, result in observed if result in {"FAIL", "WARNING"}}:
            return Decision("THEME_MISMATCH", "PLATFORM_THEME_CHECK_FAILED", evidence)
        return Decision("PENDING_THEME", "PLATFORM_THEME_MATCH_UNCONFIRMED", evidence)
    evidence["theme_ids"] = passed
    return Decision("PPA_CHECK", "PPA_STRUCTURE_AND_THEME_PASSED", evidence)


def ppa_final(pre: Decision, detail: dict, checks: list[dict], ppac: Decision, ra: Decision, atom: Decision,
              quota: dict, now: datetime) -> Decision:
    if pre.state != "PPA_CHECK":
        return pre
    evidence = {**pre.evidence, "ppac": ppac.evidence, "checks": checks}
    description = (detail.get("regular") or {}).get("description") or detail.get("description") or ""
    if len(description.strip()) < 100:
        return Decision("DESCRIPTION_NEEDED", "PPA_DESCRIPTION_TOO_SHORT", evidence)
    region = (detail.get("settings") or {}).get("region")
    hard = quality_checks(checks, PPA_REQUIRED | REGION_REQUIRED.get(region, set()), ADVISORY | CORRELATION | ATOM_CHECKS | {
        "REGULAR_SUBMISSION", "POWER_POOL_SUBMISSION", "LOW_FITNESS", "IS_LADDER_SHARPE", "LOW_2Y_SHARPE", "DATA_DIVERSITY"
    })
    official_ppac = {row.get("result") for row in checks if row["name"] == "POWER_POOL_CORRELATION"}
    ppa_submit = {row.get("result") for row in checks if row["name"] == "POWER_POOL_SUBMISSION"}
    if hard.state == "FAIL" or "FAIL" in official_ppac or "FAIL" in ppa_submit:
        return Decision("FINAL_BLOCKED", "PPA_QUALITY_OR_OFFICIAL_CHECK_FAILED", evidence)
    if hard.state != "PASS" or ppac.state == "PENDING" or official_ppac != {"PASS"}:
        return Decision("PENDING_FINAL", "PPA_FINAL_OR_PPAC_UNCONFIRMED", evidence)
    if ppa_submit and ppa_submit != {"PASS"}:
        return Decision("PENDING_FINAL", "POWER_POOL_SUBMISSION_UNCONFIRMED", evidence)
    if PPA_CLASS not in classes(detail) and ppa_submit != {"PASS"}:
        return Decision("PENDING_FINAL", "POWER_POOL_ELIGIBILITY_UNCONFIRMED", evidence)
    evidence["official_ppac_exception"] = ppac.state == "FAIL"
    ra_check = next((row.get("result") for row in checks if row["name"] == "REGULAR_SUBMISSION"), None)
    atom_check = {row.get("result") for row in checks if row["name"] in ATOM_CHECKS}
    if ra_check == "PASS" or atom_check == {"PASS"} or atom.state == "READY" or ra.state == "READY":
        evidence["path"] = "HYBRID"
    elif ra_check == "FAIL" and (ATOM_CLASS not in classes(detail) or atom_check == {"FAIL"}):
        evidence["path"] = "PURE"
        entry = quota.get(region)
        if not entry or not entry["observed_at"] <= now < entry["observed_at"] + timedelta(minutes=30):
            return Decision("PENDING_QUOTA", "PPA_QUOTA_UNVERIFIED", evidence)
        if entry["remaining"] < 1:
            return Decision("QUOTA_BLOCKED", "PPA_QUOTA_EXHAUSTED", evidence)
    else:
        return Decision("PENDING_FINAL", "PPA_SUBMISSION_PATH_UNCONFIRMED", evidence)
    evidence["quota_region"] = (detail.get("settings") or {}).get("region")
    return Decision("READY", "PPA_FINAL_PASSED", evidence, ("PPA_Useful",))
