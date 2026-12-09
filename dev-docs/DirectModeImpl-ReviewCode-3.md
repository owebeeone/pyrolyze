# Direct Mode Implementation — CODE-AXIS REVIEW, ROUND 3 (FRESH REVIEWER)

**Review object:** the Direct Mode implementation at bases pyrolyze 7424f35, pyrolyze-qt6 8fec5ce, pyrolyze-tk fdb274f and pyrolyze-dearpygui 00a573e, plus the uncommitted remediation patch. It was reviewed from the frozen snapshot `review-snapshot-r3`.

**Baseline:**
- **Integrity check:** the MANIFEST check prescribed by the coordinator printed nothing (rc=0) at the start and again at the end of the review.
- **How sources were read:**
  - Snapshot sources were read only from `S3=<scratchpad>/review-snapshot-r3`.
  - Committed history was read only with read-only `git show` / `git diff` on the live repos: `fa55b4e..7424f35`, `7a71971..8fec5ce`, `e2ff461..fdb274f` and `ee8b607..00a573e`.
- **How code was run:**
  - Interpreter: `<workspace>/pyrolyze/.venv/bin/python`.
  - `PYTHONPATH=$S3/pyrolyze/src:$S3/pyrolyze-qt6/src:$S3/pyrolyze-tk/src:$S3/pyrolyze-dearpygui/src`, plus the scratch directory, with `QT_QPA_PLATFORM=offscreen` and `-p no:cacheprovider`.
  - Imports were confirmed to resolve under `$S3` (all four package `__file__` paths and `runtime/direct.py`).
- **Scratch scripts:** `<scratchpad>/review-code-r3/`. This holds `env3.sh`, `paired.py` (paired-mode runner that reuses the canonical `_HARNESS` and `FAKE_ENGINE_PREAMBLE`), `fake3.py`, `p1`–`p5`, `a1`–`a4`, and the suite and mutation logs.
- **Prior reproductions:** re-run from `<scratchpad>/review-code/`.

**Date:** 2026-12-09
**Axis:** Code. Fresh, independent, adversarial, read-only reviewer replacing the round-1/2 Code reviewer. Filed verbatim by the lane owner.

**Verdict: NO-GO** — 0 P0, 0 P1, 2 P2 open (both new this round; neither is a new architectural root cause), and 6 P3 open (P3-1, P3-2 and the `RETAIN_EFFECTIVE` part of P3-3 carried over; P3-4, P3-5 and P3-6 new). I pre-commit to GO on a revision that resolves P2-1 and P2-2 as specified.

