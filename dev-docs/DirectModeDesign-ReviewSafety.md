# Direct Mode Design — SAFETY-AXIS REVIEW

**Review object:** `2aade2d029d733111d91996fc6555c45392c857c^..2aade2d029d733111d91996fc6555c45392c857c`, including `dev-docs/DirectModeDesign.md` and its developer README entry. Draft design, dated 2026-12-09.  
**Baseline:** PyRolyze `2aade2d029d733111d91996fc6555c45392c857c`. Reference commits were read with `git show <pin>:<path>` and located with `git grep <pattern> <pin>`.  
**Date:** 2026-12-09  
**Axis:** Safety. Independent, adversarial, read-only review of failure recovery, resource ownership, reentry, and compatibility. No evidence from the parallel axis was used. Filed verbatim by the lane owner.

**Verdict: NO-GO** — Nine P2 findings block draft acceptance. One P3 finding records a measurement provenance defect.

---

## 0. Evidence base

`git show --stat` confirmed that the target changes only the proposal and developer README. PyRolyze HEAD matched the target and `git status --porcelain` was empty at the start and end. `git cat-file -e <pin>^{commit}` resolved all six reference commits at both checks.

| Reference | Commit |
| --- | --- |
| `pyrolyze-qt6` | `7a71971e1670cb9c2f9fec541a3776000c3a5c93` |
| `pyrolyze-tk` | `e2ff461401cc4afb1bb726c7d344fc4cc6511c24` |
| `pyrolyze-dearpygui` | `ee8b607dc453fc066e2c3101e65fa9b68be852eb` |
| `grip-pyrolyze` | `d4bd9838487e03fc90073eef7098787db7c99808` |
| `grip-py` | `aa3a9e29c0eaa2c3b2482f337ef112d7cbdfccc2` |
| `yidl-lifecycle` | `e247dc9561c9480d6ef1d28079fd394f1659f515` |

- Read the proposal in full, the developer README entry and document precedence, `AGENTS_GWZ.md`, PyRolyze `AGENTS.md`, the review-loop skill, and `ApiDesignRules.md`, `SemanticUiLibraryDesignRules.md`, `PackageStructureRules.md`, and `QtUpdateLatency.md`. Checked the public README on loading and errors, `docs/user/Hooks_And_State.md:50–153`, and `docs/user/Mount_And_Mount_Points.md:95–161`.
- Inspected PyRolyze `src/pyrolyze/api.py:60–75, 175–231, 295–339`, compiler `rewrite.py:448–527, 1070–1126`, runtime `context_state_lcm/render_context.py:127–247, 253–338, 418–433`, `subscription_binding.py:33–153`, `_support.py:835–897`, `_equality.py:1–44`, `backends/mountable_engine.py:202–455, 488–517, 634–752, 1049–1111, 1348–1401`, and `backends/mounts.py:533–617`. Read the applicable keyed-loop and equality regression sources.
- Inspected Qt `native_host.py:116–247`, `engine.py:51–132, 238–271, 432–512`, and the existing nested-close and controlled-widget tests. Inspected Tk `native_host.py:96–145`, DearPyGui `engine.py:42–102`, `host.py:51–68`, and `items.py:10–15`, `grip-pyrolyze` `core.py:173–234`, `grip-py` `grok_impl.py:98–112` and `drip.py:103–127, 158–164, 238–263`, and YIDL Lifecycle `transaction_yidl.py:71–81, 535–572`.
- The four `scratch/direct-mode-probe/` SHA-256 values matched the supplied hashes at both checks. Read `direct_runtime.py:25–633`, `probe_views.py:1–107`, `run_probe.py:15–40, 45–184, 193–229`, and `results.json:1–47`. Read-only Python rechecked the JSON values and ratios. Counterexamples below are source traces and state sequences. No benchmarks, tests, or builds were run.

## Problem, requirement provenance, and scope

