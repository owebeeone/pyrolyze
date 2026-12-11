# AuthoredContainerMountDesign — CONSISTENCY-AXIS REVIEW

**Review object:** `dev-docs/AuthoredContainerMountDesign.md:1–413` and `dev-docs/README.md:275–278` at `599482ee613776bb0387a432afbbd90f3251a7d3`. Draft design gate.  
**Baseline:** `pyrolyze` `599482ee613776bb0387a432afbbd90f3251a7d3`, `grip-pyrolyze` `dcce831e405a47e64a197e3793438287a38cbb89`, `pyrolyze-qt6` `677d1a569f27ecfc98720892349a0ac40a7b8621`, `pyrolyze-tk` `f9f7779105f74a786213375e446875656d135ad4`. All four HEADs matched at entry and exit. Sources were read from the pinned Git objects.  
**Date:** 11 December 2026, Australia/Sydney.  
**Axis:** Consistency across the draft, accepted requirements, Python surface, and runtime contracts. Fresh same-axis reviewer verifying inherited findings. Independent, adversarial, read-only. The parallel axis did not inform this report. Filed verbatim by the lane owner.

**Verdict: GO** — zero blockers and two P3 findings. No new architectural root cause found.

---

## Prior-finding closure table

| ID | Disposition | Original sequence traced | Status |
| --- | --- | --- | --- |
| Ownership Safety P2-6 | One logical lifetime with per-native-output placement | Label and button start under one host. Only the button moves while the caller is clean. The caller then updates both outputs, an invalid move retains both accepted placements, and removal detaches both outputs with one cleanup. Design lines 45–54, 278–301, 369–375. | Closed at the draft gate |
| Ownership Consistency P3-1 | Extend the layout walkthrough | Follow the component guide to the existing native-local `ComponentRef` example. The design explicitly adds exposure, typed keys, and the exposed default for ordinary caller children. Design lines 390–400. | Closed |
| Previous Round 3 Consistency P2-1 | Merge streams at a shared anchor by authored ancestry | Two inner children precede two outer forwarded children at mount and after either stream rerenders independently. Each pair retains its emission order and identity. Design lines 133–145, 364–368. | Closed, no regression |
| Previous Round 3 Consistency P3-1 and Round 2 Consistency P3-1 | Carry scope and selector distinctions into the guides | `header_actions` belongs to the outer author and targets the selected nested `actions`. The future guides cover typed forwarding, plain exposed defaults, and rejection at a matched forward with a missing target. Design lines 96–108, 390–400. | Closed, no regression |
| Previous Round 2 Consistency P2-1 | Preserve request provenance through native preflight | A selected `actions` route that rejects the child type still names the original request. Two aliases exceeding one attachment’s capacity identify both implicated requests. Design lines 197–219, 347–350. | Closed, no regression |
| Previous Round 1 Consistency P2-1 | Replay complete requests against affected scopes | A clean caller follows `backup → primary → backup`. A still-matched broken forward rejects. Adding a second default-capable root rejects an affected inferred route. Design lines 155–163, 188–195, 351–357. | Closed, no regression |
| Previous Round 1 Consistency P2-2 | Keep legacy Transactional projection without host planning facts | A bare or older context still handles legacy named, explicit-default, and plain children. A new route missing required facts rejects before publication. Design lines 244–259, 331–337. | Closed, no regression |
| Previous Round 1 Consistency P3-1 and P3-2 | Keep the exposure default, typed forward, and current Direct entry point explicit | Omitted `expose` is native-local, the forward uses `key=` and `mount_key(...)`, and Direct admission and body adoption still reach `_render_component_fiber()`. Design lines 22, 75–83, 96–108. | Closed, no regression |

## Changed-range analysis

