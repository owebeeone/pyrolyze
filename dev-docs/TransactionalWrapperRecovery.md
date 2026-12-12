# Transactional recovery when a wrapper also updates

**Draft for independent Code and State review, 12 December 2026.**
The operator requested the shared fix from [Code P2-25](TransactionalCapacityRecovery-ReviewCode-4.md)
and [State P2-43](TransactionalCapacityRecovery-ReviewState-4.md), regression
tests, a local commit and another review cycle. The baseline is
`a8cd26271dbe6defa6ac4d4382919390bb24f941`. Only Transactional recovery,
its tests and developer records in Pyrolyze are in scope. Qt, Tk and Grip
are integration references. The [previous checkpoint](TransactionalCapacityRecovery-ReviewCheckpoint.md)
records the separate release findings and deferral. Direct Mode, the
compiler, native policy, performance measurements and release approval
remain outside this change.

## Reproduction and correction

A panel frees the central slot. Two children waiting for that slot become
eligible, one withdraws, and several routes fail. The withdrawing child's
wrapper also has a pending update. When the scheduler attributed all
known roles to that wrapper alone, it lost the link to the panel. This
made the retry include a separate invalid menu a second time.

During placement discovery, retain each failing projection's known roles
for both its nearest admitted writer and the owner whose attempt exposed
the failure. Either may be absent, or both can be the same component.
The scheduler can then use its existing groups to retry the withdrawal
without repeating the unrelated error. Unknown constraints keep their
existing conservative handling. The [recovery design](AuthoredContainerMountRecoveryDesign.md)
requires distinct failures to remain visible and each failure to be
reported once.

## Closure checks

| Finding | Check in the [Qt recovery fixture](../tests/test_authored_rejection_groups.py) |
| --- | --- |
| Code P2-25 | Queue the wrapper update between the panel and menu setters. Check one wrapper effect and one diagnostic per route. |
| State P2-43 | Queue the wrapper after both setters and reverse the sequence too. Check both child effects and the surviving widget through menu repair. |

The fixture covers nested and sibling ownership, both setter orders,
two kinds of failing projection and an optional parent refresh. All 32
new variants reported a sixth diagnostic on the baseline. Expect two
initial capacity conflicts and one diagnostic for each of the three
missing routes. Recheck the 40 existing controls with posted events
and synchronous drains.

All 72 cases passed after the change under both delivery methods.
A separate probe with the wrapper changing from true to false also
passed all 16 appended-setter variants under each method.

## Placement updates on the wrapper

Both [first reviews](TransactionalWrapperRecovery-RemPlan.md) closed the
original duplicate menu case on `fb3697a`. They also found that a wrapper
supplying a replacement status bar could lose its update. In the new
fixture, eight cases lost the wrapper update and eight reported a
premature status bar capacity error. The other 16 passed.

Keep the union of each participant's discovered roles and projection
claims. Group the writers after all probes, so dependencies added by
later probes participate in the same decision. Continue validating
each surviving group against just the changes it actually proposed.
Require the new status bar to be installed exactly once and to survive
repair of the separate menu.

## Independent additions while a child remains rejected

The [second reviews](TransactionalWrapperRecovery-RemPlan-2.md) verified
the replacement but found that a retry link could suppress a valid
addition when the child had no newer input. All 24 independent bar and
action cases failed on `8b72c49`. A further probe with a retained action
showed why occupancy alone cannot determine capacity.

Use actual proposed changes for current group selection and preserve
all accumulated claims for later retries. If a projection fails before
the host comparison, identify accepted roots of the waiting children,
including roots inside mount directives. Use the existing engine's
attachment keys to identify full destinations that remain occupied
after rollback. Keep those destinations linked to their occupants.
The normal validation pass still checks every surviving group. In the
fixture an independent action can join an existing action, an empty
slot accepts a bar, and an occupied slot waits for the original bar
to move.

The synchronous probe found Qt's hidden implicit bar pending deletion
beside the new bar. The fixture now processes deferred deletion before
counting bars for either type of addition. It still checks that exactly
one bar remains and that the same widget survives menu repair.

## Retained output of the releasing owner

The [third review](TransactionalWrapperRecovery-RemPlan-3.md) identified
the same capacity check when the releasing component itself supplies
the original bar. Rollback restores both that component and the waiting
children. Include both sets of committed roots in the occupancy lookup.
All 16 owner variants reported an extra capacity conflict on `665c553`.
All 16 passed after the correction.
