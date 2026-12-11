# AuthoredContainerMountRequirements — SAFETY-AXIS REVIEW

**Review object:** Round 2 draft requirements in `dev-docs/AuthoredContainerMountRequirements.md` and its index entry in `dev-docs/README.md` at Pyrolyze commit `6d4756e31d9abf2d069b5c1d85dd4b976a29d810`.  
**Baseline:** `pyrolyze` `6d4756e31d9abf2d069b5c1d85dd4b976a29d810`, `grip-pyrolyze` `dcce831e405a47e64a197e3793438287a38cbb89`, `pyrolyze-qt6` `5ab783fa59728b7de0e5f1dc11ef2a8b25e24f59`, `pyrolyze-tk` `bef81a99b1ba996b6f677f86743e65598ed79b8d`. Source evidence came from pinned Git objects.  
**Date:** 2026-12-11, Australia/Sydney.  
**Axis:** Safety of route isolation, updates, compatibility, recovery, and opt-in appearance changes. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on its current-round work. Filed verbatim by the lane owner.

**Verdict: NO-GO** — four prior findings are closed. Two new P2 findings block acceptance. I pre-commit to GO on a revision that resolves P2-4 and P2-5 as specified.

---

## Prior-finding closure table

I am the fresh same-axis reviewer. I re-traced each original counterexample against the corrected pinned contract and baseline.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| P2-1 | Preserve native-local fallback for a sole root, with exposure opt-in and applicable public routing taking precedence. | Re-traced the one-root panel with a legacy local `default=True` advert targeting a different attachment from ordinary placement. With exposure omitted, the named selector and explicit `mount(default)` still use the advert and its anchor. The plain child follows ordinary attachment. A separately exposed default overrides both unqualified and explicit default routing. Draft lines 40–51, 68–79, 295–309. | Closed |
| P2-2 | Validate known type and aggregate capacity before publishing or applying the candidate. | Re-traced a valid host move combined with a still-unique route that rejects the child type, then a capacity-one attachment receiving children through two keys. Both failures reject the candidate before root or attachment changes, preserving the committed placements, order, and caller state for later recovery. The baseline native-fault path remains for unexpected native failures. Draft lines 52–61, 315–320. P2-4 concerns invalidation originating in a separate invocation. | Closed |
| P2-3 | Isolate an opt-in theme from unthemed peers and peers using a different theme. | Re-traced two mounted copies with routed action buttons using a shared ttk style. A shared-style mutation that changes the unthemed copy now violates the behavior clause and fails the concurrent-peer scenario for both a Grip edit and preset replacement. The scenario also checks identity, edited state, placement, and order. Draft lines 99–114, 236–286, 324–331. | Closed |
| P3-1 | Use a paired-mode model and inspect effective attachments in verified modes. | Re-traced the original false-parity run. The generic harness constructs `RenderContext` directly, so changing the environment alone leaves it Transactional. The revised draft requires mode verification and cites the paired harness, which branches into the two contexts. Its committed-UI snapshot is a starting point. The draft separately requires observing effective attachments. Draft lines 288–293. | Closed |

## Changed-range analysis

The revised contract preserves root eligibility, uses typed named selectors, separates public routes from the one-root native fallback, and specifies validation before attachment publication or application. It requires theme isolation and replaces the theme sketch with one portable source that mounts themed and unthemed copies together. The acceptance scenarios add checks for legacy anchors, deterministic rejection and recovery, identity, and effective placement in both modes. These changes track dispositions in the remediation plan. The draft index entry is unchanged.

P2-4 is a **new architectural root cause** at the boundary between a forwarding invocation and a nested invocation that can change its advertised target independently. It concerns which live bindings a candidate must validate. P2-5 is a **contract clarification** about how the existing ordered selector-list form survives the promised move from a single root to several roots.

## 0. Evidence base

