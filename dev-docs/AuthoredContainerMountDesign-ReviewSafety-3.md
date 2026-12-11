# AuthoredContainerMountDesign — SAFETY-AXIS REVIEW

**Review object:** `dev-docs/AuthoredContainerMountDesign.md` and its developer-docs index entry at `997d49d045640d58bec832e5c91b04e8f7e77f3d`, draft design gate.

**Baseline:** `pyrolyze` `997d49d045640d58bec832e5c91b04e8f7e77f3d`, `grip-pyrolyze` `dcce831e405a47e64a197e3793438287a38cbb89`, `pyrolyze-qt6` `677d1a569f27ecfc98720892349a0ac40a7b8621`, and `pyrolyze-tk` `f9f7779105f74a786213375e446875656d135ad4`. Sources were inspected with `git show` and `git grep` at those pins.

**Date:** 11 December 2026 (Australia/Sydney).

**Axis:** Safety of route ownership, candidate rejection, and native mutation boundaries. Independent, adversarial, read-only. The other axis runs in parallel. This report relies on independent evidence and is filed verbatim by the lane owner.

**Verdict: NO-GO** — One new P2 finding blocks. The prior Safety finding closes at the design gate. I pre-commit to GO on a revision that resolves P2-5 as specified, subject to the review-loop cap.

---

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| P2-4 | Prepare already-pending emissions together when they affect a shared route or attachment. | With the containing invocation clean, provider-first and caller-first both collect the pending change on the other side before resolving `old` → `new`. Provider-only still rejects the retained `old` request. Caller-only rejects `new` against the retained surface. Unrelated work stays eligible to complete. `dev-docs/AuthoredContainerMountDesign.md:131–161,193–208,227–242,293–305`. | Closed |
| P2-1 | Track earlier selector misses and the eligible root set. | With the caller clean, adding an earlier match moves the contribution off the backup and removing it restores the backup. A still-declared broken forward rejects at its own term. An independently rerendered leaf becoming a second default-capable root still invalidates inferred default selection. `dev-docs/AuthoredContainerMountDesign.md:119–129,154–161,306–312`. | Remains closed |
| P2-2 | Apply application-root admission during preparation. | A one-to-two-root update under an exactly-one-root host still rejects before publication or reconciliation. A later valid one-root update can use the existing host. `dev-docs/AuthoredContainerMountDesign.md:171–177,289–292`. | Remains closed |
| P2-3 | Preserve legacy projection where planning capability is absent. | Named, explicit-default, and unqualified legacy contributions still reach the existing native-local path. A new candidate requiring unavailable planning facts rejects before publication. `dev-docs/AuthoredContainerMountDesign.md:217–225,286–288`, `src/pyrolyze/backends/mountable_engine.py:1522–1558`. | Remains closed |

## Changed-range analysis

The range from `f62ccb6a759090f3af1fd336c43900544d28ab1d` defines joint membership for already-pending dependent emissions, identifies each scheduler’s starting point, carries caller provenance through native preflight, and extends the evidence scenarios and future documentation references. These changes match the dispositions in `dev-docs/AuthoredContainerMountDesign-RemPlan-2.md`.

P2-5 identifies a **new architectural root cause** in the reviewed object. The public-provider discovery rule leaves authored ownership ambiguous when an incoming contribution itself contains a native advertisement. The ambiguity is in the existing exposure text. The new requirement to expand membership as staged output reveals scopes makes a precise boundary more important.

## 0. Evidence base

- Verified all four heads at entry and exit. Inspected the commit statistics and the exact changed range. `git show --check` reported no whitespace errors in the design or remediation plan. No files were modified and no builds or runtime tests were run. The counterexamples were traced through pinned sources and draft rules.
- Read the revised design, `dev-docs/README.md:274–277`, the prior Safety reports and remediation plans, the accepted requirements and checkpoint, workspace and repository instructions, and the review-loop skill. Checked `dev-docs/ApiDesignRules.md:48–83`, `dev-docs/SemanticUiLibraryDesignRules.md:14–71`, `dev-docs/MountAdvertsDagBuilder.md:90–157,284–374`, and `dev-docs/DirectModeDesign.md:289–324`. Consulted the user guides for runtime failure, native advertisements, and authored `with` behavior.
- Traced Transactional caller ownership, nested completion, queue consumption, and publication. Traced Direct caller-body emissions, staged hooks, dirty-fiber batches, native recreation, and teardown. Checked mount resolution and capacity, both backend entry points, and Grip’s authored-context subscription. The relevant locations are cited in the finding and invariant analysis.

## Problem, requirement provenance, and scope

The operator requested a design for one authored `with` call that emits sibling roots in both runtimes and routes caller content while retaining its Pyrolyze state. Ordinary conditional rendering can add and remove mounts. Loss of a live route uses the existing rejection rule. Transactional `helper_root()` and the Direct one-emission check demonstrate the current limitation. The accepted requirements establish invocation-scoped exposure, explicit forwarding, validation before publication or native writes, and opt-in reactive Grip appearance. `src/pyrolyze/runtime/context_state_lcm/container_slot_context.py:38–108`, `src/pyrolyze/runtime/direct.py:1990–2009`, `dev-docs/AuthoredContainerMountRequirements.md:28–113,115–144`.

