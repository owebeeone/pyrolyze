# Authored container mount implementation — CODE-AXIS REVIEW

**Review object:** Round-one implementation checkpoint governed by `pyrolyze:dev-docs/AuthoredContainerMountDesign.md` at `d4cf09fb5d91268320f170dabf4a3d282744218f`. The controlling document is marked draft and was accepted for design. This review concerns the implementation.

**Baseline and settled revisions**

| Repository | Baseline | Reviewed HEAD |
| --- | --- | --- |
| Pyrolyze | `f565e7199b2f3878b6ca2450c74d509e4d0e61cd` | `d4cf09fb5d91268320f170dabf4a3d282744218f` |
| Pyrolyze Qt 6 | `677d1a569f27ecfc98720892349a0ac40a7b8621` | `ab048916ae2dcb8606630d359c7c1e96078d670d` |
| Pyrolyze Tk | `f9f7779105f74a786213375e446875656d135ad4` | `a057858c10abea54f68f818d1114694cb39fe106` |
| Grip Pyrolyze | `dcce831e405a47e64a197e3793438287a38cbb89` | `42a7c5332131a4b3578af1d0d05a7469f2921b82` |

**Date:** 29 January 2027  
**Axis:** Code, covering runtime architecture, call paths, public interfaces, and compatibility. Independent, adversarial, read-only. The other axis runs in parallel. This report uses only evidence gathered on the Code axis and is filed verbatim by the lane owner.

**Verdict: NO-GO** — one P1 and four P2 findings block. Three P3 findings concern documentation, diagnostics, and acceptance coverage.

---

## 0. Evidence base

- Verified `git rev-parse HEAD` and `git status --porcelain` in each worktree at the start and end. All four HEADs matched and all four porcelain outputs were empty. The prompt transcribed the Tk baseline with two characters missing. The lane owner confirmed the exact first parent, which also matches `AuthoredContainerMountDesign-Ownership-ReviewCheckpoint.md` and `AuthoredContainerMountImplementation.md`.
- Read the public component and layout guides and `grip-pyrolyze:docs/UserGuide.md` before reading the implementation and design. Read the four pinned Git ranges, the workspace and repository instructions, the review-loop skill, and the accepted requirements and design with both checkpoints.
- Traced `pyrolyze:src/pyrolyze/runtime/authored_mounts.py:76–358`, the Transactional container, projection and invalidation paths, `runtime/direct.py:1737–1746,1922–2020,2097–2434,2436–2689,2864–2897`, and `backends/mountable_engine.py:1420–1691`. Traced the normal host entries at `pyrolyze-qt6:src/pyrolyze_qt6/native_host.py:278–353` and `pyrolyze-tk:src/pyrolyze_tk/native_host.py:333–402`, the Tk geometry validator and apply hook, and the Grip schema, panel, adapters and demo.
- Ran the allowlisted focused pytest command with bytecode writes and the cache plugin disabled, offscreen Qt, and all four source worktrees on `PYTHONPATH`. `test_authored_container_mounts.py`, `test_direct_mode_parity.py`, and `test_direct_mode_failures.py` reported **67 passed**. Tk's `test_authored_container_tk.py` reported **6 passed**. Grip's `test_themed_panel.py` reported **4 passed**.
- Ran read-only Python probes using `load_transformed_namespace` and Qt's `mount_root` in separate processes for both runtime modes. The counterexamples and observations are recorded below. Also read the supplied full-suite logs, artifact import and Twine logs, older-core compatibility runs, and the official Tk release-check failure.
  
## Problem, requirement provenance, and scope

The operator authorized lifting the authored `with` single-root restriction while keeping existing mount ownership and native attachment behavior. The accepted requirements specify ordered sibling roots, explicit public exposure and invocation-specific forwarding, native default inference, validation of the whole candidate attachment set before publication or native writes, and parity across Direct and Transactional Mode. The opt-in Grip example uses one theme schema with Qt and Tk mappings. The original single-root assumption was a runtime limitation even where the native parent already supported siblings.

The editable components are the Pyrolyze runtime, docs and tests, Qt and Tk host integration, Tk geometry constraints, and the Grip Pyrolyze schema and example. Grip core, YIDL, other backends, interpreter packaging, and workspace configuration are reference-only. Release decisions and further performance tuning are deferred. I found no unauthorized expansion or additional external prerequisite. The observed failures can be addressed by the responsible runtime, engine, documentation, and test components within their existing boundaries. In particular, the Qt swap uses existing widget specs and capacity rules. Its valid final state also mounts through the existing Transactional host, so it supplies concrete feasibility evidence for a Direct preparation fix without a Qt API change.

