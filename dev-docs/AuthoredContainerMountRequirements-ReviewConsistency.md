# AuthoredContainerMountRequirements — CONSISTENCY-AXIS REVIEW

**Review object:** `dev-docs/AuthoredContainerMountRequirements.md` and its index entry in `dev-docs/README.md` at `6cde9cf7951a53fe0b09020ec6efad775a5b029b`. Draft requirements dated 2026-12-11.  
**Baseline:** Pyrolyze `6cde9cf7951a53fe0b09020ec6efad775a5b029b`, Grip Pyrolyze `dcce831e405a47e64a197e3793438287a38cbb89`, Pyrolyze Qt 6 `5ab783fa59728b7de0e5f1dc11ef2a8b25e24f59`, Pyrolyze Tk `bef81a99b1ba996b6f677f86743e65598ed79b8d`. Evidence came from pinned Git objects.  
**Date:** 2026-12-11 Australia/Sydney.  
**Axis:** Consistency of the requirements, their controlling contracts, and their Python authoring and acceptance examples. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: NO-GO** — Three P2 findings block requirements acceptance. Three P3 findings are nonblocking. I pre-commit to GO on a revision that resolves P2-1, P2-2, and P2-3 as specified.

---

## 0. Evidence base

- The initial and final `git rev-parse HEAD` checks returned the four SHAs above. `git show --stat` reported the new 276-line draft and one index insertion, at `dev-docs/README.md:275`. `git show --check` reported no whitespace errors. The review used inspection only, with zero tests or builds.
- The cold author walkthrough used the draft's examples at lines 100–231, `docs/guide/components.md:77–105,249–369,396–411`, and `docs/user/Mount_And_Mount_Points.md:14–73,113–198`. Further contract checks used `docs/guide/layout-and-mount-points.md:578–660`, `docs/user/Components_Containers_And_Function_Semantics.md:17–45`, `docs/guide/state.md:25–83,273–354,861–929,1194–1202`, `dev-docs/ApiDesignRules.md:11–83`, and `dev-docs/SemanticUiLibraryDesignRules.md:14–82`.
- Pyrolyze baseline checks used `src/pyrolyze/api.py:171–186,221–231,266–267,364–386`, `src/pyrolyze/runtime/context_state_lcm/container_slot_context.py:74–123`, `src/pyrolyze/runtime/direct.py:1159–1169,2003–2009,2030–2045`, and `src/pyrolyze/backends/mountable_engine.py:479–512,1448–1593,1616–1632,1861–1907`. Test evidence came from `tests/test_generic_backend_mount_advert_readable.py:76–184` and `tests/test_direct_mode_parity.py:1–105,445–490,682–772,832–891`. These were source inspections.
- Cross-repository checks used Grip Pyrolyze `src/grip_pyrolyze/core.py:87–117,173–195`, Qt `src/pyrolyze_qt6/native_host.py:76–85,250–301`, and Tk `src/pyrolyze_tk/_generated/family_746b696e7465722e74746b_0003.py:72–119,150–157,231–234,243–277` and `src/pyrolyze_tk/native_host.py:300–322`.

## Problem, requirement provenance, and scope

The operator requested an authored `with` component that can build a multi-level panel and receive caller content in title accessory, actions, body, and footer destinations. They agreed to explicit exposure through `advertise_mount`, explicit forwarding from a particular child invocation, an exposed default, and inference when exactly one emitted root has a native default. The operator also requested optional Grip-driven appearance updates by individual edit or preset, using one schema across Qt and Tk. Illustrative Python is acceptable.

The pinned one-root gate is concrete. Transactional Mode checks the count before appending caller emissions to the authored root. Direct Mode performs the same gate before assigning the caller body to the root. The paired fixture rejects a two-root authored container with caller content. The supported `ComponentRef` callback pattern lets a component put caller content inside its layout today, but it requires the caller to pass a separate component and leaves the requested inline `with` surface unmet. `src/pyrolyze/runtime/context_state_lcm/container_slot_context.py:74–108`, `src/pyrolyze/runtime/direct.py:2003–2009,2030–2045`, `tests/test_direct_mode_parity.py:445–490`, and `docs/guide/components.md:249–315`.

