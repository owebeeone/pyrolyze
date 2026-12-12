# Transactional recovery second correction

The [Code](TransactionalMountRecovery-ReviewCode-2.md) and
[State](TransactionalMountRecovery-ReviewState-2.md) reviews of `f74fa2d`
verified closure of the four first-round findings. Both independently
found that expression dirt can bypass retention when its result is
unchanged. State also found premature retry of a failed child.
Check equivalence at the resolved component invocation and retain the
failed revision during independent follow-up work. Keep newly changed
inputs and genuine retries eligible. The patch remains in Transactional
core and its regression tests. Other release blockers stay separate.

| ID | Disposition | Closure test in both setter orders |
| --- | --- | --- |
| Code P2-14 | Compare actual call inputs for a queued child. | Pass an unchanged computed flag in the actions and retry-child fixtures. Recover independent actions and report each failure once. |
| State P2-31 | Apply the same retention rule to equivalent status contributions. | In child-only, preserve the central widget, one child effect and one failed menu route. Check an actual value change too. |
| State P2-32 | Preserve rejection accounting through independent deferred work. | Advance the parent during blocked-child. Only the parent progresses and the menu stays absent. Check that later child input is still delivered. |
