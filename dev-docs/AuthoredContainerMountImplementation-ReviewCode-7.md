# Authored container mount implementation — CODE-AXIS REVIEW

**Review object:** Round 7 of the authored container mount implementation. The controlling `pyrolyze/dev-docs/AuthoredContainerMountDesign.md` at `27681d68b482717246de157cf329bd4ed6ff170f` retains its draft status and the operator’s notification clarification. The ownership checkpoint records the earlier design acceptance of 11 December 2026.  
**Baseline:** I inspected the following pinned worktrees using `git diff`, `git log` and line-numbered source files.  
**Date:** 12 December 2026, Australia/Sydney  
**Axis:** Code and Surface, covering runtime call paths, placement ownership, compatibility, recovery and author-facing behavior. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

| Repository | Round 6 baseline | Reviewed HEAD |
| --- | --- | --- |
| `pyrolyze` | `85308f4ea439f5a5c50af17d49e7564e983e8518` | `27681d68b482717246de157cf329bd4ed6ff170f` |
| `pyrolyze-qt6` | `ab1a870327d6d11b474c54d5529a31ac83210598` | `ab1a870327d6d11b474c54d5529a31ac83210598` |
| `pyrolyze-tk` | `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` | `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` |
| `grip-pyrolyze` | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` |

**Verdict: NO-GO** — three P2 findings block acceptance. The three original round-six counterexamples pass. A valid follow-up can still lose a covered child revision in Transactional Mode. Rejection recovery also gives incorrect results when a panel is first introduced or when capacity fails inside an authored root.

---

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| Round 6 Code P2-1 | Preserve a newer invalidation delivered to the failing Direct owner and suppress unchanged failed revisions. | Replayed the original `ExternalStoreRef` and local setter cases with the component as the root and as a retained window. Both modes read the initial value, `"bad"` and `"latest"`, reported one route error, and displayed `"latest"` in the title and routed label without another event. An extra flush did no work. The real Grip, permanent-invalid and capacity variants in `test_authored_container_native_boundaries.py` also passed. | Closed. |
| Round 6 Code P2-2 | Preserve the failed host’s competing roles throughout the enclosing Direct batch. | Replayed the app-owned status panel adding an invalid central label alongside an ordinary sibling also requesting central placement. Both modes and both setter orders retained the empty central role and effect `[0]`. Replacing the competing label with a menu installed the menu and delivered `[0, 1]`. The corresponding status-role, tooltip and follow-up controls passed. | Original replay passes. The first-introduction case remains in P2-2 below. |
| Round 6 Code P2-3 | Retain conflicting role information through final host capacity validation. | Replayed the exposed status panel adding a duplicate central label beside `existing` while an ordinary sibling added a menu. Both modes and setter orders retained the original placements, installed the menu and delivered `[0, 1]`. The status, overlapping-menu and advertisement-free variants passed. | Original replay passes. The nested capacity failure remains in P2-3 below. |
| Earlier late-input clarification | Account for fresh input and apply a valid current proposal. Intermediate publication may be superseded. | Replayed the retained-owner store exchange. The conflicting late value produced Direct’s retained `old` and Transactional’s retained `panel` with their respective diagnostics. Both recovered on valid reversal. With a valid late status value, both reached `panel` and `latest` in both queue orders. | Permitted intermediate behavior. The original lost-notification defect is closed. |

## Changed-range analysis

The range `85308f4ea439f5a5c50af17d49e7564e983e8518..27681d68b482717246de157cf329bd4ed6ff170f` contains the round-six review records and one implementation commit. Direct adds a per-fiber scheduling revision, carries rejection information through the remaining entries of the current dirty batch and records accepted native elements while projecting candidate hosts. A shared `NativeCapacityError` records conflicting roles at a host. Direct and Transactional bind that information to an accepted host before recovery. The tests extend owner refresh, role competition and capacity coverage.

No public API, compiler, backend, Grip, dependency or release configuration changed. The runtime changes match the authorized dispositions.

P2-1 below is a continuation of covered-boundary membership and consumption. The rejection branch now recovers eligible work, but a subsequent successful ancestor can still consume an unhandled descendant’s queue entry. P2-2 and P2-3 are continuations of the established placement-recovery architecture. They identify two different ways in which information needed by the new recovery code is unavailable at its decision point. I found no additional architectural root cause beyond the previously identified scheduler membership and placement-recovery boundaries.

## 0. Evidence base

- Verified the four HEADs and empty `git status --porcelain` output at entry and exit. `git diff --check 85308f4..HEAD -- src tests` passed. The incremental public documentation and member instruction diff was empty.
- Re-read the public surface before the implementation diff, including `docs/guide/layout-and-mount-points.md:631–712`, `components.md:352–374`, `lifecycle-and-native-widgets.md:103–119`, `backends.md:273–353`, `docs/user/Mount_And_Mount_Points.md:135–154` and Grip’s `docs/UserGuide.md:339–365`. I retained the original cold walkthrough from the preceding review and reran the two Qt guide examples.
- Read the round-six Code report, remediation plan and checkpoint. Rechecked the requirements’ ambiguity, compatibility and state provisions, the design’s **Candidate membership** and **Route and attachment checks** sections, and the ownership review checkpoint.
- Traced `src/pyrolyze/runtime/direct.py:1782–1797,1970–2044,2103–2219,2262–2274,2410–2471,2730–2876,3043–3051,3125–3168,3218–3251`, `runtime/authored_mounts.py:50–105,339–404,407–490,493–522,613–617`, and `runtime/context_state_lcm/container_slot_context.py:148–176`.
- Traced Transactional scheduling and publication in `runtime/context_state_lcm/_support.py:733–841`, `_base.py:81–113`, `render_context.py:225–259,312–485,494–545,695–733`, `context_base.py:186–218,395–421` and `render_completion.py:1124–1166,1211–1228,1743–1766`. Checked state delivery in `src/pyrolyze/hooks.py:40–72` and `runtime/render_state.py`.
- Rechecked cross-role detection in `src/pyrolyze/backends/mountable_engine.py:1422–1440` against Tk’s `src/pyrolyze_tk/engine.py:49–62`.
- Ran the six authorized core files with the pinned sources, Qt offscreen, bytecode disabled and pytest’s cache provider disabled. **261 core tests passed.** Qt’s authored-container and declarative-window suites passed **14**, Tk’s authored-container and window suites passed **10**, and Grip’s themed-panel suite passed **4**. All 289 focused tests passed.
- Ran additional isolated `python -B` probes through `load_transformed_namespace`, real Qt `mount_root`, posted Qt events, explicit follow-up flushes and reconciliation. The probes covered all three original Code counterexamples, both setter orders, ownership variants, application-root exchanges, failed first introduction, nested layout overflow, three simultaneous role conflicts and successful follow-up updates. A read-only Python execution trace recorded the pending and handled Transactional revisions in P2-1.

## Problem, requirement provenance, and scope

The operator requested ordered multi-root authored `with` invocations, explicit named and default visibility, invocation-specific forwarding, caller-state continuity and parity between the two runtimes. The operator authorized opt-in empty roots with application-owned exit policy and an optional shared Grip theme schema for Qt and Tk. After round six the operator explicitly requested correction of its three remaining issues and another review cycle.

The concrete problems were loss of a newer notification during Direct rejection, application of a covered competing attachment, and loss of an independent native attachment after a capacity error. The operator’s notification clarification permits coalescing. It still requires delivery of the necessary refresh and application of a valid current proposal. The design’s **Candidate membership** section keeps independent work eligible and requires contributions to the same final attachment to be decided together. The requirements’ **Ambiguity and errors** and **Compatibility and State** provisions require recovery to preserve placement and caller state consistently.

This continuation authorizes core runtime changes, core tests and design or review records. Qt, Tk and Grip are verification hosts. Compiler, backend implementation, dependencies, workspace configuration and release infrastructure are outside the editable boundary. The inspected range respects that boundary. No dependency change or independent verification by a second component is required. The ordinary native entry points and the engine’s existing placement facts suffice to reproduce and distinguish all three findings.

The operator’s deferral of round-five State P2-12 remains in force. None of the findings relies on a property-only sibling recreating an equivalent native-local advertisement. Broader backend admission, performance and release work remain separate.

## 1. Findings

### [P2-1] Transactional drops a valid covered child revision when the rejected parent returns to its accepted input

**Location.** `pyrolyze/src/pyrolyze/runtime/context_state_lcm/render_context.py:337–341,393–431,458–467`, with queue ownership in `_support.py:733–767` and revision tracking in `_base.py:81–113`.

**Invariant and owner.** The Transactional scheduler owns delivery of queued descendant revisions absorbed by an ancestor. The design’s **Candidate membership** section requires independently eligible work to complete. The operator requires application of a valid current layout.

**Reproduction.** Use the app-owned capacity case with a `QMainWindow`, an existing central label, a panel exposing `local` on its status bar and a caller label routed to that destination. The app’s `invalid` setter adds a duplicate central label to the panel. An ordinary sibling owns state `n`, emits a menu when `n` is nonzero and logs `n` through an effect.

1. Start with `invalid=False`, `n=0`.
2. Queue `invalid=True` and `n=1`. Both modes reject the duplicate central widget, retain the existing central and status placements, install the independent menu and deliver `[0, 1]`.
3. Queue **both** `invalid=False` and `n=0` before the next flush. The new layout is valid and should remove the menu.
4. Pump posted Qt events, explicitly flush pending invalidations and reconcile.

Direct removes the menu and delivers `[0, 1, 0]`. Transactional leaves the menu installed and its effect history at `[0, 1]`. Both setter orders reproduce this. The same failure occurs after the original private-route rejection and with an unchanged central label whose tooltip should return from `"1"` to `"0"`.

The Transactional execution trace at `render_context.py:341,393,465` showed the covered child still dirty with requested revision `3`, handled revision `2` and an empty scheduler queue. The ancestor completed successfully without consuming the child’s revision. The successful branch has no equivalent of the rejection branch’s covered-work recovery. Running the parent reset and the child reset in separate flushes succeeds. A control where the original panel update was valid also succeeds with both setters together.

**Impact.** A fresh, valid user action can leave the native menu or tooltip stale indefinitely after otherwise successful recovery. No additional diagnostic reports the lost update.

**Required correction and closure test.** At successful completion of a covering attempt, account for each still-installed covered boundary whose admitted revision was not handled. Preserve the existing grouping and failed-revision rules when rescheduling unconsumed work. Add both-order regressions for the grouped reset after successful menu recovery and after tooltip recovery. Require removal or restoration, delivery of `[0, 1, 0]`, no additional error and no duplicate delivery on an extra flush.

**Classification.** Continuation of covered-boundary membership and consumption. The new capacity recovery makes this valid follow-up reachable immediately after the original round-six scenario.

### [P2-2] Rejecting a newly introduced authored invocation loses its proposed enclosing roles

**Location.** `pyrolyze/src/pyrolyze/runtime/authored_mounts.py:339–375`, `runtime/direct.py:2006–2023,2197–2202,2432–2453,3146–3163`, `runtime/context_state_lcm/container_slot_context.py:166–176` and `render_completion.py:1211–1220`.

**Invariant and owner.** The runtime must collect pending contributors to the same proposed attachment even if the relevant route or contributor was absent in the accepted layout. The design’s **Candidate membership** section explicitly covers newly revealed contributors. Competing placements remain in the failed group, while disjoint placements remain eligible.

**Reproduction.** Mount a `QMainWindow` with a constant action, an ordinary owner and an ordinary sibling. The owner initially emits nothing. Its proposed update introduces `with panel(True):` for the first time. The panel emits a status bar advertising native-local `local` and a central label. Its caller requests `mount_key("local")`, which is unavailable on this multi-root proposal. The sibling’s queued state update emits either a competing central label or an independent menu and records an effect changing from `0` to `1`.

Run with the introduction setter owned by the app and then by the ordinary owner. Reverse the setter order in each configuration. All cases diagnose `no exposed mount matched`.

| Ownership and sibling proposal | Direct | Transactional |
| --- | --- | --- |
| App owns introduction, sibling requests central placement | Installs competing central label, effect `[0, 1]` | Retains empty central role, effect `[0]` |
| Separate owner introduces panel, sibling requests central placement | Retains empty central role, effect `[0]` | Retains empty central role, effect `[0]` |
| App owns introduction, sibling requests menu | Installs menu, effect `[0, 1]` | Drops menu, effect `[0]` |
| Separate owner introduces panel, sibling requests menu | Drops menu, effect `[0]` | Drops menu, effect `[0]` |

An extra flush makes no correction. Resetting both inputs and then requesting the sibling alone succeeds in every control.

`rejected_native_roles()` returns `None` when there is no accepted contribution. Its replacement algorithm otherwise discovers the placement by finding accepted roots in the host’s children. A first introduction has no such roots. Direct’s inherited-error filtering ignores an error without role information, allowing the covered competing child to render independently in the app-owned case. Grouped recovery in either runtime refuses the menu’s attachment change without that information.

**Impact.** A valid independent action can disappear, or a competing placement can commit, depending on setter ownership and runtime. The panel’s initial absence changes the result even though its proposed native roles are determinable on the retained Qt host.

**Required correction and closure test.** Preserve the proposed contribution’s native host, effective selectors and role information for a new invocation during preparation, including when there is no previous placement to replace. Apply the same failed-role decision to covered and separately queued work. Add the four combinations above in both runtimes and setter orders. Require one route diagnostic, no competing central label or effect, one independent menu and effect, and normal operation after a later valid reset. Preserve the existing conservative treatment of backend-wide constraints.

**Classification.** Continuation of the existing placement-provenance and covered-competitor problem. The corrected retained-invocation path still relies on an accepted contribution being present.

### [P2-3] Direct loses an independent menu when capacity fails inside an authored root

**Location.** `pyrolyze/src/pyrolyze/runtime/direct.py:2193–2202,2781–2796,3140–3168,3232–3235` and `runtime/authored_mounts.py:59–72,100–104,493–522`. The corresponding Transactional path is `runtime/authored_mounts.py:613–617` and `runtime/context_state_lcm/container_slot_context.py:156–176`.

**Invariant and owner.** Direct’s preparation and recovery path owns the decision about independent placements after an authored rejection. The design’s **Candidate membership** and **Route and attachment checks** sections require validation at affected hosts and continued eligibility of independent work.

**Reproduction.** Place a retained authored panel and an ordinary sibling under a `QMainWindow`. The panel emits a central `QGroupBox` and a `QStatusBar`. The group box exposes `local` with `target=default`. Its caller contributes a `QVBoxLayout` through that key. The panel owner’s setter adds a `QHBoxLayout` directly inside the group box, giving the group box two layouts. The independently queued sibling adds a `QMenuBar` to the enclosing window and logs its effect.

Both modes correctly diagnose `panel [mount_key('local')]: mount point 'layout' exceeds max_children=1` and retain the original routed vertical layout. With the invalidation owned by the ordinary panel owner, Direct drops the menu and leaves the sibling effect at `[0]` in both setter orders. Transactional installs the menu and delivers `[0, 1]`. Moving the invalidation to the app lets Direct install the independent menu too. Explicitly resetting the proposal and later requesting the menu succeeds on the original window.

Direct’s `_preflight_authored_roots()` validates the projected group box before the enclosing host check. The capacity error originates after the `try` that derives the failed contribution’s enclosing roles. The general error wrapper consequently lacks the enclosing window information needed by `_recover_disjoint_roles()`. Transactional validates the projected root inside `place_authored_children()` and can derive the rejected panel’s enclosing roles in its error handler.

**Impact.** An independent menu update disappears solely because the panel’s invalid capacity is detected one native level deeper. The observed result differs between runtimes and between two supported ownership arrangements.

**Required correction and closure test.** Preserve the failed contribution’s relationship to the enclosing retained host when Direct preflight rejects a nested native root. Reuse the engine’s resolved outer placement facts to decide which sibling changes are independent and validate them against accepted output. Add the group-box layout overflow with both owner arrangements and queue orders. Require the original layout, exactly one error, one installed menu, one sibling effect and successful subsequent removal and re-addition. Keep overlapping-role and backend-wide conflict controls.

**Classification.** Continuation of the final-validation recovery problem. The new capacity error carries the immediate failing host, while recovery at the enclosing owner still lacks the relevant placement information.

## 2. Invariant analysis

- **Fresh notification after rejection.** The original same-owner store and setter probes reached `"latest"` without further input in both ownership arrangements and modes. The regression suite’s real Grip tap also reached its current value. A later unchanged invalid proposal produced one additional diagnostic and no repeated retry loop.
- **Superseded intermediate input.** The earlier retained-window late-input exchange remained within the revised contract. Both modes applied the valid latest layout. The conflicting late proposal produced the expected diagnostic and allowed a later valid reversal.
- **Complete application-root synchronization.** Repeated forward, reverse and forward exchanges through both app-owned and retained-owner setters produced `new`, `old`, `new` in both source orders and both empty-root policies. The window stayed open, the routed label was present and no spurious empty callback fired.
- **Multiple native conflicts.** I combined a duplicate central widget, duplicate status bar and overlapping menu requests on one `QMainWindow` while independently adding a `QAction`. Both runtimes, both owner arrangements and both setter orders rejected the conflicting placements, retained the original layout, withheld the competing menu effect and added the action with effect `[False, True]`. The first diagnostic remained the central-widget capacity error.
- **Placement provenance and backend constraints.** The shared capacity validator collects conflicting role names from resolved mount states. The engine checks for a cross-role validation override before enabling role-based recovery. Tk’s `pack` and `grid` constraint continues through the backend hook. The native Tk geometry rejection and recovery tests passed.
- **Compatibility and lifecycle.** The focused suites passed the existing startup, legacy routing, forwarding, invocation isolation, movement, state continuity and empty-root lifecycle checks. The additional failures affect rejection and subsequent recovery.

## Surface

The public interface is unchanged in this range. The layout and composition guides show `advertise_mount(..., expose=True)` for authored visibility, `default=True` for the exposed default, `mount(mount_key(...))` for named content and an explicit forward inside a selected nested invocation. The reference documents native-local visibility as the default. I ran the guide’s legacy grid and authored workspace examples in both modes. The grid contained `Navigation` and `Main content` in their documented cells. The workspace placed `Workspace` and `Refresh` in the header and `Main content` in the body.

The backend guide pairs `mount_root` with `root.close()`, documents `allow_empty_root=False`, the initial root requirement, application-owned Qt exit policy and Tk withdrawal. The Grip guide provides both demo commands, the optional `--check` path and the supported appearance fields. All four themed-panel checks passed. I found no separate Surface blocker.

## 3. Risks and next action

Keep this tuple unaccepted. Record the three interaction failures and their classifications in the merged verdict. The original corrections are verified, but recovery still depends on the presence of a previous contribution, the native depth at which validation fails and whether a covering ancestor actually handles a queued child’s revision. The equivalent-advertisement deferral remains separate.