**Separate infrastructure follow-up.** The supplied official Tk release check reaches `tk.Tk(useTk=False)` on macOS CPython 3.14.7 and fails to load `init.tcl`. The log records Tcl 9.0.4 where the interpreter expects exactly 9.0.3. This prevents that run from exercising the package. The focused native Tk suite and the supplied older-core native smoke runs succeeded in their working environments. Use a matching interpreter and Tcl installation when repeating that release check. The recorded failure does not establish a runtime regression or block this implementation review.

## 1. Findings

### [P1-1] Direct Mode omits ordinary pending siblings from shared attachment preparation

`pyrolyze:src/pyrolyze/runtime/direct.py:1929–1957` admits only dirty components with `body_children` into `shared_hosts`. An ordinary pending component that emits siblings into the same native parent stays outside the group. The authored participant's independent check at `2436–2485` then validates against the ordinary component's old attachments. If the ordinary component runs, it can apply to the same host without preflight of the combined candidate.

Through Qt `mount_root`, put two components directly under `CQMainWindow`. An authored `with panel(control): pass` initially emits `QStatusBar` and `QMenuBar`, and later emits `QLabel` and `QMenuBar`. An ordinary `plain(control)` initially emits the central `QLabel`, and later emits `QStatusBar`. Queue both setters before flushing. The final proposal has exactly one menu bar, status bar, and central widget. Transactional Mode accepts and renders it. Direct Mode raised `AuthoredMountError panel [enclosing placement]: mount point 'central_widget' exceeds max_children=1` and then `ValueError mount point 'status_bar' exceeds max_children=1`. The root closed and its widget was gone after the flush. I reproduced this in both setter orders.

The design's **Candidate membership** and **Route and attachment checks** sections require all pending emissions that affect the same final host attachments to participate before either component applies. Direct scheduling and preparation own that invariant. Include ordinary pending contributors when their emissions participate in an affected authored attachment set, and apply after that shared set validates. The closure test should run the swap in both orders through `mount_root`, verify the root stays open and both roles swap, then queue either change alone and verify the old root and placements remain usable. Pending work on a separate host should still complete independently.

### [P2-1] Transactional Mode drops preflight when the last exposed route disappears

`pyrolyze:src/pyrolyze/runtime/authored_mounts.py:274–282` decides whether to bypass planning using only the proposed roots and body. `runtime/context_state_lcm/container_slot_context.py:117–129` supplies no accepted-plan state. Consequently `render_completion.py:1143–1149` can publish without validating a candidate that removes the last exposed route.

Through Qt `mount_root`, make a single-root `panel` emit `CQGridLayout` and conditionally advertise an exposed default targeting widget cell `(0, 0)`. Leave the caller's unqualified `CQLabel` live while disabling the advertisement. Transactional `run_pending_invalidations()` succeeds and `committed_ui()` now lists a bare `QLabel` under the grid. The subsequent `reconcile()` rejects it because a label requires an explicit grid mount. Direct Mode rejects the same update during preparation with `panel [default]` and retains the previous route.

The design allows the legacy projection when neither the accepted nor proposed invocation needs authored routing. Its validation contract requires affected live routes to be checked before Transactional publication. Retain planning participation for the transition out of an accepted authored route. The closure test should assert the preflight diagnostic, identical committed projection and mounted child after rejection, and success when the routed child and its last destination are removed together.

### [P2-2] Native validation treats a public key and a native-local key as duplicates

The authored resolver at `pyrolyze:src/pyrolyze/runtime/authored_mounts.py:111–127` searches the public surface before the sole root's native-local surface. However, `authored_mounts.py:336–351` and `runtime/direct.py:2374–2382` project the selected public anchor as a sealed advertisement that still participates in native provider lookup. `backends/mountable_engine.py:1425–1436,1461–1473,1517–1528` includes both declarations in one native provider set and rejects duplicate keys. Transactional completion also has a native owner-level duplicate check at `runtime/context_state_lcm/render_context.py:579–603`.

