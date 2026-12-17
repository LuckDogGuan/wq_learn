"""Interpret normalized offline evidence. Missing observations are never passes."""
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Child:
    id: str
    region: str
    sharpe: float
    fitness: float
    ladder: str
    subpool: str
    other: str
    self_check: str = "PENDING"
    prod_check: str = "PENDING"
    sc: float | None = None
    pc: float | None = None
    pool_corr: float | None = None
    route7_corr: float | None = None
    margin: float | None = None

    def __post_init__(self):
        for value in (self.ladder, self.subpool, self.other, self.self_check, self.prod_check):
            if value not in ("PASS", "FAIL", "PENDING"):
                raise ValueError("invalid check result")
        for value in (self.sharpe, self.fitness):
            if type(value) not in (int, float) or not isfinite(value):
                raise ValueError("invalid base metric")
        for value in (self.sc, self.pc, self.pool_corr, self.route7_corr):
            if value is not None and (type(value) not in (int, float) or not -1 <= value <= 1):
                raise ValueError("invalid correlation")
        if self.margin is not None and (type(self.margin) not in (int, float) or not isfinite(self.margin)):
            raise ValueError("invalid margin")

    @property
    def is_double2(self) -> bool:
        return self.sharpe > 2.0 and self.fitness > 2.0

    @property
    def base(self):
        checks = (self.ladder, self.subpool, self.other)
        if self.sharpe < 1.58 or self.fitness < 1 or "FAIL" in checks:
            return "FAIL"
        return "PENDING" if "PENDING" in checks else "PASS"


def screen(children: list[Child], final: str, included: list[str] | None = None) -> str:
    if final not in ("PASS", "FAIL", "PENDING"):
        raise ValueError("unknown parent verdict")
    if len({c.region for c in children}) != len(children) or len({c.id for c in children}) != len(children):
        raise ValueError("duplicate child or region")
    qualified = {c.id: c for c in children if c.base == c.self_check == "PASS"}
    undecided = [c for c in children if c.base != "FAIL" and c.self_check != "FAIL" and c.id not in qualified]
    if len(qualified) < 2:
        possible = len(qualified) + sum(c.base == "PASS" for c in undecided)
        if possible >= 2:
            return "ARC_SC_PENDING"
        return "ARC_BASE_PENDING" if len(qualified) + len(undecided) >= 2 else "ARC_SCREENING"
    if not undecided and all(c.prod_check == "FAIL" for c in qualified.values()):
        return "ARC_PC_RESCUE"
    if final == "FAIL":
        return "ARC_FINAL_BLOCKED"
    if final != "PASS" or not included:
        return "ARC_FINAL_PENDING"
    if len(set(included)) < 2 or len(set(included)) != len(included) or not set(included) <= qualified.keys():
        raise ValueError("inconsistent final child list")
    selected = [qualified[key] for key in included]
    if all(c.prod_check == "FAIL" for c in selected):
        raise ValueError("inconsistent final child list: all included children failed PC")
    passed = [c for c in selected if c.prod_check == "PASS"]
    if not passed or any(None in (c.sc, c.pool_corr, c.route7_corr) for c in selected):
        return "ARC_FINAL_PENDING"
    if not any(c.pc is not None and c.pc < 0.70 for c in passed):
        if any(c.pc is None for c in passed):
            return "ARC_FINAL_PENDING"
        return "ARC_PLATFORM_OK_REVIEW"
    if any(c.sc > 0.60 or c.pool_corr >= 0.68 or c.route7_corr >= 0.68 for c in selected):
        return "ARC_PLATFORM_OK_REVIEW"
    return "ARC_DELIVERABLE"
