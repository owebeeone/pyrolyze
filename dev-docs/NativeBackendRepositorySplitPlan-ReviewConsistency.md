# Pyrolyze native backend repository split — Consistency-axis review

**Review object:** Draft `/tmp/pyro-review.4kfMcs/plan.md`, SHA-256 `051ee20d14c7e9f782ff4e4f1f63c35b819f64efc905b4b5aa4476600bd1c39e`  
**Baseline:** Pyrolyze `10f03b703c361c2de9a57a00f8f0fecd079e1bcb`  
**Date:** 2026-11-30, Australia/Sydney  
**Axis:** Internal sequencing and agreement with the current source, packaging rules, and controlling plans. Independent and read-only.

**Verdict: NO-GO.** Two P2 findings block acceptance. I pre-commit to GO on a revision that resolves P2-1 and P2-2 as specified.

## 0. Evidence base

- Verified the draft digest with `shasum -a 256` and the baseline with `git rev-parse` at the start and end. Both matched the requested tuple.
- Read the draft in full. Inspected `pyproject.toml`, the unified factory and constants, `runtime/ui_nodes.py`, `pyrolyze_build_backend.py`, `MANIFEST.in`, the repository instructions, and the developer documentation index.
- Compared the draft with `PackageStructureRules.md`, lines 98–107, and the scope, integration, packaging, and acceptance sections of `AppKitNativeBackendPlan.md`. Inspected grouped catalog regeneration and distribution-validation instructions in `LazyNativeBackendLoadingImplementationPlan.md`.
- The review used source inspection only. No files, builds, installations, or Git state were changed.

## Problem, requirement provenance, and scope

The operator requested a phased plan for four independent backend repositories and a Pyrolyze core that can be installed without unused GUI toolkits. Current core metadata makes both PySide6 and DearPyGui mandatory, and the unified factory selects implementations through hardcoded imports. The proposed separation addresses both facts. The split also fits `PackageStructureRules.md`, which permits independent packages for large or optional backends.

Plan scope covers core and the four backend repos. Work-zone infrastructure, toolkit internals, YIDL Lifecycle and Cache, and toolkit startup improvements remain reference-only. The existing build validator operates on repository-relative `src/` paths and source/archive inventories, so transplanting it with an isolated sdist feasibility test is a supported starting point. Source inspection did not establish any shared build dependency or infrastructure change as necessary.

## 1. Findings

### [P2-1] The Phase 1 wheel proof depends on changes assigned to Phase 3

Draft lines 61–85 require an isolated core wheel and test provider to demonstrate discovery and a toolkit-free install, then supply the core candidate to Phase 2. Lines 108–111 assign the discovery switch and removal of mandatory toolkit dependencies to Phase 3. The current factory has only the three built-in branches, and the current `pyproject.toml` declares PySide6 and DearPyGui as mandatory. A Phase 1 wheel built with those rules either installs both toolkits through the resolver or fails dependency resolution when they are unavailable. Bypassing dependency resolution could test imports, but would leave the wheel's declared requirements unsatisfied. The draft gives no distinct artifact or implementation step to satisfy its first gate.

**Required correction and closure:** Assign actual entry-point discovery to Phase 1 and identify a separately versioned, unpublished core candidate with toolkit-free runtime metadata. Keep the bundled published installation available until Phase 3. Specify that Phase 2 consumes the Phase 1 candidate. The gate should resolve and install both core alone and core plus the fixture normally from the candidate artifacts, pass a dependency consistency check, and verify the installed distributions and provider import trace.

### [P2-2] AppKit inherits acceptance gates whose package and repository instructions contradict the split

Draft lines 3–6 and 11–17 treat the existing AppKit plan as reference and link its A6 acceptance gate. Draft lines 130–137 then require a standalone packaged milestone. The linked plan explicitly excludes a repository split in its scope, proposes `pyrolyze.backends.appkit` author and registration paths in lines 67–80, places implementation and an optional Cocoa extra in core in lines 303–339, and requires testing with and without that extra at A6 in lines 415–425. Following the referenced route puts AppKit in core. Following the new route leaves no stated replacement for the optional-extra gate or the provisional author import.

**Required correction and closure:** State the exact AppKit clauses superseded by the split and map them to standalone package ownership, canonical author imports, dependency declarations, and installation checks. Preserve the native A1–A6 milestones and the separate A7 decision. Closure is a standalone milestone walkthrough that reaches A6 using only the canonical backend paths and whose core-only, macOS backend, and unsupported-platform checks are all defined without a core AppKit extra.

## 2. Invariant analysis

- The existing factory confirms the proposed explicit selector, environment variable, and Qt default order. Preserving the `qt`, `tk`, and `dpg` keys gives established callers a stable selection contract.
- Distinct backend import roots support disjoint wheel ownership. The plan assigns core-owned legacy shims a one-way forwarding role and calls for an installed upgrade check, covering the two places that need to agree on ownership.
- The current `runtime/ui_nodes.py` keeps `pyside6` and `tkinter` as labels without importing either toolkit. The plan can preserve them without weakening the core installation requirement.
- The existing generated-artifact validator resolves directories relative to each distribution source tree and validates archive inventories and hashes. The draft makes the standalone sdist rebuild a feasibility gate before considering shared build infrastructure.

## 3. Risks and next action

Installed compiler compatibility, toolkit isolation, and bundled-to-split upgrade behavior remain implementation acceptance checks. Revise the Phase 1 candidate sequence and AppKit supersession before accepting the plan.
