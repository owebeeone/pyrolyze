# TransactionalDescendantRecovery — STATE-AXIS REVIEW 4

**Review object:** Pyrolyze `d20313be07deea621a3285cdd2460ce28faa9865`, draft `dev-docs/TransactionalDescendantRecovery.md`.

**Baseline:** Previous core `fa804e596c68230d34922fb036f72cf4ed9852cd`, original `a5eb97d057dcf0f7111bb09dae55ebee9cf59e7e`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diffs and pinned worktrees.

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
| Code P2-30 | Parent occupancy | Both helper forms | Closed |
| State P2-47 | Waiter occupancy | Five diagnostics | Closed |
| State P2-48 | Joint retry | Successful withdrawal and no successor | Closed |
| State P2-49 | Retain diagnostic | 16 blocked retries, seven errors | Original closed |

## Changed-range analysis

Recovery carries weak participant references and diagnostic metadata across drains. P2-50 concerns which participants discharge that diagnostic. **No new architectural root cause identified.**

## 0. Evidence base

Clean pins matched at entry and exit. Read third plan, draft, reports and diff. Offscreen pytest passed 266 focused and 32 native cases. In-memory replay passed 266 focused and 60 earlier Transactional cases per drain. Root retirement cleared all 32 pending-conflict probes.

## Problem, requirement provenance, and scope

The operator authorized descendant recovery, regressions, commit and review. Transactional core owns failure reporting under `dev-docs/AuthoredContainerMountRecoveryDesign.md:86–100,137–163`. Scope holds. Siblings remain references. No dependency change is needed.

## 1. Findings

### [P2-50] Parent recovery discharges two unresolved writers’ diagnostic

In `tests/test_authored_rejection_groups.py:646,677`, use `with menu()` for `new-slot` and `helper(control, True)`. Run blocked persistent-conflict variants.

`src/pyrolyze/runtime/context_state_lcm/render_context.py:825–830,628–630` includes the parent among diagnostic participants. Its central-widget recovery clears the conflict although both status writers remain rejected.

All 16 variants per drain deliver `plain`, preserve the original bar and rejected effects, but report six errors through repair. The seventh status diagnostic is missing.

Keep parent retry claims while tracking actual competing writers for diagnostic discharge. Regress this sequence requiring seven errors.

## 2. Invariant analysis

Removing only `participants.add(parent)` in memory restored all 16 variants and passed all 266 controls per drain. Repeated failed retries and eventual recovery also behaved correctly on the reviewed revision.

## 3. Risks and next action

Return P2-50 for operator disposition at the final correction limit. The separate tooltip and gate-reversal findings retain their prior dispositions.
