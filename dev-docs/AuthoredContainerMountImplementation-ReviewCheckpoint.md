# Authored container mount implementation review

**Status. NO-GO on the round 2 tuple. Both reviewers rejected the
implementation. The review loop stopped at its architectural limit.**

Review completed 12 December 2026 (Australia/Sydney). The implementation
commits and review record are local. The push was contingent on approval.

| Repository | Round 1 revision | Round 2 revision |
| --- | --- | --- |
| Pyrolyze | `d4cf09fb5d91268320f170dabf4a3d282744218f` | `d73e0ddba09dadce09583146b98bd36d51881e8e` |
| Pyrolyze Qt 6 | `ab048916ae2dcb8606630d359c7c1e96078d670d` | `5080c0e7305b93208a6f763854b9c01aa080833b` |
| Pyrolyze Tk | `a057858c10abea54f68f818d1114694cb39fe106` | `a057858c10abea54f68f818d1114694cb39fe106` |
| Grip Pyrolyze | `42a7c5332131a4b3578af1d0d05a7469f2921b82` | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` |

| Round | Code | State | Disposition |
| --- | --- | --- | --- |
| 1 | [NO-GO](AuthoredContainerMountImplementation-ReviewCode.md) | [NO-GO](AuthoredContainerMountImplementation-ReviewState.md) | [First remediation](AuthoredContainerMountImplementation-RemPlan.md) |
| 2 | [NO-GO](AuthoredContainerMountImplementation-ReviewCode-2.md) | [NO-GO](AuthoredContainerMountImplementation-ReviewState-2.md) | Stopped at the architectural limit |

## Open blockers

- **Application-root admission (State P1-2).** Omitting the last authored
  application root bypasses preflight. Transactional can publish an empty
  tree and run cleanup. Direct can retire the live root.
- **Enclosing native attachment (Code P1-2).** A single Direct update that
  introduces authored output under an existing native parent can reach
  native capacity checks after reconciliation has begun. The valid
  parent and its previous children can be lost.
- **Revision consistency (State P2-7).** Even when both participating
  boundaries are known, an invalidation during preparation can replace
  the input for the already admitted revision. Both runtimes can skip an
  otherwise valid update.
- **Shared-host membership and isolation (Code P1-1, State P1-3).**
  Both reviewers reproduced failures when the first authored contributor
  appears at a previously ordinary host. Transactional can also consume
  unrelated pending work when preparation rejects a coalesced ancestor.
- **Routed raw native subtrees (Code P0-1).** Direct places the raw caller
  widget but silently omits its descendants. Transactional preserves them.
- **Older host fallback (State P2-6, Code P2-5).** An ordinary wrapper can
  hide the planning requirement until Direct has already written a
  native property. Both reviewers reproduced the same boundary failure.
- **Empty mount directives (Code P2-6).** Transactional rejects an empty
  mount directive between legitimate roots. Direct accepts the same layout.

The reviewers classified the first three items as distinct new
architectural failures. Code treats first use at a previously ordinary
host as a surviving case of the original membership defect. State
identifies it as new. Counting it once under the previous membership
finding still reaches the review-loop cap. The reports also file a
nonblocking introduction in the composition guide that still says an
authored container needs exactly one widget.

## Verified behavior

Both reviewers reran the original central-widget and status-bar swap on
Qt in both modes and both queue orders. The first remediation also
closed the original cases for ordering, legacy caller state and setter
retention, and last-exposure removal. The final focused core run passed
145 tests. Full source suites passed 1,595 Pyrolyze tests, 479 Qt tests,
77 Tk tests, and 41 Grip tests, with existing skips and the Tk expected
failure. The final Grip run followed a correction to the new Tk demo
assertion, which uses the frame's background option directly.

The round 2 wheel and source distribution builds and Twine checks
passed. Installed candidate wheels ran the live Grip demo in both
runtimes on Qt and Tk. Both backend wheels also passed ordinary-widget
smoke checks with Pyrolyze 0.1.2 in both modes. An earlier official Tk
release check inherited a mismatched Tcl script path. Using the Tcl/Tk
bundled with each affected interpreter passed those checks on the
initial checkpoint.

## Next decision

The implementation needs a revised staging boundary before another
approval round. Admission needs to account for both the accepted and
proposed attachment sets, expand to newly discovered contributors, and
preserve the revisions initially selected for preparation. The engine and
host adapters already supply the native validation facts used by the
counterexamples. This checkpoint records the implementation decision
only. The [accepted design](AuthoredContainerMountDesign-Ownership-ReviewCheckpoint.md)
and requirements govern any revision.
