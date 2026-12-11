# AuthoredContainerMountRequirements — CONSISTENCY-AXIS REVIEW

**Review object:** `dev-docs/AuthoredContainerMountRequirements.md` and its draft index entry in `dev-docs/README.md` at Pyrolyze `738c792d8369f4fb6175b4ec045c7b1af8083338`.  
**Baseline:** Pyrolyze `738c792d8369f4fb6175b4ec045c7b1af8083338`, Grip Pyrolyze `dcce831e405a47e64a197e3793438287a38cbb89`, Pyrolyze Qt 6 `5ab783fa59728b7de0e5f1dc11ef2a8b25e24f59`, and Pyrolyze Tk `bef81a99b1ba996b6f677f86743e65598ed79b8d`. Repository evidence came from pinned Git objects.  
**Date:** 2026-12-11 Australia/Sydney.  
**Axis:** Consistency of the requirements, controlling contracts, Python authoring surface, and acceptance scenarios. Independent, adversarial, read-only. The other axis runs in parallel. This verdict relies on this review’s evidence alone. Filed verbatim by the lane owner.

**Verdict: NO-GO** — Two bounded P2 requirements defects block acceptance. The prior Consistency findings close on their original counterexamples. I pre-commit to GO on a revision that resolves P2-6 and P2-7 as specified.

---

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| P2-1 | Preserve sole-root native-local routing and explicit public-default precedence. | A sole frame’s named `body` key and explicit `mount(default)` still select its local `pack(side="left")` advert and anchor when there is no matching public route. A plain child uses ordinary attachment. An exposed default wins for plain children and the `default` term. Draft lines 43–64, 88–97, 313–325. | Closed |
| P2-2 | Use typed named selectors at consumer sites. | Workspace, forwarding, and portable-panel consumers use `mount_key(...)`. String declarations are accepted by the pinned `advertise_mount` API. Draft lines 177–226, 269–287. Public API lines 175–186, 266–267, 364–386. | Closed |
| P2-3 | Separate the Tk routing demo from the portable panel. | The Qt and Tk theme variants use the same `portable_widgets.workspace_panel` and app-owned `APP_THEME`. Tk-native widgets are confined to the attachment demos. Draft lines 175–215, 254–304, 346–353. | Closed |
| P2-4 | Resolve selector lists in order with public precedence per term. | `(mount_key("wide"), default)` selects the sole root’s local `wide`; reversal selects the exposed default. A missing first key falls through to the second. Scenario 9 covers both list forms and migration to public routes. Draft lines 57–64, 354–360. | Closed for the original counterexample |
| P2-5 | Order by final advert anchor and count capacity by attachment. | Emitting `B` for a later anchor before `A` for an earlier anchor yields `A`, authored label, `B`. Two aliases of one anchor preserve caller order, and both contribute to capacity at the shared attachment. Draft lines 65–84, 333–338, 361–365. | Closed |
| P3-1 | Explicitly reject mixed eligible and structural roots and identify the superseded guide clauses. | An empty body with zero roots, a keyed-only root producer, and a direct root followed by a keyed root producer all fail admission. The draft identifies the component-guide rule and table and preserves host admission. Draft lines 28–38, 322–327. | Closed |
| P3-2 | Give the portable example a single application root and sibling-capable hosts. | Both entry components present one outer `column`. Each workspace invocation emits beneath a column with a sibling-capable layout. Draft lines 256–264, 280–304. Qt host lines 76–85. | Closed |
| P3-3 | Observe edited local state and Pyrolyze identity after both live theme operations. | The routed action changes its counter before a Grip edit and a preset change. Scenario 8 checks identity, edited state, placement, and order, so remounting a static look-alike cannot pass. Draft lines 274–287, 346–353. | Closed |

## Changed-range analysis

The range `6d4756e31d9abf2d069b5c1d85dd4b976a29d810..738c792d8369f4fb6175b4ec045c7b1af8083338` adds the mixed-root rule, selector-list resolution, final-anchor ordering, and candidate validation for forwarded bindings with clean callers. It revises scenarios 3 and 7 and adds scenarios 9 and 10. The draft index remains unchanged. The other files in the target commit record prior review and remediation evidence.

The new instruction to use the inferred attachment directly introduces P2-6. The interaction of the new selector-list and forwarded-validation clauses exposes P2-7. Both concern the observable behavior of the resolver already required by the draft. Each can be corrected in requirements and acceptance text. No new architectural root cause was found.

## 0. Evidence base

