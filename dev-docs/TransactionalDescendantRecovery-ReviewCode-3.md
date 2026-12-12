# TransactionalDescendantRecovery — CODE-AXIS REVIEW 3

**Review object:** Pyrolyze `fa804e596c68230d34922fb036f72cf4ed9852cd`, DRAFT `dev-docs/TransactionalDescendantRecovery.md`.

**Baseline:** Previous core `ee8cf88d0e87e482a66744747b87e2cc7b53e5d7`, original `a5eb97d057dcf0f7111bb09dae55ebee9cf59e7e`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diffs and pinned worktrees.

**Date:** 12 December 2026, Sydney.

**Axis:** Code, ownership, call paths and compatibility. Independent, adversarial, read-only. Nothing relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: GO** — no blocking findings for this correction.

## Prior-finding closure table

Replayed both delivery methods.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Code P2-25 | Preserve owners | Middle setter | Closed |
| State P2-43 | Same | Appended, inverted ticker | Closed |
| Code P2-26 | Protect waiter | Replacement | Closed |
| State P2-44 | Combine claims | Repair preserves replacement | Closed |
| Code P2-27 | Allow free slot | Addition | Closed |
| State P2-45 | Allow action | Retained action | Closed |
| Code P2-28 | Protect owner | 16 direct cases | Closed |
| Code P2-29 | Preserve descendant | Removal and replacement | Closed |
| State P2-46 | Preserve handoff | Withdrawal and replacement | Closed |
| Code P2-30 | Preserve parent occupancy | Both helper forms | Closed |
| State P2-47 | Protect waiter | Single effects | Closed |
| State P2-48 | Reconnect competing replacements | 16 variants, five diagnostics | Closed |

## Changed-range analysis

`src/pyrolyze/runtime/context_state_lcm/render_context.py:585–592,769–786,803–818` reconnects shared slots after capacity failure and defers reporting until retry membership is known. The private helper’s sole caller supplies the new argument. **No new architectural root cause identified.**

## 0. Evidence base

Clean pins matched at entry and exit. Read second remediation plan, draft, reports and diff. Offscreen pytest passed 234 focused and 32 native cases. Synchronous replay passed all 234.

## Problem, requirement provenance, and scope

The operator authorized descendant recovery, regressions, commit and review. Transactional core owns joint validation and accurate diagnostics under `dev-docs/AuthoredContainerMountRecoveryDesign.md:67–136`. Scope holds. Siblings remain references. No dependency change is needed.

## 2. Invariant analysis

Per drain, 96 additional setter permutations passed. Sixteen no-retry and 16 persistently occupied retry variants each reported one genuine status conflict. Retiring helpers produced no stale effects.

## 3. Risks and next action

Accept this correction only. The separately recorded pre-existing tooltip case retains its prior disposition.
