# Direct Mode Implementation — STATE-AXIS REVIEW, ROUND 3 (FRESH REVIEWER)

**Review object:** Direct Mode implementation at bases pyrolyze 7424f35, pyrolyze-qt6 8fec5ce, pyrolyze-tk fdb274f, pyrolyze-dearpygui 00a573e plus the uncommitted remediation patch, reviewed from the frozen snapshot review-snapshot-r3.

**Baseline:**
- **Integrity:** the prescribed `MANIFEST.sha256` check printed nothing at the start and nothing at the end.
- **Sources:** read from `$S3` (`<scratchpad>/review-snapshot-r3`).
- **Execution:** all code ran with `PYTHONPATH=$S3/pyrolyze/src:$S3/pyrolyze-qt6/src:$S3/pyrolyze-tk/src:$S3/pyrolyze-dearpygui/src` under `<workspace>/pyrolyze/.venv/bin/python`.
  - `pyrolyze.__file__` resolved under `$S3` in every repo.
  - The repro harness asserts that `pyrolyze.runtime.direct` loads from `review-snapshot-r3`.
- **Scripts:** all are in `<scratchpad>/review-state-r3/repro/`.
  - Run with `review-state-r3/run.sh` (Direct) or `run_tx.sh` (Transactional).
  - Round-1/2 scripts were copied there and repointed to the r3 snapshot.

**Date:** 2026-12-09
**Axis:** State. Fresh, independent, adversarial, read-only reviewer replacing the round-1/2 State reviewer. Filed verbatim by the lane owner.

**Verdict: NO-GO** — 0 P0, 0 P1, 4 open P2 (P2-12, P2-13, P2-14, P2-15; all new, none architectural), 4 open P3 (P3-5 and P3-6 new; generation id and trace records carried). P2-11 and R17 are verified closed. I pre-commit to GO on a revision that resolves P2-12, P2-13, P2-14 and P2-15 as specified, with their closure tests.

---

## Prior-finding closure table

| ID | Disposition claimed | Verified on corrected tree | Status |
|---|---|---|---|
| P2-11 (State R2) | R16: detach dropped nodes from the parent's `child_nodes` before release | Original `r13_fault_release_once.py` (all three variants: fault on 2nd removal, fault on 1st removal, create fault after another new child): `undisposed=[]`, `disposed>1=[]`, `event_nodes=0`, every effect and cleanup ×1. Original `r13b_on_unmount_twice.py`: `on_unmount {'a':1,'d':1,'c':1,'b':1}`, every widget disposed ×1. Closure test `test_native_fault_during_removal_or_creation_releases_each_object_once` passes. | Closed |
| R17 hypothesis (State R2 changed-range) | `_recreate_natives` narrows `element.props` to the declared props (`direct.py:2611-2620`) | `test_container_remount_keeps_omitted_value_props_undeclared` passes. It checks that an omitted value prop is not reasserted after a container remount, for both a re-patched and a retained child. Code read confirms the filter. | Closed |
| Generation id (State R2 "P3-2" / Code "P3-1") | Documented known issue | `current_generation_id` is absent from `direct.py` (grep) and documented at `Runtime_Modes.md:118`. | Open (P3, non-blocking) |
| Trace records (State R2 "P3-3" / Code "P3-2") | Documented mode difference | No trace calls in `direct.py`; documented at `Runtime_Modes.md:111`. | Open (P3, non-blocking) |
| P2-1…P2-10, P3-1, P3-4 | Closed in rounds 1–2 | Re-ran r1, r1b, r1c, r2, r3, r4, r5, r6, r6b, r7_*, r8, r9, r10, r11, r12_direct, r15, r16, r17 on r3 (`review-state-r3/prior_rerun.log`). Every output matches the closed state recorded in ReviewState-2. No regression. | Closed (no regression) |
| Residual: `keyed_prev_values` growth | Hypothesis | Confirmed (`n3_keyed_prev_growth.py`); filed as P3-6. | → P3-6 |
| Residual: DPG user window-close | Hypothesis | Closing the viewport ends `run()` normally. Closing from inside the frame loop crashes the process; filed as P2-15. | → P2-15 |
| Residual: drafter's limit (`engine.unmount` raises after `on_unmount` but before the node is forgotten) | Stated limit | Not reachable in practice (§2). | No finding |

## Changed-range analysis

