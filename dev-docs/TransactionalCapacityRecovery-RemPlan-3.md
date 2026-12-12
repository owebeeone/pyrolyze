# Preserve ownership across aggregate projection failures

[Code](TransactionalCapacityRecovery-ReviewCode-3.md) and
[State](TransactionalCapacityRecovery-ReviewState-3.md) verified the
previous corrections on `b1a4fe0` and reproduced the same duplicate menu
error. Both classified it as a local extension of the earlier route case.
This final non-architectural correction retains the existing admission,
grouping and scheduling rules.

| Finding | Correction | Closure check |
| --- | --- | --- |
| Code P2-24 | When a projection has no admitted ancestor during discovery, attribute its known roles to the releasing owner. | Add a failing status bar alongside the failing panel. Require one report per missing route. |
| State P2-42 | Use the same fallback for an aggregate containing overlapping roles. Preserve an admitted writer when present. | Repeat with a label instead of the status bar. Require the same five diagnostics. |

Check both ownership arrangements and setter orders with and without the
ancestor refresh. Verify the two original capacity errors, successful
withdrawal, surviving central widget and effects through additional drains
and menu repair. Keep the changes in Transactional core, tests and records.
