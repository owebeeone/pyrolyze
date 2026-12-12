# Transactional recovery of independently queued descendants

**12 December 2026, Sydney.** **NO-GO** at `d20313be07deea621a3285cdd2460ce28faa9865`.

The [operator brief](TransactionalDescendantRecovery.md) addresses
[Code P2-29](TransactionalWrapperRecovery-ReviewCode-4.md) and
[State P2-46](TransactionalWrapperRecovery-ReviewState-4.md) from the
[previous review](TransactionalWrapperRecovery-ReviewCheckpoint.md).
A child's accepted bar can appear in a parent's output. An independently
queued descendant controls the bar when its own placement changes.
An effect alone leaves the slot with the component that controls
its presence.

| Reference | Commit |
| --- | --- |
| Core baseline | `a5eb97d057dcf0f7111bb09dae55ebee9cf59e7e` |
| Qt | `ab1a870327d6d11b474c54d5529a31ac83210598` |
| Tk | `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` |
| Grip integration | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` |

## Independent review

[Code](TransactionalDescendantRecovery-ReviewCode.md) and
[State](TransactionalDescendantRecovery-ReviewState.md) confirmed the
original examples on `5d5aa980c0e066ad607e61d9f71a96e1ca23bee5`.
Both returned NO-GO after independently observing a spurious capacity
error when a helper ran an effect. Code P2-30 and State P2-47 identified
the same missing distinction. The [first correction](TransactionalDescendantRecovery-RemPlan.md)
defers the decision until the scheduler has discovered the participants'
actual placement changes.

[Code](TransactionalDescendantRecovery-ReviewCode-2.md) and
[State](TransactionalDescendantRecovery-ReviewState-2.md) verified the
effect-only correction on `ee8cf88d0e87e482a66744747b87e2cc7b53e5d7`.
Code returned GO. State returned NO-GO for P2-48 when a child replaces
a bar that the parent is withdrawing. The [second correction](TransactionalDescendantRecovery-RemPlan-2.md)
links confirmed capacity conflicts to any joint retry and reports the
original conflict if the group has no such retry.

[Code](TransactionalDescendantRecovery-ReviewCode-3.md) and
[State](TransactionalDescendantRecovery-ReviewState-3.md) verified
P2-48 on `fa804e596c68230d34922fb036f72cf4ed9852cd`. Code reported
GO. State reported NO-GO for P2-49 when an intervening route failure
prevented capacity validation. Neither found a new architectural
cause. The [final local correction](TransactionalDescendantRecovery-RemPlan-3.md)
uses the review loop's non-architectural allowance after two ordinary
remediation rounds. It preserves the outstanding diagnostic until the
joint retry settles.

[Code](TransactionalDescendantRecovery-ReviewCode-4.md) and
[State](TransactionalDescendantRecovery-ReviewState-4.md) verified the
previous cases at `d20313be07deea621a3285cdd2460ce28faa9865`. Both
returned NO-GO. The reviewers independently found that a confirmed
status conflict could disappear from the diagnostics. The causes differ.

## Open findings at the review limit

| Finding | Observation and impact | Proposed correction and closure check |
| --- | --- | --- |
| [Code P2-31](TransactionalDescendantRecovery-ReviewCode-4.md) | Validation records central and status conflicts but displays only the first. In eight variants per drain this suppresses the outstanding status error. | Match the capacity diagnostic actually delivered. Require seven errors including three central conflicts and one status conflict. |
| [State P2-50](TransactionalDescendantRecovery-ReviewState-4.md) | The parent recovers central while both status writers remain rejected. Its success erases their diagnostic in 16 variants per drain. | Retain the parent link for retry, but use the competing writers to decide whether the diagnostic is resolved. Verify central recovery, rejected effects, original bar and seven errors through menu repair. |

Each reviewer independently tested their own correction in memory.
Each restored all affected variants and passed 266 controls per delivery
method. The two proposals have not been tested together or committed.
Neither reviewer identified a new architectural cause. All permitted
remediation rounds have been used. The findings await an operator
decision.

## Verification

After accounting for Qt's hidden temporary bar in the test setup, all
24 [new cases](../tests/test_authored_rejection_groups.py) failed on
the baseline because the queued child update was missing. All 24
passed after the correction. Another 24 in-memory cases inserted an
intermediate component and also passed. The 169 recovery cases passed
with both posted events and synchronous delivery.

The full offscreen run on `5d5aa98` passed 2,810 tests. On that same
revision 48 new effect-only cases reported an extra capacity error.
All 217 focused cases passed under both delivery methods on `ee8cf88`.

The full offscreen run on `ee8cf88` passed 2,858 tests. All 16 additional
competing-replacement cases produced an extra capacity error on that
revision. On `fa804e5` all 234 focused cases passed with posted and
synchronous delivery. The no-retry control reported the genuine conflict
once and retained the original UI.

The full run on `fa804e5` passed 2,875 tests. The 16 new blocked-retry
cases on that revision lost the conflict. The 16 new controls which
reached validation reported the persistent conflict once. All 266
recovery cases passed under both delivery methods on `d20313b`.

The full offscreen regression run passed **2,907 tests** with eight skips,
one expected failure and one Tix deprecation warning. The core partitions
are disjoint.

| Suite | Passed | Skipped | Expected failures |
| --- | ---: | ---: | ---: |
| Core, posted updates | 375 | 0 | 0 |
| Core, native boundaries and placement plan | 226 | 0 | 0 |
| Core, Direct Mode | 42 | 0 | 0 |
| Core, documentation examples | 255 | 1 | 0 |
| Core, remaining tests | 1,408 | 6 | 0 |
| Qt | 481 | 0 | 0 |
| Tk | 79 | 1 | 1 |
| Grip integration | 41 | 0 | 0 |

## Separate follow-up

Both reviewers independently reproduced a pre-existing extra status
diagnostic when the waiting child's tooltip changes in four reversed,
non-nested cases per delivery method. The replacement and effects survive.
Their in-memory checks resolved this by reading the current accepted
host. Investigate stale host identity separately as described in the
[second plan](TransactionalDescendantRecovery-RemPlan-2.md). The same
diagnostic occurs on the original baseline and does not block this fix.

The [third State review](TransactionalDescendantRecovery-ReviewState-3.md)
found a separate pre-existing failure when a second gate change follows
withdrawal. Eight variants per delivery method published conflicting
effects and failed reconciliation on the baseline and reviewed revisions.
Investigate validation before publication separately as recorded in
the [third plan](TransactionalDescendantRecovery-RemPlan-3.md). This
does not block the scoped recovery correction.

This review is limited to the descendant recovery change. The six
wider release findings and deferred equivalent advertisement retain
their previous dispositions. No performance measurements, public API
changes or release approval are part of this checkpoint.
