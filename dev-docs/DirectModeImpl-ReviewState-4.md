# Direct Mode Implementation — STATE-AXIS RE-VERDICT, ROUND 4 (after the third remediation round)

**Review object:** Direct Mode implementation at bases pyrolyze 7424f35, pyrolyze-qt6 8fec5ce, pyrolyze-tk fdb274f, pyrolyze-dearpygui 00a573e, plus the uncommitted remediation patch, reviewed from the frozen snapshot `review-snapshot-r4`.

**Baseline:**
- **Integrity:** the prescribed `MANIFEST.sha256` check printed nothing at the start and nothing at the end.
- **Code read:**
  - Changes since round 3 were found with `diff -rq` / `diff -u` between `review-snapshot-r3` and `review-snapshot-r4`.
  - All other sources were read from `$S4`.
- **Code run:**
  - All code ran with `PYTHONPATH=$S4/pyrolyze/src:$S4/pyrolyze-qt6/src:$S4/pyrolyze-tk/src:$S4/pyrolyze-dearpygui/src` under `<workspace>/pyrolyze/.venv/bin/python`.
  - `pyrolyze.__file__` resolved under `$S4` in every repo, and the harness asserts that `direct.py` loads from `review-snapshot-r4`.
- **Scripts:** in `<scratchpad>/review-state-r3/repro/`, run with `review-state-r3/run.sh` (Direct) and `run_tx.sh` (Transactional), both repointed to `$S4`.

**Date:** 2026-12-09
**Axis:** State. The same round-3 State reviewer, context intact, independent and read-only. Filed verbatim by the lane owner.

**Verdict: GO.** 0 P0, 0 P1, 0 open P2. Open P3s:
- **New:** P3-7.
- **Carried and deferred:** P3-6, generation id, trace records.

Every round-3 State P2 (P2-12, P2-13, P2-14, P2-15) and P3-5 is verified closed by re-running the original reproductions. There is no new architectural root cause.

---

## Prior-finding closure table

"Verified" means the original round-3 reproduction was re-run on `$S4`.

| ID | Disposition claimed | Verified on corrected tree | Status |
|---|---|---|---|
| P2-12 (remount: replacement create fault runs `on_unmount` twice) | R19 | `n2_remount_fault.py`, all six scenarios, including "replacement create faults", print `violations=none`. That means per native object: `on_unmount` ≤ 1 and paired with `on_mount`, dispose exactly once, `event_nodes=0`. | Closed |
| P3-5 (unpaired `on_unmount` on fault paths) | R19 | Two scripts cover it: `n2_remount_fault.py` (the after_swap recreate k1/k2, sync and fire_on_mount scenarios) and `n2b_new_subtree_fault.py` (create k1, create k2, sync). Every scenario gives `violations=none`. | Closed |
| P2-13 (retained subscription `last_value` committed during body) | R20 | `n4_sub_dirt_lost.py` in Direct gives `['v:1 u:1', 'inner-v:1']`, the same as Transactional (`run_tx.sh`). | Closed |
| P2-14 (re-armed flushes nest on a synchronous poster; `RecursionError` retires the root) | R21 | `n5_sync_poster_chain.py` gives `limit=400: final text=n:400`, nested depth 1. `n5b_dpg_chain.py` on the real `DpgMountableEngine` gives `direct chain finished; label = Win 400`, matching Transactional. A residual case where every pass raises is filed as P3-7. | Closed |
| P2-15 (DearPyGui `run()` segfaults after host close inside the loop) | R22 | `n1b_dpg_run_shown.py` (shown viewport): `fault` and `nofault` both print `run() returned cleanly`, rc=0. `n1_dpg_run_after_fault.py fault` gives rc=0. `n1 nofault` (show_viewport=False) still aborts, but inside DearPyGui's first `render_dearpygui_frame` while `host started: True root closed: False`, before any close. That abort is independent of our loop, as the drafter stated. | Closed |
| P3-6 (`keyed_prev_values` growth) | Deferred | `n3_keyed_prev_growth.py` still gives 202 entries for 1 live key. | Open (P3, deferred) |
| Generation id / trace records | Deferred | Unchanged. | Open (P3, deferred) |
| P2-11 and earlier closures | Closed | Re-ran `r13`, `r13b`, `r1`, `r2`, `r3`, `r5`, `r7_qt_fault_inject`, `r7_tk_dpg_fault_inject`, `r8`, `r9`, `r10`, `r12_direct`, `r15`, `r16` and `r17`. Every output matches its closed state. One cosmetic difference: r2 reads `c:1` instead of `c:0` from widgets that are already released. The root is still retired, 0 undisposed, 0 event nodes, no double dispose. | Closed (no regression) |

## Changed-range analysis

