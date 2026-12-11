# Authored container ownership redesign remediation

The operator authorized a revised design and new review after the
[previous checkpoint](AuthoredContainerMountDesign-ReviewCheckpoint.md) stopped. On Pyrolyze
`6b7f10da61c90a9211fdef25f76df6b920809460`, the new reviewers closed the
previous ownership and ordering blockers. Consistency returned GO. Safety
returned NO-GO on one newly identified Direct placement design issue.

[Consistency report](AuthoredContainerMountDesign-Ownership-ReviewConsistency.md) and
[Safety report](AuthoredContainerMountDesign-Ownership-ReviewSafety.md).

| Finding | Disposition | Closure check |
| --- | --- | --- |
| Safety P2-6 | Preserve one logical component or structural fiber and project each emitted native root independently. Stage all affected placements with that fiber's update and retire its outputs without duplicating its lifecycle. | Route a stateful toolbar's two native emissions separately, move one to a second host while the toolbar is clean, rerender the toolbar, reject an invalid move, then unmount it. Check both outputs, the unchanged host, and one state and effect lifetime with one cleanup in both modes. |
| Consistency P3-1 | Include the layout guide's author-facing mount walkthrough in the future documentation changes. | Confirm its native-local example stays scoped and the design identifies exposure, typed keys, and the plain exposed-default case as guide updates. |

This first remediation in the authorized redesign cycle stays within
the design and accepted requirements. Fresh reviewers check the revised
Direct ownership projection and verify prior closure on the new pin.
