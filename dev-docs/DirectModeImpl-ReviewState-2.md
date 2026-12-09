# Direct Mode Implementation — STATE-AXIS RE-VERDICT (Round 2)

**Review object:** the Direct Mode implementation at pyrolyze 7424f35, pyrolyze-qt6 8fec5ce, pyrolyze-tk fdb274f and pyrolyze-dearpygui 00a573e, plus one uncommitted remediation patch. It was reviewed from the frozen snapshot `<scratchpad>/review-snapshot-r2`. Round-1 reviewed revision: pyrolyze 7ccce3b, pyrolyze-qt6 e59f9b8, pyrolyze-tk fdb274f, pyrolyze-dearpygui 00a573e.

**Baseline:**
- **Integrity at start and end:** the prescribed `MANIFEST.sha256` check printed nothing both times.
- **Patch reproduction:** each base was extracted with `git archive`, `$S2/patches/<repo>.diff` was applied with `git apply`, and the listed untracked files were copied in. `diff -rq` against `$S2` showed MATCH for all four repos, so the snapshot is exactly base plus patch.
- **How code was read:** committed changes since round 1 were read with `git diff 7ccce3b 7424f35` and `git diff e59f9b8 8fec5ce`. All other sources were read from `$S2`.
- **How code was run:** all code ran with `PYTHONPATH=$S2/...`. Module paths printed for `pyrolyze.runtime.direct`, `pyrolyze.backends.mountable_engine`, `pyrolyze_qt6`, `pyrolyze_tk` and `pyrolyze_dearpygui` all resolve under `$S2`. The harness also asserts this.

**Date:** 2026-12-09
**Axis:** State. Independent, adversarial, read-only. Filed verbatim by the lane owner.

**Verdict: NO-GO.** 0 P0, 0 P1, 1 open P2 (new: P2-11, a remaining exactly-once release defect in the area R3 changed), 2 open P3 (P3-2 and P3-3, documented and not part of this patch). All ten round-1 P2s are verified closed, and so are P3-1 and P3-4. I pre-commit to GO on a revision that resolves P2-11 as specified, with its closure test.

---

## Prior-finding closure table

"Verified" means I re-ran my original round-1 reproduction on `$S2` (copies in `.../review-state/repro2/`, run with `repro2/run.sh`). Where a round-1 trigger no longer reaches the path it was written for, because another fix reclassified it, I added a fault-injection script that does. The table says when.

| ID | Disposition claimed | Verified on corrected tree | Status |
|---|---|---|---|
| P2-1 | R2 | r1: the failing flush now gives `['child:0','x:1','y:0']`. After y=1 it gives `['child:1','x:1','y:1']`, which is the expected state, and after y=2 `['child:1','x:1','y:2']`. Not retired. | Closed |
| P2-2 | R3 | **r1b:** nothing left undisposed outside the tree, before or after unmount. **r1c:** effect log `['subscribe','unsubscribe']`. **r5:** all three variants dispose every widget, leave `event_nodes=0` and `closed=True`, and do not set the root. **Fault paths:** r6b no longer faults (R4), so r13 (new child fault-injected after another new child) and r2 were used; both leave nothing undisposed, 0 event nodes, and no double dispose. One residual double release remains; it is filed separately as P2-11. | Closed (residual → P2-11) |
| P2-3 | R1 | **r3:** one failing effect leaves the root live, and `set_v(2)` renders `v:2`. **r2:** the root body error and the native fault together give `ExceptionGroup[root body boom, unsupported prop]` and `retired_on_fault=True`. Across three runs nothing was left undisposed, there were 0 event nodes and no double dispose. | Closed |
| P2-4 | R5 | r3, removed-effect case: the UI shows `show:False`, the root stays live, and the cleanup is invoked once. | Closed |
| P2-5 | R4 | r6: the root is not retired. After the cause is removed and the flag toggled, the output is `show:True ['flaky-ok']`. | Closed |
| P2-6 | R6 | r10: renders `x:2`, the same as Transactional. | Closed |
| P2-7 | R7 | r12_direct: `v:live`, the same as Transactional. | Closed |
| P2-8 | R8 | The original r7 trigger (an effect error) is no longer a fault (R1), so it now correctly leaves the root live. A native fault was injected instead (`direct_patch_props` raising): r7_qt_fault_inject and r7_tk_dpg_fault_inject. Qt, Tk and DPG all show `root.closed True`, store closed, `root_node None`, 0 event nodes, and DPG drain unregistered. | Closed |
| P2-9 | R9 | r9: the poll is re-armed (`after#16`), the worker's `set_x(2)` is delivered (`x:2`, 0 queued), and the UI's `set_x(3)` then gives `x:3`, so order is kept. | Closed |
| P2-10 | R10 | r8: the worker setter returns OK. `run_frame_callbacks()` then gives `Win 1`, and after close the drain is unregistered. r17 shows the drain survives a failing flush and keeps queued order. | Closed |
| P3-1 | R11 | r4: the second `mount()` raises `RuntimeError` ("closed; create a new DirectRenderContext") before allocating anything. | Closed |
| P3-2 | Not in patch (documented known issue) | Not re-run. The code is unchanged in this area. | Open (P3, non-blocking) |
| P3-3 | Not in patch (documented mode difference) | Not re-run. The code is unchanged in this area. | Open (P3, non-blocking) |
| P3-4 | Folded in | r11: depths are now 1, 2, 3, 4, 5, and "b not rendered" in 30 of 30 runs. | Closed |