Files changed between r3 and r4:
- pyrolyze: `mountable_engine.py`, `direct.py`, `test_direct_mode_failures.py`, `test_direct_mode_parity.py`, `docs/user/Runtime_Modes.md`, and the new dev-docs.
- pyrolyze-qt6: `native_host.py`, `test_direct_mode_qt.py`.
- pyrolyze-dearpygui: `native_host.py`, `test_direct_mode_dearpygui.py`.
- pyrolyze-tk: no changes.

**R19 (engine `direct_remount_node`, new `direct_release_unmounted`, `direct.py` `_unfired_nodes`, `_fire_on_mount`, `_release_native`)**
- The replacement is now built before the old subtree's `on_unmount` runs.
- A held replacement `on_mount` now fires in a `finally` around `after_swap`.
- A node whose own `on_mount` never fired is released without its own `on_unmount`; its fired children still unmount.
- **Identity tracking holds.** An unfired node can only be reached as a root of `_live_native_roots`. Under a fired parent it is never in `child_nodes`, because each parent syncs its children before firing its own `on_mount`, and recreated children are synced into the remounted container only after the whole recreate. Teardown and a failed mount clear `_unfired_nodes`.
- **Transactional is untouched:** both engine methods are `direct_*` only.
- **Observable ordering change:** the replacement constructor runs before the old subtree's `on_unmount`. This is allowed by R19 ("or create the replacement before…"). The design-doc wording at `DirectModeDesign.md:239` is out of scope.

**R20 (`stage_subscription_value`, committed on body success)**
- Localized, and it addresses P2-13.

**R21 (`run_pending_invalidations` loops `_flush_pass`; only `_NativeFault` or deferred disposal retires; DearPyGui queues while mounting and drains after publishing)**
- **Judged deviation: chains run within one flush call on Qt and Tk.**
  - `n6_async_chain.py` under an asynchronous poster gives, for a 50-step chain, `poster deliveries=1` in both Direct and Transactional.
  - So event-loop starvation under re-armed chains is now parity with Transactional, not a new Direct behaviour.
  - An unbounded chain freezes the loop in both modes, the same as r14's always-set body.
  - A close from inside an effect sets `_closed`. The loop exits and `_flush_pass` then runs `unmount()`.
  - A host `close()` issued from a nested event loop (a Qt modal) is deferred by `QtRoot` until the outermost flush returns. This matches Transactional.
- **Residual (P3-7):** a pass that raises still hands its re-armed work to the poster from inside the host's synchronous `_run_flush`.
- **New "unexpected exception" path (residual risk, not a finding):** a non-native exception that escapes the render pass is now reported without retiring. In principle a non-native error mid-reconcile could leave a partly applied tree with the parent's dirt already cleared. I found no reachable trigger:
  - `values_equal` swallows comparison errors.
  - Mount-point resolution swallows its errors.
  - Bodies are isolated per component.
  - The nesting that produced `RecursionError` is gone.
  - The dispositions require this classification.

**R22 (`NativeDearPyGuiHost.closed`)**
- `close()` sets the flag first. `run()` checks it before each `is_dearpygui_running()` and after the frame callbacks.
- A close made inside `render_dearpygui_frame` is caught by the `while not self.closed` check before the next `is_dearpygui_running()` call.

**Code P3-6 fix**
- Qt and DearPyGui `mount_root` now resolve the mode before creating the host. This is trivial and confined to those functions.

**R18 (other axis), state effects**
- Effect entries carry `has_run` and `ran_deps`, so work scheduled by an earlier render in the same flush is not lost.
- Cleanup stays single-owned: it is carried on the entry and cleared before it runs.
- A body that raises does not commit its staged entry.
- No state defect found.

**New architectural root cause:** none.

## 0. Evidence base

| Repo | Direct Mode test files | Full suite |
|---|---|---|
| pyrolyze | 32 passed | 1274 passed, 6 skipped |
| pyrolyze-qt6 | 7 passed | 466 passed |
| pyrolyze-tk | 6 passed | 68 passed, 1 skipped, 1 xfailed |
| pyrolyze-dearpygui | 13 passed | 54 passed, 14 skipped |

These match the lane owner's and drafter's counts.

**Original reproductions re-run:**
- Round 3: `n1`, `n1b`, `n2`, `n2b`, `n3`, `n4`, `n5`, `n5b`; `n4`, `n5` and `n5b` were also run under Transactional.
- Earlier rounds: as listed in the closure table.

**New this round:**

| Script | Purpose | Result |
|---|---|---|
| `n6_async_chain.py` | Event-loop yielding under re-armed chains, both modes | Parity |
| `n7_raising_chain.py` | Every pass both re-arms and raises; synchronous fake poster | P3-7 |
| `n7b_dpg_raising_chain.py` | Same on the real `DpgMountableEngine`, both modes | P3-7 |

## Problem, requirement provenance, and scope

**Requested outcome (unchanged):** an opt-in Direct Mode on the shared lowering, for Qt, Tk and DearPyGui, with Transactional unchanged. Its failure promises:
- Body errors keep the old UI and recover.
- Other dirty components still render.
- Effect and subscription failures leave the root usable.
- Native faults retire the root, release every resource exactly once, and close the host.