**R16 (`direct.py:2716-2745`, `_unmount_child_fiber`)**
- Before any dropped root is released, it is removed from `parent_native.mounted.child_nodes`.
- A root whose `engine.unmount` raised before releasing anything stays live and owned by its fiber, so `_live_native_roots` (`:2757-2789`) releases it once.
- This is a localized remedy and it addresses P2-11.

**R17 (`direct.py:2608-2620`)**
- Recreated nodes keep only the declared props, plus a re-implied `master`.
- Localized and correct.

**Fresh review of the rewritten graph**
- Areas reviewed: `_reconcile_children`, `_mount_child`, `_mount_emitted_item`, `_update_native_fiber` + `after_swap`, `_recreate_natives`, `_release_fiber`, `_live_native_roots`, `_discard_failed_mount`, `_finish_operation`, `_fault_retire`, the retained subscription path, and the engine `direct_*` methods.
- Native calls were fault-injected at each position in update, remount and new-subtree mount.
- **Disposal and event-node bookkeeping are exactly-once in every injected case.**
- **Lifecycle pairing is not.** The remount path runs `on_unmount` twice (P2-12), and three fault paths fire an unpaired `on_unmount` (P3-5).

**Hosts (patch)**
- Qt, Tk and DPG register `on_retired=root.close`.
- Tk: `_poll` re-arms in `finally`, and `drain` reports each failure and continues.
- DPG: off-thread queue plus `drain`, and a new `NativeDearPyGuiHost.run` frame loop. That loop is the site of P2-15.

## 0. Evidence base

**Test runs on `$S3`:**

| Repo | Direct Mode test files | Full suite |
|---|---|---|
| pyrolyze | 27 passed | 1269 passed, 6 skipped |
| pyrolyze-qt6 | 6 passed | 465 passed |
| pyrolyze-tk | 6 passed | 68 passed, 1 skipped, 1 xfailed |
| pyrolyze-dearpygui | 6 passed | 47 passed, 14 skipped |

These match the drafter's counts.

**New scripts this round (`review-state-r3/repro/`):**

| Script | Purpose | Result |
|---|---|---|
| `n2_remount_fault.py` | Fault at each native call in a container remount; per-object `on_mount`/`on_unmount`/dispose accounting | P2-12, P3-5 |
| `n2b_new_subtree_fault.py` | Same accounting, for faults while mounting a new subtree | P3-5 |
| `n4_sub_dirt_lost.py` (+ `n4_control_no_error.py`, `n4_state_variant.py`; Transactional via `run_tx.sh`) | Body error after a store read, then recovery | P2-13 |
| `n5_sync_poster_chain.py`, `n5_tx.py`, `n5b_dpg_chain.py` | Effect→setState chain under a synchronous on-thread poster, in both modes | P2-14 |
| `n1_dpg_run_after_fault.py`, `n1b_dpg_run_shown.py` | DPG frame loop after the host closes inside the loop | P2-15 |
| `n3_keyed_prev_growth.py` | `keyed_prev_values` size under outer-key churn | P3-6 |

**Other evidence:**
- Bare DPG probes: `dpg.is_dearpygui_running()` and `dpg.render_dearpygui_frame()` after `destroy_context()` both exit with rc=139 (SIGSEGV).
- `r14_loops.py` in both modes: a body that always calls its own setter never terminates in either mode. This is parity, not a finding.

## Problem, requirement provenance, and scope

**Requested outcome:** opt-in, process-wide Direct Mode on the same lowering and cache, for Qt, Tk and DearPyGui. Transactional stays the default and must not regress. Direct Mode makes these failure promises:
- A body exception on update keeps the old UI and the root recovers.
- Other dirty components still render.
- Effect and subscription failures leave the root usable.
- Native faults retire the root, release every resource exactly once, and close the host.

**Remedies under review:**
- R16 and R17 each address their finding with a localized change. No broader alternative was needed.

**Component authorization:**
- Transactional-visible shared changes are the DPG `run()` loop, `DpgRoot` queue and drain, and the `TkRoot` drain. They are authorized by R9 and R10, as recorded in round 2.
- The engine additions are `direct_*` only.
- I found no unauthorized expansion and no unsupported prerequisite.

