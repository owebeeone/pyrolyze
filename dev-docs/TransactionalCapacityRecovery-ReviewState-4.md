# TransactionalCapacityRecovery — STATE-AXIS REVIEW

**Review object:** Pyrolyze `074570abf46c83062af20e7da83fbf4370233083`, draft `dev-docs/TransactionalCapacityRecovery.md`.

**Baseline:** Previous core `b1a4fe037b57e888fd3a3d553f33336df03812f7`, original `21dad96e98201fa4ad819b0054d04605cb9f7640`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diffs and pinned worktrees.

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
| State P2-41 | Defer covering ancestor | Ticker and combined cases pass | Closed |
| Code P2-23 | Preserve route claims | Single extra route passes | Closed |
| State P2-42 | Restore aggregate ownership | Label variant reports five errors | Original closed |
| Code P2-24 | Same correction | Status variant reports five errors | Original closed |

## Changed-range analysis

The scheduler assigns unowned projection claims to the discovery fallback. Tests and records follow scope. P2-43 extends the same ownership defect when both owners exist. **No new architectural root cause identified.**

## 0. Evidence base

Clean pins matched at entry and exit. Read `TransactionalCapacityRecovery-RemPlan-3.md`, prior reports, revised draft and diff. Offscreen pytest passed 40 capacity and 32 native cases. In-memory probes passed 40 synchronous and 78 earlier Transactional cases.

## Problem, requirement provenance, and scope

The operator authorized capacity recovery, regressions, commit and review. “Decide what succeeds together” requires Transactional core to report independent failures once. Local corrections fit scope. Qt, Tk and Grip remain references. No infrastructure change is needed.

## 1. Findings

### [P2-43] An admitted waiter ancestor displaces the releasing owner’s claim

`src/pyrolyze/runtime/context_state_lcm/render_context.py:657–665,719` uses the releasing owner only when writer traversal fails.

In `tests/test_authored_rejection_groups.py:532–548`, wrap `competitor(control)` in a component with an independent `use_state(True)` ticker. Append its setter with `False` to the gate/menu updates.

All 32 aggregate variants report `third-slot` twice. Tracing showed the wrapper received both claims and recovered independently. The releasing owner lacked claims, so lines 554–560 revived the unrelated menu.

Preserve the release dependency alongside the admitted writer. An in-memory control retaining both claims restored five diagnostics in all 32 variants. Regress both effects and the wrapper ticker once through menu repair.

## 2. Invariant analysis

Reversed projection order, retirement and reversed ticker setters passed. Aggregate ownership remains incomplete.

## 3. Risks and next action

Return P2-43 for operator disposition at the remediation limit. Wider release findings remain separate.