---

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
|---|---|---|---|
| P2-1 (R1) | Errors classified by origin | `r10_mixed_fault`: both invalidation orders raise the native fault, with `retired_on_fault=True`. `r4b`: an effect error leaves `closed=False retired_on_fault=False` and the next update renders `n=2`. | Closed, no regression |
| P2-2 (R2) | Per-child isolation | `r2`: `P:1 ['new:1','child:0','tail:1']`, no orphans, recovers to `child:2` | Closed |
| P2-3 (R3) | Failed mount releases all | `r1`: `disposed ['A','P']`, `event_nodes left: 0`. `r11`: `closed=True`, no root left. | Closed |
| P2-4 (R11) | `mount()` guard | `r4b`: second mount raises "already mounted" | Closed |
| P2-5 (R6) | Dirt during render survives | `r12`: Direct `n=5 seen=5` = Transactional. (But see new P2-1: R6's same-flush re-render exposes a lost-effect defect.) | Closed (as stated) |
| P2-6 (R12) | Fibers kept across remount | `r8`: Direct = Transactional (`c1:5` survives). `p3_authored_remount` (three remounts with keyed rows, reorder and drop) is SAME across modes. | Closed |
| P2-7 (R13) | Provider slot marking | `r7`: `in-container:dark` in both modes | Closed |
| P2-8 (R14) | Lineage token | `r9`: stale setter leaves `n=0` in both modes | Closed |
| P2-9 (R15) | Container diagnostic | `r6`: the same `RuntimeError` text in both modes | Closed |
| P2-10 (R10) | DearPyGui queue | `r3` with `PYROLYZE_RUNTIME_MODE=direct`: `{'ok': True}`. DearPyGui tests pass. | Closed |
| P3-1 | Deferred | `current_generation_id` is absent from `direct.py`, but is present on the `SlotRuntimeContext` protocol (`context_state_lcm/_support.py:163`). It is documented in Runtime_Modes "Known issues". | **Open (P3, accepted deferral)** |
| P3-2 | Deferred | No `emit_trace`/`trace` use in `direct.py`. Documented in the Runtime_Modes table ("No trace records yet"). | **Open (P3, accepted deferral)** |
| P3-3 (Tk part) | "Adding the Tk remount test is cheap" | `pyrolyze-tk/tests/test_direct_mode_tk.py:325` asserts `new_label.master is new_inner` after a forced container remount, with child state kept (`n:5` → `n:6`). Passes. | Closed |
| P3-3 (`RETAIN_EFFECTIVE` part) | Deferred | **Mutation test:** I deleted the skip at `mountable_engine.py:872-873` in a scratch copy (`review-code-r3/mut`). All four full suites still pass (1269/6s, 465, 68/1s/1x, 47/14s; `mut_retain.log`). No test pins the shared-engine behavior. | **Open (P3)** |

## Changed-range analysis

- **Committed range `fa55b4e..7424f35` (pyrolyze):**
  - Adds `runtime/direct.py`, `runtime/mode.py`, the exports, the `MountableEngine` `direct_*` seam and `lazy_library.DirectWidgetDescriptor`.
  - The `reassert_value_props` declared-prop filter is shared code. Within §4.6, it is pinned by the R17 test.
- **Committed range in pyrolyze-qt6:** `host=`, batched disposal (`_dispose_qt_batch`, `_dispose_node_subtree` override) and the `box_layout` `addLayout` fix. All of these are Transactional-visible, and the full Qt suite passes.
- **Committed range in pyrolyze-tk:** `TkRoot` and `mount_root`, both new in the object.
- **Committed range in pyrolyze-dearpygui:** `DpgRoot`, `mount_root`, the engine scopes, `host.close()` now unmounting, and `run()` now running a manual frame loop with `frame_callbacks`.
  - At base `ee8b607`, `run()` was `dpg.start_dearpygui()`. The new loop is equivalent for existing `host.run()` callers.
  - `DpgRoot` and `mount_root` are new, so no released `mount_root` behavior regresses. The undocumented frame-loop requirement is P3-5.
- **Patch, R16 (`direct.py` `_unmount_child_fiber`, :2716-2745):** each dropped child's live roots are removed from the parent's `child_nodes` before release. The release is wrapped as `_NativeFault`; cleanups count as effect errors.
- **Patch, R17 (`_recreate_natives`, :2578-2630):** re-creates from the effective props, then narrows `element.props` to the props the author declared, plus an implied `master`. Pinned by `test_container_remount_keeps_omitted_value_props_undeclared`.
- **Patch, backends:** `set_on_retired(root.close)` in all three backends; Tk `_poll` `finally` / `drain` reporting. The new Tk remount test is also in the patch.
- **Patch, docs:** user-doc edits that remove known issues now fixed.

**`_NativeFault` wrapping audit.** Every engine call in `direct.py` was enumerated (`grep self.engine.`):

| Engine call | Location in `direct.py` |
|---|---|
| `direct_create_node` | :2432, :2597 |
| `direct_fire_on_mount` | :2467, :2626 |
| `direct_patch_props` | :2513 |
| `direct_remount_node` | :2545 |
| `direct_sync_children` | :2683 |
| `reassert_value_props` | :2705 |
| `unmount` | :2743, :2752 (collected as teardown) |

- All of these, and `on_root_replaced` (:2089, :2540), are wrapped.
- Non-wrapped engine calls:
  - `direct_would_remount`: read-only, in the body, so a body error is the correct class.
  - `_resolve_mount_point_for_create`: swallows its own errors, and a later sync surfaces them.
  - `_is_value_prop`: type metadata only.
- **Catch-all.** `run_pending_invalidations` treats any other escaping `Exception` as a fault (:1738-1742).
  - I looked for non-native escapes: commit callbacks are collected, comparisons use guarded `values_equal` (`_equality.py`), and body errors are wrapped per child.
  - I found none.

**Transactional non-regression:** the full suites pass on `$S3` (`suite_*.log`, all rc=0).

| Repo | Result |
|---|---|
| pyrolyze | 1269 passed, 6 skipped |
| pyrolyze-qt6 | 465 passed |
| pyrolyze-tk | 68 passed, 1 skipped, 1 xfailed |
| pyrolyze-dearpygui | 47 passed, 14 skipped |

Direct Mode test files: 27, 6, 6 and 6 passed (`dm_*.log`).

## 0. Evidence base

**Paired-mode runs.** These use `paired.py`: one subprocess per mode, the canonical `_HARNESS`, the fake engine in Direct and `committed_ui()` in Transactional.

| Script | Scenario | Result |
|---|---|---|
| `p1` | Body-error retry through the parent | SAME |
| `p2` | Body-error retry through retained statements | SAME |
| `p3` | Authored-container remount with keyed rows, reorder and drop, three remounts | SAME |
| `p4` | Effect when the component re-renders in the same flush | **DIFFER** |
| `p5` | `use_mount` on a new child that sets state during its first render | **DIFFER** |

**Fault-path runs (fake engine):**
- `a1`/`a2`: remount faults, both modes.
- `a4`: DearPyGui `mount_root` with a recording host, both modes.
- `a3`: Qt `mount_root` with an invalid environment value.

**Mutation run:** `mut_retain.log` (`RETAIN_EFFECTIVE` skip removed; all suites still pass).

**Prior reproductions re-run on `$S3`:** `r1`, `r2`, `r3`, `r4b`, `r5`, `r6`–`r13` (output summarised in the closure table).

**Cited code:**
- `direct.py`: :1613-1757, :1827-2093, :2113-2630, :2716-2845, :838-864.
- `mountable_engine.py`: :219-453, :700-757, :1661-1682, :859-878.
- The three backends' `native_host.py`.

## Problem, requirement provenance, and scope

- **Requested outcome:**
  - An opt-in, process-wide Direct Mode on the same lowering and cache, supporting Qt, Tk and DearPyGui.
  - It preserves authored-source behavior, and the Transactional default does not regress.
  - Its promised failure model: body errors keep the old UI; effect errors leave the root usable; native faults retire the root and release each resource exactly once.
- **Patch traceability:** every patch hunk traces to R16, R17 or the Code P3-3 Tk-test note in RemPlan-2.
  - No unauthorized expansion was found.
  - No unsupported prerequisite blocks delivery.
  - The new `MountableEngine` methods (`direct_collect_lifecycle_errors`, `direct_is_live`) are Direct-only seams in an authorized component.
- **Transactional-visible shared changes:** Qt batched disposal, `box_layout`, `reassert_value_props`, and the DearPyGui `close()` / `run()` / `DpgRoot`.
  - All sit in authorized components, and the suites pass.
  - The DearPyGui frame-loop contract is in scope as interface shape (P3-5).
- **Both P2 findings are failures of the requested outcome itself:** authored-source parity, and release exactly once on a native fault. Neither is an expansion.

## 1. Findings

### [P2-1] An effect whose deps changed is never run (and its cleanup never runs) when the component renders again in the same flush

- **Location:** `pyrolyze/src/pyrolyze/runtime/direct.py:848-859` (`_DirectSlotExpr._eval_general_slot_call`, `UseEffectRequest` branch):
  ```python
  needs_run = (result.deps is None or old_eff.deps is None or values_changed(old_eff.deps, result.deps))
  eff_entry = _EffectEntry(..., cleanup=old_eff.cleanup, needs_run=needs_run)
  ```
- **Root cause:**
  - `needs_run` is computed against the previous entry's deps. It ignores whether that entry has actually run (`old_eff.needs_run`).
  - Effects run once, after the whole flush (`_run_pending_effects`, :2822).
  - A fiber that renders twice within one flush therefore overwrites entry 1 (`deps=B`, `needs_run=True`) with entry 2 (`deps=B`, `needs_run=False`). The effect for B never runs, and the cleanup for A never runs.
- **Triggers:** any same-flush re-render.
  - R6 re-scheduling after set-state during render (:2036-2038).
  - The R7 store re-read (:1948-1961).
  - A new child that derives state on its first render.
  - R6 made this path routine, so this is a defect exposed by the remediation.
- **Violated invariants:**
  - Authored-source parity (Runtime_Modes: "Hook identity ... behave the same in both modes").
  - DirectModeDesign §3.1 (2): effects run after patching "inside the flush". They must still run.
- **Reproduction:** `review-code-r3/p4_effect_lost_on_rerender.py` (derived state plus `use_effect(..., deps=(n,))`):
  - Transactional, `set_n(1)`: `["cleanup n=0", "eff n=1"]`.
  - Direct, `set_n(1)`: `[]`. The same holds for `set_n(2)`.
- **Second reproduction:** `p5_mount_effect_lost.py`, a `use_mount` in a new child that sets state during its first render.
  - Transactional: `["kid mounted"]`, then `["kid unmounted"]`.
  - Direct: `[]` and `[]`. The mount effect and its cleanup are both lost.
- **Impact:** subscriptions and timers that should be set up in effects are silently never established or torn down. Data shown by effects goes stale. There is no error.
- **Required correction:** carry pending work forward. Use `needs_run = old_eff.needs_run or <deps changed>`, or compare against the deps of the last run instead of the last render. Keep cleanup ownership single.
- **Closure test:** add `p4` and `p5` as paired canonical tests in `tests/test_direct_mode_parity.py`. Both modes must give identical logs.
- **Classification:** not a new architectural root cause (localized hook bookkeeping).

### [P2-2] A native fault inside `direct_remount_node` breaks lifecycle pairing: `on_unmount` runs twice, or runs without `on_mount`

- **Location:** `pyrolyze/src/pyrolyze/backends/mountable_engine.py:409-453` (`direct_remount_node`), together with Direct's fault teardown (`direct.py:2544-2556`, `_fault_retire` → `_release_fiber` → `_live_native_roots`, :2757).
- **Root cause:**
  - `direct_remount_node` runs `_unmount_node_subtree(node)` (old subtree `on_unmount`) before the replacement exists. It also holds the replacement's `on_mount` until after `after_swap`.
  - On failure, neither handoff is unwound:
    1. **Replacement construction fails:** the old node is still registered in `_event_nodes`, so `direct_is_live` is true. Fault teardown calls `engine.unmount` on it, which fires `on_unmount` a second time for the old node and its whole subtree.
    2. **`after_swap` fails** (for example, re-creating a child in R12 `_recreate_natives`): the replacement's held `on_mount` never fires, but teardown fires its `on_unmount`.
- **Violated invariants:**
  - The original authority: "native faults retire the root cleanly, releasing every resource exactly once".
  - The exactly-once standard the process adopted in R16 ("`on_unmount` exactly once per native object").
- **Reproduction:** `review-code-r3/a2_remount_fault_both.py`, a fake-engine container remount via `mode` (`CREATE_ONLY_REMOUNT`).
  - `direct ctor` gives `double-unmount objects: ['panel', 'leaf1', 'leaf2']`, with disposal once each. `a1_remount_create_fault.py` shows the same on the root: `('unmount', id) : 2`.
  - `direct child` (third construction fails) gives `unmount-without-mount: ['panel']`.
  - **Context:** Transactional shows the same double `on_unmount` in the `ctor` case once the host later unmounts. The pattern exists in the shared `_remount_node`. Direct, however, is the mode that promises exactly-once release on a fault, and it fires the duplicate immediately.
- **Impact:** user `on_unmount` handlers, which typically release resources (disconnect, stop timers, release handles), run twice or without a matching `on_mount` on the fault path. The fault teardown can raise from double release.
- **Required correction:** settle lifecycle state in `direct_remount_node` on failure.
  - If replacement creation fails after the old subtree's `on_unmount`, retire the old subtree there: forget its events and dispose it once. `direct_is_live` is then false and teardown skips it.
  - If `after_swap` fails, either fire the held replacement `on_mount` before re-raising, or mark the replacement so teardown does not fire its `on_unmount`.
  - An equivalent fix is acceptable if it gives exactly-once `on_mount`/`on_unmount` pairing per native object.
- **Closure test:** add `a2` (`ctor` and `child` variants) as fake-engine tests in `tests/test_direct_mode_failures.py`. For every native object, `on_unmount` count ≤ 1 and equals its `on_mount` count; `dispose` happens exactly once; `event_nodes` ends at 0.
- **Classification:** not a new architectural root cause. It is a gap on the remount branch of the existing R3/R16 ownership model.

### [P3-1] `current_generation_id()` missing on `_DirectSlotContext` (carried, accepted deferral)

- **Location:** `direct.py:443-556`.
- **Behavior:** a custom hook calling it raises `AttributeError`, which becomes a body error. It is documented in Runtime_Modes "Known issues".
- **Correction and test:** as in round 1.

### [P3-2] `direct.py` emits no trace records (carried, accepted deferral)

- **Status:** documented in the Runtime_Modes table.
- **Correction and test:** as in round 1.

### [P3-3] `RETAIN_EFFECTIVE` skip in `_apply_mount_methods` is unpinned (carried; Tk part closed)

- **Location:** `mountable_engine.py:872-873`.
- **Evidence:** the mutation removing the skip passes every suite (`mut_retain.log`).
- **Consequence:** a Transactional-visible mount behavior change with no test and no design trace.
- **Correction:** a generic-engine test asserting that a `RETAIN_EFFECTIVE` method is not invoked at mount when none of its source props are present.

### [P3-4] DearPyGui: an error in a post-mount update fails `mount_root` and closes the root (both modes)

- **Location:** `pyrolyze-dearpygui/src/pyrolyze_dearpygui/native_host.py:143-155` (`DpgRoot.post_flush` runs synchronously on the render thread). This combines with `direct.py:1682-1685` (`mount()`'s `finally` → `_finish_operation` → poster).
- **Mechanism:**
  - A mount-time effect that sets state re-arms a flush.
  - The synchronous poster runs it inside `mount()`'s `finally`.
  - The flush's body error escapes `mount()`, and `mount_root`'s `except` closes the root.
- **Reproduction:** `a4_dpg_mount_effect_setter.py fail` gives `mount_root raised: RuntimeError body error on the first update` in both modes. Qt and Tk post asynchronously and return the root.
- **Consequence:** on DearPyGui only, the "body error on update keeps the old UI" promise does not hold for updates triggered during mount.
- **Correction:** defer re-armed flushes requested during `mount()` to the next `drain`, or catch them in `mount_root` after the root is published.
- **Test:** `a4` in both modes, with `mount_root` returning a live root.

### [P3-5] DearPyGui `mount_root` requires `host.run()` or a per-frame `run_frame_callbacks()`, but no interface or user doc says so

- **Location:**
  - `native_host.py:27-50` and `:217-265`. The `mount_root` docstring says only "Mount `component(*args)` as a root in a DearPyGui host".
  - Runtime_Modes lists `pyrolyze_dearpygui.native_host.mount_root` with no loop requirement.
- **Consequence:**
  - A caller that drives the usual `dpg.start_dearpygui()` loop never applies flushes queued from other threads, in either mode. `test_dearpygui_off_thread_setter_*` shows that nothing applies until `run_frame_callbacks()` runs.
  - The repo's own `examples/run_dpg_host_smoke.py:28` still uses `start_dearpygui()`.
- **Correction:** document the requirement on `mount_root` and in Runtime_Modes, or have `DpgRoot` refuse or warn when no drain is called.

### [P3-6] Qt and DearPyGui `mount_root` allocate the host before the runtime mode is resolved

- **Location:**
  - Qt: `pyrolyze-qt6/src/pyrolyze_qt6/native_host.py:268-272` (`create_host()` before `is_direct_mode()`).
  - DearPyGui: `pyrolyze-dearpygui/src/pyrolyze_dearpygui/native_host.py:224-241` (a live DearPyGui context and viewport are started first).
  - Tk does it in the right order (:313).
- **Violated text:** DirectModeDesign §2.1: an invalid value "raises `ValueError` ... immediately before compiling or allocating host resources".
- **Reproduction:** `a3_invalid_env_qt.py` with `PYROLYZE_RUNTIME_MODE=Direct` raises `ValueError` after `QApplication` has been created.
- **Consequence:** a misconfigured environment leaks a started host (DearPyGui: a live viewport).
- **Correction:** resolve the mode before `create_host`.
- **Test:** an invalid value leaves no host allocated.

## 2. Invariant analysis

- **Unified lowering and mode lock:** holds.
  - `mode.py` locks on the first read. Only the three `mount_root`s read it, so the lock happens at the first mount rather than the first import as in design §2.1. This is harmless with a single cache, and the user doc states it accurately.
  - Exports match Runtime_Modes.
- **Failure classification (§4.7):** holds for body, effect and lifecycle errors and for native faults, including order independence.
  - The wrapping audit found no misclassified call site.
  - Lifecycle exactly-once is broken on the remount fault branch (P2-2).
- **Structural ownership and release-once:** holds for creation, removal and sync faults (R16 tests, `r1`, `r2`). It does not hold for remount (P2-2).
- **Dirty semantics:** statement-level skipping, R6, R7, R13, R14, slotted memoization and handler identity hold in the paired runs and existing tests.
  - Effect scheduling across same-flush re-renders is broken (P2-1). That is an effect-pass defect, not a dirty-tracking one.
- **Reconcile and remount graph (R2, R3, R12, R16, R17):** authored-source parity holds (`p1`–`p3`, `r8`).
- **Public surface:** the claims in Runtime_Modes and Hooks_And_State about `DirectRenderContext` (mount guard, `retired`, `retired_on_fault`, `set_on_retired`, no remount after `unmount`) match the code.
  - Two DearPyGui claims fall short: P3-4 and P3-5.
- **Transactional non-regression:** holds. All four suites pass.

## 3. Risks and next action

- **Verdict: NO-GO** on P2-1 and P2-2. Both are localized:
  - P2-1 is a one-line change to `needs_run` plus paired tests.
  - P2-2 is an unwind on the error path of `direct_remount_node` plus fault-engine tests.
  - Neither is a new architectural root cause, so neither should need a redesign under the two-round cap.
- **P2-1 has a large blast radius despite the small fix:** effects silently do not run in common derived-state patterns. It should not ship as a known issue.
- **P2-2's pattern is also in the shared engine:** Transactional `_remount_node` has the same double `on_unmount` in the construction-failure case. That is pre-existing and outside Direct's guarantees. Fixing the Direct path should not change Transactional output.
- **Lower-priority work:** P3-1 to P3-6 are bounded follow-ups. P3-3 is cheap: one generic-engine test.
- **Carried out-of-scope follow-up (unchanged):** DearPyGui tag memoization (`r13`: `deletes: [2]`, `after swap: []`) affects both modes.
- I pre-commit to GO on a revision that resolves P2-1 and P2-2 as specified, provided the closure tests above pass and the four full suites stay green.
