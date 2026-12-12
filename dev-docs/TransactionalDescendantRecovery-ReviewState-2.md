# TransactionalDescendantRecovery — STATE-AXIS REVIEW 2

**Review object:** Pyrolyze `ee8cf88d0e87e482a66744747b87e2cc7b53e5d7`, draft `dev-docs/TransactionalDescendantRecovery.md`.

**Baseline:** Previous core `5d5aa980c0e066ad607e61d9f71a96e1ca23bee5`, original `a5eb97d057dcf0f7111bb09dae55ebee9cf59e7e`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diffs and pinned worktrees.

**Date:** 12 December 2026, Sydney.

**Axis:** State, rollback and retry delivery. Independent, adversarial, read-only. Nothing relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks.

---

## Prior-finding closure table

Replayed both drains.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Code P2-29 | Independent placement | Removal and replacement | Closed |
| State P2-46 | Independent handoff | Both effects once | Closed |
| Code P2-30 | Preserve parent occupancy | Conditional and argument cases | Original closed |
| State P2-47 | Preserve waiter occupancy | Both owners, five errors | Original closed |

## Changed-range analysis

Occupancy now waits for discovery of changed roles. P2-48 extends the same local attribution error. **No new architectural root cause identified.**

## 0. Evidence base

Clean pins matched at entry and exit. Read remediation plan, draft, reports and diff. Offscreen pytest passed 217 focused and 32 native cases. In-memory runs passed 217 focused, 60 earlier Transactional and 177 reversed-boolean cases per drain.

## Problem, requirement provenance, and scope

The operator authorized descendant recovery, regressions, commit and review. Transactional core owns joint validation and accurate diagnostics under `dev-docs/AuthoredContainerMountRecoveryDesign.md:67–106`. Scope holds. Siblings remain references. No dependency change is needed.

## 1. Findings

### [P2-48] Independent replacement masks parent-controlled withdrawal

In `tests/test_authored_rejection_groups.py:550–555`, under `if visible`, emit a distinct `Qt.CQStatusBar(objectName="ticked")` when ticked, otherwise the original bar. Run the argument variants.

`src/pyrolyze/runtime/context_state_lcm/render_context.py:780–794` treats changing status as surrendering parent occupancy. Recovery prematurely validates two replacements against accepted visibility.

All 16 variants per drain report a sixth `status_bar` conflict despite successful replacement and effects through repair. Original baseline reports five.

Keep the parent linked when its withdrawal resolves the competing replacements. Regress five diagnostics, one helper update and stable replacement.

## 2. Invariant analysis

An in-memory probe retaining the occupancy dependency on provisional capacity failure passed all 16 variants and 217 controls per drain.

## 3. Risks and next action

Correct P2-48 locally. Separately, adding `toolTip=str(ticked)` to the waiter’s bar produces an extra diagnostic in four variants per drain on both original and corrected trees. Rebinding the accepted host removed it in memory. Investigate separately. This predates the correction.
