# Authored container mount implementation — STATE-AXIS REVIEW

**Review object:** Committed authored container mount implementation, round 4. `pyrolyze/dev-docs/AuthoredContainerMountDesign.md` at `87880049a596319bbe8b4227052e3b9a8f438d1f` is the accepted controlling design and retains its draft status. Implementation acceptance is pending.

**Baseline:** I inspected the pinned Git ranges and read the controlling documents at `HEAD`. The round 4 runtime changes are in `pyrolyze` after the evidence commit `7cad50812c180fd33a5485df1f6f93d0bf8cd19a`.

| Repository | Baseline | Reviewed revision |
| --- | --- | --- |
| Pyrolyze | `f565e7199b2f3878b6ca2450c74d509e4d0e61cd` | `87880049a596319bbe8b4227052e3b9a8f438d1f` |
| Pyrolyze Qt 6 | `677d1a569f27ecfc98720892349a0ac40a7b8621` | `ab1a870327d6d11b474c54d5529a31ac83210598` |
| Pyrolyze Tk | `f9f7779105f74a786213375e446875656d135ad4` | `59b078b7f8d2d9309490b2d38894cf2f7c0b963c` |
| Grip Pyrolyze | `dcce831e405a47e64a197e3793438287a38cbb89` | `c09765e1df7ae6ac168c51bbedd87c6000a20c57` |

**Date:** 12 December 2026, Australia/Sydney.

**Axis:** State. Candidate membership, admitted revisions, native publication order, resource lifetime, and recovery. Independent, adversarial, read-only. The other axis ran in parallel. This report relies on independent evidence. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P1 and two P2 findings block. Two are new architectural causes. The admitted-input finding remains open on the Transactional ancestor-owned path.

---

## 0. Evidence base

- Read the workspace and member instructions, the implementation brief, the accepted requirements and design, their acceptance checkpoints, the round 3 State report, and `pyrolyze/dev-docs/AuthoredContainerMountImplementation-RemPlan-3.md`. The controlling candidate and failure rules are in `pyrolyze/dev-docs/AuthoredContainerMountDesign.md:153–275`.
- Traced Direct selection, preparation, and apply in `pyrolyze/src/pyrolyze/runtime/direct.py:1963–2164,2300–2339,2583–2643,2944–3025,3222–3267,3453–3518,4023–4046`. Traced Transactional queue coverage, candidate completion, and store reads in `pyrolyze/src/pyrolyze/runtime/context_state_lcm/_support.py:728–774`, `render_context.py:314–437`, `render_completion.py:1121–1199,1696–1736`, and `subscription_binding.py:54–82,145–177`.
- Inspected the pinned Qt and Tk host changes for application admission, opt-in empty-root handling, and compatibility. Read Tk geometry planning and the Grip schema and native demo checks. Verified all four exact HEADs and empty porcelain status at entry and exit.
- Ran `python -B -m pytest -q -p no:cacheprovider` with bytecode writes disabled, Qt offscreen, and all four worktree source directories on `PYTHONPATH`. Pyrolyze passed **185** tests across authored mounts, Direct parity and failures, context graph, and windows. Qt passed **14** authored-container and declarative-window tests. Tk passed **10** authored-container and window tests. Grip passed **4** theme demo tests.
- Ran independent inline compiled-source probes on real Qt and replayed the capacity-two store case with the core fake engine. Most native probes drained the runtime and reconciled through its Qt root. I repeated the new failure sequences through Qt’s posted event path and used instrumentation that observed the actual attachment sync arguments without changing the implementation.

### Round 3 closure

I reran the original counterexamples as the replacement State reviewer.

| Original ID | Independent replay and result | Disposition |
| --- | --- | --- |
| P1-2 | Real Qt `app → wrapper → with panel` with an exposed `body` mount and a cleanup effect. Strict one-to-zero was rejected in both modes with the original widget and effect intact. A later valid update used the same widget and explicit close cleaned up once. The Qt and Tk opt-in event-loop tests passed. | **CLOSED** |
| P1-4 | The real Qt exchange between two separately queued application-root contributors installed the replacement in both modes and both setter orders. It ran the outgoing cleanup and incoming setup once each. The variant with an ordinary initial root also passed. Lone invalid removal and addition in the authored case both left the original window installed. | **CLOSED** |
| P2-7 | The original late-setter capacity test passed. I substituted a supported `ExternalStoreRef` in the capacity-two probe and confirmed that the admitted `panel, extra` pair survived the later overflow in both modes and both orders. A real Qt first-use role exchange with separately queued boundaries and an application-root exchange with a late store write also passed. A real Qt variant where the Transactional application boundary covers the queued subscriber still consumed the later revision during the first candidate. | **OPEN on the ancestor-owned path** |
| P2-8 | On the real Qt `QMainWindow`, an ordinary central component threw while its ordinary status sibling changed `objectName` from `before` to `after`. Both modes reported the body error, retained the root, and applied `after` in both orders. A control with planning disabled gave the same result. | **CLOSED** |