## Changed-range analysis

**Operator commits:**
- **pyrolyze 7424f35** (6 lines): `reassert_value_props` and `_node_has_value_props` now skip effective props that are not in `node.element.props`.
- **pyrolyze-qt6 8fec5ce:** adds `host=` to `mount_root`, and creates the store before the mode branch so Direct and Transactional share it.
- Neither has a direct effect on any state finding.
- **Untested hypothesis:** R12's `_recreate_natives` re-creates children with props taken from `effective_props`. That makes `element.props` equal to the effective props, so a value prop that was declared earlier but is now omitted would count as "declared" again after a container remount. That could partly undo 7424f35 for re-created nodes. I did not build a reproduction, so this is not a finding.

**Remediation patch: pyrolyze `direct.py` (about 1,400 changed lines)**
- **Flush errors classified by origin (R1):** a new `_NativeFault` wrapper around every `direct_*`, `engine.unmount`, `_sync_native_parent` and `on_root_replaced` call. A `_render_dirty_fibers` pass collects body, effect and teardown errors into the attempt log, and `_raise_collected` reports them.
- **Per-child isolation (R2/R4):** `_update_child_component` and `_mount_child`.
- **Release when a pass fails (R3):** release happens on publish-failure. The new pieces are `_discard_children`, `_release_fiber`, `_live_native_roots` (which uses `engine.direct_is_live`), and `_discard_failed_mount`.
- **Dirty snapshot at body entry (R6):** dirty slots are snapshotted when the body starts.
- **Store re-read after commit (R7).**
- **Retirement notification (R8):** `on_retired`, `set_on_retired`, and the public `retired` and `retired_on_fault` properties.
- **Re-post guard (R10):** `_posted_callback_threads`.
- **Mount guard (R11).**
- **Other-axis items:** fiber-preserving container remount through `_recreate_natives` (R12), provider hook-slot marking (R13), slot-local tokens (R14), and the container diagnostic (R15).
- **Depth fix:** `_NativeFiber.depth` was added for P3-4.

**Remediation patch: `mountable_engine.py`**
- Adds `direct_collect_lifecycle_errors` and `direct_is_live`, both used only by Direct (disclosed deviation).
- I judge them in scope and necessary. r16 shows raising `on_mount`/`on_unmount` handlers are reported as effect errors, the root stays live, and each node is disposed once.

**Remediation patch: hosts**
- **Qt:** registers `root.close` as `on_retired`.
- **Tk:** adds `_poll` re-arming in `finally`, and makes `drain` report each failure and continue.
- **DearPyGui:**
  - `DpgRoot` gains a render-thread queue and `drain`.
  - `NativeDearPyGuiHost.run` now runs its own frame loop with `frame_callbacks`.
  - `_retire` unregisters the drain.

**Disclosed deviations, judged:**

| Item | Judgment |
|---|---|
| R1 engine methods | Accepted (see above). |
| R2: a failed child keeps its new args and stays dirty | Sound. r1 recovers on the next parent render. The fiber is not retried within the same flush (`_dirty_fibers.discard`), so no hot loop. |
| R8 public API | Accepted. The interface is the minimal one the design's "closes the host" promise needs. |
| R10 affects Transactional DearPyGui | This is a Transactional behaviour change: off-thread posts now need `host.run()` or `run_frame_callbacks()`. It is authorized by R10, which covers the shared `DpgRoot`. The in-repo examples use `host.run()`, and the drain-continues behaviour is verified by r17. Accepted. |
| P3-4 fold-in | Verified (r11). |

**Residual risks retraced:**

