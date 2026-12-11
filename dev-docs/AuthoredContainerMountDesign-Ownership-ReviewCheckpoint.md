# Authored container mount design acceptance

**Status. Accepted at Pyrolyze `599482ee613776bb0387a432afbbd90f3251a7d3`
after both Consistency and Safety reported GO. This accepts the design
only.**

Review completed 11 December 2026 (Australia/Sydney).

The operator authorized revising the design after the
[previous design review](AuthoredContainerMountDesign-ReviewCheckpoint.md) stopped. The new review
covered the [design](AuthoredContainerMountDesign.md) against the
[accepted requirements][requirements]. The runtime, compiler, tests, Grip
integration, and native backends supplied reference evidence.

| Review | Pyrolyze revision | Consistency | Safety | Disposition |
| --- | --- | --- | --- | --- |
| 1 | `6b7f10da61c90a9211fdef25f76df6b920809460` | [GO](AuthoredContainerMountDesign-Ownership-ReviewConsistency.md) | [NO-GO](AuthoredContainerMountDesign-Ownership-ReviewSafety.md) | [Remediation](AuthoredContainerMountDesign-Ownership-RemPlan.md) |
| 2 | `599482ee613776bb0387a432afbbd90f3251a7d3` | [GO](AuthoredContainerMountDesign-Ownership-ReviewConsistency-2.md) | [GO](AuthoredContainerMountDesign-Ownership-ReviewSafety-2.md) | Design accepted |

| Reference repository | Revision |
| --- | --- |
| Grip Pyrolyze | `dcce831e405a47e64a197e3793438287a38cbb89` |
| Pyrolyze Qt 6 | `677d1a569f27ecfc98720892349a0ac40a7b8621` |
| Pyrolyze Tk | `f9f7779105f74a786213375e446875656d135ad4` |

## Outcome

- Public mount discovery uses the existing distinction between the
  component's authored layout and incoming caller content before either
  runtime places the caller's children. Explicit forwards identify the
  chosen nested invocation.
- At a shared mount, the inner caller's children precede the outer
  caller's children, preserving the existing nested ordering in both modes.
- The new review uncovered and closed a Direct placement blocker.
  A logical caller has one lifetime even when its native outputs are
  routed to different hosts. Each output has its own placement, and a
  host move preserves the caller's state. The two final reviews retraced
  the same split-output scenario, including an invalid update and cleanup.

## Implementation evidence

The Consistency review recorded two nonblocking follow-ups. Exercise
native-local resync with a clean routed caller so that a host-local
remount cannot silently drop or reorder a routed child. Document the
schema fields each theme backend supports and cross-check the documented
fallback against the shared fixture.

The first implementation proof still needs to establish Direct
pre-write staging and Transactional access to the host's read-only
attachment and root-admission facts. This checkpoint used pinned source
inspection and design traces. Draft references, forwarding example
syntax, and whitespace checks passed.

[requirements]: AuthoredContainerMountRequirements.md