A single-root Qt panel emits a `CQVBoxLayout` with a native-local `advertise_mount("same", target=default)`, an authored label, then `advertise_mount("same", target=default, expose=True)`. Its authored caller selects `mount_key("same")`. Both modes reject at mount with `panel [mount_key('same')]: duplicate mount advertisement key 'same'`. The accepted **Selector order** requirement and the design distinguish ambiguity at the selected scope from overlap across public and native-local scopes. The public route should win for this caller.

Keep anchor placement and duplicate detection scoped consistently through projection and native validation. Add a paired fixture with the overlapping key, distinct anchor positions, and a caller that can resolve through the native-local fallback once the public advertisement disappears. Include a duplicate within one scope to retain ambiguity detection.

### [P2-3] Transactional Mode reorders direct native emissions before generated widget calls

`pyrolyze:src/pyrolyze/runtime/context_state_lcm/container_slot_context.py:93–97` constructs the root sequence as `own_ui_state + child_ui(helper_children)`. Direct `call_native` results enter `own_ui_state` at `context_base.py:520–547`. Generated widget calls contribute through child slots. Concatenation discards their relative authored order.

Through `mount_root`, place `with panel(): pass` under a Qt vertical layout. In `panel`, emit generated `QLabel` A, `call_native(raw_label)()` returning a `UIElement` for `QLabel` B, then generated `QLabel` C. Read `layout.itemAt(index).widget().objectName()`. Direct gives `A, B, C`. Transactional gives `B, A, C`.

The requirements' **Multiple roots** clause and the design's root collection section require one emission order spanning eligible root sources. Preserve their relative order in Transactional root collection and cover a mixed native-plus-component sequence at the normal entry point. The existing runtime provenance is the first place to implement this. The probe establishes no need to change compiler infrastructure.

### [P2-4] Direct Mode treats an empty structural emission as an ineligible root

`pyrolyze:src/pyrolyze/runtime/direct.py:2097–2129` rejects a `_GroupEmit` at authored root level without checking whether it contributes a root. The Transactional predicate at `runtime/context_state_lcm/container_slot_context.py:153–165` ignores structural slots with no emitted UI.

An authored `panel` emits a `CQWidget`, calls a component whose body is an empty `keyed` loop, then emits a `CQLabel`. Mount the panel with an empty caller body under `CQVBoxLayout`. Transactional mounts both eligible roots. Direct raises `AuthoredMountError app [enclosing placement]: authored roots must be native widgets or components`. The **Multiple roots** clause rejects invocations when a disallowed structural slot contributes a root. An empty loop contributes none.

Check structural provenance on actual root emissions. The paired regression should go from an empty loop to a nonempty loop alongside the same legal roots, reject the latter before writes, and recover when the loop empties.

### [P3-1] The mount reference teaches an invalid selector and omits the new exposure boundary

`pyrolyze:docs/user/Mount_And_Mount_Points.md:136–197` still advertises `name=`, calls the old native-local form a public mount, limits placement to a native container, and demonstrates `with mount("body")`. `src/pyrolyze/api.py:372–393` accepts `key=` and the public selector API requires typed terms. The updated layout guide itself documents the `TypeError` produced by that bare string. The old spelling was called out in the requirements checkpoint. The accepted design explicitly calls for updating this reference and the corresponding scope descriptions at `docs/design/Pyrolyze_Transform_And_Structural_Model.md:299–325` and `docs/contributor/Comprehensive_Backend_And_Shape_Visualization.md:122–126`.

A reader can follow the reference and fail before routing or conclude that a forward in an authored `with` body is invalid. Correct the reference and related ownership descriptions. Run the corrected examples and cross-check that native-local, exposed default, and forwarded forms have distinct descriptions.

### [P3-2] Unsupported older hosts misdiagnose multi-root calls without exposure

The compatibility paths at `pyrolyze:src/pyrolyze/runtime/context_state_lcm/container_slot_context.py:99–111` and `runtime/direct.py:2622–2658` diagnose missing planning capability for explicit exposure. A multi-root invocation with no advertisements instead reaches the old `native container helpers must emit exactly one root UIElement` error.

I suppressed only the Qt host's planning registration, using the same host entry point and a sibling-capable parent. A helper emitting two labels with an empty caller body gives the old error in both modes. A legacy single-root named placement succeeds, and an exposed route produces the intended missing-planning diagnostic. The design's Transactional compatibility section requires the missing capability to be identified when the new path applies. Diagnose unavailable multi-root planning in both modes while preserving the legacy path. Test all three cases against a store with no planning registration.

