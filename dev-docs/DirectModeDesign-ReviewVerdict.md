# Direct Mode Design Review Verdict

**Date** 2026-12-09  
**Status** Draft. **NO-GO** for acceptance as an implementation design.  
**Reviewed commit** `2aade2d029d733111d91996fc6555c45392c857c`  
**Scope** The [Direct Mode proposal](DirectModeDesign.md) and its developer README entry. This review concerns the documentation and the design it describes. Runtime, native backends, dependencies, and the scratch benchmark were read-only references.

## Independent verdicts

Both reviewers inspected the same committed draft independently. The proposal and its README entry were the only changes in that commit. The reviewers verified the committed reference revisions and the hashes of all four scratch evidence files at the start and end of review.

| Axis | Verdict | Findings |
| --- | --- | --- |
| [Consistency](DirectModeDesign-ReviewConsistency.md) | NO-GO | 7 blocking findings and 2 bounded findings |
| [Safety](DirectModeDesign-ReviewSafety.md) | NO-GO | 9 blocking findings and 1 bounded finding |

The independent reviews converged on five issues. The Transactional timing column does not match the saved run. The compilerless decorator would change an established diagnostic. Raw argument equality can raise during a valid update. The generic native path omits host-owned preparation. The buffered proposal overstates rollback after native writes begin.

## Architectural stop

The review-loop skill stops a lane when the reviewers identify a third independent architectural root cause on the same object. These reports identify three.

1. **Author execution.** The Consistency review shows that storing a raw function body cannot reproduce ordinary component dispatch, native emission, or context injection. The draft needs an execution contract for the authoring forms it claims. Consistency P2-2.
2. **Native ownership.** The Safety review shows that the proposed generic helper route skips required toolkit and host work during creation, mounting, and replacement. The draft needs an adapter-owned boundary that can be verified per backend. Safety P2-5, with the related Tk trace in Consistency P2-6.
3. **Buffered rollback.** The Safety review shows why sequential, externally visible native writes cannot be undone by discarding the remaining buffer and restoring hook state. The Consistency review identifies the same issue and notes that narrowing the optional research claim could correct the draft. This remains a separate architectural limit on the guarantee the reviewed proposal makes. Safety P2-9 and Consistency P2-7.

The loop ended at the initial review with these roots open. A revised proposal needs an explicit choice of authoring scope, adapter ownership, and failure guarantees. The buffered research can be scoped independently from the Pure Direct design. The reviewer reports are filed verbatim, and the committed draft remains the record of the reviewed object.

## Open finding dispositions

Paired references below identify independent reports of the same underlying issue. The closure checks describe evidence required of a later revision. They do not authorize implementation.

| Issue | Report references | Disposition and closure check |
| --- | --- | --- |
| Benchmark provenance | Consistency P2-1, Safety P3-1 | Open. Reconcile all table entries with the saved cohort, state what its timers and assertions cover, and label unsupported revision attributions and production estimates. |
| Author execution contract | Consistency P2-2 | Architecture decision. Trace unchanged authored component calls, native emission, and injected helpers through the chosen Direct boundary. Document supported forms and diagnostics. |
| Compilerless admission | Consistency P2-3, Safety P2-8 | Open. Preserve the documented Transactional diagnostic and specify admission of Direct-capable components. Trace untransformed, missing-import-hook, and older-metadata cases. |
| Root entry and application context | Consistency P2-4 | Open. Specify mode selection, root ownership, and session installation before first render. Trace setup and close for a plain Qt root and a GRIP root. |
| Safe author-value comparison | Consistency P2-5, Safety P2-4 | Open. Trace same-object and distinct array-like arguments under identity-first comparison for both positional and named arguments. |
| Host and adapter mounting | Consistency P2-6, Safety P2-5 | Architecture decision. Trace Qt layout replacement, Tk root and child construction, and DearPyGui host and tag selection through adapter-owned entry points. Admit backends after the applicable evidence. |
| Buffered native rollback | Consistency P2-7, Safety P2-9 | Architecture decision. Trace failure before native writes, during a second write, and after publication. State which edits and effects can be observed at each boundary. |
| Root-local execution scope | Safety P2-1 | Open. Trace nested Direct and Transactional roots, including failure, within active keyed, mount, and context-override scopes. |
| Flush reentry and retirement | Safety P2-2 | Open. Trace a nested notification during a flush and close during the same sequence. Account for retained dirty requests and late callbacks. |
| Nested keyed identity | Safety P2-3 | Open. Trace repeated inner IDs under different outer IDs, outer reorder, and a duplicate ID within one loop. |
| Controlled widgets and event ownership | Safety P2-6 | Open. Account for reassertion after a rejected edit with an empty dirty queue, preservation of an accepted edit, and late delivery after replacement. |
| Resources acquired before failure | Safety P2-7 | Open. Account for native objects, registrations, subscriptions, and effects when creation, attachment, remount, or cleanup fails. Define when the root can continue and when it must retire. |
| Effect timing | Consistency P3-1 | Record the chosen effect boundary and test a callback that observes an existing widget during an update. |
| Test selection | Consistency P3-2 | Use shared behavior fixtures for stated parity and preserve engine-specific tests for deliberate differences. |

## Next decision

Choose the scope of a redesigned draft before another review. One tractable option is a Qt-first Direct prototype using a defined subset of the existing author surface and the current adapter-owned mount route. Full cross-backend parity and buffered native commit guarantees would each need their own design and evidence.
