# Authored container mount implementation — STATE-AXIS REVIEW

**Review object:** Committed authored container mount implementation, round 3. `pyrolyze/dev-docs/AuthoredContainerMountDesign.md` at `d7b36cdb05ac2b2c23753787d9f204c1adc0dbea` is the controlling draft. The ownership checkpoint records design acceptance. Implementation acceptance is pending.

**Baseline:** I inspected the pinned Git ranges, read the governing documents with `git show HEAD:<path>`, and traced the matching source with numbered lines.

| Repository | Baseline | Reviewed revision |
| --- | --- | --- |
| Pyrolyze | `f565e7199b2f3878b6ca2450c74d509e4d0e61cd` | `d7b36cdb05ac2b2c23753787d9f204c1adc0dbea` |
| Pyrolyze Qt 6 | `677d1a569f27ecfc98720892349a0ac40a7b8621` | `ab1a870327d6d11b474c54d5529a31ac83210598` |
| Pyrolyze Tk | `f9f7779105f74a786213375e446875656d135ad4` | `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` |
| Grip Pyrolyze | `dcce831e405a47e64a197e3793438287a38cbb89` | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` |

**Date:** 12 December 2026, Australia/Sydney.

**Axis:** State. Candidate membership, revision consistency, validation and publication order, resource lifetime, and recovery. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: NO-GO** — two P1 and two P2 findings block. Two are previously reported architectural causes that remain open. Two are new architectural causes.

---

## 0. Evidence base

- Read the workspace and member instructions, the requirements and design, both acceptance checkpoints, the implementation brief, the Round 2 State report, and the continuation plan. The authority for the failing state transitions is in `pyrolyze/dev-docs/AuthoredContainerMountDesign.md:153–275`.
- Traced Direct candidate selection, preparation, and root publication in `pyrolyze/src/pyrolyze/runtime/direct.py:1961–2099,2623–2748,2874–2994,3182–3211`. Traced Transactional grouping and completion in `pyrolyze/src/pyrolyze/runtime/context_state_lcm/render_context.py:201–234,256–418`, `container_slot_context.py:118–162`, and `render_completion.py:1146–1165,1666–1692`. Traced state holding and subscription reads in `pyrolyze/src/pyrolyze/runtime/render_state.py:20–52`, `hooks.py:48–62`, `direct.py:837–856,928–949`, and `context_state_lcm/subscription_binding.py:53–79,158–174`.
- Checked the native host policy and compatibility branches in `pyrolyze-qt6/src/pyrolyze_qt6/native_host.py:234–262,297–386` and `pyrolyze-tk/src/pyrolyze_tk/native_host.py:238–249,352–434`. Checked Tk geometry planning and the Grip shared theme and native demo tests.
- Ran the authorized suites against all four pinned source trees with `PYTHONDONTWRITEBYTECODE=1`, `QT_QPA_PLATFORM=offscreen`, and `python -B -m pytest -q -p no:cacheprovider`. Core passed **173** tests across authored mounts, Direct parity and failures, context graph, and windows. Qt passed **14** authored mount and declarative window tests. Tk passed **10** authored mount and Tk window tests. Grip passed **4** theme demo tests. A targeted repeat of the core late-state, missing-planner, and covered-boundary cases passed **16** tests.
- Ran separate read-only `load_transformed_namespace` probes with the fake engine, real Qt widgets, and the supported published Pyrolyze 0.1.2 package. The closure table and findings record the actual outcomes. Verified the four exact HEADs and empty `git status --porcelain` output at entry and exit.

### Round 2 closure

I independently reran the original counterexamples as the replacement State reviewer.

| Original ID | Rerun and evidence | Disposition |
| --- | --- | --- |
| P1-2 | The Qt and Tk opt-in event-loop tests passed in both modes. My real Qt replay used an `app → wrapper → with panel` chain with an accepted public exposure. Opt-in enabled one → zero → one on the same context. With the flag off, the original counterexample still ran cleanup and presented the zero-root error after the effective removal. Direct closed the root. | **OPEN** |
| P1-3 | The original first-use Qt central-widget/status-bar swap passed in both modes and both setter orders. A separate invalid pair preserved the constrained `QMainWindow`, let an independent label update on another native host, and recovered through a valid pair. The covered-descendant core regressions also passed. Application-root membership is a separate failure in P1-4. | **CLOSED** |
| P2-6 | The original named native-local route with an ordinary wrapper passed with planning disabled under real Qt. The invalid two-root change preserved the enclosing title and caller text. The valid phase recovered on the same root. The panel ran phases `[0, 1, 2]` once each. The inline, first-introduction, and retained context subscriber regressions also passed in both modes. | **CLOSED** |
| P2-7 | The original late `use_state` setter case passed in both modes and orders. Replacing the sibling's state input with a supported `ExternalStoreRef` reproduced the same revision violation in both modes and both orders at the fake engine's capacity-two attachment. A real Qt role swap reproduced it in Direct in both orders and in Transactional with the authored boundary queued first. | **OPEN** |

## Problem, requirement provenance, and scope

The operator asked to replace the single-root assumption for authored `with` calls with ordered roots, explicit public exposure and forwarding, and fallback to the unique eligible native root. The request preserves ownership and caller identity, requires a live child with no valid destination to fail, and includes a live opt-in Grip theme with one schema for Qt and Tk. The implementation therefore needs to validate the complete proposed placement while the accepted layout and resources are still installed. The operator separately authorized `allow_empty_root` after a successful initial mount. The flag defaults to `False`, and quit policy remains with the application. `pyrolyze/docs/guide/backends.md:313–322`.

Pyrolyze core owns preparation, revision selection, and publication in both modes. Qt and Tk provide native attachment facts and their existing root admission policy. The real Qt first-use swap shows that the established host interface supplies the required attachment facts. The app-root probes use policy the host already supplies. The external-store probes use the existing subscription interface. The supported older-core probe mounted, updated, and closed a stateful native label on both pinned hosts and both modes with the flag omitted and with explicit `False`. The opt-in on that core produced the expected capability diagnostic.

The authorized components are the Pyrolyze runtime, guides, and tests, the Qt and Tk host integration and Tk geometry checks, and the Grip Pyrolyze schema and demo. Grip core, the compiler, YIDL, other backends, workspace configuration, and release tooling are reference-only. The four blockers have remedies within Pyrolyze core. I found no dependency change, additional host-side verification, or release infrastructure change necessary to correct them.

## 1. Findings

### [P1-2] Removing the last accepted authored root still bypasses preparation with the flag off

**Location and invariant.** In Direct Mode, `pyrolyze/src/pyrolyze/runtime/direct.py:2914–2918` selects enclosing preflight from the proposed frame's authored calls. The fallback cardinality check at lines 3182–3190 runs after reconciliation. Transactional completion at `pyrolyze/src/pyrolyze/runtime/context_state_lcm/render_completion.py:1146–1163` validates root cardinality only after recording a plan in the current proposal. Design lines 197–223 require the runtime to reject invalid effective application roots before publication or native mutation.

**Reproduction and impact.** In real Qt, `app` calls an ordinary stateful wrapper. At phases 0 and 2 the wrapper enters `with panel(c)`. The panel installs a `CQWidget`, an exposed public `body` mount, and an effect with cleanup. At phase 1 the wrapper omits the whole authored call. With the default flag, Transactional preparation returned with zero committed roots and had already run the cleanup. Host reconcile rejected zero while retaining the old native widget. Phase 2 ran a new setup. Direct reconciled away the widget, ran the cleanup, raised the zero-root error, and closed the root. The original setter could no longer restore it. With `allow_empty_root=True` the same sequence completed on one context and the original setter reopened the UI. The reproduced flag-off defect concerns a previously accepted public authored projection.

**Required correction and closure test.** Admit the removal of an accepted authored projection to root preflight, including when the proposal emits no authored invocation. Exercise the flag-off sequence on a real host in both modes and assert that rejection preserves the committed root, native widget, and effect lifetime. Then verify a valid follow-up on the same root. Retain the successful opt-in and explicit close cases.

**Architectural classification:** Previously reported. Activation of preflight still depends on proposed output when the affected authored placement exists only in the accepted state.

### [P1-4] Application-root contributors have no shared candidate

**Location and invariant.** `pyrolyze/src/pyrolyze/runtime/direct.py:1968–1998` groups only fibers with a native parent. `pyrolyze/src/pyrolyze/runtime/context_state_lcm/render_context.py:326–357` similarly requires a non-null native host to select shared attachments. At an application root, the two proposals reach the one-root checks separately. Design lines 165–186 and 197–211 require both runtimes to admit co-pending contributors to the same effective application placement and validate their combined output.

**Reproduction and impact.** Under the default Qt policy, mount an app with two independent ordinary wrappers. The left wrapper initially emits one accepted authored widget with an exposed mount. The right emits nothing. Queue the left wrapper to stop emitting and the right wrapper to first enter a different authored `with` call that emits a replacement widget with a public mount. The combined candidate has exactly one root. Direct retired the root in both setter orders. Transactional succeeded in removal-first order but rejected the entrant as a two-root proposal when it queued first, then committed the removal with zero roots. The old effect cleaned up and the host still held the old widget in that failing order. I also reproduced the result with an ordinary initial widget.

**Required correction and closure test.** Give the render root's application placement a candidate that can admit all co-pending root contributors and validate their combined roots before either contributor publishes or applies. Test the legal replacement in both orders, including exactly one old cleanup and one replacement setup, and test lone illegal removal and addition with the strict policy. P1-2's removal check alone would reject both halves of this legal exchange separately.

**Architectural classification:** New. The corrected constrained-native-host grouping has no equivalent at the application placement boundary. This is a membership failure for a valid combined transition.

### [P2-7] Pending external-store inputs are reread from a later revision during preparation

**Location and invariant.** The hold in `pyrolyze/src/pyrolyze/runtime/render_state.py:20–48` intercepts state setters. Direct subscription notifications dirty the subscriber immediately and subsequent preparation calls `existing.get()` at `pyrolyze/src/pyrolyze/runtime/direct.py:837–856,939–949`. Transactional notifications increment the subscription revision immediately and refresh reads the live value in `pyrolyze/src/pyrolyze/runtime/context_state_lcm/subscription_binding.py:53–79,158–174`. Design lines 165–186 require the runtime to stage the pending revisions admitted to the candidate and keep revisions arriving during preparation eligible for a later pass.

**Reproduction and impact.** At a capacity-two attachment, mount an authored panel root and an ordinary leaf whose visibility comes from `use_grip` with an `ExternalStoreRef`. Queue panel expansion to two roots and a store update to hide the leaf. When the panel prepares, have it publish a second store value that shows the leaf again. The first pair fits and the later update overflows. Without the late notification, the paired candidate succeeds. With it, both modes and both orders staged the late value and left the original `panel, plain` layout after rejection. At a real `QMainWindow`, the equivalent test queued a first-use central/status role swap and changed the status contributor's store input back during preparation. Both Direct orders and the Transactional authored-first order retained the pre-swap layout. Transactional store-first published the valid swap and then rejected the overflow.

**Required correction and closure test.** Preserve the admitted subscription inputs through the candidate decision and deliver the later source revision separately. The runtime can do this through its existing subscription and candidate machinery. Pair the existing setter regression with a supported suspended-preparation store notification in both queue orders. Require the first candidate to publish and the later overflow to retain that accepted layout.

**Architectural classification:** Previously reported. The state setter path now holds its admitted input, while supported subscription inputs can still cross the same revision boundary.

### [P2-8] Speculative first-use grouping drops an independent ordinary update when a sibling body raises

**Location and invariant.** Direct selects a shared group from native constraints alone at `pyrolyze/src/pyrolyze/runtime/direct.py:1968–2008` and closes every staged member when one body raises at lines 2041–2071. Transactional uses the same early grouping criterion at `pyrolyze/src/pyrolyze/runtime/context_state_lcm/render_context.py:340–372` and marks every participant attempted after a body failure at lines 373–396. Design lines 179–186, 238–242, and 272–275 preserve independent work and its existing failure boundary.

**Reproduction and impact.** Use an ordinary native `CQMainWindow` with two independent plain components. The first always emits the central label in successful renders. The second always emits a status bar and changes only `objectName`. Queue a state update that makes the first body raise and another that changes the status bar name from `before` to `after`. No authored mount participates. On the pinned core, both modes in both setter orders reported the central body error and left the status name `before`, even after another flush. The root stayed open, leaving a valid user update stranded. With the same pinned host and published Pyrolyze 0.1.2, both modes in both orders reported the error and applied `after`.

**Required correction and closure test.** Preserve independent ordinary completion when speculative preparation discovers no shared authored placement. A validated retained output for the failed ordinary boundary can participate in deciding whether another prepared boundary remains eligible. Test the plain Qt central/status scenario in both orders alongside the valid and invalid authored first-use swaps so the correction preserves both failure isolation and genuinely atomic placement.

**Architectural classification:** New. Speculative admission expands the failure domain for ordinary renders. The issue concerns which prepared work may be rejected together even when the host's placement rules require no shared change.

## 2. Invariant analysis

- With the opt-in, Qt and Tk timer tests retained one render context through one → zero → one, used the original setter, and observed one teardown of the first native window. Initial empty mount remained an error. Qt's timer test deliberately kept its event loop running by setting the application's quit policy.
- The original constrained-native-host admission fix held under real Qt in both setter orders. A valid first-use exchange preserved the `QMainWindow` and installed the correct central, status, and menu roles. An invalid combined update preserved the existing roles and left an independently queued update on another host eligible to complete.
- The capability fallback preserved the named native-local route, the accepted view, and recovery without mount planning. Ordinary flag-off startup, update, and close passed with the supported older core in both Qt and Tk.
- The focused suites covered split output under one logical caller, state and effects across a host move, native factory descendants, retained-route validation after the last exposure disappears, broken-forward priority, and recovery after mixed Tk geometry rejection. The Grip demo passed live edit and preset verification on Qt and Tk in both modes.
- The confirmed failures occur at the runtime preparation and publication boundaries. The real controls rule out an unavailable Qt capability, an invalid combined app layout, and a general inability to isolate ordinary failures.

## 3. Risks and next action

The evidence covers deterministic placement and recovery on the pinned source tuple, plus targeted compatibility with the published core floor. It leaves arbitrary toolkit faults after native application outside the confirmed findings.

Escalate the two open prior causes and two new architectural causes for an operator redesign-or-accept decision under the bounded review loop. The reviewed tuple remains pending implementation acceptance.
