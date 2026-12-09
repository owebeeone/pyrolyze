# Direct Mode Implementation: STATE-AXIS REVIEW

**Review object:** Direct Mode implementation at pyrolyze 7ccce3b, pyrolyze-qt6 e59f9b8, pyrolyze-tk fdb274f, pyrolyze-dearpygui 00a573e (diff bases fa55b4e, 7a71971, e2ff461, ee8b607), reviewed from a `git archive` snapshot.

**Baseline:**
- **Full SHAs:** pyrolyze 7ccce3b7c52b489defa7e48c775fc1e0d8edb520; pyrolyze-qt6 e59f9b8c659355edd3491e393b340de4dcd19c58; pyrolyze-tk fdb274f0607bbc4cfe71295811c389a3b5b71baa; pyrolyze-dearpygui 00a573ef2f82c68e9290b099766f495026df9b94.
- **Snapshot integrity at start:** `git archive <sha>` was extracted fresh for each repo and compared with `diff -rq -x __pycache__ -x '*.pyc'`. All four were identical.
- **Snapshot integrity at end:**
  - The first end check found two extra directories in `$SNAP/pyrolyze`: `scratch/` and `tests/actual_test_results/`. No committed file differed and none was missing.
  - Their timestamps (17:17:43–48) match my run of the full pyrolyze test suite inside the snapshot. The repo's versioned test harness writes these outputs.
  - I deleted those two directories, which my own run had created, and ran the integrity check again against fresh archives. All four repos were identical.
  - This is disclosed so the lane owner can judge it. The review object did not move.
- **How sources were read:** only from `$SNAP` and with read-only `git diff`, `log` and `archive`.
- **Interpreter and paths:** all code ran with `pyrolyze/.venv/bin/python` and `PYTHONPATH=$PP`. Imported modules resolve under `$SNAP`: printed paths for `pyrolyze`, `pyrolyze_qt6`, `pyrolyze_tk`, `pyrolyze_dearpygui` and `pyrolyze.runtime.direct`, plus asserts in the harness.

**Date:** 2026-12-09
**Axis:** State — render state machine, failure ordering, races, resource ownership. Independent, adversarial, read-only. The other axis runs in parallel; nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: NO-GO** — 0 P0, 0 P1, 10 P2, 4 P3. I pre-commit to GO on a revision that resolves P2-1 through P2-10 as specified, each with its closure test.

---

## 0. Evidence base

**Baseline tests (snapshot):**

| Test file | Result |
|---|---|
| `test_direct_mode.py` | 8 passed |
| `test_direct_mode_qt.py` | 4 passed |
| `test_direct_mode_tk.py` | 3 passed |
| `test_direct_mode_dearpygui.py` | 2 passed |

Full suites as a regression check:

| Repo | Result |
|---|---|
| pyrolyze | 1250 passed, 6 skipped |
| pyrolyze-qt6 | 463 passed |
| pyrolyze-tk | 65 passed, 1 skipped, 1 xfailed |
| pyrolyze-dearpygui | 43 passed, 14 skipped |

**Reproduction scripts:** all are in `<scratchpad>/review-state/repro/`.
- Run them with `run.sh <script>`. It sets `PYROLYZE_RUNTIME_MODE=direct`, `QT_QPA_PLATFORM=offscreen` and the snapshot `PYTHONPATH`, and starts a fresh process each time.
- `harness.py` execs `FAKE_ENGINE_PREAMBLE` from `$SNAP/pyrolyze/tests/test_direct_mode.py` and asserts that `pyrolyze.runtime.direct` loads from `$SNAP`.
- The Transactional comparison scripts (`r10_tx.py`, `r12_sync_delivery_tx.py`) run without the direct env var.

