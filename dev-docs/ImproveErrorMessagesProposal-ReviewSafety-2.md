# ImproveErrorMessagesProposal — SAFETY-AXIS RE-REVIEW

**Review object:** `dev-docs/ImproveErrorMessagesProposal.md`, revised draft  
**Baseline:** Pyrolyze `736e8c95dcb21200a64309be947139c30b9fb13c`  
**Date:** 2026-12-12  
**Axis:** Safe repairs and recovery. Independent, adversarial, read-only.

**Verdict: GO** — all four prior findings closed. No new blocker or architectural root.

## 0. Evidence base

`git rev-parse HEAD` and `git status --short` confirmed the clean tuple at entry and exit. Examined the proposal diff from `2735494`, the remediation plan and its recorded probes. Rechecked compiler detection, lowering and hook context requirements against unchanged source. No tests executed during this review.

## Problem, requirement provenance, and scope

The user seeks actionable diagnostics for people and LLMs. Repairs must preserve authored behavior. Local documentation corrections suffice. Compiler, dependencies and release remain outside implementation scope.

## 1. Prior-finding closure

| Finding | Result | Original counterexample revisited |
| --- | --- | --- |
| P2-1 | Closed | §§1, 5 keep `use_state` and child calls inside compiled components while extracting ordinary computation. |
| P2-2 | Closed | §2 preserves the optional import’s entire guard, prerequisites and fallback when the package is absent. |
| P2-3 | Closed | §5 distinguishes empty and nonempty exhaustion from early `break` without relying on generator truthiness. |
| P2-4 | Closed | §6 places `next(it)` inside the original guard, consuming zero items when disabled and one when enabled. |

## 2. Invariant analysis

§7 accurately separates uncoded target exceptions from the empty-tuple diagnostic. §8 confines the native-call check to double calls. Neither correction introduces a compiler prerequisite.

## 3. Risks and next action

Accept the revised recommendation. Future implementation should exercise iterator emptiness across retained keyed-loop renders and measure whether users and LLMs complete repairs successfully.
