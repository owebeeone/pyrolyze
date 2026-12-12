# TransactionalMountRecovery — CODE-AXIS REVIEW

**Review object:** Pyrolyze `f74fa2df9b4ff04494d6391b93366c63b12c7fd5`, drafts `dev-docs/TransactionalMountRecovery.md` and `AuthoredContainerMountCollections.md`.

**Baseline:** Core `cf536d6a4daefc42e7c59fcc8fbcc4f9521df133`, correction since `4c99ee820d6841ebb2fb8c1a44da2f13065776ee`. Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read pinned worktrees and committed diffs.

**Date:** 12 December 2026, Australia/Sydney.

**Axis:** Code, ownership, call paths and compatibility. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks the requested correction. Priority experiment **GO**. Broader release **NO-GO**.

---

## Prior-finding closure table

Replacement reviewer replayed the originals in both setter or declaration orders.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Code P2-9 | Unchanged | Direct publishes left through clean helper with invalid or absent successor. | Open |
| Code P2-10 | Unchanged | Both modes publish row-one competitor in either adjacent position. | Open |
| Code P2-11 | Unchanged | Direct reports only first missing slot. | Open |
| State P2-25 | Unchanged | Direct retries central alone and retains originals. | Open |
| State P2-26 | Corrected | Latest central, parent status, accepted effects and two errors. | Original closed |
| State P2-27 | Unchanged | Direct repeats both errors without successor. | Open |
| State P2-28 | Unchanged | Both modes publish provider-driven competitor. | Open |
| Code P2-12 | Separate writers | Three actions, both child effects, one error. | Original closed |
| Code P2-13 | Separate action | Both exchange variants deliver expected effects and diagnostics. | Original closed |
| State P2-29 | Retain child | Parent action succeeds while menu stays blocked. | Original closed |
| State P2-30 | Separate retry | Incumbent survives, two distinct errors, child `[0,2]`. | Original closed |

## Changed-range analysis

Attempt-local retention replaces pairwise projections and depth sorting. Completion drops the temporary host payload. Tests and documentation match the plan. P2-14 continues the existing placement attribution problem. No new architectural root cause identified.

## 0. Evidence base

All four pins matched with clean porcelain at entry and exit. Read requirements scenarios 6 and 10, candidate membership, recovery amendment, checkpoint, third plan, historical and prior reports, correction plan and drafts. Inspected `context_base.py:395–523`, `render_attempt.py:40–76`, `render_context.py:359–667`, `render_completion.py:1160–1246`, compiler `rewrite.py:1625–1641` and both diffs. Offscreen pytest passed 81 tests. All four priority recovery commands passed. Additional transformed-source probes drained 30 event passes.

## Problem, requirement provenance, and scope

The operator requires valid independent delivery, loud missing names and latest valid layouts. Recovery amendment “Decide what succeeds together” assigns separation to core. Transactional changes, regressions and isolated experimentation fit authorization. Direct, compiler, adapters, Grip and infrastructure remain references. No external prerequisite emerged.

## 1. Findings

### [P2-14] Dirty expressions bypass retention despite equal argument values

`context_base.py:407–411,488–523`, `render_context.py:628–632,657–666`. Compiler `rewrite.py:1625–1641` short-circuits `slot_needs_execution` on argument dirt. The ensuing component invocation bypasses recovery retention.

In `test_authored_rejection_groups.py:224–275`, use `actions`. Change the signature to `child(control, urgent)`, pass `active == 2`, and emit `CQAction("urgent" if urgent else "child action")`. Invalidate the menu and activate all three writers. Both orders retain only `"action"` and both child effects stay `[0]`. Tracing confirmed accepted and proposed `urgent` were both `False`. Literal `False` passes.

Honor retention at resolved invocation for equivalent calls while preserving genuine input changes. A fixture-specific in-memory retain restored all three actions. Regress both orders, both child effects `[0,1]`, parent `[0]` and one menu error. Repeat `retry-child`, where the same substitution reports `third-slot` twice and loses the status diagnostic.

## 2. Invariant analysis

Both modes displayed all four example labels and rejected losing `priority=False` and `priority=-1, other=1`. Ordinary capacity, zero defaults, tie order, hidden state, fallback and disposal held. No production priority surface changed.

## 3. Risks and next action

Return P2-14 for focused Transactional correction and replay. Keep the six historical release blockers separate.
