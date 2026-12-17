"""Compare to the best retained version without changing its delivery status."""

def decide(
    round_no: int,
    stagnant: int,
    previous: frozenset[str],
    current: frozenset[str],
    *,
    old_gap: float | None = None,
    new_gap: float | None = None,
    old_pc: float | None = None,
    new_pc: float | None = None,
    new_hypothesis: bool = False,
) -> str:
    if not 1 <= round_no <= 6 or stagnant < 0:
        raise ValueError("invalid refinement round or stagnation count")
    if round_no == 6:
        return "SEALED"
    kept = previous <= current
    added = bool(current - previous)
    comparable = ((old_gap is not None and new_gap is not None)
                  or (old_pc is not None and new_pc is not None))
    gap_improved = (old_gap is not None and new_gap is not None
                    and old_gap > 0 and new_gap <= old_gap * 0.9)
    pc_improved = old_pc is not None and new_pc is not None and new_pc < old_pc
    if kept and (added or gap_improved or pc_improved):
        return "IMPROVED"
    if kept and not comparable:
        return "PENDING"
    if stagnant + 1 >= 2:
        return "CHANGE_AXIS" if new_hypothesis else "HOLD"
    return "RETRY"
