# Direct Mode Design — CONSISTENCY-AXIS REVIEW

**Review object:** `2aade2d029d733111d91996fc6555c45392c857c^..2aade2d029d733111d91996fc6555c45392c857c`, draft `pyrolyze/dev-docs/DirectModeDesign.md` and its developer README entry, committed 2026-12-09.  
**Baseline:** PyRolyze `2aade2d029d733111d91996fc6555c45392c857c`, Qt `7a71971e1670cb9c2f9fec541a3776000c3a5c93`, Tk `e2ff461401cc4afb1bb726c7d344fc4cc6511c24`, DearPyGui `ee8b607dc453fc066e2c3101e65fa9b68be852eb`, GRIP integration `d4bd9838487e03fc90073eef7098787db7c99808`, GRIP core `aa3a9e29c0eaa2c3b2482f337ef112d7cbdfccc2`, and YIDL Lifecycle `e247dc9561c9480d6ef1d28079fd394f1659f515`. Committed sources were read with `git show <pin>:<path>` and searched with `git grep <pin>`.  
**Date:** 2026-12-09  
**Axis:** Consistency against the proposal, public surface, controlling documents, source, and evidence. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: NO-GO** — seven P2 findings block acceptance of the draft. Two P3 findings record narrower inaccuracies. The author-execution contract in P2-2 requires a design decision before re-verdict.

---

## 0. Evidence base

- At the start and end, `git -C pyrolyze rev-parse HEAD` returned the review SHA and `git -C pyrolyze status --porcelain` was empty. All seven pinned commit lookups succeeded at both checkpoints. All four supplied scratch SHA-256 digests matched at both checkpoints. `git show --stat` showed only the new design and developer README entry. Historical PyRolyze commit `5b8ab4a7908880aad8e4064867895f33e306d62a` also resolved.
- The cold surface read covered the PyRolyze README lines 23–157, the proposal’s API block and compiler section at lines 58–82, the Qt README lines 35–119, the Tk README lines 38–109, and the DearPyGui README. The subsequent call trace covered Qt `native_host.py` lines 110–247, Tk `native_host.py` lines 41–145, DearPyGui `native_host.py` lines 15–85, and the GRIP user guide lines 195–267.
- Contract checks covered `AGENTS_GWZ.md`, PyRolyze `AGENTS.md`, `dev-docs/README.md` lines 1–14 and 74–90, `ApiDesignRules.md` and `SemanticUiLibraryDesignRules.md`, `PackageStructureRules.md` sections on the core package and backend integrations, `QtUpdateLatency.md` lines 1–112, and `LifecycleCompatibilityRetirement.md` lines 1–31 and 46–67. User contracts included `docs/user/Hooks_And_State.md` lines 1–153, `docs/user/Mount_And_Mount_Points.md` lines 14–145, and `docs/design/App_Context_Framework.md` lines 13–42.
- Source checks covered PyRolyze `src/pyrolyze/api.py` lines 46–75, 221–280, and 287–457, `hooks.py` lines 14–208, compiler `kernels/v3_14/rewrite.py` lines 445–527, 1833–1916, and 2981–3022, runtime `_equality.py` lines 1–44, `context_state_lcm/component_call_slot_context.py` lines 28–64 and 128–236, `render_completion.py` lines 1–11 and 1430–1478, and `backends/mountable_engine.py` lines 167–324, 394–517, 977–1135, and 1450–1520. I inspected `backends/mounts.py` lines 533–618, the generated Qt `CQLabel` signature, and GRIP integration `core.py` lines 70–234, and located the GRIP priority subscription and YIDL transaction lookup methods. I traced existing compiler diagnostic, array equality, Qt root close, and independent subscription failure test cases from their source.
- I read the pinned scratch `run_probe.py` lines 15–228, `probe_views.py` lines 1–107, relevant `direct_runtime.py` sections from lines 26–633, and all of `results.json`. The only executed calculation was a read-only `python3 -B` extraction of the latency values and ratios. No benchmark, application, or test suite ran during review.