| Risk | Outcome |
|---|---|
| Possible double release while removing old children | **Confirmed.** Filed as P2-11. |
| Remount faults inside `after_swap` | No defect. r15 checked a normal remount and an injected create fault on the second re-created child: every native object is disposed and unmounted exactly once, there are 0 event nodes, and hook state survives the remount (`y:5`). |
| `_pending_effect_fibers` after a failed bare mount | Cleared in `_discard_failed_mount`. Closed. |
| R7 re-read loop | Bounded: the churning store renders twice, against Transactional's once (r14). |
| A body that always calls its own setter | Never terminates in either mode (r14: Direct and Transactional both time out). This is parity, not a Direct defect. |
| `keyed_prev_values` growth | Not touched by the patch. Remains a hypothesis. |
| DPG user window-close | Not touched. Not exercised. |

**New architectural root cause:** none. P2-11 is a bounded ordering defect inside R3's release machinery.

**Is a fresh reviewer needed? Yes, I judge it is.**
- R2, R3 and R12 replace the reconcile, resource-commit, release and container-remount call graph I reviewed in round 1. The new mechanisms are publish-time commit, `_live_native_roots` liveness filtering, and fiber-preserving native re-creation.
- My round-2 work verifies closure of my findings and probes the new paths with fault injection. It is not a full fresh review of those new call graphs.
- P2-11, found in exactly that area, supports the plan's own rule that round 2 should use fresh reviewers there.

## Problem, requirement provenance, and scope

**Requested outcome (unchanged from round 1):**
- Opt-in Direct Mode on the same single lowering, for Qt, Tk and DearPyGui.
- Failure promises: body errors recover, other dirty components still render, effect failures leave the root usable, and native faults retire the root cleanly with every resource released exactly once.

**Scope of the patch:**
- All patch changes trace to remediation dispositions R1–R15 in `DirectModeImpl-RemPlan.md`, which is legitimate round-2 input, or to the two operator commits.
- No dependency or infrastructure changes.
- Changes to Transactional paths (the DearPyGui frame loop and queue, `TkRoot` drain, Qt store creation in 8fec5ce) are authorized by R9 and R10 or were made by the operator.
- I found no unauthorized expansion.

**Non-blocking items left out of the patch:** P3-2, P3-3 and the DearPyGui tag-memoization follow-up are correctly kept out and recorded as non-blocking.

## 0. Evidence base

**Test runs on `$S2`:**

| Repo | Direct Mode tests | Full suite |
|---|---|---|
| pyrolyze | 25 passed | 1267 passed, 6 skipped |
| pyrolyze-qt6 | 6 passed | 465 passed |
| pyrolyze-tk | 5 passed | 67 passed, 1 skipped, 1 xfailed |
| pyrolyze-dearpygui | 6 passed | 47 passed, 14 skipped |

These match the lane owner's and drafter's counts. The pyrolyze golden harness writes `scratch/` and `tests/actual_test_results/`, which the manifest check excludes; the end-of-review integrity check printed nothing.

**Scripts:** all are in `<scratchpad>/review-state/repro2/`.
- **Round-1 originals:** r1, r1b, r1c, r2, r3, r4, r5, r6, r6b, r7, r8, r9, r10, r11, r12.
- **New this round:**

| Script | Purpose |
|---|---|
| r7_qt_fault_inject | Native fault on Qt; host closure |
| r7_tk_dpg_fault_inject | Native fault on Tk and DPG; host closure |
| r13_fault_release_once | Fault during removal or creation; exactly-once checks |
| r13b_on_unmount_twice | P2-11 reproduction |
| r14_loops | Render-loop termination, run in both modes |
| r15_remount | Remount, normal and with an injected fault |
| r16_lifecycle | Raising `on_mount`/`on_unmount` handlers |
| r17_dpg_drain_continue | DPG drain survives a failing flush |

**Output for the new finding:**
- r13: `[fault on 2nd old-child removal] retired_on_fault=True undisposed=[] disposed>1=[('a', 2)] event_nodes=0`
- r13b: `on_unmount calls: {'a': 2, 'd': 1, 'b': 1, 'c': 1} | dispose calls per widget: {'a': 2, ...}`

## 1. Findings

### [P2-11] A native fault while removing old children releases the children already removed a second time (`on_unmount` and dispose run twice)

- **Previously disclosed** by the drafter as a residual risk. Confirmed here.
- **Location:** pyrolyze `src/pyrolyze/runtime/direct.py`.
  - `_reconcile_children` releases dropped children before publishing (lines 2299–2304, `_unmount_child_fiber` at 2703–2714). The parent's native `child_nodes` is resynced only after publishing (2309–2312).
  - When the second removal raises `_NativeFault`, the root teardown (`_fault_retire` → `_teardown` → `_release_fiber` → `engine.unmount(root)`) walks `MountedMountableNode.child_nodes` inside the engine (`_unmount_node_subtree` / `_dispose_node_subtree`). That walk does not apply `direct_is_live`, so it reaches the first, already-released child again.
  - `_live_native_roots` (2726–2758) filters liveness only for the topmost nodes it returns, not for nodes the engine reaches through `child_nodes`.
