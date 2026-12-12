# Transactional event arguments and nested retries

**Draft for a fresh dual review, 12 December 2026.** The operator requested
fixes for [Code P2-15 and State P2-33](TransactionalMountRecovery-ReviewCheckpoint.md),
regression tests, a commit and another review cycle. The baseline is
`6100f9482ccfc53e5184c8910e0c3923a7c4a3d6`. The changes are limited to
the Transactional runtime, its tests and developer records in Pyrolyze.
Qt, Tk and Grip supply integration evidence. Direct, compiler changes,
production priority policy and release approval are outside this correction.
The six previous release findings and the separate equivalent-advertisement
deferral retain their existing dispositions.

## Required behavior

The [recovery amendment](AuthoredContainerMountRecoveryDesign.md) requires
independent work to survive a placement rejection and each original failure
to be reported once. Test the two counterexamples on the ordinary Qt host,
with existing capacity checks and missing mount errors, in both setter orders.

* [Code P2-15](TransactionalMountRecovery-ReviewCode-3.md) concerns a
  committed event dispatcher and an incoming binding for the same callback.
  Compare the current owning slot and callback before staging anything.
  A bound method can be newly allocated for the same receiver and function.
  An actual callback change still goes through normal staging and rollback.
  Check all three actions and both child effects, then check the distinct
  errors and the successor effect in the retry variant.
* [State P2-33](TransactionalMountRecovery-ReviewState-3.md) concerns a
  parent retry traversing a child that already failed independently.
  Keep the rejected revision on the installed child while it remains
  outstanding. Leave children explicitly scheduled for joint retry eligible.
  The ordinary argument comparison still admits a changed call. Fresh
  revisions and successful handling invalidate the marker. Retirement
  detaches the old instance and its marker. Check the latest central widget, parent status,
  effects and one diagnostic for each failure after extra event drains.
  A blocked menu must stay absent until it receives fresh input.

The [posted Qt regressions](../tests/test_authored_rejection_groups.py)
reproduced eight failures on the baseline. Additional checks exercise bound
method dispatch, rollback, replacement and later input. An in-memory probe
also changed the blocked menu into an action during error reporting, before
the next drain. Both orders delivered the new action and its effect. Further probes
changed the parent during reporting. A changed argument admitted the
child with its new action. Retiring the call kept its effect at the
initial value even after invoking the old setter. Both orders passed.

## First review correction

The [merged findings](TransactionalRetryHandoff-RemPlan.md) extend the
original examples. A built-in method like `events.clear` can have a fresh
identity on lookup. Compare the native method and receiver under the same
handler slot. Test both action recovery and retry, including a rejected
and a successful receiver change. The first patch transferred failed
revisions only through the next drain. An independent later parent update
must also leave the failed revision alone. The child now holds one revision
number instead of a root keeping a collection of children. Both setter
orders exercise the extra parent update after nested rejection and after
the blocked menu. All eight new failures passed after correction.

## Separate observation

In the bound-actions fixture, selecting a different receiver on the first
rejected parent input while both children request new actions leaves only
the original action and both effects at their initial values. This happened
on the baseline and the candidate. It changes a real parent input, unlike
the equivalent binding case. The parent and both children now propose changes
to the same action collection. The recovery design groups competing writers.
A follow-up can check whether narrower attribution within that collection
would be useful. This observation does not demonstrate a regression or a
failure of the unchanged-handler fix.

## Second review correction

The [second plan](TransactionalRetryHandoff-RemPlan-2.md) covers two
root causes. Python bound method matching now compares the receiver and
function by identity. A new callable's custom equality cannot compare
itself to a method key during retention. Both reflected equality probes
failed before correction and passed afterward in both setter orders.

A rejected child can also acquire a valid destination when another
component releases a native slot. For a native capacity failure, keep
the relevant keyed roles with the waiting child in Transactional
completion. Check the proposed host after sibling preparation, including
when an unchanged wrapper skips the child. A fall in occupancy makes the
waiting child eligible in that transaction. Replacing a full slot's
occupant leaves its count unchanged. Ordinary validation still decides
the outcome before publication. Remove waiting entries after handling,
supersession or retirement and release them for a joint retry.

The [exchange tests](../tests/test_authored_container_native_boundaries.py)
exercise external input, a separate local rejection and a clean wrapper.
Replacing an occupant triggered an unwanted retry in the first trial.
After comparing counts, 32 focused cases passed including both ticker
controls and the callable replacement tests.

## Final local correction

Both reviewers [reported](TransactionalRetryHandoff-RemPlan-3.md) that
the reconsideration loop stopped too soon and could miss validation.
The loop now repeats the existing occupancy comparison while each pass
admits at least one new child. It removes admitted children from the
local work list before running them. Each affected host registers for
ordinary final validation before its child runs. Eight native cases
failed before the correction. The chain, rotation, collision and partial
release tests now pass, including rollback and later recovery.
