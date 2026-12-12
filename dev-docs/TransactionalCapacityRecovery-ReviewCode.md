# TransactionalCapacityRecovery — CODE-AXIS REVIEW

**Review object:** Pyrolyze `1fbc87132315bf7bf5a2491d753a4e4c24793828`, DRAFT `dev-docs/TransactionalCapacityRecovery.md`.

**Baseline:** Core `21dad96e98201fa4ad819b0054d04605cb9f7640`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diff and pinned worktrees.

**Date:** 12 December 2026, Australia/Sydney.

**Axis:** Code, ownership, call paths and compatibility. Independent, adversarial, read-only replacement review. Nothing here relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks.

---

## Prior-finding closure table

Replacement reviewer replayed both original examples in both setter orders, posted and synchronous.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Code P2-21 | Reconsider nested waiter | Central delivered, effect once, distinct diagnostics | Closed |
| State P2-39 | Reconsider sibling waiter | Same result through menu repair and extra drains | Closed |

## Changed-range analysis

One completion guard now admits waiters during recovery. Tests and draft follow scope. P2-22 extends existing retry accounting to those participants. **No new architectural root cause identified.**

## 0. Evidence base

Clean pins verified at entry and exit. Read instructions, developer index, requirements scenario 6, recovery amendment lines 67–171, prior checkpoint and reports. Offscreen pytest passed eight capacity and 32 native exchange/reconsideration cases. In-memory probes passed eight synchronous controls and 16 earlier handler/retry cases.

## Problem, requirement provenance, and scope

The operator authorized correcting stranded independent moves, regressions, commit and review. Transactional core owns placement and successor delivery. Runtime, tests and records fit scope. Qt, Tk and Grip remain references. A local control required no dependency changes.

## 1. Findings

### [P2-22] Recovery admits waiters without transferring their successor dependencies

`src/pyrolyze/runtime/context_state_lcm/render_completion.py:1223–1227` runs waiters outside `render_context.py:642–656`’s attempted list. Lines 498–535,553–560 check successors only among originally admitted participants.

In `tests/test_authored_rejection_groups.py:461–466,512`, use the competing case. Emit competitor only when `moved == 1`. Immediately before the gate/menu updates arm a flag. Inside that emission, consume the flag once and call `update(2)` to withdraw.

Both ownership forms and orders retain panel and left `[False]` while right reaches `[False,2]`, posted and synchronous. Renewing the gate’s release alongside withdrawal delivers `plain`.

“Finish every admitted revision” requires retaining the failed group through deferred input release. Include reconsidered waiters and attempted revisions in that handoff. Regress both orders requiring `plain`, left `[False,True]`, right `[False,2]` and unchanged four diagnostics after extra drains.

## 2. Invariant analysis

Discovery and final groups share reconsideration. Residual collisions reject before effects. A valid successor still loses the release.

## 3. Risks and next action

Correct P2-22 and repeat focused review. Historical release findings and advertisement deferral remain separate.
