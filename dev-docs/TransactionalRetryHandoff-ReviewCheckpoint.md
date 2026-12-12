# Transactional event arguments and nested retries review

**12 December 2026, Sydney.** **NO-GO** at `07801f9903552cbee787a6c4c0aad61e41582d1c`.

The [operator brief and correction](TransactionalRetryHandoff.md) address
Code P2-15 and State P2-33 from the [previous review](TransactionalMountRecovery-ReviewCheckpoint.md).
The base is `6100f9482ccfc53e5184c8910e0c3923a7c4a3d6`. Pyrolyze core
owns the Transactional implementation, regressions and review records.
Unchanged integration references are Qt `ab1a870327d6d11b474c54d5529a31ac83210598`,
Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` and Grip
`c09765e1df7ae6ac168c51bbedd87c6000a20c57`.

## Review history

| Reviewed revision | Independent reviews | Decision |
| --- | --- | --- |
| `ea4494a57ce9e4ad42ce7ae9bb761dff841fe222` | [Code](TransactionalRetryHandoff-ReviewCode.md) and [State](TransactionalRetryHandoff-ReviewState.md) | NO-GO. Both closed the two original examples and independently identified equivalent built-in methods. State found an unrelated parent update reviving a child. [First correction](TransactionalRetryHandoff-RemPlan.md). |
| `1fea882f07c0ed6671e33ce5ecac219ec4363242` | [Code](TransactionalRetryHandoff-ReviewCode-2.md) and [State](TransactionalRetryHandoff-ReviewState-2.md) | NO-GO. The first correction passed its cases. Both reviewers reproduced the same two failures as the wider suite on a later exchange. Code also found arbitrary callback equality could suppress a real replacement. [Second correction](TransactionalRetryHandoff-RemPlan-2.md). |
| `31ba9b7a434f06c634bb155de5d091c330ccbab5` | [Code](TransactionalRetryHandoff-ReviewCode-3.md) and [State](TransactionalRetryHandoff-ReviewState-3.md) | NO-GO. Both independently found that a second move could be missed and a remaining conflict could bypass validation. [Final local correction](TransactionalRetryHandoff-RemPlan-3.md). |
| `07801f9903552cbee787a6c4c0aad61e41582d1c` | [Code](TransactionalRetryHandoff-ReviewCode-4.md) and [State](TransactionalRetryHandoff-ReviewState-4.md) | NO-GO. All prior cases closed. Both reviewers independently reproduced one remaining failure in independent recovery. |

Fresh replacement pairs inherited the preceding cases after each of the
first two corrections changed the execution path. Both reviewers classified
the next two problems as local to the existing decision. The same pair
rechecked the bounded loop and validation registration under the review-loop
exception for a final non-architectural correction. The verdict covers the
focused correction only. The six wider release findings and the separate
equivalent-advertisement deferral remain as recorded in the previous review.

## One remaining focused blocker

Code P2-21 and State P2-39 describe the same failure. A child cannot
move from status into the occupied central slot. Later the central
panel disappears while a separate menu request fails. The surviving
update removes the panel without reconsidering the waiting child.
Central stays empty and its effect never advances, even after further
drains. The two reports cover nested and sibling ownership in both
setter orders, with posted and synchronous delivery.

The [completion guard](../src/pyrolyze/runtime/context_state_lcm/render_completion.py)
skips the capacity check during independent recovery. Both reviewers
restored the move in memory by allowing the check there. In a follow-up,
include eligible children in both placement discovery and final validation
of surviving groups. Require central delivery, one effect, one diagnostic
per original failure and no repeat after another drain. Recheck residual
collisions as well. No further production patch was made after the final
review-loop allowance. This remains an operator decision.

## Regression evidence

The first full run passed 2,617 tests. The first correction failed two
existing application-owned exchange cases. The second correction passed 2,633 tests. The final
full offscreen regression run passed **2,641 tests** with eight skips,
one expected failure and one Tix deprecation warning. The five core
partitions were disjoint.

| Final suite | Passed | Skipped | Expected failures |
| --- | ---: | ---: | ---: |
| Core, posted updates | 109 | 0 | 0 |
| Core, native boundaries and placement plan | 226 | 0 | 0 |
| Core, Direct Mode | 42 | 0 | 0 |
| Core, documentation examples | 255 | 1 | 0 |
| Core, remaining tests | 1,408 | 6 | 0 |
| Qt | 481 | 0 | 0 |
| Tk | 79 | 1 | 1 |
| Grip integration | 41 | 0 | 0 |

No performance matrix, production priority change or release approval is
part of this review.
