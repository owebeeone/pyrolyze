# Distinguish placement changes from effect updates

[Code](TransactionalDescendantRecovery-ReviewCode.md) and
[State](TransactionalDescendantRecovery-ReviewState.md) independently
closed the original examples at `5d5aa98` and found a duplicate conflict
when a child owns an effect and its parent controls the bar. Both classify
this as a local occupancy decision. Keep the changes within Transactional
recovery, tests and review records.

| Finding | Disposition | Closure check |
| --- | --- | --- |
| Code P2-30 | Decide who controls the slot after all placement changes are known. | Let the owner conditionally call the helper or pass visibility into it. Require five errors and a stable replacement. |
| State P2-47 | Preserve the failed participant's occupancy where no descendant independently changes that attachment. | Delegate the bar from the waiting child too. Check the helper effect and the two child effects through repair. |

Exercise both setter orders and delivery methods. Retain the original
child removal, replacement and handoff controls.