| Script | Observed output (abridged) |
|---|---|
| r1_nested_child_body_error.py | after failing flush `['child:0','x:0','y:0']`; after y=1: `['child:1','x:0','y:1']`; after y=2: `['child:1','x:0','y:2']` (state x=1) |
| r1b_orphan_nodes.py | undisposed widgets outside tree: `['extra']`; after unmount still `['extra']` |
| r1c_orphan_effects.py | effect log after unmount `['subscribe','subscribe','unsubscribe']` |
| r2_fault_after_body_error.py | flush raised only `ValueError(unsupported prop)`; `closed False retired_on_fault False`; C shows `c:0` after `set_c(1)`, 0 pending (4/4 runs) |
| r3_effect_failures.py | one failing effect → `retired_on_fault=True`, later `set_v(2)` ignored; two failing effects → ExceptionGroup, root usable; removed-effect cleanup raising → `retired_on_fault=True`, cleanup invoked **2** times |
| r4_remount_after_unmount.py | 2nd mount returns normally, `closed=True retired=True`; setter posts 0; after 2nd unmount widget `disposed=False` |
| r5_mount_failure_leak.py | `[app]` undisposed `['A']`, `event_nodes=1`; `[app_eff]` `closed=False root_set=True`, 2 undisposed; `[app_two_roots]` undisposed `['r1','r2']` |
| r6_new_child_body_error.py | new child's first-render exception during update → `retired_on_fault=True`, root disposed |
| r6b_fault_orphan.py | after fault retirement, undisposed `['extra']`, `engine._event_nodes: 1` |
| r7_qt_fault_retire_host.py | after Direct fault: `QtRoot.closed False`, store `_closed False`, `host.root_node` set, root widget `isValid False` |
| r8_dpg_offthread.py | worker-thread setter → `RecursionError: maximum recursion depth exceeded`; label unchanged |
| r9_tk_poll_death.py | after worker `set_x(1)` body error: `poll_job=None`; worker `set_x(2)` stays queued; later UI `set_x(3)` renders `x:2` |
| r10_render_phase_set.py / r10_tx.py | Direct renders `x:1` with hook value 2, nothing pending; Transactional commits `x:2` |
| r11_depth_order.py | depths: `list_view` 1, `row` 1, `CBox` under row 2; removed row rendered during flush in 19/30 trials |
| r12_sync_delivery_direct.py / _tx.py | Direct renders `v:inactive` (store `live`, 0 pending); Transactional commits `v:live` |

## Problem, requirement provenance, and scope

- **Requested outcome (original task authority):**
  - An opt-in, process-wide Direct Mode that is much faster than Transactional and preserves authored-source behavior.
  - It runs on the same single compiler lowering and bytecode cache.
  - It supports Qt, Tk and DearPyGui.
  - It has no rollback once native patching starts, but still keeps four promises:
    - A body exception on update keeps the old UI and recovers on the next update.
    - Other dirty components in the flush still render.
    - Effect or subscription failures leave the root usable.
    - Native faults retire the root cleanly, releasing every resource exactly once.
  - Design §4.7 (`DirectModeDesign.md` lines 296–307) restates these. It adds that fault retirement "closes the host", and that initial-mount failure disposes completed sibling widgets (line 305).
- **Prerequisites and infrastructure:**
  - No dependency changes. The pyrolyze diff contains no compiler source changes, which fits the single-lowering decision.
  - The `MountableEngine.direct_*` seam and `lazy_library.DirectWidgetDescriptor` are inside the authorized pyrolyze component.
- **Changes to Transactional paths:**
  - `mount_root` now builds an `AppContextStore(host_app=...)` for Transactional roots in all three hosts.
  - `TkRoot`, `DpgRoot` and `mount_root` are new for both modes in Tk and DearPyGui.
  - The Qt engine batches disposal (e59f9b8) for every teardown.
  - These are part of the authorized backend-integration work: one entry point per backend, and a performance fix to the shared engine. Full backend suites pass, so I accept them as in scope.
  - However, P2-9 is a defect in the new `TkRoot`, so it reaches Transactional Tk too.
- **Unauthorized expansion:** none found that blocks delivery.
- **Out-of-scope observations:** none filed. Every finding below is within the four diff ranges.

## 1. Findings

### [P2-1] A descendant's body error aborts the reconcile of a parent that has already committed, so updates are lost for good

- **Location:** `pyrolyze/src/pyrolyze/runtime/direct.py`.
  - `_render_component_fiber` commits the parent before reconciling (lines 1724–1835, including `fiber.dirty_slots.clear()` at 1726).
  - It then calls `_reconcile_children` (1852).
  - A child's `_BodyExecutionError` from `_update_component_fiber` (2193–2196) propagates out of the half-finished `_reconcile_children` loop (1987–2060). `owner.child_fibers` is never reassigned (2059) and later siblings are never patched.
  - The flush records the error as a recoverable body error (1589–1590).
