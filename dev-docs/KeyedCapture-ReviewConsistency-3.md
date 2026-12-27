# KeyedCapture — CONSISTENCY-AXIS REVIEW 3

**Review object:** `74fa6b9..8054e97`, DRAFT `docs/concepts/how-it-works.md:236–242`  
**Baseline:** GWZ `5dd9bf4fa54261d8d9806e3e8bff6eab88ff080b`, PyRolyze `8054e970b9591fb8e437ff7057728f3bff6406d1`  
**Date:** 2026-12-27  
**Axis:** Consistency and Surface. Independent, adversarial, read-only, peer blind. Filed verbatim by lane owner.

**Verdict: GO** — zero findings.

## Prior-finding closure table

| ID | Disposition | Verified | Status |
|---|---|---|---|
| P2-1 | Preserve nested shadowing | Original factory returned `['after', 'after']` | Closed |

## Changed-range analysis

`rewrite.py:2464–2478` recognizes `MatchAs`, `MatchStar` and `MatchMapping` bindings. Regression and records match `dev-docs/KeyedCapture-RemPlan-2.md`.

## 0. Evidence base

Verified both clean Git tuples twice. Read diff and plan. Executed both probes via Python `-B`, `load_transformed_namespace` and `RenderContext`.

## Problem, requirement provenance, and scope

User-required lexical shadowing justifies the localized compiler correction. No dependency or public API expansion.

## 2. Invariant analysis

Pattern callback returned `('changed', [3], {'other': 4})`, confirming all three local bindings survive deferred invocation.

## 3. Risks and next action

Full-suite verification remains with lane owner. Proceed to acceptance.
