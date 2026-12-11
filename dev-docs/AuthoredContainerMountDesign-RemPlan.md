# Authored container mount design remediation

Both reviewers reported NO-GO at Pyrolyze
`0e9570a446271eb5271f7daf7c69769a06724e34`. They independently found that
recording only the winning destination misses changes to other candidates
and that the planner boundary must preserve legacy callers.

[Consistency report](AuthoredContainerMountDesign-ReviewConsistency.md) and
[Safety report](AuthoredContainerMountDesign-ReviewSafety.md).

| Finding | Disposition | Closure check |
| --- | --- | --- |
| Consistency P2-1 and Safety P2-1 | Record lookup scopes and the relevant root set, then replay retained selector requests against the candidate. | With a clean caller, trace backup to primary and back again. A still-declared forward with a broken target rejects. Separately, make a retained caller's inferred default ambiguous by changing a former leaf into a second eligible host. Verify rejection and recovery. |
| Safety P2-2 | Use existing application-root admission as preparation input when the candidate changes effective application roots. | In both modes, trace a one-to-two-root update through a single-root host. It rejects before publication or native writes, retains the old root, and accepts a later valid update. |
| Consistency P2-2 and Safety P2-3 | Preserve the existing Transactional projection for compatible legacy calls in a bare or older host context. Use available native facts for new candidates and reject before publication when required facts are unavailable. | Trace native-local named, explicit-default, and plain attachments through the old store and reconciler. Then try a candidate that needs unavailable planning facts and verify rejection and subsequent recovery. |
| Consistency P3-1 | State the exposure default, illustrate forwarding with the typed selector, and identify the implementation-time guide updates. | Walk an original advertisement and one explicit forward using the proposed authoring surface. |
| Consistency P3-2 | Use the current Direct function name in the baseline table. | Verify the name against the pinned source. |

This is one design-only patch against the accepted requirements. The
candidate discovery and host admission boundaries change substantively, so
fresh same-axis reviewers will verify the original counterexamples. The
details of the planner and how hosts supply it remain feasibility work.
