import pytest
from arc_route8.screening import Child, screen

BASE = dict(region="USA", sharpe=2.0, fitness=2.0, ladder="PASS",
            subpool="PASS", other="PASS", self_check="PASS",
            prod_check="PASS", sc=0.60, pc=0.69,
            pool_corr=0.67, route7_corr=0.67)

def run_pair(**kw):
    c1 = Child(id="c1", **{**BASE, **kw})
    c2 = Child(id="c2", **{**BASE, "region": "EUR",
                           "prod_check": "FAIL", "pc": 0.81})
    return screen([c1, c2], "PASS", ["c1", "c2"])

def test_baseline_deliverable():
    assert run_pair() == "ARC_DELIVERABLE"

@pytest.mark.parametrize("kw", [{"sc": 0.61}, {"pool_corr": 0.68},
                                {"route7_corr": 0.68}, {"pc": 0.70}])
def test_single_gate_platform_review(kw):
    assert run_pair(**kw) == "ARC_PLATFORM_OK_REVIEW"

@pytest.mark.parametrize("field", ["sc", "pc", "pool_corr", "route7_corr"])
def test_missing_correlation_is_pending(field):
    assert run_pair(**{field: None}) == "ARC_FINAL_PENDING"

def test_historical_akxZLY5O_is_not_ready():
    # Redacted observed metrics; no API request.
    children = [
        Child("leKO8qPA", "USA", 2.73, 1.57, "PASS", "PASS", "PASS"),
        Child("786bZAR5", "EUR", 3.29, 1.55, "PASS", "PASS", "PASS"),
        Child("d51VOXJX", "ASI", 1.84, 0.88, "FAIL", "PASS", "PASS"),
        Child("QPKk3JRr", "GLB", 3.18, 1.58, "FAIL", "PASS", "PASS"),
    ]
    assert screen(children, "PENDING") == "ARC_SC_PENDING"


def test_pending_third_region_prevents_false_rescue():
    failed = [Child(str(i), r, 2, 1, "PASS", "PASS", "PASS", "PASS", "FAIL")
              for i, r in enumerate(["USA", "EUR"])]
    third = Child("a", "ASI", 2, 1, "PASS", "PASS", "PASS")
    assert screen(failed, "PENDING") == "ARC_PC_RESCUE"
    assert screen(failed + [third], "PENDING") == "ARC_FINAL_PENDING"
    assert screen([third], "PENDING") == "ARC_SCREENING"


def test_weak_base_and_duplicates():
    child = Child("a", "EUR", 0.3, 0.1, "FAIL", "PASS", "PASS")
    assert screen([child], "PENDING") == "ARC_SCREENING"
    with pytest.raises(ValueError):
        screen([child, child], "PASS")


def test_final_cannot_include_a_child_from_a_different_version():
    a = Child(id="a", **BASE)
    b = Child(id="b", **{**BASE, "region": "EUR"})
    with pytest.raises(ValueError):
        screen([a, b], "PASS", ["a", "other-version"])
    assert screen([a, b], "FAIL") == "ARC_FINAL_BLOCKED"
    assert screen([a, b], "PASS", None) == "ARC_FINAL_PENDING"


def test_empty_pc_and_warning_band():
    assert run_pair(pc=None, prod_check="PENDING") == "ARC_FINAL_PENDING"
    assert run_pair(route7_corr=.60) == "ARC_DELIVERABLE"


def test_double2_margin_and_included_pc_consistency():
    assert Child(id="d1", **{**BASE, "sharpe": 2.01, "fitness": 2.01, "margin": 12.5}).is_double2 is True
    assert Child(id="d2", **{**BASE, "sharpe": 2.0, "fitness": 2.0}).is_double2 is False
    with pytest.raises(ValueError, match="invalid margin"):
        Child(id="d3", **{**BASE, "margin": float("nan")})

    c1 = Child(id="c1", **{**BASE, "prod_check": "FAIL", "pc": 0.81})
    c2 = Child(id="c2", **{**BASE, "region": "EUR", "prod_check": "FAIL", "pc": 0.82})
    c3 = Child(id="c3", **{**BASE, "region": "ASI", "self_check": "PENDING", "prod_check": "PENDING", "sc": None, "pc": None})
    with pytest.raises(ValueError, match="all included children failed PC"):
        screen([c1, c2, c3], "PASS", ["c1", "c2"])