The editable deliverable is the Pyrolyze design, with its index and filed review evidence. Requirements, compiler, runtimes, tests, Grip, and backend repositories supply reference evidence. Existing helper/body provenance provides a localized way to fix P2-5 inside the shared resolver’s design. The invariant requires neither an independent backend verifier nor a wider transaction. The host planning seam and native operations remain feasibility work within the draft’s stated boundaries.

## 1. Findings

### [P2-5] A caller contribution can supply a mount on the surface that routes it

**Location and invariant.** `dev-docs/AuthoredContainerMountDesign.md:45–59,63–74,131–143`. The shared resolver must build each public mount surface from the owning invocation’s authored layout and explicit forwards, before placing incoming contributions. The requirements give the invoked component ownership of its layout and public names, and allow nested public names to cross that boundary through explicit forwarding. The prior DAG design also limits provider discovery to the natural tree, before any routed placement. `dev-docs/AuthoredContainerMountRequirements.md:11–20,39–49,70–82,98–103`, `dev-docs/MountAdvertsDagBuilder.md:90–105,284–329`.

**Counterexample and impact.** Start with `with panel()` routing a stateful caller frame to the panel’s exposed `body` mount. In one caller-only update, change the frame’s selector to `mount_key("self")` and conditionally execute `advertise_mount("self", target=Tk.mounts.pack, expose=True)` inside that same native frame. The panel implementation stays clean and declares no `self` mount. The draft says the “enclosing authored invocation” publishes an exposed declaration made in a native container, without tying that invocation to the layout emitter. If the resolver treats the surrounding `with panel()` slot or its projected descendants as the provider scope, the frame becomes its own attachment host. Native child-type and capacity checks can accept the frame at a `pack` attachment while missing the self-parent edge. Giving the declaration to a second caller-supplied frame produces the same visibility error without a cycle, so a cycle check alone leaves the ownership defect open.

The two pinned runtimes expose a concrete way to preserve the distinction. Transactional stores helper emissions and caller emissions under the same container slot and distinguishes them by helper-scope provenance. Direct stores caller emissions separately in `slot_children` and only later appends them to the helper’s native output. A shared owner rule needs to use that distinction in both modes. `src/pyrolyze/runtime/context_state_lcm/container_slot_context.py:38–72,88–108`, `src/pyrolyze/runtime/direct.py:1226–1266,2030–2045`.

**Correction and closure.** State how pre-placement authored ownership determines public provider membership. Incoming contributions cannot publish onto their recipient’s surface by virtue of being in its `with` body or becoming its mounted descendants. Keep the explicit forward from an outer layout to its specific nested invocation. In both modes, trace the `body` → `self` update and a variant where a separate caller contribution supplies `self`. Both must reject before publication or native writes and retain the last placement, binding, and child state. Then expose `self` from a valid panel-owned destination and verify recovery with the same child. Retain a positive case for explicit nested forwarding.

## 2. Invariant analysis

- The joint candidate rule covers a simultaneous provider rename and caller selector change. It also covers a clean caller replaying a still-declared forward whose terminal destination disappears. The narrow scope and pending-revision cutoff authorize dependency-local staging. Transactional nested `attempt_scope()` and Direct’s dirty-fiber batch are concrete starting points. `dev-docs/AuthoredContainerMountDesign.md:119–161,204–208,227–242`, `src/pyrolyze/runtime/context_state_lcm/render_completion.py:442–465`, `src/pyrolyze/runtime/direct.py:1857–1878`.
- Aggregate capacity counts retained and proposed occupants that share an effective keyed attachment, including requests arriving through different aliases. Candidate rejection retains caller diagnostics and the native cause. The draft requires known host-level conflicts to be checked during preparation and assigns the Tk attachment facts and valid detach/attach sequence to the prototype. `dev-docs/AuthoredContainerMountDesign.md:106–117,163–189,244–256`, `src/pyrolyze/backends/mountable_engine.py:1800–1835,1909–1938`, `src/pyrolyze/backends/mounts.py:533–617,761–766`.
- Transactional starts effects only after publication. Direct adoption demonstrates how a surviving logical fiber can retain state and effects through native recreation, while actual removal deactivates subscriptions and runs cleanup. The draft preserves each runtime’s native-fault behavior after application starts. Existing Direct recreation carries effective controlled props into the replacement node. `src/pyrolyze/runtime/context_state_lcm/render_context.py:144–193`, `src/pyrolyze/runtime/context_state_lcm/render_completion.py:1435–1501`, `src/pyrolyze/runtime/direct.py:1880–1919,2607–2641,2741–2796,2882–3001`, `docs/user/Runtime_Modes.md:182–196`.
- Grip already provides authored context lookup and reactive subscription. The draft confines theme updates to widgets in the opted-in authored scope and permits toolkit defaults for unsupported fields. Theme mapping has no role in selecting a caller’s host. `dev-docs/AuthoredContainerMountDesign.md:258–274`, `grip-pyrolyze` `src/grip_pyrolyze/core.py:162–210`.

## 3. Risks and next action

The mount reference still lists `name=` and illustrates a bare string selector. Copying it can fail before routing. The checkpoint records the separate guide correction. The new design’s typed example can proceed independently of it. `dev-docs/AuthoredContainerMountRequirements-ReviewCheckpoint.md:55–62`.

Return the draft to the operator for the review-loop disposition on the newly identified architectural root cause.
