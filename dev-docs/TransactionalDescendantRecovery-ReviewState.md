# TransactionalDescendantRecovery — STATE-AXIS REVIEW

**Review object:** Pyrolyze `5d5aa980c0e066ad607e61d9f71a96e1ca23bee5`, draft `dev-docs/TransactionalDescendantRecovery.md`.

**Baseline:** Core `a5eb97d057dcf0f7111bb09dae55ebee9cf59e7e`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diff and pinned worktrees.

**Date:** 12 December 2026, Sydney.

**Axis:** State, rollback and retry delivery. Independent, adversarial, read-only. Nothing here relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks.

---

## Prior-finding closure table

Fresh reviewer. Replayed posted and synchronous drains.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Code P2-25 | Link owners | Middle setter | Closed |
| State P2-43 | Same | Appended, both directions | Closed |
| Code P2-26 | Protect waiter | Five errors | Original closed |
| State P2-44 | Preserve replacement | Survives repair | Closed |
| Code P2-27 | Allow free slot | Bar installed | Closed |
| State P2-45 | Allow action | Retained action preserved | Closed |
| Code P2-28 | Protect owner | 16 variants | Original closed |
| Code P2-29 | Preserve descendant | Removal and replacement | Closed |
| State P2-46 | Preserve handoff | Both effects once | Closed |

## Changed-range analysis

Recovery attributes shared roots to the deepest admitted render. P2-47 extends this local occupancy error. **No new architectural root cause identified.**

## 0. Evidence base

Clean pins matched at entry and exit. Read draft, wrapper reports, requirements scenario 6 and `render_completion.py:1186–1324`. Offscreen pytest passed 169 focused and 32 native cases. In-memory runs passed 169 focused, 60 earlier Transactional and 129 reversed-boolean cases per drain.

## Problem, requirement provenance, and scope

The operator authorized descendant recovery, regressions, commit and review. Transactional core owns independent successes and accurate diagnostics under `dev-docs/AuthoredContainerMountRecoveryDesign.md:67–106`. Runtime, tests and records fit scope. Qt, Tk and Grip remain references. No dependency change is needed.

## 1. Findings

### [P2-47] Effect-only descendants conceal occupied slots

`src/pyrolyze/runtime/context_state_lcm/render_context.py:678–692` excludes a queued child’s bar even when only its parent can withdraw it.

In `tests/test_authored_rejection_groups.py:484–490,538–539,602–603,656–661`, extract the original bar into a child with `use_state(False)` driving only an effect. Queue its `True` setter at index 1. Repeat under `plain` instead of `owner`.

All 32 variants per drain produce a sixth `status_bar` capacity diagnostic despite successful replacement. Baseline produces five.

Preserve rollback occupancy unless the descendant independently changes that slot. Regress both owners, five diagnostics and single effects through repair.

## 2. Invariant analysis

Deferring that decision until discovery identified actual changed roles passed all 32 probes and 169 controls per drain in memory.

## 3. Risks and next action

Correct P2-47 locally and repeat focused review.
