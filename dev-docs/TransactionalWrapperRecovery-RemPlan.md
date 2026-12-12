# Preserve all discovered dependencies during a wrapper move

[Code](TransactionalWrapperRecovery-ReviewCode.md) and
[State](TransactionalWrapperRecovery-ReviewState.md) independently verified
the original cases and found the same regression on `fb3697a`. Keep the
correction within Transactional recovery, the existing Qt fixture and
review records.

| Finding | Correction | Closure test |
| --- | --- | --- |
| Code P2-26 | Select independent groups using all accumulated claims after discovery. Keep final validation limited to actual proposed changes. | Have the wrapper supply the bar vacated by the moving child. Require five diagnostics without a premature capacity error. |
| State P2-44 | Add the wrapper's own changed roles to its existing projection claims. | Verify the replacement bar, wrapper effect and both child effects in both orders through menu repair. |

Run all 32 replacement variants and the original controls with posted
and synchronous delivery. Both reviewers classified this as a local
correction to the same dependency tracking.
