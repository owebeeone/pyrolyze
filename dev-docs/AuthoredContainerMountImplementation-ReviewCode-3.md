# Authored container mount implementation — CODE-AXIS REVIEW

**Review object:** Authored container mount implementation, round 3, settled candidate. `pyrolyze/dev-docs/AuthoredContainerMountDesign.md` is the accepted controlling design and retains its draft heading.  
**Date:** 12 December 2026, Australia/Sydney  
**Axis:** Code and Surface. Independent, adversarial, read-only review of runtime contracts, call paths, compatibility, and author-facing documentation. The other axis runs in parallel. This report relies on my own evidence and is filed verbatim by the lane owner.

| Repository | Baseline | Reviewed HEAD |
| --- | --- | --- |
| `pyrolyze` | `f565e7199b2f3878b6ca2450c74d509e4d0e61cd` | `d7b36cdb05ac2b2c23753787d9f204c1adc0dbea` |
| `pyrolyze-qt6` | `677d1a569f27ecfc98720892349a0ac40a7b8621` | `ab1a870327d6d11b474c54d5529a31ac83210598` |
| `pyrolyze-tk` | `f9f7779105f74a786213375e446875656d135ad4` | `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` |
| `grip-pyrolyze` | `dcce831e405a47e64a197e3793438287a38cbb89` | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` |

**Verdict: NO-GO** — One P1 and three P2 findings block. Three findings extend previously filed candidate membership, mutation boundary, or revision consistency defects. One exposes a new isolation regression in the round-three grouping rule.

---

## 0. Evidence base

- Verified `git rev-parse HEAD` and empty `git status --porcelain` at the start and end in all four worktrees. Used the pinned baseline and incremental diffs, `git show HEAD:` for controlling documents and earlier Code findings, and numbered source reads. `git diff --check` flagged four trailing-whitespace lines in the two earlier filed Code reports. The other three repositories passed that check.
- Read the public layout and composition guides, both backend READMEs and the core backend guide, and the Grip demo guide before code, design, or earlier findings. Then read the accepted requirements and design, their acceptance checkpoints, the implementation brief, the prior Code review, and the continuation plan.
- Traced route lookup and attachment validation in `pyrolyze/src/pyrolyze/runtime/authored_mounts.py:83–183,186–367`, Direct staging and application in `runtime/direct.py:837–856,928–963,1961–2099,2626–2665,2874–2941,3138–3209,3724–3773`, Transactional grouping and publication in `runtime/context_state_lcm/render_context.py:256–286,311–418`, `render_completion.py:1122–1166,1673–1692`, and store delivery in `subscription_binding.py:53–79,141–174`. Read `runtime/render_state.py`, Transactional root collection at `container_slot_context.py:86–215`, and the engine’s shared-constraint predicate at `backends/mountable_engine.py:1422–1436`.
- Traced the normal backend entry points and fallback in `pyrolyze-qt6/src/pyrolyze_qt6/native_host.py:234–264,297–384`, `pyrolyze-tk/src/pyrolyze_tk/native_host.py:239–249,352–430`, and Tk geometry validation and apply in `pyrolyze-tk/src/pyrolyze_tk/engine.py:49–82`. Read the Grip schema and `examples/themed_panel` entry point, panel, model, and adapters.
- Ran the authorized tests with the four pinned source trees on `PYTHONPATH`, bytecode writes disabled, Qt offscreen, and pytest’s cache provider disabled. Core authored mounts, Direct parity and failures, context graph, and window tests passed **173** cases. Qt authored mounts and declarative windows passed **14**. Tk authored mounts and windows passed **10**. Grip themed panel passed **4**.
- Ran independent inline probes with `load_transformed_namespace`, the normal Qt `mount_root`, and separate Direct and Transactional processes. Inspected committed UI, native attachment, widget identity, window title, and subsequent recovery. Used a captured flush poster to set the pending order deterministically. The findings below specify the source shapes and results.
- Reran flag-off native smoke checks using the pinned backend sources and the published PyRolyze 0.1.2 core package. All four Qt/Tk × Direct/Transactional runs passed. The supplied round-three Twine log records passes for eight distributions. I inspected those records and used the pinned sources for runtime tests.

## Problem, requirement provenance, and scope

The operator requested ordered sibling roots for authored `with` components, explicit public exposure and invocation-specific forwarding, inference of an unqualified destination only when one root offers native default rules, and continued native-local ownership. A live child requesting a missing dynamic destination must cause the candidate to fail. The accepted design also requires both runtimes to decide a candidate against the complete participating revisions, preserve accepted output on rejection, and leave independent work eligible. The operator separately authorized Qt and Tk to render zero application roots after a successful initial mount when `allow_empty_root=True`.

Authorized changes cover PyRolyze runtime, guides and tests, Qt and Tk host integration, Tk geometry constraints, and the Grip Pyrolyze schema and demo. Grip core, YIDL, other backends, packaging infrastructure, and GWZ configuration supplied reference evidence. Publication, tags, versions, and further performance tuning are deferred.

Qt’s existing mount engine and the successful native sibling swaps establish that the necessary placement and cardinality facts are already available. A reverse-order Transactional application-root swap reaches the requested one-window final state through the normal Qt host. The no-planning control also establishes that the normal ordinary-child failure isolation route can deliver the valid label update. The responsible components for the findings are the PyRolyze schedulers, preparation paths, and subscription bindings. The observed defects establish no additional dependency or native adapter prerequisite.

**Separate infrastructure follow-up.** `packages/official-pyrolyze-tk.log` records a Tcl initialization failure when an interpreter requiring Tcl 9.0.3 loads a 9.0.4 script. That environment could exercise native Tk after matching the interpreter and Tcl installation. The native Tk suites and flag-off floor checks ran successfully in the available test environment. The recorded mismatch does not block this implementation gate.

## Prior-finding closure

I replaced the original reviewer on the Code axis and reran their open counterexamples.

| Original ID | Original counterexample and rerun | Disposition |
| --- | --- | --- |
| Code P0-1 | Called a raw factory in an authored caller under an exposed Qt default. Its returned `QWidget` contained a `QVBoxLayout`, a native stretch selector, and a keyed label. Both modes mounted the subtree, applied stretch, and updated the text on the original native label. The canonical raw subtree fixture passed too. | **CLOSED** |
| Code P1-1 | The installed central/status role swap and first authored admission under `QMainWindow` now succeed in both queue orders and both modes, with an ordinary wrapper on one participant. Either invalid installed revision preserves the previous attachments. The separate native host’s label now updates after rejection in both orders. The canonical coalesced-ancestor isolation fixture passed. The same required candidate membership still fails at the application attachment boundary, detailed in P1-1 below. | **OPEN** |
| Code P1-2 | Queued only the previously empty gate to introduce a second central contribution. Both modes rejected the invalid update, kept the same `QMainWindow` and old central widget, and recovered. The paired first-use fixture observed zero writes. P2-1 below covers a different call path in which the scheduled boundary also owns an ancestor property write. | **CLOSED** |
| Code P2-5 | Suppressed Qt’s planning registration and replayed the ordinary-wrapper sequence with a native-local route. Both modes reported that `panel` requires authored mount planning, kept `outer:0` and `caller:0`, and recovered to `outer:2` and `caller:2`. The focused direct, nested, first-use, and retained-provider variants passed, including single execution and ordinary error isolation on the legacy route. | **CLOSED** |
| Code P2-6 | Mounted Qt labels `A` and `B` with empty default, `no_emit`, and nested named directives between them. Both modes kept the two legal roots in order, rejected a native root emitted into the nested directive, retained the accepted layout, and recovered. The canonical paired fixture measured zero writes on rejection. | **CLOSED** |
| Code P3-4 | The composition guide now introduces the one-widget example as a single-widget case and separately explains multi-root composition, eligible roots, and exposed defaults. The opening, example, and rules table agree. | **CLOSED** |
| Flag-off compatibility and opt-in host checks | With published PyRolyze 0.1.2, the pinned Qt and Tk hosts mounted a native label through ordinary `mount_root` and closed cleanly in both modes. The pinned Qt and Tk timer fixtures also passed startup cardinality, flag-off rejection, and the opt-in 1 → 0 → 1 lifecycle with the same setter and one render context. | **PASS** |

## 1. Findings

### [P1-1] Both schedulers omit the application host from shared attachment preparation

**Location.** `pyrolyze/src/pyrolyze/runtime/direct.py:1968–2006,2641–2654,3182–3203` and `pyrolyze/src/pyrolyze/runtime/context_state_lcm/render_context.py:256–274,333–372`. Transactional application-root validation is reached through `render_completion.py:1153–1157,1673–1692`.

**Reproduction.** Mount an application through Qt `mount_root` with `allow_empty_root` left at its default. Have it call two ordinary components. `plain()` initially emits `QWidget(objectName="old")`. `gate()` initially emits nothing and later enters `with panel():` with a caller label. `panel()` emits one `QWidget(objectName="new")` with an exposed default inside its layout. Queue the setter that enables `gate` and the setter that removes `plain` before flushing. The final candidate has exactly one window.

- Transactional addition-first raises `panel [default]: application host requires 1 root widget; received 2`. It then publishes the removal separately. `committed_ui()` is empty and native reconciliation rejects the zero-root result while the old widget remains visible. Removal-first succeeds and mounts `new`.
- Direct raises the authored count-two error and then `DirectRenderContext requires exactly one root native widget; received 0` in both setter orders. The root is retired and `root.widget` is `None`.

**Invariant and correction.** The design’s **Candidate membership** and **Route and attachment checks** require the runtime to prepare all pending emissions that jointly determine effective application roots and check their final set against host admission before apply. Both schedulers exclude the application attachment from their same-host selection because its native-parent identity is `None`. Direct then synchronizes application-root cardinality after applying individual components. Include the application attachment in candidate membership and reconcile it at the accepted group boundary. Add a paired native regression with both queue orders, initial `old`, final `new`, and no intermediate zero or two roots observed by the application host. Also rerun the isolated invalid authored addition and check that the old window remains usable.

**Architectural classification.** Continuation of Code P1-1, shared candidate membership. The original native-parent scenarios now pass. This reproduction adds the application attachment boundary and exercises its separate apply path.

### [P2-1] Direct applies enclosing properties before discovering an invalid authored route through an ordinary call

**Location.** `pyrolyze/src/pyrolyze/runtime/direct.py:1318–1323,2914–2941,3153–3164,3724–3773`.

**Reproduction.** Use the normal Qt host with planning enabled. `app` renders `QMainWindow(windowTitle=f"outer:{phase}")` and calls `ordinary(phase)`, which calls `gate(phase)`. `gate` uses `with panel(phase == 1):` and requests `mount_key("local")` for a caller label. `panel` has one `QScrollArea` with a native-local `local` advert. At phase 1 it also emits a `QLabel`. The local route was valid with the sole root and cannot serve the multi-root proposal. Both modes diagnose `panel [mount_key('local')]: no exposed mount matched`. Transactional retains `outer:0` and `caller:0`. Direct retains `caller:0` but the same window’s title becomes `outer:1`. Both recover to phase 2 on the original window. Suppressing only Qt planning registration makes the legacy capability rejection preserve both accepted values.

**Invariant and correction.** The design’s **Route and attachment checks** require Direct to reject a determinably invalid authored proposal before native writes. `has_authored_call` is local to the frame containing the authored `with`; the ordinary root frame starts native reconciliation before the nested frame prepares its route. The legacy-only traversal already reaches the nested frame before applying. Make planning-enabled preparation reach affected authored work through ordinary calls before the enclosing candidate mutates. As a closure test, use the normal backend with the two ordinary calls, record title changes, and assert zero signals and no accepted-state changes on rejection, followed by successful recovery.

**Architectural classification.** Continuation of the pre-write mutation-boundary defect family. The original Code P1-2 counterexample now validates an independently scheduled update against its native parent. The original Code P2-5 legacy-capability path also passes. This case shows that the equivalent transitive boundary remains incomplete with planning enabled.

### [P2-2] A retained external-store read can consume a later revision during group preparation

**Location.** `pyrolyze/src/pyrolyze/runtime/render_state.py:21–48`, `pyrolyze/src/pyrolyze/runtime/direct.py:837–856,939–949,1994–1998`, and `pyrolyze/src/pyrolyze/runtime/context_state_lcm/subscription_binding.py:53–79,158–174` and `render_context.py:364–372`.

**Reproduction.** Put an authored `panel` and an ordinary `plain` sibling under Qt `QMainWindow`. The panel initially provides a status bar and menu bar. Its queued setter swaps its status bar contribution for a central label. The ordinary sibling provides the old central label when `shown = use_grip(source)` is true, using a synchronous `ExternalStoreRef`. Before flushing, queue the panel setter and publish `shown=False`. The control run reads `False` and mounts the panel’s central label in both modes. In the failing run, make the earlier panel body synchronously publish `shown=True` to the same source once during preparation. Both modes read `True` in place of the pending `False`, reject with `central_widget exceeds max_children=1`, and keep the original `plain` central label. I observed this in both setter orders.

**Invariant and correction.** **Candidate membership** says revisions that arrive during preparation remain pending for a later pass. The `use_state` hold orders setters, but retained subscribers still fetch the live store value on demand. Deferring the notification alone would still let an already-dirty binding read the later value. Have the runtime stage the participating store value with its revision, using the existing subscription read interface, and retain a later notification as later work. The paired closure test should observe the valid initial swap commit, rejection of the subsequent overflow, and the accepted panel central label still mounted. Keep the case where the source publishes before preparation as a control.

**Architectural classification.** Continuation of State P2-7, revision consistency. The setter-only regression passes. This probe reaches another supported input path through the same preparation boundary.

### [P2-3] The new constrained-host grouping consumes independent ordinary updates

**Location.** `pyrolyze/src/pyrolyze/backends/mountable_engine.py:1427–1436`, `pyrolyze/src/pyrolyze/runtime/direct.py:1968–1998,2041–2071`, and `pyrolyze/src/pyrolyze/runtime/context_state_lcm/render_context.py:340–357,364–396`.

**Reproduction.** Mount a `QMainWindow` with two ordinary child components and zero authored invocations. One component owns a `QMenuBar` and raises `RuntimeError("ordinary body failed")` when a setter changes its state. The other owns the central `QLabel` and only changes its text from `before` to `after`. Queue both setters before flushing. On both modes, in both setter orders, the render reports the menu error and the label remains `before` after the next flush and a second explicit flush. Suppress only Qt’s planning registration and rerun. Both modes report the same menu error and update the label to `after`. The incremental diff shows the candidate’s new ability to group these components based solely on their host’s finite attachment capacity.

**Invariant and correction.** **Candidate membership** preserves independent prepare and apply boundaries. Existing ordinary-child error isolation applies to the central label’s property-only update. The host’s capacity describes possible interactions. The prepared changes in this case share no attachment change. Keep speculative collection for the first authored admission and decide which updates actually share a route or attachment before sharing their failure outcome. Add the ordinary Qt probe to both modes and both queue orders. Require the menu error and the label update together, and retain the first-use capacity swap regression.

**Architectural classification.** New isolation regression in the round-three cohort rule. The broad admission predicate widens the failure boundary even when every participant is ordinary. It has a separate closure condition from P1-1, which concerns a missing participant required for a valid joint proposal.

## 2. Invariant analysis

- **Ownership, selector priority, and order.** A native Qt probe passed a header as `ComponentRef`, invoked it twice, and forwarded each invocation’s `actions` under separate names. Both modes used exact names, so `mount_key("RIGHT"), mount_key("left")` reached `left`. Each layout held its authored label, its inner caller label, then its outer caller label. The paired tests also covered a public and native-local key overlap, same-anchor aliases, and rejection when a matched forward loses its terminal target while a later alternative remains available.
- **Roots and retained callers.** Both modes passed the nested empty-directive reconstructions, sole eligible default inference, unexposed nested-route checks, split outputs with one logical lifetime, and native-wrapper host movement. Changing the accepted whole subtree from one raw label value to another retained the nested native instance in both modes.
- **Native host integration.** The contract’s actual entry points are the backend `native_host.mount_root` functions. They register planning facts and run `configure_store` before initial rendering. Both flag-off fallback paths work with supported older core. The Tk authored fixture rejected conflicting `pack` and `grid`, then applied valid geometry-manager changes through the native host.
- **Grip app context and opt-in styling.** The demo installs the Grip session through `configure_store`, reads the live `Theme` under the authored caller, and passes resolved role values to the backend widgets. Native checks verified body appearance, routed counter style and order, unthemed peer appearance, and one counter lifetime through parameter edit and preset replacement. Tk consumes the supported button text size and retains toolkit button colors.

## Surface

I read the layout, composition, backend, and Grip guides cold and then ran the layout examples through Qt in both modes. In the native-local example, `advertise_mount(key, target=...)` names grid cells. `mount(mount_key(key))` places the navigation label and `mount(default)` places the main label in the cell marked `default=True`. In the authored example, `expose=True` publishes a destination on its owning invocation. The unqualified label reaches the exposed `body` default. The button uses `header_actions`, which forwards `actions` on that particular header invocation. Both examples mounted with the documented placements. The first example includes `mount_root` and `root.close()` and the authored fragment uses the same lifecycle.

`allow_empty_root` defaults to `False` and takes effect only after a successful initial mount. A reader can find the flag next to the application-root lifecycle in the backend guide. Qt retains the application’s quit-on-last-window policy and the guide shows the setting for a Qt app that should wait to reopen. Tk withdraws its application window during the empty interval. Both timer fixtures exercised the documented lifecycle.

The Grip guide gives the opt-in entry points `python -m examples.themed_panel qt` and `python -m examples.themed_panel tk` from a checkout with the matching packages installed. I ran `--help`, which showed a required backend and the optional `--check` exercise-and-exit path. The normal path runs the native loop and pairs root closure with Grip session cleanup. The guide explains which appearance fields each backend uses and includes the adjacent native-appearance panel as the default styling path for widgets without a supplied theme.

## 3. Risks and next action

Keep the implementation gate closed and apply the review-loop disposition to the exact tuple. Any further candidate should demonstrate a single application-root decision for the valid swap, zero enclosing writes on transitive rejection, separate delivery of later subscriber revisions, and ordinary child failure isolation under planning-enabled hosts. These checks can run through the existing native entry points and dependencies.
