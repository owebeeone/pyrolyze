# Transactional retry correction

Both [Code](TransactionalRetryHandoff-ReviewCode.md) and
[State](TransactionalRetryHandoff-ReviewState.md) verified the original
two failures closed on `ea4494a`. They independently reproduced the same
built-in method failure. State also found a later parent refresh reviving
a child. Both involve the original call equivalence and revision rules.

| Finding | Disposition | Closure check in both orders |
| --- | --- | --- |
| Code P2-16 | Compare recognized bound method types with receiver identity. | Use fresh list.clear in actions and retry-child. Verify delivery, diagnostics and rollback when changing receivers. |
| State P2-35 | Same callback correction as Code P2-16. | Repeat both fixtures and verify accepted replacement reaches the second list only. |
| State P2-34 | Associate suppression with the installed child's rejected revision until handled, superseded or retired. Exclude participants explicitly retried together. | Independently refresh the parent in nested-corrected and blocked-menu. Require the ticker effect once, no menu or additional error, and normal delivery after fresh input. |

The scope remains Transactional core, tests and review records.
