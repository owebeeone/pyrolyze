# TransactionalDescendantRecovery — CODE-AXIS REVIEW

**Review object:** Pyrolyze `5d5aa980c0e066ad607e61d9f71a96e1ca23bee5`, DRAFT `dev-docs/TransactionalDescendantRecovery.md`.

**Baseline:** Core `a5eb97d057dcf0f7111bb09dae55ebee9cf59e7e`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diff and pinned worktrees.

**Date:** 12 December 2026, Sydney.

**Axis:** Code, ownership, call paths and compatibility. Independent, adversarial, read-only. Nothing relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks.

## Prior-finding closure table

Fresh reviewer replayed both drains.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Code P2-25 | Preserve owners | Middle setter | Closed |
| State P2-43 | Same | Appended, inverted ticker | Closed |
| Code P2-26 | Protect waiter | Replacement | Closed |
| State P2-44 | Combine claims | Repair preserves replacement | Closed |
| Code P2-27 | Allow free slot | Addition | Closed |
| State P2-45 | Allow action | Both projections and retained action | Closed |
| Code P2-28 | Protect owner | 16 direct cases | Original closed |
| Code P2-29 | Preserve descendant | Removal and replacement | Closed |
| State P2-46 | Preserve handoff | Withdrawal and replacement | Closed |

## Changed-range analysis

Deepest-writer selection, fixtures and draft only. P2-30 extends local occupancy attribution. **No new architectural root cause identified.**

## 0. Evidence base

Clean pins matched at entry and exit. Read requirements, recovery design and previous reports. Offscreen pytest passed 169 focused and 32 native cases. In-memory runs passed 169 synchronous controls and 24 intermediate-wrapper cases per drain.

## Problem, requirement provenance, and scope

The operator authorized descendant recovery, tests, commit and review. Transactional core owns independent success and accurate diagnostics under `dev-docs/AuthoredContainerMountRecoveryDesign.md:67–136`. Scope holds. Siblings remain references. No dependency prerequisite.

## 1. Findings

### [P2-30] Effect-only descendant masks parent-controlled occupancy

`src/pyrolyze/runtime/context_state_lcm/render_context.py:679–692,780` excludes a queued descendant’s bar even when only the parent releases it.

In `tests/test_authored_rejection_groups.py:598–605,656–661`, delegate the owner’s bar to a helper with an independent Boolean effect. Queue its `True` setter at index 1. Either conditionally call the helper or pass `visible` to control the bar.

All 32 variants per drain report a sixth `status_bar` capacity error despite successful replacement through repair. Baseline attribution or omitting the helper setter restores five.

Preserve parent occupancy where the child independently changes no corresponding placement. Regress both forms requiring five diagnostics and stable replacement.

## 2. Invariant analysis

Deferring attribution until discovered changes distinguish actual writers restored all 32 probes and 169 controls per drain in memory.

## 3. Risks and next action

Correct P2-30 locally and repeat both drains. Wider release findings remain separate.
