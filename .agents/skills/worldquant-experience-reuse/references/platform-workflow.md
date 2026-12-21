# Platform and research workflow

## Observability state machine

On 429, 5xx, timeout, proxy/auth failure, missing child ID, empty body, or incomplete response:

1. Record the exact payload fingerprint and state as `PENDING` or `RESULTS_UNOBSERVED`.
2. Cool down according to the active project protocol.
3. Perform one read-only reconciliation using the exact expression/settings/time window.
4. If delayed Alpha IDs appear, judge each child separately from complete metrics.
5. If no attributable child appears, retain `RESULTS_UNOBSERVED` and do not resend the reconciled payload.

An invalid enum or expression is a syntax/contract result. Correct the narrow mistake at most once when authorized; it is not field-performance evidence.

## Gate order

Read the current goal program and gate profile. A common research order is:

`attributable Alpha ID -> complete base metrics -> 2Y/test-period -> risk-neutralized metrics -> concentration/sub-universe -> robust/overfit -> SELF/candidate correlation -> numeric production correlation -> current submission checks -> manual review`

Do not run expensive downstream checks when an earlier hard gate is missing or failed. Preserve local improvements such as lower turnover or higher Margin as partial effects, not overall success.

## Correlation evidence

- Read numeric PC from the current submission/correlation payload when available.
- Treat `all_passed=true` with empty checks, `float(None)`, missing schema/max/records, and detail-level `PROD_CORRELATION=PENDING` as non-numeric evidence.
- A numeric PC below a threshold is only one gate. The USA `le3wLNJ5` case reached PC 0.6882 while Sharpe/Fitness/2Y collapsed, proving “low PC” is not “usable Alpha.”
- Zero OS rows or an unavailable comparison universe does not imply PC=0.
- Candidate-pair correlation and production correlation are different quantities; apply the active standard to the right one.

## Tool and safety order

Prefer the registered WorldQuant MCP service for live settings, fields, Alpha details, checks, and exact reconciliation. Prefer established project clients for reproducible offline/batch engineering when already authorized. Local CSV indexes, caches, `py_compile`, tests, and `git diff --check` validate local artifacts only.

Keep submission manual unless the user gives current explicit authorization. Even after an authorized write attempt, reconcile `status` and `dateSubmitted` read-only; a generic success/failure response does not prove the final state.
