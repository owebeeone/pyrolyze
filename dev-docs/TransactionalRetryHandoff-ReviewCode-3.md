# TransactionalRetryHandoff — CODE-AXIS REVIEW

**Review object:** Pyrolyze `31ba9b7a434f06c634bb155de5d091c330ccbab5`, DRAFT `dev-docs/TransactionalRetryHandoff.md`.

**Baseline:** Core `6100f9482ccfc53e5184c8910e0c3923a7c4a3d6`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diffs and pinned worktrees.

**Date:** 12 December 2026, Australia/Sydney.

**Axis:** Code, ownership, call paths and compatibility. Independent, adversarial, read-only replacement review. Nothing here relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — two P2 findings block.

---

## Prior-finding closure table

Replacement reviewer replayed the original cases in both orders.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Code P2-15 | Match unchanged bindings | Three actions, both child effects and distinct retry errors | Closed |
| State P2-33 | Retain nested failures | Latest central, parent status and two errors | Closed |
| Code P2-16 | Recognize native methods | Actions, retry and both nested positions pass | Closed |
| State P2-35 | Same correction | Receiver replacement and rollback pass | Closed |
| State P2-34 | Retain rejected revision | Ticker, fresh input and retirement pass | Closed |
| Code P2-17 | Reconsider capacity | External exchanges pass | Original closed |
| State P2-36 | Same correction | Local exchanges and clean wrappers pass | Original closed |
| Code P2-18 | Compare method identity | Both reflected equality replacements dispatch | Closed |

## Changed-range analysis

Since `1fea882`, method matching uses identity and completion invokes capacity waiters after sibling preparation. P2-19 extends placement dependency tracking. P2-20 concerns validation registration on that new execution path. Both admit localized corrections. **No new architectural root cause identified.**

## 0. Evidence base

Clean pins verified at entry and exit. Read instructions, review-loop, developer index, requirements scenarios 6 and 10, recovery design lines 30–197, checkpoint, originating reports, both plans and prior reviews.

Inspected `src/pyrolyze/runtime/context_state_lcm/` including `component_call_slot_context.py:120–269`, `event_handler_slot_context.py:12–155`, `render_context.py:333–650` and `render_completion.py:469–495,1166–1291,1807–1850`.

Offscreen pytest passed 109 rejection/revision tests and 24 native exchange tests. Additional in-memory Qt probes follow.

## Problem, requirement provenance, and scope

The operator requested both recovery fixes, regressions, commit and review. The amendment requires transitive placement decisions and validation before publication. Transactional core owns both. Runtime, tests and records fit authorization. Qt, Tk and Grip remain references. Local controls demonstrate feasibility without infrastructure changes.

## 1. Findings

### [P2-19] Capacity reconsideration stops after one dependency

`render_completion.py:1184–1217` computes freed roles once before invoking any waiter.

Under `CQMainWindow`, start with an authored central panel, `plain` at status and `extra` at menu. Separately reject `plain` moving to central and `extra` moving to status, in either order. Remove the panel. `plain` moves, freeing status, but `extra` remains at menu with effects `[False]` after another drain. Disabling suppression in memory delivers both moves.

Recompute freed roles transitively before publication, admitting each affected waiter once. Regress both orders requiring both effects `[False, True]` and no further error.

### [P2-20] A capacity retry can bypass final validation

`render_completion.py:484–485,1215–1217,1272–1273` invokes a waiter without ensuring its host participates in validation.

Use the same initial layout with `plain` behind a clean wrapper. Request central **and** menu from `plain`, replacing its status. After rejection remove only the central panel. Core publishes `plain`’s effect `[False, True]`. `root.reconcile()` then raises `menu_bar` capacity overflow. Registering validation in memory rejects before publication and preserves `[False]`.

Register affected hosts for ordinary final validation. Regress the remaining conflict with unchanged accepted UI and effects, then release both destinations and verify recovery.

## 2. Invariant analysis

Owner checks, genuine callback replacement, rollback, unrelated ticker suppression and old-setter retirement survived. A single occupancy snapshot cannot establish transitive eligibility or final validity.

## 3. Risks and next action

Return P2-19 and P2-20 for disposition at the remediation limit. Historical release blockers and the advertisement deferral remain separate.
