# PlacementConflictDesign — SAFETY-AXIS REVIEW 2

**Review object:** Draft `dev-docs/PlacementConflictDesign.md` at `c9b17e9c954265246e49fbc65de7faad714a6d22`.

**Baseline:** Core `6cc5f0e397f29509735fc304b8f65bd3a2acc45e`, previous draft `07c271e9c0dd8544c41b859b856150e94b61e394`, Qt `ab1a870327d6d11b474c54d5529a31ac83210598`, Tk `59b078b7f8d2d9309490b2d38894cf2f7c0b963c`, Grip `c09765e1df7ae6ac168c51bbedd87c6000a20c57`.

**Date:** 12 December 2026.

**Axis:** Safety, retry interleavings and stranded diagnostics. Independent, adversarial, read-only. Filed verbatim by the lane owner.

**Verdict: GO** — no open findings. Design approval for prototyping only.

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected draft | Status |
| --- | --- | --- | --- |
| P2-1 | Separate awakened waiter contributions from aggregate grouping | Retraced both supersession outcomes against lines 39–55 and 69–80 | Closed at design level |

## Changed-range analysis

The amendment specifies attribution before rollback using staged roots and admitted waiter revisions. It permits inspection of disputed groups with waiters while excluding full-tree traversal and repeated component execution. No new architectural root cause identified.

## 0. Evidence base

`git rev-parse` verified all pins at entry and exit. Core status stayed clean. Inspected `PlacementConflictDesign-RemPlan.md`, the committed design diff and `src/pyrolyze/runtime/context_state_lcm/render_completion.py:1200–1229` and `render_context.py:794–846`. Static review only.

## Problem, requirement provenance, and scope

The operator authorized simpler deterministic recovery, a Transactional prototype and 96 replays, followed conditionally by Direct extension and benchmarking. Existing waiter admission records support localized attribution. Aggregate diffs alone cannot distinguish the releaser from the waiter. Workspace and member scope remains satisfied. Core, tests and notes are authorized. Dependencies remain references. No infrastructure change is necessary.

## 2. Invariant analysis

When A releases menu, B adds menu and status, and C replaces status, B and C own the dispute. A retains retry participation. If another route prevents validation, superseding A preserves one outstanding status diagnostic. Superseding B settles the old dispute. Both delivery paths have explicit regression obligations.

## 3. Risks and next action

Prototype the amendment. Check that immediate reporting under obscured attribution preserves valid-withdrawal and duplicate-suppression expectations. Historical findings and equivalent advertisement remain separate.
