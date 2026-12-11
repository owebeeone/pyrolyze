# Proposed corrections after implementation review 6

The [round 6 checkpoint](AuthoredContainerMountImplementation-ReviewCheckpoint-6.md)
records the blocking verdict. This proposal covers core scheduling,
placement recovery and regression tests. Qt, Tk and Grip provide the
existing verification paths. The proposal does not change backend APIs,
the application exit policy or the operator's notification semantics.

## Preserve a fresh invalidation during rejection

**Code P2-1 and State P2-13 remain open.** In Direct, distinguish the
revision being attempted from any invalidation that arrives after entry.
Keep dirty inputs for existing retry behavior. When cleanup suppresses
an unchanged failed revision, preserve scheduled work for a newer one.

Replay the real Grip tap, synchronous store and local setter on both the
app and a retained owner through posted Qt callbacks. Request phase 1
and send phase 2 during the rejected render. Require the original window,
one error, no phase-1 effect, then phase 2 exactly once without a further
notification. Repeat with a permanently invalid input and no later
notification to exclude a retry loop.

## Keep covered competitors in the failed group

**Code P2-2 and State P2-15 remain open.** Carry the failed host and
affected roles through Direct's remaining entries in the same batch.
Use the same grouping decision when the invalidation comes from the
application or a separate owner. End the exclusion with the batch so
subsequent valid proposals remain eligible.

Move the gate in the competing-role regression to the app. Test central
and status additions in both modes and both setter orders. Require the
old routed child identity, one diagnostic, no competing child or effect,
and the independent tooltip update. Replace the competing child with a
menu and require one menu effect. Restore the gate and drain again to
exclude duplicate delivery.

## Retain role information through capacity validation

**Code P2-3 and State P2-14 remain open.** Preserve the host and affected
roles when final validation rejects a placement. Derive them from the
resolved attachment facts before raising the error. Reuse the existing
recovery grouping against accepted placements in both runtimes. Keep
overlapping additions together and preserve conservative handling of
backend constraints that span roles.

Replay the existing central widget and duplicate status bar cases,
including the advertisement-free variant, in both modes and queue orders.
Require one capacity error, retained original widgets, the updated
tooltip, and one independent menu installation and effect. Repeat with
two competing menus and require neither to publish. Keep the Tk geometry
conflict and recovery checks.

The operator's deferral of round 5 State P2-12 remains separate. Any
future acceptance review should evaluate the combined changes on one
committed revision and independently replay each counterexample.
