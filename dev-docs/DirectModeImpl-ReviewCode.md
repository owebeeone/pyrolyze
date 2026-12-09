# Direct Mode Implementation — CODE-AXIS REVIEW

**Review object:** Direct Mode implementation at pyrolyze 7ccce3b, pyrolyze-qt6 e59f9b8, pyrolyze-tk fdb274f and pyrolyze-dearpygui 00a573e (diff bases fa55b4e, 7a71971, e2ff461, ee8b607), reviewed from a `git archive` snapshot.

**Baseline:**
- **Snapshot:** `SNAP=<scratchpad>/review-snapshot`. `TUPLE.txt` lists pyrolyze 7ccce3b, pyrolyze-qt6 e59f9b8, pyrolyze-tk fdb274f and pyrolyze-dearpygui 00a573e.
- **Integrity check at start:** each repo was extracted fresh with `git archive <sha>` into `review-code/int0/` and compared with `diff -rq -x __pycache__ -x '*.pyc'`. All four returned rc=0.
- **Integrity check at end:** the same check against `review-code/int1/`:
  - pyrolyze-qt6, pyrolyze-tk and pyrolyze-dearpygui returned rc=0.
  - pyrolyze differs only by two "Only in" directories, `scratch/` and `tests/actual_test_results/`. They are golden-harness output written at 17:17 by the full pyrolyze suite I ran inside the snapshot (an allowed run). The same suite on the base extraction created the same two directories.
  - Excluding those two directories, the diff returns rc=0. No tracked file changed.
- **How sources were read:** only from `$SNAP`, or through `git show` / `git diff` on committed history. Code ran with `PYTHONPATH=$SNAP/pyrolyze/src:$SNAP/pyrolyze-qt6/src:$SNAP/pyrolyze-tk/src:$SNAP/pyrolyze-dearpygui/src` and the interpreter `<workspace>/pyrolyze/.venv/bin/python`. Imports were confirmed to resolve under `$SNAP` (for example `.../review-snapshot/pyrolyze/src/pyrolyze/runtime/direct.py`).
- **Reproductions:** all are under `<scratchpad>/review-code/` (`r1`–`r13`). Shared setup is in `env.sh`, and `fake.py` imports `FAKE_ENGINE_PREAMBLE` from the snapshot tests.

**Date:** 2026-12-09
**Axis:** Code — architecture, interfaces, call graphs, compatibility. Independent, adversarial, read-only. The other axis runs in parallel; nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: NO-GO** — 0 P0, 0 P1, 10 P2, 3 P3. I pre-commit to GO on a revision that resolves P2-1 to P2-10 as specified, with the named regression tests.

---

## 0. Evidence base

**Baseline Direct Mode tests in the snapshot:**
- pyrolyze: 8 passed.
- qt6: 4 passed.
- tk: 3 passed.
- dearpygui: 2 passed.

This matches the stated baseline.

**Transactional regression check.** Full suites ran on the snapshot tuple and on the base tuple (fa55b4e / 7a71971 / e2ff461 / ee8b607, extracted to `review-code/base/`). Logs are `review-code/suite_{snap,base}_*.log`.

| Repo | Base | Snapshot |
|---|---|---|
| pyrolyze | 1242 passed, 6 skipped | 1250 passed, 6 skipped |
| qt6 | 459 passed | 463 passed |
| tk | 62 passed, 1 skipped, 1 xfailed | 65 passed, 1 skipped, 1 xfailed |
| dearpygui | 41 passed, 14 skipped | 43 passed, 14 skipped |

- Every repo exits with rc=0 in both tuples.
- No existing test regresses; the deltas are the added tests.

**Diff inventory (`git diff --stat`):**
- pyrolyze: `runtime/direct.py` +2466, `runtime/mode.py` +105, `backends/mountable_engine.py` +300/−?, `backends/lazy_library.py` +24, plus re-exports in `api.py`, `__init__.py` and `runtime/__init__.py`, and tests.
- `compiler/direct_lower.py`, `facade.py` and `kernel_loader.py` were added in 0dd50f1 and fully removed in 7ccce3b, so the compiler has no net change.
- `ComponentMetadata.direct_func`, the `_func` Optional typing and `_pyrolyze_override_key` were added in 0dd50f1 and reverted in 7ccce3b, so `api.py` nets to re-exports only. Grep confirms that neither `direct_func` nor `_pyrolyze_override_key` exists in `src` at 7ccce3b.
- The fingerprint is identical across modes (asserted by `test_direct_mode_unified_fingerprint_and_compile_diagnostics`, which passes). Cached-bytecode compatibility is therefore unaffected.

