# Transactional retry second correction

[Code](TransactionalRetryHandoff-ReviewCode-2.md) and
[State](TransactionalRetryHandoff-ReviewState-2.md) closed the original
cases and first corrections on `1fea882`. The core regression run exposed
two failed exchange tests. Both axes verified them and State reproduced
the same problem with local state. Code also isolated a reflected equality
failure. No new architectural cause was identified.

| ID | Disposition | Closure check |
| --- | --- | --- |
| Code P2-17 | Reconsider a capacity rejection when the competing native placement changes. | Restore both external exchange orders while preserving unrelated ticker controls. |
| State P2-36 | Same placement correction. Validate the combined proposal before publication. | Reject the local child move first. Free central and restore status under both owners and setter orders. Require one cleanup and no extra error. |
| Code P2-18 | Recognize Python bound methods by receiver and function identity without invoking a replacement's equality. | Replace a Python method with both tuple-equal and raising callables. Require the new handler, menu and effect with unchanged diagnostics, in both orders. |

Only Transactional core, regression tests and developer records change.
