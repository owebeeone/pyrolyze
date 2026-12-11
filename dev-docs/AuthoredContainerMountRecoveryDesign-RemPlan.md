# Recovery design amendment review 1

[Consistency](AuthoredContainerMountRecoveryDesign-ReviewConsistency.md)
reported GO and [Safety](AuthoredContainerMountRecoveryDesign-ReviewSafety.md)
reported NO-GO at `97eda4f3a63951c6a867c7f0198ff9e26d98ff71`.

**Safety P2-1 is accepted for correction.** Suppress an unchanged failed
placement proposal as a group. Account for held and newly queued revisions
before releasing the links to its participants. Reconsider eligible
members together when one has a successor during the attempt. Preserve
ordinary body retry rules, lifetime checks and independent work.

Closure requires both reviewers to trace the two-owner exchange and
invalid-successor control in the amended design. The implementation
will need posted regressions in both runtimes and setter orders.

The consistency review also noted that the existing visible Qt profiler
summarizes its samples. Retain the individual observations during later
evidence collection. No profiler change is required by this design review.
