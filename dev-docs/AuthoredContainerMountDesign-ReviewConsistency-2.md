# AuthoredContainerMountDesign — CONSISTENCY-AXIS REVIEW

**Review object:** `dev-docs/AuthoredContainerMountDesign.md` and `dev-docs/README.md:275–277` at Pyrolyze `f62ccb6a759090f3af1fd336c43900544d28ab1d`. Draft design gate.  
**Baseline:** `pyrolyze` `f62ccb6a759090f3af1fd336c43900544d28ab1d`, `grip-pyrolyze` `dcce831e405a47e64a197e3793438287a38cbb89`, `pyrolyze-qt6` `677d1a569f27ecfc98720892349a0ac40a7b8621`, `pyrolyze-tk` `f9f7779105f74a786213375e446875656d135ad4`. Sources were read from pinned commits. All four HEADs matched at entry and exit.  
**Date:** 11 December 2026, Australia/Sydney.  
**Axis:** Consistency across the accepted requirements, draft, Python API, and runtime contracts. Independent, adversarial, read-only. The parallel axis did not inform this report. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one new P2 blocks. One new P3 is non-blocking. I pre-commit to GO on a revision that resolves Round 2 P2-1 as specified.

---

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Round 1 P2-1 | Track lookup scopes and replay the full retained request. | With the caller clean, the earlier `primary` miss remains a dependency. Adding `primary` supersedes `backup`, removing the declaration restores `backup`, and breaking a still-declared forward rejects the candidate at that term. A second default-capable root also invalidates a retained inferred default. Design lines 121–141, 259–265. | Closed at the design gate |
| Round 1 P2-2 | Preserve legacy Transactional projection without a planner. | The bare `RenderContext()` still projects the sole root and caller body for the reconciler. The native advert router handles named and explicit-default selectors, and a selector-free child takes ordinary native attachment. A candidate that needs unavailable planning facts is rejected before publication. Design lines 183–191, 246–248. | Closed at the design gate |
| Round 1 P3-1 | State the exposure default, show typed forwarding, and identify affected guides. | Omitted exposure stays native-local. The forward uses `key=`, `target=mount_key("actions")`, and `expose=True` under the chosen `with header():`. The component guide and mount reference are named for implementation-time updates. Design lines 63–81, 280–283. | Closed |
| Round 1 P3-2 | Name the actual Direct render method. | Design line 22 names `_render_component_fiber()`. The declaration and authored-container branch are at `src/pyrolyze/runtime/direct.py:1926,2003–2045`. | Closed |

## Changed-range analysis

The reviewed range adds retained-request replay, application-root admission as preparation input, the no-planner legacy path, and corresponding evidence cases. It also corrects the Direct symbol and documents the forwarding form and guide updates. Each change maps to the remediation plan. I traced one admitted application root becoming two through both modes. Transactional Qt and Tk currently check the count after obtaining `committed_ui()`. Direct currently checks after reconciling children and raises `_NativeFault` on update. Design lines 151–157 move this already-owned decision before publication or native writes. The one-to-two-to-one check at lines 249–252 tests recovery.

**New architectural root causes identified: none.** P2-1 concerns a diagnostic at the existing preparation boundary. The draft already retains the data needed to correct it.

## 0. Evidence base

- Read the workspace and Pyrolyze instructions, review-loop skill, Round 1 Consistency report, remediation plan, accepted requirements and checkpoint, API and semantic-library design rules, and the component, mount, and runtime-mode guides. Consulted `dev-docs/MountAdvertsDagBuilder.md:317–375,473–568` and `dev-docs/DirectModeDesign.md:225–267,348–357`.
- Traced `src/pyrolyze/runtime/context_state_lcm/container_slot_context.py:61–123`, `render_completion.py:788–876,1394–1433`, and `render_context.py:195–225,250–331,450–536` in that directory. Checked Direct staging, root admission, and reconciliation at `src/pyrolyze/runtime/direct.py:1725–1737,1857–1878,1926–2055,2175–2224,2825–2851`. Checked native selector handling, attachment identity, and diagnostics in `src/pyrolyze/backends/mountable_engine.py:479–536,1418–1683,1861–1923,1998–2035`.
- Checked `src/pyrolyze/api.py:221–231,266–275,364–386`, `src/pyrolyze/runtime/app_context.py:29–70`, the paired-mode fixture, and the generic harness. Checked Qt host admission and store setup at `src/pyrolyze_qt6/native_host.py:102–116,222–226,278–341`, Tk at `src/pyrolyze_tk/native_host.py:171–186,226–230,333–389`, and Grip subscriptions at `src/grip_pyrolyze/core.py:173–234`.
- Inspected the complete changed range for the draft and verified the index. `git show --stat` reported only design and review documents for the revision. `git show --check` reported no whitespace errors for the draft and remediation plan. No builds or tests ran.

