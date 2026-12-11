# Authored container mount design review checkpoint

**Status. NO-GO on Pyrolyze `997d49d045640d58bec832e5c91b04e8f7e77f3d`.
The review stopped after two remediation rounds. An architectural finding
remains open and requires an operator disposition under the review-loop cap.**

Review completed 11 December 2026 (Australia/Sydney).

The review covered the [design draft](AuthoredContainerMountDesign.md) and its index entry against
the [accepted requirements](AuthoredContainerMountRequirements.md). The
runtime, compiler, tests, Grip integration, and native backend repositories
provided read-only reference evidence. This checkpoint records design
review evidence and the unresolved decisions.

| Review | Pyrolyze revision | Consistency | Safety | Disposition |
| --- | --- | --- | --- | --- |
| 1 | `0e9570a446271eb5271f7daf7c69769a06724e34` | [NO-GO](AuthoredContainerMountDesign-ReviewConsistency.md) | [NO-GO](AuthoredContainerMountDesign-ReviewSafety.md) | [Remediation 1](AuthoredContainerMountDesign-RemPlan.md) |
| 2 | `f62ccb6a759090f3af1fd336c43900544d28ab1d` | [NO-GO](AuthoredContainerMountDesign-ReviewConsistency-2.md) | [NO-GO](AuthoredContainerMountDesign-ReviewSafety-2.md) | [Remediation 2](AuthoredContainerMountDesign-RemPlan-2.md) |
| 3 | `997d49d045640d58bec832e5c91b04e8f7e77f3d` | [NO-GO](AuthoredContainerMountDesign-ReviewConsistency-3.md) | [NO-GO](AuthoredContainerMountDesign-ReviewSafety-3.md) | Stopped at the remediation cap |

The same reference revisions were used throughout.

| Reference repository | Revision |
| --- | --- |
| Grip Pyrolyze | `dcce831e405a47e64a197e3793438287a38cbb89` |
| Pyrolyze Qt 6 | `677d1a569f27ecfc98720892349a0ac40a7b8621` |
| Pyrolyze Tk | `f9f7779105f74a786213375e446875656d135ad4` |

## Open findings

- **Safety P2-5 — Source of public mount declarations.** The draft names
  the enclosing invocation as the owner without defining ownership before
  caller content is placed. A caller-supplied frame could advertise a name
  onto the receiving component's surface and become its own destination.
  A separate caller frame could also supply the name without forming a
  cycle. The proposed correction is to build the surface from the
  invocation's own authored layout and explicit forwards before routing
  caller contributions. The reviewer classified this as architectural.
- **Consistency P2-1 — Order at a shared anchor.** An inner component's
  direct caller and an outer caller using a forward can reach one anchor.
  Ordering each caller separately leaves their combined order undefined.
  Specify a single merge order based on authored placement, preserving
  the inner-before-outer order of the equivalent legacy composition.
- **Consistency P3-1 — Future guide changes.** The transform and fixture
  guides also need the accepted selector rules for exposed defaults and
  a selected forward whose terminal destination disappears. The reviewer
  classified this as nonblocking.

## Closed during review

Both first-round reviewers independently found that a route can change
when an earlier absent selector becomes available and that the
Transactional planner boundary must preserve legacy callers. The revised
design replays retained requests and covers existing hostless or older
callers. The reviewers also verified early application-root admission,
preparation of jointly valid pending updates, and caller-facing diagnostic
provenance after native validation rejects a selected route.

Verification consisted of reading pinned source, re-tracing the reported
counterexamples, and checking document whitespace, reference links, and
the forwarding sketch's Python syntax. The scheduling and host planner
prototypes remain implementation feasibility work. The separate mount
reference discrepancy is recorded in the [requirements checkpoint][reference].

[reference]: AuthoredContainerMountRequirements-ReviewCheckpoint.md#separate-reference-finding