- Initial and final `git rev-parse HEAD` checks matched all four pins. The scoped `git diff`, target `git show --stat`, and scoped `git show --check` completed successfully. Review evidence came from `git show <pin>:<path>` and pinned `git grep`. No tests or builds were run.
- The cold walkthrough used the full draft, `docs/guide/components.md:77–105,249–369,396–425`, and `docs/user/Mount_And_Mount_Points.md:14–73,113–198`. I then read the prior Consistency report and remediation plan and checked the index at `dev-docs/README.md:274–279`.
- Contract checks used `docs/guide/state.md:25–83,273–398,859–929`, `docs/guide/layout-and-mount-points.md:121–137,578–659`, `docs/user/Runtime_Modes.md:133–196`, `docs/user/Components_Containers_And_Function_Semantics.md:17–45`, `dev-docs/ApiDesignRules.md:11–83`, `dev-docs/SemanticUiLibraryDesignRules.md:14–82`, and `dev-docs/MountAdvertsDagBuilder.md:102–145,447–470`.
- Baseline traces used `src/pyrolyze/api.py:175–186,221–231,266–267,364–386`, `src/pyrolyze/runtime/context_state_lcm/container_slot_context.py:74–123`, `src/pyrolyze/runtime/direct.py:2003–2045`, `src/pyrolyze/backends/model.py:219–232`, `src/pyrolyze/backends/mountable_engine.py:1418–1668,1800–1835,1861–1907`, and `src/pyrolyze/backends/mounts.py:761–766`. I traced the paired harness and root gate at `tests/test_direct_mode_parity.py:1–105,445–490` and advert order at `tests/test_generic_backend_mount_advert_readable.py:76–184`.
- Reference-member traces used Grip Pyrolyze `src/grip_pyrolyze/core.py:87–117,173–210`, Qt `src/pyrolyze_qt6/native_host.py:76–85,250–301` and `src/pyrolyze_qt6/_generated/family_507953696465362e517457696467657473_0008.py:1348–1442`, and Tk `src/pyrolyze_tk/native_host.py:300–355` and `src/pyrolyze_tk/_generated/family_746b696e7465722e74746b_0003.py:72–157,231–272`.

## Problem, requirement provenance, and scope

The operator requested one authored `with` component that builds a multi-level panel and exposes title accessory, actions, body, and footer mounts. The agreed contract includes explicit exposure and forwarding from a specific nested invocation, explicit defaults, and inference when exactly one root offers a native default. It also calls for optional live Grip edits and presets with a shared appearance schema across backends. Proposed Python examples are authorized. The runtime, implementation tests, Grip integration, native backends, and adjacent window work are reference-only.

