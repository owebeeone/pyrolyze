# KeyedCapture — CODE-AXIS REVIEW

**Review object:** PyRolyze `2b3e39b..d17987c`, DRAFT `docs/concepts/how-it-works.md:236–242`  
**Baseline:** `grip-pyrolyze-wz` `65d099daee027ee13dd4454574d8186ea0e56b17`, `pyrolyze` `d17987cfdfae242c8a0358087488cadd8324a598`  
**Date:** 2026-12-27  
**Axis:** Compiler semantics and compatibility. Independent, adversarial, read-only. The parallel review was unseen. Filed verbatim by the lane owner.

**Verdict: NO-GO** — One P2 blocks. I pre-commit to GO on resolving P2-1 as specified.

## 0. Evidence base

`git rev-parse HEAD` confirmed both revisions before and after. Both statuses clean. Read workspace/member AGENTS, GWZ guidance, review-loop instructions, full member diff and `rewrite.py:640–690,982–1130,2381–2451`. Ran inline Python `-B` probes through `load_transformed_namespace`, `RenderContext` and `dirtyof()`.

## Problem, requirement provenance, and scope

User requires keyed callbacks to retain each row while preserving ordinary closure semantics and signatures. The creation-time factory fixes repeated final-row values locally within authorized compiler/tests/docs. No dependency or infrastructure change required.

## 1. Findings

### [P2-1] Nested definitions inherit unrelated keyed bindings

`rewrite.py:982–1020` traverses nested definitions without masking their local bindings. Inside a keyed `item` loop, execute:

```python
def local(item):
    f = lambda: item
    item = "changed"
    return f
rows.append(local("original"))
```

After rendering two rows, both callbacks returned `"original"` instead of `"changed"`. Removing the parameter and calling `local()` caused `UnboundLocalError` during rendering. The compiler prematurely reads unrelated locals. Respect definition scopes, including parameters and local assignments, while evaluating headers in their enclosing scope. Add both regressions plus a genuine free keyed reference.

## 2. Invariant analysis

Direct callbacks returned A,B. Comprehension shadowing alongside an outer reference returned `(A,[2]), (B,[2])`. Deferred generators produced B,B when first iterated after rendering, consistent with callback creation time.

## 3. Risks and next action

Repair nested scope handling and rerun the counterexamples alongside existing signature and reorder gates.