The diff from `6b7f10da61c90a9211fdef25f76df6b920809460` adds a placement per native emission, retains logical ownership and lifecycle above those placements, and extends the paired scenario and layout-guide plan. Public discovery still uses authored provenance before placement. The previous self-target and sibling-target counterexamples still fail because caller-supplied frames contribute nothing to the recipient’s public surface. The selector precedence, anchor merge, and unavailable-planning-facts rules remain intact. `dev-docs/AuthoredContainerMountDesign.md:45–71,85–101,117–151,251–259,358–375,398–400`.

## 0. Evidence base

- Read the design and index, ownership remediation plan and originating Consistency report, accepted requirements and checkpoint, both API design rule documents, and the component, layout, mount, and runtime-mode guides. Compared natural-tree discovery, anchor ordering, and identity in `dev-docs/MountAdvertsDagBuilder.md:297–375,473–569` and native synchronization and staged failure boundaries in `dev-docs/DirectModeDesign.md:225–269,311–357`.
- Traced Transactional provenance and preparation in `src/pyrolyze/runtime/context_state_lcm/container_slot_context.py:17–123`, `_support.py:411–424,632–735`, and `render_completion.py:442–465,652–697,1394–1433`. Traced Direct through `src/pyrolyze/runtime/direct.py:1142–1267,1926–2045,2173–2223,2673–2851,2882–2909`. Checked selector typing, anchor routing, capacity, and the paired fixture in `src/pyrolyze/api.py:91–186,364–386`, `src/pyrolyze/backends/mountable_engine.py:479–540,1418–1668,1800–1835`, `src/pyrolyze/backends/mounts.py:761–766`, and `tests/test_direct_mode_parity.py:23–105,570–623`.
- Checked the pinned Qt and Tk host entry points and generated attachment metadata, and the Grip subscription path. The prescribed `git diff` and `git show --stat` accounted for the changed draft and prior review evidence. `git show --check` reported no whitespace errors. No builds or tests ran.

## Problem, requirement provenance, and scope

The operator requested one authored `with` invocation that emits sibling roots and routes caller content in both modes, including mounts that appear and disappear through ordinary conditional renders. Both pinned runtimes impose the current single-root admission rule. The accepted requirements authorize per-child routing, independent forwarding updates, aggregate pre-apply rejection, retained state, and optional reactive Grip theming. `dev-docs/AuthoredContainerMountRequirements.md:28–144`.

The design, index, and review evidence are the editable package. Accepted requirements, compiler and runtime code, tests, Grip, and both native backends supplied reference evidence. The existing `AppContextStore.provide()` and Qt and Tk `configure_store` entry points provide a route to try for read-only planning input. The Tk `pack`/`grid` conflict provides a concrete test of whether existing metadata suffices. Any additional hook depends on that prototype. Direct can start by extending its existing frame staging over affected participants. No dependency changes or new infrastructure are required for this draft gate. `src/pyrolyze/runtime/app_context.py:36–70`, Qt `src/pyrolyze_qt6/native_host.py:278–337`, Tk `src/pyrolyze_tk/native_host.py:333–383`, `docs/guide/troubleshooting.md:586–602`.

The existing mount reference discrepancy remains a separate follow-up. Its `name=` and bare-string `mount(...)` examples can fail at the public API boundary. Correcting them to `key=` and `mount_key(...)` would repair the guide. The design uses the supported forms, and the discrepancy does not block it. `dev-docs/AuthoredContainerMountRequirements-ReviewCheckpoint.md:55–62`.

## 1. Findings

### [P3-1] The split-placement evidence omits native-local resynchronization with a clean routed caller