**Severity provenance:**
- P2-12 and P3-5 violate the exactly-once release and lifecycle promise.
- P2-13 violates "body exception … recovers" (and diverges from Transactional).
- P2-14 violates "Transactional semantics" parity and fail-closed classification.
- P2-15 violates "native faults … close the host" (the process crashes instead).

## 1. Findings

### P2-12 — Container remount whose replacement creation faults runs `on_unmount` twice for the whole old subtree
- **Location:** `pyrolyze/src/pyrolyze/backends/mountable_engine.py:423` (`direct_remount_node` runs `_unmount_node_subtree(node)` before `direct_create_node` of the replacement); `direct.py:2544-2556`.
- **Violated invariant:** each native object receives `on_unmount` at most once. This is the same invariant as P2-11, on a different path.
- **Mechanism:**
  1. Old `on_unmount` handlers fire for the node and all its descendants.
  2. Creation of the replacement raises.
  3. The node still holds the old, still-live mountable, and its children are still live.
  4. The fault retires the root. `_teardown` → `_live_native_roots` finds the node live → `engine.unmount` runs `on_unmount` again for the node and every descendant.
- **Reproduction:** `n2_remount_fault.py`, scenario "replacement create faults": `violations=['cont(old) on_unmount x2', 'k1(old) on_unmount x2', 'k2(old) on_unmount x2']`. Disposal is ×1 and `event_nodes=0`.
- **Reachability:** any change to a `CREATE_ONLY_REMOUNT` or constructor prop whose new value the widget constructor rejects.
- **Impact:** user unmount handlers run twice (double unregister/close), during the very teardown the design promises is exactly-once.
- **Required correction:** make the remount failure-atomic for lifecycle. Either:
  - create the replacement before running the old subtree's `on_unmount` (replacement `on_mount` is already held, so the visible on_unmount(old) → on_mount(new) order is kept), or
  - mark the old subtree as unmounted so a later `engine.unmount` skips its handlers.
- **Closure test:** a fake-engine test that injects a fault into the replacement `direct_create_node` during a container remount. Each old object must get `on_unmount` ×1 and dispose ×1, with 0 event nodes.
- **Not architectural.**

