# AuthoredContainerMountDesign — CONSISTENCY-AXIS REVIEW

**Review object:** `dev-docs/AuthoredContainerMountDesign.md` and its `dev-docs/README.md:275–277` index entry at Pyrolyze `997d49d045640d58bec832e5c91b04e8f7e77f3d`. Draft design gate.  
**Baseline:** `pyrolyze` `997d49d045640d58bec832e5c91b04e8f7e77f3d`, `grip-pyrolyze` `dcce831e405a47e64a197e3793438287a38cbb89`, `pyrolyze-qt6` `677d1a569f27ecfc98720892349a0ac40a7b8621`, `pyrolyze-tk` `f9f7779105f74a786213375e446875656d135ad4`. Sources were read from the pinned commits. All four HEADs matched at entry and exit.  
**Date:** 11 December 2026, Australia/Sydney.  
**Axis:** Consistency across the draft, accepted requirements, Python API, and runtime contracts. Independent, adversarial, read-only. The parallel axis did not inform this report. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks and one P3 is non-blocking. I pre-commit to GO on a revision that resolves Round 3 P2-1 as specified.

---

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Round 2 Consistency P2-1 | Carry original caller requests through native validation. | Re-traced the Qt `menu_bar` case with a valid `CQMenuBar`, then an incompatible `CQLabel` under the same `actions` key. The revised preparation wraps the native cause with the authored invocation and original selector. Two aliases over capacity at that attachment carry both requests. Design lines 178–185, 303–305. | Closed |
| Round 2 Consistency P3-1 | Identify both ownership descriptions for implementation-time updates. | Traced the previously ambiguous `with header():` forward. Both affected references are now listed, and the draft distinguishes the outer invocation's alias from the inner invocation's public mount and terminal native owner. Design lines 63–81, 327–332. | Closed |
| Round 1 Consistency P2-1 | Retain lookup scopes and replay the full request. | With the caller clean, adding `primary` moves the child from `backup`, removing the declaration restores `backup`, and breaking a still-declared forward rejects before fallback. A second default-capable root invalidates a retained inferred route. Design lines 121–129, 156–161, 306–312. | Closed, no regression |
| Round 1 Consistency P2-2 | Preserve legacy Transactional projection without a planner. | A bare context still projects the one-root native-local case for native named, explicit-default, and plain attachment. A candidate requiring unavailable planning facts is rejected before publication. Design lines 217–225, 286–288. | Closed, no regression |
| Round 1 Consistency P3-1 | State the exposure default, show typed forwarding, and identify affected guides. | The native-local form still omits `expose`. The forward names `key=`, `target=mount_key("actions")`, and `expose=True` under the chosen call. Both author guides remain listed. Design lines 63–81, 327–330. | Closed, no regression |
| Round 1 Consistency P3-2 | Name the actual Direct render method. | `_render_component_fiber()` still identifies the admission and body-adoption path. Design line 22 and `src/pyrolyze/runtime/direct.py:1926,2003–2045`. | Closed, no regression |

## Changed-range analysis

The range from `f62ccb6a759090f3af1fd336c43900544d28ab1d` adds pending candidate membership, the Transactional outer-attempt and Direct batch staging prototypes, native diagnostic provenance, and corresponding evidence and documentation entries. Each change maps to `dev-docs/AuthoredContainerMountDesign-RemPlan-2.md:11–20`. No unrelated change entered the design.

The provider rename from `old` to `new` and the caller's simultaneous selector update follow the same lookup scope from either starting emission. The membership rule also includes pending contributors to newly affected scopes, including mounts absent from the accepted result. Clean contributions are retained, a stale half rejects on its own, and independent work stays outside the group. Transactional scheduling coalesces queued ancestors and descendants, while Direct sorts its dirty batch by depth. The paired test must vary notification arrival order and verify participating emissions, since two notifications need not leave two queue entries. Design lines 131–161, 204–208, 238–242, 299–302. `src/pyrolyze/runtime/context_state_lcm/_support.py:714–736` and `src/pyrolyze/runtime/direct.py:1857–1878`.

