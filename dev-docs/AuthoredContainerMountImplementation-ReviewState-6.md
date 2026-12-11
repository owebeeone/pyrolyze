# Authored container mount implementation — STATE-AXIS REVIEW

**Review object:** Round 6 authored container mount implementation at Pyrolyze `85308f4ea439f5a5c50af17d49e7564e983e8518`. The controlling `dev-docs/AuthoredContainerMountDesign.md` retains “Status — draft for discussion” and incorporates the operator’s round-six notification clarification. The 11 December 2026 ownership checkpoint accepted the earlier design only.

**Baseline:** I read the clean pinned worktrees, inspected the core Git diff and commit log from round 5, and ran the focused gates and independent runtime probes against these sources.

| Repository | Round 5 | Reviewed revision |
| --- | --- | --- |
| Pyrolyze | `df8cf97baf04b3d222e8734d3a7240d798658aef` | `85308f4ea439f5a5c50af17d49e7564e983e8518` |
| Pyrolyze Qt 6 | `ab1a870327d6d11b474c54d5529a31ac83210598` | `ab1a870327d6d11b474c54d5529a31ac83210598` |
| Pyrolyze Tk | `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` | `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` |
| Grip Pyrolyze | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` |

**Date:** 12 December 2026, Australia/Sydney.

**Axis:** State. Candidate membership, notification delivery, publication, native lifetime, rollback and recovery. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: NO-GO** — three P2 findings block. I pre-commit to GO on a revision that resolves P2-13, P2-14 and P2-15 as specified and preserves the passing closure gates.

---

## Prior-finding closure table

I inherited the prior State cases as the replacement reviewer.

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| P1-6 | Validate departing authored output at a retained native host. | Replayed the lone reverse exchange after the valid first-use exchange in both modes, both setter orders, and with the app or an ordinary child owning the window. The committed projection and the central, menu, status and window identities survived rejection. The panel’s effect and native callbacks recorded only the initial mount. Paired reversal restored the ordinary layout on the original window with one cleanup and one unmount. | **Closed** |
| P2-10 | A newer notification can supersede an intermediate render. | Replayed synchronous updates during the retained owner’s first-use exchange with a local setter and `ExternalStoreRef` in both orders on the posted path. A valid latest value installed `panel, latest, menu` in both modes. A duplicate central widget was rejected. Direct retained `plain, old, old menu` and Transactional retained the intermediate exchange. Both accepted a later valid update. | **Closed under the amended invariant.** P2-13 demonstrates a separate lost notification to the failing owner itself. |
| P2-11 | Recover queued covered descendants after reusable Transactional rejection. | Replayed strict app-root removal with an effect-only counter and the native-host variant with a status tooltip. In both orders, the posted path delivered `[0, 1]` once, kept the window, and retained that history through another drain and a valid parent update. The Transactional dependent controls kept the previous effects and placements. | **Closed** |
| P2-12 | Operator deferred the equivalent native-local advertisement recreation case. | Retraced the identity comparison in `direct.py:2202–2214`. The special case remains outside this gate. The independent capacity reproduction below also fails without any advertisement. | **Deferred by operator** |

## Changed-range analysis

The core range records round 5, adds Transactional recovery of covered descendants in `2b7f017`, extends preflight and application-root synchronization in `53bb9cd`, and adds recovery by resolved native role in `85308f4`. It also adds the notification clarification and regression gates. The other three pins are unchanged.

P2-13 is a bounded scheduling defect in Direct’s existing failure cleanup. The amended contract makes the distinction between a superseded input and a lost refresh decisive. P2-14 continues the round-five Code P2-3 architectural cause concerning independent placement recovery. The new role information reaches inner route failures but misses final capacity failures. P2-15 continues the same candidate-membership problem across the Direct ancestor and descendant scheduling paths. These two paths fail in opposite directions and require separate closure checks. I found **no new architectural root cause** beyond the previously identified ownership and recovery boundary.

## 0. Evidence base

- Read workspace and member instructions, the review-loop skill, `dev-docs/README.md`, the requirements sections on author-visible behavior, compatibility, state and acceptance scenarios, the design’s routing, candidate membership, attachment checks and runtime application sections, the ownership checkpoint, and the round-five State report, remediation plan and review checkpoint.
- Inspected `src/pyrolyze/runtime/direct.py:943–955,1782–1797,1967–2250,2756–2954,3000–3026,3105–3238,3387–3469,4194–4220`, `authored_mounts.py:275–491`, `render_state.py:1–71`, and `src/pyrolyze/backends/mountable_engine.py:1422–1441`. Traced Transactional scheduling and completion in `src/pyrolyze/runtime/context_state_lcm/_support.py:728–774`, `render_context.py:315–569`, `render_completion.py:1145–1228,1722–1775` and `container_slot_context.py:119–176`.
- Ran `python -B -m pytest -q -p no:cacheprovider` with the four pinned source directories on `PYTHONPATH`, bytecode writes disabled and Qt offscreen. The five requested core files passed **209** tests. Qt authored-container and declarative-window tests passed **14**, Tk authored-container and window tests passed **10**, and Grip themed-panel tests passed **4**.
- Ran in-memory compiled Qt probes using `load_transformed_namespace` and `mount_root`, varying the fixtures in `tests/test_authored_container_native_boundaries.py:107–378` and `tests/test_authored_mount_recovery_roles.py:11–132`. Recorded posted diagnostics, committed output, object identities, callbacks, subscription scheduling, effects and explicit follow-up drains. The same-owner probe used a real Grip atom tap and session, a synchronous `ExternalStoreRef`, and a local state setter.
- Verified all four exact HEADs and empty `git status --porcelain` output at entry and exit. No files were edited.

## Problem, requirement provenance, and scope

The operator requested ordered multi-root authored invocations, explicit public and default mounts, forwarding and state continuity across both runtimes. The approved extensions include an opt-in empty application root with application-owned exit policy and opt-in Grip theming over one Qt/Tk schema. The operator subsequently authorized corrections to release behavior and clarified that Pyrolyze must account for notifications and apply the latest valid layout. Intermediate publication is optional. The [design’s candidate membership and attachment checks](AuthoredContainerMountDesign.md#candidate-membership) require dependent work to be decided together and independent work to remain eligible after rejection. The [requirements](AuthoredContainerMountRequirements.md#compatibility-and-state) require observable parity.

All three failures occur on the existing Qt route. The same Grip tap successfully updates Transactional Mode and the Direct valid control. The current engine already resolves the affected Qt roles, and both runtimes already recover the disjoint menu in the missing-route control. These observations support localized corrections to core scheduling and preparation. No additional backend verification, dependency change, infrastructure change or production prerequisite is necessary.

Authorized edits are confined to Pyrolyze core, its tests and the design and review records. Qt, Tk and Grip remain reference and verification hosts. The inspected range respects that scope. I found no separate external shortcoming requiring an expansion.

## 1. Findings

### [P2-13] Direct discards a fresh notification to the owner whose in-flight placement fails

**Location and invariant.** `src/pyrolyze/runtime/direct.py:943–955,1782–1794,3012–3017,3195–3218`. Direct schedules a retained subscriber during preparation, merges the new dirty slots into the failed attempt’s dirt, then unconditionally discards the fiber from `_dirty_fibers`. Pyrolyze owns the refresh required by the [amended notification contract](AuthoredContainerMountDesign.md#candidate-membership).

**Reproduction.** Put an ordinary `window(control)` under `app`. Have `window` read a Grip integer and emit a `QMainWindow` with an authored `panel(control, phase)` and a permanent status bar. The panel emits a label showing the phase and a menu bar. Only phase 1 emits an extra status bar. During the phase-1 panel body, call `tap.set(2)` once. Start at 0 and request 1.

With the real Grip session, Direct scheduled `window` at operation depth 0 and again at depth 1. It diagnosed duplicate `status_bar`, then had an empty queue. After more than two seconds of Qt event processing and an explicit drain, reads were `[0, 1]`, effects were `[0]`, and the original window still showed 0. A separate update to 3 produced `[0, 1, 3]`. Transactional read `[0, 1, 2]` and applied effects `[0, 2]`. Removing the phase-1 conflict let Direct reach 2. A synchronous store and a local setter reproduced the same failure.

**Impact and correction.** Valid current input remains invisible indefinitely. The new notification targets the very owner that must render the valid layout. No retry of an unrelated rejected ancestor is required. Preserve a fresh invalidation independently of the failed revision and schedule it after rejection while retaining the existing protection against repeatedly retrying the same failure.

**Closure test.** Run the nested-owner real Grip case through posted Qt in both modes. Require the original window, no phase-1 effect or extra status bar, and phase 2 exactly once without a third setter. Also check that a permanent invalid proposal without a fresh notification does not spin.

### [P2-14] A final host-capacity error loses the roles needed to recover a disjoint menu

**Location and invariant.** `src/pyrolyze/runtime/direct.py:2128–2155,2174–2189`, `src/pyrolyze/runtime/context_state_lcm/render_completion.py:1210–1228,1742–1756` and `container_slot_context.py:164–176`. Both final host validators create an error without the rejected role information. Direct then returns no disjoint survivors and Transactional rejects any changed attachment tree. Core must keep independent queued placements eligible under the [candidate membership rule](AuthoredContainerMountDesign.md#candidate-membership).

**Reproduction.** Start from the disjoint-menu fixture in `tests/test_authored_mount_recovery_roles.py`. Keep one ordinary status bar installed. Expose `local` explicitly so the panel’s new status bar causes a final capacity conflict while its inner route succeeds. Queue the owner’s invalidation, the sibling’s menu addition and the existing action’s tooltip update in either order. I repeated this with no advertisements, an empty caller body, and a panel emitting a group box and action plus the extra status bar only on invalidation.

Both modes rejected duplicate `status_bar` and updated the action tooltip. Neither installed the menu or delivered its effect. The history remained `[False]` after another drain and restoring the owner. The posted path and manual drain agreed. The existing missing-route control installs the menu and delivers `[False, True]`.

**Impact and correction.** A valid independent user update disappears because of the stage at which the invalid status placement was diagnosed. Carry the affected host and conflicting placement information through final validation, or independently partition and validate the pending contributions using existing engine facts. Preserve conservative handling of actual competing roles and cross-role constraints.

**Closure test.** Run the advertisement-free capacity case in both modes and setter orders. Require one status diagnostic, unchanged original status and central widgets, the new menu, the updated tooltip and one menu effect. Repeat with two competing menu proposals and require neither to publish.

### [P2-15] Direct lets a covered descendant claim a role implicated in its ancestor’s rejected proposal

**Location and invariant.** `src/pyrolyze/runtime/direct.py:1967–2022,2087–2155,2856–2866`. The root takes its own preparation path. When nested routing fails, the batch loop records the error and continues with the still-dirty descendants without carrying the rejected host’s roles into their shared preparation. Direct owns the complete group decision and parity required by [candidate membership](AuthoredContainerMountDesign.md#candidate-membership) and [compatibility and state](AuthoredContainerMountRequirements.md#compatibility-and-state).

**Reproduction.** Use the `rejected-role` variant of `tests/test_authored_mount_recovery_roles.py`. Move only the invalidation state from `owner` into `app` and pass `invalid` to `owner`. Queue the app’s invalidation, the sibling’s status-bar addition and the existing action’s tooltip change. The invalid panel also proposes a status bar and loses its live `local` route. Process Qt events.

In both setter orders, both modes diagnosed the missing route, preserved the window, central widget and routed layout, and updated the tooltip. Direct installed the competing sibling status bar and ran `[False, True]`. Transactional kept it absent with `[False]`. Direct’s separately queued owner control also keeps it absent. Changing the sibling to a disjoint menu allowed both modes to install it exactly once.

**Impact and correction.** Moving the gate to the app changes which dependent proposal can publish and run effects after rejection. Preserve the failed preparation’s role exclusions for queued descendants from the same batch, or decide those participants together before allowing independent recovery. Keep the disjoint menu and property changes eligible.

**Closure test.** Add the app-owned gate to the competing-status and disjoint-menu controls in both modes and orders. Verify the diagnostic, original routed identity, updated tooltip, absent competing status and unchanged effect history. Verify one disjoint-menu effect and no duplicate work after restoring the gate.

## 2. Invariant analysis

- The original departing-panel case now fails before cleanup, native unmount or projection replacement. The paired reversal remains legal. The wrapped application-root tests also passed both source orders and both empty-root policies without a transient empty callback.
- Transactional covered recovery preserved independent effect-only and property work in the original scenarios without duplicate delivery. Its competing controls remained rejected.
- The original late descendant input can safely supersede the intermediate exchange. The ordinary real Grip refresh gate passed. P2-13 requires an additional interleaving in which the receiving owner itself rejects its in-flight placement.
- The disjoint-menu, competing-role and competing-recovery fixtures passed on their original scheduling and failure paths. Changing the point of failure or moving the invalidation to the enclosing owner exposed P2-14 and P2-15.
- The reviewed transitions concern in-memory queue, publication and native ownership state. The range introduces no filesystem persistence or crash-restart protocol.

## 3. Risks and next action

The probes exercised deterministic render-thread interleavings and posted Qt delivery. They do not establish behavior for arbitrary off-thread timing or unexpected toolkit failures during a valid native apply. The operator-deferred equivalent-advertisement case remains recorded separately.

Keep implementation acceptance pending and use the three reproductions above as the next core correction and closure gates.
