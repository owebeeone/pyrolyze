# Direct Mode Design — SAFETY-AXIS REVIEW, REVISION 2

**Review object:** `dev-docs/DirectModeDesign.md` and its developer README entry at PyRolyze `b2edc925612d9c12c55ce03ad8d72ac94e71e689`, compared with `2aade2d029d733111d91996fc6555c45392c857c`. Revised draft, dated 2026-12-09.  
**Baseline:** The prior Safety report, the merged first-round verdict, and the six pinned reference commits listed below.  
**Date:** 2026-12-09  
**Axis:** Safety. Independent, read-only re-verdict by the original reviewer. Scope limited to the prior Safety findings. No current-round evidence from the parallel axis was used. Filed verbatim by the lane owner.

**Verdict: NO-GO** — Five prior P2 findings close at the design gate. Four prior P2 findings remain open, along with a narrowed P3 provenance finding. P2-5 remains part of the previously identified native ownership architectural root.

## Prior-finding closure

| Prior finding | Status | Evidence from the retrace |
| --- | --- | --- |
| P2-1 · Ambient scope | **Open, narrowed** | §4.1 isolates independently mounted Direct roots, restores A after a raising B, and suspends the frame for PyRolyze-dispatched callbacks. An application-owned Qt callback can still enter a compiled wrapper while A’s ambient frame is active. |
| P2-2 · Flush reentry and retirement | **Open, narrowed** | §4.3 serializes the value 1 → value 2 sequence and defers close. The delivery check still accepts a callback from a retired subscription when its fiber survives a rebind. |
| P2-3 · Keyed identity | **Closed** | §§3.1 and 4.4 give `(team A, member 1)` and `(team B, member 1)` distinct full paths. Reordering preserves those paths and their state. A duplicate inside one inner loop fails before its child patch. Static call sites distinguish separate emissions within the same iteration. |
| P2-4 · Author-value equality | **Closed** | §4.5 uses the existing guarded equality. Both positional tuples and named argument dictionaries retain the same `Arr` object without calling `__eq__`, and treat a distinct `Arr` as changed when its comparison raises. |
| P2-5 · Native adapter ownership | **Open, narrowed** | §4.2 routes a parent-driven Qt layout change through the correct adapter hook and gates Tk and DearPyGui separately. The independently dirty child remount still lacks a specified path back to the native parent’s placement operation. |
| P2-6 · Controlled widget registration | **Closed** | §§4.2 and 4.6 register the prop owner on creation, keep it current, and forget it on replacement. The pinned Qt callback can find that owner after a rejected edit with no flush. In the accepted-edit trace, the posted flush precedes reassertion and Qt skips writing the already-live value. The old object is ignored after replacement. |
| P2-7 · Partial acquisition and failure cleanup | **Open, narrowed** | §4.7 covers fully created child A when child B raises, retires an uncertain root after attachment failure, and drains post-patch actions. Its log starts tracking a native object at completed-node creation, after setters and signal registration can already have failed. |
| P2-8 · Compilation and admission | **Closed** | §2.2 keeps the raising decorator for unmarked modules, missing hooks, and `__main__`. Mode-keyed bytecode and a pre-allocation callable check on the proposed Qt entry reject a Transactional-only component in a Direct root. Older backend capabilities remain subject to the admission gate. |
| P2-9 · Buffered rollback | **Closed** | Appendix A distinguishes discard before native writes, a visible first write when the second fails, and effects after publication. Stronger native atomicity and sibling isolation are outside Pure Direct acceptance. |
| P3-1 · Benchmark provenance | **Open, narrowed** | All 21 timing cells and seven rounded ratios match the saved cohort. The draft still attributes the Transactional slowdown to a specific unrecorded worktree edit. |

## 0. Evidence base

`git rev-parse HEAD` returned `b2edc925612d9c12c55ce03ad8d72ac94e71e689` and `git status --porcelain` was empty before and after review. `git show --stat` confirmed the changed proposal, developer index, and filed first-round artifacts. I read the original Safety report and merged verdict with pinned `git show`, and inspected `git diff 2aade2d b2edc92 -- dev-docs/DirectModeDesign.md dev-docs/README.md` and the complete revised proposal. All reference commits resolved and all four scratch hashes matched the supplied tuple at both checks.

