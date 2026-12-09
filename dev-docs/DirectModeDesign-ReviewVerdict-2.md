# Direct Mode Design Focused Re-review

**Date** 2026-12-09  
**Status** Draft. **NO-GO** on closure of the prior findings.  
**Reviewed commit** `b2edc925612d9c12c55ce03ad8d72ac94e71e689`  
**Previous review** [Round 1 verdict](DirectModeDesign-ReviewVerdict.md)

The operator requested a focused iteration with the original two reviewers. Each independently retraced their previous findings against the author's committed Revision 2. This verdict covers closure of those findings. The reviewers read the committed sources and verified the saved benchmark artifacts. Their reports record static traces and arithmetic checks. The draft remains unimplemented.

| Axis | Verdict | Prior blockers closed | Prior blockers open |
| --- | --- | ---: | ---: |
| [Consistency](DirectModeDesign-ReviewConsistency-2.md) | NO-GO | 4 | 3 |
| [Safety](DirectModeDesign-ReviewSafety-2.md) | NO-GO | 5 | 4 |

## Confirmed closures

Both axes closed the compilerless-decoration issue, the raw argument equality issue, and the overstatement of buffered rollback. The revised draft preserves the import-time diagnostic, adopts guarded comparison, and limits staged discard to the period before native writes. The revision also closes the nested keyed identity and controlled widget registration findings. The Consistency reviewer closed constructor-time parent preparation for the stated backend gates, effect timing, and test selection. The Safety reviewer still found a distinct child-only remount sequence within the native placement issue.

## Open findings

| Prior finding | What remains | Closure requested from the author |
| --- | --- | --- |
| Consistency P2-1, Safety P3-1 | The table matches the captured results, but the capture cannot verify the precise worktree edits, separate historical measurement, or claimed cause of the timing difference. | Cite the evidence for those details or qualify the attribution while keeping the measured cohort. |
| Consistency P2-2 | Direct injection specifies a fixed keyword. The documented custom hook declares its own context parameter name. | Trace the existing custom hook, GRIP helper, and advert helper using their actual annotated keywords and preserving explicit caller values. |
| Consistency P2-4 | The Qt root walkthrough still uses a flush and close path built around Transactional reconciliation, while Direct also patches and disposes the native tree. | Name the Direct flush route, host node representation, and sole owner of native teardown. Trace an update, idle close, and closing one root while a peer continues. |
| Safety P2-1 | An application-owned callback dispatched while rendering can see the ambient frame and call a component into it. | Trace a foreign callback through the compiler and runtime admission boundary. Show why it cannot emit into that frame. |
| Safety P2-2 | A queued callback from a replaced subscription can still dirty a surviving fiber. | Fence delivery against the current subscription resource. Demonstrate late delivery from the old resource alongside normal delivery from its replacement. |
| Safety P2-5 | A child-only remount can replace the native object while its clean parent retains the old attachment. | Trace the changed native identity through parent placement and defer disposal of the old object until the adapter has applied the replacement. |
| Safety P2-7 | A setter or connector can fail after the native object is acquired and before the completed node is logged. | Assign cleanup ownership at acquisition and show it releases the partial native object and every completed registration exactly once. |

The reviewers identified the remaining issues as narrowed continuations of the prior findings. The author owns the next revision. The original reports and this re-verdict remain attached to their respective committed drafts.