The authorized deliverables are the Pyrolyze requirements draft, index, and review evidence. Runtime, implementation tests, Grip, Qt, Tk, and adjacent window work are reference-only. The three blockers have draft-only remedies. Existing typed `mount_key` selectors cover the examples without widening selector validation. Existing app-owned Grip taps, `install_grip_session`, and assignment-form `use_grip` provide a documented path for single-field edits and preset replacement. The theme draft can use that path while leaving backend mapping and registration design open. Existing paired-mode tests establish the feasibility of exercising the same source in both runtimes. Acceptance should observe resolved attachments in both modes, since a Transactional raw emission dump alone cannot verify final routing. `docs/guide/state.md:323–354`, Grip Pyrolyze `src/grip_pyrolyze/core.py:87–117,173–195`, and `tests/test_direct_mode_parity.py:1–105`.

### Reference follow-up

The pinned mount reference documents `name=` and shows `mount("body")`, while the pinned API exposes `key=` and validates selector values. The layout guide documents the working `mount_key(...)` form. A separate guide correction would prevent authors from copying invalid existing usage. This discrepancy already exists and does not block this draft once its own examples use the supported selector form. `docs/user/Mount_And_Mount_Points.md:155–175,183–198`, `docs/guide/layout-and-mount-points.md:648–660`, and `src/pyrolyze/api.py:175–186,364–386`.

## 1. Findings

### [P2-1] Composite exposure rules leave existing single-root caller routes undefined

**Location:** Draft lines 32–48, 56–63, and scenario 1 at lines 238–239.

**Invariant and owner.** The Pyrolyze authored-container resolver must preserve supported single-root callers. The draft expressly promises preserved attachments and ordering and retained native-local advertisement behavior.

**Counterexample and impact.** A sole `Tk.CTtkFrame` declares `advertise_mount("body", target=Tk.mounts.pack(side="left"), default=True)` without the new option. In `with panel():`, caller content inside `with mount(mount_key("body")):` or `with mount(default):` reaches the same native advertisement today. The caller's entries are appended to the sole root's children, and native routing resolves both selectors against that root's advertisements. Unqualified content still takes ordinary native attachment. Under the proposed exposure rule the named caller route can instead be rejected, and applying native default inference to `mount(default)` can lose the explicit `side="left"` attachment. Testing `mount(default)` directly inside a generated frame, as scenario 1 allows, misses this regression. `src/pyrolyze/runtime/context_state_lcm/container_slot_context.py:88–108`, `src/pyrolyze/runtime/direct.py:2030–2045`, `src/pyrolyze/backends/mountable_engine.py:1522–1558,1570–1584`, and Tk `src/pyrolyze_tk/_generated/family_746b696e7465722e74746b_0003.py:72–91,116–119`.

**Correction and closure.** State `expose=False` as the default. Define the legacy single-root path for caller selectors, including the difference between `mount(default)` and unqualified content, and state its precedence relative to new explicit exposure. Preserve the rule that a nested authored component's newly exposed routes need explicit forwarding. Add a paired-mode scenario with a sole native root advertisement, a named caller selector, a caller `mount(default)`, and an unqualified control. Assert the legacy targets and order, then exercise the explicit exposed-default override separately.

### [P2-2] The examples silently widen the `mount` selector contract

**Location:** Draft lines 32–34, 166–173, 178–184, and 225–230.

**Invariant and owner.** The Pyrolyze authoring surface must use the existing public selector shape or expressly specify a compatible extension. The API and the current mount guide require `SlotSelector` values in `mount(...)`. `mount_key(...)` creates a selector for an advertised key. `src/pyrolyze/api.py:175–186,221–231,266–267`, `src/pyrolyze/runtime/direct.py:1159–1169`, and `docs/guide/layout-and-mount-points.md:648–660`.

