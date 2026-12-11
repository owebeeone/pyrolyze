# Authored container mount preparation revision

The operator authorized a proof for the two unverified cases at the
[round 3 stop](AuthoredContainerMountImplementation-ReviewCheckpoint-3.md),
followed by integration of the three isolated prototypes, combined
verification, and a new independent review of the committed revision.
The [accepted design](AuthoredContainerMountDesign.md) and the
[requirements](AuthoredContainerMountRequirements.md) control this work.

Changes in this revision belong to Pyrolyze core and its paired tests.
Qt, Tk, and Grip serve as reference and verification hosts. Qt and Tk
already provide the native placement facts and the opt-in empty-root
policy. The compiler, other backends, dependencies, and release tooling
are reference-only.

| Prior finding | Correction | Closure evidence |
| --- | --- | --- |
| State P1-2 | Admit removal of a previously accepted public root to strict host validation even when no authored call remains in the proposal. Explicit retirement retains its own lifecycle. | Reject the flag-off transition without native writes or effect cleanup. Recover on the same window and then close normally. Rerun the Qt and Tk opt-in event-loop tests. |
| State P1-4 and Code P1-1 | Treat the application root as an attachment and validate the complete set of pending outgoing and incoming emissions before apply. | Rerun lone invalid addition and removal and the real Qt root exchange in both queue orders. Verify the expected live window in both modes. |
| Code P2-1 | Walk affected Direct component output through ordinary wrappers before writing enclosing props. Use the staged results during reconciliation. | Rerun the planning-enabled Qt reproduction. Assert zero title-change signals on rejection and a successful later update on the original window. |
| State P2-7 and Code P2-2 | Capture admitted subscription inputs before preparation and deliver later notifications after the current group decides. The setter hold continues to separate later local state updates. | Rerun the setter and external-store capacity exchanges. Verify that the valid earlier update applies and the later overflow retains its result. |
| State P2-8 and Code P2-3 | In Direct, keep the failed ordinary child's accepted attachment while validating other outputs. In Transactional, after a failed body rolls back the attempt, let the other participants prepare against the accepted state. | Reproduce a failing ordinary menu and a successful label update under the same native parent, in both orders and both modes. Verify that dependent invalid placements still reject. |

The integrated regression combines a real application-root cardinality
decision, a subscription change during preparation, and an independent
state update. It verifies the accepted replacement, later rejection, and
independent effect delivery in both runtimes and both setter orders.

The new review inherits all five open issues from the round 3 tuple.
Report original counterexample closure on the exact committed revision.
Reviewers should also attack interference between the fixes, including
retained and newly introduced contributors, subscriber inputs, and
ordinary body errors on hosts that have no authored placement.
