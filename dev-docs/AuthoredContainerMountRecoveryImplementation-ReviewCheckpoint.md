# Authored container recovery implementation review

12 December 2026 · **NO-GO on both axes** at core `3f148324399dd48355430d30299bf229c2f4f4cd`.
The [design amendment](AuthoredContainerMountRecoveryDesign.md) remains approved.
No implementation revision in this cycle has been accepted or pushed.

## Review history

| Core reviewed | Independent reports | Outcome |
| --- | --- | --- |
| `600d2778d79b695cf9b952e88173f14f969207c9` | [Code](AuthoredContainerMountRecoveryImplementation-ReviewCode.md), [State](AuthoredContainerMountRecoveryImplementation-ReviewState.md) | Original reproductions closed. Four blockers led to the [first correction](AuthoredContainerMountRecoveryImplementation-RemPlan.md). |
| `c2b167be2de33e5fe5226887ad773b9d7a9d1908` | [Code](AuthoredContainerMountRecoveryImplementation-ReviewCode-2.md), [State](AuthoredContainerMountRecoveryImplementation-ReviewState-2.md) | Four closed. Five distinct cases led to the [second correction](AuthoredContainerMountRecoveryImplementation-RemPlan-2.md). |
| `3f148324399dd48355430d30299bf229c2f4f4cd` | [Code](AuthoredContainerMountRecoveryImplementation-ReviewCode-3.md), [State](AuthoredContainerMountRecoveryImplementation-ReviewState-3.md) | Five closed. Seven P2 findings remain open in combined cases. |

Both reviewers independently found that queued descendants can lose their
connection to an enclosing update and that adjacent contributions can escape
placement checks. Their examples differ. Neither identified a new architectural
cause. The most serious outcomes are visible changes from rejected updates
and failure to deliver a valid correction after further event processing.

The operator permits intermediate reads during rendering and requires delivery
of the latest valid update. The only deferred case remains State 5 P2-12
(equivalent advertisement recreation). None of these seven findings depends
on that deferral.

## Evidence and decision

[Verification and measurements](AuthoredContainerMountRecoveryImplementation-Verification-3.md)
cover core, the pinned Qt, Tk and Grip integrations, distribution checks and
40 timing comparisons against core `27681d68b482717246de157cf329bd4ed6ff170f`.
The suites passed 2,579 tests with eight skips and one expected failure.
The worst pooled slowdowns were 4.53% Direct and 0.83% Transactional, within
the respective 5% and 10% thresholds. The failures surfaced in additional
review probes. Qt, Tk and Grip remain unchanged verification references.

Two remediation rounds are complete. The review-loop exception for a further
round confined to non-architectural fixes cannot cover a change to shared
ownership across validation, rollback and retry. Pause here for an operator
decision. Recommend revisiting how both runtimes carry the same record of
who proposed each placement and which queued revisions it covers throughout
an update. Start with the [seven combined cases](AuthoredContainerMountRecoveryImplementation-RemPlan-3.md).
No further implementation or scope expansion is approved by this record.