**Counterexample and impact.** Follow the workspace example through `with mount("title_extra"):`. The bare string fails selector validation before routing can resolve the composite's advertisement. The same problem recurs in the forwarded-name usage and theme example. Even after implementing the stated composite routing rules, the examples require an additional selector change unless the draft uses the existing form. A global change would also alter documented native-local validation.

**Correction and closure.** Use `mount_key(...)` consistently at the consuming call sites and describe the distinction between an advertised key and its selector. If bare strings are intentional, state the compatible conversion boundary and the resulting behavior in native-local contexts. Walk the workspace and forwarding examples using the revised public shape, then assert that all named routes resolve in both modes and existing native-local validation is preserved.

### [P2-3] The portable theme example calls the Tk-only workspace

**Location:** Draft lines 73–78, 141–159, 212–230, and 259–263.

**Invariant and owner.** The proposed portable widget family must let the acceptance demo use identical author-facing widget source and theme data for Qt and Tk. Backend registration and rendering own native selection and appearance mapping. `dev-docs/SemanticUiLibraryDesignRules.md:27–46,61–71`.

**Counterexample and impact.** Run the illustrated `themed_dashboard` under Qt. Its visible `workspace` is the authored component using Tk frames, labels, and mount selectors. The illustrative `button` and `text` are portable call sites, but the panel path still selects Tk. Switching only the native bootstrap cannot produce a Qt panel or demonstrate shared theming for the panel roles. The operator allowed a proposed example, so this defect is the sketch's backend binding rather than missing current implementation.

**Correction and closure.** Give the theme sketch an unambiguous binding to an illustrative portable workspace callable, distinct from the Tk attachment demo. Show how the panel's heading, body and footer participate alongside caller-supplied text and buttons. Leave schema fields and the registration mechanism open. The acceptance scenario must exercise identical portable panel and child source on Qt and Tk and verify that both the panel and caller-supplied children respond to Grip changes in supported roles.

### [P3-1] The draft leaves the boundary of the one-root relaxation implicit

**Location:** Draft lines 5–9, 28–31, 45–49, and scenarios 1–3.

The existing authored-container rule rejects zero roots as well as two roots, and separately rejects a root contributed only by certain structural constructs. The draft authorizes sibling roots and ties missing-route diagnostics to supplied content. A conditional panel that emits zero roots with an empty caller body consequently has no specified result. The same gap leaves a future implementer to decide whether roots from keyed loops now qualify. State precisely which clauses of `docs/guide/components.md:317–321,365–369,403–411` will be superseded and state the intended zero-root and structural-root behavior. Close with a same-source scenario distinguishing supported siblings from any retained rejection conditions. `src/pyrolyze/runtime/context_state_lcm/container_slot_context.py:74–85` and `tests/test_direct_mode_parity.py:445–490,832–891`.

### [P3-2] The themed walkthrough omits the sibling-capable host needed by Qt

**Location:** Draft lines 28–31, 129–133, 221–230, and 259–263.

The native placement contract leaves host cardinality with the enclosing backend parent. The layout demo supplies such a parent. The named theme demo shows its three-root workspace directly inside a theme scope and supplies no enclosing host. Mounting that dashboard directly in the current Qt host fails its one-root requirement even after replacing its Tk-specific workspace binding. Show the portable dashboard beneath a sibling-capable parent inside a single application root, or explicitly show where a backend bootstrap supplies it. Close by tracing one native Qt root containing the three workspace siblings. Qt `src/pyrolyze_qt6/native_host.py:76–85,250–301`.

### [P3-3] Theme acceptance can pass after caller-child identity is lost

**Location:** Draft lines 85–88, 219–230, and scenario 8 at lines 259–265.

The theme integration must preserve caller-child Pyrolyze identity during appearance changes. The acceptance sketch contains static widgets and the scenario checks state, placement, and order without checking identity. A provider that recreates a child on each change could still display its unchanged Grip-backed value in the same position. Use a caller-supplied stateful child and observe its Pyrolyze lifecycle or identity across the individual edit and preset change. Close when both visible updates occur without another mount or an unmount of that child, and the child retains its edited state. The existing paired root-switch fixture demonstrates a lifecycle observation alongside state snapshots. `tests/test_direct_mode_parity.py:682–772`.

