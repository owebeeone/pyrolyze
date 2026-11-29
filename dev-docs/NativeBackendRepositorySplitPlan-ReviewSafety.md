# Pyrolyze native backend repository split — SAFETY-AXIS REVIEW

**Review object** — `/tmp/pyro-review.4kfMcs/plan.md`, draft SHA-256 `051ee20d14c7e9f782ff4e4f1f63c35b819f64efc905b4b5aa4476600bd1c39e`  
**Baseline** — Pyrolyze `10f03b703c361c2de9a57a00f8f0fecd079e1bcb`, inspected with `git show` and `git ls-tree`  
**Date** — 2026-11-30  
**Axis** — Degraded paths, mixed versions, release failure and recovery, and scope. Independent, read-only review.

**Verdict: NO-GO** — Two P2 findings block plan acceptance. I pre-commit to GO on a revision that resolves P2-1 and P2-2 as specified.

## 0. Evidence base

- `shasum -a 256` and `git rev-parse HEAD` matched the review tuple at the beginning and end. No builds or installs were run.
- Draft lines 61–76 and 97–135 cover discovery, standalone builds, cutover, and AppKit acceptance.
- Baseline `pyproject.toml` lines 11–18 require PySide6 and DearPyGui. `src/pyrolyze/unified/factory.py` normalizes the existing selectors and imports the bundled implementation. `unified/__init__.py` lines 20–51 expose lazy public toolkit names.
- Baseline `MANIFEST.in` and `pyrolyze_build_backend.py` lines 14–35 and 75–88 show how the build stages include the local validator and check generated sources and archives. `uv.lock` lines 332–361 show sibling editable sources in the Lifecycle dependency graph.

## Problem, requirement provenance, and scope

The requested outcome is independent backend repositories and toolkit dependencies, with core usable without GUI toolkits. The current mandatory dependencies and bundled implementations substantiate that problem. The draft scopes implementation to Pyrolyze core and the Qt, Tk, DearPyGui, and AppKit repositories. Lifecycle, Cache, toolkit dependencies, and work-zone infrastructure are reference-only. The plan does not authorize publication by itself.

The proposed standalone sdist rebuild exercises the existing validation path before introducing shared build infrastructure. That is a proportionate feasibility check. The current editable dependency graph is a release evidence gap, with no demonstrated need for dependency changes. The reference AppKit plan’s in-core packaging clauses require explicit supersession for this separate-repository scope. Its isolation, native acceptance, and milestone limits still apply.

## 1. Findings

### [P2-1] The upgrade gate bypasses existing GUI users’ ordinary upgrade path

**Location and invariant** — Draft lines 119–127. The upgrade test supplies the chosen backend explicitly. The migration needs a defined and tested outcome for users whose existing install relies on the bundled backend.

**Counterexample and impact** — Start with a working bundled Qt environment. Upgrade only `pyrolyze`. Even after every split backend is available, the resolver has no dependency edge that installs `pyrolyze-qt6`. Default selection and existing Qt shim imports now fail. Keeping PySide6 installed does not restore the provider. The proposed paired upgrade passes while this regression remains reachable.

**Required correction and closure** — Specify the migration policy before release. If an unqualified upgrade intentionally requires users to change their install command, record that compatibility decision and provide exact, versioned upgrade and recovery instructions. Test an unqualified upgrade from the previous supported bundle and the documented migration using both default Qt selection and a legacy import. Preserve the documented core-only install.

### [P2-2] A partial publication can expose an unusable split release

**Location and invariant** — Draft lines 119–127. The plan requires public core-first publication and tests recovery only as a clean reinstall. The release procedure needs a defined operator response when the index exposes an incomplete artifact set.

**Counterexample and impact** — The final core upload succeeds, then the default Qt provider upload fails or its metadata is temporarily unavailable. The latest core is already selectable, `pyrolyze-qt6` cannot be resolved, and the documented paired upgrade cannot complete. A coordinated window does not bound the failure. Reinstalling the old set in a clean environment does not establish how affected users or the release operator recover on the partially updated index.

**Required correction and closure** — Define how to control visibility of the split release, such as a staged public cutover or a resolver-tested provider-first sequence. Specify stop conditions, artifact verification, resume criteria, and the supported pinned fallback. In the isolated index, inject failure after one publication step and demonstrate the documented fallback and successful resume without relying on replacing published artifacts.

### [P3-1] Candidate resolution can conceal a dependency source mismatch

**Location and invariant** — Draft lines 112–123. Core-only release evidence should establish resolution through the intended distribution channel. The baseline lock uses sibling editables for Lifecycle and its transitive dependencies.

**Impact and closure** — An isolated candidate index supplied with local dependency wheels can pass while the target channel lacks a compatible artifact. Require a checkout-free, non-editable test using the intended indexes and released dependency artifacts, and record the resolved versions and origins. A failure identifies a release prerequisite for separate disposition.

## 2. Invariant analysis

- Duplicate-provider rejection before loading, explicit selector precedence, and distinct missing-provider and import-failure paths cover the principal discovery ambiguity.
- Distinct top-level packages and one-way legacy shims give the artifact ownership test a sound boundary. The proposed paired upgrade check still has value once the other upgrade paths are covered.
- The Qt/Tk standalone sdist probe retains generated-source admission and archive verification while testing a supported route. The design has no demonstrated need for a new build dependency.
- AppKit remains optional, and the plan gates unified registration on separate acceptance. Existing backend startup therefore has no planned requirement to import AppKit.

## 3. Risks and next action

Revise Phase 3 to specify the migration policy and partial-publication recovery, then retrace both counterexamples against the revised draft. Runtime and distribution acceptance remain implementation gates.
