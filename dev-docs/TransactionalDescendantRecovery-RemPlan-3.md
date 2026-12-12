# Retain the conflict through a blocked retry

[Code](TransactionalDescendantRecovery-ReviewCode-3.md) reported GO.
[State](TransactionalDescendantRecovery-ReviewState-3.md) verified P2-48
and found a suppression case. Both classified the changes as local.
Use the final non-architectural correction for Transactional diagnostic
bookkeeping and regression tests only.

| Finding | Disposition | Closure check |
| --- | --- | --- |
| State P2-49 | Track the confirmed capacity conflict until the linked retry settles. Report it if another route prevents the retry from resolving or reporting it. | Keep both bars competing and fail the retry on a new mount. Require seven errors, including one status error. Verify successful and persistent-conflict retries too. |

Separately, State observed a second gate change after withdrawal that
publishes conflicting effects and breaks reconciliation in eight cases
per drain on the baseline and both reviewed corrections. Investigate
joint validation before publication independently. This predates the
diagnostic fix and does not block it. The prior tooltip follow-up remains
separate too.