## Problem, requirement provenance, and scope

The operator requested ordered native roots for authored `with` calls, explicit public exposure and forwarding, fallback to the unique eligible native root, and continuity of logical caller state when a destination moves. A live request for a missing destination must fail while the accepted layout and resources remain installed. The implementation must serve both runtime modes and include a live opt-in Grip theme with one schema for Qt and Tk. The operator separately authorized `allow_empty_root` after a successful initial mount. It defaults to `False`. [Requirements](AuthoredContainerMountRequirements.md), [controlling design](AuthoredContainerMountDesign.md), [implementation brief](AuthoredContainerMountImplementation.md).

The findings concern three responsibilities of Pyrolyze core. Direct must apply the same complete attachment set it validated. Both modes must leave work outside a failed attachment eligible to complete. Transactional preparation must preserve the admitted store revision when an ancestor absorbs a pending subscriber. The observations are a retired Qt window on a legal exchange, a stranded effect on a rejected root change, and loss of a legal exchange when a later store revision reaches a covered subscriber too early.

The authorized editable components are Pyrolyze runtime, guides, and tests, Qt and Tk host integration and Tk geometry checks, and the Grip schema and demo. Round 4 modifies core only. Grip core, compiler and Lifecycle infrastructure, YIDL, other backends, workspace configuration, and release tooling are reference-only. The real Qt controls demonstrate that the existing host supplies the required constraints. Pyrolyze already has native sync deferral, pending-boundary coverage, store input capture, and failure retry machinery. Each proposed correction belongs in core. The evidence establishes no dependency upgrade, additional host-side verification, or release infrastructure prerequisite.

## 1. Findings

### [P1-5] Direct applies a transient invalid attachment set when the application boundary admits a first-use authored exchange

**Location and invariant.** `pyrolyze/src/pyrolyze/runtime/direct.py:2583–2643` projects through native children, while `_stage_mounted_call()` at `2300–2339` assigns a new prepared fiber the preparing component’s `parent_native`. The apply path at `3229–3237` selects deferred hosts using the prepared fiber’s parent. For an app-owned proposal that value can be `None` even when the authored call is placed inside an existing native widget. A sibling then synchronizes the host during recursive reconciliation, before the final child list is installed at `direct.py:3453–3518`. Design lines 197–223 and 261–275 require Direct to validate the complete set and apply the prepared attachments together.

**Reproduction and impact.** Mount an app that owns a `CQMainWindow`. Initially the app emits a status bar and menu directly. An ordinary stateful sibling emits the central label. Change the app’s local state to replace its direct emissions with a first-use `with` invocation that emits the new central label and menu. In the same pending batch, change the sibling’s local state to emit the replacement status bar. The expected final layout has one central label, one status bar, and one menu. Direct retires the root in both setter orders. The prepared authored fiber had no `parent_native`, and the native sync received the accepted status bar and menu plus the new sibling status bar. Qt reported `status_bar` exceeding `max_children=1`. The posted path closed the root and deleted the original `QMainWindow`.

Transactional Mode applied the legal pair on the original window. In Direct, an otherwise identical exchange with a separately queued wrapper owning the authored conditional also applied. A lone app update was rejected during preparation without a native sync. The failing case used local state only.

**Required correction and closure test.** Carry the effective native host from the prepared projection into Direct application and use the existing deferral through publication of that host’s complete child list. Rerun the app-owned exchange on real Qt in both orders. Assert the original window remains live, native synchronization receives the complete valid roles, and a follow-up update works. Keep the lone invalid update and separately queued wrapper as controls.

**Architectural classification:** New. Validation sees the complete proposal. Application selects the synchronization boundary from a different source of host identity and exposes an intermediate list. This is distinct from round 3’s missing application-root candidate.

### [P2-7] Transactional preparation skips admitted store inputs when an ancestor covers the subscriber

**Location and invariant.** Transactional queue admission collapses a pending descendant under a pending ancestor at `pyrolyze/src/pyrolyze/runtime/context_state_lcm/_support.py:728–766`. `render_context.py:314–383` takes the covered boundaries but runs a singleton without `hold_render_state()` when `shared_host` is false. `subscription_binding.py:54–82,161–177` can then advance and read the external revision inside the render. Design lines 165–186 require work arriving during preparation to remain eligible for a later pass.

