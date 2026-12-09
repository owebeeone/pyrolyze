# Direct Mode Implementation — CODE-AXIS REVIEW, ROUND 2 (RE-VERDICT)

**Review object:** the Direct Mode implementation, as remediated:
- **Committed bases:** pyrolyze 7424f35, pyrolyze-qt6 8fec5ce, pyrolyze-tk fdb274f and pyrolyze-dearpygui 00a573e.
- **On top of the bases:** one uncommitted remediation patch (`$S2/patches/*.diff`, plus the new files listed in `$S2/patches/pyrolyze.untracked.txt`).
- **Reviewed as:** the frozen snapshot `S2=<scratchpad>/review-snapshot-r2`.
- **Round 1:** reviewed pyrolyze 7ccce3b, qt6 e59f9b8, tk fdb274f and dpg 00a573e; filed as `pyrolyze/dev-docs/DirectModeImpl-ReviewCode.md`.

**Baseline:**
- **Integrity:** the MANIFEST check prescribed by the coordinator printed nothing (rc=0) both at the start and at the end of the review.
- **How sources were read:**
  - Snapshot sources from `$S2` only.
  - The operator commits through `git diff 7ccce3b 7424f35` (pyrolyze) and `git diff e59f9b8 8fec5ce` (qt6) on the live repos (committed history only).
  - The patch from `$S2/patches/*.diff`.
- **How code was run:**
  - `PYTHONPATH=$S2/pyrolyze/src:$S2/pyrolyze-qt6/src:$S2/pyrolyze-tk/src:$S2/pyrolyze-dearpygui/src`, with the same interpreter as round 1, from inside `$S2` directories.
  - Imports were confirmed to resolve under `$S2` (for example the `direct.py` paths in the tracebacks and `pyrolyze_dearpygui.__file__` in `r3`).
  - Scripts are in `<scratchpad>/review-code/` (`env2.sh`, `r1`–`r15`, `r4b.py`).

**Date:** 2026-12-09
**Axis:** Code — architecture, interfaces, call graphs, compatibility. Independent, adversarial, read-only. Nothing here relies on the other axis's report. The merged remediation plan (`DirectModeImpl-RemPlan.md`) was used as a legitimate input this round.

**Verdict: GO** — 0 P0, 0 P1, 0 P2 open. 3 P3 remain open; they are deferred as non-blocking in the RemPlan and none blocks. No new P0–P2 was found.

---

## Prior-finding closure table

"Verified" means my **original** round-1 reproduction was re-run unchanged on `$S2`. (`r4` stops at case (b), which now raises by design. Cases (a) and (c) were re-run in `r4b.py`, which executes the same scenario code.)

