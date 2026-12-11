# AuthoredContainerMountDesign — CONSISTENCY-AXIS REVIEW

**Review object:** `dev-docs/AuthoredContainerMountDesign.md` and its `dev-docs/README.md:275–278` index entry at `6b7f10da61c90a9211fdef25f76df6b920809460`. Draft design gate.  
**Baseline:** `pyrolyze` `6b7f10da61c90a9211fdef25f76df6b920809460`, `grip-pyrolyze` `dcce831e405a47e64a197e3793438287a38cbb89`, `pyrolyze-qt6` `677d1a569f27ecfc98720892349a0ac40a7b8621`, `pyrolyze-tk` `f9f7779105f74a786213375e446875656d135ad4`. All four HEADs matched at entry and exit. Sources were read from the pinned commits.  
**Date:** 11 December 2026, Australia/Sydney.  
**Axis:** Consistency across the draft, controlling requirements, Python surface, and runtime contracts. Fresh same-axis reviewer verifying prior findings on an operator-authorized redesign. Independent, adversarial, read-only. The parallel axis did not inform this report. Filed verbatim by the lane owner.

**Verdict: GO** — zero blocking findings and one P3 documentation finding.

---

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Round 3 Consistency P2-1 | Merge caller streams by authored ancestry at the terminal anchor. | Traced two inner `actions` children and two outer alias children to one header anchor. Fresh mount, inner staged with outer retained, and outer staged with inner retained all produce inner pair then outer pair. Each pair keeps its own order and identity. Design lines 129–141, 349–353. | Closed |
| Round 3 Consistency P3-1 | Include selector changes in the future transform and backend guide edits. | Both guides are listed for the plain-child exposed default and matched forward with a missing terminal target. The latter stops before `backup`. Design lines 372–375. | Closed |
| Round 2 Consistency P2-1 | Carry the original caller request into native validation. | Traced `actions` to Qt `menu_bar`. A `CQMenuBar` fits, a `CQLabel` causes rejection with the original request, and two aliases over capacity identify both requests. Design lines 193–215, 332–335. | Closed, no regression |
| Round 2 Consistency P3-1 | Distinguish the nested target, outer alias, and native owner in the future guide edits. | The selected `header()` owns its public `actions` key and the outer component owns `header_actions`. Both guide updates remain listed. Design lines 71–103, 368–375. | Closed, no regression |
| Round 1 Consistency P2-1 | Retain lookup scopes and replay complete requests. | A clean caller follows `backup → primary → backup` as declarations change. A still-declared forward with a lost target rejects. Adding a second default-capable root invalidates an inferred route. Design lines 151–159, 186–191, 336–342. | Closed, no regression |
| Round 1 Consistency P2-2 | Preserve Transactional legacy projection with no planner. | Bare and older contexts still project native-local named, explicit-default, and plain children. A new route missing necessary host facts rejects before publication. Design lines 247–255, 316–319. | Closed, no regression |
| Round 1 Consistency P3-1 | State the exposure default, show typed forwarding, and identify the affected guides. | Omitted `expose` remains native-local. The example uses `key=`, a typed `target=mount_key(...)`, and `expose=True` under the selected call. The component guide and mount reference remain listed. Design lines 71–79, 92–104, 368–371. | Closed, no regression |
| Round 1 Consistency P3-2 | Identify the actual Direct render method. | `_render_component_fiber()` remains the admission and body-adoption entry point. Design line 22 and `src/pyrolyze/runtime/direct.py:1926–1944,2003–2045`. | Closed, no regression |

## Changed-range analysis

The range from `997d49d045640d58bec832e5c91b04e8f7e77f3d` adds helper versus caller provenance before placement, preserves native-local discovery at its original host, and assigns explicit forwards to the outer component that authored them. It defines the cross-caller merge at one anchor, adds self-target and caller-sibling cases and a paired ordering case, and expands the future guide edits. Each change maps to an outstanding disposition in `dev-docs/AuthoredContainerMountDesign-ReviewCheckpoint.md:29–47`. No unrelated design change or new architectural root cause surfaced.

## 0. Evidence base

- Read the draft, index, accepted requirements and checkpoint, stopped design checkpoint and Round 3 Consistency report. Read the public component, layout, mount, and runtime-mode guides and both API design rules. Compared the native-tree and anchor rules in `dev-docs/MountAdvertsDagBuilder.md:297–375,473–569` and staging boundaries in `dev-docs/DirectModeDesign.md:225–269,311–357`.
- Traced Transactional provenance, projection, and completion in `src/pyrolyze/runtime/context_state_lcm/container_slot_context.py:17–123`, `_support.py:411–424,632–735`, and `render_completion.py:442–465,652–697,1394–1433`. Traced Direct collection, body adoption, and flattening in `src/pyrolyze/runtime/direct.py:1142–1267,1926–2045,2175–2223,2821–2851`.
- Checked selector typing and native routing in `src/pyrolyze/api.py:91–186,221–231,266–275,364–386`, `src/pyrolyze/backends/mountable_engine.py:1418–1668,1800–1835`, and `src/pyrolyze/backends/mounts.py:761–766`. Read `tests/test_direct_mode_parity.py:23–105,570–623`, `tests/test_generic_backend_mount_advert_readable.py:149–184`, the Qt and Tk host paths and generated mount specifications, and Grip's subscription path in `src/grip_pyrolyze/core.py:173–234`.
- Read the prescribed diff. `git show --stat` listed only the design document in the target commit. `git show --check` reported no whitespace errors. No builds or tests ran.

