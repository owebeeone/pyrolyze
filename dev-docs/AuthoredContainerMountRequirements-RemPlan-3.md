# Authored container mount requirements remediation round 3

Both reviewers reported NO-GO at Pyrolyze
`738c792d8369f4fb6175b4ec045c7b1af8083338`. The prior-round findings are
closed. Both independently found that default inference must select a root
and use its native default rules for each child. Both classified their new
findings as bounded contract corrections. The review-loop skill permits
this third remediation round for non-architectural corrections.

[Consistency report](AuthoredContainerMountRequirements-ReviewConsistency-3.md)
and [Safety report](AuthoredContainerMountRequirements-ReviewSafety-3.md).

| Finding | Disposition | Closure check |
| --- | --- | --- |
| Consistency P2-6 and Safety P2-7 | Infer a unique root and apply its implicit native default resolver for each child. | With a leaf sibling and one root offering ordered defaults for distinct child types, route both types with unqualified children and with `mount(default)` in both modes. |
| Consistency P2-7 | A selected forwarding advertisement matches the selector at its declaration. An invalid terminal target rejects the candidate before any later selector is considered. | Re-run the clean-caller target withdrawal with a viable later backup and without one. In each case keep the original binding, placement, and child state until a valid update. A genuinely absent outer declaration still falls through. |
| Safety P2-6 | Include determinable conflicts within a host's final attachment set in the existing candidate precheck. | Put packed and gridded caller children in separate Tk frames and move the gridded route into the packed frame. Verify pre-apply rejection and later recovery in each mode. |

The same two reviewers will check closure. These corrections use the
existing scope of candidate validation, selector resolution, and backend
mount rules. They add no implementation or dependency prerequisite to
requirements acceptance.