The operator authorized the proposal, developer README entry, and review evidence in PyRolyze. The performance objective is faster sparse and bulk rendering while preserving existing behavior. The measurements establish a reason to investigate. `QtUpdateLatency.md:54–69` attributes sparse scaling partly to whole-tree native reconciliation and bulk cost chiefly to component reruns. The pinned probe records improvement on seven offscreen Qt workloads using simple label trees, live GRIP, and successful close. It provides feasibility evidence for a narrower runtime path.

The supported alternatives to check before requiring dependency work are targeted native reconciliation using the existing mount-state route and a core Direct Mode proof using the existing widget specs and `ExternalStoreRef`. `apply_mount_states` already skips equal states, and the GRIP package already provides the store protocol through its existing context resolution. Neither fact establishes full Direct Mode parity. The native host and adapter checks in P2-5 establish where generic helpers fall short. No YIDL, GRIP, toolkit, generator, or infrastructure change is established as a prerequisite for accepting revised design documentation. Backend and dependency repositories, runtime implementation, rollout, release work, and scratch artifacts remain reference-only for this review.

The reported superlinear initial GRIP subscription cost is a separate opportunity. The 40×40 multi-atom tap case mounted in 15.3 s with GRIP and 6.0 s with local state, while retained-subscription value updates tracked one another. A separate GRIP investigation could measure resolver costs across provider shapes. This observation does not block the Direct Mode design deliverable. `dev-docs/QtUpdateLatency.md:78–88`.

## 1. Findings

### [P2-1] Ambient Direct state can cross an independent root boundary

**Location:** `dev-docs/DirectModeDesign.md:68–72, 114–128, 137–142`. **Classification:** Bounded execution-scope contract.

The Direct runtime owns isolation of each root’s hooks, emit target, keys, selectors, and lexical data. The proposed module-level active pointers and stacks have no root entry or suspension boundary. Root A can enter a keyed mount scope and synchronously mount root B on the same GUI thread. Swapping just the active runtime and fiber leaves A’s key and selector stacks visible when B emits. The scratch path illustrates this directly by saving and restoring the two pointers while its emitter reads the shared selector and key stacks. A callback dispatched while A’s body pumps the GUI loop presents the same isolation problem if it inherits A’s render scope. A root can acquire the wrong placement or resolve another scope’s data. That violates the proposal’s independent-root and lexical-context promises.

Specify a root- and render-thread-owned execution frame covering all render state, restoration on exceptional exit, and suspension across host callbacks or entry to another root. Give explicit Transactional context precedence in a nested mixed-mode call. **Draft closure:** Trace Direct A → Direct B and Direct A → Transactional B within A’s active selector and override scopes, including a raising B. At implementation, check B uses its own selectors and values and A resumes with its original scope.

### [P2-2] The posted-flush latch does not serialize same-root reentry

**Location:** `dev-docs/DirectModeDesign.md:102–110, 118–121`. **Classification:** Bounded scheduler contract.

The Direct scheduler owns ordering of dirty work and retirement. A flush reads value 1 and emits work, then enters a synchronous callback that pumps Qt. A worker notification for value 2 reaches the GUI thread. Once the first posted callback has been consumed, the described scheduler can post another flush. That flush can publish value 2 before the first flush resumes and installs value 1. A depth sort cannot order these two attempts. Simply rejecting the inner callback can also strand value 2 if no one rearms the queue. Close during either callback can tear down objects the first flush still intends to update. The current Qt host and render context already protect these cases, including a modal-loop close test. `pyrolyze-qt6` `src/pyrolyze_qt6/native_host.py:186–229`, `tests/test_pyside6_native_host.py:508–568`, and PyRolyze `render_context.py:253–267, 325–331, 418–433`.

Specify one active mount or flush per root through native patching and action delivery. Preserve requests that arrive after a render’s snapshot, rearm pending work on exit, retire after the active operation unwinds, and validate queued notifications against the live owner on delivery. Preserve the existing render-thread rule for state setters unless a different rule is separately accepted. **Draft closure:** Trace value 1 → nested notification for value 2 → outer completion, then repeat with close queued inside the nested loop. The future implementation gate should assert the latest value wins exactly once and no work reaches retired resources.

