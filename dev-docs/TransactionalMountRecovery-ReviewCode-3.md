# TransactionalMountRecovery — CODE-AXIS REVIEW

**Review object:** Pyrolyze `6490ce9c32859446d68eca75fbc329d4f6a7ea0e`, drafts `dev-docs/TransactionalMountRecovery.md` and `dev-docs/AuthoredContainerMountCollections.md`.

**Baseline:** Core `cf536d6a4daefc42e7c59fcc8fbcc4f9521df133`, second correction since `f74fa2df9b4ff04494d6391b93366c63b12c7fd5`. Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read pinned worktrees and committed diffs.

**Date:** 12 December 2026, Australia/Sydney.

**Axis:** Code, architecture, interfaces, call paths and compatibility. Independent, adversarial, read-only replacement review. Nothing here relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks the focused Transactional correction. Priority feasibility experiment **GO**. Broader release **NO-GO** with six historical blockers still open.

---

## Prior-finding closure table

Replacement reviewer replayed original cases using transformed Qt source in both setter or declaration orders.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Code P2-9 | Direct unchanged | Clean intermediate permits left publication with invalid or absent successor. Valid successor succeeds. | Open |
| Code P2-10 | Unchanged | Both modes publish row-one competitor and effect `[0,1]` in both adjacent positions. Row three remains independent. | Open |
| Code P2-11 | Direct unchanged | Direct reports only the first missing name. Transactional reports both. Single failure and reset work. | Open |
| State P2-25 | Direct unchanged | Direct adds central conflict and retains both initial effects. | Open |
| State P2-26 | Preserve shared writers | Transactional delivers latest central, parent status, effects `[0,1]`, `[0,2]` and two distinct errors. | Original closed |
| State P2-27 | Direct unchanged | Both errors repeat without successor. | Open |
| State P2-28 | Provider attribution unchanged | Both modes publish the competing status in either position. Independent menu succeeds. | Open |
| Code P2-12 | Separate action writers | Three actions and both child effects with one menu error. | Original closed |
| Code P2-13 | Separate exchange and action | Both variants deliver the exchange and action with expected diagnostics. | Original closed |
| State P2-29 | Retain blocked child | Extra action and parent effect succeed while child remains `[0]`. | Original closed |
| State P2-30 | Separate retry claims | Incumbent retained, child `[0,2]`, two distinct errors. | Original closed |
| Code P2-14 | Compare resolved arguments | Computed equal flag passes actions and retry-child. | Original closed |
| State P2-31 | Compare resolved arguments | Computed equal flag preserves central and delivers child status. Changed flag selects the new status. | Original closed |
| State P2-32 | Carry rejected calls | Deferred parent reaches phase two without reviving child. Subsequent child correction succeeds. | Original closed |

## Changed-range analysis

The second correction restores ordinary slot dirt checks, moves recovery retention into `ComponentCallSlotContextStateMgr.invoke` and carries rejected slot identities across attempts in one drain. Regression cases and drafts follow those dispositions. The cumulative change adds an attempt-local predicate and replaces ancestor subtraction with isolated writer probes. `render_completion.py` has no net change from baseline.

P2-15 continues the established call-equivalence and placement-attribution problem. **No new architectural root cause identified.**

## 0. Evidence base

All four pins matched and porcelain statuses were empty at entry and exit. Read workspace and member instructions, review-loop, requirements scenarios 6 and 10, design candidate membership, recovery amendment lines 30–197, implementation checkpoint, third plan and reports, both Transactional review rounds and plans, drafts and full changed ranges.

Inspected `runtime/context_state_lcm/component_call_slot_context.py:118–258`, `context_base.py:293–301,395–539`, `render_attempt.py:40–76`, `render_context.py:330–700`, `render_completion.py:1157–1246`, `_support.py:116–120,410–415`, `event_handler_slot_context.py:12–119`, `runtime/authored_mounts.py:296–525`, compiler `rewrite.py:1625–1641`, tests and probe.

Offscreen `python -B -m pytest -q -p no:cacheprovider tests/test_authored_rejection_groups.py tests/test_authored_mount_revisions.py` passed **91 tests**. All four `status_priority.py --recovery` runs passed across modes and orders. Additional transformed-source probes drained 30 event passes with deferred deletion. No full-suite or performance rerun was authorized for this review.

## Problem, requirement provenance, and scope

The operator requires valid independent updates despite unrelated failures, loud missing names and latest valid delivery. The recovery amendment assigns writer separation and retry accounting to core. The original shared exchange now succeeds, but ordinary unchanged event arguments still defeat the correction. Existing supported author syntax and Qt calls reproduce this without external changes. A localized comparison control demonstrates feasibility.

Transactional core, regression tests, drafts and isolated experimentation fit authorization. Direct, compiler, Qt, Tk, Grip and infrastructure remain references. No external prerequisite emerged. The historical release failures and operator-deferred equivalent-advertisement case remain separate.

## 1. Findings

### [P2-15] Unchanged event arguments compare a dispatcher against a pending binding

**Location.** `component_call_slot_context.py:163–177,191–217`, `context_base.py:293–301,533–539`, `_support.py:410–415`, `event_handler_slot_context.py:33–81`.

The accepted argument is an `EventHandlerDispatch`. The incoming author argument is a `PendingEventHandlerBinding` until materialization below the retention check. `values_equal` therefore rejects equivalent calls. Parent recovery consumes the queued child and attributes its placement to the blocked parent, violating independent delivery under the recovery amendment’s “Decide what succeeds together”.

**Reproduction.** In the `actions` source in `tests/test_authored_rejection_groups.py:198–277`:

1. Import `PyrolyzeHandler` and define a module-level `def click(): pass`.
2. Change the child signature to `def child(control, urgent, *, on_click: PyrolyzeHandler[[], None]):`.
3. Call `child(control, False, on_click=click)` and pass `on_triggered=on_click` to its `CQAction`.
4. Invalidate the menu and request parent, child and additional phase one in either order. Drain again.

Only `"action"` remains. Both child effects stay `[0]`. The callback is unchanged. Tracing confirmed `old_dispatch.final_callback() is binding.callback`, `binding.dirty == False` and comparison failure. Repeating with `retry-child` reports `third-slot` twice and suppresses the status conflict.

An in-memory control recognizing this unchanged binding restored all three actions, both child effects and distinct retry diagnostics in both orders. The ordinary callable control also passed.

**Required correction and closure.** Compare equivalent author inputs consistently across pending and committed event representations while preserving handler ownership, genuine callback changes and rollback. Regress both variants and setter orders. Require all three actions, child effects `[0,1]`, parent `[0]` and one menu error for `actions`. Require original widgets, child `[0,2]` and exactly one error per failure for `retry-child`. Verify that a genuinely changed callback still takes effect after acceptance.

## 2. Invariant analysis

Clean intermediate calls and equal keyword expressions preserved the original independent cases. Actual changed input selected the requested child status in the valid parent control. Strict shared conflicts retained originals when no correction arrived.

Both modes displayed all four example labels. The isolated host preserved zero defaults, resolved-order ties, negative priorities, fallback, retained hidden state and disposal. Losing selectors with `priority=False`, `priority=-1.5` or `priority=-1, extra=1` failed. Ordinary host capacity remained strict. No production priority API or CLI was added.

## 3. Risks and next action

Return P2-15 for explicit disposition at the remediation limit. The experiment establishes feasibility only. Production priority policy, performance acceptance and the six historical release blockers remain separate.
