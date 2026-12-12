# TransactionalWrapperRecovery — STATE-AXIS REVIEW 4

**Review object:** Pyrolyze `8d674f28b2353a758970a0ff279dfd471c11122b`, draft `dev-docs/TransactionalWrapperRecovery.md`.

**Baseline:** Previous core `665c5539f1dc26601c615bfa1ed070f0b3eff543`, original `a8cd26271dbe6defa6ac4d4382919390bb24f941`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diffs and pinned worktrees.

**Date:** 12 December 2026, Sydney.

**Axis:** State, rollback and retry delivery. Independent, adversarial, read-only. Nothing here relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks.

---

## Prior-finding closure table

Replayed both ownership arrangements and setter orders with posted and synchronous drains.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Code P2-25 | Retain both owners | Middle setter, five errors | Closed |
| State P2-43 | Same | Appended setter, both directions | Closed |
| Code P2-26 | Protect occupied slot | No premature capacity error | Closed |
| State P2-44 | Union claims | Replacement survives repair | Closed |
| Code P2-27 | Admit free slot | Independent bar installed | Closed |
| State P2-45 | Admit action | Both projections and retained action pass | Closed |
| Code P2-28 | Include releasing owner | All 16 owner variants pass | Original closed |

## Changed-range analysis

Occupancy discovery now scans the releasing owner’s committed output. P2-46 extends that same local attribution error to independently queued descendants. **No new architectural root cause identified.**

## 0. Evidence base

Clean pins matched at entry and exit. Read the third remediation plan, previous reports and diff. Offscreen pytest passed 145 focused and 32 native cases. In-memory runs passed 145 focused, 78 earlier Transactional and 96 reversed-boolean cases per drain.

## Problem, requirement provenance, and scope

The operator authorized diagnostic correction, regressions, commit and review. Transactional core owns independent successes under `dev-docs/AuthoredContainerMountRecoveryDesign.md:67–106`. Runtime, tests and records fit scope. Qt, Tk and Grip remain references. No dependency change is needed.

## 1. Findings

### [P2-46] Owner occupancy blocks an independently queued descendant’s withdrawal

`src/pyrolyze/runtime/context_state_lcm/render_context.py:676–700,771` attributes a separately queued child’s retained bar to the failed parent.

In `tests/test_authored_rejection_groups.py:571–580,623–626`, use independent `route-label` without action. Unconditionally call a child inside `owner` with `use_state(True)` controlling the original bar. Insert its `False` setter at index 1 after assembling updates.

All eight variants per drain retain the original bar through menu repair. Withdrawal effects remain `[True]`, wrapper `[False]`, with five diagnostics. Restoring previous attribution in memory delivers both.

Exclude independently owned descendant roots from the parent’s occupancy claim. Regress withdrawal, replacement and five diagnostics through repair.

## 2. Invariant analysis

An in-memory exclusion restored all eight variants and preserved all 16 P2-28 cases per drain.

## 3. Risks and next action

Return P2-46 to the operator at the remediation limit.
