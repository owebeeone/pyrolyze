# AuthoredContainerMountDesign — SAFETY-AXIS REVIEW

**Review object:** `dev-docs/AuthoredContainerMountDesign.md` and its index entry at `0e9570a446271eb5271f7daf7c69769a06724e34`, draft design dated 11 December 2026.

**Baseline:** `pyrolyze` `0e9570a446271eb5271f7daf7c69769a06724e34`, `grip-pyrolyze` `dcce831e405a47e64a197e3793438287a38cbb89`, `pyrolyze-qt6` `677d1a569f27ecfc98720892349a0ac40a7b8621`, `pyrolyze-tk` `f9f7779105f74a786213375e446875656d135ad4`. Sources were read with `git show` and `git grep` at the specified pins.

**Date:** 11 December 2026 (Australia/Sydney).

**Axis:** Safety of rejection, recovery, and native mutation boundaries. Independent, adversarial, read-only. The other axis runs in parallel. This report uses independent evidence and is filed verbatim by the lane owner.

**Verdict: NO-GO** — Three P2 findings block. I pre-commit to GO on a revision that resolves P2-1, P2-2, and P2-3 as specified.

---

## 0. Evidence base

- Verified all four `HEAD` values at entry and exit. `git show --stat` identified the design and index as the only changed files. `git show --check` reported no whitespace errors. No files were modified and no builds or tests were run.
- Read the design, `dev-docs/README.md:274–277`, the accepted requirements and checkpoint, workspace and Pyrolyze instructions, `ApiDesignRules.md:11–80`, `SemanticUiLibraryDesignRules.md:14–82`, the mount reference and component guide sections on authored containers and advertisements, and `Runtime_Modes.md:160–206`. Traced the provider boundary in `MountAdvertsDagBuilder.md:284–374` and the Direct failure and lifecycle paths in `DirectModeDesign.md:264–325,348–357`.
- Traced root and caller ownership in `src/pyrolyze/runtime/context_state_lcm/container_slot_context.py:38–123`, completion and error recovery in `render_completion.py:1394–1501,1610–1668` and `render_context.py:250–331` in the same directory, and Direct render, adoption, and teardown in `src/pyrolyze/runtime/direct.py:1795–1898,1930–2224,2607–2641,2741–2796,2882–3001`. Checked the shared engine's routing and apply paths, the pinned Qt and Tk host entry points, and Grip's authored context and subscription route in `src/grip_pyrolyze/core.py:87–117,162–190`.

## Problem, requirement provenance, and scope

The operator requested a Pyrolyze design for one authored `with` invocation that can emit sibling roots, route caller content in both runtimes, and retain caller state when layout changes. The accepted requirements authorize exposure, forwarding, and opt-in reactive Grip appearance. The operator clarified that ordinary conditional rendering can add or remove mounts and that loss of a live destination uses the existing rejection rule. The pinned implementations expose the original limitation directly through `helper_root()` and the single-emission check in Direct Mode.

The design, index, and review evidence are the deliverables. Design remediation is confined to the Pyrolyze draft. Requirements, implementation, tests, Grip, and the backend repositories supply reference evidence. The engine already resolves types and keyed attachment instances and checks capacity. Transactional completion already has a recoverable preparation phase, and the normal Qt and Tk entry points already construct a per-root context store. Those are concrete starting points for the proposed seam. No new dependency, app-wide transaction, or independent backend revalidation is required by the findings below. The adapter mechanism and theme schema remain prototype and design decisions.

## 1. Findings

### [P2-1] Following accepted bindings misses newly eligible destinations

**Location:** `dev-docs/AuthoredContainerMountDesign.md:83–96,112–128`. The routing preparer must re-evaluate every live route whose selection can change under the candidate, including an inferred default that becomes ambiguous. The selected declarations and hosts do not cover that invariant. `AuthoredContainerMountRequirements.md:50–57,70–82`.

Place a panel within a parent that accepts siblings. The panel emits frame A and a leaf B produced by a separate component. A plain, stateful caller child uses A as the sole root with implicit default rules. Invalidate only B's component and have it emit a second frame with those rules. The currently accepted route has no binding to B and no forwarding edge leads from B back to the caller. The stated lookup can therefore accept two default-capable roots while retaining a route that is no longer valid. The same gap can hide a newly available earlier selector.

Require candidate discovery to account for changes to the owning invocation's eligible roots and visible lookup surface, including entries absent from a previous match. Walking affected authored owners or indexing lookup scopes would both work. The closure scenario independently turns B into a frame, verifies rejection before publication or native writes with A and the caller state intact, then restores a valid B. Run it in both modes with the outer caller clean.

### [P2-2] Application-root admission has no pre-publication handoff

