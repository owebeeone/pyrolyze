# Transactional recovery of independently queued descendants

**Draft for dual review, 12 December 2026.** The operator requested the
shared fix for [Code P2-29](TransactionalWrapperRecovery-ReviewCode-4.md)
and [State P2-46](TransactionalWrapperRecovery-ReviewState-4.md), regression
tests, a local commit and a fresh review cycle. The baseline is
`a5eb97d057dcf0f7111bb09dae55ebee9cf59e7e`. Changes are confined to
Pyrolyze's Transactional recovery, regression tests and developer records.
Qt, Tk and Grip serve as unchanged integration references. Direct Mode,
backend policy, public API changes and release approval are outside this
correction. The [previous checkpoint](TransactionalWrapperRecovery-ReviewCheckpoint.md)
records the separate release findings and deferral.

## Problem and decision

A component that fails to release a slot can also contain a child with
its own pending update. The parent's committed output includes the
child's bar. Attributing that bar to the parent during rollback blocks
the child from independently replacing or removing it. An unrelated
menu repair does not revive the lost update.

Under [Decide what succeeds together](AuthoredContainerMountRecoveryDesign.md),
the scheduler must preserve independent successes. Match each committed
root to the deepest participating render that contains it, including
waiting children admitted during discovery. Keep a full slot blocked
by the failed attempt only if that render is the releasing component
or one of its waiters. A child with a separate queued request remains
eligible for ordinary group validation. Unscheduled helpers continue
to belong to the nearest admitted owner.

## Closure checks

| Finding | Check in the [Qt fixture](../tests/test_authored_rejection_groups.py) |
| --- | --- |
| Code P2-29 | Nest the independently queued wrapper under the releasing component. Replace or remove its original status bar. |
| State P2-46 | Let a separate child under the releasing component withdraw its bar while the wrapper supplies the replacement. |

Check the original central widget, five expected diagnostics, one effect
per successful change and stable results through menu repair. Repeat
both setter orders, both wrapper positions and both arrangements of the
central widget contender. Preserve the previous cases where the releasing
owner or a waiter really does occupy the slot.

All 24 new variants reproduced the lost update on the baseline and
passed after the correction. All 169 focused recovery cases passed
under both delivery methods. A separate probe repeated the 24 new
cases with an intermediate component and passed. The full offscreen
run passed 2,810 tests with eight skips and one expected failure.

## Correction after independent review

The [first review](TransactionalDescendantRecovery-RemPlan.md) showed
that the deepest queued component may update an effect while only the
parent can remove the bar. Record the committed roots of the component
that failed and its waiters, together with other queued components
containing the same roots. After every discovery probe, a descendant
takes control only if its own proposal actually changes that slot.
An effect update alone leaves rollback occupancy with the parent.

The conditional helper, visibility argument and waiting-child variants
all reported a sixth capacity error on `5d5aa98`. All 48 now pass along
with the 24 original descendant cases. Each new case checks the child's
effect once and the replacement bar through menu repair.

## Competing replacements during a pending withdrawal

The [second review](TransactionalDescendantRecovery-RemPlan-2.md) found a
child that independently replaces its bar while a parent controls its
visibility. Testing two replacements with the old visibility can report a
capacity conflict which disappears when the parent withdraws its bar.

Remember the retained parents for slots that a descendant also changes.
When validation on that host fails for those slots, reconnect the
parents to the competing writers for retry. Defer the provisional
diagnostic until the scheduler knows which participants will retry.
If the entire group retries, joint validation owns the diagnostic.
Otherwise report the conflict. Other errors retain normal reporting.

On `ee8cf88` all 16 visibility variants reported a sixth error. After
correction all 16 report five errors and retain the intended replacement.
A control without a successor still reports the real capacity error once
and keeps the previously accepted bar and effects.

## Retry interrupted by a different route error

The [third review](TransactionalDescendantRecovery-RemPlan-3.md) verified
the original competing replacement cases. If a second missing mount
stops the retry before it can validate capacity, scheduling alone loses
the confirmed conflict. Carry the message, attachment keys, host slot
and weak references to the participating renders across the retry.
Release the diagnostic on retirement or recovery, or when validation
reports the conflict itself. If the participants remain rejected and
no further joint retry will run, report the unresolved conflict once.
Root retirement clears the pending diagnostics.

All 16 blocked-retry cases missed the status diagnostic on `fa804e5`.
After correction all 49 competing-replacement checks passed, including
16 blocked retries with seven errors each, 16 persistent conflicts that
reach validation, 16 successful withdrawals and the no-retry case.