**New architectural root causes identified: none.** P2-1 specifies a missing ordering rule within the existing shared resolver. The fix uses the authored and retained provenance already assigned to that resolver.

## 0. Evidence base

- Read the draft and index, accepted requirements and checkpoint, both prior Consistency reports, the second remediation plan, workspace and Pyrolyze instructions, and review-loop skill. Read the component, mount, and runtime-mode guides and both API design rules. Consulted `dev-docs/MountAdvertsDagBuilder.md:317–375,473–568` and `dev-docs/DirectModeDesign.md:225–267,348–357`.
- Traced Transactional slot projection, queue coalescing, nested attempts, and prepublication checks in `src/pyrolyze/runtime/context_state_lcm/container_slot_context.py:61–123`, `_support.py:704–807`, `render_context.py:195–225,250–331`, and `render_completion.py:442–465,788–876,1394–1433`. Traced Direct admission, caller body propagation, and native synchronization in `src/pyrolyze/runtime/direct.py:1142–1267,1857–1878,1926–2057,2175–2223,2825–2851`.
- Checked typed selectors in `src/pyrolyze/api.py:91–186,221–231,364–386`, native routing and attachment resolution in `src/pyrolyze/backends/mountable_engine.py:479–540,1418–1683,1861–1923,1998–2025`, and capacity validation in `src/pyrolyze/backends/mounts.py:761–766`. Checked the paired and generic harnesses, the Qt and Tk `native_host.py` entry points, Qt's generated `menu_bar` spec, Tk's generated `pack` and `grid` specs, and Grip subscriptions in `src/grip_pyrolyze/core.py:173–234`.
- Inspected the prescribed changed range. `git show --stat` listed only the design and review documents in the revised commit. `git show --check` reported no whitespace errors in the design and remediation plan. No builds or tests ran.

## Problem, requirement provenance, and scope

The operator requested a draft for one authored `with` invocation to emit sibling roots and route caller content to exposed or inferred destinations in both runtimes. Both pinned runtimes enforce exactly one authored root today. The operator clarified that conditional rendering can add or remove mounts under the existing missing-route failure rule. The accepted requirements also govern legacy behavior, child identity, pre-apply rejection, and optional reactive Grip theming.

The design, index, and review evidence are in scope. The requirements, code, tests, Grip, and backends served as references. `AppContextStore.provide()` and the Qt and Tk `configure_store` hooks give the Transactional planner prototype an existing integration route. Tk's generated specs identify the concrete operations behind the documented geometry conflict. The evidence supports trying these seams before selecting a backend validator. P2-1 can be resolved in the shared resolver's design without a new backend guarantee. `src/pyrolyze/runtime/app_context.py:29–70`, Qt `src/pyrolyze_qt6/native_host.py:278–337`, Tk `src/pyrolyze_tk/native_host.py:333–383`, and `docs/guide/troubleshooting.md:586–602`.

The requirements checkpoint separately records that the mount guide offers `name=` and shows `mount("body")`. The pinned API accepts `key=` and validates typed selectors. Copying the example can fail before routing. A guide correction can use `key=` and `mount_key("body")`. This existing discrepancy is independent of the draft verdict. `dev-docs/AuthoredContainerMountRequirements-ReviewCheckpoint.md:55–62`.

## 1. Findings

### [P2-1] The shared resolver has no ordering rule across callers at one terminal anchor

`dev-docs/AuthoredContainerMountDesign.md:45–59,106–111,145–149` supplies an ordered contribution sequence for each caller and requires order at each terminal anchor. It gives neither runtime a rule for assembling those sequences when two caller bodies reach the same anchor. The shared resolver and its inputs own the ordering invariant in `dev-docs/AuthoredContainerMountRequirements.md:85–90,94,112–113`.