| Reference | Commit |
| --- | --- |
| `pyrolyze-qt6` | `7a71971e1670cb9c2f9fec541a3776000c3a5c93` |
| `pyrolyze-tk` | `e2ff461401cc4afb1bb726c7d344fc4cc6511c24` |
| `pyrolyze-dearpygui` | `ee8b607dc453fc066e2c3101e65fa9b68be852eb` |
| `grip-pyrolyze` | `d4bd9838487e03fc90073eef7098787db7c99808` |
| `grip-py` | `aa3a9e29c0eaa2c3b2482f337ef112d7cbdfccc2` |
| `yidl-lifecycle` | `e247dc9561c9480d6ef1d28079fd394f1659f515` |

Focused source retraces used PyRolyze `api.py:295–339`, `runtime/_equality.py:15–44`, `runtime/context_state_lcm/subscription_binding.py:33–109`, and `backends/mountable_engine.py:394–455, 488–517, 634–752, 842–878, 937–975, 1427–1441, 1498–1520`. Qt references included `engine.py:74–118, 238–271, 432–532`, `native_host.py:164–247`, the `QBoxLayout` catalog entry, and the existing nested-close and controlled-widget fixtures. The Tk, DearPyGui, GRIP, and YIDL checks used the same source paths and ranges recorded in the original Safety report.

Read-only Python compared all numeric timing cells against `scratch/direct-mode-probe/results.json` and recalculated the ratios. The rest of the review was a static contract and source retrace. No runtime tests, benchmarks, or builds were run. No files were changed.

## Problem, requirement provenance, and scope

The operator authorized a focused iteration of the Direct Mode draft to explore faster sparse and bulk rendering while preserving existing behavior. The saved offscreen label and GRIP measurements still support investigating a faster path. The revised plan names future core, Qt, and GRIP implementation work. Those entries describe the proposed implementation and do not authorize edits to those components. The proposal, developer README, and review evidence are the deliverables at this gate.

The open corrections are supported by executable paths already identified in the pinned sources. The decorator can retain its existing error. The current equality helper covers the tested inputs. Subscription liveness can be checked on delivery, and native parent synchronization already has a working adapter dispatch and deferred-disposal model. The remaining gaps do not require dependency changes or an additional implementation gate for this document re-verdict.

### Changed-range analysis

Revision 2 selects startup mode per process and retains mandatory compilation. It replaces the raw Direct body with a transformed execution path, introduces a Qt-first adapter boundary, and confines buffered rollback to research. Those changes resolve the original cross-mode nesting and full rollback counterexamples within the revised scope. The remaining failures are on sequences the new contract still admits. P2-5 refines the original native mutation boundary finding. This focused retrace establishes no new architectural root.

## 1. Findings still open

### [P2-1] An application callback can borrow the active render frame

**Location:** `dev-docs/DirectModeDesign.md:116–122, 156–170`. **Classification:** Existing bounded execution-scope finding.

The Direct compiler and runtime own admission to an authored render. B gets a fresh frame during nested `mount_root`, and listed callbacks invoked by PyRolyze suspend the ambient frame. The proposal also makes the compiled component wrapper emit whenever a frame is active. Consider A pumping Qt from an ordinary Python call inside its component body or a store getter. An application-owned `QTimer.timeout` callback, connected outside the PyRolyze adapter, calls an imported component. No PyRolyze callback wrapper runs on that entry. A’s ambient frame is still present, so the component emits into A under A’s active selectors and overrides. The pinned compiler’s public wrapper would raise on an ordinary untransformed call. `src/pyrolyze/compiler/kernels/v3_14/rewrite.py:500–523`.

Define how the Direct invocation proves it came from the current authored render before it can append to that frame. **Closure:** Trace the foreign callback during A’s active scope and show that it cannot emit into A. A legitimate transformed call and a nested independent B mount should still work.

### [P2-2] A callback from the replaced subscription can still schedule work

**Location:** `dev-docs/DirectModeDesign.md:149–150, 185–192`. **Classification:** Existing bounded scheduler and delivery finding.

The active-operation guard and rearm rule close the same-root overlap, and close fences the root before retirement. Notification delivery checks only whether the root is closed and the fiber unmounted. A producer can snapshot subscription S1 before unsubscribe, then deliver from its worker after the still-live fiber switched to S2. The GRIP producer snapshots subscribers under its lock and invokes them afterward. S1 passes the draft’s two checks and dirties the live fiber. It reads S2 on rerender, but an effect with `deps=None` can run again without a live invalidation. The baseline checks the subscription resource itself after posting. `grip-py` `src/grip_core/core/drip.py:113–127` and PyRolyze `src/pyrolyze/runtime/context_state_lcm/subscription_binding.py:53–79`.

