# Transactional recovery with a queued wrapper

**12 December 2026, Sydney.** **NO-GO** at `8d674f28b2353a758970a0ff279dfd471c11122b`.

The [operator brief](TransactionalWrapperRecovery.md) covers the
duplicate menu diagnostic that both reviewers reproduced at the
[previous checkpoint](TransactionalCapacityRecovery-ReviewCheckpoint.md).
The Transactional runtime now tracks both the writer and the owner
whose attempt exposed a failed projection.

| Reference | Revision |
| --- | --- |
| Core baseline | `a8cd26271dbe6defa6ac4d4382919390bb24f941` |
| Qt | `ab1a870327d6d11b474c54d5529a31ac83210598` |
| Tk | `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` |
| Grip integration | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` |

## Independent review

[Code](TransactionalWrapperRecovery-ReviewCode.md) and
[State](TransactionalWrapperRecovery-ReviewState.md) closed the
original P2-25 and P2-43 examples on `fb3697a7ed6b2ab5c8bac45ca772335809c27324`.
Both returned NO-GO and independently identified the same loss of the
wrapper's replacement status bar. Code P2-26 and State P2-44 arose when
the wrapper's own changed roles replaced its earlier claims. The
[correction](TransactionalWrapperRecovery-RemPlan.md) combines the roles
at the end of discovery for group selection.

[Code](TransactionalWrapperRecovery-ReviewCode-2.md) and
[State](TransactionalWrapperRecovery-ReviewState-2.md) verified the
replacement cases at `8b72c49f7efa52350e26c7a320f485a70e47de07` and
returned NO-GO. Both found that inherited claims could block a valid
addition. Code P2-27 concerned an empty status slot and State P2-45
an independent action. The [second correction](TransactionalWrapperRecovery-RemPlan-2.md)
uses actual placement changes for grouping and protects slots filled
by retained children during rollback.

Recovery now consults the attachment resolver during rollback. A fresh
[Code](TransactionalWrapperRecovery-ReviewCode-3.md) and
[State](TransactionalWrapperRecovery-ReviewState-3.md) pair inherited
the earlier cases. On `665c5539f1dc26601c615bfa1ed070f0b3eff543`
State reported GO. Code returned NO-GO on P2-28 after moving the original
bar to the releasing component. Both classified the change as local.
The [third correction](TransactionalWrapperRecovery-RemPlan-3.md) used
the review loop's final non-architectural allowance. It includes the
releasing component in the same lookup as the waiting children.

The same [Code](TransactionalWrapperRecovery-ReviewCode-4.md) and
[State](TransactionalWrapperRecovery-ReviewState-4.md) reviewers verified
all earlier examples on `8d674f28b2353a758970a0ff279dfd471c11122b`.
Both returned NO-GO on a regression in the last correction.

## Remaining issue at the review limit

[Code P2-29](TransactionalWrapperRecovery-ReviewCode-4.md) and
[State P2-46](TransactionalWrapperRecovery-ReviewState-4.md) independently
identified the same ownership error. A child inside the releasing
component has its own queued update. The [occupancy check](../src/pyrolyze/runtime/context_state_lcm/render_context.py)
includes the child's accepted bar in the parent's output. This can
block the child from replacing the bar or removing it, even through
repair of the unrelated menu. Each reviewer reproduced eight variants
under each delivery method. The earlier revision allowed those changes.

Both reviewers tested excluding independently queued descendant roots
from the parent's occupancy claim in memory. Code restored replacements
while preserving all 145 controls. State restored withdrawals while
preserving all 16 owner cases. Neither identified an architectural
change. The review loop has exhausted its local correction allowance.
The proposed exclusion awaits operator disposition and is absent from
the reviewed code. A follow-up should check removal and replacement
in both orders, five diagnostics, one effect per valid change and
unchanged rejected child effects through menu repair.

## Regression evidence

All 32 new [posted cases](../tests/test_authored_rejection_groups.py)
reproduced two reports of the unchanged menu error on the baseline.
With the fix, all 72 cases passed with posted callbacks and again with
synchronous drains. A separate in-memory probe reversed the wrapper's
initial value and setter argument. All 16 appended-setter variants
passed under each delivery method. The checks cover both slot owners,
one effect per change, the expected five errors in aggregate cases,
the final central widget and subsequent menu repair.

The full offscreen run on `fb3697a` passed 2,713 tests. Of the 32 added
replacement cases on that revision, eight lost the wrapper update and
eight produced an extra capacity error. On `8b72c49`, all 104 recovery
variants passed under both delivery methods, including verification
that menu repair preserves the new bar's identity.

The full offscreen run on `8b72c49` passed 2,745 tests. All 24 new
independent placement cases failed on that revision. The additional
retained action case caught overblocking in the initial correction.
On `665c553`, all 129 synchronous cases passed after the fixture drained
Qt's deferred deletions. The 238 posted-update tests passed both before
and after that test-only adjustment.

The regression run on `665c553` passed 2,770 tests. All 16 new variants
with an owner-supplied bar reported an extra capacity conflict on that
revision. All 145 cases passed with posted and synchronous delivery on
`8d674f2`.

The final offscreen regression run passed **2,786 tests**, with eight
skips, one expected failure and one Tix deprecation warning. The core
partitions are disjoint.

| Suite | Passed | Skipped | Expected failures |
| --- | ---: | ---: | ---: |
| Core, posted updates | 254 | 0 | 0 |
| Core, native boundaries and placement plan | 226 | 0 | 0 |
| Core, Direct Mode | 42 | 0 | 0 |
| Core, documentation examples | 255 | 1 | 0 |
| Core, remaining tests | 1,408 | 6 | 0 |
| Qt | 481 | 0 | 0 |
| Tk | 79 | 1 | 1 |
| Grip integration | 41 | 0 | 0 |

The [second State review](TransactionalWrapperRecovery-ReviewState-2.md)
also records a single-route replacement failure that predates this
change. The third State review found that the single-route probes passed.
The [second plan](TransactionalWrapperRecovery-RemPlan-2.md) records
the original observation separately from this acceptance scope.

The six wider release findings and the deferred advertisement issue
retain their prior dispositions. No backend or public interface changed.
This review excludes performance measurements and release approval.
