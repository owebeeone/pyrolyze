# ImproveErrorMessagesProposal — Consistency-AXIS REVIEW 2

**Review object:** `dev-docs/ImproveErrorMessagesProposal.md`, revised draft  
**Baseline:** `pyrolyze` at `736e8c95dcb21200a64309be947139c30b9fb13c`, clean at entry and exit  
**Date:** 2026-12-12  
**Axis:** Independent, peer-blind, read-only consistency and usability re-review.

**Verdict: GO** — all three blockers closed. One nonblocking P3 remains.

## 0. Evidence base

Read the proposal diff from `2735494`, remediation plan and recorded probes. Verified unchanged source, tests and public docs. Rechecked `detect.py` lines 443–486 and `rewrite.py` lines 666–688, 1129–1211, 1470–1507, 1700–1714, 2460–2468 and 2631–2632 against read-only Python AST inspection.

## Problem, requirement provenance, and scope

The user requested reliable diagnostic recommendations for people and LLMs. Documentation corrections suffice. Compiler implementation, dependencies and release remain outside scope.

## 1. Prior-finding closure

| Finding | Result | Evidence |
|---|---|---|
| P2-1 | Closed | §2 preserves `TYPE_CHECKING`, fallback blocks and guard prerequisites even when the optional dependency is absent. |
| P2-2 | Closed | §6 keeps `expensive()` conditional, covers both emission paths and identifies mixed walrus/comprehension cases. |
| P2-3 | Closed | §7 distinguishes empty-tuple diagnostics from uncoded attribute, subscript and list failures. Normalization remains separate. |

### [P3-1] The example needs an assignment context

Lines 75–76 show `enabled and use_state(n := next(it))`. As a standalone statement this parses as `Expr(BoolOp)` and bypasses the diagnostic. Readers attempting reproduction can miss the error. Prefix the example with `result =` and verify that the assignment reaches `SLOT-EXPR-FORM`.

## 2. Invariant analysis

The revised helper, loop-exhaustion and native-call guidance agrees with existing compiler boundaries.

## 3. Risks and next action

Accept the recommendation with the example clarification. LLM repair success remains unmeasured.
