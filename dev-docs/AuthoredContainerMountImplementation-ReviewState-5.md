# Authored container mount implementation — STATE-AXIS REVIEW

**Review object:** Authored container mount implementation, round 5, pinned below. The controlling `dev-docs/AuthoredContainerMountDesign.md` at Pyrolyze `df8cf97baf04b3d222e8734d3a7240d798658aef` retains “Status — draft for discussion.” The ownership checkpoint records design acceptance on 11 December 2026. Implementation acceptance is pending.

**Baseline:** I inspected the baseline-to-pin Git diffs in all four repositories, read the controlling documents with `git show HEAD:`, and ran probes from the clean pinned worktrees.

| Repository | Original baseline | Reviewed revision |
| --- | --- | --- |
| Pyrolyze | `f565e7199b2f3878b6ca2450c74d509e4d0e61cd` | `df8cf97baf04b3d222e8734d3a7240d798658aef` |
| Pyrolyze Qt 6 | `677d1a569f27ecfc98720892349a0ac40a7b8621` | `ab1a870327d6d11b474c54d5529a31ac83210598` |
| Pyrolyze Tk | `f9f7779105f74a786213375e446875656d135ad4` | `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` |
| Grip Pyrolyze | `dcce831e405a47e64a197e3793438287a38cbb89` | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` |

**Date:** 12 December 2026, Australia/Sydney.

**Axis:** State. Candidate membership, admitted revisions, publication, native mutation order, resource lifetime, and recovery. Independent, adversarial, read-only. The other axis ran in parallel. This report relies on independent evidence and is filed verbatim by the lane owner.

**Verdict: NO-GO** — one P1 and three P2 findings block.

---

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
| --- | --- | --- | --- |
| P1-5 | Carry the matched native host from Direct preparation into deferred synchronization. | Replayed the original app-owned, first-use central/status/menu exchange in both setter orders. The original Qt window survived. Direct made one `QMainWindow` child sync with the complete `panel, menu, status` set. The posted path and a valid reverse exchange passed. A lone first-use gate change rejected with no child sync. The separately queued wrapper control passed. | **Closed** |
| P2-7 | Hold admitted inputs when a Transactional ancestor absorbs a pending subscriber. | Replayed the original app-owned `use_grip(ExternalStoreRef)` exchange with a synchronous later store publication during the first-use panel body. In both setter orders the valid placement reached the original window before the later duplicate central widget was rejected. The separately queued control also passed. With the `QMainWindow` owner one ordinary call below the app root, Direct still loses the admitted exchange in both orders. | **Original replay passes. Open on the Direct path in P2-10.** |
| P2-9 | Keep effect-only and property-only work eligible after a placement rejection. | Replayed strict authored-root removal alongside a separately scheduled effect-only sibling in both modes and setter orders. The original window survived, the effect advanced exactly once, and a later valid update used the same window. Recovery still loses work under Transactional ancestor coalescing and when Direct sees a freshly emitted but unchanged native-local advertisement. | **Original replay passes. Open in P2-11 and P2-12.** |

## Changed-range analysis

The core range `87880049a596319bbe8b4227052e3b9a8f438d1f..df8cf97baf04b3d222e8734d3a7240d798658aef` contains the round 4 evidence, the startup and rejection fixes in `6521e8f`, and the integrated apply and input fixes in `df8cf97`. Direct now prepares nested startup output, carries matched native hosts into deferred synchronization, defers application-root sync through nested apply, and examines staged siblings after a placement rejection. Transactional Mode remembers covered queue entries from startup on planning-enabled hosts, holds admitted inputs for covered descendants, and replays eligible explicit-group members against accepted attachments. The range changes Pyrolyze core, tests, and review documents. Qt, Tk, and Grip retain their round 4 revisions.

P1-6 continues the accepted-side preflight trigger failure previously filed as P1-2. The application-root correction handles a disappearing authored application root. The same failure survives at a retained native host when its last authored contribution leaves. This differs from P1-5, where the complete final set was legal and Direct exposed an invalid intermediate set. P2-10 and P2-11 continue the admitted-input and rejection-scope failures on uncovered scheduler paths. P2-12 is a new, bounded defect in the recovery predicate introduced by the rejection fix. Comparing advertisement object identity does not implement the existing placement-equivalence rule. I found no separate new architectural cause among these findings.

## 0. Evidence base

- Read the workspace and member instructions, review-loop skill, `dev-docs/AuthoredContainerMountRequirements.md`, `dev-docs/AuthoredContainerMountDesign.md`, the ownership acceptance checkpoint, round 4 remediation plan and checkpoint, and the round 4 State report. Consulted the prior State findings on accepted-side validation to classify P1-6. Design lines 153–275 govern candidate membership, input admission, preflight, publication, and apply.
- Traced Direct scheduling, rejected sibling selection, nested preparation, preflight, and synchronization in `src/pyrolyze/runtime/direct.py:1964–2019,2045–2070,2084–2211,2768–2905,3051–3166,3310–3383,4115–4142`. Traced Transactional queue coverage and recovery in `src/pyrolyze/runtime/context_state_lcm/_support.py:728–774`, `render_context.py:267–297,323–467,479–529`, `render_completion.py:1122–1202,1705–1745`, and `container_slot_context.py:118–162`. Read `src/pyrolyze/runtime/render_state.py:22–71` and the pinned Qt and Tk host and Grip theme changes.
- Ran `python -B -m pytest -q -p no:cacheprovider` with bytecode writes disabled, Qt offscreen, and the four pinned source directories on `PYTHONPATH`. Core passed **167** tests across authored native boundaries, authored mounts, Direct failures, and Direct parity. Qt passed **14** authored-container and declarative-window tests. Tk passed **10** authored-container and window tests. Grip passed **4** themed-panel tests.
- Ran isolated `python -B` probes with compiled source and the real Qt `mount_root`. I reproduced the findings through explicit drains and Qt’s posted event path. In-process observers recorded native sync inputs, node creation, advertisement provenance, effect delivery, and native widget lifetime. I also read the lane owner’s full-suite outputs and earlier reverse-placement transcript. The verdict uses the independent pinned reproductions.
- Verified all four exact HEADs and empty `git status --porcelain` output at entry and exit.

## Problem, requirement provenance, and scope

The operator requested multi-root authored `with` invocations with one logical caller, explicit public destinations and forwarding, private native-local advertisements, dynamic layout changes, and state continuity in both runtime modes. The operator separately authorized `allow_empty_root` for a running application, off by default, with exit policy owned by the application. Grip provides one opt-in live theme schema for Qt and Tk. The requirements and accepted design make preflight, admitted-revision isolation, and preservation of independent work part of the runtime contract. [Requirements](AuthoredContainerMountRequirements.md), [design](AuthoredContainerMountDesign.md), [design acceptance](AuthoredContainerMountDesign-Ownership-ReviewCheckpoint.md).

The reopened implementation scope is Pyrolyze core, its tests, and review evidence. Qt, Tk, and Grip are pinned verification hosts. The compiler, external dependencies, workspace configuration, additional backends, and release infrastructure are reference-only. All four defects reproduce through the existing host route. Qt enforces the status-bar constraint during native application, and Pyrolyze already has access to that constraint during preparation. The valid exchange, existing input holds, and successful explicit-group recovery establish viable core mechanisms for the corrections. No dependency change, extra host-side verification, or release prerequisite is required.

## 1. Findings

### [P1-6] Removing the last authored contribution from a retained native host bypasses preflight

In Direct, `src/pyrolyze/runtime/direct.py:3073–3113` enters enclosing preflight on proposed authored output or an accepted authored application root. A matched native host can appear in `affected_hosts` at `2873–2877` and still only get synchronization deferral at `3317–3325`. In Transactional Mode, `src/pyrolyze/runtime/context_state_lcm/render_completion.py:1181–1200` uses proposed plan entries and a fallback for invalid application-root cardinality. Removing the last authored invocation inside a retained native window can leave neither trigger active. Both runtimes own the design invariant that the complete final attachment set is checked before publication or native mutation. [Design, lines 197–223](AuthoredContainerMountDesign.md#route-and-attachment-checks).

Begin with a Qt `QMainWindow` containing an ordinary central label, an ordinary status bar, and an ordinary menu. Complete the valid first-use exchange from P1-5 so the authored panel supplies the central label and menu and the sibling supplies the status bar. Then reverse only the owner’s gate. This removes the panel and restores the old ordinary status bar and menu while the sibling still supplies a status bar. I reproduced the failure with both setter orders for the initial exchange and with either the app or its ordinary child owning the window.

Direct reached native sync with two status bars, ran the panel cleanup, and closed the root. On the Qt posted path the original `QMainWindow` was deleted, and a later setter could not restore it. Transactional Mode returned successfully from logical preparation, ran the cleanup, and committed `old status, old menu, sibling status`. Only native reconciliation rejected the duplicate status bar. The native window still displayed the accepted panel despite that panel’s effect having been cleaned up.

Make preparation account for departing accepted authored contributions at affected native hosts, including a candidate with no surviving authored invocation. Validate the final host attachments before either runtime commits its side of the transition. Extend the real Qt exchange to reject the lone reverse update with no native writes, no cleanup, and no change to the committed projection. Then run the valid paired reverse update and assert that it succeeds on the original window and cleans up once.

**Architectural classification:** Continuation of P1-2’s accepted-side preflight bypass. P1-2 exercised the same plan disappearance at the application-root boundary. This replay exercises the retained native-host boundary.

### [P2-10] Direct misses the input hold when an ordinary ancestor owns the host

`src/pyrolyze/runtime/direct.py:1971–2009` holds admitted inputs for explicit shared-host groups and for the actual root fiber when the batch has several entries. An ordinary dirty component rendering its own `QMainWindow` has a different enclosing host from its pending descendant. It enters nested preparation without the input hold. The Direct scheduler is responsible for keeping revisions arriving during preparation eligible for a later pass. [Design, lines 165–186 and 272–275](AuthoredContainerMountDesign.md#candidate-membership).

Use the P1-5 exchange with one extra ordinary call between the app and the component that owns `QMainWindow`. Queue the owner’s first-use panel update and the descendant’s move from the central slot to the status slot. During the panel body, synchronously send a later descendant revision requesting the central slot again. I replayed this with a local setter and with `ExternalStoreRef`, in both setter orders. Direct rejected duplicate central placement while the original `plain, old status, old menu` set was still installed. An observer confirmed the ordinary owner entered with no input hold and no child sync occurred. Removing the late update allowed the exchange. Moving the exact owner to the app root or using Transactional Mode allowed the admitted exchange to install `panel, status, menu` before rejecting the later overflow. A later valid update could still use the original window in the failing variant.

Select the existing input hold from the pending descendants that the preparation can absorb. Extend the real Qt test with the ordinary owner, both input mechanisms and both setter orders. Require the admitted exchange to reach the existing window, the later overflow to preserve it, and a later valid update to succeed.

**Architectural classification:** Continuation of P2-7. The previously observed failure was the same admission boundary omitted by a Transactional ancestor path. That replay passes. The Direct hold still uses root-fiber identity as a proxy for whether preparation absorbs pending descendants.

### [P2-11] Transactional rejection consumes an effect-only revision covered by the dirty app boundary

Transactional scheduling remembers descendants covered by a queued ancestor in `src/pyrolyze/runtime/context_state_lcm/_support.py:728–767`. The singleton path at `src/pyrolyze/runtime/context_state_lcm/render_context.py:380–388` holds their inputs, but recovery at `403–416` is exclusive to the explicit-group branch. The fallback at `444–447` also excludes covered-host requeue when the failed host is the application host. The runtime owns the boundary between work affecting the rejected attachment and independent work. [Design, lines 165–186](AuthoredContainerMountDesign.md#candidate-membership).

Take the original P2-9 real Qt case and move the strict root-removal setter into the app body. Keep the pending effect-only descendant unchanged. Queue the removal and the descendant counter update from 0 to 1. In both setter orders the old window remains installed, but Transactional effect history stays `[0]` after the rejected flush and another flush. The same happens through the posted path. A later valid app update eventually runs the stale pending effect. With the root setter in a separately queued sibling, or in Direct Mode, `[0, 1]` is delivered during rejection handling.

After a reusable singleton placement rejection, allow installed covered descendants to attempt attachment-preserving recovery against the accepted graph and their admitted inputs. Use the existing attachment check to keep dependent changes with the failed candidate. Add the ancestor case in both orders and assert that the original window survives and the effect runs exactly once without a later setter. Preserve the dependent-exchange control.

**Architectural classification:** Continuation of P2-9. The explicit-group correction works. The singleton winner of ancestor coalescing still rolls back independently queued work with no recovery.

### [P2-12] Direct drops an unchanged advertised attachment because its advertisement object was recreated

Direct classifies survivors at `src/pyrolyze/runtime/direct.py:2141–2151`. When the proposed child is a mount advertisement, `_keeps_attachments()` at `2163–2175` requires it to be the identical Python object. A new object with the same key, selectors, flags, source slot, owners, and terminal anchor represents the same placement. Independent revisions must remain eligible after a failed route. [Design, lines 165–186 and 272–275](AuthoredContainerMountDesign.md#candidate-membership).

On a real Qt `QMainWindow`, route a live label through the authored panel’s exposed `body` mount onto a `CQScrollArea`. An ordinary sibling emits a `CQStatusBar` with `objectName` set from its state and declares a constant, unused native-local advertisement inside the status bar. Queue removal of the panel’s `body` exposure and the ordinary status update from `before` to `after` together. In both setter orders Direct correctly rejects the route and retains its label. The status bar retains `before`, and the sibling effect does not run, even after another flush and after restoring the valid route. Instrumentation showed that the advertisement objects differed by identity while all declaration and provenance fields matched. The status setter alone, the same source without the local advertisement, and Transactional Mode all applied `after`.

Compare placement and ownership facts for matching advertisements during recovery, including the fields excluded from ordinary dataclass equality. Preserve rejection for a genuine change of key, owner, selector, or anchor. Add the constant-advertisement case in both setter orders and assert that the status widget and routed label retain their identity, the property and effect apply once, and the invalid route remains rejected.

**Architectural classification:** New bounded implementation defect in the P2-9 recovery predicate. The explicit group and its recovery path run. The identity check misclassifies an unchanged placement.

## 2. Invariant analysis

- The original P1-5 path now applies a complete child set at the matched native window. The native root exchange through separate wrappers emitted no empty-root transition in either mode, with either source or setter order and with either empty-root setting. The focused Qt and Tk suites exercised opt-in empty-root handling and later window creation.
- Invalid startup through two ordinary wrappers failed before engine node creation on real Qt in both modes, with either empty-root setting. Each traced authored body executed once on valid startup. The paired fake-engine fixture also recorded zero writes and callbacks on invalid startup. Its Direct success control paired native mount delivery with subsequent unmount in the real Qt replay.
- The fake-engine recovery matrix passed for application and native hosts, both modes and orders, attachment-neutral work, and dependent changes. In the real Qt active-route rejection, an ordinary property-only sibling without the local advertisement applied once in both modes. Restoring the route reused the original routed label. P2-12 isolates the additional static advertisement as the variable.
- The original app-owned external-store exchange and the separately queued wrapper exchange preserved the valid first placement before rejecting a later overflow. The fake-engine capacity fixture likewise preserved the admitted pair after a late setter. P2-10 isolates the ordinary ancestor that owns the native host.
- The focused suites covered named and default routing, forwarding priority, routed caller state, Tk geometry rejection, and live Grip edits and preset replacement on both native hosts.

## 3. Risks and next action

The reproductions use deterministic, same-thread updates. Off-thread store interleavings and unexpected toolkit failures after a valid apply remain outside the reproduced findings.

Keep the pinned tuple pending implementation acceptance. Use the four reported sequences as the closure gates for corrections within Pyrolyze core.