- **Violated invariant:** "a component-body exception on update leaves the old UI live and recovers on the next update; other dirty components in the flush still render." The parent's state is committed, but its native output is half-applied and can no longer be re-derived, because the parent's dirt was cleared and statement-level skipping retains the stale siblings.
- **Reproduction (r1):**
  1. `app` has states x and y and renders `child(x)`, then `CBox(text=f"x:{x}")`, then `CBox(text=f"y:{y}")`. `child` raises when x==1.
  2. `set_x(1)`, flush: raises, and the UI stays `x:0`, as promised.
  3. Remove the cause, then `set_y(1)` and `set_y(2)`. The UI shows `x:0` both times while state x=1. Nothing will ever redraw it until x changes again.
- **Impact:** the UI silently and permanently disagrees with the committed state. This is the stuck state the axis looks for, and Transactional's candidate rollback does not have it.
- **Required correction:** make each child component the isolation boundary. In `_reconcile_children`, catch `_BodyExecutionError` per child, keep the existing child fiber in `next_children` (treat it as retained), record the error, and keep reconciling the remaining siblings and `_sync_native_parent`. Then re-raise or aggregate after the owner's reconcile completes.
- **Closure test:** r1 as a Direct test. After the failing flush and one unrelated update, expect `['child:1','x:1','y:1']`.

### [P2-2] `_AttemptResourceLog` commits a node when its subtree finishes, not when a live owner links it, so aborted reconciles leave orphaned native nodes and component fibers

- **Location:** `direct.py` lines 2160 and 1972–1975 / 2051–2059, and lines 204–218.
  - `_mount_emitted_item` calls `attempt.mark_node_installed(mounted)` and `direct_fire_on_mount` (2160) before the caller links the fiber into `owner.child_fibers`.
  - Newly mounted `_ComponentFiber`s are never recorded in the attempt at all.
  - `rollback_uncommitted` only reaches uncommitted nodes.
  - `mount` (1543–1546) rolls back only through `root`, which `_unmount_fiber_subscriptions_and_effects` follows via linked `child_fibers`.
- **Violated invariant:** "native faults retire the root cleanly with all resources released exactly once" (design §4.7, line 306). Also "initial mount failure … disposing child A's widget" (line 305).
- **Reproductions:**
  - **Body-error flush (r1b):** a newly mounted sibling `extra` is left undisposed outside the tree, and it is still undisposed after `unmount()`.
  - **Orphaned effects (r1c):** an orphaned component's effect ran (`subscribe`) and its cleanup never runs. The next update mounts a second instance, giving the log `['subscribe','subscribe','unsubscribe']`.
  - **Fault retirement (r6b):** `extra` is left undisposed and `engine._event_nodes` keeps 1 entry after `_retired_on_fault`.
  - **Initial mount (r5):**
    - `app`: child A is undisposed and its event node is leaked.
    - `app_two_roots`: both roots are undisposed after the `ValueError`.
    - `app_eff`: mount raises but leaves `_root_fiber` and `_root_mounted` set on a context that is not closed.
- **Impact:**
  - Leaked native widgets and engine event bookkeeping.
  - `on_mount` fires without a matching `on_unmount`.
  - Leaked effect resources such as subscriptions, timers and sessions.
  - These hit the error paths of long-running apps.
- **Required correction:** commit a node or component fiber only when its owner publishes it into `child_fibers`.
  - In `_reconcile_children` and `_mount_emitted_item`, on exception, unmount every child created in this pass that is not yet published: `_unmount_fiber_subscriptions_and_effects` plus `engine.unmount` for its native nodes.
  - Record new component fibers in the attempt so `rollback_uncommitted` can run their effect cleanups.
  - When the root count check fails, or `_run_pending_effects` fails during `mount`, unmount the whole tree and leave the context closed. Do not publish `_root_fiber` before success.
- **Closure tests:** r1b, r1c, r5 (all three variants) and r6b. Each asserts that no FakeWidget is left undisposed, that `engine._event_nodes` is empty, and that every effect has a matching cleanup.

### [P2-3] The flush classifies failures by the shape of the error, not by where it came from

