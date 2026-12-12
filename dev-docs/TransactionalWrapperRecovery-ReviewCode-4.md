# TransactionalWrapperRecovery — CODE-AXIS REVIEW 4

**Review object:** Pyrolyze `8d674f28b2353a758970a0ff279dfd471c11122b`, DRAFT `dev-docs/TransactionalWrapperRecovery.md`.

**Baseline:** Previous core `665c5539f1dc26601c615bfa1ed070f0b3eff543`, original `a8cd26271dbe6defa6ac4d4382919390bb24f941`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diffs and pinned worktrees.

**Date:** 12 December 2026, Sydney.

**Axis:** Code, ownership, call paths and compatibility. Independent, adversarial, read-only. Nothing here relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks.

---

## Prior-finding closure table

Replayed both delivery methods.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Code P2-25 | Preserve both owners | Middle setter, five errors | Closed |
| State P2-43 | Same | Appended setter, reversed boolean | Closed |
| Code P2-26 | Preserve replacement | Waiter-owned bar passes | Closed |
| State P2-44 | Union claims | Replacement survives repair | Closed |
| Code P2-27 | Allow free slot | Eight additions pass | Closed |
| State P2-45 | Allow action | Sixteen additions and retained action pass | Closed |
| Code P2-28 | Include releasing owner | All 16 original variants pass | Original closed |

## Changed-range analysis

Occupancy discovery now traverses the releasing owner’s committed roots. P2-29 concerns over-attribution in that same lookup. **No new architectural root cause identified.**

## 0. Evidence base

Clean pins matched at entry and exit. Read third remediation plan, draft and diff. Offscreen pytest passed 145 focused and 32 native cases. In-memory probes passed 145 synchronous controls, 78 earlier Transactional cases and 80 reversed-boolean variants per drain.

## Problem, requirement provenance, and scope

The operator authorized wrapper recovery, regressions, commit and review. Transactional core owns independent successes under `dev-docs/AuthoredContainerMountRecoveryDesign.md:67–100`. Runtime, tests and records fit scope. Qt, Tk and Grip remain references. No dependency changes are needed.

## 1. Findings

### [P2-29] Releasing owner absorbs independently queued descendant placements

In `tests/test_authored_rejection_groups.py:559–608`, move `wrapper(control)` inside `owner`, outside `if visible`. Have the wrapper emit an original status bar when false. Run independent `route-label` replacement without a successor.

`src/pyrolyze/runtime/context_state_lcm/render_context.py:676–700` attributes the descendant’s retained bar to the owner and blocks its independent replacement.

All eight variants per drain retain the old bar and wrapper `[False]` through menu repair. Both previous and original revisions deliver `[False, True]` and replacement. Removal alone also regresses.

Preserve independent descendant ownership. Regress replacement and removal with five diagnostics and unchanged child effects.

## 2. Invariant analysis

Excluding independently queued descendant roots from owner attribution in memory restored all eight replacements and passed all 145 controls per drain.

## 3. Risks and next action

Return P2-29 to the operator at the final correction limit. Wider release findings remain separate.
