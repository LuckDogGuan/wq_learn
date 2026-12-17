import pytest

from arc_route8.refinement import decide


def test_keep_original_regions():
    best = frozenset({"USA", "EUR"})
    assert decide(2, 0, best, best | {"ASI"}) == "IMPROVED"
    assert decide(3, 0, best, frozenset({"USA", "ASI"}), old_pc=.8, new_pc=.5) == "RETRY"
    assert decide(3, 1, best, best - {"USA"}) == "HOLD"
    assert decide(3, 1, best, best - {"USA"}, new_hypothesis=True) == "CHANGE_AXIS"
    assert decide(6, 0, best, best | {"GLB"}) == "SEALED"
    with pytest.raises(ValueError):
        decide(7, 0, best, best)


@pytest.mark.parametrize("change,expected", [
    (dict(old_gap=.1, new_gap=.09), "IMPROVED"),
    (dict(old_gap=.1, new_gap=.091), "RETRY"),
    (dict(old_gap=0, new_gap=0), "RETRY"),
    (dict(old_pc=.74, new_pc=.6655), "IMPROVED"),
    (dict(old_pc=.74, new_pc=None), "PENDING"),
])
def test_gap_and_pc(change, expected):
    assert decide(2, 0, frozenset(), frozenset(), **change) == expected