- **Location:** `direct.py` lines 1591–1600: `if len(all_errors) == 1: raise all_errors[0]` combined with `if not body_errors and not self._retired_on_fault and not isinstance(err, ExceptionGroup): self._fault_retire(attempt)`.
- **Violated invariants:** "effect/subscription failures leave the root usable" (design line 307); "native faults retire the root cleanly"; "other dirty components in the flush still render."
- **Reproduction, symptom A (previously noted (a), confirmed; r3):** one effect raising during an update gives `retired_on_fault=True`, the root is disposed, and `set_v(2)` is ignored. Two failing effects give an ExceptionGroup and the root stays usable.
- **Reproduction, symptom B (new; r2):**
  1. Root body raises (a body error) in the same flush where component B's native patch raises (`unsupported prop`).
  2. Because `body_errors` is non-empty, the root is not retired: `closed False`.
  3. The raised exception is only the ValueError, so the body error is dropped from the report.
  4. The remainder of the batch (component C, whose `set_c(1)` had been applied) was already removed from `_dirty_fibers`. C shows `c:0` with 0 pending, and further `run_pending_invalidations()` calls do nothing. The result was the same in 4 of 4 runs.
  5. Uncommitted attempt resources are not rolled back.
- **Impact:**
  - A transient effect error kills the window (A).
  - A real native fault leaves a half-patched root running with lost dirty work and leaked attempt resources (B).
  - Both are false states: one retires when it should not, the other fails to retire when it should.
- **Required correction:**
  - Classify by origin. Only exceptions raised from native operations (`direct_*` calls, `engine.unmount`, `_sync_native_parent`, `on_root_replaced`) mark a fault. Mark the fault at the raise site, for example by wrapping native calls in a sentinel `_NativeFault`.
  - Effect and cleanup errors are always non-retiring.
  - On a fault, retire whatever body errors were collected.
  - Report every collected error, including body errors, either alone or in an ExceptionGroup.
- **Closure tests:**
  - r3 with a single failing effect: expect the root usable and `set_v(2)` rendered.
  - r2: expect `retired_on_fault=True`, all resources released, and both errors reported.

### [P2-4] Effect cleanups in the commit phase are unguarded, so they raise mid-commit and run twice

- **Location:** `direct.py` lines 1781–1793. `old_eff.cleanup()` is called with no try/except while unvisited effects are retired, after hooks, locals and handlers are committed but before providers and children are reconciled. In the `visited_ek is None` branch, `fiber.effects` is not cleared when a cleanup raises.
- **Violated invariant:** effect and cleanup failures leave the root usable (design line 307); resources are released exactly once.
- **Reproduction (r3, "removed-effect cleanup"):**
  1. A conditional `use_effect` whose cleanup raises.
  2. Flip the condition to false.
  3. The flush raises `cleanup boom` and the root is fault-retired, with the UI never patched (`show:True`).
  4. The cleanup runs **twice**: once during commit, and again in `_unmount_fiber_subscriptions_and_effects` because `fiber.effects` still holds it.
- **Impact:** a misbehaving cleanup retires the root. Even if P2-3 is fixed, the fiber stays half-committed and the cleanup runs twice.
- **Required correction:** postpone retiring cleanups for removed effects to the post-commit effect pass, or wrap each one. Collect the errors into the flush's effect errors, set `cleanup = None` before calling, and always clear or pop the entry first.
- **Closure test:** r3's removed-effect case. Expect the UI to show `show:False`, the root usable, and exactly one cleanup invocation.

### [P2-5] A child component appearing during an update that fails its first render retires the whole root

- **Location:** `direct.py` line 1713 (`if is_initial: raise`), reached from `_mount_emitted_item` (2090–2096) during an update. The raw exception is not a `_BodyExecutionError`, so line 1598 fault-retires.
- **Violated invariant:** a component-body exception on update leaves the old UI live and the root is not retired (design line 296–300).
- **Reproduction (r6):** `with CBox(): if show: flaky()`, where `flaky` raises. `set_show(True)` gives `retired_on_fault=True` and disposes the root. Later toggles are ignored.
- **Impact:** any conditional or keyed child whose first render raises (for example a lookup on new data) destroys the window, unlike Transactional.
- **Required correction:** only the root mount should propagate raw. Pass an `is_root_mount` flag, or wrap with `_BodyExecutionError` whenever `self._root_fiber is not None`. Then unwind the partly mounted child, which is covered by P2-2.
- **Closure test:** r6. Expect the root not retired, the UI unchanged, and the child mounting after the cause is removed and the flag toggled.

### [P2-6] A setState called during render is lost: the hook value commits but the fiber never re-renders

