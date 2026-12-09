# Direct Mode Design — CONSISTENCY-AXIS REVIEW 3

**Review object:** `b2edc925612d9c12c55ce03ad8d72ac94e71e689..63f8e2a01f7fc709c3c384cb9aeb1751befddbc5`, revision 3 of `pyrolyze/dev-docs/DirectModeDesign.md` and its developer README entry.  
**Date:** 2026-12-09  
**Axis:** Consistency. Focused, independent, read-only re-verdict by the originating reviewer. I did not read the other axis’s report.

**Verdict: NO-GO** — P2-1 and P2-2 close. P2-4 remains open on one bounded Qt host compatibility issue introduced by the specified Direct handoff. I pre-commit to a focused Consistency GO once the root-remount path preserves the shown window as specified below.

## Prior-finding closure

| Finding | Original counterexample | Revision 3 trace and disposition |
|---|---|---|
| **P2-1 · Benchmark provenance** | The saved path and elapsed times could not establish a specific dirty-tree diff, a separate clean run, or the causal explanation attached to the timings. | **Closed.** `DirectModeDesign.md` lines 15–38 identifies the saved cohort and explicitly limits revision, worktree, version and causal attribution. All 21 measurements and seven ratios match `scratch/direct-mode-probe/results.json`. The tracked Qt study supports the sparse reconciliation and bulk component-rerun observations. Production headroom is a hypothesis. |
| **P2-2 · Annotated helper injection** | The documented `use_toggle(False)` takes `ctx`, so the prior draft’s hard-coded `__pyrolyze_ctx` keyword would raise before either inner hook ran. | **Closed.** `DirectModeDesign.md` lines 125–160 uses the annotated parameter’s actual name. `use_toggle` receives `ctx`, GRIP helpers receive `__pyrolyze_ctx`, and `advertise_mount` receives `runtime`. An explicitly supplied annotated keyword retains its value. A separately supplied GRIP `ctx` also survives, and the helper uses it in preference to ambient context. |
| **P2-4 · Qt root flush and ownership** | Reusing the pinned `QtRoot.post_flush` would send Direct through Transactional reconciliation. The pinned native close path also expects a Qt wrapper and could repeat Direct teardown. | **Open, narrowed.** `DirectModeDesign.md` lines 71–108 fixes store setup, ordinary Direct flush, wrapper typing, single-owner teardown, and repeated or peer-root close. Its exact root replacement path at lines 89–90 and 198–202 omits showing the replacement when the old root was already shown. |

## 0. Evidence base

- Start and end checks returned PyRolyze HEAD `63f8e2a01f7fc709c3c384cb9aeb1751befddbc5` with empty member porcelain status. I read my round 2 report and inspected the design and README diff from `b2edc925612d9c12c55ce03ad8d72ac94e71e689`.
- All source objects resolved at both checks. Qt `7a71971e1670cb9c2f9fec541a3776000c3a5c93`, Tk `e2ff461401cc4afb1bb726c7d344fc4cc6511c24`, DearPyGui `ee8b607dc453fc066e2c3101e65fa9b68be852eb`, GRIP integration `d4bd9838487e03fc90073eef7098787db7c99808`, GRIP core `aa3a9e29c0eaa2c3b2482f337ef112d7cbdfccc2`, and YIDL Lifecycle `e247dc9561c9480d6ef1d28079fd394f1659f515`.
- The four SHA-256 digests matched the pins at both checks for `scratch/direct-mode-probe/direct_runtime.py`, `probe_views.py`, `run_probe.py`, and `results.json`. Read-only JSON arithmetic reproduced the seven ratios in table order, `1.4670`, `8.5238`, `2.9334`, `1.4415`, `5.3824`, `5.4706`, and `3.3944`.
- I compared the proposed calls with `pyrolyze/docs/user/Hooks_And_State.md` lines 89–118, `pyrolyze/src/pyrolyze/runtime/slot_call_core.py` lines 114–144 and 239–255, `pyrolyze/src/pyrolyze/api.py` lines 364–386, and `grip-pyrolyze/src/grip_pyrolyze/core.py` lines 74–149 and 162–234. The Qt trace used the pinned `pyrolyze-qt6/src/pyrolyze_qt6/native_host.py` and `engine.py`. These were static traces. I ran no tests, benchmarks, builds, or GUI sessions.

