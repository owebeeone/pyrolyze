# Transactional placement recovery and status priority experiment

**Draft for independent review, 12 December 2026.** The operator requested
a Transactional Mode correction and regression tests, then a commit and a
fresh review of the fix, the [priority experiment](AuthoredContainerMountCollections.md)
and remaining failures. The previous [implementation review](AuthoredContainerMountRecoveryImplementation-ReviewCheckpoint.md)
is still NO-GO. This checkpoint cannot approve a release.

## Scope and acceptance

- In Pyrolyze core, recover a valid parent and child exchange when an
  independent menu route fails. Retain shared placement ownership, separate
  child-only changes, report errors once and deliver the corrected layout.
  The production change targets State P2-26. Keep strict capacity checks.
- Evaluate priority as an isolated feasibility experiment in developer
  documentation. A higher priority wins. Choosing the first contribution in
  resolved order on a tie and defaulting to zero are proposed defaults.
  The user requires missing mounts to fail loudly.
- Recheck the other [open cases](AuthoredContainerMountRecoveryImplementation-RemPlan-3.md)
  on the ordinary runtime and distinguish experimental outcomes. These
  remain release considerations. Changes to Direct, compiler, Qt, Tk,
  Grip, infrastructure and production priority semantics are outside this
  correction. State 5 P2-12 remains deferred by the operator.

## Proposed correction

The [first review](TransactionalMountRecovery-RemPlan.md) showed that
comparing parent and child proposals pairwise could conflate several
children's contributions with their parent's own changes. Replaying
groups by depth could also consume pending work outside the group.

During recovery, derive each writer's changes against accepted output.
The current Transactional attempt retains an independently queued
component call outside its group when the call's inputs are unchanged.
Use the existing retain path to leave its revision unconsumed. Changed
arguments still invoke the component. Group shared writers using the
resulting attachment keys and carry those same claims into correction
and retry. Ordinary renders have no retention predicate.

The ten new tests in the first correction reproduced all four findings
on `4c99ee8`. After correction all 18 focused cases passed. Both modes
passed the experimental recovery check in both setter orders.

### Second correction

The [second review](TransactionalMountRecovery-RemPlan-2.md) closed all
four first-round cases. Its additional failures exposed two gaps. An
expression can be dirty while its value stays equal. Also, a deferred
parent can encounter an unchanged rejected child after recovery.

Compare resolved call identity, schema and argument values at invocation
before retaining an independently queued call. Keep the slot's handled
revision unchanged when retaining it. Carry rejected calls through
remaining attempts in the same drain. Actual input changes execute
normally and fresh child requests remain eligible.

The three equivalent-input cases and the deferred parent case failed in
both orders before correction. A changed-input control passed. All 28
focused cases and all four experimental priority checks passed after
correction. On `f74fa2d`, the preceding full regression run passed 1,996
core tests and 601 integration tests, with eight skips and one expected
failure across the suites.

## Initial verification on `4c99ee8`

The [posted Qt tests](../tests/test_authored_rejection_groups.py) cover both
setter orders. The original shared and corrected cases failed in both
orders. The child-only cases passed before the fix. An additional valid
parent action alongside an independent child failed until the recovery
order changed. All eight now pass locally. The ordinary host rejects a
duplicate status and the priority host selects one. Both must end with the
latest central widget, the parent's status and one missing-route diagnostic
when the child corrects its input. On the strict host the initial status
conflict must also be reported exactly once.

### Regression suites before the first review

The final core run partitioned the test files into four disjoint sets
with 144, 145, 153 and 1,544 passes, seven skips and a Tix deprecation
warning. Qt passed 481, Tk passed 79 with one skip and one expected failure,
and Grip integration passed 41. The [probe](probes/status_priority.py)
passed with recovery in both modes and setter orders. These runs used the
[previous reference pins](AuthoredContainerMountRecoveryImplementation-Verification.md).
No new timing claim is made. The previous performance matrix predates
this correction.