- **Location:** `direct.py`. `_StateHook._set` (131–140) marks the fiber dirty during its own body. The successful commit then sets `fiber.dirty = False` and `fiber.dirty_slots.clear()` (1725–1726), and the flush loop skips the fiber (`not fiber.dirty`, 1579).
- **Violated invariant:** preserving authored-source behavior, and parity with Transactional. Dirty work must never be silently dropped.
- **Reproduction:** `if x == 1: set_x(2)`.
  - Direct (r10): renders `x:1`, hook value `2`, 0 dirty, 0 posted.
  - Transactional (r10_tx): commits `x:2`.
- **Impact:** the committed state and the UI diverge, and no further flush is scheduled.
- **Required correction:** snapshot `dirty_slots` and `dirty` at the start of the body. On commit, clear only the slots that existed at entry, and keep the fiber in `_dirty_fibers` if new dirt arrived during the body.
- **Closure test:** r10 in Direct. Expect `x:2`.

### [P2-7] External-store notifications delivered while subscribing are dropped (value read before subscribe, render-thread fence)

- **Location:** `direct.py` lines 758–768: `cur_val = result.get()` comes before `result.subscribe(on_change)`. A delivery on the render thread before commit is then fenced out by `fiber.hooks.get(slot_key) is not entry` (753). There is no re-read after commit.
- **Violated invariant:** parity with Transactional external-store semantics. A store change must never be lost while a subscription is open.
- **Reproduction:** a store that publishes when first subscribed, like a lazily activated source.
  - Direct (r12_direct): renders `v:inactive` while the store is `live`, with 0 pending.
  - Transactional (r12_tx): commits `v:live`.
  - Writes from another thread between `get()` and `subscribe()` fall into the same window.
- **Impact:** the UI stays stale until some unrelated change, on mount and on every rebind from S1 to S2.
- **Required correction:** after committing the tentative subscriptions (1731–1733), call `entry.get()` again. If it differs from `last_value`, mark the slot dirty and schedule. Alternatively, subscribe first and then read.
- **Closure test:** r12_direct. Expect `v:live`, both on mount and after a rebind.

### [P2-8] Host roots are never told about a Direct fault retirement: the host stays open, the store stays open, and later updates are silently ignored

- **Location:** `DirectRenderContext._fault_retire` (1611–1619) has no callback to the host.
  - In pyrolyze-qt6 `native_host.py`, `QtRoot.post_flush.run` and `_retire` never observe `context._retired_on_fault`.
  - The same pattern appears in pyrolyze-tk `TkRoot` and pyrolyze-dearpygui `DpgRoot`.
- **Violated invariant:** design §4.7 line 306: fault retirement "closes the host, and re-raises so the caller knows a fresh root is required." Also: no closed root may still hold resources.
- **Reproduction (r7, Qt):** fault retirement is triggered through P2-3 symptom A. Afterwards:
  - `QtRoot.closed` is False.
  - The `AppContextStore` `_closed` is False, so sessions such as GRIP stay open.
  - `host.root_node` is still set.
  - `root.widget` refers to a deleted QObject (`isValid False`).
  - The exception is only logged by `QtUiPoster`.
  - `set_v(2)` is silently ignored. Resources are released only on a later explicit `root.close()`.
- **Impact:** the app keeps running with a dead root and leaked app contexts. The caller cannot tell, short of reading private fields.
- **Required correction:**
  - Add a retirement notification, for example an `on_retired` callback or a check in the host's flush wrapper.
  - Each of QtRoot, TkRoot and DpgRoot runs its `close()` path when the context retires on a fault: close app contexts, clear `root_node`, close the host.
  - Expose a public `retired` flag.
- **Closure test:** r7 for each backend (Qt offscreen, Tk, DPG RecordingDpgHost). After a forced fault, expect `root.closed`, the store `_closed`, and `host.root_node is None`.

### [P2-9] `TkRoot` polling stops for good after any flush exception, so off-thread updates stall and are applied out of order

- **Location:** pyrolyze-tk `src/pyrolyze_tk/native_host.py`.
  - `TkRoot._poll` calls `self.drain()` before rescheduling. `drain` → `_run_flush` lets flush exceptions propagate.
  - When one does, `_poll_job` stays `None` and is never re-armed.
  - Posts from other threads only enqueue (`post_flush` schedules `after(0)` only on the UI thread).