| ID | Disposition claimed | Verified on corrected tree | Status |
|---|---|---|---|
| P2-1 | R1: errors classified by origin (`_NativeFault`); only native faults retire; all errors reported | `r4b` (a): `flush raised: RuntimeError effect fails at 1`, `closed=False retired_on_fault=False`, next update `n=2`. `r10` order a,b: retired, native error raised; A was never rendered, so nothing is lost. Order b,a: `ExceptionGroup (ValueError('A body error'), RuntimeError('native setter fault'))`, `retired_on_fault= True`. Order-independent now. | Closed |
| P2-2 | R2: each child component is an isolation boundary; structural ownership | `r2`: `after n=1: P:1 ['new:1', 'child:0', 'tail:1']`, error still raised, `created-not-attached-not-disposed: []`, orphans after recovery and after unmount: `[]` | Closed |
| P2-3 | R3: a failed mount releases everything and closes the context | `r1`: `disposed: ['A', 'P']`, `on_unmount log: [('unmount', 'A')]`, `event_nodes left: 0`. `r11`: `closed= True root_mounted live= False` (the script's later `.mountable` access fails because no zombie root remains) | Closed |
| P2-4 | R11: `mount()` guard | `r4` (b): `RuntimeError: DirectRenderContext is closed; create a new DirectRenderContext to mount again`. `r4b` (c): `second mount raised: DirectRenderContext is already mounted; it holds a single root`, `first disposed: True` | Closed |
| P2-5 | R6: dirt that arrives during render survives the commit | `r12`: Direct `n=5 seen=5`, Transactional `n=5 seen=5` | Closed |
| P2-6 | R12: descendant fibers kept across a container remount; only natives re-created | `r8`: Direct `('panel','b',[('c1:5','a',[])])` = Transactional | Closed |
| P2-7 | R13: provider changes mark the reading hook slots dirty | `r7`: Direct `['top:dark','in-container:dark','in-loop-a:dark']` = Transactional | Closed |
| P2-8 | R14: slot-locals lineage token | `r9`: Direct `after STALE setter(42): n=0` = Transactional | Closed |
| P2-9 | R15: Transactional diagnostic for authored containers | `r6`: Direct raises `RuntimeError: native container helpers must emit exactly one root UIElement` (the same text as Transactional) | Closed |
| P2-10 | R10: `DpgRoot` thread-aware queue; no re-post from inside a posted callback | `r3`: Direct `{'ok': True}`, Transactional `{'ok': True}`. The new test `test_dearpygui_off_thread_setter_is_applied_on_the_render_thread_*` asserts the update is applied only after the render-thread drain (`Win 0` → `run_frame_callbacks()` → `Win 1`) | Closed |
| P3-1 | Deferred (RemPlan non-blocking): `current_generation_id` missing | `grep current_generation_id direct.py`: no match | Open (P3, accepted deferral) |
| P3-2 | Deferred: no trace records | `grep emit_trace\|trace_enabled direct.py`: no match | Open (P3, accepted deferral) |
| P3-3 | Deferred: no test pins the `RETAIN_EFFECTIVE` skip | `mountable_engine.py` `_apply_mount_methods` skip unchanged; no new pinning test in the patch | Open (P3, accepted deferral) |

## Changed-range analysis

### Operator commits (now part of the base)

**pyrolyze 7424f35, "Fix direct mode update bug":**
- `MountableEngine.reassert_value_props` (shared, so Transactional is affected too) now skips effective props that the node's `element.props` does not declare (or declares as `MISSING`).
- `DirectRenderContext._node_has_value_props` applies the same filter.
- Effect: value props that the author never passed, or stopped passing, are no longer forced back onto the widget.
- This is scoped to the controlled-widget contract (DirectModeDesign §4.6). The Transactional suite passes (1267 passed, 6 skipped). No regression is demonstrated.

**pyrolyze-qt6 8fec5ce:**
- `mount_root(..., host=None)` lets the caller pass a host, matching DearPyGui's existing `host=`.
- The store is built once for both branches.
- `root.close()` closes a caller-supplied host, as it already does for DearPyGui. This ownership is consistent across backends.
- The Transactional branch is behaviorally unchanged apart from this option.

### Remediation patch

**`direct.py` (the bulk of the 1709-line pyrolyze diff):**
- **Failure model (R1):**
  - `_AttemptResourceLog` now only collects errors (`body_errors`, `effect_errors`, `teardown_errors`).
  - The new `_NativeFault` wraps every error from a `direct_*` engine call, `engine.unmount`, `_sync_native_parent`, `reassert_value_props` and `on_root_replaced`.
  - `run_pending_invalidations` treats any other non-body error that escapes the render pass as a fault.
  - The context gains `on_retired` / `set_on_retired`, which Qt, Tk and DearPyGui all register, plus public `retired` and `retired_on_fault` properties.
- **Resource ownership (R3):** log-based rollback was replaced with structural ownership. A node or fiber is committed only when its owner publishes it into `child_fibers`. `_mount_emitted_item`, `_reconcile_children`, `_discard_children`, `_release_fiber` and `_live_native_roots` release unpublished work exactly once, using `engine.direct_is_live`.
- **Per-child isolation (R2/R4):** `_update_child_component` and `_mount_child` provide it.
- **Per-render dirt snapshot (R6):** `_RenderAttemptFrame.dirty_slots`; the fiber is re-scheduled if dirt remains after the commit.
- **Re-read of new subscriptions after commit (R7).**
- **Container remount (R12):** `_recreate_natives` re-creates natives under the new container. A Tk `master` that was implied by the old parent is dropped so the new parent implies it again.
- **Providers (R13):** `_mark_provider_subscribers`.
- **Stale setters (R14):** lineage token `_LOCALS_LINEAGE`.
- **Authored containers (R15):** the Transactional diagnostic, raised inside the body's `try`, so it is isolated as a body error.
- **State P3-4:** `_NativeFiber.depth` gives parent-first flush order under native owners.

**`mountable_engine.py` (drafter-disclosed deviation):**
- `direct_collect_lifecycle_errors(errors)` points the existing `_handler_errors` collector at a list the caller owns, so `on_mount`/`on_unmount` handler errors become effect errors rather than native faults.
- `direct_is_live(node)` returns `_event_nodes.get(id(node.mountable)) is node`.
- I checked that `_replace_node_mountable` re-binds `_event_nodes[id(node.mountable)] = node` (line 748), so a remounted node stays live and is not leaked.
- Both methods are Direct-only additions; no Transactional path calls them.
- They are necessary for R1/R3 and stay within the authorized component.

**Backends:**
- Qt, Tk and DearPyGui now call `context.set_on_retired(root.close)`.
- Tk `_poll` reschedules in `finally`, and `drain` survives errors (R9, from the other axis).
- **DearPyGui (R10, disclosed deviation):** `NativeDearPyGuiHost.run` now runs its own `render_dearpygui_frame` loop with `frame_callbacks`, and `DpgRoot` marshals off-thread flushes in Transactional Mode too.
  - This changes the contract: a caller that drives its own `dpg.start_dearpygui()` loop, instead of `host.run()` or `host.run_frame_callbacks()`, will never see off-thread updates.
  - `DpgRoot` and DearPyGui `mount_root` are themselves new inside the reviewed object, so no released behavior regresses. The previous synchronous run off the render thread was unsafe in both modes.
  - The in-repo examples that use `mount_root` call `host.run()`. Within scope; no finding.

**Drafter-disclosed residual risks, judged:**
- **Double release when a native error lands partway through removing old children:** mitigated. `_live_native_roots` skips nodes that `direct_is_live` reports released, and fiber teardown is idempotent (cleanups are cleared before they run). Not reproduced. Hypothesis only.
- **R7 re-read loop for a store whose identity and value change on every read:** a pathological store contract. Not a defect of this object.
- **AppKit does not register `on_retired`:** AppKit is reference-only and outside scope.

**Adversarial probes on the changed range:**
- `r14`: an unconditional set-state during render loops within one flush in both modes (100000 renders each). This is parity, so R6 introduced no regression.
- `r5`: a slotted helper reading an override via `.get()` stays stale in both modes. Parity is unchanged.
- `r15`: a DearPyGui container kind swap with a child deletes the re-created items in both modes. This is the pre-existing tag-memo defect from round 1's follow-up. It is now also reachable through container remount with children in both modes, with identical output.

**New architectural root cause?** None that is a defect. The remediation does introduce a new architectural mechanism, labelled as such: a **failure-classification and resource-ownership model**. It replaces log-based rollback with structural ownership plus an origin-typed `_NativeFault`. It is the remedy, and it is consistent with DirectModeDesign §4.7.

**Is a fresh reviewer needed?** The failure, teardown and remount call graphs of `direct.py` were substantially rewritten (about 1100 changed lines), so the call graph I reviewed in round 1 no longer exists in those areas. I reviewed the new graph directly this round, with re-run and new reproductions and the new tests. A fresh peer-blind reviewer of the failure-handling graph would add independent assurance and is recommended if the process wants it, but my verdict does not depend on one.

**Test and suite evidence on `$S2` (matches the lane owner and drafter):**
- Direct Mode tests:
  - pyrolyze: 25 passed (`test_direct_mode.py`, `test_direct_mode_failures.py`, `test_direct_mode_parity.py`).
  - qt6: 6 passed.
  - tk: 5 passed.
  - dearpygui: 6 passed.
- Full suites (logs `review-code/suite2_*.log`), all rc=0:
  - pyrolyze: 1267 passed, 6 skipped.
  - qt6: 465 passed.
  - tk: 67 passed, 1 skipped, 1 xfailed.
  - dearpygui: 47 passed, 14 skipped.
- New tests cover every closure scenario named in the RemPlan. Paired-mode tests are in `test_direct_mode_parity.py`. Qt has `test_qt_direct_layout_direction_flip_keeps_child_state` and `test_qt_direct_native_fault_closes_the_root`; Tk and DearPyGui have native-fault closure tests.
- A Tk-specific remount test that exercises the `master` re-implication in `_recreate_natives` is absent. I verified that logic by reading the code. It is a minor coverage gap, recorded under P3-3's test-adequacy theme rather than as a new finding.

## 0. Evidence base

Covered by the closure table and the changed-range analysis above. Every claim traces to a re-run reproduction in `review-code/`, a suite log `suite2_*.log`, or a cited line in `$S2`:
- `direct.py` `_NativeFault`, `run_pending_invalidations`, `_recreate_natives`, `_live_native_roots`.
- `mountable_engine.py:225-248` and `:720-757`.
- `pyrolyze-dearpygui/native_host.py` `DpgRoot.post_flush` / `drain`.

## Problem, requirement provenance, and scope

- **Requested outcome (unchanged):** an opt-in, process-wide Direct Mode on the same lowering, supporting Qt, Tk and DearPyGui, preserving authored-source behavior, with Transactional Mode as the unregressed default.
- **Every patch hunk traces to a RemPlan disposition (R1–R15)** or to the disclosed fold-in of State P3-4 (fiber depth, which falls out of R2's ownership change).
- **Changes that also reach Transactional Mode:**
  - DearPyGui `DpgRoot` marshalling and the `run()` loop: necessary for R10; `DpgRoot` is new in the object.
  - `reassert_value_props` declared-prop filter (operator commit 7424f35): within the controlled-widget contract.
  - Qt `host=` (operator commit 8fec5ce): option parity with DearPyGui.
- No Transactional suite regresses.
- The two new `MountableEngine` methods are Direct-only seams in an authorized component.
- No unauthorized expansion or unsupported prerequisite was found.
- **Out-of-scope follow-up, carried from round 1 (not blocking):** DearPyGui `allocate_tag` memoizes `slot_id → tag` in `host.py` and `live_host.py` and never releases it. A replacement created at the same slot reuses the old tag, and the old item's deferred deletion then removes it.
  - Evidence: `r13` (leaf kind swap) and `r15` (container kind swap with a child: `deletes: [3, 2]`, `after: []`). Identical in both modes.
  - Impact: kind swaps lose widgets on DearPyGui.
  - Suggested fix: release or rebind the memo entry in `delete_item`, and allocate fresh tags for replacements.
  - Status: confirmed pre-existing defect. It does not block Direct Mode delivery.

## 1. Findings

No new P0, P1 or P2. Open P3 findings carried from round 1, deferred as non-blocking by the RemPlan:

### [P3-1] `current_generation_id()` missing on the Direct slot runtime context

Unchanged since round 1 (`direct.py` `_DirectSlotContext`). It is documented in Runtime_Modes "Known issues". Required correction and test as in round 1.

### [P3-2] `direct.py` emits no trace records

Unchanged since round 1. Required correction and test as in round 1.

### [P3-3] Test-adequacy gaps on shared and backend paths

- No test pins the `RETAIN_EFFECTIVE` skip in `_apply_mount_methods` (`mountable_engine.py` `_apply_mount_methods`). Unchanged since round 1.
- New this round: R12's Tk path (dropping and re-implying `master` in `_recreate_natives`) has no Tk remount test; only Qt is tested.
- Correction: add both tests.

## 2. Invariant analysis

- **Failure semantics (DirectModeDesign §4.7):**
  - Body errors are isolated per component and keep the old UI.
  - Effect and lifecycle-handler errors never retire the root.
  - Native faults retire the root regardless of order and report every collected error.
  - A failed mount releases everything and closes the context.
  - Verified by `r2`, `r4b`, `r10`, `r1` and `r11`.
- **Resource ownership:** each native node is released exactly once. Ownership is structural (published means owned), and liveness is checked with `direct_is_live`, which stays correct across remount because of the re-bind at `mountable_engine.py:748`.
- **Hook identity and dirty semantics:**
  - Dirt that arrives during render is preserved (`r12`).
  - Retired slot instances are inert (`r9`).
  - Provider reads inside retained scopes are invalidated (`r7`).
  - Descendant state survives a container remount (`r8`).
  - All paired with Transactional and identical.
- **Lifecycle pairs:** `mount` refuses a closed or already-mounted context (`r4`/`r4b`). Hosts close on fault retirement through `on_retired` (backend tests).
- **Thread marshalling:**
  - Qt, Tk and DearPyGui all marshal to the render thread (`r3` plus the DearPyGui tests).
  - `post_if_off_render_thread` no longer re-posts from inside a posted callback.
- **Transactional non-regression:** all four full suites pass.

## 3. Risks and next action

- **Verdict GO.** The remaining P3-1, P3-2 and P3-3 are bounded follow-ups.
- **Residual risks (disclosed; hypotheses, not defects):**
  - Double release on a mid-removal native error. Mitigated by the liveness check.
  - Re-read loop for a pathological store.
  - AppKit has no `on_retired` registration (outside scope).
- **Recommended, not required:** given the size of the rewrite of the failure and teardown call graph, an optional fresh peer-blind pass over `direct.py`'s failure handling.
- **Separately:** schedule the DearPyGui tag-memo follow-up (`r13`/`r15`). It affects both modes.
