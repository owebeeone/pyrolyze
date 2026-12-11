# Authored container mount implementation — STATE-AXIS REVIEW

**Review object:** Round 2 of the committed authored container mount implementation. `pyrolyze/dev-docs/AuthoredContainerMountDesign.md` at `d73e0ddba09dadce09583146b98bd36d51881e8e` is the controlling draft. The ownership checkpoint records its design acceptance. Implementation acceptance is pending.

**Baseline:** I inspected the pinned Git ranges, read the governing documents with `git show HEAD:<path>`, and traced the matching source with numbered lines.

| Repository | Baseline | Reviewed revision |
| --- | --- | --- |
| Pyrolyze | `f565e7199b2f3878b6ca2450c74d509e4d0e61cd` | `d73e0ddba09dadce09583146b98bd36d51881e8e` |
| Pyrolyze Qt 6 | `677d1a569f27ecfc98720892349a0ac40a7b8621` | `5080c0e7305b93208a6f763854b9c01aa080833b` |
| Pyrolyze Tk | `f9f7779105f74a786213375e446875656d135ad4` | `a057858c10abea54f68f818d1114694cb39fe106` |
| Grip Pyrolyze | `dcce831e405a47e64a197e3793438287a38cbb89` | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` |

**Date:** 12 December 2026, Australia/Sydney.

**Axis:** State. Candidate membership, validation and publication order, resource lifetime, and recovery. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: NO-GO** — two P1 and two P2 findings block. Three findings identify distinct new architectural causes. One Round 1 finding remains open at its original capability boundary.

---

## 0. Evidence base

- Read the requirements, controlling design, both acceptance checkpoints, implementation brief, Round 1 State report, remediation plan, and workspace and member repository instructions. The candidate and publication requirements are in `AuthoredContainerMountDesign.md:153–301`.
- Traced Direct scheduling, candidate projection, frame publication, root admission, and native synchronization in `pyrolyze/src/pyrolyze/runtime/direct.py:1923–2052,2176–2455,2457–2599,2633–2818,2960–3019,3738–3761`. Traced Transactional scheduling and prepublication validation in `runtime/context_state_lcm/render_context.py:198–232,253–395`, `container_slot_context.py:86–175`, and `render_completion.py:1119–1159,1662–1681`. Checked the shared planner in `runtime/authored_mounts.py:179–360`, the host entry points in Qt and Tk, Tk geometry switching, and the Grip demo's native verification.
- Ran the authorized focused tests with bytecode and pytest caching disabled, Qt offscreen, and all four pinned source trees on `PYTHONPATH`. Core passed 145 tests across the authored mount, Direct parity, Direct failure, and context graph suites. Qt passed 8 tests, Tk passed 6, and Grip passed 4.
- Ran read-only inline probes using `load_transformed_namespace`, the core fake engine with native write observation, and real offscreen Qt `mount_root`. They covered the original counterexamples, first-use and removal transitions, late invalidation during a grouped preparation, independent native work, and subscription and effect rollback.
- Verified all four exact HEADs and empty `git status --porcelain` output at entry and exit.

### Round 1 closure

| Original ID | Earlier axis | Rerun and evidence | Disposition |
| --- | --- | --- | --- |
| P1-1 | State | `test_nested_boundary_checks_application_root_before_writes` passed in both modes. The original `app → wrapper → with panel` sequence also passed under real Qt. The one-to-two transition raised during preparation, kept the original widget, and reached phase 2 on that same widget. Removing the whole invocation is a distinct failure in P1-2. | CLOSED |
| P2-1 | State | `test_pending_ordinary_sibling_participates_in_authored_capacity` passed in both modes and setter orders. An expansion and an ordinary removal produced `[panel, extra]`. A later overflow preserved that layout. The real Qt central-widget/status-bar swap passed in both orders. A separate Qt probe showed an invalid candidate can leave an independently queued boundary on another native host eligible to complete. First use at a previously ordinary host is a distinct admission failure in P1-3. | CLOSED |
| P2-2 | State | `test_legacy_body_state_survives_first_public_route` passed in both modes. The child moved with count 7, its original setter updated it to 8 on the new host, and it had one effect setup and one cleanup. | CLOSED |
| P2-3 | State | `test_last_exposure_removal_still_validates_accepted_route` passed in both modes. I separately replayed the original capacity-one scenario, removing the last advert while changing host text and adding a second child. Both modes rejected with zero native writes and recovered through a valid layout without public exposure. Transactional committed UI retained the old text after rejection. | CLOSED |
| P2-4 | State | The committed native-call ordering regression passed in both modes. A separate replay used exactly one panel root and raw `call_native(leaf)` in the caller body. Both modes placed the caller leaf once at the exposed default. A subsequent mixed raw/generated emission probe preserved order as a preceding sibling disappeared and returned. | CLOSED |
| P2-5 | State | `test_only_structural_scopes_contributing_roots_are_rejected` passed in both modes. Empty, nonempty, then empty keyed output retained the two surrounding roots, rejected the contributed structural root without writes, and recovered. | CLOSED |
| P2-6 | State | `test_missing_planner_preserves_enclosing_native_props` passed in both modes for the original direct call shape. Inserting one supported ordinary wrapper between the enclosing widget and that same authored invocation caused the original pre-rejection native write in Direct Mode. Transactional Mode preserved the previous widget. The existing capability-boundary finding remains open. | OPEN |

## Problem, requirement provenance, and scope

The operator asked to replace the one-root limit for authored `with` containers with ordered native siblings, explicit public exposure and forwarding, and a unique eligible native default when no default is exposed. The request preserves mount ownership and caller identity, checks dynamic destinations when live children request them, and includes an opt-in Grip theme demo with common data for Qt and Tk. The previous single-root attachment path could assume that caller output belonged under one native root. The new behavior requires both runtimes to determine ownership and validate every participating placement before publication or native mutation.

The findings concern the existing staging contract in the accepted design. The runtime already has the applicable root policy and the engine's attachment rules. The successful paired replays show that the current host adapters can supply those facts. The failures arise in deciding which accepted and proposed outputs require those checks, which pending boundaries participate, and which revisions enter preparation. For the older-host case, the supported route is the existing native-local fallback with a capability diagnostic for a candidate that requires authored planning.

The authorized editable components are the Pyrolyze runtime, guides and tests, Qt and Tk host integration, Tk geometry constraints, and the Grip Pyrolyze schema and demo. Grip core, YIDL, other backends, the workspace configuration, and release infrastructure served as references. The findings identify no dependency change or extra host-side verification as a prerequisite. Performance tuning, further backend theme adapters, and release publication decisions remain outside this implementation gate.

## 1. Findings

### [P1-2] Removing the last authored application root bypasses preflight

**Location and owner.** Direct Mode gates enclosing preflight on `frame.has_authored_call` and proposed authored plans in `pyrolyze/src/pyrolyze/runtime/direct.py:2570–2592,2749–2752`. It checks the installed root count after reconciliation at lines 2997–3018. Transactional completion validates the candidate root only when `_authored_mount_plans` has entries, in `runtime/context_state_lcm/render_completion.py:1149–1157,1667–1681`.

**Reproduction and impact.** Under real Qt `mount_root`, let `app` call an ordinary stateful `wrapper`. At phases 0 and 2 the wrapper enters `with panel()` and the panel emits one widget with an exposed mount and an effect cleanup. At phase 1 the wrapper omits the authored invocation. Transactional Mode returned successfully from preparation with `committed_ui() == ()` and ran the cleanup. `root.reconcile()` then rejected zero roots. Phase 2 ran a new setup. Direct Mode reconciled away the widget, ran the cleanup, raised its zero-root error, and closed the Qt root. Phase 2 could no longer recover it.

**Invariant and correction.** Design lines 197–235 require the runtime to validate effective application roots before publication or native writes. Admission must account for the accepted authored projection being removed as well as the proposed projection. Explicit host teardown still needs its retirement path. Add a paired Qt regression checking zero mutation and cleanup on rejection, retained root and logical lifetime, and recovery on the existing root.

**Architectural classification:** New. Round 1 P1-1 checked a surviving nested authored invocation with two proposed roots. Its replay passes. This failure is at the activation boundary when the candidate contains no surviving authored plan, including in Transactional Mode.

### [P1-3] Candidate admission cannot discover the first authored contributor to a shared host

**Location and owner.** Direct Mode filters shared-host groups from retained `authored_roots_seen` and accepted child fibers in `pyrolyze/src/pyrolyze/runtime/direct.py:1930–1956,1968–1976`. Transactional Mode selects a group from accepted scopes and hosts before running participants in `runtime/context_state_lcm/render_context.py:253–283,322–349`. Neither path extends the group when prepared output introduces its first authored contribution at that host.

**Reproduction and impact.** In real Qt, start a `QMainWindow` with its status bar emitted by an ordinary `panel` wrapper and its central label emitted by an independently rendered ordinary wrapper. Queue a change that makes `panel` enter `with authored()` for the first time, emitting the replacement central label and a menu bar. Also queue the ordinary wrapper to replace its central label with the replacement status bar. The combined layout has one widget per role. Direct Mode rejected `central_widget` capacity during native application and closed the root in both setter orders. Transactional Mode rejected when the authored entrant queued first and succeeded in the reverse order. A capacity-two fake-engine replay confirmed native writes and disposals before Direct retirement. In the failing Transactional order, only the ordinary removal published.

**Invariant and correction.** Design lines 165–186 and 272–275 require both schedulers to discover already-pending contributors as preparation reveals affected scopes and attachments. Extend candidate membership when prepared output first identifies the shared host and use the staged outputs for the combined decision. Add paired first-use coverage in both setter orders with a valid combined swap and an invalid combined case that preserves the existing host and lets an unrelated boundary complete.

**Architectural classification:** New. Round 1 P2-1 omitted ordinary siblings of a recognized authored contributor. That case passes. The remaining boundary is initial group discovery when there is no accepted authored contributor, followed by no admission step after its proposed output appears.

### [P2-6] An ordinary wrapper still hides a required planner until after a Direct native write

**Location and owner.** `pyrolyze/src/pyrolyze/runtime/direct.py:2503–2507,2570–2574,2711–2715,2749–2750`. The capability-only projection skips ordinary calls, and a frame without a direct authored call skips enclosing preflight.

**Reproduction and impact.** Omit `AUTHORED_MOUNT_ENGINE`. Mount `root:0` with a legacy panel using a named native-local advert and one caller child. Insert an ordinary `wrapper(phase)` between the enclosing native widget and `with panel(phase)`. Change the enclosing text to `root:1` while adding a second panel root. Direct Mode raises the expected missing-planning diagnostic, but the fake engine records a text write and the native tree retains `root:1`. Transactional Mode leaves `root:0`. A later valid phase reaches `root:2` in both modes.

**Invariant and correction.** Design lines 220–223 and 251–259 require rejection before publication or native mutation when the candidate needs facts an older host cannot supply. When an affected ordinary wrapper introduces or changes an authored invocation, determine its planning requirement before applying enclosing native writes. Retain the shallow regression and add the wrapped case, with zero writes and recovery assertions.

**Architectural classification:** Previously filed root. The remediation closes the direct-call shape. This wrapper exposes the same capability-before-write violation, so P2-6 remains open.

### [P2-7] Grouped preparation uses revisions that arrive after admission

**Location and owner.** Direct Mode snapshots fibers at `pyrolyze/src/pyrolyze/runtime/direct.py:1923–1929` and takes each participant's live dirty state later at lines 2000–2011 and 2649–2655. Transactional Mode records `_requested_revision` in `runtime/context_state_lcm/render_context.py:315–334`, but uses the saved number for failure bookkeeping. Each participant runs against the live state and captures its revision at execution, at lines 202–220 and 347–365.

**Reproduction and impact.** Start with one authored root and an ordinary leaf at one capacity-two attachment. Queue authored expansion to two roots and ordinary removal. While expansion is being prepared, have the provider body call the ordinary setter once to queue showing the leaf again. The first pair is valid. The later show revision is invalid against the expanded host. In both modes and both setter orders, the ordinary render only observed the later `True` state, the first valid pair never published, and the original layout remained after the capacity error. The same capacity exchange without the late revision passed.

**Invariant and correction.** Design lines 165–186 define candidate membership from work pending at the start of preparation and reserve revisions arriving during preparation for a later pass. Preserve the admitted revision's inputs until the candidate reaches its decision and keep the later invalidation separately pending. Add a paired regression requiring the valid pair to publish, then rejecting the later overflow while retaining the layout from the valid pair.

**Architectural classification:** New. This is a revision consistency defect after both boundaries have been correctly identified. Expanding the membership search would still stage the wrong revision.

## 2. Invariant analysis

- A simultaneous provider rename and caller selector change succeeded in both modes and setter orders. The provider-only rename rejected before writes, and the surviving caller's original setter worked after the valid paired change. The two-caller capacity swap and broken-forward priority and recovery tests also passed.
- An inline route rejection attempted to replace a caller's external-store subscription and change its effect dependencies. In both modes, rejection retained the accepted subscription and effect and left no active candidate subscription or native writes. A later valid update installed the new lease and performed cleanup before effect setup. Unmount cleared the final lease and ran final cleanup once.
- The focused split-output and host-move cases passed. Tk rejected mixed pack/grid geometry and recovered through valid all-grid and all-pack placements. The Grip demo retained the routed counter and placement through a theme edit and preset change, while preserving the adjacent unthemed widget's appearance.
- This package changes in-memory render and native publication state. The confirmed failures concern illegal application-root publication, a native failure after incomplete group admission, an enclosing write before a capability rejection, and admission of the wrong revision.

## 3. Risks and next action

The focused evidence leaves arbitrary toolkit faults after native application and additional package combinations untested on this axis. Escalate the three new architectural causes and the open capability boundary for the operator's redesign-or-accept decision under the bounded review loop. The reviewed tuple remains pending implementation acceptance.
