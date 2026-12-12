# TransactionalDescendantRecovery — STATE-AXIS REVIEW 3

**Review object:** Pyrolyze `fa804e596c68230d34922fb036f72cf4ed9852cd`, draft `dev-docs/TransactionalDescendantRecovery.md`.

**Baseline:** Previous core `ee8cf88d0e87e482a66744747b87e2cc7b53e5d7`, original `a5eb97d057dcf0f7111bb09dae55ebee9cf59e7e`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diffs and pinned worktrees.

**Date:** 12 December 2026, Sydney.

**Axis:** State, rollback and retry delivery. Independent, adversarial, read-only. Nothing relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks.

---

## Prior-finding closure table

Replayed both drains.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Code P2-29 | Independent placement | Removal and replacement | Closed |
| State P2-46 | Independent handoff | Both effects once | Closed |
| Code P2-30 | Parent occupancy | Conditional and argument variants | Closed |
| State P2-47 | Waiter occupancy | Five diagnostics | Closed |
| State P2-48 | Joint retry | 16 replacements and 16 no-successor controls | Original closed |

## Changed-range analysis

Recovery reconnects shared slots and defers capacity reporting. P2-49 concerns the new suppression condition. **No new architectural root cause identified.**

## 0. Evidence base

Clean pins matched at entry and exit. Read draft, second plan, previous reports and diff. Offscreen pytest passed 234 focused and 32 native cases. In-memory replay passed 234 focused and 60 earlier Transactional cases per drain.

## Problem, requirement provenance, and scope

The operator authorized descendant recovery, regressions, commit and review. Transactional core owns failure reporting under `dev-docs/AuthoredContainerMountRecoveryDesign.md:86–100,137–163`. Scope holds. Siblings remain references. No dependency prerequisite.

## 1. Findings

### [P2-49] Scheduling a retry discards a confirmed unresolved conflict

In `tests/test_authored_rejection_groups.py:576,609`, use `if visible or ticked` and give `moved == 2` its own failing `panel()` route named `new-slot`. Run competing descendants.

`src/pyrolyze/runtime/context_state_lcm/render_context.py:590–592` suppresses the confirmed status conflict because everyone retries. The new route fails first and blocks status revalidation.

All 16 variants per drain retain rejected effects through repair but omit the status diagnostic. Previous revision reports it once. Original baseline also misses it through earlier occupancy exclusion. Disabling only the new suppression restores it.

Preserve unresolved conflicts until retry validation resolves or reports them. Regress seven errors including one status conflict, preserving P2-48.

## 2. Invariant analysis

A successful retry with persistent competition reports status once. Conditional retirement and waiter-owned competing replacements pass.

## 3. Risks and next action

Correct P2-49 locally.

**Separate follow-up.** Adding `control["gate"](True)` after `update(2)` in competing `both-label` cases publishes conflicting effects and breaks reconciliation in eight variants per drain on all three revisions. Investigate validation before publication independently. This predates the correction.
