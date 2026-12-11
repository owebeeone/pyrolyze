# Authored container mount design remediation round 2

Both reviewers reported NO-GO at
`f62ccb6a759090f3af1fd336c43900544d28ab1d` and closed all their first-round
findings. Safety classified the newly identified gap in candidate membership
as one architectural root cause.

[Consistency report](AuthoredContainerMountDesign-ReviewConsistency-2.md) and
[Safety report](AuthoredContainerMountDesign-ReviewSafety-2.md).

| Finding | Disposition | Closure check |
| --- | --- | --- |
| Safety P2-4 | Group already-pending dependent emissions by affected lookup and attachment scopes before either runtime publishes or applies them. | In both queue orders and modes, one change queues a provider renaming a mount and a caller moving its request to the new name. The shared candidate succeeds and preserves child state. Either half by itself fails without changing placement. Unrelated work can finish. |
| Consistency P2-1 | Retain caller provenance through native attachment validation and report all authored requests implicated in a shared failure, with the native cause. | Trace incompatible type and shared-capacity violations. Both modes diagnose the authored invocation and original selectors, preserve committed placements, and recover. |
| Consistency P3-1 | List the transform and fixture documentation as future implementation-time updates. | Verify the two references and identify the native-local versus authored forwarding ownership distinction. |

The patch is confined to the design. The grouping proposal uses the
existing Transactional outer completion scope and Direct pending fiber
batch as starting points. The prototype must prove that dependent work can
be grouped while independent renders keep their existing isolation.
