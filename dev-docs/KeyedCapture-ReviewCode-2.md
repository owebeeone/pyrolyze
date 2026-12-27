# KeyedCapture — CODE-AXIS REVIEW

**Review object:** `d17987c..74fa6b9`, DRAFT `docs/concepts/how-it-works.md:236–242`  
**Baseline:** GWZ `432c5e1cc9e96b8ed7c71d91b9f4c7eb43155a75`, PyRolyze `74fa6b976c33c8dafe0afdeb38fbdcf6bacf9201`  
**Date:** 2026-12-27  
**Axis:** Compiler compatibility. Independent, adversarial, read-only, peer-blind. Filed verbatim by lane owner.

**Verdict: NO-GO** — One P2 remains.

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
|---|---|---|---|
| P2-1 | Mask function locals | Both original probes returned `changed` twice. Pattern variant fails. | Partial |

## Changed-range analysis

Function masking, binder metadata, regression tests, requested typed golden and review records match remediation scope. Same architectural cause.

## 0. Evidence base

Verified both revisions before/after. Read remediation plan and `git diff`. Ran Python `-B` transformed render probes.

## Problem, requirement provenance, and scope

User requires row capture preserving unrelated late binding. Compiler-local correction suffices.

## 1. Findings

### [P2-1] Pattern captures escape local detection

`rewrite.py:997–1010,2402–2475` misses string-valued pattern binders. Inside keyed `item`, `rows.append(local())` fails during rendering:

```python
def local():
    f = lambda: item
    match "changed":
        case item: pass
    return f
```

Premature `UnboundLocalError` violates shadowing. Collect `MatchAs.name`, `MatchStar.name`, `MatchMapping.rest`. Assert callbacks return `"changed"`.

## 2. Invariant analysis

Free references returned A,B. Golden preserves `(event, /, *, scale=2)` and captures only `group` for shadowed `item`.

## 3. Risks and next action

Complete binder coverage and rerun probes.
