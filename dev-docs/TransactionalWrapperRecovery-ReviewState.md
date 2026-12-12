# TransactionalWrapperRecovery — STATE-AXIS REVIEW

**Review object:** Pyrolyze `fb3697a7ed6b2ab5c8bac45ca772335809c27324`, draft `dev-docs/TransactionalWrapperRecovery.md`.

**Baseline:** Core `a8cd26271dbe6defa6ac4d4382919390bb24f941`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diff and pinned worktrees.

**Date:** 12 December 2026, Sydney.

**Axis:** State, rollback and retry delivery. Independent, adversarial, read-only. Nothing here relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks.

---

## Prior-finding closure table

Replayed both orders and ownership forms with posted and synchronous drains.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Code P2-25 | Preserve release dependency | Middle setter, five errors and all effects once | Original closed |
| State P2-43 | Same correction | Appended setter, both boolean directions through repair | Original closed |

## Changed-range analysis

Dual attribution enables narrower retries. An existing assignment now drops a necessary dependency. P2-44 extends the same attribution defect. **No new architectural root cause identified.**

## 0. Evidence base

Clean pins matched at entry and exit. Read prior capacity reports, requirements scenario 6 and recovery design lines 67–163. Offscreen pytest passed 72 capacity and 32 native cases. In-memory probes passed 72 synchronous controls and 78 earlier Transactional cases.

## Problem, requirement provenance, and scope

The operator authorized the duplicate diagnostic correction, regressions, commit and review. Transactional core owns joint retry under “Finish every admitted revision.” Runtime, tests and records fit scope. Qt, Tk and Grip remain references. A local repair needs no dependency changes.

## 1. Findings

### [P2-44] Wrapper discovery overwrites its earlier projection claims

In `tests/test_authored_rejection_groups.py:517–521`, before `competitor(control)`, emit `Qt.CQStatusBar(objectName="replacement")` when `value` is true. Run `route-label` and `both-label`.

With gate first, all eight variants per drain deliver plain and withdrawal but leave wrapper `[False]` and replacement absent through menu repair. Reversing setters or restoring baseline attribution delivers both.

Tracing `src/pyrolyze/runtime/context_state_lcm/render_context.py:660–665,726–730,554–560` showed status replacing the wrapper’s central/action claims, isolating it from the successor that frees status.

Union discovered roles with existing claims at line 730. This in-memory correction restored every variant. Regress both orders requiring replacement, wrapper `[False, True]`, both child effects once and one `third-slot` report.

## 2. Invariant analysis

Residual collisions preserved accepted widgets. Reversed projections, nested wrappers and additional wrapper successors passed.

## 3. Risks and next action

Correct P2-44 and repeat focused review. Wider release findings remain separate.
