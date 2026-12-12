# TransactionalWrapperRecovery — STATE-AXIS REVIEW

**Review object:** Pyrolyze `8b72c49f7efa52350e26c7a320f485a70e47de07`, draft `dev-docs/TransactionalWrapperRecovery.md`.

**Baseline:** Previous core `fb3697a7ed6b2ab5c8bac45ca772335809c27324`, original `a8cd26271dbe6defa6ac4d4382919390bb24f941`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diff and pinned worktrees.

**Date:** 12 December 2026, Sydney.

**Axis:** State, rollback and retry delivery. Independent, adversarial, read-only. Nothing here relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks.

---

## Prior-finding closure table

Replayed both orders and ownership forms with posted and synchronous drains.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Code P2-25 | Preserve release dependency | Middle setter, five errors | Closed |
| State P2-43 | Same | Appended setter, both boolean directions | Closed |
| Code P2-26 | Group accumulated claims | No premature status error | Closed |
| State P2-44 | Union discovered roles | Replacement and all effects survive repair | Closed |

## Changed-range analysis

Discovery unions claims and uses them to exclude blocked groups. P2-45 concerns over-attribution in that same grouping decision. **No new architectural root cause identified.**

## 0. Evidence base

Clean pins matched at entry and exit. Read revised draft, remediation plan, reports and diff. Offscreen pytest passed 104 capacity and 32 native cases. In-memory probes passed 104 synchronous controls and 78 earlier Transactional cases.

## Problem, requirement provenance, and scope

The operator authorized wrapper recovery, regressions, commit and review. Transactional core must preserve independent successes under `dev-docs/AuthoredContainerMountRecoveryDesign.md:67–106`. Runtime, tests and records fit scope. Qt, Tk and Grip remain references. No dependency changes are needed.

## 1. Findings

### [P2-45] A rejected child suppresses an independent wrapper action

In `tests/test_authored_rejection_groups.py:474–525`, remove the panel action, use `control.get("withdraw", False)` without `update(2)` and replace the wrapper’s status bar with `Qt.CQAction("independent")`. Run `route-label` and `route-status` with replacement enabled.

All 16 variants per drain retain the original widgets and report five errors, but wrapper stays `[False]` and the action remains absent through menu repair. Restoring prior grouping in memory delivers both in every variant.

Tracing `src/pyrolyze/runtime/context_state_lcm/render_context.py:730–738` showed the child’s blocked central claim excluding the wrapper’s disjoint action. No successor exists to revive it.

Distinguish retry links from actual placement conflicts. Regress the above requiring one action, wrapper `[False, True]`, unchanged child effects and five errors. Preserve replacement-bar coverage.

## 2. Invariant analysis

Reversed projections, nested wrappers and additional wrapper successors passed.

## 3. Risks and next action

Correct P2-45 locally and repeat focused review.

Separately, single-route replacement loses the wrapper on both baseline and revised grouping. Investigate single-error attribution independently. This predates the correction and does not block it.