## Surface walkthrough

A Qt user installs the import hook through their launcher, imports the marked `hello_ui` module, and calls `pyrolyze_qt6.native_host.mount_root(hello)`. The pinned host creates `QApplication` and `RenderContext` as needed, mounts the compiled component, posts flushes to the GUI thread, and reconciles `committed_ui()`. The root exposes `.host`, `.widget`, and idempotent `.close()`. Closing retires that root’s work and subscriptions, closes its app contexts, then closes its host. If an effect closes the root inside a flush, retirement waits for the outermost flush boundary. The draft retains Transactional Mode as the default and adds no CLI.

The Direct walkthrough reaches two candidate selectors and no declared return type or owner for the runtime, store, and host. Even if a reviewer assumes the existing Qt root wrapper is reused, the published Qt `hello` calls another decorated component that uses `call_native(UIElement)`. The proposed raw body and metadata field leave that source path unresolved. Tk and DearPyGui have host creation and reconciliation entry points, with toolkit-specific close behavior. Neither pinned host supplies `mount_root`. The walkthrough therefore identifies a Qt-first provisional surface, which the draft should state before describing the later backend integrations. See P2-2 through P2-4.

## Problem, requirement provenance, and scope

The operator authorized committing the proposal and its developer README entry and running this review loop. The underlying objective is faster sparse and bulk rendering while preserving existing behavior. The tracked Qt latency study documents real bulk and sparse costs at its own pinned tuple. The scratch result also records a large gap for the 1,000-row synthetic workloads. The study measures through the Qt event pass that handles repaint. The supplied probe checks label text and identity in offscreen Qt and supplies no repaint measurement.

Runtime, toolkit, dependency, lock, and scratch changes are outside the authorized review patch. The prototype demonstrates a narrow route using existing Qt specs and engine operations with its own author-facing shims, and existing core code already has an incremental native route and robust equality. These are concrete reasons to keep a supported-route feasibility check ahead of any proposed generated-catalog migration. They do not establish reuse through unchanged author entry points. Future host, generator, GRIP, or dependency work requires separate authorization. None is a prerequisite to correcting the design document. In particular, neither moving YIDL into backends nor implementing experimental buffered commits is necessary for the current deliverable.

The tracked latency study separately reports repeated signature resolution and a superlinear subscription mount cost for one multi-atom-tap workload. Those observations support targeted follow-up measurements if authorized. Their likely impacts are repeat Python work on bulk updates and slow initial mounting for that subscription shape. The current evidence does not establish a necessary GRIP core change or a blocker for accepting a corrected draft.

## 1. Findings

### [P2-1] The paired comparison uses an unsupported Transactional evidence column

**Location and invariant.** `DirectModeDesign.md` lines 11–37 and 169–181. The design owns traceability from every named measurement and revision to the corresponding captured run.

**Counterexample and impact.** All seven Transactional values in the table differ from the pinned capture. `results.json` lines 17–30 gives `628.343`, `7.708`, `483.744`, `1273.580`, `8.234`, `7.658`, and `1022.213 ms` in table order. The draft gives `614.32`, `1.04`, `503.25`, `1177.15`, `1.43`, `0.99`, and `965.20 ms`. The runner records an import path, and its workspace `PYTHONPATH` does not pin or record Git revisions. Resolving `5b8ab4a` does not establish which checkout produced either data series. The supplied evidence also lacks the app profiles, function counts, and native paint measurements used by the surrounding narrative. The Edifice-to-probe ratios reproduce, which makes the unsupported Transactional join easy to miss.

