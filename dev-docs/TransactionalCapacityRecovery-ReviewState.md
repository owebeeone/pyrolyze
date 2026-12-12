# TransactionalCapacityRecovery — STATE-AXIS REVIEW

**Review object:** Pyrolyze `1fbc87132315bf7bf5a2491d753a4e4c24793828`, draft `dev-docs/TransactionalCapacityRecovery.md`.

**Baseline:** Core `21dad96e98201fa4ad819b0054d04605cb9f7640`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diff and pinned worktrees.

**Date:** 12 December 2026, Sydney.

**Axis:** State, revision delivery and rollback. Independent, adversarial, read-only replacement review. Nothing here relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks.

---

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| State P2-39 | Reconsider sibling | Both orders and drains deliver central and one effect, with two diagnostics | Closed |
| Code P2-21 | Reconsider nested child | Same results through menu repair | Closed |

## Changed-range analysis

The completion guard now includes recovery attempts. Tests and draft follow scope. P2-40 extends the existing rejected-group handoff defect to dynamically admitted waiters. **No new architectural root cause identified.**

## 0. Evidence base

Clean pins matched at entry and exit. Read instructions, requirements, recovery amendment, prior checkpoint and reports. Offscreen pytest passed eight capacity and 32 native cases. In-memory probes replayed 78 earlier Transactional rejection/revision cases and all eight new cases synchronously.

## Problem, requirement provenance, and scope

The operator authorized both missing-menu fixes, regressions, commit and review. Transactional core owns independent delivery and successor scheduling under `AuthoredContainerMountRecoveryDesign.md:67–163`. The localized change, tests and records fit scope. Existing Qt controls suffice. Qt, Tk and Grip remain references.

## 1. Findings

### [P2-40] Reconsidered waiters lose their rejected group on supersession

In `src/pyrolyze/runtime/context_state_lcm/`, `render_completion.py:1219–1227` runs eligible waiters directly. `render_context.py:498–535,553–560` tracks only queued and covered participants for rejected-group retry.

In `tests/test_authored_rejection_groups.py:434–532`, use competing waiters. Arm `competitor` after both initial rejections. During recovery, have it call `update(2)` once while still proposing central at phase 1. Phase 2 emits nothing.

Both setter orders, ownership forms and drain modes deliver competitor effects `[False, 2]` alone. The panel remains, plain stays `[False]` through menu repair, and four errors report. A fresh equivalent panel removal delivers plain immediately.

Carry dynamically admitted revisions and their placement dependencies through rollback and successor handoff. Regress the above requiring automatic panel removal, plain `[False, True]`, competitor `[False, 2]`, four diagnostics and no repeat.

## 2. Invariant analysis

Unchanged collisions preserved widgets and suppressed effects. Retired setters stayed inert after remount. A newer waiter revision escaped its still-needed group.

## 3. Risks and next action

Correct P2-40 and repeat focused review. Wider release blockers remain separate.
