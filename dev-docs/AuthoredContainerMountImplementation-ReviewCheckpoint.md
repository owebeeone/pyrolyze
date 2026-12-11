# Authored container mount implementation review

**Status. NO-GO on the round 2 tuple. Both reviewers rejected the
implementation. The review loop stopped at its architectural limit.**

Review completed 12 December 2026 (Australia/Sydney). The implementation
commits and review record are local. The push was contingent on approval.
The operator later reopened the review. See the
[round 3 checkpoint](AuthoredContainerMountImplementation-ReviewCheckpoint-3.md)
for the current verdict.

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

## Window lifetime decision

The operator clarified that a render may temporarily emit no windows
while the application keeps processing events. A later state update can
open a window again. For an already mounted application, the operator
approved an explicit opt-in to zero or one top-level UI elements. Qt and
Tk expose it as `mount_root(..., allow_empty_root=True)`, off by default.
On a one-to-zero update, the removed window runs its normal teardown and
the app's render context and state stay alive while its event loop is
running. The application chooses whether closing its last window ends
the loop. If it keeps running and a later update emits one element
again, the host mounts it in the same app. Initial mount with zero
elements is outside this decision.

The supported route on Qt and Tk is to retain `WindowRoot` and conditionally
emit its `Window` children. A native event loop probe observed one window,
zero windows, then one window again in both runtime modes on both
backends. The same setter worked across the transition. The Qt probe
disabled quitting on last-window close with
`setQuitOnLastWindowClosed(False)`. Tk used the host's existing hidden root.

## Open blockers

- **Application-root lifetime (State P1-2).** On a one-to-zero update,
  Direct retires the host. Transactional publishes the empty tree and
  runs cleanup before reconciliation rejects it. A Qt probe reproduced
  both outcomes on the baseline and the reviewed revision. The local
  opt-in accepts an empty update after a successful initial mount. Native
  timer tests exercise one-to-zero-to-one without a persistent
  `WindowRoot` in both modes on Qt and Tk. They verify one window
  teardown, retained app state, and reopening with the original state
  setter. They also verify that the default rejects an empty update and
  the opt-in still rejects an empty initial mount. The updated Qt and Tk
  hosts work with the previous core checkout in both modes when the flag
  is omitted and diagnose the unsupported opt-in. A native Qt probe
  also confirmed that an opted-in app can still use quit-on-last-window
  behavior. Full source suites passed 1,603 core, 481 Qt, and 79 Tk tests.
  The four Grip theme demo cases passed. Independent closure is pending.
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
  An isolated probe confirmed that preparing ordinary wrappers early
  blocks the partial write, but it also failed three existing Direct
  tests that require ordinary child errors to leave other work eligible.
  The local correction distinguishes missing planning from ordinary
  child errors and reuses each prepared render. The original wrapped
  case and first-time invocation pass with no native writes under the
  fake engine and with the original title and label intact on Qt.
  Existing child-error isolation and retry tests pass.
  A separate probe reproduced the partial write when an unchanged
  wrapper's child discovered the unsupported placement after a context
  provider scheduled it separately. The local correction prepares
  affected subscribers with the enclosing update, including subscribers
  in retained subtrees. It reuses their prepared output on acceptance.
  The paired regression and a Qt native probe verify zero native writes
  or preserved widget identity on rejection, a subsequent valid update,
  and one Direct render per attempt. The full core suite passed 1,603
  tests with seven skips, and the Qt and Tk authored-mount suites passed
  eight and six tests, respectively. Independent closure is pending.
- **Empty mount directives (Code P2-6).** At the reviewed revision,
  Transactional rejects an empty mount directive between legitimate
  roots. Direct accepts the same layout. At the operator's request, the
  local correction ignores empty directives during authored root
  collection. The paired regression verifies both the empty case and
  rejection before native writes when the directive emits a root.
  The full core suite passed 1,597 tests with seven skips. The Qt and
  Tk authored-mount suites passed eight and six tests, respectively.
  Independent closure is pending.

At the round 2 gate, the reviewers classified the first three items as
distinct new architectural failures under the policy reviewed at the
time. Code treats first use at a previously ordinary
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