- `git rev-parse HEAD` matched all four pinned SHAs at entry and exit. `git diff 6cde9cf7951a53fe0b09020ec6efad775a5b029b..6d4756e31d9abf2d069b5c1d85dd4b976a29d810 -- dev-docs/AuthoredContainerMountRequirements.md` showed the changes described above. `git show --stat` listed the amended draft and three prior-round evidence files. The scoped `git show --check` returned clean. The index entry at line 275 matched at both revisions.
- Read the supplied workspace instructions, `AGENTS_GWZ.md`, pinned Pyrolyze `AGENTS.md`, the complete revised draft, `dev-docs/AuthoredContainerMountRequirements-RemPlan.md`, and the prior Safety report. Compared against `docs/guide/components.md:77–105,203–243,307–394`, `docs/user/Mount_And_Mount_Points.md:14–73,113–181`, `docs/guide/state.md:273–398,512–524,626–646,773–777`, `docs/user/Runtime_Modes.md:133–196`, `dev-docs/ApiDesignRules.md:11–83`, and `dev-docs/SemanticUiLibraryDesignRules.md:14–82`.
- Traced routing through `src/pyrolyze/api.py:125–135,175–186,266–275,364–386`, `src/pyrolyze/backends/mountable_engine.py:479–540,1348–1366,1448–1683`, and `src/pyrolyze/backends/mounts.py:533–555,761–776`. Checked authored-root and independent update behavior in `src/pyrolyze/runtime/context_state_lcm/container_slot_context.py:74–123` and `src/pyrolyze/runtime/direct.py:1795–1878,1926–2047,2821–2851`.
- Inspected `tests/test_direct_mode_parity.py:1–105,407–490,528–669,715–829`, `tests/test_ast_mount_directive_rewrite.py:68–110`, `tests/test_generic_backend_mount_advert_readable.py:76–184`, `tests/test_generic_backend_mount_compatibility.py:130–189`, and the generic harness entry path in `src/pyrolyze/testing/generic_backend/api.py:56–81` and `harness.py:22–41,89–108`.
- Checked scoped Grip resolution and subscription in `grip-pyrolyze` `src/grip_pyrolyze/core.py:162–234`, the Tk button style parameter in `pyrolyze-tk` `src/pyrolyze_tk/_generated/family_746b696e7465722e74746b_0002.py:296–334`, and widget-local stylesheet application in `pyrolyze-qt6` `examples/studio/run_studio.py:34–48`. All reproductions were source and contract traces. No tests, builds, or toolkit processes were run.

## Problem, requirement provenance, and scope

The operator requested a multi-level authored `with` component exposing title accessory, actions, body, and footer routes. The pinned guide and both runtime paths enforce the current single-root admission rule. The operator agreed to explicit exposure and forwarding, explicit default precedence, inference from a unique native-default root, and optional Grip-driven live theming with one schema across backends. Proposed authoring examples meet the requirements-stage demonstration request.

The authorized package is the Pyrolyze draft, its index, and review evidence. Pyrolyze implementation and tests, Grip, Qt, Tk, and the adjacent windows work served as references. The mount engine already resolves ordered native advert selector lists and carries mount type and capacity metadata. Existing paired tests demonstrate independently dirty nested containers, retention of caller state, and recovery. Grip already exposes scoped subscriptions for both edits and replacement values, and the native references show widget-level appearance controls. No dependency change is established as a prerequisite for accepting this draft.

P2-4 follows from the promised recoverability of invalid routing and the requirement that forwarding identify a specific invocation. The responsible component is the Pyrolyze routing and candidate-publication path. It can extend its existing candidate checks to affected forwarded bindings without requiring independent verification by Grip or a toolkit. P2-5 follows from the documented `mount(...)` forms and the draft's promise that an existing caller can survive a one-root to multi-root evolution. It can reuse the existing ordered matching semantics at the authored routing boundary. Both remedies are requirements edits at this checkpoint.

One separate guide issue remains outside this package. The pinned reference uses `mount("body")` at `docs/user/Mount_And_Mount_Points.md:195–197`, while `src/pyrolyze/api.py:175–186` rejects a string selector. This can break a copied guide example. A separate documentation change should use `mount_key("body")` there. The revised draft already uses typed keys, so the guide issue does not block this package.

## 1. Findings

### [P2-4] A nested host update can invalidate a live forwarded route outside its validation boundary

**Location and invariant.** Draft lines 40–46, 52–61, 200–209, and 321–323. Pyrolyze must preserve a live caller's committed attachment and state when an update would make its route invalid. A forwarding declaration binds a route to a specific child invocation, so a candidate that changes that invocation's target can invalidate a caller in another scope. The draft's precheck covers the candidate invocation's own caller routes. It does not establish that bindings through outer forwarding declarations are considered when the nested target changes independently.

