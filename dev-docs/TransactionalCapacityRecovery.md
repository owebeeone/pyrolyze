# Transactional capacity during independent recovery

**Draft for fresh dual review, 12 December 2026.** The operator asked
to apply the fix independently suggested in [Code P2-21](TransactionalRetryHandoff-ReviewCode-4.md)
and [State P2-39](TransactionalRetryHandoff-ReviewState-4.md), run regressions,
commit and review. Baseline `21dad96e98201fa4ad819b0054d04605cb9f7640`.
Only Pyrolyze Transactional core, tests and developer records are in scope.
Qt, Tk and Grip are integration references. Direct, the compiler, priority
policy and release approval are outside this correction. The [previous
review](TransactionalRetryHandoff-ReviewCheckpoint.md) records the separate
wider findings and deferral.

## Decision under review

The [recovery design](AuthoredContainerMountRecoveryDesign.md) requires
independent work to survive a placement failure. A rejected child can become
eligible when the surviving group frees a native destination. Previously
only ordinary attempts reconsidered those children. Independent discovery
could omit a move and commit the release without the waiting child.

Run the existing bounded capacity check for every successful outer
attempt with waiting children, including independent discovery and
final groups. The same host validation and rollback rules apply. Failed
attempts and attempts without waiting children retain their existing paths.

## Regression cases

The [posted Qt fixture](../tests/test_authored_rejection_groups.py) rejects
a move from status into an occupied central slot. In one update, the panel
then releases central while an unrelated menu requests a missing mount.
Test both setter orders with the child under the panel owner and beside it.
The central widget must arrive with its effect once and the original
diagnostics must remain distinct. Extra drains and repairing the menu must
not repeat the effect. When two children compete, preserve the old widgets
and effects and report the residual conflict once.

All eight scenarios failed on the base. All eight passed after the change
with posted events and in a separate synchronous drain probe. The posted
test processes deferred Qt deletions before checking that the old status
bar has been disposed.

## Successor correction

Both [first reviews](TransactionalCapacityRecovery-RemPlan.md) confirmed
the original examples fixed and found a second case. A previously blocked
child can withdraw its competing request during recovery. Its newer input
must carry the surviving release and the other waiting child into the
retry, even if the current proposal fails validation.

During each independent attempt record the revision of each child
admitted by the capacity check. Preserve those revisions and placement
roles through rollback and deferred input delivery. Consider installed
children with unhandled revisions alongside the original participants in
the scheduler's existing grouping and retry decision. Preserve original
capacity records when the enclosing failure is a separate route error.

The four withdrawal variants failed on `1fbc871`. All twelve cases now
pass with posted events and in the synchronous probe. In the new cases
the remaining child moves to central, the competitor skips the failed
phase and all four diagnostics are distinct by attempt. Menu repair and
extra drains produce no repeated effects.

## Second correction

The [second review](TransactionalCapacityRecovery-RemPlan-2.md) found
two ways to lose the grouping. During discovery a failing route can
provide attachment roles before the ordinary comparison does. Preserve
those known roles for the waiting children. When a pending ancestor
covers a newer revision belonging to a rejected group, defer that
ancestor and its covered work until the scheduler transfers the group's
dependencies. Check both the next boundary and pending peers.

The two new cases and their combination failed in all twelve variants
on `cee2034`. All 24 recovery cases passed with posted and synchronous
updates after correction.

## Final local correction

The [third review](TransactionalCapacityRecovery-RemPlan-3.md) isolated
a duplicate menu diagnostic when two routes fail in a waiting component.
For each failure, keep the nearest admitted writer's claim. If no such
writer exists, associate the known roles with the owner whose release
triggered discovery. The unrelated menu then stays outside the retry.

All 16 added variants duplicated the menu error on `b1a4fe0`. After
correction all 40 cases pass with both posted and synchronous delivery.
The aggregate cases report two initial capacity conflicts and one error
for each of three missing routes, with no repeat after menu repair.
