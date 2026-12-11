# Authored container mount implementation continuation review

**Status. NO-GO on the round 3 tuple. The reopened review is complete.
Both Code and State rejected implementation acceptance. The topic commits
and review evidence remain local.**

The [round 4 checkpoint](AuthoredContainerMountImplementation-ReviewCheckpoint-4.md) records the next independent review.

Review completed 12 December 2026 (Australia/Sydney). The operator
authorized the [continuation](AuthoredContainerMountImplementation-RemPlan-2.md)
after the [previous review](AuthoredContainerMountImplementation-ReviewCheckpoint.md)
stopped. The accepted design and the operator's explicit empty-root opt-in
govern this revision.

| Repository | Round 2 reviewed revision | Round 3 reviewed revision |
| --- | --- | --- |
| Pyrolyze | `d73e0ddba09dadce09583146b98bd36d51881e8e` | `d7b36cdb05ac2b2c23753787d9f204c1adc0dbea` |
| Pyrolyze Qt 6 | `5080c0e7305b93208a6f763854b9c01aa080833b` | `ab1a870327d6d11b474c54d5529a31ac83210598` |
| Pyrolyze Tk | `a057858c10abea54f68f818d1114694cb39fe106` | `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` |
| Grip Pyrolyze | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` |

| Axis | Verdict |
| --- | --- |
| Code and Surface | [NO-GO](AuthoredContainerMountImplementation-ReviewCode-3.md) |
| State | [NO-GO](AuthoredContainerMountImplementation-ReviewState-3.md) |

## Verified corrections

Reviewers verified raw Qt widget subtrees through rerender, empty
mount directives in both modes, and the capability-before-write
fallback on older hosts. The first-use native-parent placement now
rejects the lone invalid update and accepts the combined valid swap
in both queue orders. A pending update on a separate native host can
complete after rejection. The late `use_state` setter replay passes in
both modes. The Qt and Tk opt-in tests remove and reopen a window on
the same render context. Startup still requires one root, and the
native close behavior and older-core flag-off smoke tests passed.

## Open findings

| Earlier root or round 3 finding | Observed result |
| --- | --- |
| State P1-2, accepted application root removal | With the flag off, removing the last **previously accepted public authored root** still performs cleanup before reporting invalid cardinality. The original ordinary legacy path is outside this finding. |
| Code P1-1, State P1-4, application-root membership | A valid exchange between two pending one-root contributors can be applied as separate invalid zero- and two-root candidates. Both reviewers reproduced it under the normal Qt host. |
| Code P2-1, enclosing write through ordinary wrappers | With mount planning enabled, Direct can change an enclosing title before reaching an invalid authored route. The older-host capability correction covers the analogous case with planning disabled. |
| Code P2-2, State P2-7, external input revisions | An external-store notification during preparation can replace the input already admitted to the group. Both reviewers reproduced rejection of a valid earlier exchange. |
| Code P2-3, State P2-8, ordinary failure isolation | Under a constrained native parent, a plain child throwing can strand a separate ordinary property update. Both reviewers reproduced the regression in both modes. |

The reviewers agree on the application-root membership, external-store
revision, and ordinary isolation failures. State classifies the
application placement boundary as a new architectural cause. Code
treats it as an extension of shared membership. Both identify ordinary
failure isolation as an architectural regression introduced by the
broader grouping rule. The other findings continue earlier mutation
or revision boundary defects.

## Verification and disposition

Focused core regressions passed. The full core run passed 1,621 tests
with seven skips. The full Qt, Tk, and Grip suites passed 481, 79, and
41 tests, respectively. The Tk suite recorded one skip and one expected
failure. Package builds, Twine checks, wheel imports, and the installed
Grip demo passed for both native backends and runtime modes.

Isolated probes after the reviewed checkpoint verified three possible
corrections. Capturing admitted subscription values and deferring
notifications preserved a valid exchange in both modes and orders.
Validating and applying an application-root group together completed
the native Qt replacement in both orders. Checking the accepted public
root before a flag-off removal preserved the old window and its effect
in both modes. That check must exclude explicit retirement. These probes
were separate from the pinned implementation and did not undergo review.

The reopened gate stops on this verdict. A further implementation
candidate needs one preparation design that covers application host
membership, accepted output removal, transitive preparation, and
revision consistency while preserving ordinary failure isolation.
The existing backend entry points provide the native facts used by
the counterexamples. No release or push follows this verdict.