The paired sequence at `dev-docs/AuthoredContainerMountDesign.md:369–375` drives provider moves and caller renders. It leaves the independent native-local resync path unexercised. After the button moves to host B, change the direction of a host-local Qt box layout attached to B while the route and toolbar stay clean. A create-only change makes Direct resync the layout’s parent. The pinned sync enumerates its logical child fibers and the engine replaces the host’s attachment set from those entries. If the implementation retains that enumeration at this call site, it can drop the routed button despite correctly passing the proposed move, rerender, rejection, and removal sequence. Direct’s full host projection is responsible for preserving all accepted children on each sync. The draft’s full-attachment rule already covers the invariant. Extend the existing paired scenario with the native-local update and assert that the accepted button stays attached once and in order, the label stays on A, the caller stays clean, and cleanup still runs once. `dev-docs/AuthoredContainerMountDesign.md:197–211,278–301`, `src/pyrolyze/runtime/direct.py:2673–2704,2846–2851`, `src/pyrolyze/backends/mountable_engine.py:527–540`, Qt `src/pyrolyze_qt6/_generated/family_6c61796f757473_0000.py:51–61`.

### [P3-2] The theme plan omits the backend field-support documentation

The accepted requirements allow a backend to ignore unsupported schema fields and require each backend to document the fields it supports. The design specifies the fallback and tests visible updates, but a backend could satisfy the proposed evidence and leave authors unable to tell whether an unchanged property is an intentional fallback or an integration fault. Add each backend’s supported-field documentation to the future theming deliverables. At that checkpoint, cross-check the docs against the fields applied and the unsupported field exercised in the shared fixture. The exact schema and mappings remain deferred. `dev-docs/AuthoredContainerMountRequirements.md:135–138,361–368`, `dev-docs/AuthoredContainerMountDesign.md:311–319,376–400`.

## 2. Invariant analysis

### Python surface

A panel author can declare `advertise_mount(key="body", target=Tk.mounts.pack, default=True, expose=True)` in a native frame. Callers can select it with `mount(mount_key("body"))`, explicitly select `mount(default)`, or emit ordinary children. Omitted exposure preserves native-local behavior, including a sole root’s named and explicit-default fallback and its ordinary attachment for plain children. Positional and unpacked selector lists preserve term order. Each term checks public and eligible native-local adverts before the existing native fallback. The typed forward under `with header()` selects that invocation even when a peer offers the same name. The existing slotted function remains the sole authoring entry point. `dev-docs/AuthoredContainerMountDesign.md:75–151`, `src/pyrolyze/api.py:175–186,364–386`.

The accepted theme sketch puts the panel and supplied widgets under the same authored scope. Omitting the scope gives the peer normal toolkit styling. Grip’s pinned subscription path supports live changes, and a routed child retains its authored scope across a host move. `dev-docs/AuthoredContainerMountRequirements.md:260–309`, `dev-docs/AuthoredContainerMountDesign.md:303–319`, Grip `src/grip_pyrolyze/core.py:173–234`.

### Placement, projection, and failure parity

Separate eligibility and caller collection preserve mixed-root rejection, source order, and the application entry point’s own root policy. Advert discovery stops at the native boundary. The local native inputs below a moved emission continue to use that emission’s own native projection, and the host’s local anchors keep their original ordering. An inferred default chooses a root and still resolves the native attachment per child type. Shared anchors merge by authored caller ancestry, while capacity is checked at the effective attachment across keys. `dev-docs/AuthoredContainerMountDesign.md:28–83,117–151,197–211`.

The Transactional path keeps accepted slots under their original owner and publishes only the validated projected tree. Direct’s one logical toolbar keeps its hooks, dirty state, and effects while per-output placements identify both old and new hosts. In the required sequence, moving only the button uses retained emissions, the independent caller rerender prepares both outputs, a determinably invalid move discards the candidate, and removal detaches both emissions with one effect cleanup. Both modes preserve the prior roots and caller state on rejection. Unexpected toolkit faults retain their documented mode-specific behavior. The paired harness needs mounted observations in both modes because its current Transactional snapshot observes projected UI. `dev-docs/AuthoredContainerMountDesign.md:165–223,225–301,369–382`, `docs/user/Runtime_Modes.md:182–196`, `tests/test_direct_mode_parity.py:47–76`.

## 3. Risks and next action

File the draft-gate GO and carry the two P3 items into implementation evidence. The first implementation proof still needs to establish Direct pre-write staging and access to attachment and root-admission facts in Transactional Mode.
