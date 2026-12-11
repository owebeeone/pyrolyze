# Authored container mount implementation round 7 review

**NO-GO on 12 December 2026.** Both reviewers verified the three original
reproductions. Three P2 defects remain. The revision is local and unaccepted.

The operator authorized correcting the three findings in the
[round 6 checkpoint](AuthoredContainerMountImplementation-ReviewCheckpoint-6.md)
and running another independent review. The
[remediation plan](AuthoredContainerMountImplementation-RemPlan-6.md)
maps each finding to its closure tests. This revision changes Pyrolyze
core and core regression tests. Qt, Tk and Grip were verification hosts.
The original Code and State reviewers independently reassessed the same
committed revision.

| Repository | Reviewed revision |
| --- | --- |
| Pyrolyze | `27681d68b482717246de157cf329bd4ed6ff170f` |
| Pyrolyze Qt 6 | `ab1a870327d6d11b474c54d5529a31ac83210598` |
| Pyrolyze Tk | `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` |
| Grip Pyrolyze | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` |

## Changes under review

- **Code P2-1 and State P2-13.** Direct records the scheduled revision
  of the rendering component at entry. Failure cleanup preserves a
  later invalidation. The posted Qt tests exercise a local setter, a
  synchronous store and a real Grip tap with app and nested owners.
  A second rejection without another notification checks for retry loops.
- **Code P2-2 and State P2-15.** Direct carries attachment exclusions
  from an enclosing failure into the remaining work for that host in the
  same batch. The tests vary ownership and setter order for central
  widgets, status bars, independent menus and property changes.
- **Code P2-3 and State P2-14.** Both runtimes associate final capacity
  failures with the retained host. Validation keeps the first diagnostic
  and records each conflicting role on that host. The tests include
  two competing menus and a single panel proposing both an extra status
  bar and a menu. Hosts with cross-role constraints keep their existing
  conservative validation.

The operator permits newer input to supersede a render and requires
delivery of a valid current update. The operator's separate deferral
of round 5 State P2-12 remains limited to a property-only sibling
recreating an equivalent native-local advertisement.

## Verification by the lane owner

An additional Qt probe combined a newer owner notification with a
rejected capacity change and independent menu and tooltip updates.
It passed eight combinations of runtime, setter order and conflicting
role. Only the initial and latest owner effects ran, the original
window survived, and the menu effect ran once.

The full core suite passed 1,771 tests with seven skips and one Tk Tix
deprecation warning. The full Qt suite passed 481 tests. Tk passed 79
with one skip and one expected failure. Grip passed 41. Four wheels
and four source distributions passed strict Twine checks. The isolated
installation loaded all four packages from the installed wheels. The
themed panel checks passed with both Qt and Tk in Direct and
Transactional modes.

The lane owner independently reproduced Code P2-1 by adapting the
app-owned capacity fixture. The first update recovered the menu while
rejecting the extra central widget. After both inputs were reset in
one batch, Direct removed the menu and recorded effects
`[False, True, False]`. Transactional still had one menu and effects
`[False, True]` after posted events and an extra drain. Both setter
orders agreed.

## Merged verdict

The [Code and Surface report](AuthoredContainerMountImplementation-ReviewCode-7.md)
and the [State report](AuthoredContainerMountImplementation-ReviewState-7.md)
each verified all three original reproductions. The lost Direct
notification is closed. Additional probes found two more paths where
recovery lacks the enclosing placement information and one where
Transactional drops a later valid update. Each reviewer passed 261
focused core tests, 14 Qt tests, 10 Tk tests and four Grip tests.

| Finding | Observed behavior and requirement |
| --- | --- |
| Code P2-1 | Transactional can finish a valid parent reset without processing a queued child reset. The menu or tooltip stays stale. A successful ancestor must account for work it took from the queue. |
| Code P2-2 and State P2-16 | When an authored panel appears for the first time, recovery has no accepted roots for it. Direct can publish a competing child and both modes can drop an independent menu. The proposed contribution must participate in deciding which placements conflict. |
| Code P2-3 and State P2-17 | When validation fails inside a retained authored root, Direct loses the panel's roles on the enclosing window. Depending on who owns the update, Direct can allow a competitor or lose an independent menu. The outer placement decision must survive the inner failure. |

Both reviewers independently found the first-use and inner-capacity
failures. The Code reviewer found the reset failure. All three violate
the existing [candidate membership contract](AuthoredContainerMountDesign.md#candidate-membership).
Neither reviewer identified a new architectural cause or an additional
backend requirement. The equivalent-advertisement deferral does not
cover these failures.

The operator reopened this implementation for the three round 6
corrections and one further review. Earlier rounds reached the
review-loop limit on automatic remediation of the same implementation.
The [proposed corrections](AuthoredContainerMountImplementation-RemPlan-7.md)
are pending. No push or release followed this review.
