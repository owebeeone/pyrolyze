# TransactionalCapacityRecovery — STATE-AXIS REVIEW

**Review object:** Pyrolyze `b1a4fe037b57e888fd3a3d553f33336df03812f7`, draft `dev-docs/TransactionalCapacityRecovery.md`.

**Baseline:** Previous core `cee2034cf427e59d8695f3f4903972c1958b4193`, original `21dad96e98201fa4ad819b0054d04605cb9f7640`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diffs and pinned worktrees.

**Date:** 12 December 2026, Sydney.

**Axis:** State, rollback and revision delivery. Independent, adversarial, read-only. Nothing here relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks.

---

## Prior-finding closure table

Replayed both ownership forms and setter orders with posted and synchronous drains.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| State P2-39 | Reconsider sibling | Central delivered once | Closed |
| Code P2-21 | Reconsider nested child | Same through menu repair | Closed |
| State P2-40 | Preserve withdrawal dependencies | Both effects, four errors | Closed |
| Code P2-22 | Same correction | Nested withdrawal passes | Closed |
| State P2-41 | Defer covering ancestor | Ticker and both child effects once | Closed |
| Code P2-23 | Preserve route claims | Single additional route and combined ticker pass | Original closed |

## Changed-range analysis

The scheduler defers covering ancestors and preserves known discovery roles. Tests and records follow scope. P2-42 extends P2-23 through aggregate projection failures. **No new architectural root cause identified.**

## 0. Evidence base

Clean pins matched at entry and exit. Read `TransactionalCapacityRecovery-RemPlan-2.md`, prior reports and changed range. Offscreen pytest passed 24 capacity and 32 native cases. In-memory probes passed all 24 synchronously and 78 earlier Transactional cases.

## Problem, requirement provenance, and scope

The operator authorized capacity recovery, regressions, commit and review. “Decide what succeeds together” requires core to report each failure once. Local scheduling, tests and records fit scope. Qt, Tk and Grip remain references.

## 1. Findings

### [P2-42] Aggregate routing failures lose the releasing owner’s claim

`src/pyrolyze/runtime/context_state_lcm/render_context.py:641–661,699–715` loses the fallback owner when `_ProjectionFailures` writers have no admitted ancestor. Lines 554–560 then group the unrelated menu with the withdrawal.

In `tests/test_authored_rejection_groups.py:469–481`, after the `other-slot` panel add another authored panel emitting a single label, with a missing `extra-slot` containing a label.

All 16 route and combined variants report `third-slot` twice. Tracing confirmed known central/action claims but no releasing-owner claim. Using the attempted owner when writer traversal fails restored five diagnostics in all variants.

Preserve ownership through aggregate discovery. Regress two capacity errors, one per missing route, both effects once and no repeat through repair.

## 2. Invariant analysis

Retirement, reversed ticker order, pending peers, repeated collisions and successive updates passed.

## 3. Risks and next action

Return P2-42 for bounded correction and focused review. Wider findings remain separate.