Give `header` one ordered `actions` anchor. In `with header():`, let `panel` forward that anchor as `panel_actions` and put two of its own children under `mount(mount_key("actions"))`. Let an outside caller put two more children under `mount(mount_key("panel_actions"))`. The four children share one terminal anchor. Either caller's pair can come first while both pairs retain their individual order. On update, one pair can be retained while the other pair is staged, making preparation order a possible tie-breaker. This permits a mode-dependent order or a reorder on rerender without any authored reordering. The legacy nested projection has a defined order, with the inner caller body preceding the outer caller body. `src/pyrolyze/runtime/context_state_lcm/container_slot_context.py:88–107`, `src/pyrolyze/runtime/direct.py:2030–2045`, and `tests/test_direct_mode_parity.py:570–623`.

Specify one canonical order for merged caller contributions at a terminal anchor. Derive it from authored placement and preserve the existing nested order in equivalent legacy cases. Close with the example above in both modes on fresh mount and after independently rerendering either caller. Assert the same complete native order and preservation of surviving child identities.

### [P3-1] The implementation-time guide updates omit changed selector rules

`dev-docs/AuthoredContainerMountDesign.md:327–332` lists ownership updates for the transform model and comprehensive backend guide. Their neighboring selector rules still say the first viable selector wins and a child without an explicit selector uses native default attachment. A future edit limited to ownership would leave readers expecting a viable `backup` to win after a matching `forward` loses its terminal target. The accepted rule rejects at `forward`. Plain children can also select an exposed default before native fallback. `docs/design/Pyrolyze_Transform_And_Structural_Model.md:330–370`, `docs/contributor/Comprehensive_Backend_And_Shape_Visualization.md:129–156`, and `dev-docs/AuthoredContainerMountRequirements.md:50–69`.

Include those selector clauses in the design's implementation-time documentation list. Verify that both descriptions will account for the matched broken forward and a plain child with an exposed default.

## 2. Invariant analysis

### Python surface

Declare `advertise_mount(key="body", target=Tk.mounts.pack, default=True, expose=True)` inside a native frame. Callers use `mount(mount_key("body"))`, `mount(default)`, or ordinary children. Without `expose`, the declaration stays native-local. A sole-root caller can still select it by name or with explicit `mount(default)`, while plain children use ordinary native attachment. Typed selectors and unpacked selector lists retain their current form. A forward under the chosen `with header():` targets that invocation's public key, even if another header advertises the same key.

The accepted theme sketch opts in by wrapping the authored panel and its caller content in one theme scope. The peer that omits the scope uses normal toolkit styling. Keeping authored context with a routed child preserves its theme lookup and state. Grip's existing `use_grip()` subscription path supports live edits and preset changes. Schema fields and registration details remain deferred.

### Runtime and attachment contracts

Root collection preserves emission order and provenance through nested component calls. Stopping at native roots keeps native descendants out of the eligibility test, and a disallowed structural slot still rejects when it contributes alongside an eligible root. Per-term public lookup precedes sole-root native-local lookup. Native fallback follows the advertised scan. Inference picks one root before the backend chooses each child's type-appropriate attachment. Distinct anchors retain authored positions, and resolved attachment identity combines aliases for capacity checks. Caller ownership remains independent of placement.

Transactional completion offers a prepublication hook. Direct stages a body today and then commits its frame before recursive reconciliation, so the proposed pre-write group remains a prototype obligation. The draft preserves mode-specific handling of unexpected native faults after apply begins. The existing paired fixture observes projected UI in Transactional Mode, so the proposed acceptance evidence correctly requires mounted attachment observations in both modes. `tests/test_direct_mode_parity.py:23–105`.

## 3. Risks and next action

Specify the shared anchor merge order and re-trace P2-1. Direct staging and Transactional access to host planning facts remain the principal feasibility checks for implementation.