- **Violated invariant:** cross-thread delivery must not stall. This also breaks the promise that a body exception recovers on the next update.
- **Reproduction (r9):**
  1. A worker thread calls `set_x(1)`, the body raises, Tk reports it, and `poll_job=None`.
  2. Worker `set_x(2)` stays queued (`queued=1`) and is never delivered.
  3. A later UI-thread `set_x(3)` drains the stale queued write after it, and the UI renders `x:2`. The final state reverses the real-time order of the writes.
- **Impact:** GRIP- or worker-driven Tk apps freeze after a single transient error, and updates are reordered. `TkRoot` is new in this range and shared with Transactional Tk.
- **Required correction:** in `_poll`, reschedule in a `finally`. In `drain`, catch per flush, report via `report_callback_exception` or a logger, and continue, matching `QtUiPoster._deliver`.
- **Closure test:** r9. Expect `poll_job` re-armed, `set_x(2)` delivered to show `x:2`, and then `x:3` after the UI write.

### [P2-10] A worker-thread setState in DearPyGui Direct recurses until RecursionError

- **Location:**
  - pyrolyze-dearpygui `native_host.py`: `DpgRoot.post_flush` runs the callback synchronously on the calling thread.
  - `direct.py` 131–135: `_StateHook._set` re-posts through `post_if_off_render_thread`, and the same applies to `on_change` (749) and `_DirectSlotContext.invalidate` (467).
  - `post_if_off_render_thread` (1480–1485) treats any poster as a thread hop, so the callback re-enters itself forever on the worker thread.
- **Violated invariant:** off-render-thread delivery must reach the render thread exactly once.
- **Reproduction (r8):** with a RecordingDpgHost, a worker thread calls `set_count(1)`. Result: `RecursionError: maximum recursion depth exceeded`, and the label is unchanged.
- **Impact:** any threaded source (GRIP or worker) crashes the update on DPG Direct roots.
- **Required correction:** `DpgRoot` must marshal to the DPG render thread through a thread-safe queue drained by the frame loop, like `TkRoot`. Separately, `post_if_off_render_thread` must not re-post from inside a posted callback, for example via a guard flag.
- **Closure test:** r8. Expect the worker setter to return, and the label to read `Win 1` after the render loop drains.

### [P3-1] `mount()` after `unmount()` returns normally, leaves the context closed, and leaks the new tree (previously noted (b), confirmed and extended)

- **Location:** `direct.py`. `mount` (1499–1555) does not check `_closed` or `_retired`. Its `finally` calls `unmount()`, which returns early because `_retired` is True (1626–1627).
- **Reproduction (r4):**
  - The second mount returns with `closed=True retired=True`.
  - The setter posts nothing.
  - The second mount's effects never run.
  - After the next `unmount()`, the second widget is still `disposed=False`. It is never released, which `Runtime_Modes.md` "Known issues" does not mention.
- **Why P3 and not higher:** the path is documented API misuse with a stated workaround.
- **Required correction:** `mount` raises `RuntimeError` when `_closed` or `_retired`, before allocating anything.
- **Closure test:** r4. Expect the second mount to raise and allocate nothing.

### [P3-2] `_DirectSlotContext` lacks `current_generation_id` (previously noted (c), confirmed)

- **Evidence:** comparing public attributes against `SlotRuntimeContext` (`runtime/context_state_lcm/_support.py:163`) gives `missing in direct: ['current_generation_id']`.
- **Consequence:** a custom hook that calls it gets an AttributeError, reported as a body error.
- **Required correction:** add the method, backed by a per-context flush counter.
- **Closure test:** a slotted hook calling it in both modes.

### [P3-3] `direct.py` emits no trace records (previously noted (d), confirmed)

- **Evidence:** `grep -c -i trace direct.py` gives `0`. `runtime/trace.py` is used by the Transactional `render_context.py` and `mount_reconciler.py`.
- **Consequence:** the flush, reconcile and fault-retirement transitions above (P2-1 to P2-5) cannot be observed with `PYROLYZE_TRACE`, so they are hard to diagnose in the field.
- **Required correction:** emit flush, reconcile, body-error and fault-retire records.
- **Closure test:** a trace-capture test that checks for those channels.

### [P3-4] Fiber `depth` is not tree depth, so the flush batch is not parent-first and removed children render with stale props

