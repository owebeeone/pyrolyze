# Direct Mode Design Proposal (Revision 2)

**Status:** Revised design proposal (not yet implemented in production; ready for Consistency and Safety re-review).  
**Scope:** Specifies a **process-wide, opt-in Direct Mode** runtime (`DirectRuntimeMode`) as an alternative to the default YIDL-backed Transactional Mode (`TransactionalRuntimeMode`). The initial implementation and acceptance scope is **Qt-first** (`pyrolyze` core + `grip-pyrolyze` + `pyrolyze-qt6`), designed around `MountableEngine`’s adapter-owned seam so `pyrolyze-tk` and `pyrolyze-dearpygui` can be admitted in subsequent backend slices without redesigning the core runtime.  
**Key architectural decisions (Revision 2):**
1. **Single mode per process (immutable at startup):** A process runs either all Transactional (default) or all Direct; mixed-mode execution within one process is disallowed.
2. **`#@pyrolyze` compilation stays mandatory:** No compilerless `@pyrolyze` decoration. Existing `PyrolyzeNotCompiledError` import-time diagnostics remain unchanged.
3. **Adapter-owned native seam:** Direct Mode delegates native creation, prop/method/event patching, layout replacement, and controlled-widget registration through `MountableEngine`’s subclass-hookable methods rather than bypassing backend overrides.
4. **Pure Direct failure semantics only:** Buffered/staged native commit is removed from this specification’s acceptance scope and isolated as a non-normative research note in Appendix A.

---

## 1. Motivation & Benchmark Provenance

The tracked Qt latency study (`dev-docs/QtUpdateLatency.md`) identifies two distinct costs in Transactional Mode: whole-tree native reconciliation on sparse updates and per-component runtime/YIDL overhead on bulk mounts and updates. Commit `5b8ab4a` (incremental container patching in `MountableEngine`) reduced sparse reconciliation cost in Transactional Mode, leaving AST `SlotExpr` / `DirtyStateContext` lowering, nested `@pyrolyze` native widget wrappers (~60 `MISSING`-default kwargs), and YIDL per-field transactional interception as the dominant bulk costs.

### Saved Prototype Evidence (`scratch/direct-mode-probe/results.json`)

A narrow, read-only local prototype (`scratch/direct-mode-probe/direct_runtime.py`, `probe_views.py`, `run_probe.py`) was measured in three fresh serial subprocesses under CPython 3.12.12, PySide6 6.12.0, and Edifice 5.0.1 with `QT_QPA_PLATFORM=offscreen`.

**Protocol and timer boundaries:**
- **Plain 1,000-row list:** Mount median = 3 measured runs after 2 warmups; `update_one` and `update_all` medians = 5 measured runs after 2 warmups. Timer starts before the state setter and stops when `app.processEvents()` observes the expected native `QLabel.text()`. Offscreen execution excludes window painting and display latency.
- **Live GRIP 4×250 dashboard:** Mount = 1 cold observation per process after creating `DashboardSources`; `local_grip`, `local_state`, and `shared_grip` medians = 5 measured runs after 2 warmups. Assertions verify the 4-pane `QGridLayout`/`QVBoxLayout` structure, unchanged widget identities, exact text on all 1,000 `QLabel`s, unchanged `_priority_subs` listener sets on all 1,001 `Drip`s, and release of every listener on `close()`.
- **Transactional column provenance note:** In the saved `results.json` capture, the `transactional` worker imported from the local workspace `pyrolyze/src` while that worktree carried uncommitted local edits that temporarily removed the `_source_element` unchanged-subtree check in `MountableEngine.update` (causing `update_one` to measure `7.708–8.234 ms` rather than the `~1.04 ms` observed separately on committed `5b8ab4a`). Exact `results.json` values are reported verbatim below:

| Workload (1,000 rows, offscreen Qt) | Edifice 5.0.1 (`results.json`) | Transactional worktree (`results.json`*) | Direct Mode Probe (`results.json`) | Direct vs Edifice |
|---|---:|---:|---:|---:|
| Plain list: mount 1,000 (3 runs) | 47.904 ms | 628.343 ms | **32.655 ms** | 1.47× faster |
| Plain list: update 1 row (5 runs) | 0.179 ms | 7.708 ms* | **0.021 ms** | 8.5× faster |
| Plain list: update all 1,000 (5 runs) | 14.661 ms | 483.744 ms | **4.998 ms** | 2.9× faster |
| Live GRIP (4×250): mount 1,000 (1 run) | 92.198 ms | 1,273.580 ms | **63.959 ms** | 1.44× faster |
| Live GRIP: update 1 row GRIP (5 runs) | 0.183 ms | 8.234 ms* | **0.034 ms** | 5.4× faster |
| Live GRIP: update 1 row state (5 runs) | 0.093 ms | 7.658 ms* | **0.017 ms** | 5.5× faster |
| Live GRIP: update all 1,000 shared (5 runs) | 19.219 ms | 1,022.213 ms | **5.662 ms** | 3.4× faster |

