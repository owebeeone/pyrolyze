# Transactional recovery correction plan

Both [Code](TransactionalMountRecovery-ReviewCode.md) and
[State](TransactionalMountRecovery-ReviewState.md) rejected the correction
at `4c99ee8` and accepted the isolated priority experiment. Both confirmed
the original State P2-26 and independently found that a parent recovery
attempt could consume work owned by its queued children.

The first correction will keep independent pending child revisions separate
while evaluating each writer on the retained host. Reuse the accepted
child for unchanged calls, allow changed call inputs to drive normal
execution, and validate shared writers together. Reuse those independent
claims for retry. All changes stay in Transactional core and its tests.
The other six historical release blockers remain separate.

| ID | Disposition | Closure test in both setter orders |
| --- | --- | --- |
| Code P2-12 | Derive parent contributions without replaying independently pending unchanged children. | Two action writers succeed together despite a blocked parent. Check all three actions, child effects and one menu error. |
| Code P2-13 | Prevent an exchange from consuming an independent pending action. | Deliver latest central, parent bar and action, with the status error only when a duplicate was requested. |
| State P2-29 | Leave the blocked child's accepted output in the parent candidate. | Preserve the failed menu request, publish the extra action and parent effect, and leave the child effect unchanged. |
| State P2-30 | Use each writer's own attachment set when linking retries. | A later child correction with incumbent status delivers its effect and keeps the original window with exactly one error per failure. |
