# TransactionalWrapperRecovery — CODE-AXIS REVIEW 2

**Review object:** Pyrolyze `8b72c49f7efa52350e26c7a320f485a70e47de07`, DRAFT `dev-docs/TransactionalWrapperRecovery.md`.

**Baseline:** Previous core `fb3697a7ed6b2ab5c8bac45ca772335809c27324`, original `a8cd26271dbe6defa6ac4d4382919390bb24f941`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diff and pinned worktrees.

**Date:** 12 December 2026, Sydney.

**Axis:** Code, ownership, call paths and compatibility. Independent, adversarial, read-only. Nothing here relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks.

---

## Prior-finding closure table

Replayed both ownership forms and setter orders with posted and synchronous drains.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Code P2-25 | Preserve both owners | Middle setter, five diagnostics | Closed |
| State P2-43 | Same | Appended setter, both boolean directions | Closed |
| Code P2-26 | Group accumulated claims | No premature capacity diagnostic | Original closed |
| State P2-44 | Union wrapper dependencies | Replacement and effects survive menu repair | Original closed |

## Changed-range analysis

The scheduler now unions claims and groups writers after discovery. Final validation retains actual changes. P2-27 concerns the same local dependency selection. **No new architectural root cause identified.**

## 0. Evidence base

Clean pins matched at entry and exit. Read remediation plan, revised draft, previous reports and diff. Offscreen pytest passed 104 capacity and 32 native cases. In-memory probes passed 104 synchronous controls, 78 earlier Transactional cases and 64 reversed-boolean variants per delivery method.

## Problem, requirement provenance, and scope

The operator authorized the duplicate diagnostic correction, regressions, commit and review. Transactional core owns independent successes under `dev-docs/AuthoredContainerMountRecoveryDesign.md:67–100`. Runtime, tests and records fit scope. Qt, Tk and Grip remain references. No dependency change is needed.

## 1. Findings

### [P2-27] Inherited projection claims block an independent empty-slot addition

`src/pyrolyze/runtime/context_state_lcm/render_context.py:735–736` treats every inherited retry claim as a current placement dependency. `authored_mounts.py:495–525` consequently excludes the wrapper from validation.

In `tests/test_authored_rejection_groups.py:476–524,566–587`, use `route-label` with replacement enabled. Leave `plain` initially empty, omit `window.statusBar()` because it creates a bar, and remove `update(2)` so the failing child has no successor. Status is free and neither failed projection claims it.

All eight variants per delivery method leave wrapper `[False]` and status absent through menu repair. The previous revision delivered all eight. Preserve retry links while allowing independent additions to unaffected free slots. Regress five diagnostics, retained central, replacement installed and wrapper `[False, True]` through repair.

## 2. Invariant analysis

An in-memory control using actual changes for previously empty destinations and accumulated dependencies for occupied destinations passed all eight probes and all 64 wrapper controls per method. This demonstrates a localized remedy is feasible.

## 3. Risks and next action

Correct P2-27 and repeat the focused gate. Wider release findings remain separate.
