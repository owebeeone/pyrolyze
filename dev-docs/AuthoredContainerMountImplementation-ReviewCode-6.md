# Authored container mount implementation — CODE-AXIS REVIEW

**Review object:** Round 6 of the authored container mount implementation. The controlling `pyrolyze/dev-docs/AuthoredContainerMountDesign.md` at `85308f4ea439f5a5c50af17d49e7564e983e8518` retains its draft status and incorporates the operator’s notification clarification. The ownership checkpoint accepted the earlier design alone on 11 December 2026.  
**Baseline:** I inspected the following pinned worktrees using `git diff`, `git log`, and line-numbered source files.  
**Date:** 12 December 2026, Australia/Sydney  
**Axis:** Code and Surface, covering runtime call paths, placement ownership, compatibility, recovery and author-facing behavior. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

| Repository | Round 5 baseline | Reviewed HEAD |
| --- | --- | --- |
| `pyrolyze` | `df8cf97baf04b3d222e8734d3a7240d798658aef` | `85308f4ea439f5a5c50af17d49e7564e983e8518` |
| `pyrolyze-qt6` | `ab1a870327d6d11b474c54d5529a31ac83210598` | `ab1a870327d6d11b474c54d5529a31ac83210598` |
| `pyrolyze-tk` | `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` | `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` |
| `grip-pyrolyze` | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` |

**Verdict: NO-GO** — three P2 findings block acceptance. Direct loses a valid notification delivered to the rendering boundary during a rejected update. Its covered-child recovery can also apply an attachment competing with the rejected proposal. Both modes discard a disjoint menu revision when the authored proposal fails final host capacity validation.

---

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Round 5 Code P1-1 | Defer application-root synchronization throughout the enclosing Direct apply. | Replayed the single setter exchanging the outgoing wrapper and incoming authored root. Both modes passed both source orders and empty-root policy settings with the setter on the app and on a retained ordinary window component. Repeated forward, reverse and forward exchanges produced `new`, `old`, `new`, the routed label and zero empty callbacks. The separate-setter regression also passed. | Closed. |
| Round 5 Code P2-1 | Evaluate late input against the clarified notification contract. | Replayed the retained window with a queued `False` store revision and a synchronous `True` publication during panel preparation. Direct retained `old` and diagnosed the conflict. Transactional retained `panel` after diagnosing the later conflict. Both accepted a valid reversal. Substituting a valid latest status-bar revision converged to `panel` and `latest` in both modes and queue orders. | Original differing intermediate results are permitted. A distinct lost refresh remains in P2-1 below. |
| Round 5 Code P2-2 | Preserve eligible covered child work after an enclosing rejection. | Replayed the app-owned invalidation of the status panel’s private route with a central label whose independent state changed its tooltip and effect. Both modes, in both setter orders, retained the status bar and routed caller, changed the tooltip to `1`, and delivered `[0, 1]`. The strict application-root effect regression passed. | Original replay passes. The competing covered-child case remains in P2-2 below. |
| Round 5 Code P2-3 | Recover a disjoint native attachment using the host’s resolved placement facts. | Replayed the original status panel’s missing private route and a separately queued menu addition. Both modes and setter orders retained the old status and routed label, installed the menu and delivered `[0, 1]`. The competing-role and competing-menu controls in the new suite passed. | Original replay passes. Failure at final capacity validation still loses the independent menu in P2-3 below. |

## Changed-range analysis

The core range `df8cf97baf04b3d222e8734d3a7240d798658aef..85308f4ea439f5a5c50af17d49e7564e983e8518` adds the round-five records and revised candidate-membership contract, covered-boundary recovery in Transactional Mode, departing-host validation, Direct synchronization through the application host, and shared role-based recovery helpers. It adds and extends the corresponding native regressions. The three reference repositories remain unchanged.

The role helpers resolve actual mount points through the engine and conservatively exclude engines with cross-role validation. Recovery groups changes by overlapping role names and validates each admitted group against accepted placements. That machinery works for the tested missing-route case. Its availability depends on where the error was constructed. Final host validation can still fail without supplying any rejected role information.

P2-1 is a distinct **localized scheduler defect** in Direct’s existing rejection cleanup. The failed-revision suppression removes a newer notification for the same fiber. P2-2 continues the enclosing-boundary membership problem, and P2-3 continues the rejection-recovery architecture identified in round five. I found no additional architectural root cause requiring a new design beyond those existing boundaries. The distinction matters because the original examples now pass while the recovery invariant still varies by entry path and failure stage.

## 0. Evidence base

- Verified all four exact HEADs and empty `git status --porcelain` output at the beginning and end of review. Read the workspace and member instructions and the review-loop process.
- Read the public guides before the implementation and design, including `docs/guide/layout-and-mount-points.md:578–712`, `components.md:332–374`, the native lifecycle and backend guides, `docs/user/Mount_And_Mount_Points.md:135–223`, the backend READMEs, and Grip’s `docs/UserGuide.md:339–365` and `examples/themed_panel/{__main__,panel,qt,tk}.py`.
- Read the requirements’ author-visible behavior, compatibility and state, theming and acceptance scenarios, the design’s route resolution, candidate membership, validation and runtime application sections, the ownership checkpoint, and the round-five Code report, remediation plan and checkpoint.
- Inspected the core implementation diff and traced `src/pyrolyze/runtime/direct.py:159–179,935–959,1782–1797,1892–2022,2087–2220,2807–2954,2994–3238,3361–3419`, `runtime/authored_mounts.py:275–491`, `runtime/context_state_lcm/container_slot_context.py:120–176`, `render_context.py:312–565`, `render_completion.py:1169–1230,1726–1766` and `backends/mountable_engine.py:1428–1440`.
- Checked the real host registration and empty-root lifecycle in Qt’s `native_host.py:313–385` and Tk’s `native_host.py:368–435`, and Tk’s geometry constraint in `engine.py:49–80`.
- Ran the authorized focused suites with the four pinned source directories, Qt offscreen, bytecode disabled and pytest’s cache provider disabled. The five core files passed **209 tests**, Qt authored-container and declarative-window suites passed **14**, Tk authored-container and window suites passed **10**, and Grip’s themed-panel suite passed **4**. All 237 focused tests passed.
- Ran isolated inline `python -B` probes using `load_transformed_namespace`, the ordinary Qt `mount_root` entry point, posted Qt events and explicit follow-up flushes. The probes exercised the original status-bar and menu examples, app-owned and retained-owner exchanges, both setter orders, late store publications and state setters, conflicting roles and final capacity failures. I also ran both public Qt layout examples directly from their documented source in both modes.

## Problem, requirement provenance, and scope

The operator requested ordered sibling roots for authored `with` invocations, explicit visibility of named and default destinations, forwarding to a particular invocation, caller-state continuity, compatibility with existing containers and parity in both runtimes. The operator authorized the empty-root opt-in and application exit policy, one optional Grip theme schema for Qt and Tk, and this continuation’s corrections and independent review.

The observed problems were premature root synchronization, missing validation when an authored placement departs, and loss of eligible work after grouped rejection. The operator’s revised notification requirement allows newer input to supersede a pending layout. It requires the necessary refresh and application of a valid current proposal. The design’s **Candidate membership** section also requires independent work to remain eligible and participants in the same proposed attachment to be considered together. The requirements’ **Ambiguity and errors** and **Compatibility and State** sections require rejection to preserve affected placement and state with matching behavior in both modes.

The editable boundary for this continuation is Pyrolyze core, core tests and its design and review records. Qt, Tk and Grip are pinned verification hosts. The compiler, dependencies, other backends and release infrastructure are reference-only. The changed implementation stays within that boundary. No dependency or infrastructure change is necessary for the findings. The ordinary Qt mount and posted event paths and the current engine’s placement metadata provide sufficient reproduction and verification facilities.

The operator deferred the equivalent native-local advertisement recreation case recorded as round-five State P2-12. None of the findings below depends on an independently updated sibling recreating an equivalent advertisement. Performance tuning and release packaging remain outside this verdict.

## 1. Findings

### [P2-1] Direct rejection removes a newer notification for the same rendering fiber

**Location.** `pyrolyze/src/pyrolyze/runtime/direct.py:943–955,1782–1794,1899–1908,3012–3017,3195–3218`.

**Invariant and owner.** Direct’s scheduler owns delivery of a fresh notification received during preparation. Under the revised **Candidate membership** contract, Pyrolyze must account for the notification and apply the latest valid proposal. The existing retry rule can suppress another attempt at an unchanged failed revision.

**Reproduction.** Mount a Qt component that reads an `ExternalStoreRef` using `use_grip`. It renders a `QMainWindow` whose title is the read value. Inside the window, `with panel(value):` routes a label through `mount_key("local")` on a status bar. The panel emits a second root only for `"bad"`, making that private destination unavailable.

1. Start from a valid one-root panel and publish `"bad"`.
2. During the window component’s render, after reading `"bad"` and before emitting the panel, synchronously publish `"latest"` once through the same subscribed store.
3. The current `"bad"` proposal fails with `no exposed mount matched`. The `"latest"` proposal would restore the valid one-root panel and update the title and routed label.
4. Pump the posted Qt events twelve times, then run an explicit pending-invalidations flush and reconcile.

Direct read only the initial value and `"bad"`. The window and label retained their initial values even after the extra flush. Transactional read the initial value, `"bad"` and `"latest"`, then applied `"latest"` to both. A further external publication made Direct recover. The same result occurred with the subscriber as the root component and as a retained ordinary component, and with a local `use_state` setter in place of the store publication.

The change callback schedules the fiber while its body runs. The render failure merges dirty slots back into the fiber and unconditionally discards the fiber from `_dirty_fibers`. `_finish_operation()` consequently has no pending fiber to repost. This is a new notification on the very boundary requiring refresh. The scenario needs neither a retry of an unrelated rejected ancestor nor publication of the superseded `"bad"` layout.

**Impact.** A valid current UI can stay stale indefinitely until another event invalidates the component.

**Required correction and closure test.** Preserve or requeue a genuinely newer invalidation delivered while the failing attempt was in progress. Continue suppressing automatic retries at the same failed revision. Add the posted store and setter cases above, with both ownership arrangements. Assert the failed route never applies, the latest valid title and label appear without another user event, and a perpetually invalid proposal with no new notification does not loop.

**Classification.** Localized scheduler cleanup defect. The original round-five mixed-read scenario is permitted under the clarified contract.

### [P2-2] Direct applies a covered competing attachment after rejecting its enclosing proposal

**Location.** `pyrolyze/src/pyrolyze/runtime/direct.py:1967–2022,2087–2167,2174–2200`. The contrasting Transactional recovery path is `runtime/context_state_lcm/render_context.py:409–430,494–545`.

**Invariant and owner.** Direct’s dirty-fiber scheduler owns membership of the proposed attachment group. The design requires pending contributions to the same final attachment to be decided together. Rejection must preserve the affected placement and caller state. The operator authorized keeping independent queued descendants eligible.

**Reproduction.** Use a `QMainWindow` containing an authored status panel with a native-local `local` route and an ordinary sibling. The app owns the setter that adds a second panel root, a `QLabel` requesting `central_widget`. That makes the panel’s private route unavailable. The sibling owns a separate setter and an effect initially recording `0`. When set to `1`, the sibling also adds a `QLabel` requesting `central_widget`. Initially there is no central widget.

Queue the app’s invalidation and the sibling’s setter before processing events. Repeat in reverse order. Both proposed labels compete for the same single-capacity central role.

In both orders, Direct reported the panel route error but installed the sibling’s central label and delivered `[0, 1]`. Transactional retained an empty central slot and `[0]`. Moving the panel invalidation into a separately scheduled owner made both modes retain the empty central slot and `[0]`. With a disjoint menu addition instead, both modes correctly installed the menu and delivered `[0, 1]`.

The app-owned Direct attempt fails before the descendant’s later batch entry runs. That descendant can subsequently render against the accepted host without the rejected proposal’s role information. The same-role filtering in `_recover_disjoint_roles()` is reached by a shared-host group, while the enclosing app and the covered child enter through different scheduler paths.

**Impact.** Identical proposed placements produce different native content and effect delivery depending on which component owns the first setter. The sibling competing for the rejected role can commit in Direct despite its membership in the failed attachment group.

**Required correction and closure test.** Carry the failed attachment membership through the enclosing attempt’s covered descendants. Keep dependent contributions with the rejected group and continue allowing independently validated work. Extend the app-owned rejection regression with a same-role addition that would fit by itself against the accepted host. Assert no central widget and no sibling effect in either mode or setter order. Retain the disjoint-menu and tooltip controls.

**Classification.** Continuation of the enclosing-boundary membership and rejection-isolation problem.

### [P2-3] Final host capacity errors discard independently valid native roles in both runtimes

**Location.** `pyrolyze/src/pyrolyze/runtime/direct.py:2128–2155,2174–2183`, `runtime/context_state_lcm/render_completion.py:1210–1228,1742–1756`, `runtime/context_state_lcm/container_slot_context.py:156–176`, and `runtime/authored_mounts.py:321–386,463–488`.

**Invariant and owner.** The runtime’s preparation and recovery paths must keep independent pending work eligible after rejection. The existing mount engine owns resolution and validation of native attachments. The design’s **Candidate membership** and **Route and attachment checks** sections require these decisions to use the full proposed attachment set and preserve independently valid groups.

**Reproduction.** Start with a `QMainWindow` containing an authored status panel and a retained ordinary central label named `existing`. The panel exposes `local` on its status bar, and the caller routes a label to it. A separately scheduled panel-owner setter adds a central label to that panel. Because `local` is exposed, its route still resolves, and preparation proceeds to the final host capacity check. A separately scheduled sibling setter adds a `QMenuBar` named `added` and changes an effect from `0` to `1`.

Queue both setters in either order and process the posted Qt events, followed by another explicit flush and reconcile. Both modes correctly report `central_widget` exceeding `max_children=1` and retain the original central widget, status bar and routed label. Both drop the menu addition and retain the effect log `[0]`. Running the menu setter without the conflicting panel change on the same initial layout installs `added` and delivers `[0, 1]`.

The only competing placements are for `central_widget`. The menu uses `menu_bar`. The same engine can resolve and validate these roles independently. The new role information is attached to errors raised during authored child routing. Direct’s final enclosing-host validation creates an error without it. Transactional’s `_validate_authored_mount_plan()` does the same. Both recovery paths then reject the menu’s attachment change before validating its independence.

**Impact.** A valid independent menu revision and its effect disappear solely because another proposal failed later in preparation. The repaired missing-route example and this capacity example give different recovery behavior for the same independent native role.

**Required correction and closure test.** Preserve sufficient placement provenance for final host validation failures to identify the affected roles and validate genuinely disjoint recovery groups against accepted output. Keep overlapping capacity changes grouped, and retain the conservative treatment of backend-wide constraints. Add the existing-central-widget and exposed-status-route case above in both modes and queue orders. Require retention of the original placements, one diagnostic for the failed capacity proposal, one menu installation and exactly one new sibling effect. Retain the competing-menu and Tk geometry controls.

**Classification.** Continuation of round-five Code P2-3’s recovery-policy restriction. The new role-based mechanism does not reach final host capacity failures.

## 2. Invariant analysis

- **Complete application-root apply.** The app-owned and retained-owner exchanges remained open through repeated changes in both modes, both source orders and both empty-root policies. No temporary empty callback occurred. The separate setter combinations also passed.
- **Departing authored placement.** The native-boundary regression rejected the lone reversal that would duplicate the status bar, preserved the panel lifetime and window, and accepted the later paired reversal. The Direct affected-host tracking and Transactional departing-host check now cover that ordinary entry path.
- **Notification semantics.** The original late, conflicting store publication reached a diagnostic in both modes, and the valid latest publication converged automatically in both. The Grip notification test also passed. P2-1 separately demonstrates the loss of a distinct valid revision when the notified boundary itself rejects.
- **Role-based recovery.** The original private-route failure retained the panel and recovered a disjoint menu. Continued property and independent effect work succeeded. The new separately scheduled conflicting-menu control rejected both menus and retained an independent action. The app-owned same-role and final capacity variants exposed the remaining gaps.
- **Native fact provenance.** Role comparison uses engine-built natural inputs, advertisement routing and flattened native attachments. Tk’s `_validate_planned_host()` checks the `pack` and `grid` combination. The engine’s cross-role predicate excludes that override from disjoint-role recovery, and the Tk geometry rejection and valid follow-up tests passed.
- **Startup and ownership.** The focused startup tests verified that valid wrapped bodies ran once and invalid wrapped routes produced no native writes or lifecycle delivery. The paired mount tests passed exposure, nested forwards, invocation isolation, ordered anchors, legacy native-local behavior and state continuity through host moves.

## Surface

The author-facing route is discoverable through the component and layout guides. The existing `advertise_mount` helper defaults to native-local visibility. `expose=True` publishes a destination, `default=True` makes an exposed destination receive ordinary caller children, and `mount(mount_key(...))` selects a named destination. The layout example places a forward inside the selected nested `with header():` invocation. I ran the published example in both modes and observed `Workspace`, `Refresh` in the header and `Main content` in the body. The older `ComponentRef` grid example placed `Navigation` and `Main content` in the documented cells in both modes.

The native backend guide explains the normal `mount_root` and `root.close()` pair, `allow_empty_root=False`, the initial one-root requirement, Qt’s application-owned quit policy and Tk’s withdrawn interval. The backend suites exercised opted-in empty updates and reopening. The Grip guide gives the Qt and Tk demo invocations, optional `--check`, runtime choice, supported appearance fields and unthemed behavior. The demo closes the root and Grip model, and its four native checks passed.

I found no separate Surface blocker. The remaining findings concern runtime behavior behind that public interface.

## 3. Risks and next action

Keep this tuple unaccepted. Record the three counterexamples and their classifications in the merged verdict before deciding the next authorized remediation step. The focused gates establish the named original corrections, while the new probes show that scheduler rejection and placement recovery still depend on who owns the update and where validation fails. The operator’s equivalent-advertisement deferral remains separate.