**Limits of the probe:** The probe uses its own narrow shims (`direct_component`, `DirectQt`), omits events, controlled-widget reassertion, `use_effect`, `advertise_mount`, `app_context_override`, and full adapter hooks, and measures offscreen without repaint. **Production headroom hypothesis:** Adding full Direct Mode functionality through the adapter seam described below will add measurable overhead over the probe; achieving Edifice-class performance in production is a hypothesis to be verified at the Slice 3 gate, not a fact established by the probe.

---

## 2. Process-Wide Mode Selection & API Boundaries

### 2.1 Immutable Startup Mode Selection (Single Mode Per Process)

Runtime mode is selected **once per process before any `#@pyrolyze` module is imported or any root is mounted**, using explicit runtime mode objects (no magic strings or enums):

```python
# pyrolyze.api (or pyrolyze.runtime)
class TransactionalRuntimeMode: ...  # default
class DirectRuntimeMode: ...

def configure_runtime(mode: TransactionalRuntimeMode | DirectRuntimeMode) -> None: ...
def active_runtime_mode() -> TransactionalRuntimeMode | DirectRuntimeMode: ...
```

**Lifecycle rules:**
1. Before the first `#@pyrolyze` module transformation or first root mount, `configure_runtime(DirectRuntimeMode())` selects Direct Mode for the process. If never called, the process locks into `TransactionalRuntimeMode()` on first `#@pyrolyze` import or root mount.
2. Calling `configure_runtime(...)` with a different mode after the process mode is locked raises `RuntimeError("pyrolyze runtime mode is already locked to ...")`. Calling it with the same mode type is an idempotent no-op.
3. Because only one mode exists in a process, mixed Direct/Transactional nesting is impossible by construction.
4. Separate processes (including pytest workers or benchmark subprocesses) freely test either mode against the exact same authored source files.

### 2.2 Preservation of Import-Time Diagnostics (`PyrolyzeNotCompiledError`)

