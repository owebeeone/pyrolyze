# Proposed corrections after implementation review 7

The [round 7 checkpoint](AuthoredContainerMountImplementation-ReviewCheckpoint-7.md)
records three open defects. These proposals concern core scheduling,
placement preparation and recovery. Existing Qt host calls and the
current engine's attachment metadata suffice for the reproductions.
The existing backend interfaces and Grip notification semantics can stay
unchanged.

## Account for covered children after successful publication

**Code P2-1.** When Transactional takes a queued child into a parent
attempt, retain the revision it took. On success, check whether that
revision was handled or the child was removed. Return outstanding work
for still-installed children to the normal scheduler, respecting
already queued successors and suppression of unchanged failed revisions.

Verify both setter orders. Start with no menu, reject a duplicate central
widget while successfully adding the independent menu, then reset both
inputs together. Require removal and effect history `[0, 1, 0]` with
no further notification or duplicate delivery. Repeat for a tooltip
and a private-route rejection. Include controls where the parent
handles the child directly or removes it.

## Record placement facts for a new invocation

**Code P2-2 and State P2-16.** Record the enclosing native host and
effective selectors when preparing the contribution. Use them to
resolve proposed roles even when the invocation has no accepted roots.
Include any accepted placement being displaced. Validate each independent
change against the retained layout, keeping actual competitors together.

Test insertion into an empty location and replacement of ordinary or
authored content. In both modes vary the gate owner and setter order.
Reject the missing route once, preserve original widgets, allow a tooltip
and disjoint menu with one effect, and withhold competing status or
central content and its effect. Check a later valid reset.

## Keep enclosing roles when an inner attachment fails

**Code P2-3 and State P2-17.** In Direct, preserve the relationship
between an authored contribution and its window through both routing
and validation of the authored roots. Use the same outer placement facts
for recovery at either failure point while retaining the original inner
capacity diagnostic and cause. Keep host-wide constraints conservative.

Try two layouts in a group box and two children in a scroll area. Vary
the owner, setter order and runtime. Require one accurate error, original
widget and child identities, no competing addition or effect, and one
independent menu effect. Check an extra drain and later valid removal
and re-addition.

The earlier operator deferral covers only round 5 State P2-12. Any
subsequent acceptance review should replay the original cases from
both reports on one committed revision.
