# Authored container mount implementation — STATE-AXIS REVIEW

**Review object:** Round 7 authored container mount implementation at Pyrolyze `27681d68b482717246de157cf329bd4ed6ff170f`. The controlling `dev-docs/AuthoredContainerMountDesign.md` retains “Status — draft for discussion” and incorporates the operator’s round-six notification clarification. The ownership checkpoint accepted the earlier design on 11 December 2026.

**Baseline:** I inspected the committed core diff from round 6, read the pinned worktrees and replayed the original counterexamples against the revised runtime, including the earlier fixture obtained with `git show`.

| Repository | Round 6 | Reviewed revision |
| --- | --- | --- |
| Pyrolyze | `85308f4ea439f5a5c50af17d49e7564e983e8518` | `27681d68b482717246de157cf329bd4ed6ff170f` |
| Pyrolyze Qt 6 | `ab1a870327d6d11b474c54d5529a31ac83210598` | `ab1a870327d6d11b474c54d5529a31ac83210598` |
| Pyrolyze Tk | `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` | `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` |
| Grip Pyrolyze | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` |

**Date:** 12 December 2026, Australia/Sydney.

**Axis:** State. Notification delivery, candidate membership, rejection, independent publication, resource lifetime and retry. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: NO-GO** — two P2 findings block. I pre-commit to GO on a revision that resolves P2-16 and P2-17 as specified and preserves the passing closure gates.

---

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| P2-13 | Preserve a fresh invalidation when the current Direct owner’s preparation fails. | Replayed the original nested owner with the phase-2 publication inside the authored panel body using a real Grip tap, synchronous `ExternalStoreRef` and local setter. Both modes read `[0, 1, 2]`, delivered `[0, 2]`, retained the original window and fixed status bar, and displayed 2 without a third setter. A subsequent drain preserved 2 and an update to 3 succeeded. The permanent-invalid control did not spin. | **Closed** |
| P2-14 | Preserve rejected roles through final capacity validation. | Replayed the original exposed-route and advertisement-free duplicate-status cases through posted Qt in both setter orders. Both modes retained the original widgets, applied the tooltip and menu, and delivered `[False, True]` once through a further drain and owner restoration. The two-menu and central-widget controls also passed. | **Original case closed.** P2-17 covers a separate inner capacity path. |
| P2-15 | Carry the ancestor’s role exclusions through the remainder of the Direct batch. | Replayed the original app-owned missing-route conflict in both orders. The competing status bar stayed absent, the tooltip updated, and the original routed child survived. The independent menu control delivered one effect. Explicit valid subsequent proposals succeeded. | **Original case closed.** P2-16 and P2-17 expose other paths that do not supply the exclusions. |
| P2-10 | New input may supersede a render under the amended contract. | Replayed the retained-owner first-use exchange with both input mechanisms and setter orders. Valid latest input reached the original window. Invalid latest input preserved an accepted placement, and a fresh valid exchange recovered in both modes. | **Closed under the amended invariant** |
| P2-12 | Operator deferred the equivalent native-local advertisement recreation case. | The identity comparisons remain in `direct.py:2221–2233` and `authored_mounts.py:411–415`. The first-use reproduction below also fails with zero advertisements. The inner-capacity reproduction uses a changing caller set and a genuinely overfilled attachment. | **Deferred by operator** |

## Changed-range analysis

The range consists of the round-six record in `600938a` and the implementation in `27681d6`. Direct now counts scheduled revisions, suppresses only the attempted revision during failure cleanup, and passes known host exclusions into subsequent shared preparation in the same batch. `NativeCapacityError` retains conflicting roles during final attachment checking. Direct maps projected hosts back to accepted native elements, and Transactional completion binds the projected host to its accepted context. The new regression matrices cover notification mechanisms, app-owned and separately scheduled failures, true competitors, disjoint changes and multiple capacity conflicts.

The implementation and tests fall within the three authorized corrections. The unchanged role resolver still requires accepted roots for the exact rejected invocation. The Direct preflight of an authored root’s own child attachments also sits outside the new error-binding paths. These are two independent omissions in the existing candidate-membership and recovery mechanism. Both continue the architectural cause recorded under round-five Code P2-3 and round-six State P2-14/P2-15. I found **no new architectural root cause**.

## 0. Evidence base

- Read the workspace and member instructions, review-loop skill, `dev-docs/README.md`, the requirements on author-visible behavior and compatibility, the design’s candidate membership, attachment validation and runtime application sections, the ownership checkpoint, the round-six State report, remediation plan and checkpoint. Consulted `docs/user/Runtime_Modes.md:187–191` for the established difference in retry behavior.
- Inspected the core range `85308f4..27681d6`, including `src/pyrolyze/runtime/direct.py:1782–1798,1970–2043,2105–2272,2580–2714,2720–2879,3043–3050,3122–3251`, `authored_mounts.py:50–108,312–522,525–617`, `context_state_lcm/container_slot_context.py:135–176`, `render_completion.py:1211–1228,1730–1766` and `render_context.py:333–483`.
- Ran `python -B -m pytest -q -p no:cacheprovider` with the four pinned source directories on `PYTHONPATH`, bytecode writes disabled and Qt offscreen. All **261** tests in the six specified core files passed. Qt authored-container and declarative-window tests passed **14**, Tk authored-container and window tests passed **10**, and Grip themed-panel tests passed **4**.
- Ran independent in-memory `load_transformed_namespace` and `mount_root` probes based on `tests/test_authored_container_native_boundaries.py:107–232,381–493`, the earlier and current `tests/test_authored_mount_recovery_roles.py` fixtures, and the capacity scenarios in `tests/test_authored_mount_capacity_recovery.py:1–148`. Recorded Qt diagnostics, effect histories, widget identities, subscription counts, fresh updates and later drains. In-process observers recorded the accepted and proposed root sets passed to `rejected_native_roles` and the roles on the resulting errors.
- Verified the four exact HEADs and empty `git status --porcelain` output at entry and exit. No files were edited.

## Problem, requirement provenance, and scope

The operator requested ordered multi-root authored `with` invocations, named and default destinations, explicit forwarding and state continuity in both runtimes. The operator approved application-owned exit policy with an opt-in empty root and opt-in Grip theming through one Qt/Tk schema. The latest directive authorized fixing the three round-six issues and running another review.

The operator permits intermediate renders to be superseded and requires Pyrolyze to deliver the necessary refresh and valid current layout. The [candidate membership rule](AuthoredContainerMountDesign.md#candidate-membership) requires complete decisions about dependent placements and preserves independently eligible work after failure. The [requirements](AuthoredContainerMountRequirements.md#compatibility-and-state) require observable placement and state parity across the runtimes. Both new findings demonstrate violations of those existing recovery obligations.

The existing Qt host supplies the required selector and capacity information. The first-use probe reached the role resolver with the proposed native roots already available. The Transactional inner-capacity control successfully identified the enclosing roles and selected the correct survivors. Both observations support localized core corrections without a new verification obligation on a backend or dependency.

The editable scope is Pyrolyze core, core tests and the applicable design and review records. Qt, Tk and Grip are reference and verification hosts. No dependency, compiler, workspace or release infrastructure change was introduced or demonstrated necessary. I found no separate out-of-scope blocker.

## 1. Findings

### [P2-16] First-use authored route rejection loses the proposed roles when the invocation has no accepted roots

**Location and invariant.** `src/pyrolyze/runtime/authored_mounts.py:339–355` returns no role information when `accepted` is empty. Direct’s batch inheritance at `direct.py:2006–2022` consequently sees no exclusion, while its explicit-group recovery at `2197–2202` refuses every changed placement. Transactional recovery at `context_state_lcm/render_completion.py:1211–1222` likewise refuses changed placements without rejection information. Both runtimes own the [candidate membership rule](AuthoredContainerMountDesign.md#candidate-membership), including pending contributors that create a mount or placement for the first time.

**Reproduction.** Adapt the rejected-role fixture to start with an ordinary `CQGroupBox` containing a `CQVBoxLayout` under a retained `CQMainWindow`. The invalid branch replaces that ordinary contribution with a first-use authored `with panel(True)` emitting a group box and status bar. Request `mount_key("local")` for its caller layout without exposing that name. Queue the invalidation, an ordinary sibling’s status-bar addition and an existing action’s tooltip update. Repeat with the sibling adding a menu instead, the gate in the app or a separate owner, and both setter orders.

Both runtimes diagnosed the missing route, retained the original group box and layout, and applied the tooltip. The resolver received zero accepted invocation roots and proposed `QGroupBox` and `QStatusBar` roots, then returned no roles.

| Gate owner | Direct competing status | Transactional competing status | Direct independent menu | Transactional independent menu |
| --- | --- | --- | --- | --- |
| App | Published | Rejected | Published | Lost |
| Separate owner | Rejected | Rejected | Lost | Lost |

The published competitor ran its `[False, True]` effect. Lost menus remained absent with `[False]` after another drain. Both orders agreed. A later explicit valid update worked. The same outcomes occurred when switching between two authored invocation sites. The ordinary-to-authored version contains no advertisements anywhere.

**Impact and correction.** The presence of accepted roots for a particular invocation determines whether an invalid group can publish its competitor or discard a valid menu. Resolve the proposed contribution against its actual enclosing host when the invocation is new. Include displaced accepted contributions from the enclosing candidate where applicable. Preserve conservative treatment of genuine cross-role constraints and validate any recovered changes against accepted output.

**Closure test.** Cover both first-use variants, both gate owners, both orders and both modes on the posted path. Require one missing-route diagnostic, original central and layout identity, updated tooltip, no competing status or effect, and one independent menu and effect. Confirm a later valid proposal succeeds without duplicate delivery.

### [P2-17] Direct loses enclosing role exclusions when an authored root’s own attachment fails capacity validation

**Location and invariant.** `src/pyrolyze/runtime/direct.py:3140–3167` derives enclosing roles for errors from `_route_prepared_container`, then calls `_preflight_authored_roots` outside that handler. The latter validates each projected root at `2790–2795`. An inner `NativeCapacityError` reaches `3232–3235` without enclosing role information. The runtime must retain the failed contribution’s effect on the enclosing attachment group before deciding which queued siblings can publish. [Design, candidate membership and attachment checks](AuthoredContainerMountDesign.md#candidate-membership).

**Reproduction.** Keep the original single authored invocation site from the rejected-role fixture. Replace the panel’s group box with a `CQScrollArea` exposing `local`. Route one label into it. On invalidation, have the panel also propose a `CQStatusBar` and have the caller add a second label through `local`. Queue a competing sibling status bar or an independent menu and the existing action’s tooltip update. Run both gate owners and setter orders.

Both modes rejected the scroll area’s `widget` attachment with `max_children=1`, retained the original scroll area and routed label, and applied the tooltip. Transactional identified `central_widget` and `status_bar` as the rejected enclosing roles. It withheld the competing status and installed the independent menu exactly once in all four combinations.

Direct’s error carried no roles. With the app-owned gate it installed the competing status and ran `[False, True]`. With the separately scheduled owner it withheld the independent menu and left its effect at `[False]`. The second drain did not correct either result. Explicit later valid proposals succeeded.

**Impact and correction.** A valid selector followed by an inner capacity failure defeats the new batch exclusions even though the authored invocation and enclosing window are retained. Carry the enclosing contribution’s resolved roles through this inner preflight failure. Preserve the original `widget` capacity diagnostic and cause. The existing Transactional placement path at `authored_mounts.py:613–617` and `context_state_lcm/container_slot_context.py:156–176` demonstrates a working route through the existing engine.

**Closure test.** Add the retained scroll-area case to the competing and disjoint recovery matrix. Require the original window, scroll area and routed label, one capacity diagnostic, updated tooltip, no competing status or effect, and exactly one independent menu effect in both modes, both setter orders and both gate ownership forms. Drain again and verify a subsequent valid update.

## 2. Invariant analysis

- The fresh-notification correction survived the original real Grip tap, synchronous store and local setter attacks. A simultaneous independently queued menu also reached the window once while the rejected owner advanced to phase 2. Transactional preparation could read the rejected phase more than once, but the effects remained `[0, 2]`. That is consistent with the operator’s clarification.
- The synchronous external store retained one listener through rejection and successful refresh. Closing the root released it. No duplicate effect or stale phase appeared on later drains.
- The original complete-host capacity cases now recover the menu and retain the accepted central and status widgets. Multiple competing menus and a panel proposing a conflicting menu remained excluded.
- The original app-owned missing-route case now preserves competing-role exclusion for the failed batch. A later parent render can retry a dirty Direct child under the documented runtime rules. The findings above concern publication during the original failed batch and loss of independently eligible work, before any such later retry.
- The focused tests continued to cover departing authored output, app-root exchange, invalid startup, route and state continuity, Tk geometry conflicts and live cross-backend theming.
- The reviewed changes concern in-memory scheduling and native ownership. They introduce no filesystem persistence or crash-restart protocol.

## 3. Risks and next action

The probes exercised deterministic render-thread interleavings and normal posted Qt refreshes. They do not establish behavior for arbitrary off-thread timing or unexpected native failures after a valid apply. The operator’s equivalent-advertisement deferral remains separate.

Keep implementation acceptance pending and present P2-16 and P2-17 for disposition under the existing review limit.
