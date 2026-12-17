from dataclasses import replace
import pytest

from arc_route8.handoff import Handoff


UNITS = frozenset({"jobos", "screen", "timer", "agy"})
CLEAR = Handoff(8, UNITS, frozenset(), 0, True, False, True, True, False)


@pytest.mark.parametrize("change,expected", [
    ({"active_units": UNITS, "inflight": 1}, "DRAIN_ONLY"),
    ({"active_units": {"agy"}}, "BLOCK_ARC"),
    ({"active_units": {"jobos"}, "arc_stopped": False}, "BLOCK_ARC"),
    ({"active_units": None}, "WAIT_EVIDENCE"),
    ({"unresolved": True}, "RECONCILE_ONLY"),
    ({"timer_catchup": True}, "DRAIN_ONLY"),
    ({"reservations_clear": False}, "HOLD"),
])
def test_c1_c3_before_new_batch(change, expected):
    assert replace(CLEAR, **change).decision() == expected


def test_c2_c4_restore_only_missing_units():
    assert CLEAR.decision() == "ARC_CLEAR"
    stopped = replace(CLEAR, target=7)
    assert stopped.decision() == "RESTORE_MISSING_ONLY"
    partial = replace(stopped, active_units=frozenset({"screen"}))
    assert partial.decision() == "RESTORE_MISSING_ONLY"
    assert replace(partial, timer_catchup=True).decision() == "DRAIN_ONLY"
    assert replace(partial, active_units=UNITS).decision() == "RESTORED"
    assert replace(partial, active_units=UNITS | {"extra"}).decision() == "UNEXPECTED_UNIT"


def test_d1_quota_or_unfinished_arc_blocks_return():
    stopped = replace(CLEAR, target=7)
    assert replace(stopped, quota_verified=False).decision() == "HOLD"
    assert replace(stopped, arc_stopped=False).decision() == "WAIT_ARC_EXIT"
    assert replace(stopped, unresolved=True).decision() == "RECONCILE_ONLY"
