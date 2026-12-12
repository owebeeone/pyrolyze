# TransactionalDescendantRecovery — CODE-AXIS REVIEW 4

**Review object:** Pyrolyze `d20313be07deea621a3285cdd2460ce28faa9865`, DRAFT `dev-docs/TransactionalDescendantRecovery.md`.

**Baseline:** Previous core `fa804e596c68230d34922fb036f72cf4ed9852cd`, original `a5eb97d057dcf0f7111bb09dae55ebee9cf59e7e`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diffs and pinned worktrees.

**Date:** 12 December 2026, Sydney.

**Axis:** Code, ownership, call paths and compatibility. Independent, adversarial, read-only. Nothing relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks.

## Prior-finding closure table

Replayed both drains.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Code P2-25 | Preserve owners | Middle setter | Closed |
| State P2-43 | Same | Appended, inverted ticker | Closed |
| Code P2-26 | Protect waiter | Replacement | Closed |
| State P2-44 | Combine claims | Repair preserves replacement | Closed |
| Code P2-27 | Allow free slot | Addition | Closed |
| State P2-45 | Allow action | Retained action | Closed |
| Code P2-28 | Protect owner | 16 cases | Closed |
| Code P2-29 | Preserve descendant | Removal and replacement | Closed |
| State P2-46 | Preserve handoff | Both effects | Closed |
| Code P2-30 | Parent occupancy | Both helper forms | Closed |
| State P2-47 | Waiter occupancy | Single effects | Closed |
| State P2-48 | Joint retry | 16 replacements | Closed |
| State P2-49 | Carry diagnostic | 16 blocked retries | Original closed |

## Changed-range analysis

Recovery carries weakly referenced diagnostics across retries and clears them on retirement. P2-31 concerns their local matching predicate. **No new architectural root cause identified.**

## 0. Evidence base

Clean pins matched at entry and exit. Read third plan, draft and diff. Offscreen pytest passed 266 focused and 32 native cases. Synchronous replay passed 266.

## Problem, requirement provenance, and scope

The operator authorized descendant recovery, regressions, commit and review. Transactional core owns accurate reporting under `dev-docs/AuthoredContainerMountRecoveryDesign.md:86–100`. Scope holds. Siblings remain references. No dependency prerequisite.

## 1. Findings

### [P2-31] Conflict membership masquerades as diagnostic delivery

`src/pyrolyze/runtime/context_state_lcm/render_context.py:60–66,631–634` suppresses pending status when retry metadata includes status. `src/pyrolyze/runtime/authored_mounts.py:552–566` reports only the first conflicting role.

In `tests/test_authored_rejection_groups.py:645–648,712–715`, use non-nested persistent blocked retries. Call `plain` before `owner`. Replace the successor’s missing route with `Qt.CQLabel("still competing")`.

All eight variants per drain report six errors through repair. Tracing confirms both roles but only `central_widget` is reported. The confirmed status conflict disappears.

Match the diagnostic actually delivered. Regress seven errors including three central and one status, preserving rejected effects.

## 2. Invariant analysis

Restricting matching to the displayed capacity diagnostic in memory restored all eight variants and passed 266 controls per drain.

## 3. Risks and next action

Return P2-31 to the operator at the final correction limit. Earlier independent follow-ups retain their dispositions.
