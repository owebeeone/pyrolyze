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