## 2. Invariant analysis

- **Exposure and inference.** For the shown frame/header/body/footer composition, more than one root has a native default, so the exposed `body` default is necessary. With the sibling label and frame example, only the frame has a default. A caller using only named routes has no need to select a default. The draft's rule ordering works in these cases. The legacy single-root exception is the counterexample in P2-1. Draft lines 28–49 and 127–210, and Tk `src/pyrolyze_tk/_generated/family_746b696e7465722e74746b_0003.py:116–119,150–157`.
- **Boundary and instance scope.** The nested `with header():` block identifies the forwarded invocation lexically. Two invocations can both advertise `actions`, and the forwarding call can be placed inside just one invocation's body. The outer name can differ from the inner name. Nothing in the prose requires global lookup or automatic traversal across another authored boundary. For acceptance, use two child invocations with the same key and observe that the forwarded route reaches the selected one. Draft lines 35–40, 50–52, 176–185, and 248–258.
- **State and failure.** The draft assigns retention of caller-child identity and committed placement to Pyrolyze and leaves native reuse on a move to the backend. That is coherent. Direct Mode distinguishes pre-mutation failures, which can recover with the previous UI intact, from native-operation failures, which can retire the root. The routing acceptance should therefore exercise a failed route selection after a successful mount, observe the old UI, and then recover. There is no need to require a new rollback guarantee for arbitrary native operations. Draft lines 45–49, 64–69, and 251–255, and `dev-docs/DirectModeDesign.md:154–169`.
- **Appearance ownership.** A model-owned Grip tap supports both an edit and a preset replacement through the same subscription. The draft keeps application authoring, backend registration, and runtime mapping distinct in prose. A backend ignoring an unsupported field can still update the supported fields from the same value. The exact fields, defaults, schema location, and provider mechanism remain deferred as authorized. Draft lines 71–98 and 267–273, and `docs/guide/state.md:273–354`.

## 3. Risks and next action

Revise the pinned draft and rerun the three blocking counterexamples against the revised prose and sketches. The patches can remain within the requirements document. Preserve the draft index status until the review verdicts are filed. Runtime feasibility of the new routing and visual mappings will need implementation evidence at a later checkpoint.

## Surface

1. **Expose a native mount.** Inside the owning native `with` block, call `advertise_mount` with its key and native `target`, adding `expose=True` for the authored public surface. Add `default=True` only when it should serve caller default content. The draft needs the opt-out default and legacy scope clarified as specified in P2-1.
2. **Consume the mount.** Use the authored component as a `with` container. Select a named route with a `mount_key` selector and put ordinary children directly in the body for the inferred or exposed default. When passed as `ComponentRef[[str]]`, the workspace should support the same body and selectors. This uses the existing typed component reference surface. P2-2 applies to the literal string usage in the walkthrough. `docs/guide/components.md:249–315`.
3. **Forward a child's mount.** Write the forwarding advertisement inside the chosen `with header():` invocation, point it at `mount_key("actions")`, and expose the new outer key. The outer caller selects the new key. Removing that forwarding declaration removes the outer route on a valid render, subject to the draft's failed-update rule if caller content still requests it. Draft lines 35–48 and 176–185.
4. **Opt in and out of theming.** The active value belongs to the application's model. The existing Grip setup installs one session before mounting, reads the value via assignment-form `use_grip`, and closes the UI root before the app-owned Grok. A sketch can show an atom-tap `update` for an edit and `set` for a preset without choosing the theme schema or provider API. The opt-out walkthrough should show the same portable widgets mounted with no theme activation or theme-specific Grip read, using normal toolkit styling. The draft already requires disabled styling. P2-3 and P3-2 prevent its current sketch from demonstrating that lifecycle on both hosts. `docs/guide/state.md:41–83,323–354,1194–1202` and Grip Pyrolyze `src/grip_pyrolyze/core.py:87–117,173–195`.