## Problem, requirement provenance, and scope

The operator requested one authored `with` invocation that emits sibling roots and routes caller children in both modes. Both pinned runtimes impose a single authored root. The operator authorized preserving current mount ownership and inner-before-outer order, and clarified that conditional mounts can appear and disappear under the existing route-failure rule. The accepted requirements govern lookup order, aggregate pre-apply validation, identity, parity, and opt-in reactive theming. `dev-docs/AuthoredContainerMountRequirements.md:28–144`.

The editable package consists of the design, index, and review evidence. Accepted requirements, compiler and runtime code, tests, Grip, and backend members were read-only references. `AppContextStore.provide()` and both native hosts' `configure_store` invocation before `RenderContext` construction provide an existing seam to try for host planning facts. Tk's documented geometry conflict and generated `pack` and `grid` specs provide a concrete feasibility case. The design starts with available metadata and leaves the need for a validation hook to the prototype. No new dependency work is a design-gate prerequisite. `src/pyrolyze/runtime/app_context.py:36–70`, Qt `src/pyrolyze_qt6/native_host.py:278–337`, Tk `src/pyrolyze_tk/native_host.py:333–383`, and `docs/guide/troubleshooting.md:586–602`.

The preexisting mount reference discrepancy remains a separate follow-up. It documents `name=` and a bare string in `mount(...)`. The API takes `key=` and requires a `SlotSelector`. Copying the example can fail before routing. A reference edit can use `key=` and `mount_key(...)`. This does not block the design. `dev-docs/AuthoredContainerMountRequirements-ReviewCheckpoint.md:55–62`.

## 1. Findings

### [P3-1] The implementation-time guide list omits the author-facing layout walkthrough

`dev-docs/AuthoredContainerMountDesign.md:368–375` covers four guides but omits `docs/guide/layout-and-mount-points.md:578–644`, which the component guide directs authors to for mount behavior at `docs/guide/components.md:96–97`. The layout walkthrough gives broad instructions to declare the advert inside a native container and says unqualified children follow native defaults. Its `ComponentRef` example still works, but an author following those instructions for a new authored `with` panel can omit `expose=True` and leave a nested destination invisible, or expect an unqualified child to bypass an exposed default. The accepted distinctions are in `dev-docs/AuthoredContainerMountRequirements.md:39–58`.

Include the layout walkthrough in the design's implementation-time documentation list. Preserve its local example and identify that scope in the prose. Close by walking from the component guide to the layout guide and checking that the resulting instructions show how to expose a nested destination, consume it with a typed key, and route a plain child to an exposed default.

## 2. Invariant analysis

### Python surface

A panel can declare `advertise_mount(key="body", target=Tk.mounts.pack, default=True, expose=True)` in a native frame. Its caller can select `mount(mount_key("body"))`, use `mount(default)`, or emit plain children. Without exposure, a sole-root authored caller can still use a native-local named or explicit-default advert. Its plain children use the ordinary native attachment. Explicit and unpacked selector lists preserve term order, with public lookup before native-local lookup for each term and native attachment fallback after the advert scan. The selected forward belongs to the outer authored component and targets the particular nested invocation even when a peer exposes the same key. The design retains one authoring entry point and keeps registration and runtime metadata separate. `dev-docs/AuthoredContainerMountDesign.md:71–147`.

The accepted theme sketch wraps the panel and its caller content in the same authored theme scope. Omitting that scope gives the peer toolkit styling. The stateful child retains the authored theme context when routed to another native host, and Grip's existing subscription path supports live changes. The appearance fields and registration details remain deferred. `dev-docs/AuthoredContainerMountRequirements.md:260–309`, `dev-docs/AuthoredContainerMountDesign.md:288–304`.

### Ownership, placement, and parity

Traced a caller frame advertising `actions` and a separate caller-supplied frame advertising the same key. Neither contributes `actions` to the recipient's public surface, including when that frame is retained under a previous placement. A native-local advert stays within its native host boundary. A forward in the recipient's own layout can still publish the selected nested invocation's key. This keeps discovery on authored inputs and allows conditional disappearance to invalidate a previously selected route. `dev-docs/AuthoredContainerMountDesign.md:53–59,71–97,143–159,343–348`.

At a shared anchor, the owner ancestry fixes the stream order before native grouping. With two anchors on one attachment and an authored child between them, reverse caller emission across the anchors still puts the authored child between their buckets. Capacity counts both buckets at the resolved attachment. This matches the existing native router's anchor buckets, the engine's ordered attachment grouping, and the legacy nested projection in both runtimes. `dev-docs/AuthoredContainerMountDesign.md:129–141,193–215`, `src/pyrolyze/backends/mountable_engine.py:1474–1507,1800–1835`, and `tests/test_direct_mode_parity.py:570–623`.

The candidate rule groups a pending provider rename with its caller's pending selector update, includes retained participants, and rejects a lone invalid half before publication or native writes. Transactional completion provides a prepublication seam. Direct currently reconciles after its frame commit and can detect invalid root cardinality after that point, so pre-write staging remains a real feasibility obligation. The proposed evidence calls for mounted observations in both modes because the current paired harness observes projected UI in Transactional Mode. `dev-docs/AuthoredContainerMountDesign.md:161–182,193–219,223–272,308–360`.

## 3. Risks and next action

File the draft-gate GO with P3-1 as an implementation-time documentation follow-up. The first implementation proof still needs to establish the Direct pre-write staging seam and access to the host's attachment and root-admission facts in Transactional Mode.
