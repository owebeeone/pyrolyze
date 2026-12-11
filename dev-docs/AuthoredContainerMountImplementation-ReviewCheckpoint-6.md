# Authored container mount implementation round 6 review

**NO-GO on 12 December 2026.** Both independent reviewers reported the
same three P2 defects. Neither reported a P0, P1 or new architectural
cause. The implementation remains local and unaccepted.

The operator reopened the [round 5 review](AuthoredContainerMountImplementation-ReviewCheckpoint-5.md)
for the [selected fixes](AuthoredContainerMountImplementation-RemPlan-5.md)
and another independent review. Only core code, core tests and the
design and review records changed. The three integration repositories
provided the verification hosts.

| Repository | Reviewed revision |
| --- | --- |
| Pyrolyze | `85308f4ea439f5a5c50af17d49e7564e983e8518` |
| Pyrolyze Qt 6 | `ab1a870327d6d11b474c54d5529a31ac83210598` |
| Pyrolyze Tk | `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` |
| Grip Pyrolyze | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` |

The [Code and Surface report](AuthoredContainerMountImplementation-ReviewCode-6.md)
and [State report](AuthoredContainerMountImplementation-ReviewState-6.md)
each record the original replays, changed paths, evidence and verdict.
Each reviewer ran 209 focused core tests, 14 Qt tests, 10 Tk tests and
four Grip tests. All passed. The failures below came from additional
probes. Both reviewers checked the same clean revisions at entry and exit.

## Disposition of the prior findings

- The application-owned root exchange now keeps one valid root throughout
  synchronization. Both empty-root policies passed without spurious empty
  callbacks. Departing authored output now triggers validation on the
  retained window. The lone reverse exchange kept the widgets and effects
  alive, and the valid paired exchange cleaned up exactly once.
- The original Transactional queued tooltip and effect-only cases passed
  in both orders. The original missing-route failure now lets an independent
  menu through while keeping separately queued competitors together.
- The operator permits newer input to supersede a render. Both reviewers
  accepted the original late-read case under the
  [clarified contract](AuthoredContainerMountDesign.md#candidate-membership).
  A new notification to the failing owner still requires a refresh.
- Round 5 State P2-12 remains deferred by the operator. That exception
  covers a property-only sibling recreating an equivalent advertisement.
  The final-capacity failure below also reproduces without advertisements.

## Merged findings

| Independent reports | Observed behavior and violated requirement |
| --- | --- |
| Code P2-1 and State P2-13 | Direct removes a new invalidation for the component whose render failed. With a real Grip tap the valid value 2 never appears after a rejected 1. The runtime must deliver the fresh refresh. |
| Code P2-2 and State P2-15 | When the app owns the invalidation, Direct publishes a child competing for the rejected slot and runs its effect. The same proposal with a separate owner stays rejected. Dependent changes must be decided together. |
| Code P2-3 and State P2-14 | Both modes lose an independent menu and its effect after the host rejects a second central widget or status bar. Independent work must remain eligible through final validation. |

These are three defects across six report entries. The first concerns
Direct scheduler cleanup. The other two continue the existing attachment
grouping and recovery problem. The public surface received no separate
blocker. The review-loop limit on automatic remediation of this same
implementation was reached in earlier rounds. This operator-requested
review ends here. The [proposed corrections and closure tests](AuthoredContainerMountImplementation-RemPlan-6.md)
remain pending. No push or release followed this verdict.

## Verification by the lane owner

The combined focused run passed 175 tests. Core passed 1,719 tests with
seven skips and one Tk Tix deprecation warning. The full Qt suite passed 481
tests. Tk passed 79 with one skip and one expected failure. Grip passed
41. All four wheels and four source distributions passed strict Twine
checks. Isolated wheel imports resolved to installed packages. The Grip
themed panel checks passed from installed wheels with Qt and Tk in both
runtime modes. These checks used the local package versions and did not
publish artifacts.

### Notifications and retry

With the normal posted Qt callbacks, a Grip tap changed during a render
and both runtimes displayed its new value. In the retained-window exchange
with a valid late value, Direct used the new value immediately. Transactional
read the earlier value first and then the new one. Both displayed the
panel and the latest status on the original window.

An invalid late value showed a difference in retry behavior. Direct
rejected the enclosing switch because it would duplicate the central
widget. A later subscriber notification ran, but its proposed status bar
conflicted with the original layout. Invalidating the window owner then
applied the panel and the latest status together. Transactional had
already applied the switch before rejecting the conflicting value, so
the later subscriber notification succeeded by itself. The operator
allows intermediate coalescing. This trace documents the effect of retry
scope separately from notification delivery.

### Independent menu after a status bar conflict

In the disjoint-role case from
`tests/test_authored_mount_recovery_roles.py`, expose the panel's
`local` destination explicitly and add a permanent status bar before
`owner(control)`. Keep the existing queued menu and tooltip changes.
When the panel tries to add a second status bar, the route still resolves
and host capacity rejects the placement. In both modes and both setter
orders the window, original panel and tooltip update survived. The
independent menu was missing and its effect history remained `[False]`
after an extra flush. Omitting only the panel invalidation applied the
menu and effect in all four controls.

The failure reaches enclosing validation in `_render_shared_mount_host`
and `_validate_authored_mount_plan`. Both paths report the capacity
error without identifying the failed role for recovery. Consequently
recovery refuses the independent attachment change. The failure concerns
an added menu, outside the deferred property-only advertisement case.
A correction should retain information about which host and roles
failed during final validation, revalidate independent changes against
accepted placements and keep competing additions together.

The [round 7 checkpoint](AuthoredContainerMountImplementation-ReviewCheckpoint-7.md) records the next operator-authorized review.