## Problem, requirement provenance, and scope

The operator requested one authored `with` invocation that emits sibling roots and routes caller children to exposed or inferred destinations in both runtimes. The accepted requirements preserve native-local single-root behavior. The operator clarified that ordinary conditional renders can add and remove mounts. Today, Transactional `helper_root()` and Direct `_render_component_fiber()` both require one authored root.

The draft, index, and review evidence are in scope. The requirements, compiler, runtimes, tests, Grip, and backends supplied reference evidence. The existing host `configure_store` hooks and `AppContextStore.provide()` give the planner prototype an integration point. Tk's generated mount specs identify `pack` and `grid`, and `docs/guide/troubleshooting.md:586–602` documents the conflict. Whether preparation needs an extra backend validator remains a feasibility decision. P2-1 can be corrected in Pyrolyze's design by carrying authored context into the existing validation error path.

The accepted requirements checkpoint separately records the mount reference's `name=` and bare-string selector examples. The pinned API accepts `key=` and requires typed selectors. Correcting those examples would prevent copy-and-paste failures and is independent of this draft verdict.

## 1. Findings

### [P2-1] Native attachment validation can lose the caller's route diagnostic

Design lines 106–117, 131–150, and 253–268 require a caller-facing diagnostic for an unresolved request, then specify reuse of native validation after a route has resolved. `dev-docs/AuthoredContainerMountRequirements.md:70–81,112–113` also requires the container and requested selectors when the resolved route is incompatible, with parity across modes. That guarantee belongs to the shared preparation path.

Expose `actions` on a Qt `menu_bar` attachment. First supply a `CQMenuBar`, then update that same call to emit a `CQLabel` under `mount(mount_key("actions"))`. The key still selects its declared route. The generated attachment accepts `QMenuBar` only. The native type error reports the widget kinds and translated `menu_bar` selector, so returning it directly loses the authored container and `actions` request. The capacity error likewise identifies only the native mount point. See Qt's `src/pyrolyze_qt6/_generated/family_507953696465362e517457696467657473_0008.py:1394–1407`, Pyrolyze's `src/pyrolyze/backends/mountable_engine.py:1616–1641,1998–2025`, and `src/pyrolyze/backends/mounts.py:761–766`.

Require preparation to report the authored container and original selector request for incompatible attachments, including failures shared by several caller routes. Retain the native cause. Close with the paired-mode incompatible-type and shared-capacity cases from requirements scenario 6. Assert that the diagnostics identify the affected authored requests, the prior placements survive, and a valid update recovers.

### [P3-1] The future documentation list misses two incompatible ownership descriptions

Design lines 280–283 name the component and mount guides. `docs/design/Pyrolyze_Transform_And_Structural_Model.md:299–328` and `docs/contributor/Comprehensive_Backend_And_Shape_Visualization.md:120–140` still describe advertisements as tied to the nearest native container. Following that rule would treat the accepted forward in `with header():` as misplaced or assign it to the wrong surface. Add these passages to the implementation-time documentation list. Close by tracing a native-local declaration and an authored forward through both revised descriptions. The current review requires only the design note.

## 2. Invariant analysis

**Python surface.** Inside a native frame, `advertise_mount(key="body", target=Tk.mounts.pack, default=True, expose=True)` exposes a named and default route. The caller can use `mount(mount_key("body"))`, `mount(default)`, or plain children. Omitting `expose` keeps the native-local declaration, whose default remains accessible to explicit `mount(default)` through the sole root. Plain children then use ordinary attachment. Unpacking selectors preserves order. The forwarded alias belongs to the outer invocation and targets the specific nested `with header():`. In the accepted theme sketch, the app opts in by wrapping the panel and caller content in the same authored theme scope. Omitting that scope gives the peer normal toolkit styling. Grip provides the live subscription while the schema and registration details remain open.

**Runtime and attachment invariants.** Provenance survives nested component calls and stops at each emitted native root. This keeps root order and detects a disallowed structural root even beside eligible siblings. The resolver tries public and eligible native-local advertisements for each term before native fallback. Default inference chooses a root, then applies native rules by child type. Anchor order survives aliasing, and capacity groups by resolved attachment and keyed parameters. Caller ownership remains independent of placement. Transactional completion already offers a prepublication seam. Direct still needs the proposed staging proof before it can make the same guarantee. The implementation evidence correctly calls for inspecting mounted attachments in both modes, since the existing paired Transactional snapshot reads projected UI.

## 3. Risks and next action

Revise the draft to specify authored-route diagnostics for failures after route selection, then verify the bounded correction. Direct staging and the host-supplied planning facts remain implementation feasibility work.
