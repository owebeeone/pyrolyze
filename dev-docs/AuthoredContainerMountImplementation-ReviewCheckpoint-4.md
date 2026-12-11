# Authored container mount implementation round 4 review

**Status. NO-GO on the round 4 revisions. Both reviewers blocked implementation acceptance. The reviewed commits and the evidence remain local.**

The [round 5 checkpoint](AuthoredContainerMountImplementation-ReviewCheckpoint-5.md) records the next independent review.

The user authorized this review after the [round 3 checkpoint](AuthoredContainerMountImplementation-ReviewCheckpoint-3.md). The [continuation plan](AuthoredContainerMountImplementation-RemPlan-3.md) focused on the five remaining cases in Pyrolyze core. Qt, Tk, and Grip supplied reference implementations and verification.

| Repository | Reviewed revision |
| --- | --- |
| Pyrolyze | `87880049a596319bbe8b4227052e3b9a8f438d1f` |
| Pyrolyze Qt 6 | `ab1a870327d6d11b474c54d5529a31ac83210598` |
| Pyrolyze Tk | `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` |
| Grip Pyrolyze | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` |

| Axis | Verdict |
| --- | --- |
| Code and Surface | [NO-GO](AuthoredContainerMountImplementation-ReviewCode-4.md) |
| State | [NO-GO](AuthoredContainerMountImplementation-ReviewState-4.md) |

## Verified corrections

Both reviewers confirmed that the revised implementation rejects removal of a previously accepted public authored root before cleanup when the empty-root flag is off. The original separately scheduled root exchange, wrapped updates on planning-enabled hosts, and isolation of an ordinary component-body failure also passed. Admitted store values held for explicitly grouped updates in both modes. The combined Qt probe exercised a separately scheduled application-root exchange, a late store notification, and an independent effect.

## Remaining findings

| Finding | Observed result |
| --- | --- |
| Code P1-1, nested application-root sync | Direct validates a legal root exchange but a retained ordinary wrapper publishes an intermediate zero-root state. The strict host can retire and the opted-in host can receive a spurious empty-root notification. |
| State P1-5, application-owned native placement | Direct validates a legal Qt central/status swap but syncs the native parent before its full child list is installed. The temporary duplicate status slot can retire the root. |
| Code P2-1 and State P2-7, input capture under a dirty ancestor | Transactional can render a covered subscriber before holding its admitted store input. A later revision replaces the one needed for the first valid exchange. |
| Code P2-2 and State P2-9, rejection scope | Rejecting an authored placement can consume unrelated pending work that shares its host, including an effect-only update or an ordinary native property update. |
| Code P2-3, startup validation | With mount planning enabled, Direct can create widgets and deliver mount and unmount callbacks before rejecting an invalid authored route behind ordinary wrappers. |

## Verification and disposition

The pinned core revision passed 1,633 tests with seven skips. Both independent reviews also passed the focused suites across core, Qt, Tk, and Grip. Full Qt, Tk, and Grip integration runs passed 481, 79, and 41 tests respectively. Tk recorded one skip and one expected failure. The four wheel and source distributions passed Twine checks. Wheel imports and the installed Grip theming demo passed with both backends and both runtime modes.

Isolated trials after the review pin reproduced and addressed the two premature Direct sync cases and the covered Transactional subscriber case individually. The trials were outside the reviewed revisions. Rejection scope and startup validation still need correction.

The review stopped at the review-loop limit after the reviewers identified new architectural causes in nested application sync, native parent sync, and rejection scope. The changes remain local pending implementation acceptance.
