# TransactionalMountRecovery — STATE-AXIS REVIEW

**Review object:** Pyrolyze `6490ce9c32859446d68eca75fbc329d4f6a7ea0e`, drafts `dev-docs/TransactionalMountRecovery.md` and `dev-docs/AuthoredContainerMountCollections.md`.

**Baseline:** Core `cf536d6a4daefc42e7c59fcc8fbcc4f9521df133`, second correction since `f74fa2df9b4ff04494d6391b93366c63b12c7fd5`. Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diffs and clean pinned worktrees.

**Date:** 12 December 2026, Australia/Sydney.

**Axis:** State, placement ownership, rollback, scheduling and effects. Independent, adversarial, read-only replacement review. Nothing here relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks the focused Transactional correction. Isolated priority experiment **GO**. Broader release **NO-GO**.

---

## Prior-finding closure table

The replacement reviewer replayed the originating cases on this tuple in both setter or declaration orders.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| State P2-25 | Direct unchanged | Strict wrapper exchange adds a central conflict and leaves both effects `[0]`. | Open |
| State P2-26 | Preserve shared writers | Strict wrapper delivers latest central, accepted status, effects `[0,1]` and `[0,2]`, two diagnostics. | Original closed |
| State P2-27 | Direct unchanged | Without advancement both strict diagnostics repeat. | Open |
| State P2-28 | Provider attribution unchanged | Both modes publish the competing status and effect in both positions. Independent menu succeeds. | Open |
| Code P2-9 | Direct unchanged | Clean intermediate permits half the rejected exchange with invalid or absent successor. | Open |
| Code P2-10 | Unchanged | Both modes publish the row-one competitor in either emission order. Row three succeeds. | Open |
| Code P2-11 | Direct unchanged | Only the first failing caller body reports. Transactional reports both. | Open |
| State P2-29 | Retain blocked child | Extra action commits, menu stays absent and child effect remains `[0]`. | Original closed |
| State P2-30 | Separate retry claims | Incumbent survives, child reaches `[0,2]`, two distinct errors. | Original closed |
| Code P2-12 | Separate action writers | Three actions and both child effects survive. | Original closed |
| Code P2-13 | Separate exchange and action | Both exchange variants deliver the expected effects and diagnostics. | Original closed |
| State P2-31 | Compare resolved inputs | Equal computed flags preserve the independent status and effect. Actual change delivers `selected`. | Original closed |
| State P2-32 | Retain rejected child through deferred parent work | Parent reaches phase two without menu or child effect. Fresh child input delivers latest central. | Original closed |
| Code P2-14 | Compare resolved inputs | Equal computed action and retry variants pass, including exact diagnostics. | Original closed |

## Changed-range analysis

The second correction moves retention from `context_base.py` to resolved component invocation. It preserves handled revisions for equivalent calls and records rejected slots during a scheduler drain. Tests and review records match the remediation plan. `render_attempt.py` retains the attempt-local predicate introduced earlier. `render_completion.py` has no net change against the baseline.

P2-33 continues the established rejection and retry ownership failure across a posted handoff. **No new architectural root cause identified.**

## 0. Evidence base

All four HEADs matched and porcelain statuses were empty at entry and exit. Read workspace and member rules, review-loop, requirements compatibility, design candidate membership, recovery amendment lines 30–197, implementation checkpoint, third remediation plan, historical reports, both correction plans, prior reviews and drafts.

Inspected `src/pyrolyze/runtime/context_state_lcm/` files `context_base.py:395–523`, `component_call_slot_context.py:115–266`, `render_attempt.py:40–95`, `render_context.py:330–698`, `render_completion.py:1157–1246`, `container_slot_context.py:215–269`, plus `authored_mounts.py:296–475`, Direct recovery and placement paths, the rejection-group tests and the complete priority probe.

Offscreen `python -B -m pytest -q -p no:cacheprovider tests/test_authored_rejection_groups.py tests/test_authored_mount_revisions.py` passed **91 tests**. All four `status_priority.py --recovery` runs passed. Additional transformed Qt probes exercised clean intermediates, keyword arguments, simultaneous successors, nested failures and extra event drains. In-memory tracing verified the failed handoff below.

## Problem, requirement provenance, and scope

The operator requires independent valid updates despite unrelated failures, loud missing names and eventual delivery of the latest valid layout. The original Transactional exchange lost its correction. The recovery amendment assigns placement separation and successor handoff to core at lines 67–95 and 137–163. The sibling control demonstrates that the existing Qt route supports the requested outcome.

Transactional core, regression tests and isolated experimental documentation fit authorization. Direct, compiler, Qt, Tk, Grip and infrastructure remain references. No dependency change or production priority policy is necessary. The deferred advertisement case is unaffected.

## 1. Findings

### [P2-33] Posted retry loses rejection accounting for an unrelated nested child

**Location.** `src/pyrolyze/runtime/context_state_lcm/render_context.py:342,418–422,514–528,546–571,598–602` and `component_call_slot_context.py:163–178`.

**Invariant.** Core must preserve the rejected exchange's successor handoff without automatically rerunning an unchanged independent failure. The recovery amendment requires each original failure once and delivery of the latest valid exchange.

**Reproduction.** In `tests/test_authored_rejection_groups.py:190–288`, use `corrected`. Move `unrelated(control)` from `app` into `parent`, immediately after `child(control, False)`. Leave the independent state setters, invalidation, child advancement and assertions unchanged. Invalidate the menu, set both writers to phase one in either order and drain again.

Both orders retain `original`, omit the parent status and leave both effects `[0]`. Diagnostics are `status_bar`, `third-slot`, `central_widget`, `third-slot`. Moving the unrelated call before the child gives the same result. Restoring sibling ownership delivers the expected exchange.

**Cause and impact.** Tracing showed the first drain marking three rejected slots and transferring only parent revision two and child revision three to the retry. The next drain initializes `rejected_calls` empty. Parent traversal therefore executes the unchanged failing menu again. The valid exchange is lost despite further event processing. In the `correct-action` fixture, replacing the additional action with a menu instead revives that blocked contribution and its effect `[0,1]` during the retry. Sibling ownership preserves `[0]`.

**Required correction and closure.** Carry rejection accounting for unchanged independently blocked calls across the posted retry handoff. Preserve fresh inputs, actual argument changes and retirement. Regress the nested `corrected` case in both setter orders, requiring latest central, parent status, effects `[0,1]` and `[0,2]`, exactly one missing-route error and one status error after further drains. Check the blocked additional-menu variant for absent menu and unchanged effect.

## 2. Invariant analysis

The original strict shared rejection preserved both originals and suppressed rejected effects. The corrected exchange survived clean intermediate calls and keyword forms of equivalent arguments. Simultaneous genuine parent and child successors remained eligible in the independent-action case.

Priority checks preserved ordinary-host capacity, deterministic ties, negative priorities, fallback, hidden state, disposal and missing-route diagnostics. The priority exchange delivered latest central and the first bar in both modes. Transactional delivered the accepted hidden contributor's intermediate effect, consistent with the experiment's stated lifecycle.

## 3. Risks and next action

Return P2-33 for operator disposition at the remediation limit. The six historical release blockers remain separate from this focused verdict. No production priority or fresh performance acceptance follows.
