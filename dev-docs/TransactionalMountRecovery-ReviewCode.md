# TransactionalMountRecovery — CODE-AXIS REVIEW

**Review object:** Pyrolyze `4c99ee820d6841ebb2fb8c1a44da2f13065776ee`, drafts `dev-docs/TransactionalMountRecovery.md` and `dev-docs/AuthoredContainerMountCollections.md`.

**Baseline:** Core `cf536d6a4daefc42e7c59fcc8fbcc4f9521df133`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read pinned worktrees and `git diff`.

**Date:** 12 December 2026, Australia/Sydney.

**Axis:** Code, ownership, call paths and compatibility. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: NO-GO** — two P2 findings block the requested correction. Priority feasibility experiment **GO**. Broader release **NO-GO**.

---

## Prior-finding closure table

Replayed all seven cases in both modes and setter orders or declaration orders.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Code P2-9 | Unchanged | Direct publishes left through clean helper with invalid or absent successor. | Open |
| Code P2-10 | Unchanged | Both modes deliver competing row-one effect `[0,1]` in either adjacent position. | Open |
| Code P2-11 | Unchanged | Direct reports only the first missing slot. Transactional reports both. | Open |
| State P2-25 | Unchanged | Direct retries central alone and retains originals. | Open |
| State P2-26 | Corrected | Latest central, parent status, effects `[0,1]`, `[0,2]`, two diagnostics. | Original closed |
| State P2-27 | Unchanged | Direct repeats both diagnostics without successor. | Open |
| State P2-28 | Unchanged | Both modes publish the competing status through context override. | Open |

## Changed-range analysis

Core retains proposed hosts, compares overlapping roles and sorts recovery groups. Tests, drafts and a private probe accompany the change. Both findings continue established placement attribution and recovery ordering problems. No new architectural root cause identified.

## 0. Evidence base

All four pins matched with clean porcelain at entry and exit. Read requirements scenarios 6 and 10, design candidate membership, recovery amendment, implementation checkpoint, third plan and prior reports. Inspected `runtime/context_state_lcm/render_context.py:406–710`, `render_completion.py:1195–1248`, `runtime/authored_mounts.py:296–570` and the complete diff. Offscreen pytest passed 71 tests across `test_authored_rejection_groups.py` and `test_authored_mount_revisions.py`. All four `status_priority.py --recovery` runs passed. Additional transformed Qt probes drained 30 event passes.

## Problem, requirement provenance, and scope

The operator requires valid updates despite unrelated failures and loud missing-route diagnostics. Recovery amendment “Decide what succeeds together” assigns independent delivery to core. Existing Qt calls reproduce both defects. Local Transactional corrections and tests fit authorization. Direct, compiler, adapters, Grip and infrastructure remain references. No external prerequisite emerged.

## 1. Findings

### [P2-12] Pairwise comparison falsely attributes sibling additions to their parent

`render_context.py:685–702`. In the new `child-only` fixture, replace the child status with `CQAction("child action")`. Immediately after `child(control)` call a second independently stateful child adding `CQAction("additional")`. Invalidate the menu, then activate parent and both children. Each standalone projection differs from the combined action list. The blocked parent consequently retains the action role. Only `"action"` remains and both child effects stay `[0]`. Restoring the previous subtraction in memory delivered all three actions. Compare the combined covered contributions against the ancestor’s actual writes. Regress both orders with both child effects `[0,1]`, parent `[0]` and one menu diagnostic.

### [P2-13] Maximum depth permits ancestor replay before a separate child

`render_context.py:702–709`, `render_completion.py:1237–1241`. Add the same second child to `corrected`. Invalidate the menu, request parent `1`, first child `2`, second child `1`. Both groups score depth one. Parent replay consumes the pending action outside its allowed roles. Only the action commits. Central stays `"original"` and both exchange effects stay `[0]`. Requesting phase `1` with correction instead loses the status diagnostic. Order separate child groups before consuming ancestors. Using minimum depth in memory restored both cases across four setter permutations. Regress latest central, parent status, action, accepted effects and exact diagnostics after another drain.

## 2. Invariant analysis

The probe preserved ordinary capacity, zero defaults, first-on-tie selection, fallback, hidden state and disposal. Both modes rejected a losing `priority=False` and `priority=-1, other=1`. No production priority API changed.

## 3. Risks and next action

Return both Transactional cases for focused correction and independent replay. Retain the six historical blockers for separate release disposition.