**State sequence and impact.** Mount `workspace` with two `header` invocations. Forward `actions` from the first header as `header_actions`, and mount a stateful button through that public alias. Neither header has a direct child supplied through its own `actions` selector. Change local state in the first header so it removes its actions host while keeping its eligible root. The outer workspace and its caller have no other invalidation. The pinned Direct runtime renders an independently dirty fiber at `src/pyrolyze/runtime/direct.py:1857–1878`, and the paired baseline already exercises independent nested helper updates at `tests/test_direct_mode_parity.py:775–829`.

A validation limited to routes requested at the nested call site can accept the first header's update and dispose its old host. An outer validation requested later cannot preserve the old placement after that disposal. Searching the second header for the same key would also violate the specific-invocation rule. The caller can lose a mounted control or encounter a failed native apply even though an invalid route was determinable before publication.

**Correction and closure.** Require validation of affected live forwarded bindings before a change to their target invocation is published or applied, even when the forwarding invocation and external caller do not rerender. An invalid binding rejects the affected attachment change and retains the prior binding, placement, and caller state. Add a paired-mode scenario with the two headers above. Invalidate only the first header, make its target disappear, and verify that the previously committed host and button survive without binding to the second header. Then make the first header produce a valid target at a new location and verify recovery with the same Pyrolyze child identity.

### [P2-5] Selector lists can change the winning route when a container gains a root

**Location and invariant.** Draft lines 36–39, 47–57, 68–89, and scenarios 1 and 3. Pyrolyze owns the compatibility of the authored mount selector form. `docs/user/Mount_And_Mount_Points.md:23–35` supports both multiple selector terms and splats. The native advert resolver at `src/pyrolyze/backends/mountable_engine.py:1522–1557` walks the terms in source order and returns the first matching advert. The draft gives semantics for a single requested name or default and promises caller compatibility when existing destinations remain available, but it leaves the list decision across authored routes unspecified.

**State sequence and impact.** An existing sole-root panel advertises two native-local keys, `preferred` and `backup`, with different destinations. Its caller uses `with mount(mount_key("preferred"), mount_key("backup")):`. The pinned resolver uses `preferred` when present, even when `backup` also exists. The panel gains a second root and explicitly exposes both keys, retaining both destinations. The revised text permits reading the two successful public lookups as ambiguity, or choosing according to advertisement discovery order. Either result changes a previously deterministic caller even though the winning destination is still available and independently unambiguous.

**Correction and closure.** Specify how caller selector lists, including splats, preserve order for advertised alternatives across the one-root to multi-root transition. Distinguish multiple alternatives from an ambiguous binding for one key. State how public and native-local matches interact in mixed lists when a sole-root fallback is available. Test an unchanged caller in both modes before and after the transition. It should choose the preferred key with both keys present, the backup when the preferred key is absent, and report the intended failure when neither is available. Include a mixed-list case exercising the documented precedence with the native fallback.

## 2. Invariant analysis

- Invoice-local lookup held under sibling and repeated invocation attacks. Reusing the same public name in two component instances does not let either instance consume the other's caller children. Forwarding still requires an explicit child invocation and key. P2-4 concerns keeping the selected binding valid across updates, independent of the lookup's initial isolation.
- For a directly consumed named destination, conditional disappearance while the caller still supplies content is a missing-route rejection. With the caller content removed, ordinary child removal applies. For an exposed default that disappears on a multi-root invocation, the written inference rule selects a replacement only when exactly one root has a native default. With multiple such roots and a caller requesting the default, the ambiguity rule rejects the candidate.
- A normal candidate must respect the enclosing parent's cardinality for the emitted roots and count children sharing each effective attachment. Deterministic failures are preparation outcomes. Unexpected native-operation failures remain governed by the mode contract. An accepted host move preserves Pyrolyze child identity and state, with native widget reuse conditional on backend capability.
- A Grip edit can publish an updated value and preset selection can replace that value. Both reach the mounted scope through the existing subscription. The theme contract applies the changed appearance to the panel and routed theme-aware children, preserves their edited state and placement, and leaves other peers' appearance intact. The backend may skip an unsupported field while applying supported fields. These outcomes can be checked with the schema and registration choices deferred.

## 3. Risks and next action

Host moves can still recreate toolkit widgets and affect toolkit-owned state within the stated backend limit. Toolkit runs will be needed to verify isolation and appearance updates during implementation.

Revise the requirements and acceptance scenarios for P2-4 and P2-5, then re-pin the document for review.