**Correction and closure.** Bounded. Use the recorded cohort with its actual provenance, or provide a separately identified capture for another baseline. Describe fixture equivalence in terms of asserted outputs and retained identities. The plain mount statistic uses three samples after two warmups, and the live GRIP mount value is a single observation per worker. Separate profile hypotheses, prior repaint results, and unmeasured production parity from the probe. Recompute all seven table rows and ratios from the designated artifact, then trace each revision, workload, sample count, and timer endpoint to that artifact or its runner.

### [P2-2] A raw function body and metadata field do not provide the existing author execution contract

**Location and invariant.** `DirectModeDesign.md` lines 43–46, 60–65, 78–82, 119–128, and 189–190. If a PyRolyze source form is described as usable in both modes, the compiler and runtime must provide its execution semantics in both. The README’s Qt example and the hook guide supply existing supported source forms.

**Counterexample and impact.** At the pin, an ordinary compiled child symbol remains a wrapper whose body raises `CallFromNonPyrolyzeContext` (`rewrite.py` lines 500–527). Adding `direct_func` to its metadata does not change what happens when an unlowered parent calls that symbol. Even with a component-dispatch wrapper, the published Qt example’s `call_native(UIElement)(...)` still hits a throwing emitter (`api.py` lines 403–409). An independent example of the same execution boundary is a documented custom helper taking an injected `SlotRuntimeContext`. GRIP’s `push_grip_context` relies on such an injection through `use_grip_child_context` before it enters the override or invokes its child. Dispatch for built-in `use_grip` alone cannot make that ordinary custom call work. `use_external_store` also has no current author export to preserve, and core `use_grip(source)` and the integration’s `use_grip(grip, ctx=...)` are distinct existing hooks.

**Correction and closure.** Architectural. Define how a Direct body resolves normal component calls, native emission through `call_native`, and existing injected/slotted helpers and carriers. If the draft is only proposing a supported subset, state that subset and its unsupported forms and diagnostics consistently in the scope, examples, and verification matrix. Do not count a new hook as existing. Trace a marked parent and child using the real imports from the Qt README, plus a custom injected or nested GRIP helper. For each, the draft must specify successful shared behavior or a deliberate supported boundary with a reproducible diagnostic. The corresponding implementation gate should use unchanged authored fixtures for every claimed shared form.

### [P2-3] Compilerless decoration changes the existing import-time diagnostic

**Location and invariant.** `DirectModeDesign.md` lines 5, 78–82, and 201. The `pyrolyze` decorator and import path own the documented `PyrolyzeNotCompiledError` for a module that reaches decoration without a required transform. The draft promises that Transactional behavior remains intact.

**Counterexample and impact.** Import an unmarked module with a top-level `@pyrolyze` component. Today `api.py` lines 287–339 and `test_rr_l03_not_compiled.py` reject it at decoration and report the missing marker. Under the proposal the same import succeeds and stores `_func=None`, and a later Transactional mount would require new validation to avoid invoking `None`. An import with no later mount silently loses the original diagnostic. Moving this check also changes when marked modules loaded with a missing import hook fail unless the design explicitly keeps that path.

**Correction and closure.** Bounded. Keep the existing decorator diagnostic in the initial dual-mode design and defer compilerless admission, or identify the deliberate compatibility amendment and obtain its authorization before treating it as a requirement. Confirm the original unmarked, marked-without-hook, and `__main__` scenarios through the existing diagnostic fixtures. If a future compilerless route is approved, add a distinct positive case and prove the Transactional admission error occurs before allocating a host or runtime resources.

### [P2-4] The provisional root API leaves the Direct app-context lifecycle uncallable

**Location and invariant.** `DirectModeDesign.md` lines 60–73, 119–122, and 207–215. The root-selection surface owns mode, root lifetime, and provision of the app context required before the first render. The API rules at `ApiDesignRules.md` lines 11–26 and 48–72 require explicit signatures and ownership.

