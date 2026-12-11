# AuthoredContainerMountRequirements — SAFETY-AXIS REVIEW

**Review object:** `dev-docs/AuthoredContainerMountRequirements.md` and its index link in `dev-docs/README.md`, draft requirements at Pyrolyze commit `6cde9cf7951a53fe0b09020ec6efad775a5b029b`.  
**Baseline:** `pyrolyze` `6cde9cf7951a53fe0b09020ec6efad775a5b029b`, `grip-pyrolyze` `dcce831e405a47e64a197e3793438287a38cbb89`, `pyrolyze-qt6` `5ab783fa59728b7de0e5f1dc11ef2a8b25e24f59`, `pyrolyze-tk` `bef81a99b1ba996b6f677f86743e65598ed79b8d`. Evidence came from pinned `git show` and `git grep` reads.  
**Date:** 2026-12-11, Australia/Sydney.  
**Axis:** Safety, including route isolation, compatibility, recovery, and the reach of live theme updates. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: NO-GO** — three P2 findings block acceptance. One P3 finding concerns the acceptance harness. I pre-commit to GO on a revision that resolves P2-1, P2-2, and P2-3 as specified.

---

## 0. Evidence base

- `git rev-parse HEAD` matched all four pinned SHAs at entry and exit. `git show --stat` reported only the 276-line draft and one index insertion. `git show --check` completed without findings. No working-tree implementation, tests, or builds were used.
- Read workspace `AGENTS.md` and `AGENTS_GWZ.md`, pinned Pyrolyze `AGENTS.md` §§ PyRolyze Source Rules through Test Framework Selection, the full draft, and `dev-docs/README.md:268–279`. Compared against `docs/guide/components.md:77–105,203–243,307–394`, `docs/user/Mount_And_Mount_Points.md:14–73,113–181`, `docs/guide/state.md:273–398,512–524,626–646,773–777`, `dev-docs/SemanticUiLibraryDesignRules.md:14–82`, and `dev-docs/ApiDesignRules.md:11–83`.
- Traced caller-body attachment and legacy selector resolution through `src/pyrolyze/runtime/context_state_lcm/container_slot_context.py:74–108`, `src/pyrolyze/runtime/direct.py:1990–2047,2821–2851`, and `src/pyrolyze/backends/mountable_engine.py:479–540,1348–1366,1448–1574,1616–1668`. Inspected capacity validation in `src/pyrolyze/backends/mounts.py:533–555,761–776` and failure classification in `docs/user/Runtime_Modes.md:160–189` and `src/pyrolyze/runtime/direct.py:1795–1841`. Read the relevant cases in `tests/test_direct_mode_parity.py:407–490,528–669,794–829`, `tests/test_generic_backend_mount_advert_readable.py:114–146`, and `tests/test_generic_backend_mount_compatibility.py:130–189`.
- Checked the existing test paths in `src/pyrolyze/testing/generic_backend/api.py:56–81`, `src/pyrolyze/testing/generic_backend/harness.py:22–41,89–108`, and `tests/test_direct_mode_parity.py:1–105`. For the theme path, checked Grip's `src/grip_pyrolyze/core.py:162–234`, Tk's `src/pyrolyze_tk/_generated/family_746b696e7465722e74746b_0002.py:296–334`, and Qt's `examples/studio/run_studio.py:34–48`.

## Problem, requirement provenance, and scope

The operator requested an authored `with` component that emits several roots and can route caller content to a title accessory, header actions, body, and footer. The pinned component guide documents the exact one-widget restriction, and both pinned runtime paths enforce it. The operator agreed to explicit exposure and forwarding, an explicit default ahead of inference from a unique native-default root, and opt-in live Grip theming with one schema across backends. Proposed demonstrations are sufficient at this checkpoint.

The editable package is the Pyrolyze draft, its index, and review evidence. Pyrolyze runtime and test implementation, Grip, Qt, Tk, and the adjacent windows work are reference-only. The remedies below are draft changes. The current native resolver already distinguishes explicit `mount(default)` from unqualified attachment, the mount specifications already supply type and capacity information, and Grip already exposes scoped subscriptions. Tk's generated button accepts a per-widget style, and the Qt example applies a stylesheet at a widget boundary. These supported routes give concrete alternatives to expanding the public API, imposing a global transaction on Direct Mode, or requiring a theme provider or backend redesign at this checkpoint. Native behavior beyond the inspected paths remains a later implementation verification item.

## 1. Findings

### [P2-1] The new default rule can override an unchanged single-root caller's explicit legacy route

**Location and invariant.** Draft lines 35–44, 56–59, and acceptance scenarios 1 and 3. Pyrolyze owns compatibility for existing single-root `with` calls, including native-local advertisements and selector behavior. The draft promises that compatibility, but its unconditional fallback reads as though caller-side `mount(default)` uses the generated native default whenever the sole root has one and the component supplies no `expose=True` default.

**State sequence and impact.** An existing authored panel emits one native host with two child attachments. Its body advertises an alternate attachment using `advertise_mount("body", target=alternate, default=True)` and no exposure option. The caller uses `with panel():` and puts one child in `with mount(default):`. The pinned authored-container paths append the caller body to that host. The host's existing advert resolver maps explicit `default` to the local advert's anchor and target, while a selector-free child uses the generated default. Resolving both forms through the new inferred route can silently move the child and alter its order relative to content around the advert anchor.

