"""Pure decisions for handoff rehearsals. No control of tasks or services."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Handoff:
    target: int
    original_units: frozenset[str]
    active_units: frozenset[str] | None
    inflight: int | None
    arc_stopped: bool | None
    unresolved: bool
    quota_verified: bool
    reservations_clear: bool
    timer_catchup: bool

    def decision(self) -> str:
        if self.target not in (7, 8):
            raise ValueError("explicit route required")
        if (self.active_units is None or self.inflight is None or self.arc_stopped is None
                or self.unresolved is None or self.timer_catchup is None):
            return "WAIT_EVIDENCE"
        if self.unresolved:
            return "RECONCILE_ONLY"
        if self.inflight != 0 or self.timer_catchup:
            return "DRAIN_ONLY"
        if self.quota_verified is not True or self.reservations_clear is not True:
            return "HOLD"
        if self.target == 8:
            if self.active_units:
                return "BLOCK_ARC"
            return "ARC_CLEAR"
        if not self.arc_stopped:
            return "WAIT_ARC_EXIT"
        if set(self.active_units) - set(self.original_units):
            return "UNEXPECTED_UNIT"
        return "RESTORE_MISSING_ONLY" if set(self.original_units) - set(self.active_units) else "RESTORED"