**Counterexample and impact.** Walk the documented GRIP setup. `install_grip_session(store, grok)` must run before mount, and a host-bound store needs the actual app object. The existing Qt `mount_root` creates its own host and context, and accepts only component positional arguments. The proposed `mount_root(..., runtime=DirectRuntime())` and `mount_direct_root(...)` do not define a host/store/application setup order or a return and close contract. On the default path used in the first walkthrough, an ambient `use_grip` without the session fails on the first render with the installed-session diagnostic. Tk and DearPyGui have no equivalent root selection API at the pins, even though the opening scope names both.

**Correction and closure.** Bounded. Show one provisional typed Qt selection form with Transactional as the default, the existing root ownership and close behavior accounted for, and a way to install the session on the correct store before first mount. Identify Tk and DearPyGui as later host integration work. Walk one plain Qt app and one ambient GRIP app from imports to first render and close. Include ownership of the app, per-root store and subscriptions, and the caller-owned Grok. The activation check should close one of two mounted roots and still receive updates on its peer.

### [P2-5] The Direct child memoization predicate raises for supported author values

**Location and invariant.** `DirectModeDesign.md` lines 102–110 and 191–194. The runtime owns identity-first, guarded equality for author values. `src/pyrolyze/runtime/_equality.py` lines 1–44 and `tests/test_rr_l03_equality.py` lines 15–62 and 73–135 establish the contract.

**Counterexample and impact.** Render a child with an `Arr(1)` argument and then render its parent with a fresh `Arr(2)` for the same child. `child.args == next_args`, or its keyword equivalent, asks for the truth value of an ambiguous equality result and raises. The guarded existing comparison treats the new value as changed. The draft therefore turns a valid argument update into a failed Direct render and incorrectly describes the full comparison as constant time.

**Correction and closure.** Bounded. Apply the shared identity-first comparison contract to author values entering the Direct memoization predicate. State when a constant-time skip is actually possible. Reuse the existing array-like fixture to cover same-object reuse and changed positional and keyword arguments, ensuring each changed case re-renders without an equality exception.

### [P2-6] The proposed shared attach path leaves out constructor-time parent resolution

**Location and invariant.** `DirectModeDesign.md` lines 124–142 and 210–212. The native host and attachment layer together own backend placement, including constructing a Tk widget under the intended parent before applying mount state.

**Counterexample and impact.** Create two Tk hosts and emit a root with no explicit `master` in the second host. Tk’s `native_host.py` lines 96–116 supplies the second host’s root explicitly to prevent tkinter from using its first default root. For nested widgets the engine resolves the attachment before injecting the implicit parent (`mountable_engine.py` lines 1011–1019 and 1498–1520). `_create_mountable` at lines 488–517 consumes effective props without inferring `master`, inaccurately attributed to it by the draft. `_build_mount_advert_dag` produces routing inputs. `apply_mount_states` consumes already constructed attachment states. Running these operations around a bare create cannot make a widget constructed under the wrong Tk interpreter belong to the intended host.

**Correction and closure.** Bounded for the design. Describe host and mount preparation before native creation, and identify the shared route that turns directives and adverts into resolved attachments and ordered mount states. Use Qt-only language where the generic seam is still unproven. Before claiming Tk parity, verify two hosts, an implicitly parented root and nested child in the second host, and an explicit `master` case. Verify an advert-routed attachment through the same preparation path.

### [P2-7] Buffered Direct claims rollback after native operations have begun

**Location and invariant.** `DirectModeDesign.md` lines 157–176, 181, and 195. The research proposal’s commit phase owns the declared guarantee after the first externally visible operation.

**Counterexample and impact.** Queue two setter operations. During commit the first writes to a native widget and the second raises. Discarding the remaining buffer, restoring hook slots, and dropping tentative subscriptions leaves the first mutation in place. If the first setter emits a signal, another observer can already have seen it. The sketched undo log contains no native compensation. “Full commit/rollback” therefore overstates the mechanism, especially when the comparison puts a blanket “Full STM” label on the existing runtime. The pinned `render_completion.py` lines 1–11 and 1458–1468 distinguish candidate graph publication from domain effects. Qt native reconcile follows flush and is outside that graph transaction.

