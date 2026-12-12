# TransactionalWrapperRecovery — CODE-AXIS REVIEW 3

**Review object:** Pyrolyze `665c5539f1dc26601c615bfa1ed070f0b3eff543`, DRAFT `dev-docs/TransactionalWrapperRecovery.md`.

**Baseline:** Previous core `8b72c49f7efa52350e26c7a320f485a70e47de07`, original `a8cd26271dbe6defa6ac4d4382919390bb24f941`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diffs and pinned worktrees.

**Date:** 12 December 2026, Sydney.

**Axis:** Code, ownership, call paths and compatibility. Independent, adversarial, read-only replacement review. Nothing here relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks.

---

## Prior-finding closure table

Replayed original cases with posted and synchronous drains.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Code P2-25 | Retain both owners | Middle setter, five errors | Closed |
| State P2-43 | Same | Appended setter, both boolean directions | Closed |
| Code P2-26 | Preserve occupied replacement | Waiter-owned status passes | Original closed |
| State P2-44 | Union claims | Replacement and effects survive repair | Closed |
| Code P2-27 | Allow free slot | Eight independent additions pass | Closed |
| State P2-45 | Allow action | Sixteen additions and retained action pass | Closed |

## Changed-range analysis

Recovery now identifies occupied destinations from waiters and groups actual changes. P2-28 extends the same local ownership defect. **No new architectural root cause identified.**

## 0. Evidence base

Clean pins matched at entry and exit. Read both remediation plans, earlier reports, draft, `render_completion.py:1186–1260` and `authored_mounts.py:495–538`. Offscreen pytest passed 129 focused and 32 native cases. In-memory probes passed 129 synchronous controls, 78 earlier Transactional cases and 64 reversed-boolean variants per drain.

## Problem, requirement provenance, and scope

The operator authorized duplicate diagnostic correction, regressions, commit and review. Transactional core owns joint placement under `dev-docs/AuthoredContainerMountRecoveryDesign.md:67–100`. Runtime, tests and records fit scope. Qt, Tk and Grip remain references. No dependency changes are needed.

## 1. Findings

### [P2-28] Occupancy discovery omits the releasing owner

In `tests/test_authored_rejection_groups.py:509,561`, move the original status bar from `plain` into `owner` immediately before `with panel()` under `if visible`. Run both label cases with replacement enabled.

`src/pyrolyze/runtime/context_state_lcm/render_context.py:674,753` scans only waiters. The wrapper consequently validates against the releasing owner’s retained bar prematurely.

All 16 variants per drain report a sixth status-capacity error despite successful replacement. Previous revision passed all 16. Original baseline also reported this error alongside duplicate menu diagnostics.

Include the discovery owner’s occupied roots. Regress five diagnostics and replacement through repair.

## 2. Invariant analysis

That in-memory correction passed all 16 variants and 129 focused controls per drain.

## 3. Risks and next action

Correct P2-28 locally and repeat focused review. The separate single-route problem remains outside scope.