### [P2-3] The flat keyed identity permits state to move between nested items

**Location:** `dev-docs/DirectModeDesign.md:88–91, 137–139, 187–193`. **Classification:** Bounded reconciliation contract.

Direct reconciliation owns stable identity for keyed children. Consider two teams flattened into one native container. An outer loop is keyed by team ID and an inner loop by member ID, with member `1` valid in both teams. If emissions carry the innermost key, as in `direct_runtime.py:123–133, 190–196, 229–237, 440–467`, both stateful rows have the same proposed `(fn, key)` identity. Reordering the teams can transfer a row’s hook state or discard it. Duplicate detection across the flattened siblings alone would reject valid distinct loop items. The compiled baseline scopes each item to its owning loop and rejects duplicates within that loop. `src/pyrolyze/runtime/context_state_lcm/_support.py:874–897`.

Define the keyed identity scope and path and how repeated emissions by one item are distinguished. Define when ambiguous identity is rejected before patching. The documented unkeyed branch tradeoff does not resolve nested keyed identity. **Draft closure:** Trace two inner items sharing an ID under different outer items, reorder the outer items, and trace a duplicate ID within one inner loop. Preserve each distinct row’s state and subscription ownership in the first case and diagnose the duplicate in the second. Make both executable at the reconciliation slice.

### [P2-4] Raw argument equality can abort a supported render

**Location:** `dev-docs/DirectModeDesign.md:109, 193`. **Classification:** Bounded comparison rule.

The Direct memoization check owns safe change detection for public component arguments. Render a clean child with an array-like prop, then have the parent pass a distinct array-like prop. Evaluating the specified `args == next_args` or `kwargs == next_kwargs` can raise on the prop’s non-Boolean equality result. The existing runtime deliberately handles this by treating an unequal or indeterminate comparison as changed, and it ships an array-like regression fixture. `src/pyrolyze/runtime/_equality.py:1–44` and `tests/test_rr_l03_equality.py:15–62, 73–100`.

Specify the existing identity-first, exception-tolerant equality rule or its semantic equivalent. **Draft closure:** Trace identical and distinct instances of the existing array-like fixture. The implementation gate should demonstrate retention for the same object and a successful rerender for a distinct value passed in either argument form.

### [P2-5] The generic native path bypasses host-owned creation and placement

**Location:** `dev-docs/DirectModeDesign.md:43–55, 124–135, 210–215`. **Classification:** Architectural native mutation boundary.

The native adapter owns host binding and toolkit-specific placement. Calling generic `apply_mount_states` for a Qt widget whose layout changes bypasses the Qt override that releases the old layout before installing the new one. Qt refuses the new `setLayout` while the old layout is installed. DearPyGui supplies the active host and tag scope in its `mount`/`update` path and `_mount_node`. Calling `_create_mountable` directly can fail with “No active DearPyGui runtime host.” Tk injects the root’s `master` in the host before native construction. A direct constructor on the second host without that binding can create the widget in the first window. `pyrolyze-qt6` `engine.py:89–118, 469–512`, `pyrolyze-dearpygui` `engine.py:58–102`, `host.py:51–60`, `items.py:10–15`, and `pyrolyze-tk` `native_host.py:96–120`.

Define the adapter-owned path for creation, placement, and remount. Make Direct availability conditional on evidence for each admitted backend. An existing adapter path is a valid starting point for parity, while the sparse fast path can be assessed separately inside that boundary. **Draft closure:** Trace the existing hooks for Qt layout replacement, Tk host parenting, and DearPyGui host and tag selection, or explicitly leave the unsupported backend outside the admitted slice. Set backend-specific execution gates before admitting each adapter.

### [P2-6] The post-event callback cannot find the Direct controlled widget

**Location:** `dev-docs/DirectModeDesign.md:94–100, 109, 129–132, 194, 210–211`. **Classification:** Bounded event and value-property contract.

