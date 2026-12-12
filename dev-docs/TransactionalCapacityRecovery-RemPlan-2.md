# Rejected-group dependencies during discovery and parent refresh

[Code](TransactionalCapacityRecovery-ReviewCode-2.md) and
[State](TransactionalCapacityRecovery-ReviewState-2.md) verified the earlier
withdrawals on `cee2034` and identified two further paths. Apply one
Transactional runtime and regression correction.

| Finding | Disposition | Closure check |
| --- | --- | --- |
| Code P2-23 | Carry the failing route's known roles when discovery did not supply allowed roles. | Withdraw through a second missing route. Require one error per route and both initial capacity errors, then the successful exchange. |
| State P2-41 | Keep an ancestor covering newer work from consuming it before group handoff. | Refresh an ancestor with the withdrawal. Require one ticker effect, four errors and automatic delivery of the surviving move. |

Check the combined case, both ownership arrangements and orders, posted
and synchronous delivery, and menu repair. Leave unrelated work eligible.
The separate observation about a menu nested inside the releasing owner
also occurs without capacity waiters. This can prevent release of the panel.
A separate investigation should trace attribution when a single owner
proposes both changes. It does not block the independent-owner correction.
