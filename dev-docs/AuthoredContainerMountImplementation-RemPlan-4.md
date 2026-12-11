# Authored container mount round 4 remediation

The operator requested integration of the three isolated corrections with the
two locally committed fixes, verification of all five review findings, and
another independent review of the combined revision. The
[round 4 checkpoint](AuthoredContainerMountImplementation-ReviewCheckpoint-4.md)
records the last verdict. The [requirements](AuthoredContainerMountRequirements.md)
and [design](AuthoredContainerMountDesign.md) control the outcome.

Changes belong to Pyrolyze core, its tests, and the review records. Qt, Tk,
and Grip serve as reference implementations and verification dependencies.
The compiler, toolkit adapters, and release infrastructure are reference-only.

| Finding | Disposition | Closure evidence |
| --- | --- | --- |
| Code P1-1 | Retain application-root synchronization at the outer accepted group while nested frames apply. | Exchange a retained ordinary window with an authored window through the Qt entry point. Test both source orders, both setter orders, and both empty-root settings. Observe zero empty-root transitions. |
| State P1-5 | Carry the matched native host through Direct preparation into deferred synchronization. | Exchange central and status roles when the app owns the first-use authored invocation. The original window and valid roles survive both setter orders. |
| Code P2-1, State P2-7 | Hold admitted inputs before entering a Transactional ancestor that absorbed a pending subscriber. | Publish a later store value during the app-owned exchange. The earlier valid placement publishes on the same window before the later overflow rejects, in both orders. |
| Code P2-2, State P2-9 | Verify the correction in `6521e8f` that keeps effect-only and property-only work eligible after a placement rejection. | Replay both same-host cases and the dependent sibling control in both modes and orders. |
| Code P2-3 | Verify the correction in `6521e8f` that prepares the Direct startup before native creation. | Replay invalid startup behind wrappers with zero native writes and callbacks. Valid startup runs each body once. |

The review pins one revision of each repository. Both reviewers inherit the
original counterexamples and assess interactions between the changes. The
running app can opt in to an empty root, and application policy owns quitting.