Direct native registration owns the mapping from an editable native object to its current declared value. The draft reuses `_apply_mount_events` and `after_event_dispatch`. In the current engine, `_apply_mount_events` installs dispatch callbacks but does not register the node used by `reassert_value_props`. That registration occurs in `_mount_node` and on replacement. A controlled checkable button declared unchecked can be clicked, and its handler can refuse the edit by changing no state. No flush runs, and the existing reassertion callback sees no node if Direct used only the listed helpers. The button remains checked. `src/pyrolyze/backends/mountable_engine.py:383–391, 440–451, 650–673, 696–718` and `pyrolyze-qt6` `tests/test_rr_l26_qt_catalog.py:524–576`.

Specify the registration and invalidation of the Direct widget’s current prop owner and preserve post-event scheduling and engine-write guards. **Draft closure:** Trace a rejected edit with an empty dirty queue, an accepted edit, and a callback delivered after replacement. The implementation gate should use the existing controlled-widget fixtures to verify rejected-edit reassertion, accepted-edit cursor behavior, and inert late delivery to the removed object.

### [P2-7] Pure Direct failure has no defined retirement path for partial work

**Location:** `dev-docs/DirectModeDesign.md:110, 118, 129–135, 176, 195, 203–206`. **Classification:** Bounded failure and ownership contract within the proposed non-rollback runtime.

The Direct root owns every resource acquired during an attempt and must decide whether the mounted state can continue. During initial mount, child A subscribes and creates a widget. Child B then raises before their parent installs the reconciled child list. Root close can walk the installed tree and still miss A. The scratch reconciliation demonstrates that acquisition can precede installation into the parent list. `direct_runtime.py:157–187, 348–374, 417–437`. On a later remount, attachment can fail after the old unmount callback has run. Retrying the old state can duplicate that callback, while aborting cleanup can strand listeners and event registrations. The baseline explicitly drains unmount work despite a raising handler and distinguishes post-publication action errors from an unknown render outcome. `src/pyrolyze/backends/mountable_engine.py:202–214, 1348–1401` and `docs/user/Hooks_And_State.md:120–136`.

Define ownership from acquisition through installation or retirement, with idempotent teardown of installed and partially acquired resources. Specify when a failure can leave the root usable, when uncertain native state requires retiring the root, and how post-patch lifecycle and effect failures are reported while remaining cleanup drains. **Draft closure:** Trace exceptions before attachment, halfway through attachment or remount, and during post-patch setup or cleanup. At implementation, fault-inject those boundaries and assert every acquired resource is accounted for, stale callbacks are inert, and failure reporting identifies whether a new root is needed.

### [P2-8] Direct-only decoration displaces the existing Transactional admission check

**Location:** `dev-docs/DirectModeDesign.md:65–72, 78–82`. **Classification:** Bounded compatibility contract.

The decorator and mode entry points own diagnosis when a component has no callable for the selected runtime. The proposal says the plain decorator returns metadata with `_func=None` and that Transactional mount raises `PyrolyzeNotCompiledError` “as today.” Today the decorator raises when it is evaluated. The pinned Qt entry and the public README example invoke `_func` directly. With the new metadata and the preserved existing call path, an application that imported without a functioning compiler instead proceeds to mount and receives a `NoneType` call error. `src/pyrolyze/api.py:295–339`, `README.md:90–103, 151–157`, and `pyrolyze-qt6` `src/pyrolyze_qt6/native_host.py:232–247`.

Keep the existing failure contract at this gate by deferring plain undecorated-by-the-compiler execution, or explicitly define the revised compatibility contract and its mode-specific admission checks. Account for older component metadata and catalogs as well as absent Direct callables. **Draft closure:** Walk the documented Transactional host path with an untransformed definition and the Direct path with an older Transactional-only component. At implementation, each unsupported path should fail with an actionable reason and release any resources already acquired.

### [P2-9] Buffered commit promises to undo writes it has already performed