## Problem, requirement provenance, and scope

The operator requested focused closure review of the revised draft. Faster sparse and bulk rendering remains the design objective. The tracked study measures through the Qt event pass that handled repaint. The saved offscreen cohort supplies a separate comparison of synthetic mounts and updates. The Qt-first implementation, other backend admissions, and performance verification remain future work. The remaining finding requires a local correction to the design’s Qt host contract. No runtime, backend, dependency, or scratch change is required for document closure.

## 1. Finding

### [P2-4] A shown Qt root can disappear after a Direct remount

**Location and invariant.** `DirectModeDesign.md` lines 85–91 and 194–202 make the Direct host handoff responsible for refreshing the live root on remount. The pinned Qt host preserves presentation of an already-shown root when replacing its widget.

**Static counterexample.** Show a top-level `Qt.CQMainWindow`, then change its `flags` between two top-level window flag values without setting a `visible` prop. The pinned catalog marks `flags` as `CREATE_ONLY_REMOUNT` (`pyrolyze-qt6/src/pyrolyze_qt6/_generated/family_507953696465362e517457696467657473_0008.py` lines 1058–1074 and 2420–2424). The Direct path builds a replacement, calls `_sync_widget_node`, assigns `host.root_widget`, and disposes the old native widget. `_sync_widget_node` copies fields, placement restoration cannot show a parentless top-level widget, and old-widget disposal hides it (`pyrolyze-qt6/src/pyrolyze_qt6/engine.py` lines 192–209, 432–462, and 515–520). The new window therefore remains hidden under the specified path. The pinned `reconcile_window_content` explicitly calls `show()` and shows attached window chrome when `host._shown` is true (`pyrolyze-qt6/src/pyrolyze_qt6/native_host.py` lines 29–35 and 92–104). Direct now correctly skips that reconciler, so its host handoff must carry forward this presentation step.

**Correction and closure.** Bounded refinement of P2-4. Specify that the Direct root handoff preserves the host’s shown state and attached window chrome when replacing a live root. Keep an unshown host unshown and retain the single teardown owner. Extend the proposed Qt gate to remount a shown top-level widget, assert that the replacement is visible and the old widget retires once, then close the remounted root while a peer continues receiving updates.

## 2. Invariant analysis

- The probe’s plain update timings delegate to `compare_integration.timed_update`. In the Direct live GRIP worker, the visible timer runs from immediately before the setter to the return of `live_bench.wait` on the expected label text, before the full text, identity, and subscription assertions. The other live workers delegate to `live_bench.work`. This supports a widget-state endpoint. The pinned driver does not establish whether the external helpers call `app.processEvents()` at a particular instant or whether incidental painting occurs. That limits the remaining timer wording without reopening the benchmark provenance defect.
- The shared call helper selects the annotated keyword and inserts it only when absent. An explicit `use_toggle(False, ctx=chosen)` therefore preserves `chosen`. The ordinary Python calls inside `use_toggle` then forward it explicitly to each `use_state`. The same rule preserves an explicit annotated keyword in the GRIP and advert helper calls. Explicit frame passing leaves the public component and native-emitter entry points guarded while providing a path for unchanged authored calls inside transformed components.
- The ordinary Qt path is now coherent. `setup_grip` installs the session on the host-bound store before mount and returns `None`. Direct updates skip Transactional reconciliation. On close, Direct retires its native tree and clears the host’s wrapper before the host closes the window. A second close finds the root closed. A peer retains its own host, store, context, subscriptions, and access to the shared Qt poster. The remaining counterexample occurs on remount of the already-shown root.

## 3. Next action

Correct the shown-root handoff in the draft and retrace P2-4. The other Consistency findings in this iteration are closed.