# Independent capacity recovery follow-up

[Code](TransactionalCapacityRecovery-ReviewCode.md) and
[State](TransactionalCapacityRecovery-ReviewState.md) independently
verified both original cases and found the same successor problem on
`1fbc871`. Keep the attempted revision of every waiting child admitted
during recovery. Link it to the placement group that freed the slot
until deferred inputs are delivered. Keep unrelated failures separate.

| Finding | Disposition | Closure check |
| --- | --- | --- |
| Code P2-22 | Include added participants in the scheduler's existing rejected-group handoff. | Under a nested owner, withdraw one competitor during recovery. Require automatic delivery of the other and four original diagnostics. |
| State P2-40 | Same revision and dependency correction. | Repeat with sibling ownership, both orders and drains. Check effects once and no repeated work on menu repair. |

Keep the unchanged collision and the two original independent recovery
controls. Only Transactional core, regression tests and records change.
