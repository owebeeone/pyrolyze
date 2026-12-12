# TransactionalCapacityRecovery — CODE-AXIS REVIEW

**Review object:** Pyrolyze `074570abf46c83062af20e7da83fbf4370233083`, DRAFT `dev-docs/TransactionalCapacityRecovery.md`.

**Baseline:** Previous core `b1a4fe037b57e888fd3a3d553f33336df03812f7`, original `21dad96e98201fa4ad819b0054d04605cb9f7640`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diff and pinned worktrees.

**Date:** 12 December 2026, Sydney.

**Axis:** Code, ownership, call paths and compatibility. Independent, adversarial, read-only. Nothing here relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks.

---

## Prior-finding closure table

Replayed both ownership arrangements and setter orders with posted and synchronous drains.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Code P2-21 | Reconsider nested child | Central and effect delivered once | Closed |
| State P2-39 | Reconsider sibling | Same through repair | Closed |
| Code P2-22 | Transfer nested withdrawal | Both effects and four errors | Closed |
| State P2-40 | Transfer sibling withdrawal | Same after extra drains | Closed |
| Code P2-23 | Preserve route claims | Single additional failure passes | Closed |
| State P2-41 | Defer covering refresh | Ticker and combined cases pass | Closed |
| Code P2-24 | Attribute aggregate failures | Status variant reports five errors | Original closed |
| State P2-42 | Preserve overlapping claims | Label variant reports five errors | Original closed |

## Changed-range analysis

The fallback now applies when writer traversal finds no admitted ancestor. Tests and records follow scope. P2-25 extends the same attribution defect when traversal finds a different owner. **No new architectural root cause identified.**

## 0. Evidence base

Clean pins matched at entry and exit. Read `TransactionalCapacityRecovery-RemPlan-3.md`, previous reports, revised draft and diff. Offscreen pytest passed 40 capacity and 32 native cases. In-memory probes passed 40 synchronous controls, 78 earlier Transactional cases and all 16 original P2-24 variants.

## Problem, requirement provenance, and scope

The operator authorized capacity recovery, regressions, commit and review. Transactional core owns independent retry and one report per failure under `AuthoredContainerMountRecoveryDesign.md:67–163`. Runtime, tests and records fit authorization. Qt, Tk and Grip remain references. Local controls required no dependency changes.

## 1. Findings

### [P2-25] An admitted wrapper displaces the releasing owner’s claim

`src/pyrolyze/runtime/context_state_lcm/render_context.py:645–665,719` attributes aggregate failures exclusively to the nearest admitted ancestor when present. The releasing owner has no claims, so lines 554–560 group the unrelated menu with the withdrawal.

In `tests/test_authored_rejection_groups.py:533,548`, wrap `competitor(control)` in a component with independent `use_state(False)` and an effect recording its value. Queue its setter with `True` between the gate and menu setters.

All 32 aggregate variants deliver correct effects but report unchanged `third-slot` twice. Tracing showed wrapper claims and no releasing-owner claim. Retaining the discovery owner’s dependency alongside the admitted writer’s claims in memory restored five diagnostics in every variant.

Preserve both dependencies. Regress these variants requiring one report per route, two original capacity errors, one wrapper update and unchanged effects through repair.

## 2. Invariant analysis

Unwrapped aggregates, residual collisions and covering refreshes pass. A queued wrapper still defeats independent retry isolation.

## 3. Risks and next action

Return P2-25 to the operator at the remediation limit. Wider release findings remain separate.
