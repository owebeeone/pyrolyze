# TransactionalRetryHandoff — STATE-AXIS REVIEW

**Review object:** Pyrolyze `31ba9b7a434f06c634bb155de5d091c330ccbab5`, draft `dev-docs/TransactionalRetryHandoff.md`.

**Baseline:** Core `6100f9482ccfc53e5184c8910e0c3923a7c4a3d6`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`. Read committed diffs and pinned worktrees.

**Date:** 12 December 2026, Australia/Sydney.

**Axis:** State, rejection lifetime, placement and publication. Independent, adversarial, read-only replacement review. Nothing here relies on the parallel axis. Filed verbatim by the lane owner.

**Verdict: NO-GO** — two P2 findings block.

---

## Prior-finding closure table

Replacement reviewer replayed the original cases in both orders.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| State P2-33 | Preserve nested rejection | Both child positions, latest central, parent status, correct effects and diagnostics | Closed |
| Code P2-15 | Match pending bindings | Three actions and distinct retry errors | Closed |
| State P2-34 | Preserve across visits | Ticker succeeds without revival | Closed |
| State P2-35 | Recognize native methods | Receiver rollback and replacement pass | Closed |
| Code P2-16 | Same correction | Fresh `list.clear` passes both variants | Closed |
| State P2-36 | Reconsider freed capacity | Local exchanges and wrapped children recover with one cleanup | Original closed |
| Code P2-17 | Same correction | External exchanges pass | Original closed |
| Code P2-18 | Compare method identity | Both reflected equality replacements dispatch | Closed |

## Changed-range analysis

Since `1fea882`, method identity and capacity reconsideration changed alongside tests and records. Both findings concern the new completion path within the existing placement decision. **No new architectural root cause identified.**

## 0. Evidence base

Pins and clean statuses matched at entry and exit. Read instructions, review-loop, developer index, requirements scenarios 6 and 10, recovery amendment, checkpoint, originating reports, both plans and prior reviews.

Inspected `src/pyrolyze/runtime/context_state_lcm/` including `render_context.py:328–691,817–879`, `render_completion.py:469–495,1166–1312,1807–1850` and both changed call/handler modules. Offscreen pytest passed 109 rejection/revision cases and 24 native exchanges. Additional in-memory Qt probes follow.

## Problem, requirement provenance, and scope

The operator authorized both recovery fixes, regression tests, commit and review. “Decide what succeeds together” requires transitive placement decisions and validation before publication. Transactional core owns both. Runtime, tests and records fit scope. Local controls required no changes to Qt, Tk, Grip or infrastructure.

## 1. Findings

### [P2-37] Capacity reconsideration stops after one dependency

`render_completion.py:1184–1217` computes freed roles once. In the native exchange fixture, let an authored panel emit an action plus central, A emit status and B emit menu. Separately request A→central and B→status, draining each rejection in either order. Change the panel from central to menu.

A frees status during reconsideration, but B remains suppressed. Both orders report `menu_bar` and retain the original layout through another drain. Submitting all moves together or repeating reconsideration once in memory succeeds.

Recompute freed roles until no additional eligible child remains, admitting each once. Regress both orders requiring A central, B status, panel menu and both effects once.

### [P2-38] Reconsidered children can bypass validation

`render_completion.py:484–485,1215–1217,1272–1277`. Use a single-root authored panel switching from label to action. Under a clean wrapper, separately reject status and menu children each requesting central. Switch the panel to action.

Both orders run both child effects `[False, True]` with `_authored_mount_plans` empty. `root.reconcile()` then raises duplicate `central_widget` repeatedly. Registering the affected host through `note_authored_mount_plan` in memory rejects before either effect.

Ensure every reconsidered host receives final validation. Regress both orders requiring one combined rejection, retained widgets, unchanged effects and successful reconciliation.

## 2. Invariant analysis

During error reporting, fresh revisions and changed arguments delivered the new action. Retirement prevented old setters from advancing effects. Occupant replacement correctly preserved suppression.

## 3. Risks and next action

Return P2-37 and P2-38 for disposition at the remediation limit. Historical release findings remain separate.