- **Location:** `direct.py` 1897–1899: an owner that is a `_NativeFiber` gives `next_depth = 1`. Batch ordering relies on `sorted(..., key=depth)` (1574).
- **Reproduction (r11):**
  - `list_view` and its `row` children both have depth 1.
  - In one flush, row "b" has its own update and the parent removes "b".
  - In 19 of 30 trials the removed row rendered (patching natives) before the parent unmounted it.
- **Consequence:** nondeterministic extra renders with stale props, plus wasted native writes. A body that is only valid for current data may raise an error that Transactional would not.
- **Required correction:** set `depth = parent_component_depth + 1` (carry it through native and group owners).
- **Closure test:** r11. Expect "b not rendered" in every trial.

## 2. Invariant analysis

**State machine of `DirectRenderContext`**

| Flag | Meaning |
|---|---|
| `_active_operation_depth` | operation in progress |
| `_rearm_flush` | dirty requests arrived during an operation |
| `_flush_posted` | a flush has been posted |
| `_closed` | context closed |
| `_retired` | teardown done |
| `_retired_on_fault` | retired because of a fault |

Reachable states:
- Idle-open
- Operating (depth > 0)
- Operating with close pending (`_closed` while depth > 0; teardown at depth 0 from `finally`)
- Retired (closed and retired)
- Fault-retired (all three flags set)

**Transitions verified as sound:**
- **Reentrant flush.** A flush call during depth > 0 sets `_rearm_flush`, and the outer `finally` posts exactly once. This matches the nested test in the suite.
- **Close during a flush or effect.** The flush is deferred, then torn down once, guarded by `_retired`.
- **Repeated `unmount`.** Idempotent.
- **Stale replaced-subscription delivery.** Fenced by `entry.active` and hook identity.
- **Off-thread setter after close.** Fenced on the render thread by `_closed` / `fiber.unmounted`.
- **`_fault_retire` calling `unmount()` at depth > 0.** It returns early, and the flush `finally` performs the teardown once.

**New stuck or false states that Transactional does not have:**
- Committed parent with a half-applied native subtree (P2-1).
- Orphaned nodes and fibers outside every owner (P2-2).
- Live root after a native fault, with dirty work dropped (P2-3 B).
- Retired root after an effect error (P2-3 A), a cleanup error (P2-4), or a new-child body error (P2-5).
- Committed hook value never rendered (P2-6).
- Open subscription with a stale value (P2-7).
- Host open while its context is retired (P2-8).
- Off-thread queue with no drainer (P2-9).
- Infinite re-post (P2-10).
- Closed context holding a live tree (P3-1).

**Fail-closed direction:**
- P2-3 B, P2-6, P2-7 and P2-9 lose progress silently and give the caller no recovery signal.
- P2-3 A, P2-4 and P2-5 retire when the design promises recovery.

**Qt batched disposal (e59f9b8):**
- **Mechanism:** the top-most member of the batch is disposed, and descendants whose QObject or layout `parentWidget` chain reaches a disposing member are skipped. Disposal stays deferred until after `direct_sync_children`.
- **Checks:**
  - Invalid objects are filtered out.
  - A layout's held widgets are children of its parent widget, so they are covered by the ancestor rule or by `_dispose_widget`'s layout drain.
- **Conclusion:** no defect found. Transactional teardown semantics hold: the full pyrolyze-qt6 suite passes (463).

**Provider subscriber sets:**
- Unmounting discards the fiber from the provider's subscribers. Removing a provider clears its subscribers and marks them dirty.
- Keyed reorder keeps provider identity because `key_path` carries the key.
- No leak observed beyond the orphaned fibers in P2-2.

## 3. Risks and next action

**Residual risks not exercised:**
- User window-close paths in DearPyGui.
- Remount faults inside `after_swap`, where `_unmount_node_subtree` has already fired on the old node before `direct_create_node` raises.
- `_pending_effect_fibers` left behind after a failed bare-context mount.
- Unbounded growth of `keyed_prev_values` for removed outer keys.

These are hypotheses, not findings.

**Next action:**
- Fix P2-1 to P2-10 as specified, landing the r1–r12 scripts as Direct regression tests (fake engine, plus one per backend for P2-8 to P2-10).
- Then run a focused re-review of the error and resource-commit paths: `_reconcile_children`, `_mount_emitted_item`, the flush error classifier, and the host retirement hooks.
- P3s may follow separately.
- **Pre-commitment:** I pre-commit to GO on a revision that resolves P2-1 through P2-10 as specified, each with its closure test.