Both pinned runtimes impose the authored one-root gate. The paired fixture shows two valid sibling emissions failing when invoked as an authored container. Passing a `ComponentRef` into a helper can place content at a native site today, but requires a separate content callable and leaves the requested inline `with` use unmet. The existing authoring API already has typed keys and ordered selector lists. Backend metadata already describes default mount priority, accepted child types, and mount capacity. The requested routing behavior can use these contracts without changing a backend interface or requiring Grip or a native host to verify the resolver independently. [Component guide](../docs/guide/components.md#reusable-pieces-that-take-other-components), [paired fixture](../tests/test_direct_mode_parity.py#L445), [mount engine](../src/pyrolyze/backends/mountable_engine.py#L1861).

The pinned Grip model and taps provide edit and preset operations with `update` and `set`. Both hosts allow installation of the app-owned Grip session before initial render. These are supported routes for the illustrative theme example. The exact schema and provider and registration mechanisms remain open. [State guide](../docs/guide/state.md#state-with-grip).

### Reference follow-up

The mount reference currently lists `name=` and illustrates `mount("body")`. The pinned signature uses `key=`, and the selector validator rejects strings. Updating the reference to use the documented typed selector pattern would prevent copy-and-paste failures. The draft examples already use the compatible forms, so this is a nonblocking reference correction. [Mount reference](../docs/user/Mount_And_Mount_Points.md#advertising-mount-points-advertise_mount), [public API](../src/pyrolyze/api.py#L364), [layout guide](../docs/guide/layout-and-mount-points.md#your-own-layout-component-with-named-places).

## 1. Findings

### [P2-6] The inferred default treats a root’s native default as one attachment

**Location and invariant.** Draft lines 50–56 and 322–325. The authored-container resolver must infer a root when exactly one root offers a native default, then preserve the native default behavior for children of that root. The backend chooses the first compatible default mount for each child. A root can have several such mounts. The Qt guide demonstrates this explicitly with menu bar, status bar, and central widget attachments on one `QMainWindow`. [Layout guide](../docs/guide/layout-and-mount-points.md#what-a-mount-point-is), [mount engine](../src/pyrolyze/backends/mountable_engine.py#L1895).

**Counterexample and impact.** Under a parent that accepts siblings, use a fixture with an authored helper emitting one leaf and one root with separate native defaults for distinct menu and content child types. Neither root exposes a default. Emit one child of each type in the caller body. Exactly one root offers native defaults. Applying that root’s native default rules accepts both children at separate attachments. Selecting one attachment directly for the whole invocation rejects a valid child or forces authors to add explicit routes. The Tk frame-and-label example and scenario 3 do not distinguish these outcomes.

**Correction and closure.** State that inference selects the unique root with native default rules, and that ordinary native default resolution on that root selects the attachment for each child. Keep the rejection rules for unavailable or incompatible destinations. Extend scenario 3 with one leaf and a root offering type-specific defaults. Assert that two compatible child types reach their respective native mounts for both unqualified children and explicit `mount(default)` in both modes.

### [P2-7] Selector fallback has no defined result when an advertised forward loses its target

**Location and invariant.** Draft lines 43–49, 57–75, and scenarios 7 and 9 at lines 339–345 and 354–360. The authored-container resolver must give a deterministic result when an ordered selector request reaches an independently updated forwarded target. The draft requires both ordered alternatives and validation of live forwarding dependencies even when their caller remains clean.

**Counterexample and impact.** The outer component forwards one header’s `actions` key as `primary` and separately exposes a viable `backup`. A clean caller has a stateful child under `mount(mount_key("primary"), mount_key("backup"))`. Only the chosen header rerenders and removes its terminal `actions` mount. The outer `primary` declaration still exists. One reading treats the unresolved forward as a missing term and selects `backup`. Another treats the declaration as the first matching term, rejects the target update, and preserves the old host. Scenario 7 provides only the forwarded selector. Scenario 9 removes the advertised key itself. Both readings pass those cases and differ on placement, diagnosis, and whether the update commits.

**Correction and closure.** Define when a forwarded alias counts as a match after its terminal key disappears. If the absence makes the term missing, a viable later alternative should receive the child. If the declaration counts as a match even with an absent terminal key, explicitly specify that this invalidates the request before later alternatives. Exercise the selected policy in both modes with a clean caller, an independently invalidated target, and a viable backup. Verify placement, preservation of caller state, and the documented outcome when no backup exists.

## 2. Invariant analysis

- **Eligibility and host admission.** The draft now rejects zero roots and any contributed structural root, including mixed candidates. Emission order and the enclosing parent’s cardinality remain in force. The application host’s separate root gate still applies.
- **Visibility and selector order.** The workspace can expose descendant destinations without exposing unrelated nested public surfaces. A forward names one child invocation and one key. The two-instance test distinguishes the chosen header from a peer exposing the same key. Sole-root native-local advertisements retain their anchor and explicit default semantics.
- **Validation and ordering.** A known type violation during a candidate host move rejects the candidate as a unit. Multiple keys cannot bypass attachment capacity. Shared aliases preserve caller order at their final anchor, while distinct anchors preserve authored order. Unexpected native failures remain governed by the runtime mode rules.
- **Appearance and state.** The same portable panel calls and appearance data reach Qt and Tk through backend registration. The scoped Grip read can propagate an edit and preset while the routed child retains identity and local state. The unthemed peer stays outside the illustrated theme scope. Unsupported fields can be ignored individually while supported fields still apply.

## 3. Risks and next action

Resolve the two routing decisions in the requirements and their paired acceptance scenarios, then re-review the amended draft. Implementation evidence will still need to observe effective attachments and native appearance through the specified hosts.

## Surface

1. **Expose.** Declare `advertise_mount("actions", target=Tk.mounts.pack(side="left"), expose=True)` in the owning native container. Omission of `expose` keeps the native-local behavior. `default=True` is an explicit opt-in and selects a public default when used with exposure.
2. **Consume.** Use `with workspace("Workspace"):` and `with mount(mount_key("actions")):` for named children. Plain children use the exposed or inferred default. The draft requires the same result through a component parameter typed `ComponentRef[[str]]`. P2-6 affects inferred defaults on roots with child-type-specific attachment rules.
3. **Forward.** Inside the selected `with header():` body, declare `advertise_mount("header_actions", target=mount_key("actions"), expose=True)`. The outer caller selects `mount_key("header_actions")`. A forward whose only destination disappears is covered by rejection and recovery in scenario 7. P2-7 affects the case where the caller also specified a viable backup.
4. **Opt into and out of theming.** Install the app model’s Grip session with `configure_store`, read `APP_THEME` on its own assignment, and apply the proposed `theme_scope` around the themed region. The tap supports an edit with `update` and a preset with `set`. Mount `portable_dashboard` for ordinary toolkit appearance without a theme scope or theme-specific subscription. Close the UI root before closing the model-owned Grok. [State guide](../docs/guide/state.md#state-with-grip).
