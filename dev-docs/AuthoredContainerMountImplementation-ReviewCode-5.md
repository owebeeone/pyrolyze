# Authored container mount implementation — CODE-AXIS REVIEW

**Review object:** Round 5 of the authored container mount implementation. The controlling `pyrolyze/dev-docs/AuthoredContainerMountDesign.md` at `df8cf97baf04b3d222e8734d3a7240d798658aef` retains its “draft for discussion” status line. The ownership checkpoint records acceptance of the design alone on 11 December 2026.  
**Baseline:** The table records the original baselines and reviewed revisions. I inspected pinned Git ranges and line-numbered files from clean worktrees.  
**Date:** 12 December 2026, Australia/Sydney  
**Axis:** Code and Surface. Independent, adversarial, read-only review of runtime call paths, compatibility, and the author-facing API. The other axis runs in parallel. This report relies on my own evidence and is filed verbatim by the lane owner.

| Repository | Baseline | Reviewed HEAD |
| --- | --- | --- |
| `pyrolyze` | `f565e7199b2f3878b6ca2450c74d509e4d0e61cd` | `df8cf97baf04b3d222e8734d3a7240d798658aef` |
| `pyrolyze-qt6` | `677d1a569f27ecfc98720892349a0ac40a7b8621` | `ab1a870327d6d11b474c54d5529a31ac83210598` |
| `pyrolyze-tk` | `f9f7779105f74a786213375e446875656d135ad4` | `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` |
| `grip-pyrolyze` | `dcce831e405a47e64a197e3793438287a38cbb89` | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` |

**Verdict: NO-GO** — one P1 and three P2 findings block acceptance. A valid application-owned root exchange can close a Direct app. The reopened scheduler and recovery paths still discard valid work.

---

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Round 4 Code P1-1 | Keep application-root synchronization at the accepted group while nested frames apply. | Independently replayed the Qt exchange of an outgoing root behind a retained ordinary wrapper and an incoming authored root. With separate setters, the replacement mounted in both modes, both source orders, both setter orders, and both flag settings. No empty-root callback fired. Moving the same exchange under a single enclosing setter still reaches premature synchronization. | Original replay passes. Continuation in P1-1 below. |
| Round 4 Code P2-1 | Hold admitted store inputs before entering a Transactional ancestor that consumed a queued subscriber. | Replayed the status-to-central swap in a Qt `QMainWindow`. The ordinary reader had already been notified of `False` when the panel synchronously published `True` during preparation. In both modes and setter orders, `panel` became central, the later overflow was diagnosed, and an explicit valid follow-up restored `old` on the same window. A retained ancestor variant still fails in Direct. | Original replay passes. Continuation in P2-1 below. |
| Round 4 Code P2-2 | Preserve unrelated effect-only and property-only updates after authored rejection. | Replayed strict-root rejection while a no-output sibling updated an effect. Both modes delivered `[0, 1]` and retained `old` in both queue orders. Also replayed native role isolation on a Qt `QMainWindow`, with an invalid private route under its status bar and a separately queued central label tooltip change. Both modes retained the layout and applied the tooltip and effect. The dependent-attachment control in `test_authored_container_mounts.py` passed. | Original isolation cases pass. Covered-boundary continuation in P2-2 and a new recovery restriction in P2-3. |
| Round 4 Code P2-3 | Prepare through ordinary wrappers before Direct startup creates any native widgets and reuse the staged bodies. | Replayed invalid Qt startup through two ordinary wrappers. It diagnosed `no exposed mount matched`, recorded zero Direct native creates, and delivered zero mount or unmount callbacks in both modes. The paired valid-startup regression verified that each body ran once and the caller child reached its host. The wrapped valid → invalid → valid update retained the window and suppressed the rejected title change. | Closed. |

## Changed-range analysis

The specific range `87880049a596319bbe8b4227052e3b9a8f438d1f..df8cf97baf04b3d222e8734d3a7240d798658aef` adds transitive Direct startup preparation, recovery after a shared-host rejection, an application-host entry in Direct’s deferred synchronization map, and propagation of matched native hosts through nested Direct preparation. Transactional Mode retains covered scheduler members, captures their inputs before enclosing preparation, and retries structurally unchanged work after a grouped failure. The range also adds regressions and review records. Qt, Tk, Grip, and the compiler have no continuation changes.

P1-1, P2-1, and P2-2 continue previously observed boundary failures through enclosing entry paths that bypass the corrections for the original cases. P2-3 is a **new architectural root cause in the rejection recovery policy**. The new recovery path equates independence with an entirely unchanged attachment tree, even after a participant is collected and staged and even when its proposed attachment is disjoint from the failed route. P2-2 concerns which pending members reach recovery. P2-3 concerns which of those members recovery can accept.

## 0. Evidence base

- Verified all four exact HEADs with `git rev-parse HEAD` and empty `git status --porcelain` at start and end. Inspected the history and ranges from each baseline, including the specific round-five core range. `git diff --check` passed on source, tests, public docs, and examples in all four baseline ranges. The unfiltered round-five check flagged two Markdown hard breaks in the filed round-four Code report.
- Read `docs/guide/components.md:317–374`, `docs/guide/layout-and-mount-points.md:578–712`, `docs/guide/lifecycle-and-native-widgets.md`, and `docs/guide/backends.md:278–349` before the implementation and controlling documents. Read Grip’s `docs/UserGuide.md` section “Live theming with authored mounts” and `examples/themed_panel/{__main__,panel,qt,tk,theme}.py`. Then read the requirements, design, ownership checkpoint, round-four Code report, remediation plan, and verdict checkpoint.
- Traced the Direct scheduler and preparation/apply paths in `src/pyrolyze/runtime/direct.py:1964–2195,2350–2428,2655–2905,3033–3146,3305–3375,4115–4142`. Traced Transactional membership and recovery in `src/pyrolyze/runtime/context_state_lcm/render_context.py:299–529` and input capture and completion in `render_completion.py:1122–1210`. Read the common route resolver, the render-state hold, native host registration and empty-root paths, Tk geometry checks, and the Grip theme mapping.
- Ran read-only `python -B -m pytest -q -p no:cacheprovider` with the pinned sources, bytecode disabled, and Qt offscreen. Core’s four authorized test files passed 167 tests. Qt authored and declarative window tests passed 14. Tk authored and window tests passed 10. Grip’s themed panel tests passed four.
- Used isolated `-B` processes and `load_transformed_namespace` with the real Qt `mount_root` for the closure replays and findings below. The probes varied source order, scheduler order, empty-root policy, and the boundary owning the setter. I also ran both documented Qt layout examples in both modes, replayed the legacy example with planning registration suppressed, and checked ordinary child-error isolation with planning enabled and suppressed.

## Problem, requirement provenance, and scope

The operator requested authored `with` containers with ordered sibling roots under one logical invocation, explicit named and default exposure, private mount ownership and forwarding, and valid dynamic routing with stable caller state and legacy compatibility in both modes. The operator also authorized opt-in Grip theming with one schema across Qt and Tk and an empty running application root only by explicit opt-in after a successful initial mount. The application owns its quit policy.

The design’s **Candidate membership** section requires preparing all contributors to an affected attachment together, reserving later revisions for a later pass, and keeping independent work eligible after a rejection. **Route and attachment checks** and **Apply through each runtime** assign validation and complete application to Pyrolyze’s runtime, using read-only facts from the host. The round-five failures are premature publication of root cardinality, a late store revision entering the admitted candidate, and two ways independently admissible work is discarded.

Pyrolyze core, its tests, and the review records are editable for this continuation. Qt, Tk, and Grip are pinned verification hosts. The compiler, dependency packages, managed workspace files, and release infrastructure are reference-only. The successful separately scheduled exchanges, ordinary failure controls, and disjoint-menu control on the same native host establish that the existing Qt attachment metadata, application-root callback, and external-store interface can support the required behavior. The corrections belong in the runtime’s existing preparation, apply, and recovery boundaries. No dependency or infrastructure change is a prerequisite. Additional performance tuning and publication decisions remain deferred.

## 1. Findings

### [P1-1] An app-owned Direct render exposes intermediate application root cardinality

**Location.** `pyrolyze/src/pyrolyze/runtime/direct.py:2152–2156,3317–3356,4115–4132`.

**Reproduction and impact.** Start a Qt app that renders `outgoing(not swapped)` and `incoming(swapped)` and owns the `use_state(False)` setter for `swapped`. The outgoing component always invokes a retained ordinary wrapper that conditionally emits `QWidget(objectName="old")`. The incoming component conditionally invokes `with panel():` and routes a label through the panel’s exposed default to the layout of `QWidget(objectName="new")`. Flip the app’s setter once. The final candidate contains one root.

In Direct, with outgoing first and the flag off, the host closes with `received 0`. With outgoing first and the flag on, the exchange reaches `new` but fires one empty-root callback. With incoming first, both flag settings close the host with `received 2`. Transactional installs `new` with its routed label and fires zero empty-root callbacks in all four configurations.

**Invariant and correction.** Pyrolyze Direct owns application-root synchronization for the complete accepted candidate. `_render_shared_mount_host` already defers the application host using `None`. Reconciliation entered through the app-owned `_component_render_steps` only defers native fiber hosts. Retained nested components can therefore synchronize the application before the app’s child list finishes applying. Keep the application host under the enclosing accepted apply scope through nested frames, then synchronize final cardinality once. Extend the native exchange regression with the app-owned setter, both source orders, and both flag settings. Assert an open host, the routed label, and zero empty-root callbacks.

**Classification.** Continuation of round-four Code P1-1. The original nested synchronization defect remains reachable through an app-owned apply.

### [P2-1] Direct reads a later store revision inside a retained enclosing component

**Location.** `pyrolyze/src/pyrolyze/runtime/direct.py:1971–2017,2054–2070,2814–2905`.

**Reproduction and impact.** Have the app call `window(control)` as an ordinary component. `window` owns the swap setter and emits a `QMainWindow` with `with panel(control, swap): pass` followed by `plain(control)`. Initially the panel emits a status bar and menu and the plain reader emits central label `old` while its `ExternalStoreRef` is `True`. Queue `swap=True` and publish `False` before flushing. During preparation of the panel’s replacement central label, synchronously publish `True` once.

The two admitted updates should install the panel’s central label. The later revision would add `old` back and must be rejected separately. Direct reports central widget overflow and leaves `old` in both queue orders. Transactional installs `panel`, rejects only the later overflow, and accepts a subsequent valid reversal.

**Invariant and correction.** The design’s **Candidate membership** section requires later revisions to wait for another pass. Direct’s shared-host grouping does not join these two queue entries because `window` sits outside the `QMainWindow` it emits and the subscriber sits inside it. The encompassing hold at lines 2005–2009 only applies to `_root_fiber`. Capture the admitted inputs for covered subscribers before preparation of a retained enclosing component that can consume them. Add the retained `window(control)` case to the paired native store regression in both queue orders and check acceptance, later rejection, and recovery.

**Classification.** Continuation of round-four Code P2-1, admitted inputs under an enclosing render. The original Transactional replay is fixed. Direct’s root-only hold leaves the retained enclosing path exposed.

### [P2-2] Transactional loses independent covered work after an enclosing route rejection

**Location.** `pyrolyze/src/pyrolyze/runtime/context_state_lcm/render_context.py:323–328,380–415,432–447,479–529`.

**Reproduction and impact.** Mount a `QMainWindow` with an authored panel contributing a `QStatusBar` and a caller label routed to the panel’s native-local `local` key. A separate ordinary component emits the central `QLabel` and owns state that controls its tooltip and a sibling effect. The app owns a setter that would add a second panel root, making the native-local key unavailable to the caller. Queue that setter and the central label’s state update together.

In both queue orders, Transactional correctly rejects the authored route and retains the window. After another flush, the tooltip is still `0` and the effect log still `[0]`. Direct reaches tooltip `1` and effect log `[0, 1]` with the same rejected panel. Giving the panel change its own separately queued setter also lets Transactional apply the independent sibling update.

**Invariant and correction.** **Candidate membership** keeps independent staged work eligible after rejection. Transactional consumes the descendant queue entry into `covered`. The single-boundary path holds its input for rendering, but the `AuthoredMountError` recovery path only receives participants in a separately collected group. The remaining host-based requeue does not restore this same-host, unchanged-attachment update. Use the retained membership to make independently admissible covered work eligible against the accepted graph. Test both orders and assert one effect delivery, the changed tooltip on the same native widget, and retention of the panel’s old route.

**Classification.** Continuation of round-four Code P2-2, rejection isolation. The current correction reaches separately scheduled sibling attempts. The covered sibling is dropped before it can enter that recovery path.

### [P2-3] Both runtimes discard a valid attachment in a disjoint native role

**Location.** `pyrolyze/src/pyrolyze/runtime/direct.py:2140–2195` and `pyrolyze/src/pyrolyze/runtime/authored_mounts.py:259–297`, as enforced by `pyrolyze/src/pyrolyze/runtime/context_state_lcm/render_completion.py:1179–1187`.

**Reproduction and impact.** Start with a Qt `QMainWindow` whose authored panel contributes a `QStatusBar` with a native-local `local` destination, already used by a caller label. A separately scheduled panel update adds a central `QLabel`, making the private route inaccessible in the proposed multi-root panel. The independent ordinary sibling’s setter adds a `QMenuBar` at `menu_bar` and queues an effect. The panel uses `status_bar` and its attempted addition uses `central_widget`. Neither uses `menu_bar`.

In both modes and queue orders, the panel is rejected, the old status bar is retained, and the menu and effect are absent after an extra flush. The same menu update by itself succeeds on the same host, produces the effect, and leaves the status bar and central role intact. An explicit later sibling revision recovers. The original admitted menu revision disappears.

**Invariant and correction.** Runtime recovery must preserve work outside the failed lookup or attachment. Native parent identity justifies discovering possible contributors, and separate Qt mount roles establish why these two contributions can be validated independently. Direct’s `_keeps_attachments` and Transactional’s `same_attachment_tree` reject any recovered participant that changes attachment shape. Recovery needs to admit changes provably independent of the failed scopes or attachments, then validate them against the accepted contributions with the existing engine facts. Add this paired disjoint-role regression alongside the competing-attachment control, which must still reject jointly.

**Classification.** New architectural root cause in the round-five recovery policy. Both separately queued boundaries are admitted to group preparation. The new unchanged-tree rule excludes the valid menu during recovery.

## 2. Invariant analysis

- **Startup and ordinary failures.** The wrapped invalid startup reached the authored route diagnostic before native creation and lifecycle delivery. The valid startup fixture verified reuse of staged bodies. A throwing ordinary Qt menu retained its existing menu and reported its body error while a pending central label advanced to `after`, in both modes and queue orders, with planning enabled and suppressed.
- **Matched native host and grouped application.** The first-use app-owned central/status exchange in `test_authored_container_native_boundaries.py:99–197` passed in both modes and setter orders, including the later-store variation and valid reversal. The separately scheduled application-root exchange passed across both flag settings. P1-1 reaches the app-owned application-root path.
- **Ownership and selector priority.** The focused fixtures passed private nested keys, forwarding from a particular invocation, declared-forward precedence when its terminal target disappears, ordered fallback, shared anchor order, and retention of logical caller state across host changes. The public Qt walkthrough also routed the named action to the nested header and the unqualified label to the exposed body.
- **Lifecycle and compatibility.** The native window suites passed initial admission and opted-in 1 → 0 → 1 lifecycle checks. The legacy documented Qt `ComponentRef` and native-local paths passed with planning registration suppressed. Tk’s native tests passed the geometry-conflict rejection and subsequent valid update. The Grip test passed the shared theme flow in both toolkits and modes, including retained counter state and the unthemed peer.

## Surface

The layout guide provides enough information to author a container with a default and a named forward. In its Qt walkthrough, `header()` advertises `actions` with `expose=True`. `workspace()` forwards it inside `with header():` under `header_actions`, and advertises `body` with `default=True, expose=True`. A plain child in `with workspace():` uses `body`, and `with mount(mount_key("header_actions")):` reaches the chosen header. I ran this example and the older `ComponentRef` example in both modes and verified their native placements. The composition and lifecycle guides show the pairing of `mount_root` with `root.close()`.

The backend guide gives `allow_empty_root=True` under the root lifecycle, states its `False` default and one-root startup policy, and shows the application’s role in keeping Qt alive. It explains Tk’s withdrawal behavior and the teardown path. The Grip guide gives `python -m examples.themed_panel qt` and `python -m examples.themed_panel tk`, identifies `--check` as the exercise-and-exit path, and describes the shared values and supported toolkit mappings. The demo closes the root and then the Grip model. The walkthrough required no additional public API, and I found no separate Surface blocker.

## 3. Risks and next action

Keep this exact tuple unaccepted. Record the three continued boundary failures and the newly confirmed recovery-policy root before applying the review-loop disposition. The passing regressions establish the original corrections for their tested entry points. They leave open the enclosing and disjoint-attachment cases documented above.
