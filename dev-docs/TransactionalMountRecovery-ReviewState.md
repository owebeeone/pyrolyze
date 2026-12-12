# TransactionalMountRecovery — STATE-AXIS REVIEW

**Review object:** Pyrolyze `4c99ee820d6841ebb2fb8c1a44da2f13065776ee`, `dev-docs/TransactionalMountRecovery.md` and `AuthoredContainerMountCollections.md`, drafts dated 12 December 2026.

**Baseline:** Core `cf536d6a4daefc42e7c59fcc8fbcc4f9521df133`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Inspected committed diff and pinned worktrees. All four HEADs matched and porcelain status was empty at entry and exit.

**Date:** 12 December 2026, Australia/Sydney.

**Axis:** State, placement ownership, rollback, effects and retry. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: NO-GO** — two P2 findings block the Transactional correction. **GO** for the isolated priority experiment. **NO-GO** for broader release.

---

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| P2-25 | Direct unchanged | Strict exchange still adds a central conflict and retains both original effects. | Open |
| P2-26 | Preserve shared writers | Strict exchange reaches latest central and parent status, effects `[0,1]`, `[0,2]`, two diagnostics. | Original closed |
| P2-27 | Direct unchanged | Without advancement both strict diagnostics repeat. | Open |
| P2-28 | Provider attribution unchanged | Both modes install competitor and effect `[0,1]` in both positions. Independent menu succeeds. | Open |

## Changed-range analysis

Core retains candidate hosts, compares overlapping roles and sorts separated recovery groups by depth. Tests, drafts, index and experimental host accompany this change. Both findings continue established placement and retry ownership problems. No new architectural root cause identified.

## 0. Evidence base

Read workspace/member rules, review-loop, requirements lines 92–114, design lines 165–195, recovery amendment lines 30–197, checkpoint, third plan and State report, drafts and diff. Inspected `authored_mounts.py:296–525`, `render_context.py:370–710`, `render_completion.py:1170–1246`. Offscreen pytest passed 71 tests across `test_authored_rejection_groups.py` and `test_authored_mount_revisions.py`. All four priority recovery commands passed. Additional transformed Qt probes used both setter orders, extra drains and in-memory execution tracing.

## Problem, requirement provenance, and scope

The operator requires independent valid updates, loud missing routes and latest valid layouts. The original nested exchange lost its correction. Core owns separation and retry under recovery amendment lines 67–95 and 137–163. Existing Qt calls reproduce both failures. Local Transactional changes, tests and experimental documentation fit scope. Direct, compiler, adapters, Grip and infrastructure remain references. No external prerequisite emerged.

## 1. Findings

### [P2-29] Parent replay consumes a blocked child again

In `test_authored_rejection_groups.py:207–260`, use `independent` and replace line 228 with `Qt.CQMenuBar(nativeMenuBar=False)`. Invalidate the third route, request both changes and drain twice. `render_context.py:698–709` removes the child’s menu role, but the blocked child stays dirty. Parent replay includes it again and fails `render_completion.py:1239–1240`. The original label remains, `extra` disappears and both effects stay `[0]`. Moving the child to sibling ownership succeeds. Replay against the blocked child’s accepted output. Require no central or menu, actions `extra, action`, effects `[0,1]` and `[0]`, and one missing-route error.

### [P2-30] Retry uses claims from before separation

Use `child-only`, add an incumbent status before `parent(control)`, enable `update(2)` at phase one and emit nothing at phase two. Repeat the same requests. Tracing shows `render_context.py:698–710` removes status from `changes` alone. Lines 513–516 and 537–544 consequently reconnect the corrected child to the unchanged failed menu through its parent. `third-slot` reports twice alongside one status rejection. Sibling ownership reports each once. Carry separated ownership into retry while retaining genuine shared writers. Require exactly two diagnostics, original widgets and effects `[0]`, `[0,2]` after another drain.

## 2. Invariant analysis

Strict uncorrected shared writes published neither effect. Priority preserved fallback, tie order and disposal. Transactional priority delivered `[0,1,2]` for the accepted hidden contributor, consistent with the experiment’s lifecycle.

## 3. Risks and next action

Return both reproductions for disposition before accepting recovery. Keep prior Direct, provider and Code blockers visible separately. No production priority or fresh performance acceptance follows from these checks.