**Correction and closure.** Bounded as a text correction because Slice 4 is optional. Specify which staging failures discard pending changes, which commit-stage failures can leave partial native publication, and which capabilities are research questions. Keep native, hook, subscription and effect guarantees phase-specific in the comparison. Add a proposed failure check in which the second real native operation raises after the first becomes observable. Treat any stronger rollback claim as contingent on demonstrating compensation, isolation, and the declared observer semantics.

### [P3-1] The effect timing comparison confuses graph publication with native reconcile

**Location and invariant.** `DirectModeDesign.md` line 118. The runtime and host own distinct author-observable boundaries.

**Counterexample and impact.** An updated component’s Transactional effect can observe the previous native widget state because Qt runs `flush()` before `reconcile()` (`native_host.py` lines 183–201). The proposed Direct effect after native patching observes the replacement state. The author hook guide promises after render commit, and the host distinguishes commit from native reconcile. The concrete Direct timing rule therefore should not be described as an exact Transactional match.

**Correction and closure.** Record the selected timing and its migration consequence in the matrix. A test using an already-mounted widget and an effect that reads its current property can distinguish the two boundaries.

### [P3-2] The parity gate includes mode-specific tests by construction

**Location and invariant.** `DirectModeDesign.md` lines 201–215. Verification should distinguish shared author behavior from engine-specific guarantees and cover known differences without redefining existing goldens.

**Counterexample and impact.** A nominally non-rollback test for compiler graph output or distinct AST slot identities has no unchanged Direct assertion. Section 5 expressly gives Direct a different identity and execution model. Broad parameterization therefore either produces failures by design or encourages replacing otherwise valid Transactional assertions.

**Correction and closure.** Define the gate as reusable author-facing behavioral fixtures for the claimed shared subset, with engine-specific assertions for deliberate differences. Identify representative fixture groups, including hook behavior, native mount and callbacks, and GRIP subscription lifecycle, and check that existing compiler and Transactional regression coverage remains applicable.

## 2. Invariant analysis

- The developer README labels the proposal as a design and keeps the Lifecycle-backed runtime as current authority. Accepting a corrected draft need not amend the retirement record now. Future activation would need to update the active runtime and authoring documentation together, including the “one runtime behaviour” clause.
- The design separates authored widget calls, registration, and runtime helpers and uses a strategy object or constructor in place of string or enum selection. The evidence supports keeping one public widget callable per semantic element. The draft’s unresolved dispatch boundary is a functional omission in that shape.
- Existing Qt `WIDGET_SPECS`, native engine helpers, and priority subscriptions are real reuse points. The prototype demonstrates useful output and identity checks for a narrow fixture with no production API selection. No evidence made dependency changes necessary for the design checkpoint.
- The Edifice and Direct columns, with rounding, and all seven Direct-versus-Edifice ratios are consistent with the captured output. The shared-GRIP assertions check pane and label identity, expected text, and priority listener identity, and the finalizer checks listener release. These checks do not establish the separately claimed app profiling or production performance.
- The third-party YIDL lookup routines named in the profile narrative exist in the pinned source. Source existence gives no count, duration, or attribution to a particular run.
- Matching keyed child widgets, keeping the existing Transactional default, and preserving one runtime per root are coherent design goals. The nominal Qt host contract gives an existing lifecycle boundary to reuse once Direct root integration is specified.

## 3. Risks and next action

The probe provides no measured headroom for full host behavior, effects, general native emits, or mount advertisements. Its timer also leaves native repaint outside the measured workload. These are limits on what the proposal can claim, and future tests can measure them after implementation is separately authorized.

Revise the committed draft in one documentation patch. Resolve the author execution boundary, correct the captured evidence and compatibility claims, and return the revised tuple for focused re-verdict.