# Transactional capacity follow-up

[Code](TransactionalRetryHandoff-ReviewCode-3.md) and
[State](TransactionalRetryHandoff-ReviewState-3.md) closed all prior
counterexamples. Both independently found incomplete propagation and
missing validation registration on `31ba9b7`. Neither identified a new
architectural cause. This final non-architectural correction under the
review-loop exception is limited to the existing reconsideration loop,
ordinary validation registration and tests. No change to dependencies,
scheduler ownership or placement policy is proposed.

| ID | Disposition | Closure test |
| --- | --- | --- |
| Code P2-19 | Iterate the current capacity check once per newly eligible participant. | Removing central admits status to central then menu to status. Verify both effects in both orders. |
| State P2-37 | Same bounded iteration. | Restore the three-way rotation with the panel in menu and one effect per move. |
| Code P2-20 | Register the affected native host for validation. | A remaining menu conflict rejects before effects. Releasing both slots then succeeds. |
| State P2-38 | Same validation registration. | Two central waiters under a wrapper reject together once. The original widgets and effects survive reconciliation. |