**Reproduction and impact.** Mount a real Qt `QMainWindow` with the central label supplied by an ordinary component reading `use_grip(ExternalStoreRef)`. The application boundary initially supplies the status bar and menu. Queue the store change that makes the ordinary component emit a status bar, and queue an app update that introduces a first-use authored component supplying the central label and menu. During that first-use preparation, publish a later store value that requests a central label again. With the late notification disabled, the legal exchange applies in both setter orders. With it enabled, Transactional Mode retains the original window and original roles in both orders. Instrumentation showed the app attempt entered without input capture and the subscriber read the later value at revision 2. It rejected the two-central-label set before the valid revision-1 exchange ever published. The posted Qt path reproduced the rejection. The separately queued wrapper control published the valid pair and then rejected the later overflow.

**Required correction and closure test.** Apply admitted-input capture at the actual candidate boundary when an ancestor absorbs pending descendants. Use the existing accepted-graph and subscription mechanisms. Test both store/setter orders with a dirty owning ancestor, prove that the first pair publishes on the original window, and verify that the later invalid pair preserves that published result. Keep the separately queued and application-root late-store tests.

**Architectural classification:** Previously reported and narrowed. Explicit groups now hold admitted subscription inputs. The scheduler’s covered-descendant representation still bypasses that boundary.

### [P2-9] An invalid application attachment consumes an unrelated effect-only revision

**Location and invariant.** Direct groups every eligible co-pending parentless component under the application placement at `pyrolyze/src/pyrolyze/runtime/direct.py:1963–2019`, then discards all staged participants on placement failure at `2072–2130`. Transactional Mode treats a shared `None` native host as related at `pyrolyze/src/pyrolyze/runtime/context_state_lcm/render_context.py:336–362` and records all members as attempted after the resulting `AuthoredMountError` at `397–414`. Design lines 165–186 and 272–275 limit failure to participating work and preserve independent attempts.

**Reproduction and impact.** Mount a strict real Qt app with two ordinary component calls. One wraps the only authored widget with a public `body` mount. The other owns a counter and an effect that records the counter, and emits no native UI. Queue removal of the authored widget and a counter change from 0 to 1. In both modes and both setter orders, the root change is correctly rejected and the window survives. The effect history stays `[0]` after the failed flush, a second flush, and a later valid update to the authored widget. The counter setter alone produces `[0, 1]`. Qt’s posted path showed the same loss. The independent component contributes no root, route, or attachment in either render.

**Required correction and closure test.** Keep speculative discovery of potential root contributors, then narrow the failed candidate to work that affects the invalid attachment. Keep proven independent work eligible at its original revision. Test a rejected strict root removal with an effect-only sibling in both orders and modes. Require the original window to remain installed and the independent effect to run exactly once without another setter call.

**Architectural classification:** New. This is an application-placement membership and rejection-scope failure. Round 3’s ordinary body-error case now recovers through its body-error path. Here a placement error still consumes work with no placement contribution.

## 2. Invariant analysis

- Strict removal of an accepted exposed root preserved the original Qt widget and effect. A legal exchange between separately queued root contributors applied in both orders. Explicit close and the Qt and Tk opt-in empty-root lifecycle passed.
- The combined real Qt application-root and late-store probe accepted the replacement, rejected the later two-root proposal, and delivered the independently queued effect in both modes and both orders. The P2-9 case changes the timing so that the independent effect and the invalid placement are pending in the same candidate.
- Ordinary central-component failure allowed the ordinary status update on both a planning-enabled Qt host and a host with planning disabled. I also simulated the older module’s absence at the pinned Qt and Tk host entry points. In both runtimes and hosts, a stateful ordinary label mounted, updated, and closed with the option omitted and with explicit `False`. The opt-in returned the expected capability error. This exercised host fallback using the pinned runtime.
- The focused suites exercised retained and forwarded routes, selector precedence, split caller output, native host moves, mixed Tk geometry rejection and recovery, and live Grip edits and preset replacement. The new failures involve the application-owned preparation or failure boundary, despite those passing cases.

## 3. Risks and next action

The evidence establishes deterministic failures through real Qt entry points and ordinary runtime scheduling. It covers representative native lifecycle and routing transitions. Off-thread store races and arbitrary toolkit failures after native apply remain outside the reproduced findings.

Escalate the two new architectural causes and the open admitted-input failure for the operator’s redesign-or-accept decision under the reopened review gate. The pinned tuple remains pending implementation acceptance.
