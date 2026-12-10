"""D1-Only 4-Gate Regular Alpha & Power Pool Evaluator.

Implements:
- Gate 0: Flat-PnL "厂字型" kill (<8 active non-zero Sharpe years or >=200 consecutive flat PnL days)
- Gate 1: Signal discovery (IS Sharpe > 0.8; auto sign-flip trigger if Sharpe < -1.2)
- Gate 2: Profitability & regional Margin floor (correctly converts API decimal 0.0010 -> 10.0 bp)
- Gate 3 (Tier-1): Official D1 IS minimum checks (non-CHN vs CHN vs ASI vs ATOM 2Y vs PPA)
- Gate 4 (Tier-2): Local SC pass + remote numeric PC pass + read-only check PASS -> CANDIDATE_FOR_MANUAL_REVIEW
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Optional

import numpy as np
import pandas as pd

from wq_research_v2.config_loader import load_d1_thresholds

BLOCKING_WARNING_CHECKS = {
    "CONCENTRATED_WEIGHT",
    "LOW_2Y_SHARPE",
    "IS_LADDER_SHARPE",
    "LOW_SUB_UNIVERSE_SHARPE",
    "LOW_ASI_JPN_SHARPE",
    "LOW_ROBUST_UNIVERSE_SHARPE",
    "LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO",
    "LOW_ROBUST_UNIVERSE_RETURNS",
    "LOW_GLB_AMER_SHARPE",
    "LOW_GLB_APAC_SHARPE",
    "LOW_GLB_EMEA_SHARPE",
    "LOW_RETURNS",
}
NON_BLOCKING_EVAL_CHECKS = {
    "SELF_CORRELATION",
    "PROD_CORRELATION",
    "POWER_POOL_CORRELATION",
    "MATCHES_COMPETITION",
    "MATCHES_THEMES",
    "MATCHES_PYRAMID",
    "MATCHES_CLASSIFICATION",
    "OSMOSIS_ALLOCATION",
    "CLUSTER_TEST",
    "POOL_ORTHOGONAL",
    "REVERSION_COMPONENT",
    "UNITS",
    "DATA_DIVERSITY",
    "REGULAR_SUBMISSION",
    "POWER_POOL_SUBMISSION",
    "ATOM_SUBMISSION",
    "SINGLE_DATA_SET_SUBMISSION",
}


def margin_to_bps(margin_decimal: Optional[float]) -> Optional[float]:
    if margin_decimal is None or not math.isfinite(float(margin_decimal)):
        return None
    return round(float(margin_decimal) * 10_000.0, 2)


def evaluate_turnover_action(
    turnover: Optional[float],
    *,
    expression: str = "",
    region: str = "USA",
    high_turnover_trigger: float = 0.18,
    low_turnover_skip: float = 0.08,
) -> dict[str, Any]:
    """Universal Turnover Reduction Decision Rule (applies across ALL tracks/workflows).

    Synthesizes Wang Ge skill + Top100 Advisors + BRAIN AlphaTest rules + Decision #3 red lines:
    - `turnover < low_turnover_skip` (default < 8%): `SKIP_LOW_TURNOVER` — do NOT add extra decay/hump/tvr ops
      (avoids diluting Sharpe or hitting LOW_TURNOVER < 1% failure).
    - `low_turnover_skip <= turnover <= high_turnover_trigger` (8%..18%): `KEEP_NORMAL` — no mandatory reduction.
    - `turnover > high_turnover_trigger` (> 18%): `REDUCE_HIGH_TURNOVER` — apply controlled-variable single-axis
      reduction ladder (with `maxTrade="ON"` mandatory across Stage 2-4):
        1) Decay sweep `decay in {0, 5, 10, 20}` (Stage 1-2 locked to 0; Stage 3+ picks from {5, 10, 20})
        2) Pre-rank or post-min smoothing (`ts_decay_linear(..., 5/10/20)` / `ts_mean(..., 5/10/20)`)
        3) Stage 3-4 canonical `maxTrade="ON"` + `ts_target_tvr_decay(alpha, lambda_min=0, lambda_max=1, target_tvr=0.02)`
           (or `ts_target_tvr_hump`, never `lambda_max > 1`)
        4) `hump(..., hump=0.01)` ONLY if expression does NOT contain `tail(..., newval=0)` and region != ASI.
      NEVER uses `trade_when` (permanently banned by Decision #3).
    """
    if turnover is None or not math.isfinite(float(turnover)):
        return {"action": "UNKNOWN_TURNOVER", "turnover": None, "recommended_steps": [], "forbidden_ops": ["trade_when"]}
    tvr = float(turnover)
    if tvr < float(low_turnover_skip):
        return {
            "action": "SKIP_LOW_TURNOVER",
            "turnover": round(tvr, 4),
            "reason": f"TO={tvr:.4f} < {low_turnover_skip:.2f}（换手率已偏低，跳过降换手步骤以防稀释 Sharpe 或触发 LOW_TURNOVER）",
            "recommended_steps": [],
            "forbidden_ops": ["trade_when", "hump", "ts_target_tvr_decay"],
        }
    if tvr <= float(high_turnover_trigger):
        return {
            "action": "KEEP_NORMAL",
            "turnover": round(tvr, 4),
            "reason": f"TO={tvr:.4f} 处于健康区间 [{low_turnover_skip:.2f}, {high_turnover_trigger:.2f}]，Stage 2-4 保持 maxTrade='ON'，仅在 Fitness<1.0 且 TO>0.125 时轻试 decay ∈ {{5,10,20}}",
            "recommended_steps": ["stage2_to_4_maxTrade_ON", "optional_decay_poll_0_5_10_20"],
            "forbidden_ops": ["trade_when"],
        }
    expr_low = (expression or "").lower()
    has_tail_zero = "tail(" in expr_low and "newval=0" in expr_low.replace(" ", "")
    steps = [
        "1) 设置层 maxTrade='ON'（Stage 2-4 默认开启）：限制单日交易尖峰并与 TVR 算子协同压测",
        "2) 设置层 decay ∈ {0, 5, 10, 20}（Stage 1-2 锁定 0，Stage 3+ 选用 5/10/20，王哥防断崖检验）",
        "3) Stage 3-4 首选自适应 TVR：maxTrade='ON' + ts_target_tvr_decay(alpha, lambda_min=0, lambda_max=1, target_tvr=0.02)（可调 0.02..0.15）",
        "4) 自适应 TVR 死区备选：ts_target_tvr_hump(alpha, lambda_min=0, lambda_max=1, target_tvr=0.02..0.15)（EUR/TOP2500 避开嵌套 if_else）",
        "5) 时序线性衰减：ts_decay_linear(x, 5/10/20)（前置或融合后，先衰减再 rank/group_rank）",
        "6) 滚动平滑与回填：ts_mean(x, 5/10/20) / ts_sum(x, 5/10/20) + ts_backfill(x, 21/66) 消稀疏假换手",
        "7) 流动性分层衰减与极值截断：if_else(rank(adv20)>0.5, ts_decay_linear(x,5), ts_decay_linear(x,20)) + winsorize/tail/truncation",
        "8) 离散分档与宽中性化切换：bucket(...) 稳定档位，或切换 COUNTRY/SECTOR/MARKET/CROWDING/SLOW 中性化",
    ]
    forbidden = [
        "trade_when",
        "ts_target_tvr_decay(lambda_max>1)",
        "ts_target_tvr_delta_limit(missing_at_gold)",
        "hump_decay(missing_at_gold)",
        "ts_decay_exp_window(missing_at_gold)",
    ]
    if has_tail_zero or region.upper() == "ASI":
        forbidden.append("hump(outside tail newval=0 or ASI MINVOL1M)")
    else:
        steps.append("9) 固定死区去抖：hump(x, hump=0.01)（仅限无 tail(..., newval=0) 外壳且非 ASI MINVOL1M）")
    return {
        "action": "REDUCE_HIGH_TURNOVER",
        "turnover": round(tvr, 4),
        "reason": f"TO={tvr:.4f} > {high_turnover_trigger:.2f}（高换手拖累 Fitness/Margin，执行单变量降换手梯队）",
        "recommended_steps": steps,
        "forbidden_ops": forbidden,
    }


def detect_flat_pnl_streak(pnl_series: Optional[pd.Series]) -> int:
    """Return longest run of consecutive identical non-zero daily PnL (diff == 0)."""
    if pnl_series is None or len(pnl_series) < 2:
        return 0
    vals = np.asarray(pnl_series.dropna().values, dtype="float64")
    if len(vals) < 2:
        return 0
    diffs = np.diff(vals)
    max_run = 0
    cur = 0
    for d in diffs:
        if abs(d) < 1e-12:
            cur += 1
            if cur > max_run:
                max_run = cur
        else:
            cur = 0
    return max_run


@dataclass
class GateEvaluation:
    alpha_id: str
    region: str
    delay: int
    gate_status: str
    margin_bp: Optional[float]
    meets_regional_margin: bool
    needs_sign_flip: bool
    tier1_passed: bool
    tier2_passed: bool
    failed_checks: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    alpha_type: str = "RA"


class D1RAEvaluator:
    """Evaluates D1 Regular Alpha (and optional D1 PPA) progression across Gates 0–4."""

    def __init__(self) -> None:
        self.cfg = load_d1_thresholds()
        self.gates = self.cfg["stage_gates"]
        self.margin_floors = self.cfg["regional_margin_floor_decimal"]

    def evaluate(
        self,
        alpha_id: str,
        *,
        region: str,
        delay: int,
        sharpe: Optional[float],
        fitness: Optional[float],
        turnover: Optional[float],
        margin: Optional[float],
        returns: Optional[float] = None,
        long_count: Optional[int] = None,
        short_count: Optional[int] = None,
        active_years: Optional[int] = None,
        max_flat_streak_days: Optional[int] = None,
        is_checks: Optional[list[dict[str, Any]]] = None,
        sc_state: Optional[str] = None,
        pc_status: Optional[str] = None,
        check_status: Optional[str] = None,
        is_ppa: bool = False,
        alpha_type: Optional[str] = None,
        reverse_sharpe: Optional[float] = None,
    ) -> GateEvaluation:
        if delay != 1:
            raise ValueError(f"D1-Only violation: delay={delay}")

        reg = region.upper()
        check_names = {str(chk.get("name", "")) for chk in (is_checks or []) if isinstance(chk, dict)}
        if alpha_type is not None:
            resolved_type = "ATOM" if str(alpha_type).strip().upper() == "ATOM" else "RA"
        elif "LOW_2Y_SHARPE" in check_names and "IS_LADDER_SHARPE" not in check_names:
            resolved_type = "ATOM"
        else:
            resolved_type = "RA"
        if is_ppa:
            resolved_type = "PPA"
        m_bp = margin_to_bps(margin)
        m_floor = float(self.margin_floors.get(reg, 0.0010))
        meets_margin = (margin is not None) and (float(margin) >= m_floor)
        notes: list[str] = []
        failed: list[str] = []

        # Gate 0: Flat-PnL / zero-position kill
        if (long_count is not None and short_count is not None) and (long_count + short_count == 0):
            return GateEvaluation(alpha_id, reg, 1, "GATE0_REJECTED_FLAT", m_bp, meets_margin, False, False, False, ["ZERO_POSITIONS"], ["Zero long+short positions"], resolved_type)
        if active_years is not None and active_years < int(self.gates["gate0_min_active_years"]):
            return GateEvaluation(alpha_id, reg, 1, "GATE0_REJECTED_FLAT", m_bp, meets_margin, False, False, False, ["FLAT_ACTIVE_YEARS"], [f"Active years {active_years} < 8"], resolved_type)
        if max_flat_streak_days is not None and max_flat_streak_days >= int(self.gates["gate0_max_flat_pnl_streak_days"]):
            return GateEvaluation(alpha_id, reg, 1, "GATE0_REJECTED_FLAT", m_bp, meets_margin, False, False, False, ["FLAT_PNL_STREAK"], [f"Flat PnL streak {max_flat_streak_days} >= 200 days"], resolved_type)

        sh = float(sharpe) if sharpe is not None and math.isfinite(float(sharpe)) else None
        fit = float(fitness) if fitness is not None and math.isfinite(float(fitness)) else None
        tvr = float(turnover) if turnover is not None and math.isfinite(float(turnover)) else None
        ret = float(returns) if returns is not None and math.isfinite(float(returns)) else None

        rev_sh = (
            float(reverse_sharpe)
            if reverse_sharpe is not None and math.isfinite(float(reverse_sharpe))
            else None
        )
        flip_lt = float(self.gates["gate1_auto_flip_sharpe_lt"])
        gate1_gt = float(self.gates["gate1_sharpe_gt"])
        if reg == "CHN":
            # CHN/TOP2000U high short-borrow cost (~4-6%/yr) produces dual-negative (-1.5..-2.5)
            # on zero-signal alphas; never auto-flip on negative Sharpe alone.
            if sh is not None and sh < flip_lt:
                if rev_sh is None:
                    needs_flip = False
                    notes.append(
                        f"CHN short-cost mirage guard: Sharpe {sh:.2f} < {flip_lt:.2f} without paired reverse(x) check; skip blind auto-flip"
                    )
                elif rev_sh <= gate1_gt:
                    needs_flip = False
                    notes.append(
                        f"CHN_DUAL_NEGATIVE_MIRAGE: +x={sh:.2f}, reverse(x)={rev_sh:.2f}; reject flip"
                    )
                else:
                    needs_flip = True
                    notes.append(
                        f"CHN verified asymmetric flip: +x={sh:.2f}, reverse(x)={rev_sh:.2f} > {gate1_gt:.2f}"
                    )
            else:
                needs_flip = False
        else:
            needs_flip = (sh is not None) and (sh < flip_lt) and (rev_sh is None or rev_sh > gate1_gt)
        if sh is None or sh <= gate1_gt:
            if needs_flip and reg != "CHN":
                notes.append(f"Auto sign-flip trigger: Sharpe {sh:.2f} < -1.20 -> test reverse(expr)")
            return GateEvaluation(alpha_id, reg, 1, "BELOW_GATE1", m_bp, meets_margin, needs_flip, False, False, ["SHARPE_LE_0.8"], notes, resolved_type)

        # Tier-1 official D1 minimum checks
        if is_ppa:
            pp = self.cfg["power_pool_d1"]
            if sh < float(pp["sharpe_ge"]):
                failed.append("PPA_LOW_SHARPE")
        elif reg == "CHN":
            c = self.cfg["regular_d1"]["chn"]
            if sh < float(c["sharpe_ge"]):
                failed.append("CHN_LOW_SHARPE")
            if fit is None or fit < float(c["fitness_ge"]):
                failed.append("CHN_LOW_FITNESS")
            if ret is None or ret < float(c["returns_ge"]):
                failed.append("CHN_LOW_RETURNS")
            if tvr is None or not (float(c["turnover_gt"]) < tvr < float(c["turnover_lt"])):
                failed.append("CHN_TURNOVER")
        else:
            nc = self.cfg["regular_d1"]["non_chn"]
            if sh <= float(nc["sharpe_gt"]):
                failed.append("LOW_SHARPE")
            if fit is None or fit <= float(nc["fitness_gt"]):
                failed.append("LOW_FITNESS")
            if tvr is None or not (float(nc["turnover_gt"]) < tvr < float(nc["turnover_lt"])):
                failed.append("TURNOVER")

        # Inspect platform is.checks (independent of SC/PC; strictly differentiate ATOM vs RA stability check)
        omitted_stability = "IS_LADDER_SHARPE" if resolved_type == "ATOM" else "LOW_2Y_SHARPE"
        for chk in (is_checks or []):
            name = str(chk.get("name", ""))
            res = str(chk.get("result", "")).upper()
            if (
                name in NON_BLOCKING_EVAL_CHECKS
                or name.startswith("HT_")
                or (not is_ppa and name == omitted_stability)
            ):
                continue
            if res == "FAIL":
                failed.append(name)
            elif res == "WARNING" and name in BLOCKING_WARNING_CHECKS:
                failed.append(f"{name}:WARNING")

        if not meets_margin:
            notes.append(f"Margin {m_bp}bp below {reg} empirical floor {m_floor*10000:.0f}bp")

        tier1_pass = len(failed) == 0
        if not tier1_pass:
            gate = "GATE2_IMPROVING" if (ret is None or ret > 0) else "GATE1_POOL_SH08"
            return GateEvaluation(alpha_id, reg, 1, gate, m_bp, meets_margin, False, False, False, failed, notes, resolved_type)

        # Tier-2: SC + remote PC + read-only submission check
        sc_ok = sc_state in ("SC_READY_PASS", "NO_PEERS_IN_REGION")
        pc_ok = pc_status == "PC_READY_PASS"
        chk_ok = check_status in (None, "PASS")
        tier2_pass = sc_ok and pc_ok and chk_ok
        final_gate = "GATE4_CANDIDATE_FOR_MANUAL_REVIEW" if tier2_pass else "GATE3_TIER1_PASS"
        return GateEvaluation(alpha_id, reg, 1, final_gate, m_bp, meets_margin, False, True, tier2_pass, [], notes, resolved_type)


def diagnose_double2_fitness_levers(
    sharpe: Optional[float],
    fitness: Optional[float],
    returns: Optional[float],
    turnover: Optional[float],
    *,
    sharpe_target: float = 2.0,
    fitness_target: float = 2.0,
    tvr_kink: float = 0.125,
) -> dict[str, Any]:
    """Decompose Fitness = Sharpe * sqrt(|Returns| / max(Turnover, 0.125)) to pick the highest-leverage Double-2 axis."""
    sh = float(sharpe) if sharpe is not None and math.isfinite(float(sharpe)) else None
    fit = float(fitness) if fitness is not None and math.isfinite(float(fitness)) else None
    ret = abs(float(returns)) if returns is not None and math.isfinite(float(returns)) else None
    tvr = float(turnover) if turnover is not None and math.isfinite(float(turnover)) else None

    if sh is not None and fit is not None and sh > sharpe_target and fit > fitness_target:
        return {
            "is_double2": True,
            "primary_lever": "DOUBLE2_ACHIEVED",
            "implied_fitness_at_kink": fit,
            "required_returns_at_current_tvr": None,
            "note": f"DOUBLE2_EXCELLENT: Sharpe={sh:.2f} > {sharpe_target}, Fitness={fit:.2f} > {fitness_target}",
        }

    eff_tvr = max(tvr, tvr_kink) if tvr is not None else tvr_kink
    implied_fit_kink = (sh * math.sqrt(ret / tvr_kink)) if (sh is not None and sh > 0 and ret is not None) else None
    req_ret_now = (
        eff_tvr * ((fitness_target / sh) ** 2)
        if (sh is not None and sh > 0)
        else None
    )

    if sh is None or sh <= sharpe_target:
        primary = "RAISE_SHARPE_FIRST"
        note = "Sharpe <= 2.0: lift Sharpe via backfill/window alignment/dual-branch min(rank(A),rank(B)) before or alongside Fitness tuning"
    elif tvr is not None and tvr > tvr_kink and implied_fit_kink is not None and implied_fit_kink > fitness_target:
        primary = "LOWER_TURNOVER_TO_KINK"
        note = (
            f"TVR={tvr:.3f} > {tvr_kink}: cutting TVR toward {tvr_kink} alone projects Fitness~{implied_fit_kink:.2f} > {fitness_target} "
            f"(use maxTrade='ON' + ts_target_tvr_decay/decay/wider neut)"
        )
    elif tvr is not None and tvr > tvr_kink:
        primary = "LOWER_TURNOVER_AND_LIFT_RETURNS"
        note = (
            f"TVR={tvr:.3f} > {tvr_kink} and |Returns|={ret if ret is not None else 'NA'}: "
            f"first lower TVR toward {tvr_kink}, then lift |Returns| (wider truncation/neut/signed_power)"
        )
    else:
        primary = "LIFT_RETURNS_AT_KINK"
        note = (
            f"TVR={tvr if tvr is not None else 'NA'} already <= {tvr_kink} (denominator locked): "
            f"lift |Returns| above {req_ret_now:.3f} via truncation 0.06-0.08 / wider neut / signed_power / zscore without losing Sharpe > 2"
            if req_ret_now is not None
            else "TVR already <= 0.125: lift |Returns| or Sharpe to push Fitness > 2.0"
        )

    return {
        "is_double2": False,
        "primary_lever": primary,
        "implied_fitness_at_kink": round(implied_fit_kink, 4) if implied_fit_kink is not None else None,
        "required_returns_at_current_tvr": round(req_ret_now, 4) if req_ret_now is not None else None,
        "note": note,
    }