**Location:** `dev-docs/AuthoredContainerMountDesign.md:40–43,130–161,163–172`. The backend owns application-root admission. The runtime must obtain the admission decision before publishing or applying affected authored roots. The requirements explicitly cover root placement and preservation of committed roots on rejection. `AuthoredContainerMountRequirements.md:28–38,70–82`.

Mount an app whose top-level authored `with` initially emits one valid root. On update, let it emit two eligible siblings with valid internal routes. The Qt and Tk Transactional hosts check the count in `reconcile_window_content()` after reading `committed_ui()`. Direct checks the count after `_reconcile_children()` and raises `_NativeFault`. Leaving admission at those existing call sites allows publication of a rejected graph in Transactional Mode and native writes followed by root retirement in Direct Mode. `pyrolyze-qt6` `src/pyrolyze_qt6/native_host.py:102–125,222–243`, `pyrolyze-tk` `src/pyrolyze_tk/native_host.py:171–195,226–258`, and `pyrolyze` `src/pyrolyze/runtime/direct.py:2188–2222`.

Require the same host-owned admission rule during preparation of proposed application roots. Keep the integration mechanism open. The closure scenario rejects the one-to-two update through a normal single-root host entry point, preserves the previous committed and native root without retiring it, and then accepts a valid one-root update in both modes.

### [P2-3] The planner boundary leaves legacy calls with an undefined default

**Location:** `dev-docs/AuthoredContainerMountDesign.md:40–43,145–161`. Transactional Mode must retain legacy single-root attachment and ordering while rejecting any new candidate whose required native checks cannot be completed. The draft sends existing authored calls through the new path but gives no behavior for a context without the proposed planner. `AuthoredContainerMountRequirements.md:70–82,94–103`.

Both pinned backend packages declare `pyrolyze>=0.1.2,<0.2`. Their normal Transactional entry points construct a `RenderContext` from a store that currently has no planner. An existing single-root panel with a local mount therefore reaches the new path on a permitted core/backend pairing without the proposed capability. Requiring it for every authored call breaks that panel. Skipping preparation for every call permits new routes to bypass the rejection boundary. `pyrolyze-qt6` `pyproject.toml:32` and `src/pyrolyze_qt6/native_host.py:298–337`, `pyrolyze-tk` `pyproject.toml:32` and `src/pyrolyze_tk/native_host.py:370–383`.

Specify the behavior when the capability is absent. Preserve the legacy behavior and reject a candidate before publication when it needs native facts that the runtime cannot obtain. Existing metadata is also a valid source if it supplies the required facts. The closure scenario uses an unchanged host store to exercise a legacy single-root panel with a native-local advertisement and a new multi-root update that requires unavailable validation. Verify legacy placement and ordering, early rejection of the new update, and continued usability.

## 2. Invariant analysis

- The draft handles disappearance of an already selected forwarded endpoint. The selected term remains selected, its broken terminal target rejects before later alternatives, and the accepted contribution stays available when its caller is clean. Combining proposed declarations and contributions within one candidate also allows adding a mount with its first child or removing it with its last child. `dev-docs/AuthoredContainerMountDesign.md:81–102,112–141`.
- Final attachment validation includes authored and retained children and groups aliases by native attachment and keyed parameters. The engine already normalizes keyed defaults and validates `max_children`. Its existing apply sequence detaches removed mounts before attaching new ones on a host. The Tk pack/grid manager rule still needs a read-only preparation check, which the draft explicitly assigns to the prototype. `src/pyrolyze/backends/mountable_engine.py:1800–1835,1909–1938` and `src/pyrolyze/backends/mounts.py:549–617,761–766`.
- Transactional completion can fail before publication and start effects only for a published owner. Direct currently stages one body at a time, and adoption separates logical fiber survival from native recreation. The proposed wider Direct preparation must preserve the distinction between pending and accepted caller emissions, including across retries. On a valid move, retaining the logical fiber protects its hooks and subscriptions. Actual removal still delivers cleanup. Native lifecycle pairing and controlled values need checking in the already assigned move prototype.
- The draft retains caller-authored context on placement, and Grip already exposes scoped context overrides and reactive subscriptions. The appearance contract confines updates to opted-in widgets and permits unsupported fields to leave toolkit appearance intact. Native styling must exercise that isolation across routed children as well as side-by-side peers. Theme edits have no authority to alter route ownership.

## 3. Risks and next action

The requirements checkpoint records a separate mount-reference example defect involving `name=` and bare string selectors. A guide correction would improve copy-and-run behavior. The design uses typed selectors and can proceed independently of that correction. `dev-docs/AuthoredContainerMountRequirements-ReviewCheckpoint.md:55–62`.

Revise the draft to close the three preparation-boundary findings, then re-review the same counterexamples at the revised pin.
