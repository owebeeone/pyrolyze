# TransactionalCapacityRecovery — CODE-AXIS REVIEW

**Review object:** Pyrolyze `b1a4fe037b57e888fd3a3d553f33336df03812f7`, DRAFT `dev-docs/TransactionalCapacityRecovery.md`.

**Baseline:** Previous core `cee2034cf427e59d8695f3f4903972c1958b4193`, original `21dad96e98201fa4ad819b0054d04605cb9f7640`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diff and pinned worktrees.

**Date:** 12 December 2026, Sydney.

**Axis:** Code, ownership, call paths and compatibility. Independent, adversarial, read-only. Nothing here relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks.

---

## Prior-finding closure table

Replayed both setter orders with posted and synchronous drains.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Code P2-21 | Reconsider nested child | Central and effect delivered once | Closed |
| State P2-39 | Reconsider sibling | Same through menu repair | Closed |
| Code P2-22 | Transfer nested withdrawal | Both effects and four diagnostics | Closed |
| State P2-40 | Transfer sibling withdrawal | Same after extra drains | Closed |
| Code P2-23 | Preserve route claims | Each original route reports once | Original closed |
| State P2-41 | Defer covering ancestor | Ticker and combined case pass | Closed |

## Changed-range analysis

Scheduler changes defer covering refreshes and retain discovery roles. Tests and records follow scope. P2-24 extends P2-23 through aggregated projection failures. **No new architectural root cause identified.**

## 0. Evidence base

Clean pins matched at entry and exit. Read `TransactionalCapacityRecovery-RemPlan-2.md`, prior reports, revised draft and diff. Offscreen pytest passed 24 capacity and 32 native cases. In-memory probes passed 24 synchronous and 78 earlier Transactional cases.

## Problem, requirement provenance, and scope

The operator authorized both capacity fixes, regressions, commit and review. Transactional core owns independent delivery and one report per failure under `AuthoredContainerMountRecoveryDesign.md:67–163`. Runtime, tests and records fit scope. Qt, Tk and Grip remain references. A local control required no dependency changes.

## 1. Findings

### [P2-24] Aggregated waiter failures lose the releasing owner’s claims

`src/pyrolyze/runtime/context_state_lcm/render_context.py:641–661,696–715` ignores the discovery fallback for `_ProjectionFailures` when no admitted ancestor owns the waiter. The releasing owner receives no claims. Lines 554–560 consequently group the unrelated menu with the withdrawal.

In `tests/test_authored_rejection_groups.py:474–477`, add a sibling authored invocation after `with panel()`. Have it emit `Qt.CQStatusBar()` and route a label through missing `also-missing`.

All 16 `route` and `both` variants deliver correct effects but report unchanged `third-slot` twice. Tracing confirmed known central/action and status roles. Assigning otherwise unowned projection claims to the discovery fallback in memory eliminated every duplicate.

Preserve the releasing owner’s known dependencies. Regress all variants requiring two original capacity errors, each missing route once, correct effects and no repeats after repair.

## 2. Invariant analysis

Residual collisions remain suppressed. Covering refreshes preserve successor delivery. Multiple failing invocations still defeat independent retry isolation.

## 3. Risks and next action

Return P2-24 for bounded disposition at the remediation limit. Wider release findings remain separate.
