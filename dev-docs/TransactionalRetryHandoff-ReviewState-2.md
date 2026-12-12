# TransactionalRetryHandoff — STATE-AXIS REVIEW

**Review object:** Pyrolyze `1fea882f07c0ed6671e33ce5ecac219ec4363242`, draft `dev-docs/TransactionalRetryHandoff.md`.

**Baseline:** Core `6100f9482ccfc53e5184c8910e0c3923a7c4a3d6`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diffs and pinned worktrees.

**Date:** 12 December 2026, Australia/Sydney.

**Axis:** State, revision lifetime, rollback and recovery. Independent, adversarial, read-only replacement review. Nothing here relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks.

---

## Prior-finding closure table

Replacement reviewer replayed the original counterexamples in both setter orders.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| State P2-33 | Retain nested rejections | Latest central, parent status, correct effects and two errors in either child position. Blocked menu absent. | Original closed |
| Code P2-15 | Compare resolved handlers | Three actions, independent effects and distinct retry errors. | Closed |
| State P2-34 | Retain across later visits | Ticker `[0,1]`, no revival, fresh input succeeds. | Original closed |
| State P2-35, Code P2-16 | Recognize native methods | Fresh `list.clear` passes both variants. Rollback preserves first receiver, acceptance selects second. | Closed |

## Changed-range analysis

Since `ea4494a`, core replaces the root handoff with a child revision marker and extends callback comparison. Tests and records follow the merged plan. P2-36 extends the existing rejection-lifetime problem. **No new architectural root cause identified.**

## 0. Evidence base

All pins and clean statuses verified at entry and exit. Read workspace and member rules, review-loop, developer index, requirements scenarios 6 and 10, recovery amendment lines 30–197, previous checkpoint and both final reports.

Offscreen pytest passed all 105 tests in `tests/test_authored_rejection_groups.py` and `tests/test_authored_mount_revisions.py`. In `tests/test_authored_container_native_boundaries.py`, `-k 'authored_exchange_applies_complete_native_roles and transactional'` yielded six passes and two failures.

## Problem, requirement provenance, and scope

The operator authorized correcting lost independent work and repeated failures. Requirements scenario 6 requires later valid recovery. The amendment assigns joint placement decisions to Transactional core. Core runtime, tests and records fit authorization. Qt, Tk and Grip remain references. In-memory controls establish a local cause without infrastructure changes.

## 1. Findings

### [P2-36] Child suppression ignores a changed competing placement

`src/pyrolyze/runtime/context_state_lcm/render_context.py:517–522,569–575,813–818` and `component_call_slot_context.py:171–191`.

In `tests/test_authored_container_native_boundaries.py:111–230`, select external input and application ownership. A late store update moves `plain` toward occupied central and correctly fails. Closing the gate then frees central and restores the old status. Core skips `plain` because its requested and rejected revisions remain 3, handled 2. Its retained status collides with the restored status. Both orders raise `status_bar` and leave `panel`, `status` and lifetime `["mount"]`.

Disabling the marker check in memory restores both exchanges. With local state, requesting `plain(False)` alone before closing the gate reproduces the failure under both ownership forms and orders.

Reconsider the outstanding child when a competing placement changes its proposal. Preserve suppression on unrelated visits. Regress both sequences requiring `plain`, `old`, one cleanup and no second failure.

## 2. Invariant analysis

During error reporting, fresh child revisions and changed arguments delivered the additional action. Removal and root closure prevented old setters from advancing effects. Nested native handlers survived unrelated ticker updates.

## 3. Risks and next action

Correct P2-36 and rerun the combined recovery and exchange gates. Broader release findings remain separate.
