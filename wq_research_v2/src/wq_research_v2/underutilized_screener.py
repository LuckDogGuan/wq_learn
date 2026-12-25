"""Curated high-quality `underutilized` D1 field screener & benchmark batch planner.

Design principles (user-mandated 2026-12-23):
1. Five-region hard lock: EUR, USA, GBR, GLB, ASI only.
2. Curated quality screening: do NOT blindly backtest all 200k+ underutilized fields;
   filter by type (MATRIX/VECTOR only), coverage, dateCoverage, crowding sweet-spot,
   dataset scoreboard blacklists, unlit pyramid categories (<3), and per-dataset caps.
3. Benchmark sizing without daily hard cap:
   - `daily_benchmark_sims = 5000` is used purely as a sizing/runway benchmark (~5,000/day).
   - `daily_hard_cap = None` / `unlimited_daily_run = True` (underutilized fields do not
     consume regular billed daily quota and have no artificial daily execution ceiling).
   - Low priority (`priority = 90` with `ROLL-99-UNDER-*` cycle 99) so regular S34/S12
     queues always run ahead.
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable, Optional

from wq_research_v2.config_loader import CONFIG_DIR, REPO_ROOT
from wq_research_v2.expr_validator import ExprValidator
from wq_research_v2.region_template_adapter import is_template_physically_adapted

ALLOWED_REGIONS: tuple[str, ...] = ("EUR", "USA", "GBR", "GLB", "ASI")
ACTIVE_COORDINATES: tuple[tuple[str, str], ...] = (
    ("EUR", "TOP2500"),
    ("EUR", "TOP1200"),
    ("USA", "TOP3000"),
    ("GBR", "TOP700"),
    ("GLB", "TOPDIV3000"),
    ("GLB", "TOP3000"),
    ("ASI", "MINVOL1M"),
)

DEFAULT_DAILY_BENCHMARK_SIMS = 5000
UNDERUTILIZED_DAILY_HARD_CAP: Optional[int] = None
UNDERUTILIZED_UNLIMITED_DAILY_RUN = True
UNDERUTILIZED_DEFAULT_PRIORITY = 90
UNDERUTILIZED_BATCH_CYCLE = 99

DEFAULT_CATALOG_XLSX = REPO_ROOT / "docs" / "data大师-游戏王版-1220.xlsx"
DEFAULT_SCOREBOARD_PATH = CONFIG_DIR / "dataset_scoreboard.json"
DEFAULT_TEMPLATES_PATH = CONFIG_DIR / "underutilized_templates.json"

# Unlit (<3 submitted) categories per region as of 2026-12-23
UNLIT_CATEGORIES_BY_REGION: dict[str, tuple[str, ...]] = {
    "EUR": ("analyst", "earnings", "imbalance", "insiders", "institutions", "macro", "news", "sentiment", "socialmedia", "shortinterest", "option"),
    "USA": ("earnings", "imbalance", "insiders", "institutions", "macro", "model", "news", "option", "pv", "risk", "sentiment", "shortinterest", "socialmedia"),
    "GBR": ("earnings", "imbalance", "insiders", "institutions", "macro", "news", "option", "pv", "risk", "shortinterest", "socialmedia"),
    "GLB": ("analyst", "earnings", "insiders", "institutions", "macro", "news", "sentiment", "socialmedia", "shortinterest", "option"),
    "ASI": ("analyst", "broker", "earnings", "fundamental", "insiders", "institutions", "macro", "news", "other", "pv", "risk", "sentiment", "shortinterest", "socialmedia"),
}

# Slow-updating categories benefit from 66d backfill vs 21d for daily signals
SLOW_UPDATE_CATEGORIES: frozenset[str] = frozenset({
    "fundamental", "earnings", "analyst", "insiders", "institutions", "macro", "broker",
})

# Raw PV1 / known crowded / platform-excluded fields & datasets
BANNED_FIELDS: frozenset[str] = frozenset({
    "adv20", "cap", "close", "returns", "vwap", "open", "high", "low", "volume",
    "sharesout", "split", "dividend",
    "rsk70_mfm_ase1_dsrt", "rsk60_mfm2_apac_dsrt",
    "implied_volatility_call_120", "implied_volatility_put_120",
    "implied_volatility_call_60", "implied_volatility_put_60",
    "call_breakeven_120", "put_breakeven_120",
    "lending_fee_bid_rate", "rsk70_mfm2_euetrd_anlystsn",
    "short_interest_europe_factor_score",
})

EXCLUDED_DATASETS_BY_COORD: dict[tuple[str, str], frozenset[str]] = {
    ("GLB", "TOPDIV3000"): frozenset({"techindi_model", "finnews_nlp_scores"}),
}

_JUNK_FIELD_RE = re.compile(
    r"(?:^|_)(?:id|cik|cusip|isin|sedol|ticker|permno|gvkey|figi|currency|iso|country_code|flag_id)$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class UnderutilizedScreenPolicy:
    """Quality gates and sizing rules for curated underutilized field selection."""

    allowed_regions: tuple[str, ...] = ALLOWED_REGIONS
    allowed_types: tuple[str, ...] = ("MATRIX", "VECTOR")
    min_matrix_coverage: float = 0.75
    min_matrix_date_coverage: float = 0.85
    min_vector_coverage: float = 0.55
    min_vector_date_coverage: float = 0.85
    max_alpha_count: int = 80
    allow_zero_alpha_blue_ocean: bool = True
    blue_ocean_min_coverage: float = 0.85
    blue_ocean_min_date_coverage: float = 0.90
    blue_ocean_min_pyramid_multiplier: float = 1.2
    max_fields_per_dataset: int = 8
    max_fields_per_category: int = 60
    min_quality_score: float = 55.0
    daily_benchmark_sims: int = DEFAULT_DAILY_BENCHMARK_SIMS
    daily_hard_cap: Optional[int] = UNDERUTILIZED_DAILY_HARD_CAP
    unlimited_daily_run: bool = UNDERUTILIZED_UNLIMITED_DAILY_RUN
    templates_per_field: int = 8

    def __post_init__(self) -> None:
        if self.daily_benchmark_sims <= 0:
            raise ValueError("daily_benchmark_sims must be positive")
        if self.templates_per_field <= 0:
            raise ValueError("templates_per_field must be positive")
        if self.daily_hard_cap is not None and self.daily_hard_cap <= 0:
            raise ValueError("daily_hard_cap must be None (unlimited) or positive")
        for reg in self.allowed_regions:
            if reg not in ALLOWED_REGIONS:
                raise ValueError(f"Region {reg!r} violates 5-region hard lock {ALLOWED_REGIONS}")


@dataclass(frozen=True)
class ScoredUnderutilizedField:
    field_id: str
    region: str
    universe: str
    field_type: str
    dataset_id: str
    category_id: str
    coverage: float
    date_coverage: float
    user_count: int
    alpha_count: int
    pyramid_multiplier: float
    has_theme: bool
    is_unlit_category: bool
    quality_score: float
    tier: str
    backfill_days: int
    description: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def load_scoreboard_sets(
    scoreboard_path: Path | str = DEFAULT_SCOREBOARD_PATH,
) -> tuple[dict[tuple[str, str], set[str]], dict[tuple[str, str], set[str]]]:
    """Return (blocked_datasets_by_coord, good_datasets_by_coord) from dataset_scoreboard.json."""
    path = Path(scoreboard_path)
    blocked: dict[tuple[str, str], set[str]] = defaultdict(set)
    good: dict[tuple[str, str], set[str]] = defaultdict(set)
    if not path.is_file():
        return blocked, good
    data = json.loads(path.read_text(encoding="utf-8"))
    for reg, cats in (data.get("regions") or {}).items():
        if not isinstance(cats, dict):
            continue
        for _cat, buckets in cats.items():
            if not isinstance(buckets, dict):
                continue
            for status_key in ("BLACKLISTED_DATASET", "WEAK_EARLY_STOPPED"):
                for entry in buckets.get(status_key) or ():
                    uni = str(entry.get("universe") or "").upper()
                    ds = str(entry.get("dataset_id") or "")
                    if ds:
                        blocked[(str(reg).upper(), uni)].add(ds)
            for entry in buckets.get("GOOD_DATASET") or ():
                uni = str(entry.get("universe") or "").upper()
                ds = str(entry.get("dataset_id") or "")
                if ds:
                    good[(str(reg).upper(), uni)].add(ds)
    return blocked, good


def _parse_bool_underutilized(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in ("true", "1", "yes")


def _has_theme_value(value: Any) -> bool:
    if isinstance(value, (list, tuple)):
        return len(value) > 0
    text = str(value or "").strip()
    return text not in ("", "[]", "None", "null", "nan")


def score_underutilized_row(
    row: dict[str, Any],
    *,
    policy: UnderutilizedScreenPolicy = UnderutilizedScreenPolicy(),
    blocked_datasets: Optional[dict[tuple[str, str], set[str]]] = None,
    good_datasets: Optional[dict[tuple[str, str], set[str]]] = None,
) -> Optional[ScoredUnderutilizedField]:
    """Apply hard quality gates and compute a 0-100 composite quality score.

    Returns None when the field is rejected by scope, type, coverage, crowding, or blacklist gates.
    """
    reg = str(row.get("region") or "").upper()
    if reg not in policy.allowed_regions:
        return None
    if int(row.get("delay") or 0) != 1:
        return None
    if not _parse_bool_underutilized(row.get("underutilized")):
        return None

    uni = str(row.get("universe") or "").upper()
    if (reg, uni) not in ACTIVE_COORDINATES:
        return None

    fid = str(row.get("id") or row.get("field_id") or "").strip()
    if not fid or fid in BANNED_FIELDS or _JUNK_FIELD_RE.search(fid):
        return None

    ftype = str(row.get("type") or row.get("field_type") or "").upper()
    if ftype not in policy.allowed_types:
        return None

    ds = str(row.get("dataset_id") or row.get("dataset.id") or "").strip()
    cat = str(row.get("category_id") or row.get("category.id") or "").strip().lower()
    if not ds or not cat:
        return None

    if ds in EXCLUDED_DATASETS_BY_COORD.get((reg, uni), frozenset()):
        return None
    if blocked_datasets and ds in blocked_datasets.get((reg, uni), set()):
        return None

    cov = float(row.get("coverage") or 0.0)
    dcov = float(row.get("dateCoverage") if row.get("dateCoverage") is not None else (row.get("date_coverage") or 0.0))
    uc = int(row.get("userCount") if row.get("userCount") is not None else (row.get("user_count") or 0))
    ac = int(row.get("alphaCount") if row.get("alphaCount") is not None else (row.get("alpha_count") or 0))
    pm = float(row.get("pyramidMultiplier") if row.get("pyramidMultiplier") is not None else (row.get("pyramid_multiplier") or 1.0))
    has_theme = _has_theme_value(row.get("themes"))
    desc = str(row.get("description") or "").strip()

    # Coverage & dateCoverage hard gates
    if ftype == "MATRIX":
        if cov < policy.min_matrix_coverage or dcov < policy.min_matrix_date_coverage:
            return None
    else:  # VECTOR
        if cov < policy.min_vector_coverage or dcov < policy.min_vector_date_coverage:
            return None

    # Crowding & blue-ocean gate
    if ac > policy.max_alpha_count:
        return None
    if ac == 0:
        if not policy.allow_zero_alpha_blue_ocean:
            return None
        if (
            cov < policy.blue_ocean_min_coverage
            or dcov < policy.blue_ocean_min_date_coverage
            or pm < policy.blue_ocean_min_pyramid_multiplier
        ):
            return None

    # --- Composite Quality Score (0 - 100) ---
    # 1) Coverage & history depth (0-30 pts)
    cov_pts = min(18.0, max(0.0, (cov - 0.50) / 0.50) * 18.0)
    dcov_pts = min(12.0, max(0.0, (dcov - 0.80) / 0.20) * 12.0)

    # 2) Signal proof vs low crowding (0-25 pts)
    if 1 <= ac <= 25 and uc >= 1:
        crowd_pts = 25.0 if uc <= 25 else 21.0
    elif 26 <= ac <= 50 and uc >= 1:
        crowd_pts = 18.0
    elif 51 <= ac <= 80 and uc >= 1:
        crowd_pts = 11.0
    elif ac == 0:
        crowd_pts = 15.0  # Controlled high-coverage blue-ocean
    else:
        crowd_pts = 8.0

    # 3) Pyramid multiplier + Theme + Unlit Tower bonus (0-25 pts)
    pm_pts = min(12.0, max(0.0, (pm - 1.0) / 0.5) * 12.0)
    is_unlit = cat in UNLIT_CATEGORIES_BY_REGION.get(reg, ())
    unlit_pts = 8.0 if is_unlit else 2.0
    theme_pts = 5.0 if has_theme else 0.0

    # 4) Type + Scoreboard dataset health + description clarity (0-20 pts)
    type_pts = 12.0 if ftype == "MATRIX" else 6.0
    ds_bonus = 6.0 if (good_datasets and ds in good_datasets.get((reg, uni), set())) else 2.0
    desc_pts = 2.0 if len(desc) >= 20 else 0.0

    score = round(cov_pts + dcov_pts + crowd_pts + pm_pts + unlit_pts + theme_pts + type_pts + ds_bonus + desc_pts, 2)
    if score < policy.min_quality_score:
        return None

    if score >= 80.0 and ftype == "MATRIX" and cov >= 0.85 and dcov >= 0.90:
        tier = "S_GOLD"
    elif score >= 68.0:
        tier = "A_STRONG"
    else:
        tier = "B_CURATED"

    backfill = 66 if cat in SLOW_UPDATE_CATEGORIES else 21
    return ScoredUnderutilizedField(
        field_id=fid,
        region=reg,
        universe=uni,
        field_type=ftype,
        dataset_id=ds,
        category_id=cat,
        coverage=round(cov, 4),
        date_coverage=round(dcov, 4),
        user_count=uc,
        alpha_count=ac,
        pyramid_multiplier=round(pm, 2),
        has_theme=has_theme,
        is_unlit_category=is_unlit,
        quality_score=score,
        tier=tier,
        backfill_days=backfill,
        description=desc[:200],
    )


def select_curated_underutilized_fields(
    rows: Iterable[dict[str, Any]],
    *,
    policy: UnderutilizedScreenPolicy = UnderutilizedScreenPolicy(),
    scoreboard_path: Path | str = DEFAULT_SCOREBOARD_PATH,
    target_days: float = 1.0,
) -> dict[str, Any]:
    """Screen, score, diversify, and select curated underutilized fields.

    Sized around `policy.daily_benchmark_sims * target_days` (default 5,000 sims/day benchmark)
    with NO daily hard cap (`daily_hard_cap=None`, `unlimited_daily_run=True`).
    """
    blocked_ds, good_ds = load_scoreboard_sets(scoreboard_path)
    by_coord: dict[tuple[str, str], list[ScoredUnderutilizedField]] = defaultdict(list)
    seen_key: set[tuple[str, str, str]] = set()
    scanned = 0

    for row in rows:
        scanned += 1
        scored = score_underutilized_row(
            row, policy=policy, blocked_datasets=blocked_ds, good_datasets=good_ds,
        )
        if scored is None:
            continue
        key = (scored.region, scored.universe, scored.field_id)
        if key in seen_key:
            continue
        seen_key.add(key)
        by_coord[(scored.region, scored.universe)].append(scored)

    # Sort each coordinate deterministically by quality_score desc, unlit first, coverage desc
    curated_by_coord: dict[str, list[dict[str, Any]]] = {}
    stats_by_coord: dict[str, dict[str, Any]] = {}
    total_selected_fields = 0

    for coord in ACTIVE_COORDINATES:
        candidates = by_coord.get(coord, [])
        if not candidates:
            continue
        candidates.sort(
            key=lambda x: (-x.quality_score, not x.is_unlit_category, -x.coverage, -x.pyramid_multiplier, x.field_id)
        )

        # Apply per-dataset & per-category diversity caps while round-robining unlit categories first
        ds_counts: Counter[str] = Counter()
        cat_counts: Counter[str] = Counter()
        tier_counts: Counter[str] = Counter()
        selected: list[ScoredUnderutilizedField] = []

        # Group by category preserving within-category quality order
        cat_buckets: dict[str, list[ScoredUnderutilizedField]] = defaultdict(list)
        for item in candidates:
            cat_buckets[item.category_id].append(item)

        unlit_order = [c for c in UNLIT_CATEGORIES_BY_REGION.get(coord[0], ()) if c in cat_buckets]
        lit_order = [c for c in sorted(cat_buckets.keys()) if c not in set(unlit_order)]
        cat_order = unlit_order + lit_order

        # Round-robin drain across categories so no single category dominates
        idx_map = {c: 0 for c in cat_order}
        progressed = True
        while progressed:
            progressed = False
            for c in cat_order:
                bucket = cat_buckets[c]
                while idx_map[c] < len(bucket):
                    cand = bucket[idx_map[c]]
                    idx_map[c] += 1
                    if ds_counts[cand.dataset_id] >= policy.max_fields_per_dataset:
                        continue
                    if cat_counts[cand.category_id] >= policy.max_fields_per_category:
                        break
                    ds_counts[cand.dataset_id] += 1
                    cat_counts[cand.category_id] += 1
                    tier_counts[cand.tier] += 1
                    selected.append(cand)
                    progressed = True
                    break

        coord_key = f"{coord[0]}/{coord[1]}"
        curated_by_coord[coord_key] = [x.to_dict() for x in selected]
        total_selected_fields += len(selected)
        stats_by_coord[coord_key] = {
            "qualified_before_cap": len(candidates),
            "selected_fields": len(selected),
            "estimated_sims": len(selected) * policy.templates_per_field,
            "tiers": dict(sorted(tier_counts.items())),
            "categories": dict(sorted(cat_counts.items())),
            "unique_datasets": len(ds_counts),
        }

    benchmark_sims = int(round(policy.daily_benchmark_sims * target_days))
    total_estimated_sims = total_selected_fields * policy.templates_per_field
    return {
        "schema_version": "underutilized_curated_catalog_v1",
        "policy": {
            "allowed_regions": list(policy.allowed_regions),
            "daily_benchmark_sims": policy.daily_benchmark_sims,
            "target_days": target_days,
            "target_benchmark_sims": benchmark_sims,
            "daily_hard_cap": policy.daily_hard_cap,
            "unlimited_daily_run": policy.unlimited_daily_run,
            "counts_against_daily_quota": False,
            "priority_tier": "LOW",
            "default_priority": UNDERUTILIZED_DEFAULT_PRIORITY,
            "templates_per_field": policy.templates_per_field,
            "max_fields_per_dataset": policy.max_fields_per_dataset,
            "max_fields_per_category": policy.max_fields_per_category,
            "min_quality_score": policy.min_quality_score,
        },
        "summary": {
            "rows_scanned": scanned,
            "total_selected_fields": total_selected_fields,
            "total_estimated_sims": total_estimated_sims,
            "estimated_benchmark_days": round(total_estimated_sims / policy.daily_benchmark_sims, 2),
            "by_coordinate": stats_by_coord,
        },
        "coordinates": curated_by_coord,
    }


def iter_xlsx_rows(xlsx_path: Path | str = DEFAULT_CATALOG_XLSX) -> Iterable[dict[str, Any]]:
    """Stream rows from docs/data大师-游戏王版-1220.xlsx with minimal memory footprint."""
    import openpyxl  # lazy import so unit tests on dict rows have zero heavy startup cost

    wb = openpyxl.load_workbook(str(xlsx_path), read_only=True, data_only=True)
    try:
        ws = wb[wb.sheetnames[0]]
        rows_iter = ws.iter_rows(values_only=True)
        header = next(rows_iter)
        col_names = [str(c) if c is not None else "" for c in header]
        for raw in rows_iter:
            yield {col_names[i]: raw[i] for i in range(len(col_names)) if col_names[i]}
    finally:
        wb.close()


def render_underutilized_expressions(
    field: dict[str, Any],
    templates_config: dict[str, Any],
    *,
    validator: Optional[ExprValidator] = None,
    max_templates: Optional[int] = None,
) -> list[dict[str, Any]]:
    """Render & validate single-dataset ATOM-pure expressions for one curated underutilized field."""
    reg = str(field["region"]).upper()
    uni = str(field["universe"]).upper()
    fid = str(field["field_id"])
    ftype = str(field["field_type"]).upper()
    backfill = int(field.get("backfill_days") or (66 if field.get("category_id") in SLOW_UPDATE_CATEGORIES else 21))

    region_templates = (templates_config.get("regions") or {}).get(reg) or []
    ev = validator or ExprValidator()
    settings = {
        "instrumentType": "EQUITY",
        "region": reg,
        "universe": uni,
        "delay": 1,
        "neutralization": "SUBINDUSTRY",
        "decay": 0,
        "maxTrade": "ON",
        "truncation": 0.08,
        "pasteurization": "ON",
        "unitHandling": "VERIFY",
        "nanHandling": "OFF",
        "language": "FASTEXPR",
        "visualization": False,
        "simulationMode": "QUICK",
        "testPeriod": "P1Y0M",
    }

    wrapped_raw = f"vec_avg({fid})" if ftype == "VECTOR" else fid
    base_x = f"ts_backfill({wrapped_raw}, {backfill})"
    out: list[dict[str, Any]] = []
    seen_exprs: set[str] = set()

    for tmpl in region_templates:
        if not is_template_physically_adapted(reg, uni, tmpl):
            continue
        expr = str(tmpl["fmt"]).replace("{x}", base_x)
        if expr in seen_exprs:
            continue
        rep = ev.validate(expr, settings)
        if not rep.valid:
            continue
        seen_exprs.add(expr)
        out.append({
            "template_id": f"UNDER_CURATED_{tmpl['id']}",
            "family": tmpl.get("family", ""),
            "dataset_id": field["dataset_id"],
            "primary_field_id": fid,
            "categories": [field["category_id"]],
            "category_count": 1,
            "underutilized": True,
            "quality_score": field.get("quality_score"),
            "tier": field.get("tier"),
            "expression": expr,
        })
        if max_templates is not None and len(out) >= max_templates:
            break
    return out
