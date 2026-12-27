# KeyedCapture — CONSISTENCY-AXIS REVIEW

**Review object:** PyRolyze `2b3e39b..d17987c`, DRAFT `docs/concepts/how-it-works.md:228–242`  
**Baseline:** GWZ `65d099daee027ee13dd4454574d8186ea0e56b17`, PyRolyze `d17987cfdfae242c8a0358087488cadd8324a598`  
**Date:** 2026-12-27  
**Axis:** Consistency and Surface. Independent, adversarial, read-only. Peer blind. Filed verbatim by lane owner.

**Verdict: NO-GO** — one P2. I pre-commit to GO on verified resolution of P2-1.

## 0. Evidence base

`git rev-parse HEAD` and `git status --short` verified both clean tuples before and after. Read workspace/member instructions, review template, public guide first, `git diff`, compiler `rewrite.py:585–592,982–1081,2370–2446` and structural tests 15–106. Executed inline Python `-B` probes via `load_transformed_namespace`, `RenderContext`, `dirtyof()`.

## Problem, requirement provenance, and scope

The user requires per-row callbacks without changing unrelated late binding. Creation-time factories address C,C,C without callback-specific APIs or dependency changes. Compiler, tests and guide changes stay authorized. Other components are reference-only.

## 1. Findings

### [P2-1] Nested function shadowing incorrectly freezes unrelated locals

`_KeyedLambdaCapture` at `rewrite.py:982–1081` generically descends into function bodies with outer targets visible, contradicting guide lines 240–242. Inside a compiled keyed `item` loop over A,B, run

```python
def factory(item):
    f = lambda: item
    item = "after"
    return f
rows.append(factory("before"))
```

Invoking after render produced `before,before` instead of `after,after`. Account for nested function parameters, locals and declarations when entering bodies while visiting defaults in enclosing scope. Add this regression alongside a genuinely free loop variable.

## 2. Invariant analysis

Direct callbacks returned A,B. Mixed comprehension shadowing returned `(A,[1,2]),(B,[1,2])`. Tests cover signatures and reordered handler dispatch. Surface requires no new options or lifecycle operations.

## 3. Risks and next action

Runtime-mode parity was not independently executed. Fix P2-1 and rerun the counterexample.