**Protocol enumeration.** Every attribute the v3_14 lowering emits on `__pyr_ctx` was found by grepping `attr="..."` in `compiler/kernels/v3_14/rewrite.py`:
- `slot_expr`, `slot_call`, `apply_dirt_sink` and `evaluate`.
- `pass_scope` and `call_native`.
- `component_call` and `container_call`.
- `keyed_loop`, `current_value` and `visit_self_and_dirty`.
- `open_app_context_override`, `retain_slot`, `slot_needs_execution` and `event_handler_binding`.
- `eval` and `dirty` on handles.
- `module_id`, which is a module-level statement, not a ctx call.

All of them exist on `_DirectScopeCtx`, `_DirectKeyedIterCtx`, `_DirectSlotExpr` and `_DirectSlotCallHandle`. `LambdaFunctionProvider` routes through `_DirectSlotExpr._invoke_provider_builder`. `retain_slot` is emitted only for component, container, override and loop slots (rewrite.py:900, 975, 1125, 1641), and Direct keys all of these by the compiler slot id. No operation is missing; the defects are in semantics, listed below.

**Canonical paired comparisons.** The same source was run in a fresh process per mode. Transactional ran through `RenderContext` + `committed_ui()`; Direct ran through `DirectRenderContext` + the fake `MountableEngine`.

| Scenario | Direct | Transactional |
|---|---|---|
| `r5` slotted helper reading an override | stale | stale (parity) |
| `r6` nested authored container | drops children | raises diagnostic |
| `r7` override read in container / loop / top | container stale | all update |
| `r8` container remount child state | resets | preserves |
| `r9` stale custom-hook setter | mutates new hook | inert |
| `r12` setState during render | lost | applied |
| `r3` DPG off-thread setter | RecursionError | ok |
| `r13` DPG kind swap | broken | broken (pre-existing) |

## Problem, requirement provenance, and scope

**Requested outcome.** An opt-in, process-wide Direct Mode that:
- is much faster than Transactional Mode;
- runs on the same compiler lowering and bytecode cache;
- preserves authored-source behavior;
- supports Qt, Tk and DearPyGui;
- leaves Transactional Mode as the unregressed default.

**Provenance of the main design choices:**
- The single lowering (§Key decision 1) and all-backend support trace to operator decisions.
- Per-process locking (`mode.py`) traces to the operator's "process-wide" requirement.
- The unified lowering removes any need to lock the mode at import. The implementation locks it at the first mode query, which in practice is the first `mount_root`.
  - DirectModeDesign §2.1 rule 1 still says the lock happens at the first transformation. That is design drift, already recorded in DirectModeDocGaps "Design Document Drift".
  - It has no behavioral consequence, because both modes share the lowering.

