# KeyedCapture — CODE-AXIS REVIEW

**Review object:** `74fa6b9..8054e97`, DRAFT `docs/concepts/how-it-works.md:236–242`  
**Baseline:** GWZ `5dd9bf4fa54261d8d9806e3e8bff6eab88ff080b`, PyRolyze `8054e970b9591fb8e437ff7057728f3bff6406d1`  
**Date:** 2026-12-27  
**Axis:** Compiler compatibility. Independent, adversarial, read-only, peer-blind. Filed verbatim by lane owner.

**Verdict: GO** — No open findings.

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
|---|---|---|---|
| P2-1 | Complete pattern binding detection | Parameter, assigned local and pattern probes each returned `"changed"` twice | Closed |

## Changed-range analysis

`rewrite.py:2464–2478` handles `MatchAs`, `MatchStar` and `MatchMapping` names. Combined regression exercises all three. No new architecture.

## 0. Evidence base

Verified both revisions before and after. Read remediation plan 2 and compiler/test diff. Inline Python `-B` transformed render probes and `test_keyed_callback_pattern_scope` passed.

## Problem, requirement provenance, and scope

User requires keyed capture preserving unrelated late binding. Compiler-local binder correction directly resolves premature reads within authorized scope.

## 2. Invariant analysis

Genuine free row references still returned A,B. Nested shadowed variables retained ordinary Python closure behavior.

## 3. Risks and next action

No remaining Code blockers. Merge verdicts.
