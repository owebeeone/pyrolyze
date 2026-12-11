# AuthoredContainerMountDesign — CONSISTENCY-AXIS REVIEW

**Review object:** `dev-docs/AuthoredContainerMountDesign.md` and its `dev-docs/README.md:275–277` index entry at Pyrolyze `0e9570a446271eb5271f7daf7c69769a06724e34`. Draft design gate.  
**Baseline:** `pyrolyze` `0e9570a446271eb5271f7daf7c69769a06724e34`, `grip-pyrolyze` `dcce831e405a47e64a197e3793438287a38cbb89`, `pyrolyze-qt6` `677d1a569f27ecfc98720892349a0ac40a7b8621`, `pyrolyze-tk` `f9f7779105f74a786213375e446875656d135ad4`. Sources were read from pinned commits. All four heads matched at entry and exit.  
**Date:** 11 December 2026, Australia/Sydney.  
**Axis:** Consistency across the requirements, draft, Python surface, and pinned runtime contracts. Independent, adversarial, read-only. The other axis runs in parallel and this report relies solely on its own evidence. Filed verbatim by the lane owner.

**Verdict: NO-GO** — two P2 findings block. Two P3 findings are non-blocking. I pre-commit to GO on a revision that resolves P2-1 and P2-2 as specified.

---

## 0. Evidence base

- Read the workspace and Pyrolyze agent instructions and the review-loop skill. Inspected the design, its index entry, accepted requirements and checkpoint, both API design rules, `docs/guide/components.md:317–369,396–415`, `docs/user/Mount_And_Mount_Points.md:14–73,113–201`, and `docs/user/Runtime_Modes.md:133–196`. Consulted `dev-docs/MountAdvertsDagBuilder.md:317–375,473–568` and `dev-docs/DirectModeDesign.md:225–265,348–357`.
- Traced Transactional root collection, publication, and independent invalidation through `src/pyrolyze/runtime/context_state_lcm/container_slot_context.py:61–123`, `render_completion.py:788–876,1394–1433`, and `render_context.py:195–225,250–331,450–536`. Traced Direct preparation and native application through `src/pyrolyze/runtime/direct.py:1857–1878,1926–2050,2489–2558,2647–2671,2825–2849` and `src/pyrolyze/backends/mountable_engine.py:479–536,1418–1683,1800–1923`.
- Checked `src/pyrolyze/api.py:221–231,266–275,364–386`, `src/pyrolyze/runtime/app_context.py:29–70`, `tests/test_direct_mode_parity.py:23–105`, and `src/pyrolyze/testing/generic_backend/harness.py:22–42`. Checked host construction in Qt `src/pyrolyze_qt6/native_host.py:278–341` and Tk `src/pyrolyze_tk/native_host.py:333–389`, generated Tk attachment facts, and Grip subscriptions in `src/grip_pyrolyze/core.py:173–234`.
- `git show --stat` lists only the design and index. `git show --check` found no whitespace errors. Inspection used pinned `git show`, `git grep`, and `git ls-tree`. No tests or builds ran.

## Problem, requirement provenance, and scope

The operator authorized a Pyrolyze design and review for authored `with` components that can emit sibling roots, accept caller content through explicit or inferred destinations in both runtimes, and support opt-in live Grip theming. Transactional `helper_root()` and Direct `_render_component_fiber()` currently enforce a single emission. The accepted requirements govern compatibility and rejection before publication. The operator's conditional-rendering clarification makes live destination changes part of ordinary routing.

The draft, index, and review evidence are the deliverables. The requirements, code, tests, Grip, and backends are reference-only here. The existing `configure_store` and `AppContextStore.provide` surfaces give the host-backed prototype a concrete route to try. Tk's generated `pack` and `grid` specs expose the relevant operation names. The choice of an additional backend validator can wait for that feasibility work. P2-2 concerns preservation of a supported caller and can be resolved in the design without mandating a backend change.

**Separate reference finding.** The accepted checkpoint already records that `docs/user/Mount_And_Mount_Points.md:157,195–196` advertises `name=` and demonstrates `mount("body")`. The pinned `advertise_mount` signature accepts `key=`, and `mount` validates typed selectors. A copied example can fail before routing. A later guide edit can use `key=` and `mount_key("body")`. This existing discrepancy does not block the draft.

## 1. Findings

### [P2-1] Conditional updates do not explicitly re-resolve the full retained selector request

`dev-docs/AuthoredContainerMountDesign.md:81–96,112–128,216–221`. The shared resolver and its two runtime integrations must preserve selector priority as the candidate surface changes. `dev-docs/AuthoredContainerMountRequirements.md:59–69,70–81` distinguishes a declaration absent from the candidate from a matching forward whose terminal target is invalid.

Mount a stateful child through `mount(mount_key("primary"), mount_key("backup"))`. Initially only `backup` exists. A clean caller must move the child when an independently rerendered descendant adds `primary` to the same authored surface. When that descendant removes the direct `primary` declaration, the same request must fall back to `backup`. Tracking the accepted declaration and terminal host alone can miss the addition. The draft's instruction to report a mount that “disappears while still selected” also leaves room to reject the removal using the previous winner. Both outcomes violate candidate selector order.