`#@pyrolyze` transformation remains **mandatory** in both modes:
- `pyrolyze.api.pyrolyze(fn)` retains its exact existing implementation (`raise PyrolyzeNotCompiledError(_not_compiled_message(fn))`).
- Unmarked modules, modules imported without the import hook, `@pyrolyze` in `__main__`, and runtime calls to `pyrolyze(...)` continue to fail at decoration time with the exact existing diagnostics verified by `tests/test_rr_l03_not_compiled.py`.
- Compiled bytecode cache keys (`.pyc` / import hook) include the active runtime mode tag so Direct-compiled and Transactional-compiled bytecode never collide on disk.
- If a component compiled/pickled for one mode is ever passed to a host running the other mode (e.g., stale metadata without the active mode's entry point), `mount_root` validates the callable **before** allocating any host, store, or widget resources and raises a clear `RuntimeError`.

### 2.3 Qt Root Entry Point & `AppContextStore` Lifecycle

Because mode is configured once at startup, `pyrolyze_qt6.native_host.mount_root` preserves its default signature and adds an optional store-configuration hook so callers (including ambient GRIP applications) can install app contexts on the host-bound store **before** first render:

```python
def mount_root(
    component: ComponentRef[...],
    *args: Any,
    configure_store: Callable[[AppContextStore], None] | None = None,
) -> QtRoot: ...
```

*(Note: `Tk` and `DearPyGui` do not ship `mount_root` at their pinned commits and are out of scope for the initial Qt-first gate; see §4.2 for how their adapters fit later slices.)*

**Ownership & setup/close traces:**
1. **Plain Qt root (`hello_ui.hello`):**
   - `mount_root(hello)` checks component admission for `active_runtime_mode()`, creates `host = create_host()` (which ensures `QApplication`), creates `store = AppContextStore(host_app=host.app)`, creates the mode-appropriate context (`RenderContext(app_context_store=store)` in Transactional Mode; `DirectRenderContext(engine=host.engine._engine, app_context_store=store)` in Direct Mode), constructs `QtRoot(host=host, context=context, poster=QtUiPoster.instance())`, binds `context.set_flush_poster(root.post_flush)`, mounts `hello()`, and binds `host.root_widget` / `host.root_node`.
   - `root.close()` is idempotent, defers retirement until the outermost active flush unwinds, then unmounts fibers/effects/subscriptions, runs `store.close_all()`, and closes `host`.
2. **Ambient GRIP Qt root:**
   - Caller creates and owns `grok = Grok(...)`.
   - Caller calls `root = mount_root(dashboard, size, runtime_data, configure_store=lambda store: install_grip_session(store, grok))`.
   - `configure_store(store)` runs **before** initial mount so `use_grip(GRIP)` sees the installed `GripPyrolyzeSession` on the first render.
   - `root.close()` drops all GRIP subscriptions owned by that root, closes the root’s `AppContextStore`, and closes `host`, while leaving the caller-owned `grok` open for caller teardown.
3. **Two coexisting Direct Qt roots (`root_a`, `root_b`):**
   - Each `QtRoot` owns its own `NativePySide6Host`, `AppContextStore`, `DirectRenderContext`, and `_DirectExecutionFrame`. Closing `root_a` unsubscribes and disposes only `root_a`’s resources; `root_b` continues receiving state and GRIP updates through the shared `QtUiPoster`.

---

## 3. Author Execution Contract (Direct AST Transform)

A raw un-lowered Python function cannot satisfy PyRolyze’s existing authoring contract because compiled child symbols raise `CallFromNonPyrolyzeContext`, `call_native(UIElement)(...)` raises unconditionally outside transformed code, and `@pyrolyze_slotted` / `SlotRuntimeContext`-injected helpers (such as `grip_pyrolyze.use_grip_child_context`) require an injected runtime context.

Instead of skipping transformation, **when `DirectRuntimeMode` is active at import time, the `#@pyrolyze` import hook runs the existing AST validator and emits a thin Direct transform** (no `SlotExpr`, no `DirtyStateContext`/`DM`, no YIDL `pass_scope`, and no 60-`MISSING`-kwarg nested wrappers for generated widgets):

```mermaid
flowchart LR
    Src["#@pyrolyze Module Source"] --> Val["Existing AST Validator (rejects unkeyed loops & bad hooks)"]
    Val -->|TransactionalRuntimeMode| TX["Existing v3_14 Transactional Rewrite (SlotExpr + DM + YIDL)"]
    Val -->|DirectRuntimeMode| DX["Thin Direct Rewrite (Plain Python + Direct Helpers)"]
    TX --> ME["Shared MountableEngine Subclass Seam"]
    DX --> ME
```

### 3.1 Supported Author Forms & Exact Dispatch Rules

Every claimed shared author form compiles cleanly in Direct Mode:

| Author form | Direct-transform lowering & runtime dispatch |
|---|---|
| `@pyrolyze def comp(a, b): ...` | Emits `__pyr_direct_comp(a, b)` (plain Python body) and binds `comp` via `@pyrolyze_component_ref(ComponentMetadata('comp', _func=None, direct_func=__pyr_direct_comp))` with a callable wrapper: calling `comp(*args, **kwargs)` inside an active `_DirectExecutionFrame` appends `_ComponentEmit(fn=__pyr_direct_comp, args=args, kwargs=kwargs, site_id=..., key_path=...)`; calling outside a Direct frame raises `CallFromNonPyrolyzeContext`. |
| `call_native(factory)(*args, **kwargs)` | Direct transform lowers `call_native(factory)(*args, **kwargs)` to `__pyr_direct_call_native(factory, *args, **kwargs)` (and in a `with` header, `__pyr_direct_native_container(...)`), which invokes `factory(*args, **kwargs)` to obtain a `UIElement | None` and appends a `_NativeEmit` to the active `_DirectExecutionFrame`. Calling `call_native(...)` outside a Direct frame still raises `CallFromNonPyrolyzeContext`. |
| Generated UI catalog calls (`Qt.CQLabel("Hi")`, `with Qt.CQVBoxLayout(spacing=0):`) | Generated catalog classes expose `WIDGET_SPECS` and a sparse direct-call dispatch: under `DirectRuntimeMode`, `Qt.CQLabel("Hi")` maps positional/keyword arguments directly against the widget’s `UiWidgetSpec` into a sparse `_NativeEmit(kind="QLabel", props={"text": "Hi"}, ...)` without packing `MISSING` defaults or spawning a nested component fiber. |
| Built-in hooks (`use_state`, `use_memo`, `use_effect`, `use_mount`, `use_unmount`, `use_app_context`) | Direct transform injects `__pyrolyze_ctx=__pyr_direct_ctx()` (a lightweight `_DirectSlotContext` implementing `SlotRuntimeContext` backed by `fiber.hooks[cursor]` and `frame.overrides`). Return values of `UseEffectRequest` register post-patch effects on the fiber; return values of `ExternalStoreRef` (from `use_app_context`, core `pyrolyze.hooks.use_grip(source)`, or `grip_pyrolyze.use_grip(grip, ctx=...)`) are unwrapped and subscribed by `__pyr_direct_bind_store(ref)` into `fiber.hooks[cursor]`. |
| Custom `@pyrolyze_slotted` / `SlotRuntimeContext`-injected helpers (e.g., `use_grip_child_context`, `advertise_mount`) | Direct transform recognizes the exact same slotted/injected call signatures as the existing compiler and passes `__pyrolyze_ctx=__pyr_direct_ctx()` (or `runtime=__pyr_direct_ctx()` for `advertise_mount`). `PyrolyzeMountAdvertisementRequest` returned by `advertise_mount(...)` appends a `_MountAdvertEmit` into the active container’s child list. |
| `for x in keyed(seq, key=fn):` | Lowers to `__pyr_direct_keyed(seq, key_fn=fn, loop_site=N)` which pushes `(loop_site, key_val)` onto `frame.key_stack`, checks duplicate keys within that loop invocation, and pops on exit. Unkeyed `for` loops containing component, native, or hook calls remain rejected at import time by the existing AST validator. |
| `with mount(*selectors):` & `with app_context_override[KEY](val):` | Push/pop entries on `frame.mount_stack` and `frame.override_stack` in `try/finally`. |

**Explicitly unsupported / deferred forms in Revision 2:**
- No new `use_external_store` public export is added (core `pyrolyze.hooks.use_grip(source)` and `grip_pyrolyze.use_grip(grip, ctx=...)` are preserved as distinct existing hooks, both returning `ExternalStoreRef` unwrapped by `__pyr_direct_bind_store`).
- Uncompiled `@pyrolyze` functions outside `#@pyrolyze` modules remain rejected (`PyrolyzeNotCompiledError`).

### 3.2 Concrete Author Traces

**Trace A — Published Qt README (`hello_ui.py`: `hello` → `counter_button` → `call_native(UIElement)`):**
1. `hello()` runs inside `root`’s `_DirectExecutionFrame`.
2. `count, set_count = use_state(0)` receives `_DirectSlotContext`, initializes `_StateHook(0)` at `fiber.hooks[0]`, returns `(0, set_count)`.
3. `with Qt.CQMainWindow(windowTitle=..., minimumWidth=320):` → `with Qt.CQWidget():` → `with Qt.CQVBoxLayout():` push sparse `_NativeEmit` containers onto `frame.emit_stack`.
4. `Qt.CQLabel("Hello from PyRolyze")` appends sparse `_NativeEmit("QLabel", {"text": "Hello from PyRolyze"})`.
5. `counter_button(count, set_count)` invokes the Direct wrapper, appending `_ComponentEmit(fn=__pyr_direct_counter_button, args=(0, set_count), site_id=...)`.
6. Reconciler mounts `_ComponentFiber` for `counter_button`, runs `__pyr_direct_counter_button(0, set_count)`.
7. `ui.push_button(...)` builds the unified descriptor; `call_native(UIElement)(kind=button.kind, props=dict(button.props))` executes `__pyr_direct_call_native`, producing `_NativeEmit(kind="QPushButton", props=...)` with `on_clicked` wired through the adapter’s event dispatcher.
8. Clicking the button calls `set_count(lambda c: c + 1)`, marks `hello`’s fiber dirty, posts one Qt flush, re-runs `hello()`, matches `QMainWindow`/`QWidget`/`QVBoxLayout`/`QLabel` (unchanged props skipped), updates `counter_button` (`args` changed `0 → 1`), and patches `QPushButton.setText("Clicked 1 times")` in place.

**Trace B — Nested GRIP helper (`grip_pyrolyze.push_grip_context` → `use_grip_child_context` → `app_context_override` → `use_grip`):**
1. Parent calls `push_grip_context("coins:1", coin_panel)`.
2. Inside `__pyr_direct_push_grip_context`:
   - `next_ctx = use_grip_child_context("coins:1")` is detected as `@pyrolyze_slotted` with `SlotRuntimeContext` parameter and receives `_DirectSlotContext`.
   - `use_grip_child_context` calls `use_grip_app_context(__pyrolyze_ctx=ctx)`, which reads `ctx.get_authored_app_context(GRIP_CONTEXT_KEY)` (falling back to `ctx.get_app_context(GRIP_PYROLYZE_SESSION_KEY).main_presentation_context`) and returns the child `GripContext`.
   - `with app_context_override[GRIP_CONTEXT_KEY](next_ctx):` pushes `(GRIP_CONTEXT_KEY, next_ctx)` onto `frame.override_stack`.
   - `coin_panel()` captures that lexical override map on its `_ComponentFiber`.
3. Inside `coin_panel`, `price = use_grip(COIN_PRICE_USD)` receives `_DirectSlotContext`, resolves `GRIP_CONTEXT_KEY` → `next_ctx`, returns `ExternalStoreRef(identity=drip, subscribe=..., get=drip.get)`.
4. `__pyr_direct_bind_store(ref)` checks `fiber.hooks[cursor]`: if `(existing.identity is ref.identity)`, returns `ref.get()` in `O(1)` without re-subscribing; otherwise subscribes once, registers the unsubscribe callback on the attempt resource log, stores it at `fiber.hooks[cursor]`, and returns `ref.get()`.

---

## 4. Safety, Isolation & Adapter Ownership Contracts

### 4.1 Root-Local Execution Scope (`Safety P2-1`)

All active render state lives inside a single root-owned `@dataclass(slots=True)` `_DirectExecutionFrame`:
- `runtime: DirectRenderContext`
- `fiber: _ComponentFiber`
- `emit_stack: list[list[_EmitItem]]`
- `key_stack: list[tuple[int, Any]]` (pairs of `(loop_site_id, item_key)`)
- `mount_stack: list[tuple[SlotSelector, ...]]`
- `override_stack: list[tuple[AppContextKey[Any], Any]]`
- `attempt: _AttemptResourceLog`

A single thread-local / `ContextVar` cell `_CURRENT_DIRECT_FRAME` holds the active frame:
- Entering a root mount/flush or nested synchronous `mount_root` of Root B saves `prev = _CURRENT_DIRECT_FRAME`, installs Root B’s fresh frame, and restores `prev` in `finally` (even if Root B raises).
- Before invoking any user lifecycle callback (`on_mount`, `on_unmount`, `use_effect`, event handlers) that could pump the GUI loop, `_CURRENT_DIRECT_FRAME` is suspended (`None`) and restored in `finally`.
- **Trace (`Direct A → Direct B` inside A’s active keyed/mount/override scope):** A’s `key_stack`, `mount_stack`, and `override_stack` live on `frame_a`. When A synchronously mounts B, `frame_b` starts with empty stacks; B resolves only its own mounts and app contexts. If B raises, `finally` restores `frame_a` intact and B’s `_AttemptResourceLog` cleans up B’s partial resources without disturbing A.

### 4.2 Adapter-Owned Native Boundary & Multi-Backend Seam (`Safety P2-5`, `Consistency P2-6`)

Direct Mode **never** calls raw `_create_mountable` or standalone `apply_mount_states` bypassing `MountableEngine` subclasses. Instead, `MountableEngine` defines a small adapter-owned direct mutation interface that subclasses inherit automatically:

- **`with engine._operation_scope():`** (default no-op; DearPyGui overrides to bind `dpg_host_token`).
- **`engine.direct_create_node(kind, props, *, slot_id, call_site_id, parent=None, mount_point=None)`**: resolves `spec`, runs `_with_implicit_parent_constructor_props` when `parent` and `mount_point` are provided (Tk child parenting), runs inside `_node_scope(slot_id)` (DearPyGui tag binding), creates the mountable, connects events, registers `self._event_nodes[id(mountable)] = node`, computes `_value_prop_names`, and returns a `MountedMountableNode`.
- **`engine.direct_patch_props(node, next_props)`**: computes changed props using `values_changed`, rejects `READONLY`, triggers `direct_remount_node` on kind change or `CREATE_ONLY_REMOUNT`, and applies updates through `self._apply_changed_props`, `self._apply_changed_methods`, and `self._apply_mount_events`—so **Qt’s `_PySide6MountableEngine._apply_props` / `_apply_method` `_engine_write` guards run on every write!**
- **`engine.direct_sync_children(parent_node, flattened_children_and_adverts)`**: builds `MountState`s via `MountableEngine`’s `_build_mount_advert_dag` + `_flatten_native_mount_attachments` when adverts or structural/mount changes occur, and applies them through `self._apply_child_mount_states`—so **Qt’s `_release_replaced_widget_layout` and `reconcile_box_layout_children` always execute on layout replacements and `QBoxLayout` updates!**

**Backend admission order:**
- **Initial gate (Qt-first):** `pyrolyze-qt6` (`_PySide6MountableEngine` + `QtRoot` / `mount_root`) is the first admitted backend, verified against layout replacement, `QBoxLayout` reordering, and controlled-widget tests.
- **Later backend slices (Tk & DearPyGui):** Tk admission requires root `master` preparation (`_with_host_master`) plus two-host root/child/explicit-`master`/advert tests; DearPyGui admission requires `_operation_scope`/`_node_scope` host/tag binding tests. Neither backend is claimed as admitted until its gate passes.

### 4.3 Flush Reentry, Ordering & Deferred Retirement (`Safety P2-2`)

`DirectRenderContext` mirrors `RenderContext` + `QtRoot`’s serialization contract:
- `_active_operation_depth: int` guards mount, flush, native patching, and post-patch effect delivery (one active mount/flush per root).
- `_rearm_flush: bool` records dirty requests arriving while `_active_operation_depth > 0`.
- **Render-thread rule:** Calling a `use_state` setter from an off-UI thread preserves the existing render-thread contract (marshals via `post_if_off_render_thread` when a poster is installed, or raises if disallowed); off-thread external-store/GRIP notifications always marshal via `poster.post(...)` and validate `not self._closed and not fiber.unmounted` upon delivery.
- **Trace 1 (`value 1 → nested notification for value 2`):** Outer flush sets `_active_operation_depth = 1`, reads `value 1`, patches widget to `1`, and invokes a callback/effect that pumps Qt. Worker notification for `value 2` arrives on GUI thread, marks fiber dirty, sees `_active_operation_depth > 0`, and sets `_rearm_flush = True` without starting an overlapping flush. When outer flush unwinds to depth `0`, it sees `_rearm_flush == True` and posts one follow-up flush that reads `value 2` and patches widget to `2`.
- **Trace 2 (`close()` during nested loop):** Inside the nested loop, `root.close()` sets `closed = True`; because `_active_operation_depth > 0`, retirement waits. When the outermost flush exits `finally` at depth `0`, it sees `closed == True`, suppresses `_rearm_flush`, runs `_retire()`, and ignores any previously posted callbacks.

### 4.4 Nested Keyed Identity & Duplicate Diagnostics (`Safety P2-3`)

- Every `keyed(seq, key=fn)` loop gets a compiler-assigned `loop_site: int` and maintains a local `seen_keys: set[Any]` for that execution. Emitting a duplicate key inside one loop immediately raises `ValueError(f"duplicate key {key!r} in keyed loop")` **before** any child patching runs.
- `frame.key_stack` pushes `(loop_site, key_val)` on each iteration; every emitted `_ComponentEmit` / `_NativeEmit` captures:
  - `key_path = tuple(frame.key_stack)` (full ancestor loop key path)
  - `site_id` (static call-site integer assigned by the Direct transform)
  - For unkeyed siblings at the same `site_id`, an intra-scope occurrence ordinal.
- Reconciliation matches children by `(callable_or_kind, site_id, key_path, occurrence)`.
- **Trace (nested loops flattened into one container):** Outer loop keyed by team (`"A"`, `"B"`), inner loop keyed by member (`1`, `2`):
  - Team A, Member 1 has `key_path = ((1, "A"), (2, 1))`.
  - Team B, Member 1 has `key_path = ((1, "B"), (2, 1))`.
  - Reordering teams to `["B", "A"]` preserves both rows’ exact hook state, GRIP subscriptions, and widgets because their full `key_path` tuples are distinct.
  - Passing duplicate member ID `1` twice inside Team A triggers `seen_keys` duplicate rejection before patching.

### 4.5 Guarded Author-Value Comparison (`Consistency P2-5`, `Safety P2-4`)

Component memoization (`_should_skip_component_fiber`) and prop/dep comparisons use `pyrolyze.runtime._equality.values_equal` / `values_changed` (identity-first `a is b`, catching non-Boolean / raising `__eq__` and treating indeterminate comparisons as changed):
- Same-object argument reuse (`Arr(1)` passed unchanged): `a is b` succeeds in `O(1)` per argument without invoking `__eq__`; child is retained (and reasserted only if `subtree_has_value_props`).
- Distinct array-like argument (`Arr(1)` → `Arr(2)` in positional `args` or `kwargs`): `values_equal` catches the ambiguous truth value, returns `False`, and the child re-renders cleanly without raising.
- Cost is `O(len(args) + len(kwargs))` (constant-time per argument only when object identity holds).

### 4.6 Controlled Widgets & Event Ownership (`Safety P2-6`)

Because every Direct native widget is created and replaced through `MountableEngine.direct_create_node` / `direct_remount_node`:
- `engine._event_nodes[id(mountable)]` always maps the live widget to its current `MountedMountableNode` (with up-to-date `effective_props` and `_value_prop_names`), and `_forget_mountable_events` clears it on replacement or disposal.
- **Trace 1 (rejected edit, empty dirty queue):** User clicks a controlled checkable `QPushButton(checked=False)` whose `on_clicked` changes no state. `after_event_dispatch(mountable)` schedules `reassert_value_props(mountable)`, which finds `node = engine._event_nodes[id(mountable)]`, sees live `isChecked() == True != False`, and resets it to `False` inside `self._engine_write(mountable)`.
- **Trace 2 (accepted edit):** Handler updates state to `True`; flush patches `node.effective_props["checked"] = True` inside `_engine_write`, preserving cursor/selection state.
- **Trace 3 (late delivery after replacement):** Replacement removes old `id(old_mountable)` from `_event_mountables` / `_event_nodes`, making any queued late Qt signal on the old object a silent no-op.

### 4.7 Failure & Resource Ownership in Pure Direct Mode (`Safety P2-7`)

Pure Direct Mode does **not** roll back partial mutations, so it must define strict resource accounting and root health:
- Every mount or flush attempt opens an `_AttemptResourceLog` recording newly created `MountedMountableNode`s and newly subscribed external-store/GRIP `unsubscribe` handles **immediately upon acquisition** (before parent child-list installation).
- **Failure before native attachment (e.g., child B raises during initial mount after child A subscribed and created a widget):** `mount` catches the exception, unwinds `_AttemptResourceLog` to unsubscribe child A’s GRIP listeners, unregister its events, and dispose its widget, closes the `AppContextStore`, and re-raises. Zero leaked resources.
- **Failure mid-attachment or during remount (after `on_unmount` or partial native mutation):** The tree’s native state is now uncertain. The runtime marks `self._retired_on_fault = True`, drains idempotent teardown of both installed fibers and remaining `_AttemptResourceLog` resources (running remaining `on_unmount` handlers and `use_effect` cleanups, collecting errors into an `ExceptionGroup` per `MountableEngine` rules), closes the host, and re-raises so the caller knows a new root is required.
- **Post-patch lifecycle or `use_effect` failure:** All remaining effects/cleanups drain; errors are collected and raised after the pass completes. The root remains usable unless `close()` was invoked.

---

## 5. Semantic Comparison Matrix

| Semantic Rule | Transactional Mode (`RenderContext` + YIDL) | Direct Mode (`DirectRenderContext`) |
|---|---|---|
| Process selection | Default (`TransactionalRuntimeMode`) | Opt-in at startup (`DirectRuntimeMode`); single mode per process |
| `#@pyrolyze` compilation & AST validation | Required (`PyrolyzeNotCompiledError` if missing) | Required (`PyrolyzeNotCompiledError` if missing); rejects unkeyed loops & bad hooks |
| Supported author forms | Full PyRolyze surface | Full Qt-first surface (`@pyrolyze`, `call_native`, generated `Qt.CQ*`, hooks, `@pyrolyze_slotted`/`SlotRuntimeContext` helpers, `keyed`, `mount`, `advertise_mount`, `app_context_override`, core & GRIP `use_grip`) |
| Statement-level dirt skipping (`DM`) | Yes | No (component-boundary memoization via `values_equal`) |
| Mid-render failure recovery | Candidate graph rollback prior to native reconcile; sibling isolation in posted drain | **No rollback:** initial mount cleans all acquired resources; mid-mutation fault retires root cleanly |
| `use_effect` timing (`Consistency P3-1`) | Runs during `flush()` **before** `QtRoot.reconcile()` (reads prior native widget state on update) | Runs **after** native patching within flush (reads **updated** native widget state on update; intentional difference, tested explicitly) |
| Controlled widgets & live value-prop reassertion | Supported (`_event_nodes` + `after_event_dispatch`) | Supported via same `MountableEngine._event_nodes` + `after_event_dispatch` |
| Initial backend scope | Qt, Tk, DearPyGui | Qt-first (`pyrolyze-qt6`); Tk and DearPyGui admitted in separate backend slices |

---

## 6. Phased Implementation & Verification Plan

Verification distinguishes **shared author-facing behavioral fixtures** (executed in separate Transactional and Direct subprocesses so single-mode-per-process is respected) from **mode-specific tests** (compiler AST goldens and YIDL rollback tests stay Transactional-only; Direct effect timing, fault-retirement, and startup mode-lock tests are Direct-specific):

1. **Slice 0 — Process mode configuration, thin Direct AST transform & core fiber runtime (Hydo generic backend)**
   - Implement `TransactionalRuntimeMode` / `DirectRuntimeMode`, `configure_runtime`, bytecode cache keying, and the thin Direct transform in `pyrolyze.compiler`.
   - Implement `_DirectExecutionFrame`, `DirectRenderContext`, `_DirectSlotContext`, nested `key_path` + duplicate-key diagnostics, `values_equal` memoization, `_AttemptResourceLog`, and `MountableEngine` direct adapter methods (`direct_create_node`, `direct_patch_props`, `direct_sync_children`, `direct_remount_node`).
   - Gate: Hydo fixtures for hooks, `call_native`, nested keyed loops, duplicate keys, array-like props (`test_rr_l03_equality.py` fixture), `advertise_mount`, nested Direct roots (`Direct A → Direct B`), and fault-injected partial mount/remount retirement.
2. **Slice 1 — Scoped contexts, GRIP integration & `QtRoot` admission**
   - Support `app_context_override`, `use_app_context`, core `use_grip`, and `grip_pyrolyze` (`use_grip`, `push_grip_context`, `use_grip_child_context`) through `_DirectSlotContext` + `__pyr_direct_bind_store`.
   - Add `configure_store` to `pyrolyze_qt6.native_host.mount_root`, wire sparse direct dispatch on `PySide6UiLibrary`, and verify `QtRoot` reentry/nested-close, layout replacement (`_release_replaced_widget_layout`), `QBoxLayout` reconciliation, controlled widgets (rejected edit / accepted edit / late callback), and effect-timing test observing updated widget state.
   - Gate: Unchanged `pyrolyze-qt6/README.md` `hello_ui.py` fixture, two coexisting Qt roots (closing one keeps peer active), ambient GRIP app setup/close, and real-app demos (`grip-py-demo`, File Compare, Financial Charts).
3. **Slice 2 — Paired performance verification**
   - Benchmark Transactional vs Direct vs Edifice on both offscreen 1,000-row fixtures (recording exact Git SHAs in JSON output) and real-window repaint workloads from `dev-docs/QtUpdateLatency.md`.
4. **Slice 3 — Additional backend admission (separate gates)**
   - Admit `pyrolyze-tk` (host `master` injection, two-host test, explicit `master`, advert routing) and `pyrolyze-dearpygui` (`_operation_scope` / `_node_scope` host & tag binding) only after each backend’s proof tests pass.

---

## Appendix A — Non-Normative Research Note: Staged Pre-Native-Write Discard

*Out of scope for the Pure Direct Mode acceptance gate above. Recorded here strictly as a future research direction.*

- **What can be staged without YIDL:** A future experiment could stage hook mutations, tentative GRIP subscriptions, and a flat list of pending native operations inside `DirectRenderContext` during fiber execution, applying native operations only after all dirty fibers finish rendering cleanly.
- **Exact failure boundaries (what can and cannot be rolled back):**
  1. **Staging failure (before any native write begins):** Discarding the pending native-op list, restoring hook slots from an undo slice, and unsubscribing tentative GRIP subscriptions leaves native widgets completely untouched—matching Transactional Mode’s pre-reconcile graph-rollback boundary.
  2. **Commit-phase failure (e.g., 1st native setter or layout detach succeeds, 2nd native write raises):** Discarding remaining queued writes **cannot** undo the 1st already-executed native mutation or any Qt signal it already emitted; the root enters fault retirement just as in Pure Direct Mode.
  3. **Post-publication effect failure:** Native writes are already visible to observers; remaining effects/cleanups drain and errors are reported.
- Any claim of stronger commit-time atomicity or sibling savepoints over shared native layouts would require a separate architecture design and fault-injection review gate.