**Location:** `dev-docs/DirectModeDesign.md:157–181, 195, 216–218`. **Classification:** Architectural limitation of native rollback. The draft can close it by narrowing the research claim.

The commit owner is responsible for respecting the advertised rollback boundary. The draft queues native operations, applies them sequentially and runs arbitrary effects, then says an exception discards the queue with “zero Qt widgets mutated.” If the first write succeeds and the second raises, discarding the queue cannot undo the first. If a shared parent attachment detaches an old layout or the first effect performs an external action, an undo slice over hooks cannot restore the observable state. The pinned native code includes separate detach and apply phases and immediate deletion of a replaced Qt layout. `src/pyrolyze/backends/mounts.py:533–617` and `pyrolyze-qt6` `engine.py:469–500`. The YIDL reference itself tracks publication and after-actions as distinct outcomes. `yidl-lifecycle` `transaction_yidl.py:71–81, 535–572`.

Limit the research hypothesis to discarding staged work before native writes. Identify constructor, subscription, native apply, and effect visibility separately. Treat commit-time compensation or atomic publication and sibling savepoints over shared attachments as unproven research outside the Pure Direct gate. **Draft closure:** Trace a staging failure, a second-write failure, and a post-publication effect failure, including which sibling edits can be observed. Any later claim of atomicity needs a separate architecture and fault-injection gate.

### [P3-1] The saved results do not substantiate the stated paired Transactional column

**Location:** `dev-docs/DirectModeDesign.md:20–37, 171–175`. **Classification:** Bounded evidence correction.

The proposal labels the Transactional column as part of a paired fresh-process probe. The pinned results record `628.343` ms for plain mount and `7.708` ms for plain single-row update, while the table gives `614.32` and `1.04` ms. The other five Transactional entries also differ. The saved runner points at worktree source and records the import path without recording the Git SHA in the result. `scratch/direct-mode-probe/results.json:17–30` and `run_probe.py:165–184, 201–218`. The record supports the Direct-versus-Edifice ratios but does not substantiate the attribution of the paired Transactional column. **Closure:** Cite separate provenance for the historical numbers or report the paired numbers from the stated artifact. Mark production parity after adding missing functionality as a hypothesis.

## 2. Invariant analysis

- The mode selection is explicitly per-root, opt-in, and homogeneous over a tree. That addresses accidental default activation at the design level. It cannot by itself isolate ambient execution state during nested entry or diagnose missing mode capabilities. P2-1 and P2-8 cover those boundaries.
- A retained GRIP subscription can read the latest value through its getter. The pinned producer takes a subscriber snapshot before delivery, and the existing Transactional binding rechecks resource liveness after posting. A callback from a retired subscription need not change a live value if it is fenced and carries only invalidation. A notification that indiscriminately installs its payload would lose that property. Stable hook order is an explicit Direct design rule. The keyed identity finding concerns legal calls with stable hook order.
- The unchanged-attachment fast path is sound if its equality witness covers actual mounted object identity, mount-point resolution, and selector values. The existing comparison includes these fields. A retained fiber can still contain a replacement mountable. A selector change on a clean component or an independently dirty descendant must reach the nearest native owner before the optimization applies. `src/pyrolyze/backends/mountable_engine.py:1049–1065, 1812–1828`.
- The scratch harness checks label and listener identity through steady-state updates and observes listener release after ordinary close. Its separate façade, single Qt UI path, and happy-path widgets provide no evidence for nested GUI delivery, effect faults, cross-backend placement, or rollback.
- The proposal’s default Transactional path keeps its established render boundary. Existing native reconciliation and post-publication effects occur outside full render-state rollback. That distinction also limits what an optional Direct buffer may claim.

## 3. Risks and next action

Offscreen update timings establish prototype headroom. Real-window scheduling and paint, full authoring parity, and additional backend adapters require evidence at future implementation gates. The next action is a bounded design remediation against this exact revision. The amendment should resolve the reported ownership and compatibility sequences, narrow the optional rollback claim, and return for a Safety re-verdict before any runtime or dependency implementation is authorized.