Fence delivery against the resource selected for that hook, including replacement on a surviving fiber. **Closure:** Capture or queue S1’s callback, replace S1 with S2, and deliver S1 after replacement. Show no rerender or extra effect from S1 and normal delivery from S2.

### [P2-5] A child-only remount can leave its replacement outside the native parent

**Location:** `dev-docs/DirectModeDesign.md:174–183, 185–192, 252–259`. **Classification:** Existing architectural native mutation boundary, narrowed to remount propagation.

`direct_patch_props` can call `direct_remount_node`, and the separate `direct_sync_children` method invokes the correct Qt override when the parent’s attachments are synchronized. The draft does not require the first operation to request the second for an independently dirty descendant. A fiber can update only a `CQBoxLayout` direction at the same call site and key. The pinned Qt catalog marks the direction `CREATE_ONLY_REMOUNT`. The resolved selector, position and fiber identity stay the same, while the native layout changes. If the dirty flush ends at the child patch, the nearest `QWidget` still has the old layout. The existing engine detects native identity changes at the parent and holds replacement disposal until the parent applies mount state. Qt uses those old and new states to release the installed layout. PyRolyze `src/pyrolyze/backends/mountable_engine.py:418–455, 842–878, 937–975`, and `pyrolyze-qt6` `src/pyrolyze_qt6/_generated/family_6c61796f757473_0000.py:52–61` and `engine.py:89–118, 469–512`.

Make changed native identity invalidate the owning parent’s attachment state even when its fiber and selectors are stable. Define the handoff for applying old and replacement states before releasing the old object. **Closure:** Trace a child-only direction change under a clean parent and show the Qt hook receives the actual old and new layouts. Tk and DearPyGui can remain separately gated.

### [P2-7] The resource log misses the interval between native acquisition and node return

**Location:** `dev-docs/DirectModeDesign.md:174–178, 223–229`. **Classification:** Existing bounded failure and resource ownership finding.

§4.7 records completed `MountedMountableNode`s before installation. §4.2 creates the native object, connects events, and registers it before returning such a node. The pinned helper constructs the object before applying props, methods, and event registrations. Event setup also stores a strong reference in `_event_mountables` before invoking a connector that can raise. If that connector fails, the new object and event references can exist without a completed node that the attempt log can retire. The case in which child A finishes creation and child B fails is covered. An exception inside A’s creation still defeats the claimed cleanup. `src/pyrolyze/backends/mountable_engine.py:488–517, 696–735, 1427–1441`.

Give the operation or attempt ownership of the raw native object immediately after construction, and account for each successful registration before another fallible step. The exact implementation can use local cleanup or the attempt log. **Closure:** Trace a failure after construction and during event connection. Show that cleanup removes event bookkeeping and disposes the object exactly once before propagating the error.

### [P3-1] The worktree provenance still asserts a cause the saved cohort cannot establish

**Location:** `dev-docs/DirectModeDesign.md:19–24, 28–36`. **Classification:** Existing bounded evidence finding.

The row values and ratios are corrected. The runner establishes serial subprocesses, offscreen Qt, and local worktree imports for the PyRolyze arms. The direct live arm shows its mount and sample boundaries. The worker output does not record package versions, a Git SHA, a worktree diff, or the separate `5b8ab4a` comparison. The plain update timer is an imported helper whose definition is outside the pinned artifacts. In particular, the saved cohort cannot establish that removal of `_source_element` caused the sparse timing difference. `scratch/direct-mode-probe/run_probe.py:15–40, 45–113, 141–185, 201–224` and `results.json:1–47`.

Give the historical environment and comparison a separate source or label their provenance as unverified. Keep the measured worktree column and production performance hypothesis as written. This evidence gap does not block the focused design gate.

## 2. Invariant analysis

The original stale-write trace now reaches value 2 after the active operation unwinds. Close suppresses rearming and prevents a queued root callback from touching disposed objects. The remaining notification gap concerns a replaced binding in a live root. The keyed and equality traces now preserve the correct owners through reorder and handle valid array-like values without raising.

Ordinary Qt control rejection, acceptance, and late delivery after replacement now have an adapter-owned lookup path. The normal accepted-edit trace relies on the pinned adapter’s queue order, which puts a posted state flush before reassertion. The revised design also correctly limits pre-write discard to the period before native mutation. Once a setter or layout detach succeeds, later failure has a visible outcome and requires the stated fault path.

## 3. Risks and next action

The focused verdict remains **NO-GO** on P2-1, P2-2, P2-5, and P2-7. The next action is a bounded documentation correction that closes those four sequences, followed by a focused re-verdict. The existing runtime and backend proofs remain implementation work.