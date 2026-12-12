# TransactionalDescendantRecovery — CODE-AXIS REVIEW 2

**Review object:** Pyrolyze `ee8cf88d0e87e482a66744747b87e2cc7b53e5d7`, DRAFT `dev-docs/TransactionalDescendantRecovery.md`.

**Baseline:** Previous core `5d5aa980c0e066ad607e61d9f71a96e1ca23bee5`, original `a5eb97d057dcf0f7111bb09dae55ebee9cf59e7e`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diffs and pinned worktrees.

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
| Code P2-30 | Preserve parent occupancy | 32 conditional and argument cases | Closed |
| State P2-47 | Protect waiter occupancy | Both owners, single effects | Closed |

## Changed-range analysis

`src/pyrolyze/runtime/context_state_lcm/render_context.py:667–711,780–794` defers occupancy attribution until discovery identifies actual changes. Fixtures and review records follow the remediation plan. **No new architectural root cause identified.**

## 0. Evidence base

Clean pins matched at entry and exit. Read draft, plan, prior reports and diff. Offscreen pytest passed 217 focused and 32 native cases. In-memory synchronous replay passed all 217.

## Problem, requirement provenance, and scope

The operator authorized descendant recovery, regressions, commit and review. Transactional core owns independent successes under `dev-docs/AuthoredContainerMountRecoveryDesign.md:67–136`. The localized correction fits scope. Siblings remain references. No dependency prerequisite.

## 2. Invariant analysis

Per drain, 72 additional queued-helper variants and 24 waiter-nested independent descendants passed. Changes in another slot preserved occupancy.

## 3. Risks and next action

Accept this correction only.

**Separate follow-up.** Adding `toolTip=str(ticked)` to the fixture helper’s original bar produces a sixth status conflict in four reversed, non-nested waiter cases per drain. Replacement and effects survive repair. Original baseline attribution reproduces it. Reading the current accepted host at `render_context.py:700` eliminated it in memory. Investigate stale host identity separately. This predates the correction and does not block it.
