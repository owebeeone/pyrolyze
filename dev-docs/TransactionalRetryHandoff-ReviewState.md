# TransactionalRetryHandoff — STATE-AXIS REVIEW

**Review object:** Pyrolyze `ea4494a57ce9e4ad42ce7ae9bb761dff841fe222`, draft `dev-docs/TransactionalRetryHandoff.md` dated 12 December 2026.  
**Baseline:** Core `6100f9482ccfc53e5184c8910e0c3923a7c4a3d6`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diff and clean pinned worktrees.  
**Date:** 12 December 2026, Australia/Sydney.  
**Axis:** State, rejection ownership, scheduling, retirement and effects. Independent, adversarial, read-only replacement review. Nothing here relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — two P2 findings block the focused correction.

---

## Prior-finding closure table

Replacement reviewer replayed both original counterexamples in both setter orders.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| State P2-33 | Retain rejected descendants through retry | Latest central, parent status, both effects, two distinct errors. Blocked menu absent through extra drains. | Original closed |
| Code P2-15 | Compare committed and pending handlers | Module callback preserves three actions and both child effects. Retry preserves incumbent and distinct diagnostics. | Original closed |

## Changed-range analysis

Three core runtime files change handler comparison and carry rejected revisions into the next drain. Tests and draft cover those dispositions. Both findings extend the existing retention and input-equivalence failures. **No new architectural root cause identified.**

## 0. Evidence base

All four HEADs and clean statuses verified at entry and exit. Read workspace and member rules, review-loop, developer index, requirements scenarios 6 and 10, recovery amendment lines 30–197, previous checkpoint and both final reports.

Inspected `src/pyrolyze/runtime/context_state_lcm/` files `render_context.py:70–695,790–876`, `_base.py:82–113`, `component_call_slot_context.py:120–269`, `event_handler_slot_context.py:12–155` and both focused test modules. Offscreen `python -B -m pytest -q -p no:cacheprovider tests/test_authored_rejection_groups.py tests/test_authored_mount_revisions.py` passed **101 tests**. Additional in-memory Qt probes ran both orders.

## Problem, requirement provenance, and scope

The operator authorized fixing lost independent actions and repeated nested failures. The recovery amendment assigns independent delivery and suppression of unchanged rejected proposals to core at lines 67–95 and 137–163. Both failures below use ordinary Qt authoring. Local core corrections and tests fit authorization. Qt, Tk, Grip, compiler and Direct remain references. No infrastructure prerequisite emerged.

## 1. Findings

### [P2-34] Consuming the handoff forgets an unresolved rejection

`render_context.py:347–353,419–433,578–587` transfers suppression only when another retry is scheduled. The amendment explicitly excludes unrelated notifications from restarting failed groups.

In `tests/test_authored_rejection_groups.py:285–317`, add independent `ticker, tick = use_state(0)` to `parent`, expose `tick` through `control` and record its effect with dependency `(ticker,)`. After both drains issue only `tick(1)` and drain twice. No child argument or placement changes.

In `blocked-menu` the menu appears and its effect advances to `[0,1]`. In `nested-corrected` the missing-route error repeats and the independent ticker effect stays `[0]`.

Preserve suppression for the unchanged installed failed revision across later unrelated parent visits. Regress both variants requiring ticker `[0,1]`, unchanged diagnostics and absent menu until fresh input. Release suppression on changed inputs, handling or retirement.

### [P2-35] Built-in bound methods lose equivalent callback recognition

`event_handler_slot_context.py:12–17,112–124` returns the callback itself as key for a built-in method lacking `__func__`. The identity guard then excludes equivalent fresh lookups.

In `event-actions` and `event-retry-child`, replace module `click` with `calls = [1]` and pass `on_click=calls.clear`. Only `"action"` survives and both child effects stay `[0]`. Retry reports `third-slot` twice without `status_bar`. Caching `click = calls.clear` passes. An in-memory control comparing equivalent built-in methods under the same owner also restored all four cases.

Recognize equivalent built-in methods while distinguishing receiver or method changes. Repeat both original assertions and replacement/rollback checks.

## 2. Invariant analysis

Moving the nested failure before the child passed. During error reporting, fresh child revisions and changed parent arguments delivered the updated contribution. Removing the call or closing the root suppressed subsequent old-setter effects.

## 3. Risks and next action

Return P2-34 and P2-35 for focused disposition. The six historical release blockers and equivalent-advertisement deferral remain separate.
