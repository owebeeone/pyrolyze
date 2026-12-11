# Authored container mount implementation — CODE-AXIS REVIEW

**Review object:** Round 4 of the authored container mount implementation. The settled candidate includes `pyrolyze/dev-docs/AuthoredContainerMountDesign.md`, the accepted controlling design, which retains its draft status line.  
**Date:** 12 December 2026, Australia/Sydney  
**Axis:** Code and Surface. Independent, adversarial, read-only review of runtime contracts, call paths, compatibility, and author-facing documentation. The other axis runs in parallel. This report relies on my own evidence and is filed verbatim by the lane owner.

| Repository | Baseline | Reviewed HEAD |
| --- | --- | --- |
| `pyrolyze` | `f565e7199b2f3878b6ca2450c74d509e4d0e61cd` | `87880049a596319bbe8b4227052e3b9a8f438d1f` |
| `pyrolyze-qt6` | `677d1a569f27ecfc98720892349a0ac40a7b8621` | `ab1a870327d6d11b474c54d5529a31ac83210598` |
| `pyrolyze-tk` | `f9f7779105f74a786213375e446875656d135ad4` | `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` |
| `grip-pyrolyze` | `dcce831e405a47e64a197e3793438287a38cbb89` | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` |

**Verdict: NO-GO** — one P1 and three P2 findings block acceptance. A valid root exchange can retire the Direct host, and the original retained-store counterexample still fails in Transactional Mode.

---

## 0. Evidence base

- Verified `git rev-parse HEAD` and empty `git status --porcelain` for all four worktrees at the start and end. Inspected the pinned ranges and the round-four core delta from `7cad50812c180fd33a5485df1f6f93d0bf8cd19a` using `git diff`, `git show HEAD:`, and line-numbered source reads.
- Read the public layout, composition, backend, and Grip guides before implementation or design materials. Then read the accepted requirements and design, their acceptance checkpoints, the implementation brief, the committed round-three remediation plan, and the round-three Code report.
- Traced both schedulers, subscription capture and refresh, and Direct staging and apply through `runtime/direct.py`, `runtime/render_state.py`, `runtime/context_state_lcm/{render_context,render_completion,subscription_binding}.py`, and the shared resolver in `runtime/authored_mounts.py`. Traced native entry points through Qt and Tk `native_host.py`, geometry checks through Tk `engine.py`, and Grip session setup and styling through `examples/themed_panel/` and `src/grip_pyrolyze/appearance.py`.
- Replayed the five open cases independently using inline compiled sources and real Qt `native_host.mount_root`. Then varied source order, queue order, wrapper depth, the empty-root flag, and the location of independent work. Also ran the documented layout examples and probes for passed components, invocation isolation, case-sensitive selector fallback, and multi-level forward ordering.
- Ran read-only focused pytest suites with bytecode and pytest cache disabled. Core `test_authored_container_mounts.py`, `test_direct_mode_parity.py`, `test_direct_mode_failures.py`, `test_windows.py`, and `test_context_graph*.py` passed **185** tests. Qt authored and declarative window tests passed **14**, Tk authored and window tests passed **10**, and Grip themed-panel tests passed **4**. The focused suite includes the combined application-root and late-store fixture, which also passed in my independent native Qt version.
- Reran the flag-off native smoke with published PyRolyze `0.1.2` and pinned Qt and Tk sources. Both modes passed on both backends. Read the supplied round-four Twine results, which record eight passing distributions, and the wheel import record. I did not rebuild the distributions.

## Problem, requirement provenance, and scope

The operator asked to remove the single-root limit for authored `with`, preserve ordered layout and mount ownership, add explicit public exposure and forwarding, and support dynamic destinations and stable caller state in both modes. The operator also authorized a live opt-in Grip demo with one shared Qt and Tk schema, and separately authorized `allow_empty_root=False` by default, with the opt-in taking effect after initial mount. The requirements and design define final attachment validation, rejection before native writes, and independent completion of work outside a failed attachment. The design’s **Candidate membership** section explicitly reserves revisions arriving during preparation for a later pass.

The implementation scope covers PyRolyze runtime, guides and tests, Qt and Tk integration and Tk geometry constraints, and the Grip schema and demo. The reopened proof changes PyRolyze core and its regressions. The other three pinned repositories supply the hosts and reference behavior. Grip core, YIDL, the compiler, other backends, workspace configuration, performance tuning, and release infrastructure are outside the reopened implementation scope.

The real Qt host already provides the required cardinality facts. The simpler native root exchange passes in both modes, and Transactional Mode handles the retained-wrapper exchange that fails in Direct. The synchronous external-store probe uses the existing `ExternalStoreRef` interface. Its control and the combined application-root case demonstrate that the existing host and subscription interfaces support the requested behavior. The findings concern where PyRolyze applies the root decision, captures admitted input, and retains independent work. They require no dependency changes or additional guarantees from Qt, Tk, or Grip. The package and older-core checks established no external prerequisite for these corrections.

## Prior-finding closure

I inherited the Code-axis counterexamples and replayed all five cases identified by the committed remediation plan.

| Prior case | Independent replay on the pinned tuple | Disposition |
| --- | --- | --- |
| State P1-2, accepted public application root removal | Flag-off rejection preserved the identical Qt widget, its title, and its mounted effect in both modes. A valid later update recovered on that widget. Explicit `root.close()` ran the effect cleanup once. | **Closed** |
| Code P1-1 / State P1-4, application-root membership | The original `plain`-to-`gate` exchange succeeded in both modes and both setter orders. An isolated authored addition rejected the two-root proposal and kept `old`. The native central/status role swap fixture passed. Adding a retained ordinary wrapper to the outgoing root reaches a distinct failure during Direct apply. | **Original membership replay closed. Transitive apply blocked by P1-1 below.** |
| Code P2-1, enclosing update through ordinary wrappers | With Qt planning enabled, the original two-wrapper rerender produced zero title-change signals, retained `outer:0` and `caller:0`, and recovered on the same window in both modes. The analogous initial render still starts native work in Direct. | **Original update replay closed. Startup blocked by P2-3 below.** |
| Code P2-2 / State P2-7, later external-store revision | In the original `QMainWindow` control, publishing `False` before preparation installed the panel’s central label in both modes. Publishing `True` synchronously during preparation left that label installed in Direct, as required. Transactional retained the original ordinary central label in both setter orders. | **Open in Transactional Mode. P2-1 below.** |
| Code P2-3 / State P2-8, ordinary failure isolation | The throwing ordinary menu and pending central label replay reported the menu error and delivered `after` in both modes, both orders, and with Qt planning registration enabled or suppressed. An authored preparation rejection still strands independent work. | **Original ordinary-body replay closed. Authored rejection blocked by P2-2 below.** |

## 1. Findings

### [P1-1] A retained Direct child reconciles the application root before the accepted group finishes

**Location.** `pyrolyze/src/pyrolyze/runtime/direct.py:2072–2129,2325–2336,3255–3290,3827–3832`. Qt wires a Direct retirement to `root.close()` in `pyrolyze-qt6/src/pyrolyze_qt6/native_host.py:351–359`.

**Reproduction and impact.** Start a Qt app that calls `plain(control)` followed by `gate(control)`. `plain` owns a setter for `shown=True` and always calls `ordinary(shown)`. The retained `ordinary` component conditionally emits `QWidget(objectName="old")`. `gate` owns a setter for `shown=False`. When enabled, it uses `with panel():` to emit `QWidget(objectName="new")` and route a label to an exposed default in its layout. Queue `gate=True` and `plain=False` before flushing. The final candidate has one root.

With the flag off, Direct raises `DirectRenderContext requires exactly one root native widget; received 0` in both setter orders, closes the host, and leaves `root.widget` as `None`. Reversing the two calls in the app source succeeds. Transactional succeeds in both source orders. With the flag on, Direct ends with `new` but calls Qt’s application-root clearing hook once during the exchange. Transactional records zero such calls. That hook represents a host lifecycle transition that the accepted candidate never requested.

**Invariant and correction.** The accepted design assigns effective application-root admission and apply to the complete group. Direct validates the group’s final projection but gives `shared_host=True` only to its participant frames. The retained descendant’s prepared frame applies with the default `shared_host=False` and can call `_sync_application_root` while the enclosing group is still applying. Direct must keep application-root reconciliation owned by the accepted apply boundary throughout nested application. Add the native Qt regression with both source orders, both setter orders, and both flag settings. Assert one replacement with no empty callback or retirement.

**Classification.** New architectural cause in the group’s transitive apply boundary. The previous application-root finding concerned missing participants at preparation. This case passes the group’s cardinality check and fails after that decision.

### [P2-1] Transactional root preparation can read a later store revision before any input hold

**Location.** `pyrolyze/src/pyrolyze/runtime/context_state_lcm/render_context.py:315–381`, `render_completion.py:1121–1141`, and `subscription_binding.py:54–82,161–177`.

**Reproduction and impact.** Put `with panel(): pass` and `plain(control)` under one Qt `QMainWindow`. The panel’s setter changes its contribution from a status bar to a central label while retaining its menu bar. `plain` initially emits the old central label based on `shown = use_grip(source)`, where `source` is a synchronous `ExternalStoreRef`. Queue the panel setter and publish `False` before the flush. During preparation of the panel’s new output, synchronously publish `True` once. Without the late publication, both modes install the panel label. With it, Transactional reports `panel [enclosing placement]: mount point 'central_widget' exceeds max_children=1` and retains the old label in both orders. Direct installs the panel label and rejects the later overflow.

Tracing the Transactional counterexample showed the scheduler root entering `_run_boundary()` and invoking the retained reader at revision 2 before `hold_render_state` ran. The later hold captured revision 2. The combined application-root regression exercises a group formed from separate scheduled boundaries, where the hold runs before their bodies.

**Invariant and correction.** Under **Candidate membership**, a later notification cannot replace an admitted input while the candidate is preparing. PyRolyze’s Transactional scheduler needs to protect the admitted input values when preparation enters through an enclosing scheduled boundary, including covered subscribers it will invoke. Add the native `QMainWindow` replay in both orders. Assert acceptance of the earlier swap, later overflow rejection, and retention of the new central label.

**Classification.** Open continuation of Code P2-2, revision consistency. The original counterexample still fails.

### [P2-2] An authored preparation rejection consumes unrelated pending work sharing the same host

**Location.** `pyrolyze/src/pyrolyze/runtime/direct.py:1969–2021,2081–2130` and `pyrolyze/src/pyrolyze/runtime/context_state_lcm/render_context.py:336–362,397–414`.

**Reproduction and impact.** Mount `old` through the strict Qt application entry point. Queue `gate=True` to add a second authored root and simultaneously queue a setter on an unrelated component that emits no widgets and only runs `use_effect` for its updated count. Both modes correctly reject the second root and keep `old`. The effect log stays `[0]` after that flush and another explicit flush instead of reaching `[0, 1]`. Both setter orders reproduce it.

The same failure occurs under a native host. Under a `QMainWindow`, queue a status bar’s tooltip update and an authored panel change that makes its live `mount_key("local")` unavailable. Both modes report the authored route failure. The status bar’s tooltip stays `before` instead of reaching `after`, including after a second flush.

**Invariant and correction.** The design’s **Candidate membership** section keeps work outside a failed attachment eligible. A shared parent can justify collecting potential contributors. It gives no dependency to a no-output effect or to the unchanged attachment of this status bar. The ordinary-body recovery added in round four does not cover these rejection paths. Keep the invalid proposal rejected and let independently admissible staged work complete against the accepted attachments. Add paired regressions for the no-output effect and the property-only sibling in both queue orders. Keep the tests that require real competing attachment changes to decide together.

**Classification.** Continuation of the overly broad shared-host failure boundary identified in Code P2-3. This replay reaches the authored-rejection branch and the newly grouped application attachment.

### [P2-3] Direct startup writes native widgets before validating an authored route behind ordinary calls

**Location.** `pyrolyze/src/pyrolyze/runtime/direct.py:1811–1837,2868–2873,2985–2989,3010–3025,3683–3727`. `pyrolyze/src/pyrolyze/backends/mountable_engine.py:261–303` performs native creation.

**Reproduction and impact.** Start the wrapped invalid-route replay at its invalid phase. The app emits a `QMainWindow`, then a `QStatusBar` with mount and unmount observers, then calls `ordinary(1)`, which calls `gate(1)`. The gate requests `mount_key("local")` from a two-root panel whose advert stays native-local. Both modes diagnose `no exposed mount matched`. On the normal Qt entry point, Transactional records zero native creates and zero callbacks. Direct creates the main window and status bar, invokes the status bar’s `on_mount`, and then invokes `on_unmount` while unwinding the rejected startup. Those callbacks make the rejected proposal externally observable.

**Invariant and correction.** The requirements and design require authored placement rejection before native mutation. Direct’s transitive preparation is disabled while `_mounting_root` is true. The local `has_authored_call` check reaches the invalid route only when a lower ordinary frame is executed. Run the necessary transitive authored preparation before the first native creation on startup and reuse the staged output on valid startup. Add the paired native fixture with a native-operation counter and lifecycle observers. The invalid startup should report the route error with zero operations and callbacks, and a valid startup should still mount normally.

**Classification.** Continuation of the transitive pre-write boundary identified in Code P2-1. The literal update is fixed. Initial preparation has a separate admission guard.

## 2. Invariant analysis

- **Ownership, scope, and selector priority.** I passed a header as `ComponentRef`, invoked it twice through `with`, and forwarded each invocation’s `actions` under a separate name. Both runtimes kept the names scoped to the selected invocation. The selector list `mount_key("RIGHT"), mount_key("left")` reached `left` through exact key comparison and ordered fallback. Focused fixtures verified public/native-local overlap, visibility only through a forward, and rejection when the matched forward loses its terminal target despite a later usable alternative.
- **Attachment and anchor ordering.** A three-level Qt probe routed through multiple alias names to one inner anchor. Both modes rendered the exact sequence `first`, `inner`, `middle`, `outer-b`, `outer-a`, `last`. The outer sibling stayed adjacent to the authored root. The paired fixtures also passed unique eligible-root inference, structural root eligibility, split output with one logical lifetime, and state retention through native wrapper and host moves.
- **Native entry points and compatibility.** Qt and Tk provide planning facts through their normal `mount_root` paths. Flag-off smoke with published PyRolyze `0.1.2` mounted and closed a native label in both modes. The Qt and Tk timer fixtures passed initial cardinality and the opt-in 1 → 0 → 1 lifecycle. The Tk authored integration rejected `pack`/`grid` conflicts and applied a valid manager change.
- **Grip theme and app context.** The demo installs the Grip session in `configure_store` before first render and reads the live `Theme` under the authored caller. Its Qt and Tk checks exercise a field edit, a preset replacement, the same routed counter lifetime and native body, and unchanged appearance on the unthemed peer. The Tk adapter uses the button text size and leaves button colors to the toolkit.

## Surface

The layout guide’s native-local example names grid cells with `advertise_mount(key, target=...)`. A passed component selects the navigation cell with `mount(SIDEBAR)` and the main cell with `mount(default)`. In the authored example, `expose=True` publishes a destination on its owning invocation. The plain label uses the exposed `body` default. The button selects `header_actions`, which forwards `actions` on the specific nested header invocation. I ran both examples through Qt in both modes and observed the documented placements. The composition guide distinguishes inline `with` bodies from passing a ready-made `ComponentRef`, and the complete examples pair `mount_root` with `root.close()`.

The backend guide places `allow_empty_root` beside the root lifecycle and states its `False` default, one-root startup requirement, and Qt event-loop policy. Grip’s opt-in entry point is `python -m examples.themed_panel qt` or `python -m examples.themed_panel tk` from the checkout with matching packages. The demo help shows the required backend and optional `--check` exercise-and-exit path. The regular path pairs the native event loop with root closure and Grip cleanup. The guide states the Qt and Tk field mappings and shows the toolkit-default peer beside the opted-in panel. I found no separate Surface blocker.

## 3. Risks and next action

Keep this exact tuple unaccepted. The lane owner should record the new architectural apply-boundary finding under the review-loop stop rule and return the disposition to the operator. The focused and package checks cover ordinary placement and the simpler root exchange. They do not establish the nested application lifecycle, enclosing-boundary input capture, authored rejection isolation, or startup mutation guarantees exercised above.