**Shared-code changes that also run in Transactional Mode, and their necessity:**
- `MountableEngine.unmount` now enters `_operation_scope()` (mountable_engine.py:213). This is needed for the DPG host token during Direct teardown, and DPG Transactional teardown also benefits.
- `_create_mountable` gains a dispose-on-setter-failure guard (:794-802). This is the §4.7.1 contract, and it is benign for Transactional.
- `_dispose_node_subtree` defers disposal when a frame is open (:1654-1657). This is required by the Direct deferred-disposal seam.
- `_apply_mount_methods` now skips methods whose source props are all absent (:850-851). This changes Transactional mount behavior for `FillPolicy.RETAIN_EFFECTIVE` methods: they previously ran with back-filled live values. No design text traces it (see P3-3).
- Qt `_dispose_node_subtree` always batches through `_dispose_qt_batch` (engine.py e59f9b8). This is the operator's performance goal (commit "Fix O(N^2) ... destroy").
- Qt `box_layout.py` re-adds nested `QLayout` children with `addLayout` after `takeAt`. A raw-Qt check confirmed that `takeAt` clears the nested layout's parent, so `addLayout` re-parents correctly.
- In all three `mount_root` Transactional branches, the store is now `AppContextStore(host_app=<host>)` (previously `RenderContext()`'s default store with `host_app=None`) and `configure_store` is accepted. This is parity of options across modes. grip-pyrolyze's session factory reads `store.host_app` (`core.py:115`, reference only), so Transactional factories now receive a host. There is no demonstrated regression.
- DPG `NativeDearPyGuiHost.close()` now unmounts `root_node` before `stop()`.
- Tk `_dispose_widget` now swallows `TclError`.

All of these sit inside the authorized components: pyrolyze core, and the three backends' native host and engine. None is an unsupported prerequisite. No unauthorized expansion blocks delivery. One out-of-scope pre-existing defect is listed in §3.

## 1. Findings

### [P2-1] Flush failure classification retires on one effect error, never on an ExceptionGroup, and depends on invalidation order (previously noted (a), extended)

**Location:** `direct.py:1591-1600`, `run_pending_invalidations`:

```python
except Exception as err:
    if not body_errors and not self._retired_on_fault and not isinstance(err, ExceptionGroup):
        self._fault_retire(attempt)
    raise
```

**Root cause.** The handler decides whether to retire from the shape of the exception and whether any body error occurred earlier. It does not decide from where the error came from.

**Violated invariants:**
- DirectModeDesign §4.7.3: "Post-patch lifecycle or `use_effect` failure ... The root stays usable."
- DirectModeDesign §4.7.3: a fault during native mutation retires the root.
- Every error must be reported.

**Reproduction 1** (`r4_effect_and_lifecycle.py`, case (a)): one effect raises during an update.
- Output: `closed=True retired_on_fault=True widget_disposed=True`.
- The next update is ignored (`text= n=1`).
- With two effect failures the result is an `ExceptionGroup` and the root survives.

**Reproduction 2** (`r10_mixed_fault.py`): in one flush, fiber A's body raises and fiber B's native `text` setter raises.
- Setter order a,b: `retired_on_fault= True`.
- Setter order b,a: `retired_on_fault= False`. This is stable across 4 runs.
- In both orders only `RuntimeError: native setter fault` reaches the caller, and A's `ValueError` is dropped.
- When the root is not retired, a real fault during native mutation leaves the root live with uncertain native state. The rest of the popped batch also stays `dirty=True` but is no longer in `_dirty_fibers`.

**Impact:**
- A benign effect bug destroys the whole UI.
- A real native fault is not retired whenever an unrelated body error happened first.
- Errors are lost.

**Required correction:**
- Classify errors by source:
  - Raise native faults from the reconcile and remount paths as a distinct internal type, or set a `native_fault` flag.
  - Effect errors never retire the root.
  - Body errors never retire the root.
- Any native fault retires the root regardless of earlier body errors.
- Always raise every collected error: alone if there is one, otherwise as an `ExceptionGroup`.

**Closure test:**
- A single effect error, followed by an update that must render.
- A body error plus a native fault in both invalidation orders: both must retire, and both exceptions must be reported.

### [P2-2] A child body error during an enclosing reconciliation aborts the parent pass, leaks natives and skips later siblings

**Location:**
- `direct.py:2193-2196` (`_update_component_fiber` re-raises `_BodyExecutionError`).
- `_reconcile_children` 1987-2063, which has no per-child isolation.
- The `_BodyExecutionError` catch exists only at the top level (1589).
- Nodes created during the pass are marked installed at 2160 before they are attached.
- `rollback_uncommitted` runs only in `_fault_retire`.

**Violated invariants:**
- Runtime_Modes.md: "The component's hooks, children and widgets stay as they were ... Other components in the flush still render."
- DirectModeDesign §4.7.2.

**Reproduction** (`r2_update_child_error.py`): parent P with `n=1` mounts a new sibling `new:1`, then child `maybe_boom(1)` raises.
- Output: `after n=1: P:1 ['child:0', 'tail:0']`. The parent is committed and patched, but `tail` is not rendered.
- `created-not-attached-not-disposed: ['new:1']`.
- After recovery and `unmount()`: `orphans after unmount (not disposed): ['new:1']`.

**Impact:**
- Each failed pass permanently leaks native widgets and their `_event_nodes` registrations.
- On Tk, leaked widgets are children of the live parent master.
- Siblings after the failing child stay stale until the parent is invalidated again.

**Required correction:**
- In `_reconcile_children`, catch `_BodyExecutionError` per component child:
  - For a matched fiber, keep it as is (retain), record the error, and continue.
  - For a newly mounting fiber, unmount every node that was acquired for it, then skip it.
- Never let the exception unwind past nodes that were created but not attached.

**Closure test:** the `r2` shape. Assert no orphans after the failed flush, that `tail:1` renders, and that the error is still raised.

### [P2-3] Initial-mount failure does not release completed natives, and a mount-time effect failure leaves a zombie context

**Location:**
- `direct.py:1543-1546` together with `_AttemptResourceLog.rollback_uncommitted` 204-218. Nodes are added to `committed_nodes` by `mark_node_installed` (2160) during initial mount, so rollback skips them.
- `direct.py:1539-1541`, where `_root_fiber` and `_root_mounted` are assigned before `_run_pending_effects()`.

**Violated invariant:** DirectModeDesign §4.7.3: "Failure during initial mount ... disposing child A's widget, deregistering its events."

**Reproduction 1** (`r1_mount_leak.py`): inside `CBox P`, child `A` completes and then `boom()` raises.
- Output: `created: ['P', 'A']`, `disposed: ['P']`, `on_unmount log: []`, `event_nodes left: 1`.

**Reproduction 2** (`r11_mount_effect.py`): a `use_mount` effect raises.
- `mount` raises, but `closed=False`, the root widget stays live (`disposed=False`), the fibers are marked unmounted, and `set_n(3)` is ignored.

**Impact:**
- `DirectRenderContext` users leak widgets and event bookkeeping on every failed mount.
- `mount_root` cleans up the case in reproduction 2 only because `root.close()` calls `unmount()`.

**Required correction:**
- On initial-mount failure, unmount every acquired node in reverse order, whatever its committed state.
- On effect failure after the root is assigned, either fully `unmount()` and close the context, or keep it live without marking fibers unmounted. Pick one and document it.

**Closure test:** the `r1` and `r11` shapes, asserting full disposal and `_event_nodes` empty.

### [P2-4] `DirectRenderContext.mount()` has no lifecycle guard (previously noted (b), extended)

**Location:** `direct.py:1499-1556`. There is no check of `_closed`, `_retired` or an existing `_root_fiber`.

**Violated invariant:** lifecycle-pair completeness for `mount`/`unmount` on the public `pyrolyze.runtime.DirectRenderContext`.

**Reproduction** (`r4_effect_and_lifecycle.py`):
- Case (b): `mount()` after `unmount()` returns normally with `closed= True`, and `set_n(7)` leaves the text at `n=0`.
- Case (c): calling `mount()` twice without `unmount()` loses the first tree. After `unmount()`, `first root disposed after unmount: False`.

**Impact:**
- A context can be silently dead.
- A context can leak a whole native tree.
- Documenting the issue in Runtime_Modes "Known issues" does not remove the defect.

**Required correction:** raise `RuntimeError` when mounting a closed or retired context or one that already has a root. Alternatively, support remount by fully resetting state.

**Closure test:** both sequences raise, and nothing leaks.

### [P2-5] Invalidations that arrive during a fiber's own render are erased at commit

**Location:** `direct.py:1725-1727`. After the body returns, the commit unconditionally runs `fiber.dirty = False` and `fiber.dirty_slots.clear()`, which drops invalidations made during the body (for example a `set_*` call in the body, or a store that notifies synchronously). The fiber stays in `_dirty_fibers`, but the flush loop skips it (1579 `not fiber.dirty`).

**Violated invariant:** authored-source parity. In Transactional Mode the state change is rendered.

**Reproduction** (`r12_src.py`, the derived-state pattern `if seen != n: set_seen(n)`):
- Direct: `n=5 seen=0 | pending dirty fibers: 0`.
- Transactional: `n=5 seen=5`.

**Impact:** the UI permanently disagrees with hook state until some unrelated invalidation arrives.

**Required correction:**
- Snapshot `dirty_slots` (or a per-fiber invalidation generation) before running the body.
- At commit, clear only the slots that were consumed. If new invalidations arrived, keep `fiber.dirty=True` and keep the fiber scheduled.

**Closure test:** `r12` in both modes, with identical output.

### [P2-6] Remounting a native container discards all descendant component state

**Location:** `direct.py:2213-2221` (`_update_native_fiber.after_swap`):
- It tears down effects and subscriptions on every child fiber.
- It sets `nf.child_fibers = []`.
- It then reconciles `item.children` from scratch. The initial fast path at 1962 also drops any `_RetainEmit`.

**Violated invariant:** DirectModeDesign §3.1 / §5, "Hook identity ... behave the same in both modes"; and the requirement to preserve authored-source behavior.

**Reproduction** (`r8_src.py`): `with CBox(text="panel", mode=mode): Counter("c1")`, where `mode` is `CREATE_ONLY_REMOUNT`. Set `c1` to 5, then switch `mode` to "b".
- Direct: `('panel','b',[('c1:0',...)])`.
- Transactional: `('panel','b',[('c1:5',...)])`.

**Impact:**
- Any `CREATE_ONLY_REMOUNT` or kind change on a container resets all descendant `use_state`, memos and subscriptions. Examples are Qt `CQBoxLayout.direction` (the design's own §4.2 trace) and `CQMainWindow.flags`.
- Descendant effects re-run their cleanup and mount.
- User-entered in-memory state is lost.

**Required correction:** preserve the descendant fiber tree across the native remount:
- Re-create or re-attach only the native objects. On Tk, re-create the descendant natives under the new master, but keep the `_ComponentFiber` objects with their hooks.
- Reconcile against the existing children so that `_RetainEmit` still matches.

**Closure test:** `r8` paired in both modes, plus a Qt `CQBoxLayout.direction` flip under a stateful child that asserts the state survives.

### [P2-7] Override changes do not reach `use_app_context` reads inside retained container scopes

**Location:**
- `direct.py:1816-1835`. Provider change or removal marks subscribers with only `("_provider_dirty",)`.
- Dirty-enclosing propagation (1664-1669) and `_DirectSlotExpr` fast paths key on the hook's slot key.
- `slot_needs_execution` (901-912) returns `False` for a clean container fiber.
- As a result the authored-container `with` body containing the reading hook is retained and never re-evaluated.

**Violated invariant:** DirectModeDesign §4.1a and the §5 row "`app_context_override` across skipped children": every reading descendant reruns.

**Reproduction** (`r7_src.py`): reads at the top level, inside `with CBox(...)`, and inside `keyed(...)`.
- Direct after `set_theme("dark")`: `['top:dark', 'in-container:light', 'in-loop-a:dark']`.
- Transactional: `['top:dark', 'in-container:dark', 'in-loop-a:dark']`.

**Impact:** stale context values (for example themes or GRIP contexts read via `use_app_context` / `get_authored_app_context`) inside any authored container block.

**Required correction:**
- Record which hook slot keys read each provider, for example by keeping `read_providers` per `slot_key`.
- On provider change, add those slot keys to the subscriber's `dirty_slots`, so that `hook_enclosing_slots` opens the enclosing scopes.

**Closure test:** `r7` paired in both modes.

### [P2-8] A setter from a retired custom-hook slot writes into its re-created replacement

**Location:** `direct.py:444-462` (`_DirectSlotContext._live_locals` / `set_local`). After commit, locals are resolved through `fiber.slot_locals.get(slot_key)` at call time. They are not bound to the slot instance that created the setter. `invalidate` (464-470) checks only `fiber.unmounted`.

**Violated invariant:** hook identity. A retired conditional hook must not affect a new instance at the same key. Runtime_Modes claims "Hook identity ... behave[s] the same in both modes".

**Reproduction** (`r9_src.py`): `if show: n, set_n = use_counter()`. Hide it, show it again, then call the first instance's setter with 42.
- Direct: `n=42`.
- Transactional: `n=0`.

**Impact:** late callbacks (timers, signals) from a removed branch corrupt the state of the new branch.

**Required correction:** bind each context to the committed locals dict object. Before writing or invalidating, check that `fiber.slot_locals.get(slot_key) is bound_map`, or retire a per-slot token.

**Closure test:** `r9` paired.

### [P2-9] An authored container that does not emit exactly one native silently drops the caller's children

**Location:** `direct.py:1719-1722`. `slot_children` are attached only `if ... len(emitted) == 1 and isinstance(emitted[0], _NativeEmit)`; otherwise they are discarded without a diagnostic.

**Violated invariant:** parity of compile and runtime diagnostics. Transactional raises `RuntimeError("native container helpers must emit exactly one root UIElement")` (`_support.py:690`).

**Reproduction** (`r6_src.py`): `with Panel(title=...)`, where `Panel` calls `CBox(...)`.
- Direct: `('root',[('panel:0',[])])`; the `inner` child disappears.
- Transactional: the diagnostic above.

**Impact:** silent loss of authored UI.

**Required correction:** raise the same `RuntimeError` when `slot_children is not None` and the emitted shape is not a single `_NativeEmit`.

**Closure test:** `r6` in Direct expects the error.

### [P2-10] DearPyGui `DpgRoot.post_flush` runs posted callbacks on the caller's thread, so Direct off-thread setters recurse

**Location:**
- pyrolyze-dearpygui `native_host.py`, `DpgRoot.post_flush` (new in 00a573e). It calls `flush()` synchronously.
- Combined with Direct's re-posting setters: `direct.py:134` (`_StateHook`) and `direct.py:749` (subscription `on_change`), both through `post_if_off_render_thread`.

**Violated invariant:** marshalling to the render thread (Hooks_And_State "Threading"; DirectModeDesign §4.3), and parity across backends. The Qt (`QtUiPoster`) and Tk (`TkRoot` queue plus poll) posters marshal correctly.

**Reproduction** (`r3_dpg_offthread.py`, `RecordingDpgHost`, setter called from a worker thread):
- Direct: `RecursionError: maximum recursion depth exceeded`.
- Transactional: `{'ok': True}`.

**Impact:** any GRIP or store notification, or setter call, from a background thread crashes the DearPyGui Direct root. Even without the recursion, the render would run off the render thread.

**Required correction:** give `DpgRoot` a thread-aware queue drained on the DPG render loop, as `TkRoot` does, and run synchronously only on the UI thread.

**Closure test:** `r3` in both modes. The update must be applied on the next drain on the UI thread.

### [P3-1] The Direct slot runtime context lacks `current_generation_id()` (previously noted (c))

**Location:** `direct.py:420-508`. Transactional defines it at `context_state_lcm/_support.py:163` and `context_base.py:128`, and `docs/design/App_Context_Framework.md:32` lists it as part of the runtime-context surface.

**Consequence:**
- Authored helpers that call `ctx.current_generation_id()` raise `AttributeError` in Direct.
- No in-workspace caller was found: grep over the four repos and grip-pyrolyze HEAD `src` finds only Transactional-internal `visitor.py` uses on `RenderContext`.
- The issue is documented in Runtime_Modes "Known issues".

**Correction:** implement it against the store's `GENERATION_TRACKER_KEY`, or raise a clear `NotImplementedError` naming Direct Mode.

**Test:** a custom hook calling it in Direct.

### [P3-2] `direct.py` emits no trace records (previously noted (d))

**Location:** `direct.py` has no `emit_trace` / `trace_enabled` call, whereas `render_context.py:228,256` emit flush and boundary channels.

**Consequence:** `PYROLYZE_TRACE` is silent for Direct roots, which weakens diagnosis of the failures above. This is documented as a mode difference.

**Correction:** emit at least FLUSH start/end, per-fiber render and fault-retire records.

**Test:** enable tracing and assert the records appear.

### [P3-3] Transactional-visible shared-engine change without a pinning test

**Location:** `mountable_engine.py:850-851`. `_apply_mount_methods` now skips `RETAIN_EFFECTIVE` methods when none of their source props are present. Previously `_resolve_method_args` back-filled from the live widget and invoked them.

**Consequence:** Transactional mount behavior changed with no design trace and no test asserting either behavior. The full suites pass, so no regression is demonstrated.

**Correction:** add a test that pins the intended behavior and note the change in the design.

**Remaining test-adequacy gaps** (the paths behind P2-1 to P2-10 are covered by the closure tests above):
- No test covers a Tk two-host scenario with an explicit `master` in Direct.
- No test covers the shared-engine Transactional changes named in the scope section.

## 2. Invariant analysis

- **Compiled-protocol completeness:** holds. Every emitted operation is implemented (§0).
- **Unified lowering and cache:** holds. Compiler changes net to zero, the fingerprint is equal across modes, and `api.py` nets to re-exports only.
- **Statement-level dirty skipping, slotted memoization, inline-lambda handler stability:** hold on the tested paths (existing tests pass).
- **Per-slot dirty tracking:** broken by P2-5 (invalidations during render) and P2-7 (provider dirtiness is not keyed to slots).
- **Hook identity across retirement:** broken by P2-8.
- **Descendant state across native remount:** broken by P2-6.
- **Failure semantics (§4.7):**
  - Update body errors are isolated only when the failing fiber is the flush entry. A child failure under a re-rendering parent violates isolation and leaks natives (P2-2).
  - Initial-mount cleanup is incomplete (P2-3).
  - Error classification is wrong and order-dependent (P2-1).
- **Lifecycle pairs:**
  - `mount`/`unmount` on `DirectRenderContext` is unguarded (P2-4).
  - Backend `close()` ownership is correct: Direct `_retire` clears `host.root_node` before `host.close()` in Qt, Tk and DPG, so there is no double unmount.
- **Mode lock** (`mode.py`):
  - The same-type call is idempotent, a different type raises, and an invalid env value raises `ValueError` (tested).
  - The lock happens at the first query, not at import. That matches Runtime_Modes; DirectModeDesign §2.1 has drifted, which is a docs issue and out of scope.
  - `DirectRenderContext` and `RenderContext` do not consult the lock, so mixed modes are possible through direct construction. Runtime_Modes documents this, contrary to design §2.1.3 "impossible by construction". There is no concrete harm.
- **Backend option parity:**
  - The Qt, Tk and DPG `mount_root` Direct and Transactional branches accept the same options (`configure_store`, Tk `title`, DPG `host`, size and viewport options).
  - Flush routing skips `reconcile()` in Direct.
  - `on_root_replaced` refreshes host state; Qt re-shows the window when `_shown`.
  - DPG threading is broken (P2-10).
- **Transactional non-regression:** no failing test in any of the four full suites, comparing base and snapshot.

## 3. Risks and next action

**Next action.** Fix P2-1 to P2-10 with the closure tests named in each finding. Prefer paired-mode canonical tests (the `r6`, `r7`, `r8`, `r9` and `r12` shapes) over bespoke assertions, as the workspace AGENTS.md test-shape rule requires. Then re-run all four full suites in both tuples. All ten fixes are bounded and local: `direct.py` and `pyrolyze-dearpygui/native_host.py`. None requires redesign.

**Residual risks after the fixes:**
- Direct Mode intentionally keeps no rollback during native mutation.
- Effect timing differs by design.

**Out-of-scope follow-up proposal (not a blocker).**
- **Observation:** DearPyGui tag allocation memoizes `slot_id → tag` (`host.py` `RecordingDpgHost.allocate_tag` and `live_host.py:78-86` `LiveDpgHost.allocate_tag`). When a widget's kind changes at the same slot, the replacement is created with the old item's tag, and the old item's deferred deletion then deletes the replacement.
- **Evidence:** `r13_dpg_kind_swap.py`. Both modes produce `creates: [... ('add_text', 2), ('add_button', 2)]`, `deletes: [2]`, and the window ends up with no children.
- **Impact:** a kind swap at one call site deletes the new widget on `RecordingDpgHost`. On a live DPG context the duplicate tag probably raises (inferred; only the recording host was tested). The memo is also never pruned.
- **Suggested fix:** drop or rebind the memo entry on `delete_item`, and allocate a fresh tag for replacements.
- **Status:** confirmed pre-existing defect, present in Transactional too. It does not block Direct Mode delivery.