### [P3-3] The live theme check leaves required appearance and placement observations untested

`grip-pyrolyze:tests/test_themed_panel.py:11–26` delegates the matrix to `examples/themed_panel/__main__.py:48–71`. That check verifies the themed heading's color and size, the counter's displayed value, and one unthemed heading's appearance. It never reads any region's appearance or a routed button's style. It searches the entire native tree by text without checking the counter's host, sibling order, or logical lifetime.

A broken Qt or Tk `region()` implementation that drops all appearance properties leaves these assertions intact. A misplaced counter still satisfies `"Count 1" in final`. Acceptance scenario 8 explicitly calls for checking panel regions and routed children, placement, order, and retained Pyrolyze identity. Extend the existing backend-paired demo check to inspect the supported properties on a region and a routed widget, verify host and sibling order, and observe one retained logical counter lifetime across the edit and preset change. Native object reuse is toolkit-dependent.

## 2. Invariant analysis

- **Scoped lookup and forwarding.** A read-only Qt probe passed a header as a `ComponentRef`, invoked it twice, and forwarded each `body` key under a separate public name. Both modes routed each label to its specific header. The ordered list `mount_key("RIGHT"), mount_key("left")` fell back to `left` in both modes, consistent with exact key equality at `mountable_engine.py:1584–1601`. Existing fixtures also passed for hidden nested surfaces, same-anchor aliases in caller order, and a declared forward that loses its terminal target while a later selector remains usable. P2-2 identifies the separate same-host overlap defect.
- **Candidate validation.** Both modes rejected a one-to-two application-root update under Qt's normal single-root host and retained the usable root. A provider rename and a caller selector update queued together under one invocation succeeded. The Tk fixture rejected simultaneous `pack` and `grid` use on one frame before changing the layout, then validly moved the same children between geometry managers. P1-1 and P2-1 identify distinct gaps in candidate membership and plan retirement.
- **Logical ownership and order.** Focused fixtures passed for host moves under ordinary native wrappers, for split native output from one caller component, and for retaining caller state on route changes. P2-3 and P2-4 identify additional root collection failures. No backend or interpreter change is required to reproduce them.
- **Package and app context.** Qt and Tk normal `mount_root` paths provide planning facts and call `configure_store` before the first render. Grip's demo uses that callback to install the session, reads the active theme in the authored caller, and passes resolved appearance values into the same portable panel on both backends. The opt-out panel passes `None`. The native matrix passed for both modes and toolkits. The supplied package logs show successful imports, Twine checks, and ordinary host smoke tests at the older core floor. The old-host probe confirmed native-local placement when the planning store key is absent.

## Surface

The layout guide starts from a native-local declaration inside a Qt layout. `advertise_mount(key, target=...)` gives the layout an anchor and typed `mount_key(...)` calls select it. In that form `default=True` responds to `mount(default)` and plain children continue through the ordinary native rules. The authored example adds `expose=True` inside the component's own layout. The author can request a public name with `with mount(mount_key("name")):`. Adding `default=True` to an exposed destination makes that destination available to plain caller children and the explicit `default` selector. The forwarding example names the nested invocation with `with header():` and publishes a separate exposed key whose `target` names the header's public key. The surrounding layout makes the sibling roots admissible. A single root retains its normal attachment rules when there is no exposed default, and multiple roots can infer a unique default-capable host.

Grip's checkout guide gives `python -m examples.themed_panel qt` and `python -m examples.themed_panel tk`. With no `--check`, the command opens the native event loop. `--check` runs the live checks and closes the root and Grip session. Removing the opt-in theme is illustrated by the adjacent `panel(widgets, None)` instance. The source and the tests follow the guide's entry point. The first-day walkthrough breaks at the conflicting mount reference in P3-1. For an older host, the failure message for an unsupported multi-root example is misleading as described in P3-2.

## 3. Risks and next action

Keep the implementation gate closed and remediate the five blocking findings on a new pinned tuple. Verify each original counterexample through the normal host entry points before accepting it. The remaining native focus and widget reuse behavior is toolkit-dependent. The supplied package checks and passing focused fixtures leave the reproduced runtime failures open.