# TransactionalRetryHandoff — CODE-AXIS REVIEW

**Review object:** Pyrolyze `ea4494a57ce9e4ad42ce7ae9bb761dff841fe222`, DRAFT `dev-docs/TransactionalRetryHandoff.md`.

**Baseline:** Core `6100f9482ccfc53e5184c8910e0c3923a7c4a3d6`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read pinned worktrees and committed diff.

**Date:** 12 December 2026, Australia/Sydney.

**Axis:** Code, ownership, call paths and compatibility. Independent, adversarial, read-only replacement review. Nothing here relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks. I pre-commit to GO on a revision resolving P2-16 as specified.

---

## Prior-finding closure table

Replayed the original focused cases in both setter orders.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Code P2-15 | Match unchanged event binding | Module function delivers three actions, both child effects and distinct retry diagnostics. Python method replacement and rollback pass. | Original closed |
| State P2-33 | Preserve nested rejections | Latest central, parent status, effects `[0,1]` and `[0,2]`, two distinct errors. Blocked menu awaits fresh input. | Original closed |

## Changed-range analysis

Three Transactional modules introduce per-argument comparison, dispatcher matching and root-owned rejection handoff. Tests and the draft cover both dispositions. P2-16 continues the existing callback-equivalence failure. **No new architectural root cause identified.**

## 0. Evidence base

All pins matched and statuses were clean at entry and exit. Read workspace and member instructions, review-loop, developer index, requirements scenarios 6 and 10, recovery design lines 67–171, checkpoint, originating reports and full diff.

Inspected `src/pyrolyze/runtime/context_state_lcm/` including `component_call_slot_context.py:120–269`, `event_handler_slot_context.py:12–155`, `context_base.py:293–301,490–539` and `render_context.py:190–235,330–699`.

Offscreen `python -B -m pytest -q -p no:cacheprovider tests/test_authored_rejection_groups.py tests/test_authored_mount_revisions.py` passed **101 tests**, including earlier recovery cases. Additional transformed-source probes follow.

## Problem, requirement provenance, and scope

The operator authorized both fixes, regressions, commit and review. The recovery amendment requires independent delivery and one report per original failure. Transactional core owns call equivalence and scheduled retries. Runtime, tests and records fit authorization. Qt, Tk and Grip remain references. Existing Qt author syntax demonstrates a localized correction is feasible without dependency changes.

## 1. Findings

### [P2-16] Fresh built-in bound methods bypass unchanged-handler retention

`event_handler_slot_context.py:12–17,112–124` and `component_call_slot_context.py:120–124,171–189`. Built-in `list.clear` has a receiver and no `__func__`. Its key is the accepted callback itself, so `key is not accepted` prevents matching a fresh lookup.

In `tests/test_authored_rejection_groups.py:211–357`, add module-level `events = [1]` and substitute `on_click=events.clear` for `on_click=click`. Both orders leave only `"action"` and both child effects `[0]`. `event-retry-child` reports `third-slot` twice and loses `status_bar`. Binding `clear_events = events.clear` once restores all four runs.

Recognize identical built-in receiver and method safely while preserving owner checks and genuine replacements. Regress both variants in both orders with their existing assertions and verify replacement dispatch and rollback.

## 2. Invariant analysis

Adding the same handler parameter to nested `unrelated` also produces `central_widget` instead of `status_bar` with `events.clear`, before or after the child. Module functions and Python methods pass all corresponding controls. Root retirement clears rejection records. No public API change surfaced.

## 3. Risks and next action

Correct P2-16 and repeat focused review. Historical release blockers and the equivalent-advertisement deferral remain separate.