**Remedies:**
- R19–R22 each trace to a filed finding and a RemPlan-3 disposition.
- Each is localized: engine `direct_*` methods, `direct.py`, DearPyGui and Qt `mount_root`/`run()`.

**Transactional-visible shared changes:**
- DearPyGui `DpgRoot._mounting`, and the drain after mount in both modes. Authorized by R21, which requires that `mount_root` not fail on a mount-time update in either mode.
- Mode resolved before host allocation (Code P3-6, "fix if cheap").
- No unauthorized expansion, no new dependency, no unsupported prerequisite.

## 1. Findings

### P3-7 — A raising pass hands re-armed work to a synchronous poster from inside the host's active flush; a long chain of raising steps still nests and retires the root on DearPyGui

**Location:**
- `direct.py`, `_flush_pass` `except BaseException:` branch, which calls `_finish_operation()` and through it posts to the flush poster.
- `pyrolyze-dearpygui/src/pyrolyze_dearpygui/native_host.py`, `DpgRoot.post_flush`, which runs synchronously on the render thread when not mounting, even while `_flush_depth > 0`.

**Violated invariant:** R21's "never nest a re-armed flush inside an active operation". The `DirectRenderContext` operation has ended, but the host's `_run_flush` frame is still on the stack.

**Reproduction:** each step's effect both calls `set_n(n + 1)` and raises.

| Script | Mode | Result |
|---|---|---|
| `n7b_dpg_raising_chain.py` (real DearPyGui engine) | Direct | `setter raised RecursionError \| root.closed = True \| retired_on_fault = True` |
| `n7b_dpg_raising_chain.py` | Transactional | `setter raised ExceptionGroup \| root.closed = False` |
| `n7_raising_chain.py` (fake engine) | Direct | nested depth 247, retired |
| `n7_raising_chain.py` (fake engine) | Transactional | nests to depth 194 and stops at `n:193`, not retired |

**Impact:** bounded.
- It needs a few hundred consecutive effect runs that each both set state and raise.
- Transactional also degrades on the same input; Direct differs by retiring the root and closing the host.
- Qt and Tk are unaffected because their posters are asynchronous.

**Required correction:** have `DpgRoot.post_flush` queue while `_flush_depth > 0` and drain after the outermost `_run_flush`. This is R21's second option, already used for `_mounting`.

**Closure test:** `n7b` in Direct; the root is not retired and nested depth stays ≤ 2.

**Not architectural.**

### Carried, deferred (P3)
- P3-6: `keyed_prev_values` growth.
- `current_generation_id` missing on the Direct slot context.
- No trace records from `direct.py`.

## 2. Invariant analysis

**Exactly-once release and lifecycle pairing: hold.**
- Native faults were injected at create, sync, fire_on_mount, unmount and remount replacement, during update, remount and new-subtree mount (`n2`, `n2b`, `r13`, `r13b`, `r15`).
- Every native object gets `on_unmount` ≤ 1, equal to its `on_mount` count. Every object is disposed exactly once, and 0 event nodes remain.

**Drafter's earlier limit:** still not reachable in practice, as argued in round 3.

**Dirt preservation:** holds.
- R20 closes the subscription gap.
- The R2, R6, R7 and R13 behaviours are unchanged (`r1`, `r10`, `r12`).
- R18 keeps pending effect work across re-renders within a flush.

**State machine:**
- The `_flush_pass` loop is monotone. It stops on close or retirement.
- On a successful pass, a deferred `unmount()` runs at depth 0.
- A raising pass decrements the depth and re-posts its leftover work before propagating.
- A nested `run_pending_invalidations` (a Qt modal) re-arms and is consumed by the outer loop.
- No stuck state found.

**Fail-closed direction:**
- Only native faults (`_NativeFault`, or a raising deferred disposal) retire the root.
- A `RecursionError` from deep nesting can still surface through an engine call as a fault (P3-7).

**Cross-thread delivery and close:**
- Qt, Tk and DearPyGui deliver queued work in order and survive failing flushes (`r8`, `r9`, `r17`).
- DearPyGui `run()` exits cleanly after a fault-retire or an in-frame close (`n1b`).

## 3. Risks and next action

**Next action:** GO for the State axis. P3-7 can be fixed cheaply in `DpgRoot.post_flush` or recorded as a follow-up. P3-6 and the documented deferrals stay as recorded.

**Residual risks, not findings:**
- A non-native exception escaping mid-reconcile is now reported without retiring, so it could leave a partly applied tree with the parent's dirt cleared. No reachable trigger was found.
- `QtRoot.close()` / `DirectRenderContext.unmount()` called from a non-render thread while idle would tear down off-thread. No thread-safety is claimed for these calls.
- A raising `_dispose_mountable` in the base engine's `_dispose_deferred` aborts the rest of its batch. This was not shown to be reachable with the shipped backends.
