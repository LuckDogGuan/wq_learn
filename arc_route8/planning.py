"""Prepare a batch from an explicit, offline field snapshot."""
from dataclasses import dataclass
from pathlib import Path
import sys

# Reuse the repository's static FASTEXPR rules, never the production runner.
SRC = str(Path(__file__).resolve().parents[1] / "wq_research_v2" / "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)
from wq_research_v2.expr_validator import ExprValidator

POOLS = {
    "SMALL": {"ASI": "TOP500", "EUR": "TOP800", "GLB": "TOPDIV3000", "USA": "TOP1000"},
    "MEDIUM": {"ASI": "MINVOL10M", "EUR": "TOP1200", "GLB": "MINVOL10M", "USA": "TOP2000"},
    "LARGE": {"ASI": "MINVOL1M", "EUR": "TOP2500", "GLB": "MINVOL1M", "USA": "TOP3000"},
}
SIZES = (8, 7, 6)


@dataclass(frozen=True)
class Candidate:
    seed: str
    cluster: str
    expression: str
    settings: dict
    regions: tuple[str, ...]
    fingerprint: str


def candidates(snapshot: dict) -> list[Candidate]:
    if snapshot["mode"] != "offline":
        raise ValueError("only offline snapshots are supported")
    validator = ExprValidator()
    result = []
    for row in snapshot["candidates"]:
        settings = row["settings"]
        pool = POOLS[settings["universe"]]
        if (row.get("type", "REGION_AGNOSTIC") != "REGION_AGNOSTIC"
                or (settings["region"], settings["delay"], settings["simulationMode"]) != ("ALL", 1, "FULL")):
            raise ValueError("expected ALL / D1 / FULL")
        if settings.get("maxTrade") == settings.get("maxPosition") == "ON":
            raise ValueError("maxTrade and maxPosition conflict")
        report = validator.validate(row["expression"], settings)
        if not report.valid or not report.fields_used:
            raise ValueError(f"invalid expression: {report.errors}")
        regions, categories = set(pool), set()
        for name in report.fields_used:
            info = snapshot["fields"][name]
            if (not info["category"] or not info["dataset"] or not isinstance(info["regions"], list)
                    or not set(info["regions"]) <= pool.keys()):
                raise ValueError(f"incomplete field: {name}")
            if info["dataset"] in {"techindi_model", "finnews_nlp_scores"}:
                raise ValueError("excluded pilot dataset")
            categories.add(info["category"])
            regions.intersection_update(info["regions"])
        if len(categories) > 2 or len(regions) < 2:
            raise ValueError("category or region intersection violation")
        if "GLB" in regions and snapshot["glb_basis"] not in ("active_theme", "user_request"):
            raise ValueError("GLB not permitted")
        if not row["seed"] or not row["cluster"]:
            raise ValueError("seed and cluster are required")
        result.append(Candidate(row["seed"], row["cluster"], row["expression"], settings,
                                tuple(sorted(regions)), report.payload_fingerprint))
    return result


def select_batch(rows: list[Candidate], size: int, excluded: set[str]) -> list[Candidate]:
    if size not in SIZES:
        raise ValueError("unknown ARC gear")
    selected, clusters, seeds = [], set(), set()
    seen = set(excluded)
    for row in rows:
        if row.cluster in clusters or row.seed in seeds or row.fingerprint in seen:
            continue
        selected.append(row)
        clusters.add(row.cluster)
        seeds.add(row.seed)
        seen.add(row.fingerprint)
        if len(selected) == size:
            return selected
    return []
