# TransactionalCapacityRecovery — CODE-AXIS REVIEW

**Review object:** Pyrolyze `cee2034cf427e59d8695f3f4903972c1958b4193`, DRAFT `dev-docs/TransactionalCapacityRecovery.md`.

**Baseline:** Core `21dad96e98201fa4ad819b0054d04605cb9f7640`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diffs and pinned worktrees.

**Date:** 12 December 2026, Sydney.

**Axis:** Code, ownership, call paths and compatibility. Independent, adversarial, read-only replacement review. Nothing here relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks.

---

## Prior-finding closure table

Replacement reviewer replayed both setter orders with posted and synchronous drains.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Code P2-21 | Reconsider nested waiter | Central delivered once, two diagnostics | Closed |
| State P2-39 | Reconsider sibling | Same through menu repair | Closed |
| Code P2-22 | Transfer nested withdrawal | Both effects once, four diagnostics | Closed |
| State P2-40 | Transfer sibling withdrawal | Same through extra drains | Closed |

## Changed-range analysis

Since `1fbc871`, recovery records waiter revisions and transfers claims into rejected groups. Tests and records follow scope. P2-23 concerns incomplete claim transfer on another exception path. **No new architectural root cause identified.**

## 0. Evidence base

Clean pins matched at entry and exit. Read instructions, developer index, requirements scenario 6, recovery amendment lines 67–163, prior checkpoint, reports and remediation plan. Offscreen pytest passed 12 capacity and 32 native cases. In-memory probes passed 12 synchronous and 78 earlier Transactional cases.

## Problem, requirement provenance, and scope

The operator authorized both capacity fixes, regressions, commit and review. Transactional core owns independent delivery and one report per failure. Runtime, tests and records fit authorization. Qt, Tk and Grip remain references. A local control required no dependency changes.

## 1. Findings

### [P2-23] Discovery loses waiter claims when routing fails

`src/pyrolyze/runtime/context_state_lcm/render_context.py:678–691` assigns empty discovery `allowed_roles` to waiters on `AuthoredMountError`. Lines 536–542 therefore group them with the unrelated menu.

In `tests/test_authored_rejection_groups.py:465–468`, after `update(2)` emit `with panel()` containing `with mount(mount_key("other-slot"))` and `Qt.CQLabel("nested")`. Move the original competitor label into the withdrawal condition’s `else`.

All eight ownership, order and drain combinations deliver both effects but report unchanged `third-slot` twice. Tracing showed known central/action claims and empty waiter claims. Using the routing error’s native roles in memory eliminated every duplicate.

Preserve known placement dependencies through discovery failure. Regress all eight variants requiring two original capacity errors, one `other-slot`, one `third-slot` and unchanged effects after repair.

## 2. Invariant analysis

Discovery and final validation reconsider waiters. Residual collisions suppress effects. Transitive moves and two successive withdrawals passed.

## 3. Risks and next action

Correct P2-23 and repeat focused review.

Separately, moving `unrelated` inside `owner` before the panel retains the panel even without waiters. Investigate enclosing rejection attribution independently. This does not block the capacity handoff correction.
