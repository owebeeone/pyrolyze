# TransactionalCapacityRecovery — STATE-AXIS REVIEW

**Review object:** Pyrolyze `cee2034cf427e59d8695f3f4903972c1958b4193`, draft `dev-docs/TransactionalCapacityRecovery.md`.

**Baseline:** Core `21dad96e98201fa4ad819b0054d04605cb9f7640`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diffs and pinned worktrees.

**Date:** 12 December 2026, Sydney.

**Axis:** State, rollback and revision delivery. Independent, adversarial, read-only replacement review. Nothing here relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks.

---

## Prior-finding closure table

Replayed both setter orders with posted and synchronous drains.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| State P2-39 | Reconsider sibling | Central delivered once, two errors | Closed |
| Code P2-21 | Reconsider nested child | Same through menu repair | Closed |
| State P2-40 | Preserve withdrawal dependencies | Both effects correct, four errors | Original closed |
| Code P2-22 | Same correction | Nested withdrawal passes | Original closed |

## Changed-range analysis

Since `1fbc871`, completion records reconsidered revisions and the scheduler retains failed claims. Tests and records follow scope. P2-41 extends the same successor handoff defect. **No new architectural root cause identified.**

## 0. Evidence base

Clean pins matched at entry and exit. Read instructions, requirements scenario 6, recovery amendment lines 67–163, prior checkpoint, reports and remediation plan. Offscreen pytest passed 12 capacity and 32 native cases. In-memory probes passed 78 earlier Transactional cases and 12 synchronous controls.

## Problem, requirement provenance, and scope

The operator authorized both missing-menu fixes, regressions, commit and review. Transactional core owns joint retry under “Finish every admitted revision.” Local scheduling, tests and records fit scope. Qt, Tk and Grip remain references. No dependency change is needed.

## 1. Findings

### [P2-41] A covering ancestor consumes the successor before group handoff

In `tests/test_authored_rejection_groups.py:461–467,494`, add an independent `use_state(True)` ticker to `app`. Expose its setter and call it with `False` alongside `update(2)` during withdrawal.

`src/pyrolyze/runtime/context_state_lcm/render_context.py:352–366,440–449,560–567` drains the ancestor first. Tracing showed competitor revision 3 covered and committed before the outstanding filter examined attempted revision 2. The group loses its only successor.

Both ownership forms, setter orders and drains retain panel and left `[False]` through menu repair. Right reaches `[False,2]`. Renewing panel removal restores plain.

Transfer dependencies before a covering refresh consumes the successor. Regress this sequence requiring automatic plain delivery, left `[False,True]`, right `[False,2]`, one ticker update and four diagnostics.

## 2. Invariant analysis

Repeated collisions stayed suppressed. Retired setters remained inert. A covering refresh bypassed joint delivery.

## 3. Risks and next action

Correct P2-41 and repeat focused review. Wider release findings remain separate.
