# Pyrolyze native backend repository split — SAFETY-AXIS RE-REVIEW

**Review object** — `/tmp/pyro-review.4kfMcs/plan-r2.md`, draft SHA-256 `437dc143316286a3f6f3c78d515e56f97e251c54c9285c065f4fd6273b54e55b`  
**Baseline** — Pyrolyze `10f03b703c361c2de9a57a00f8f0fecd079e1bcb`  
**Date** — 2026-11-30  
**Axis** — Upgrade compatibility, release failure and recovery, and authorized scope. Independent, read-only review.

**Verdict: GO** — Both P2 findings and the P3 finding are closed at plan level. The artifact tests and release approvals remain pending implementation gates.

## Prior-finding closure table

| ID | Disposition claimed | Verified on revised draft | Status |
| --- | --- | --- | --- |
| P2-1 | Explicit breaking-upgrade policy, approval, and an upgrade matrix | Retraced a bundled Qt user upgrading core alone. Lines 130–138 now require coverage for that exact path and the pinned paired migration, including default selection and a legacy import. The core-only failure must yield an actionable diagnostic, and the breaking policy requires explicit approval. | Closed |
| P2-2 | Resolver-tested provider-first cutover with interruption and recovery gates | Retraced a failed Qt upload. Lines 139–148 require verifying providers before publishing final core, rehearsing interruptions at every step, checking the pinned fallback on the partial index, and verifying artifact hashes before resuming. An unsuitable index leaves the release staged. | Closed |
| P3-1 | Resolve released dependency artifacts through the intended channels | Retraced the sibling-editable dependency path in the baseline lock. Lines 149–153 require checkout-free, wheel-only resolution using released dependencies and recording their versions and origins. | Closed |

## Changed-range analysis

The revision adds the release controls above, gives Phase 2 an unpublished toolkit-free core candidate, and identifies the AppKit in-core packaging clauses superseded by the standalone repository. None of those changes introduces a new safety finding or authorizes dependency or infrastructure changes.

## 0. Evidence base

Verified the draft SHA-256 and baseline HEAD at the start and end. Read the diff from the original draft and inspected revised lines 126–169. Baseline evidence includes the mandatory toolkit requirements in `pyproject.toml`, the bundled selectors in `src/pyrolyze/unified/factory.py`, and the sibling editables in `uv.lock`. No builds, resolver tests, or publication were performed.

## Problem, requirement provenance, and scope

The requested separation addresses a confirmed packaging problem. Core currently bundles the GUI implementations and declares mandatory Qt and DearPyGui dependencies. The unpublished candidate tests toolkit-free resolution before exposing the split, and the standalone sdist probe retains the existing generated-artifact safeguards.

Implementation scope remains Pyrolyze core and the four backend repositories. Toolkit dependencies, Lifecycle, Cache, and work-zone infrastructure remain reference-only. A missing dependency artifact requires separate disposition. Adopting a breaking upgrade policy requires explicit compatibility approval.

## 2. Invariant analysis

The plan now distinguishes and tests the paired migration and the ordinary core-only upgrade. The publication rehearsal protects against the original partial-index failure by requiring verified provider availability before exposing final core and testing the pinned fallback against the partially updated index. The dependency verification prevents sibling checkouts from satisfying a release gate intended to measure package availability.

## 3. Risks and next action

Proceed with the Phase 1 isolated-wheel proof. Before public cutover, obtain the stated compatibility approval and complete the resolver and interruption rehearsals.
