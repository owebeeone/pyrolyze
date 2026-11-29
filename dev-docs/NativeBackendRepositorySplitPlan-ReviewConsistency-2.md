# Pyrolyze native backend repository split — Consistency-axis re-review

**Review object:** `/tmp/pyro-review.4kfMcs/plan-r2.md`, SHA-256 `437dc143316286a3f6f3c78d515e56f97e251c54c9285c065f4fd6273b54e55b`  
**Baseline:** Pyrolyze `10f03b703c361c2de9a57a00f8f0fecd079e1bcb`  
**Date:** 2026-11-30, Australia/Sydney  
**Axis:** Internal sequencing and agreement with baseline source and controlling documents. Independent and read-only.

**Verdict: GO.** Both prior P2 findings close. The changed range introduces no new blocking consistency finding.

## Prior-finding closure table

| ID | Disposition claimed | Verified on revised draft | Status |
| --- | --- | --- | --- |
| P2-1 | Phase 1 produces a toolkit-free wheel for Phase 2 before public cutover. | The baseline wheel would resolve mandatory PySide6 and DearPyGui, and the baseline unified factory only handles three hardcoded selections. Revised lines 66–78 assign discovery and toolkit-free metadata to an unpublished candidate, require ordinary resolution and `pip check`, and identify it as Phase 2 input. Lines 114–117 promote that work at cutover. The baseline metadata can no longer defeat the Phase 1 proof if the specified candidate is used. | Closed |
| P2-2 | The standalone AppKit repo supersedes the original plan's in-core packaging instructions. | Retraced the exclusion, provisional import, core extra, and A6 optional-extra gate in `AppKitNativeBackendPlan.md`. Revised lines 159–169 give those clauses explicit precedence and replace the paths, ownership, and install cases. A1–A6 remain in force, and A7 stays optional. | Closed |

## Changed-range analysis

The revision adds Phase 1 artifact sequencing, standalone AppKit packaging, and Phase 3 upgrade and publication checks. Phase 3 requires future approval before adopting the breaking unqualified upgrade policy. It tests both documented and unqualified upgrades, rehearses interrupted publication, and checks release dependency resolution against the intended indexes. These are acceptance conditions for a future release. The current plan review grants no publication or compatibility-policy approval.

## 0. Evidence base

- `shasum -a 256` and `git rev-parse HEAD` matched the review tuple at the start and end.
- Compared both draft snapshots using `diff -u` and inspected revised lines 61–169.
- Retraced the source counterexamples against baseline `pyproject.toml`, lines 12–18, `src/pyrolyze/unified/factory.py`, lines 27–48, and `dev-docs/AppKitNativeBackendPlan.md`, lines 39–47, 66–80, 303–309, and 415–430. No builds, installations, or file changes were performed.

## Problem, requirement provenance, and scope

The operator authorized a phased plan for four standalone backend repositories and a core installation without unused GUI toolkits. The baseline's mandatory PySide6 and DearPyGui dependencies and closed provider selection establish the problem. The revised plan assigns candidate and release changes to core and the four backend repos. The existing build validator remains the first route to test for standalone catalog builds. No shared infrastructure or dependency changes are prerequisites. Work-zone infrastructure, toolkit sources, and YIDL Lifecycle and Cache remain references. Toolkit performance work remains outside the split.

## 2. Invariant analysis

The Phase 1 candidate and Phase 3 public release have distinct prerequisites. Existing bundled installs remain available while backend artifacts are validated against the candidate. AppKit can follow the accepted native milestone sequence using standalone import and installation paths. The breaking-upgrade decision remains an operator decision before public release.

## 3. Risks and next action

The plan is ready for the Phase 1 wheel feasibility gate. Resolver behavior, provider isolation, and installed compatibility remain unverified implementation outcomes.
