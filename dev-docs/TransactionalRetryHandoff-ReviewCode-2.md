# TransactionalRetryHandoff — CODE-AXIS REVIEW

**Review object:** Pyrolyze `1fea882f07c0ed6671e33ce5ecac219ec4363242`, DRAFT `dev-docs/TransactionalRetryHandoff.md`.

**Baseline:** Core `6100f9482ccfc53e5184c8910e0c3923a7c4a3d6`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diffs and pinned worktrees.

**Date:** 12 December 2026, Australia/Sydney.

**Axis:** Code, ownership, call paths and compatibility. Independent, adversarial, read-only replacement review. Nothing here relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — two P2 findings block.

---

## Prior-finding closure table

Replacement reviewer replayed the original cases in both setter orders.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Code P2-15 | Match unchanged bindings | Three actions, both child effects and distinct retry errors | Original closed |
| State P2-33 | Preserve nested failures | Latest central, parent status, expected effects and diagnostics | Original closed |
| Code P2-16 | Recognize built-in methods | Fresh `events.clear` passes actions, retry and both nested positions | Closed |
| State P2-35 | Same callback correction | Receiver replacement and rollback dispatch correctly | Closed |
| State P2-34 | Retain rejected revision | Independent ticker succeeds, menu awaits fresh input | Original closed |

## Changed-range analysis

Since `ea4494a`, native method matching and child-owned suppression replace callback identity fallback and one-drain accounting. Both findings extend existing equivalence and retry ownership problems. **No new architectural root cause identified.**

## 0. Evidence base

Verified clean pins at entry and exit. Read workspace and member rules, review-loop, developer index, requirements scenarios 6 and 10, recovery design lines 30–197, checkpoint, originating reports, merged plan and diffs.

Offscreen pytest passed 105 tests in `tests/test_authored_rejection_groups.py` and `tests/test_authored_mount_revisions.py`. The Transactional `authored_exchange_applies_complete_native_roles` selection passed six and failed two. In-memory Qt probes follow.

## Problem, requirement provenance, and scope

The operator requested both recovery fixes, regressions, commit and review. The recovery amendment requires independent delivery and valid subsequent exchanges. Transactional core owns both decisions. Local controls demonstrate feasible corrections within runtime, tests and records. Qt, Tk and Grip remain references. No external prerequisite emerged.

## 1. Findings

### [P2-17] Suppression ignores a changed enclosing placement

`src/pyrolyze/runtime/context_state_lcm/component_call_slot_context.py:171–191` and `render_context.py:518–522,813–818` suppress unchanged arguments even when the parent changes the conflicting placement.

Run `tests/test_authored_container_native_boundaries.py:111–235` with `external=True`, `retained_owner=False`. After the expected central rejection, closing the gate frees central and restores the old status. Both orders suppress `plain` at requested/rejected revision 3, handled 2. Its retained status collides with the restored status. Disabling this predicate in memory passes both orders.

Reconsider affected children when enclosing placement dependencies change. Require all eight exchanges and both unrelated ticker controls to pass.

### [P2-18] Python method comparison invokes arbitrary replacement equality

`event_handler_slot_context.py:132–133` compares a method-key tuple directly with an incoming callable. Reflected equality can swallow a genuine dirty replacement.

In `tests/test_authored_rejection_groups.py:278–401`, give `additional` a handler and emit a connected action alongside its blocked menu. Pass `replacement if ticker else first.click`. A callable whose `__eq__` returns `isinstance(other, tuple)` leaves effects `[0]` after ticking. Reading `other.active` instead produces a tuple attribute error. Both orders reproduce. Forcing changed-input staging for this dirty replacement delivers the menu and new callback.

Compare recognized Python methods by receiver and function identity. Regress both callable variants with successful dispatch and unchanged diagnostics.

## 2. Invariant analysis

Slot ownership precedes comparison. Fresh method wrappers passed both action and retry probes. Ordinary receiver changes preserved rollback. Revision equality alone cannot establish unchanged placement dependencies.

## 3. Risks and next action

Return P2-17 and P2-18 for joint correction and focused review. Historical release blockers and the advertisement deferral remain separate.
