# Authored container mount continuation after round 5

The operator authorized corrections for the remaining release behavior and
another independent review of one committed revision. This continuation
changes Pyrolyze core, core tests, and developer records. Qt, Tk, and Grip
are pinned verification dependencies. The compiler and release tooling are
reference-only. The [round 5 record](AuthoredContainerMountImplementation-ReviewCheckpoint-5.md)
preserves the prior verdict.

The operator clarified that a notification received during rendering may
supersede earlier input. Pyrolyze must refresh from that notification and
apply a valid current layout. Publishing every superseded intermediate
layout is unnecessary. Every candidate that reaches publication or native
application still needs to pass attachment validation. The
[design](AuthoredContainerMountDesign.md#candidate-membership) reflects
this clarification. The real Grip tap probe delivered the later value
automatically in both modes. The posted Qt exchange also converged in both
modes when the latest value made a valid layout.

The operator deferred the specific equivalent-advertisement bug in State
P2-12. Its original reproduction remains in the State report. The deferral
covers that case and leaves the other rejection behaviors in scope.

| Round 5 finding | Disposition and closure check |
| --- | --- |
| Code P1-1 | Hold application-root sync through the entire enclosing Direct apply. Replay a single app-owned setter exchanging roots, both source orders and both empty-root policies, with zero empty callbacks and an open host. |
| State P1-6 | Include departing authored output when selecting which retained host placements to validate. Reject a lone reverse Qt exchange before logical publication, native writes, or panel cleanup. Accept the paired reversal on the original window. |
| Code P2-1 and State P2-10 | Treat coalescing of newer input as expected. Reproduce the retained-owner notification on the posted path and evaluate the latest result. An earlier valid layout is optional if a newer value has superseded it. Dropping a notification or failing to apply a valid current layout remains in scope. |
| Code P2-2 and State P2-11 | Recover independently eligible queued descendants after a reusable ancestor rejection under the existing input hold. Verify the property and effect cases with both setter orders, plus the dependent attachment control. |
| Code P2-3 | Preserve a disjoint native slot change after a route rejection when the runtime can establish independence and validate it against the accepted placements. Verify that the Qt menu applies once while the invalid panel rolls back. Add a competing-slot control. |
| State P2-12 | Operator-deferred known defect. Keep the report and reproduction. |

The new verdict applies to the revised implementation and to the explicit
scope above. The reviewers should assess that scope against the operator's
clarification independently.

## Notification replay after rejection

The posted Qt probe also tested a latest notification whose proposed
placement conflicts with the host. Both runtimes received and handled
the notification. After Direct rejected the enclosing proposal, a fresh
notification on the subscriber ran its refresh against the accepted
layout and found a second slot conflict. The enclosing boundary was
still awaiting its next invalidation under the existing retry rule.
This trace distinguishes notification delivery from automatically
retrying an earlier rejected ancestor. The review should assess any
requirement for that retry against the clarified contract.