**Correction and closure.** Specify how unchanged single-root calls retain the legacy native-local selector path, including the distinct behavior of unqualified content and explicit `mount(default)`, while new authored public destinations follow the agreed exposure and precedence rules. State the behavior when `expose` is omitted. In both modes, exercise a one-root authored wrapper with a native default and a legacy local default advert pointing to a different attachment. Assert the two destinations and anchor-relative order.

### [P2-2] A uniquely resolved but incompatible candidate can reach the destructive native failure path

**Location and invariant.** Draft lines 45–49, 64–69, and acceptance scenario 6. Pyrolyze must preserve the last committed authored invocation when its candidate routes are invalid. The draft tests missing and ambiguous destinations and leaves it unclear whether a unique destination that fails known type or aggregate capacity constraints is a recoverable routing rejection.

**State sequence and impact.** Mount a composite with two hosts and a stateful caller child routed to each. On update, move the first child's public route and redirect the second child's still-unique key to a host whose attachment rejects its kind. Alternatively, give a capacity-one attachment a second child through a separate public key. The name checks succeed. In the pinned Direct path, attachment resolution happens inside `direct_sync_children`; `_sync_native_parent` converts failures there to `_NativeFault`, and the flush retires the root. The pinned mode contract also distinguishes a recoverable render rejection from a disabling native apply failure in Transactional Mode. Reusing those paths without clarifying the boundary can turn a correctable composition error into a closed or disabled UI.

**Correction and closure.** Require known type and capacity rejection for the affected invocation's proposed routes to preserve its accepted roots, route bindings, and caller state in both modes. Make this a preparation outcome before publishing those changes or writing them to the native tree. Use existing backend mount constraints and retain the documented behavior for unexpected failures during native operations. Extend scenario 6 with a multi-host update that combines a valid move with a uniquely resolved invalid attachment. Assert the original placement, order, and state after rejection and successful recovery on a subsequent valid update. Include capacity counting for children arriving through different keys at the same attachment.

### [P2-3] Opt-in theming lacks an isolation requirement when themed and unthemed widgets coexist

**Location and invariant.** Draft lines 79–98, 212–231, and acceptance scenario 8. The theme integration resolves an active theme and its backend mapping applies it. Opt-in behavior requires widgets outside that opt-in to retain their normal appearance. The draft shows a local theme scope, but its acceptance criteria can pass with theming tested in one run and disabled in another.

**State sequence and impact.** Mount a themed panel and an unthemed copy in the same Tk application, each with a caller button routed into `actions`. Implement the proposed native mapping by configuring a shared ttk button style that both buttons use. Edit the themed panel's button appearance through Grip, then replace the preset. The opted-in button updates and both buttons retain their state and placement, so the current scenario can pass. The unthemed button also changes because the mapping mutated its shared style. Two opted-in scopes using that same style can likewise overwrite each other's appearance.

**Correction and closure.** Require live parameter edits and preset replacements to affect the opted-in scope, including its routed descendants, while other scopes retain their own resolved appearance. Leave the schema, provider API, and toolkit mechanism open. On Qt and Tk, mount themed and unthemed peers together, make one supported edit and then select a distinct preset, and assert that the themed routed child updates, the unthemed peer keeps its normal appearance, and both retain their placement, order, and state.

### [P3-1] The named generic harness cannot exercise Direct Mode through its normal entry point

**Location and invariant.** Draft lines 233–236. The acceptance procedure must actually observe both runtimes. `BuildPyroNodeBackend.context()` constructs `PyroRenderHarness`, which directly constructs `RenderContext`. Running a test through that harness under a different runtime environment setting still exercises Transactional Mode. It can produce apparent parity while both observations came from the same runtime.

**Correction and closure.** Name the existing toolkit-independent paired-mode route, or allow the equivalent generic and Direct fake-engine paths with a verified mode on each side. Before accepting results, confirm the two runs used the intended contexts and recorded the same observable outcome. The existing paired harness establishes a supported route without a test infrastructure prerequisite.

## 2. Invariant analysis

- Ordinary multi-root composition keeps emission order and the actual parent's cardinality rules. The draft does not require widening the native application-root API. An enclosing parent and two authored sibling instances with identical public keys are covered by invocation-local ownership and acceptance scenarios 2 and 4.
- A nested mount needs forwarding from a specific invocation, and a caller cannot use an unforwarded public key. A named host that disappears while its caller still supplies content falls under missing-route rejection. If the caller stops supplying that content, normal removal applies. If an exposed default disappears, the written rule permits fresh inference only when there is exactly one native-default root. With multiple candidates it requires rejection. These rules do not by themselves permit borrowing a sibling invocation's public route.
- The draft distinguishes Pyrolyze identity and state from native object reuse. A named destination can move between internal hosts while preserving caller state, including on a backend that must recreate the native widget. A rejected route must preserve the previously accepted placement. P2-2 identifies the uncovered class of predictable rejection.
- The existing Grip route supports editing an appearance parameter by publishing an updated value and selecting a preset by replacing the value. The same subscription can invalidate a mounted component for either operation. The draft already requires panel and routed children to use the same active theme, preserve child state and placement on an appearance update, and apply supported fields even when the backend skips another field. The deferred field types, defaults, and registration mechanism do not prevent writing those checks.

## 3. Risks and next action

Native recreation can still affect toolkit-owned state during a host move, within the draft's stated backend-dependent limit. Unexpected native apply failures remain governed by the current mode contracts. Runtime tests and toolkit runs belong to a later implementation gate.

Revise the draft to resolve P2-1 through P2-3 and clarify the acceptance harness, then re-pin the documentation for review.
