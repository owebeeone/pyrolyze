# Authored container mount implementation round 5 review

**Status. NO-GO on the round 5 revisions. Both independent reviewers blocked implementation acceptance. The reviewed commits and evidence remain local.**

The operator authorized integrating the three isolated corrections with the
startup and rejection changes in `6521e8f`, then rerunning the independent
review. The [round 4 checkpoint](AuthoredContainerMountImplementation-ReviewCheckpoint-4.md)
records the prior verdict. The [remediation plan](AuthoredContainerMountImplementation-RemPlan-4.md)
maps each previous finding to its replay. Pyrolyze core was the only
implementation repository changed for this continuation.

| Repository | Reviewed revision |
| --- | --- |
| Pyrolyze | `df8cf97baf04b3d222e8734d3a7240d798658aef` |
| Pyrolyze Qt 6 | `ab1a870327d6d11b474c54d5529a31ac83210598` |
| Pyrolyze Tk | `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` |
| Grip Pyrolyze | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` |

| Axis | Verdict |
| --- | --- |
| Code and Surface | [NO-GO](AuthoredContainerMountImplementation-ReviewCode-5.md) |
| State | [NO-GO](AuthoredContainerMountImplementation-ReviewState-5.md) |

## Verified replays

The reviewers replayed all five original cases on the pinned round 5 tuple.
The separately scheduled application-root exchange completed without a
temporary empty-root transition. The app-owned native role exchange
synchronized a complete set on the existing Qt window. Its original
covered-subscriber sequence applied the admitted update before rejecting
the later overflow. Rejected placement preserved separately queued
property-only and effect-only siblings in the original cases. Invalid
wrapped startup made zero native creates and fired zero lifecycle
callbacks. Valid startup still executed each body once.

The passing replays establish the corrections for those entry paths.
The reviews found additional paths for the same invariants and a new
rejection recovery restriction.

## Remaining findings

| Finding | Observed result |
| --- | --- |
| Code P1-1 | When one app-owned setter exchanges two root contributors, Direct can publish temporary zero or two roots inside nested apply and close the host. An opted-in zero transition can also fire spuriously. |
| State P1-6 | Removing the last authored contribution from a retained native host can omit final attachment validation. Direct closed a Qt window on duplicate status bars. Transactional published both status bars and ran cleanup before reconcile rejected them. The lane owner reproduced both outcomes independently. |
| Code P2-1 and State P2-10 | When an ordinary retained ancestor owns the native host, Direct can read a later input during preparation and reject the valid earlier exchange. Both reviewers reproduced the store case. State also reproduced it with a local setter. |
| Code P2-2 and State P2-11 | A Transactional ancestor can absorb a queued independent descendant and discard its revision when the ancestor's placement is rejected. Code reproduced a tooltip and effect update under a native host. State reproduced an effect-only update under a strict application root. |
| Code P2-3 | Both runtimes discard a separately queued attachment to a disjoint native role after another role's authored placement fails. The recovery checks require an unchanged attachment tree, so the pending menu and its effect are lost. |
| State P2-12 | Direct can discard a property-only update because a constant native-local advertisement was emitted as a new Python object with the same placement and ownership fields. |

## Verification and disposition

The pinned core revision passed 1,677 tests with seven skips. The full
Qt, Tk, and Grip suites passed 481, 79, and 41 tests respectively. Tk
recorded one skip and one expected failure. The four wheels and four
source distributions passed Twine checks. Installed imports and the
Grip demo passed with Qt and Tk in both runtime modes. Each independent
review passed 167 focused core tests, 14 Qt tests, 10 Tk tests, and
four Grip tests.

The review loop stopped at this verdict. Code classified the unchanged-tree
recovery policy as a new architectural cause in the reopened review. The
remaining work requires a decision on the runtime boundary that owns
preparation, final attachment application, and recovery throughout an
enclosing render. The tuple remains unaccepted and unpushed.

The [round 6 checkpoint](AuthoredContainerMountImplementation-ReviewCheckpoint-6.md) records the subsequent operator-authorized review.
