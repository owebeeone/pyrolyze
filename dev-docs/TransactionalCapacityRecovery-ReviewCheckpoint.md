# Independent recovery of newly available native slots

**12 December 2026, Sydney.** **NO-GO** at `074570abf46c83062af20e7da83fbf4370233083`.

The [operator brief](TransactionalCapacityRecovery.md) covers one
Transactional Mode defect reported independently as [Code P2-21](TransactionalRetryHandoff-ReviewCode-4.md)
and [State P2-39](TransactionalRetryHandoff-ReviewState-4.md). The change
lets independent recovery consider waiting children before comparing
placements and validating the final group.

| Reference | Revision |
| --- | --- |
| Core baseline | `21dad96e98201fa4ad819b0054d04605cb9f7640` |
| Qt | `ab1a870327d6d11b474c54d5529a31ac83210598` |
| Tk | `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` |
| Grip integration | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` |

## Independent review

| Revision | Reports and outcome |
| --- | --- |
| `1fbc87132315bf7bf5a2491d753a4e4c24793828` | [Code](TransactionalCapacityRecovery-ReviewCode.md) and [State](TransactionalCapacityRecovery-ReviewState.md) closed the original cases. Both independently reproduced the lost withdrawal and returned NO-GO. [First correction](TransactionalCapacityRecovery-RemPlan.md). |
| `cee2034cf427e59d8695f3f4903972c1958b4193` | The new [Code](TransactionalCapacityRecovery-ReviewCode-2.md) and [State](TransactionalCapacityRecovery-ReviewState-2.md) reviewers verified the withdrawal and returned NO-GO on missing role information and an ancestor consuming a new revision early. [Second correction](TransactionalCapacityRecovery-RemPlan-2.md). |
| `b1a4fe037b57e888fd3a3d553f33336df03812f7` | [Code](TransactionalCapacityRecovery-ReviewCode-3.md) and [State](TransactionalCapacityRecovery-ReviewState-3.md) verified the previous cases and returned NO-GO on a duplicate diagnostic during aggregate route failure. [Third correction](TransactionalCapacityRecovery-RemPlan-3.md). |
| `074570abf46c83062af20e7da83fbf4370233083` | [Code](TransactionalCapacityRecovery-ReviewCode-4.md) and [State](TransactionalCapacityRecovery-ReviewState-4.md) verified all previous examples and returned NO-GO on one shared issue involving a queued wrapper. |

Both reviewers traced Code P2-24 and State P2-42 to the same missing
owner when a waiting child's projections fail together. Both classified
this as a local extension of the route case. The third correction used
the review loop's allowance for a non-architectural change after two
remediation rounds. It assigns known roles to the owner that released
the slot when the projection has no admitted ancestor.

## Open finding at the remediation limit

[Code P2-25](TransactionalCapacityRecovery-ReviewCode-4.md) and
[State P2-43](TransactionalCapacityRecovery-ReviewState-4.md) describe one
remaining diagnosability defect. Wrap the withdrawing child in a component
with its own pending state update. When multiple routes fail, the
[scheduler](../src/pyrolyze/runtime/context_state_lcm/render_context.py)
records the wrapper's claim and omits the dependency on the component
that freed the slot. The retry includes an unrelated menu. Its unchanged
`third-slot` error appears twice. The surviving move and effects succeed.

Each reviewer reproduced the duplicate in 32 variants. Both independently
tested retaining the release dependency alongside the wrapper's claim
in memory. This restored the expected five diagnostics in every variant.
Neither reviewer identified a new architectural cause. The review loop
has used its final local correction, so this proposal awaits an operator
decision. It is absent from the reviewed commit.

For a follow-up, test the wrapper update both between and after the other
setters, in both orders and with posted and synchronous drains. Require
two original capacity errors, one report per missing route, a single
wrapper update and both child effects exactly once through menu repair.

## Verification

The eight [posted Qt cases](../tests/test_authored_rejection_groups.py)
failed against the baseline and passed on `1fbc871`. All eight also
passed in an in-memory synchronous drain probe. The tests cover both
ownership arrangements and setter orders, a successful move, rejection
of competing moves, effects, diagnostics and extra event drains.

Full runs passed 2,649 tests on `1fbc871` and 2,653 on `cee2034`.
All 24 recovery cases passed in posted and synchronous runs on `b1a4fe0`.
The full run on `b1a4fe0` passed 2,665 tests. All 16 additional cases
reproduced the duplicate menu error on that commit. All 40 variants
passed on `074570a` with both posted and synchronous delivery.

The final offscreen run had **2,681 passes**, eight skips, one expected
failure and a Tix deprecation warning. The five disjoint core partitions
passed 149 posted-update tests, 226 placement and native
boundary cases, 42 Direct Mode tests, 255 documentation examples and
1,408 remaining tests. Qt passed 481 tests, Tk 79 and Grip integration 41.

This review covers the focused runtime correction only. The [six wider
release findings](TransactionalRetryHandoff-ReviewCheckpoint.md) and
the equivalent-advertisement deferral retain their existing dispositions.
The performance matrix was outside this run. No backend, production
priority policy or release status changed.
