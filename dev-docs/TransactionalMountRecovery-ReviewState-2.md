# TransactionalMountRecovery — STATE-AXIS REVIEW

**Review object:** Pyrolyze `f74fa2df9b4ff04494d6391b93366c63b12c7fd5`, drafts `dev-docs/TransactionalMountRecovery.md` and `AuthoredContainerMountCollections.md`.

**Baseline:** Core `cf536d6a4daefc42e7c59fcc8fbcc4f9521df133`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read pinned worktrees and committed diffs.

**Date:** 12 December 2026, Australia/Sydney.

**Axis:** State, ownership, rollback, scheduling and effects. Independent, adversarial, read-only replacement review. Nothing here relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — two P2 findings block the Transactional correction. Priority feasibility experiment **GO**. Broader release **NO-GO**.

---

## Prior-finding closure table

Replacement reviewer replayed the original State cases in both setter orders.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| State P2-25 | Direct unchanged | Additional central conflict, originals retained | Open |
| State P2-26 | Preserve shared writers | Latest central, parent status, effects `[0,1]`, `[0,2]`, two diagnostics | Original closed |
| State P2-27 | Direct unchanged | Both diagnostics repeat without successor | Open |
| State P2-28 | Provider attribution unchanged | Both modes publish competitor in either position, independent menu succeeds | Open |
| State P2-29 | Retain blocked child | Parent action and effect succeed, child remains `[0]` | Original closed |
| State P2-30 | Separate retry claims | Incumbent retained, child `[0,2]`, two distinct diagnostics | Original closed |
| Code P2-12 | Separate action writers | Three actions and both child effects | Original closed |
| Code P2-13 | Separate exchange and action | Both exchange variants deliver all valid work | Original closed |

## Changed-range analysis

Since `4c99ee8`, an attempt-local predicate replaces projection comparison and depth ordering. Both findings continue established attribution and scheduler ownership failures. No new architectural root cause identified.

## 0. Evidence base

All four pins matched with clean porcelain at entry and exit. Read workspace/member rules, review-loop, requirements compatibility, design candidate membership, recovery amendment lines 30–197, checkpoints, plans, prior reports and drafts. Inspected the full delta, `render_context.py:350–692`, `render_completion.py:1157–1246`, `authored_mounts.py:296–525` and call paths below. Offscreen pytest passed 81 tests across rejection groups and mount revisions. All four priority recovery runs passed. Additional transformed probes traced both orders through 30 event passes.

## Problem, requirement provenance, and scope

The operator requires valid independent updates, loud missing routes and latest valid layouts. Recovery amendment lines 67–95 and 137–163 assign separation and retry to core. Existing Qt calls suffice. Local Transactional fixes and tests fit authorization. Direct, compiler, adapters, Grip and infrastructure remain references. No external prerequisite emerged.

## 1. Findings

### [P2-31] Dirty expressions bypass retention despite equal inputs

`context_base.py:395–411,511–523`. In `child-only`, change the child signature to `(control, highlighted)`, pass `active == 2`, and name its status `"selected" if highlighted else "child"`. Run unchanged requests. Both argument values are `False`. The guard in `rewrite.py:1625–1641` bypasses retention. Tracing shows the parent claiming status alongside menu and central. No child status or effect survives. Literal `False` succeeds. Check actual accepted inputs at Transactional invocation before consuming independent work. Regress both orders with original central, child status, child `[0,1]` and one missing-route error.

### [P2-32] An independent parent successor revives a rejected child

In `blocked-child`, insert `if active == 1: update(2)` before `with panel(active)`. Run unchanged requests. `render_context.py:504–541,626–632` suppresses scheduling the rejected child but limits retention to recovery. Tracing shows parent revision three executing unchanged child revision two. Its menu appears and effect reaches `[0,1]` despite the unresolved conflict. Sibling ownership preserves `[0]`. Carry rejection accounting through deferred parent work. Regress both orders requiring final parent phase two, extra action, no menu, child `[0]` and one diagnostic.

## 2. Invariant analysis

Strict shared rejection preserved both originals. Priority maintained tie order, fallback, disposal and missing-route diagnostics.

## 3. Risks and next action

Return both variants for disposition. Keep the six historical release blockers separate. No production priority or performance acceptance follows.