Specify that runtime dependencies cover the lookup scopes consulted by the retained request, including earlier misses, and that the shared resolver replays the full request against the candidate. Apply the invalid-terminal rule after a forwarding declaration matches in that candidate. Close with a paired-mode `backup → primary → backup` trace where the caller stays clean and its child retains state. Repeat removal with a surviving forward whose terminal target disappears and verify rejection with the old placement retained.

### [P2-2] Transactional preparation leaves the supported hostless render path undefined

`dev-docs/AuthoredContainerMountDesign.md:40–43,130–161,208–212`. The draft routes existing authored calls through prepublication native validation, but describes attachment facts only for a host-populated app store. Direct construction of `RenderContext` is a supported Transactional entry point. `docs/user/Runtime_Modes.md:146–147` and `docs/reference/Public_API_Surface.md:132–144` describe it, and `tests/test_direct_mode_parity.py:47–76` uses it without a store or engine. An emitted `UIElement` carries a kind string, while the engine owns the kind-to-spec mapping. See `src/pyrolyze/api.py:30–38` and `src/pyrolyze/backends/mountable_engine.py:115–143,783–791`.

Run the accepted single-root panel through a bare `RenderContext()`, obtain `committed_ui()`, and hand it to the existing reconciler. The current path can emit the tree without native facts. The proposed preparation cannot resolve even its ordinary attachment through the stated seam. Requiring a planner there would break the unchanged call, while silently bypassing preparation for new authored routes would lose their prepublication guarantee. The Transactional integration owns the capability boundary under `dev-docs/AuthoredContainerMountRequirements.md:70–81,94–103`.

Define the no-planner behavior and the capability needed for the new validated route path. A bounded design can retain the existing projection for compatible legacy source and specify how supported host-backed callers obtain preparation. Close with the unchanged single-root named, explicit-default, and plain-child cases through the bare context and existing reconciler, plus a host-backed candidate rejection before publication. The design can leave the final planner interface to the prototype.

### [P3-1] The draft leaves the advertisement option's default implicit

`dev-docs/AuthoredContainerMountDesign.md:63–79`. The accepted requirements set `expose=False` and preserve native-local calls. A component author reading the draft sees `expose=True` without the declaration default or a complete forwarding call. Specify that omitting `expose` remains native-local, and show the existing `key` and `target` spelling with a typed `mount_key(...)` forwarding target. Close by walking an old native-local declaration and one explicit forward through the documented source forms. Record the two single-widget clauses in `docs/guide/components.md:365–367,411` and the native-only ownership language in `docs/user/Mount_And_Mount_Points.md:143–145,179–181` as future documentation updates for the feature.

### [P3-2] The Direct call-path table names an absent function

`dev-docs/AuthoredContainerMountDesign.md:22` names `_render_fiber()`. The pinned implementation is `_render_component_fiber()` at `src/pyrolyze/runtime/direct.py:1926`, with single-root admission and body adoption at lines 2003–2045. Searching the draft's name cannot locate the preparation boundary. Correct the name and confirm that it identifies the traced symbol.

## 2. Invariant analysis

### Surface

The accepted walkthrough lets an author declare `advertise_mount("body", target=Tk.mounts.pack, default=True, expose=True)` inside a native frame. A caller can use `mount(mount_key("body"))`, explicit `mount(default)`, or an unqualified child for the exposed default. A bare string is a declaration key and requires `mount_key(...)` when used as a selector. The sole-root compatibility rule still gives an explicit `mount(default)` access to a native-local default advert, while plain children use native attachment when there is no exposed default. 

For forwarding, the author places `advertise_mount("header_actions", target=mount_key("actions"), expose=True)` inside the body of the chosen `with header():`. The outer caller selects `header_actions`. The proposed invocation identity distinguishes two headers that expose `actions`. For theming, the accepted sketch opts in around the authored panel and caller content, and omits the scope for the toolkit-default peer. Preserving authored context through a routed move lets both panel and caller read the same opted-in value. Grip already supplies a subscription path for edits and preset changes. The field schema and registration shape remain deferred.

### Runtime and attachment contracts

Root provenance survives descent through component calls and stops at the native boundary. This preserves sibling order and keeps structural-slot admission and backend application-root admission distinct. The resolver can choose one inferred root and apply its native default rules per child type. Its proposed selector order preserves the existing distinction between advertised matches and the later native fallback. Anchors retain authored order and combine aliases in caller order, while capacity groups by the effective native attachment. Logical child ownership is independent of physical placement.

Transactional completion has a prepublication boundary. Direct currently commits a staged frame before recursive reconciliation, and `direct_sync_children()` consumes mounted entries. The scoped staging prototype is therefore needed. The draft correctly leaves unexpected native-operation failures under the documented mode-specific behavior. The paired test is a sound model for executing the same source in both modes. Its present Transactional snapshot reads `committed_ui()`, so the proposed acceptance evidence must observe effective attachments after reconciliation as the draft requires.

## 3. Risks and next action

Revise the draft around candidate selector re-resolution and Transactional planner availability, then re-review those two counterexamples on the revised pins. Direct staging and the native host capability remain feasibility work for the proposed prototype.