- **Violated invariant:** "native faults retire the root cleanly with all resources released exactly once" (task authority; design §4.7).
- **Reproduction (r13b):**
  1. A keyed list `["a","b","c"]` of native boxes with an `on_unmount` handler.
  2. Update to `["d"]`, with `engine.unmount` injected to raise on its second call.
  3. Result: `retired_on_fault=True`, `on_unmount` for `a` called **2** times, and `a` disposed **2** times.
- **Impact:**
  - Authored `on_unmount` handlers run twice on the fault path.
  - The backend dispose hook runs twice on an object it has already released. Qt and Tk tolerate this: Qt checks `isValid`, and Tk swallows `TclError`. DearPyGui's `delete_item` on an item it no longer holds may itself raise during teardown.
  - The window is narrow (it needs a native fault mid-removal), but it breaks an explicit guarantee.
- **Required correction:** after a dropped child's native nodes are released, also drop them from their parent native node's `child_nodes`. Alternatively, make the engine's subtree unmount and dispose skip nodes that are no longer registered in `_event_nodes`, which would be a Direct-scoped liveness check. A third option is to resync the parent's attachments before releasing dropped children.
- **Closure test:** r13 and r13b as Direct fake-engine tests, plus the order where the first removal faults. Expect every removed and remaining widget to be disposed exactly once, `on_unmount` exactly once per native object, and 0 event nodes.

## 2. Invariant analysis

**State machine (re-traced)**
- **Flags:** `_active_operation_depth`, `_rearm_flush`, `_flush_posted`, `_closed`, `_retired`, `_retired_on_fault`, and the new `_mounting_root`.
- **States:** Idle-open, Operating, Operating-close-pending, Retired, Fault-retired, and the new Mounting.
- **Transitions:**
  - `mount()` is now legal only from a fresh context. A closed, retired, mounting or mounted context raises before allocating.
  - A failed mount goes straight to Retired with everything released.
  - `_finish_operation` runs the deferred teardown or re-posts at depth 0.
  - A fault retires inside the flush, tears down once (guarded by `_retired`), and then notifies the host.
  - Host `close()` during a flush is deferred by each host's flush depth. A repeated close is a no-op (Qt verified).

**Stuck states from round 1, all verified gone:**
- Committed parent with a half-applied subtree.
- Orphaned nodes and fibers.
- A live root after a fault.
- A retired root after an effect, cleanup, or new-child body error.
- A committed hook value that never renders.
- A subscription that stays stale after a subscribe-time notification.
- A host left open after its context retired.
- A Tk queue with nothing draining it.
- DearPyGui re-posting itself until RecursionError.
- A closed context holding a live tree.

**New mechanisms checked:**

| Mechanism | Result |
|---|---|
| R1: a raising lifecycle handler is an effect error, not a fault | Correct (r16). |
| R2 dirty retention | Error-path dirt is kept and merged with dirt that arrived during the body. A failed fiber is removed from `_dirty_fibers`, so it does not spin within the flush. |
| R3 publish-time commit | Correct for creation-side failures (r13 create fault, r2, r5). Not correct for removal-side partial failure (P2-11). |
| R12 remount re-creation | Preserves hook state and releases each native object once, including under an injected fault (r15). |
| R10 re-post guard and DPG marshalling | A worker post queues. The render thread runs it in order, and the drain continues past a failure (r8, r17). |

**Fail-closed direction:** no path found that invents progress. P2-11 over-releases on an already-retiring root; it does not keep a dead root alive.

## 3. Risks and next action

**Residual hypotheses (not findings):**
- R12 re-creation may promote previously omitted effective props to "declared" props (see Changed-range analysis).
- `keyed_prev_values` growth for removed outer keys.
- DearPyGui user window-close.
- The AppKit host does not register `on_retired`. That host is outside this tuple.

**Next action:**
1. Fix P2-11 as specified and land r13 and r13b as regression tests.
2. Following the plan's round-2 rule and my judgment above, have a fresh State-axis reviewer, who inherits P2-11 and both open P3s, review the rewritten reconcile, release and remount paths (R2, R3, R12).

**Pre-commitment:** I pre-commit to GO on a revision that resolves P2-11 as specified, with its closure test.
