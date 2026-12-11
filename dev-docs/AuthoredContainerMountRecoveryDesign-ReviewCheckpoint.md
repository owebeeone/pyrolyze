# Authored mount recovery design acceptance

**Accepted for design only at Pyrolyze
`656513957e906868e09f28bc69cbeb5e0bd64667` on 12 December 2026.**
Both independent reviewers reported GO on the same revision of the
[amendment](AuthoredContainerMountRecoveryDesign.md). The operator
authorized the focused design change and requested no serious
performance regression.

| Revision | Consistency | Safety | Outcome |
| --- | --- | --- | --- |
| `97eda4f3a63951c6a867c7f0198ff9e26d98ff71` | [GO](AuthoredContainerMountRecoveryDesign-ReviewConsistency.md) | [NO-GO](AuthoredContainerMountRecoveryDesign-ReviewSafety.md) | [Revise retry rule](AuthoredContainerMountRecoveryDesign-RemPlan.md) |
| `656513957e906868e09f28bc69cbeb5e0bd64667` | [GO](AuthoredContainerMountRecoveryDesign-ReviewConsistency-2.md) | [GO](AuthoredContainerMountRecoveryDesign-ReviewSafety-2.md) | Safety P2-1 closed in design |

| Reference repository | Unchanged revision |
| --- | --- |
| Pyrolyze Qt 6 | `ab1a870327d6d11b474c54d5529a31ac83210598` |
| Pyrolyze Tk | `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` |
| Grip Pyrolyze | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` |

The design records proposed and displaced placements before validation
and accounts for covered child work even when a parent succeeds. Both
reviewers retraced a failed two-owner exchange where a deferred correction
from one owner requires the other owner's pending move. The amended rule
keeps their scheduling information together until the corrected proposal
can run. A second invalid proposal stops without an automatic retry loop.

## Evidence still required

The [round 7 implementation verdict](AuthoredContainerMountImplementation-ReviewCheckpoint-7.md)
remains NO-GO. Its three regressions and both successor cases require
implementation and runtime verification. The existing advertisement
deferral remains unchanged.

The [performance checks](AuthoredContainerMountRecoveryDesign.md#performance-acceptance)
compare both modes with their own pre-change implementation, including
sparse and bulk updates and visible Qt latency. Retain individual samples
alongside the visible profiler summaries. The reviewed revision proposed a 10%
investigation trigger. No benchmarks or runtime tests ran in this review.

## Operator clarification after review

The operator subsequently set a working tolerance of up to 5% slower
for Direct Mode only. Investigate larger median slowdowns per workload
against the Direct baseline. Transactional Mode retains the proposed
10% investigation trigger. Any visible responsiveness loss still
warrants investigation in either mode.