### P2-13 — A retained store subscription commits `last_value` during the body; a later body error loses the change, leaving descendants stale after recovery
- **Location:** `direct.py:710-714` (fast path: `existing.last_value = new_val`) and `direct.py:794-796` (general path). Both mutate the committed `_SubscriptionHook` before the body commits. The error path at `:1896-1914` keeps `dirty_slots` but does not restore `last_value`.
- **Violated invariant:** a body that raises leaves committed state untouched, and the retry recomputes dirt from committed state (R2; the design's "body exception on update keeps the old UI and recovers").
- **Mechanism:**
  1. On retry, `values_changed(last_value, get())` is False, so the value is passed on as clean.
  2. The child component is re-rendered with new args but a clean dirty state for that parameter.
  3. Its container body is retained, so the stale native text stays.
- **Reproduction (`n4_sub_dirt_lost.py`):** `store.set(1)` → body raises → cause removed → unrelated `set_u(1)`.

  | Run | Result |
  |---|---|
  | Direct | `['v:1 u:1', 'inner-v:0']` (store value is 1) |
  | Transactional, same script | `['v:1 u:1', 'inner-v:1']` |
  | Direct control, no body error | `inner-v:1` |
  | Direct, `use_state` variant | `inner-v:1` |

  So the defect is specific to subscriptions.
- **Impact:** permanent stale UI until the store value changes again; a parity divergence from Transactional.
- **Required correction:** stage the new `last_value` in the frame and commit it only on body success. Alternatively, treat `slot_key in frame.dirty_slots` as dirty on the retained path, as the cached-call path already does at `:881`.
- **Closure test:** `n4` as a paired Direct/Transactional test asserting `inner-v:1` in both modes.
- **Not architectural.**

### P2-14 — Re-armed flushes nest on a synchronous poster; a non-native `RecursionError` is then classified as a native fault and retires the root
- **Location:**
  - `direct.py:1705-1716`: `_finish_operation` posts the re-armed flush from inside the outer flush's frames.
  - `pyrolyze-dearpygui/src/pyrolyze_dearpygui/native_host.py:155`: `DpgRoot.post_flush` runs the flush synchronously on the render thread.
  - `direct.py:1738-1742`: any escaping `Exception` is treated as a native fault.
- **Violated invariants:** Transactional parity, and fail-closed classification (only native errors retire).
- **Reproduction:**

  | Script | Mode | Result |
  |---|---|---|
  | `n5b_dpg_chain.py` (real `DpgMountableEngine` + `RecordingDpgHost`, 400-step effect→setState chain) | Direct | `setter raised RecursionError \| root.closed = True \| retired_on_fault = True` |
  | `n5b_dpg_chain.py` | Transactional | `chain finished; label = Win 400` |
  | `n5_sync_poster_chain.py` (fake engine) | Direct | nested flush depth 329 → `RecursionError`, retired |
  | `n5_tx.py` | Transactional | depth 1, completes |

- **Impact:** DPG Direct roots are torn down and the host closed by an ordinary effect-driven state chain (a few hundred steps). Qt and Tk are unaffected because their posts are asynchronous.
- **Required correction:** do not nest a re-armed flush inside the active one. Either:
  - have `DpgRoot.post_flush` queue when `_flush_depth > 0` and drain after the outermost flush, or
  - have `run_pending_invalidations` loop iteratively while re-armed dirt remains.

  Also do not classify a non-native `Exception` from the render pass as a native fault unless it came through `_NativeFault`.
- **Closure test:** `n5b` in Direct asserting `Win 400` and not retired, plus a fake-engine test with a synchronous poster asserting nested depth ≤ 2.
- **Not architectural.**

### P2-15 — `NativeDearPyGuiHost.run` does not notice host closure inside the loop; the process segfaults after a Direct native fault or a close from a handler
- **Location:** `pyrolyze-dearpygui/src/pyrolyze_dearpygui/native_host.py:43-45`. The loop is `while dpg.is_dearpygui_running(): self.run_frame_callbacks(); dpg.render_dearpygui_frame()`. `DpgRoot._retire` → `host.close()` → `LiveDpgHost.stop()` → `destroy_context()`.
- **Violated invariant:** "native faults retire the root cleanly … and close the host". Closure must end the loop, not crash the process.
- **Reproduction:**

  | Script | Path | Result |
  |---|---|---|
  | `n1b_dpg_run_shown.py fault` | Off-thread update, native fault in the drained flush | `render frame 1 host started: False root closed: True` → SIGSEGV (rc=139) |
  | `n1b_dpg_run_shown.py nofault` | `root.close()` from inside a frame, standing in for a Quit button handler | SIGSEGV (rc=139) on the next `is_dearpygui_running()` |
  | Bare `dpg` probes | Either call after `destroy_context()` | rc=139 |

- **Scope note:**
  - The drain-fault path is new with R10 and specific to Direct.
  - A native fault raised from an on-thread DPG event handler takes the same path.
  - The handler-close path already existed with `start_dearpygui`, but the patch replaced that loop and now owns it.
- **Impact:** a hard process crash on the Direct fault-retire path and on in-app close.
- **Required correction:** make the loop closure-aware. Stop when the host has stopped (for example a `closed` flag or `dpg_host._started`), checked after `run_frame_callbacks()` and before each `is_dearpygui_running()`/`render_dearpygui_frame()` call.
- **Closure test:** monkeypatch `is_dearpygui_running`/`render_dearpygui_frame` to fail if called after `stop()`. Drive (a) a native fault in a queued flush and (b) `root.close()` from inside a frame. `run()` must return normally.
- **Not architectural.**

### P3-5 — `on_unmount` fires for nodes whose `on_mount` never fired, on fault paths
- **Location:**
  - `direct.py:2456-2472`: the parent's `direct_fire_on_mount` runs after its children; on failure `_release_fiber(nf)` runs.
  - `mountable_engine.py:447-448`: held replacement `on_mount` runs only after `after_swap`.
- **Reproduction:**
  - `n2_remount_fault.py`: faults in `after_swap` (recreate k1/k2, sync) give `cont(new) on_unmount without on_mount`.
  - `n2b_new_subtree_fault.py`: a create or sync fault inside a newly mounted container gives `cont(new) on_unmount without on_mount`.
- **Impact:** user handlers that assume pairing (for example removing a registration) raise. The errors are collected as teardown errors, so the impact is bounded.
- **Required correction:** release a node whose `on_mount` has not fired without running its `on_unmount` (track fired state per node), or fire held `on_mount` before releasing.
- **Closure test:** `n2`/`n2b` assert no unpaired `on_unmount`.

### P3-6 — `keyed_prev_values` grows without bound for inner loops under removed outer keys
- **Location:** `direct.py:1270, 1318-1322, 1986-1987`. Entries are keyed by `(slot_id, key_path)` and only overwritten, never pruned.
- **Reproduction:** `n3_keyed_prev_growth.py`. After 200 outer-key replacements with one live key, the root fiber holds 202 entries, each retaining item objects.
- **Impact:** memory grows with churn over a fiber's lifetime. Correctness is unaffected, because a re-added key gets `existing_owner=None` and re-executes.
- **Required correction:** prune entries not visited this render and not under a retained iteration prefix.
- **Closure test:** `n3` asserts the entry count stays bounded by the number of live loops.

### Carried P3 (non-blocking, documented)
- `current_generation_id` missing on the Direct slot context.
- No trace records from `direct.py`.

## 2. Invariant analysis

**Exactly-once disposal and event-node bookkeeping: holds.**
- Holds under fault injection at create, patch, sync, unmount, fire_on_mount and `on_root_replaced`, during update, remount and new-subtree mount (r13, r13b, n2, n2b, r15).
- `_live_native_roots` + `direct_is_live` correctly skip released nodes.
- R16's detach prevents re-reaching dropped nodes.

**`on_unmount` exactly-once and pairing: violated.**
- Double `on_unmount` on remount-create fault (P2-12).
- Unpaired `on_unmount` on three fault paths (P3-5).

**Drafter's stated limit: not reachable in practice; no finding.**
- Inside a flush, `direct_defer_disposals` makes `_dispose_node_subtree` only forget and enqueue, so `engine.unmount` cannot raise between `on_unmount` and forgetting. Lifecycle handler errors are collected, not raised.
- Outside a flush, a raising base-engine dispose leaves later nodes un-forgotten. But `_release_fiber` computes its roots once and does not revisit them, so the outcome would be a leak, not a second `on_unmount`.
- Qt's batch disposer is `isValid`-guarded.

**Render state machine.**
- `_closed`/`_retired`/`_retired_on_fault` transitions are monotone.
- `unmount()` during a flush or mount is deferred to `_finish_operation`.
- `on_retired` re-entering `unmount`/`close` is idempotent.
- The mount guard (`_mounting_root`) rejects nested and repeated mounts.
- I found no stuck state beyond P2-13, a stale value that no invalidation repairs.

**Dirt preservation.**
- R2: failed-child dirt and args are retained (r1, recovery tests).
- R6: dirt arriving during render is rendered (r10).
- R7: subscribe-time re-read is bounded (r12, r14).
- R13: provider slot marking is in place (parity test).
- Gap: P2-13, the subscription `last_value`.

**Fail-closed direction.**
- Native faults retire (verified on Qt, Tk and DPG via r7_*).
- A non-native `RecursionError` is misclassified as a fault (P2-14): progress is lost, not invented, but it diverges from Transactional.

**Cross-thread delivery.**
- Off-thread setters, invalidations and store notifications route through `post_if_off_render_thread`.
- Posted callbacks re-check `_closed`/`unmounted` on the render thread.
- Qt (queued signal), Tk (queue + re-armed poll) and DPG (queue + drain) deliver in order and survive failing flushes (r8, r9, r17).
- Closure handling breaks in the DPG frame loop (P2-15).

## 3. Risks and next action

**Next action:** a remediation round addressing P2-12 through P2-15 with the listed closure tests. P3-5 and P3-6 may be deferred with a recorded disposition.

**Fix notes:**
- P2-12 and P3-5 share the engine's remount and lifecycle-hold code and can be fixed together.
- P2-14's DPG queue fix and P2-15's loop fix touch the same `native_host.py`. They should be verified together against a real DPG frame loop, since both bare-DPG calls after `destroy_context` segfault.

**Process note:** this is the review after the final allowed remediation round. None of the four P2s is a new architectural root cause; each is a localized ordering or ownership defect with a bounded fix.

**Residual risks not exercised:**
- `QtRoot.close()`/`DirectRenderContext.unmount()` called from a non-render thread while idle: teardown would run off-thread. No thread-safety is claimed for these calls.
- A raising `_dispose_mountable` in the base engine's `_dispose_deferred` aborts the rest of the batch and leaks forgotten objects. This was not shown to be reachable with the shipped backends.
