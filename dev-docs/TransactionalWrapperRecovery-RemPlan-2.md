# Separate retry links from actual placement conflicts

[Code](TransactionalWrapperRecovery-ReviewCode-2.md) and
[State](TransactionalWrapperRecovery-ReviewState-2.md) verified the
replacement on `8b72c49` and found that grouping by inherited claims
also blocks independent additions. Keep the change local to Transactional
recovery, the Qt fixture and records. Retain the existing retry links.

| Finding | Disposition | Closure test |
| --- | --- | --- |
| Code P2-27 | Allow independent changes to the empty status slot during recovery. | With no successor, install a bar once and preserve central and all child effects through menu repair. |
| State P2-45 | Allow independent action additions while the child remains rejected. | Regress both failing projections, require the action once, unchanged central and status, and five errors. |

Keep the actual occupied replacement case covered in both setter orders
and both delivery methods. Check that an existing action can coexist
with an independent new action.

State also observed a single-route replacement failure on both baseline
and revised grouping. A future investigation should check how a lone
projection failure retains its writer. That pre-existing issue can lose
a replacement but does not block the requested aggregate correction.
