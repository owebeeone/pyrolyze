# KeyedCapture — CONSISTENCY-AXIS REVIEW 2

**Review object:** `d17987c..74fa6b9`, DRAFT `docs/concepts/how-it-works.md:236–242`  
**Baseline:** GWZ `432c5e1cc9e96b8ed7c71d91b9f4c7eb43155a75`, PyRolyze `74fa6b976c33c8dafe0afdeb38fbdcf6bacf9201`  
**Date:** 2026-12-27  
**Axis:** Consistency and Surface. Independent, adversarial, read-only, peer blind. Filed verbatim by lane owner.

**Verdict: GO** — zero blocking findings.

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
|---|---|---|---|
| P2-1 | Mask nested bindings | Original `factory(item)` probe now returns `['after', 'after']` | Closed |

## Changed-range analysis

`rewrite.py:988–1020` separates enclosing defaults from nested parameters, globals and local bindings. Structural regressions, typed golden and review records match `dev-docs/KeyedCapture-RemPlan.md`.

## 0. Evidence base

Verified clean tuples twice with Git. Read diff, plan and both golden files. Reran original counterexample via Python `-B`, `load_transformed_namespace` and `RenderContext`.

## Problem, requirement provenance, and scope

The user requires per-row capture preserving unrelated late binding and explicitly requested typed golden coverage. Local compiler remediation suffices without new dependencies or client changes.

## 2. Invariant analysis

Generated `phase5_keyed_capture.py:43–47` preserves positional-only event, keyword-only scale default 2, and captures only group when item is shadowed. No new public controls.

## 3. Risks and next action

Shadowed callback still conservatively tracks item dirt. No demonstrated stale result. Proceed with lane verification.
