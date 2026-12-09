# Direct Mode Design Proposal (Revision 4)

**Status:** Revised design proposal (not yet implemented in production; ready for final Consistency and Safety GO closure against Round 3 verdict).  
**Scope:** Specifies a **process-wide, opt-in Direct Mode** runtime (`DirectRuntimeMode`) as an alternative to the default YIDL-backed Transactional Mode (`TransactionalRuntimeMode`). The initial implementation and acceptance scope is **Qt-first** (`pyrolyze` core + `grip-pyrolyze` + `pyrolyze-qt6`), designed around `MountableEngine`’s adapter-owned seam so `pyrolyze-tk` and `pyrolyze-dearpygui` can be admitted in subsequent backend slices without redesigning the core runtime.  
**Key architectural decisions:**
1. **Single mode per process (immutable at startup):** A process runs either all Transactional (default) or all Direct; mixed-mode execution within one process is disallowed.
2. **`#@pyrolyze` compilation stays mandatory:** No compilerless `@pyrolyze` decoration. Existing `PyrolyzeNotCompiledError` import-time diagnostics remain unchanged.
3. **Explicit frame passing & adapter-owned native seam:** Direct-transformed bodies take an explicit local frame argument (foreign/untransformed callers cannot borrow an active render frame), and native creation, prop/method/event patching, layout replacement, child-only remount propagation, and controlled-widget registration route through `MountableEngine`’s subclass-hookable methods.
4. **Pure Direct failure semantics only:** Staged pre-native-write discard is removed from this specification’s acceptance scope and isolated as a non-normative research note in Appendix A.

---

## 1. Motivation & Benchmark Provenance

The tracked Qt latency study (`dev-docs/QtUpdateLatency.md`) reports two broad cost regimes in Transactional Mode: sparse updates scale with whole-tree native reconciliation, and bulk updates are dominated by component reruns and repeated runtime work. The prototype measurements below explore whether bypassing per-statement `SlotExpr` / `DirtyStateContext` lowering, nested widget wrappers, and YIDL transactions in a dedicated Direct Mode yields enough headroom to justify full implementation.

### Saved Prototype Evidence (`scratch/direct-mode-probe/results.json`)

A narrow, read-only local prototype (`scratch/direct-mode-probe/direct_runtime.py`, `probe_views.py`, `run_probe.py`) was measured in three fresh serial subprocesses under `QT_QPA_PLATFORM=offscreen`.

**Recorded protocol, provenance limits, and timer boundaries:**
- **What `run_probe.py` and `results.json` directly record:** Three serial arms (`edifice`, `transactional`, `direct_probe`), offscreen Qt (`QT_QPA_PLATFORM=offscreen`), the resolved `pyrolyze.__file__` import path for each arm (local workspace `pyrolyze/src` for `transactional` and `direct_probe`), and the elapsed milliseconds below.
- **What `results.json` does *not* record (explicitly unverified by this artifact):** Exact Git SHAs, worktree dirty status or diff, interpreter/package version manifest (observed externally as CPython 3.12.12, PySide6 6.12.0, Edifice 5.0.1, not stamped in `results.json`), or any causal proof explaining why the worktree `transactional` sparse values (`7.708–8.234 ms`) differed from other runs.
- **Sample counts and timer boundaries:**
  - **Plain 1,000-row list:** Mount median = 3 measured runs after 2 warmups; `update_one` and `update_all` medians = 5 measured runs after 2 warmups, timed through the imported external helper `compare_integration.timed_update` (outside `scratch/direct-mode-probe/`) checking expected `QLabel.text()` and widget identity. Offscreen execution excludes window painting and display latency.
  - **Live GRIP 4×250 dashboard:** Mount = 1 cold observation per process after creating `DashboardSources`; `local_grip`, `local_state`, and `shared_grip` medians = 5 measured runs after 2 warmups, starting before the source setter and stopping when `app.processEvents()` observes the expected `QLabel.text()`. Assertions verify the 4-pane `QGridLayout`/`QVBoxLayout` structure, unchanged widget identities, exact text on all 1,000 `QLabel`s, unchanged `_priority_subs` listener sets on all 1,001 `Drip`s, and release of every listener on `close()`.

| Workload (1,000 rows, offscreen Qt, no repaint) | Edifice (`results.json`) | Transactional worktree (`results.json`) | Direct Mode Probe (`results.json`) | Direct vs Edifice |
|---|---:|---:|---:|---:|
| Plain list: mount 1,000 (3 runs) | 47.904 ms | 628.343 ms | **32.655 ms** | 1.47× faster |
| Plain list: update 1 row (5 runs) | 0.179 ms | 7.708 ms | **0.021 ms** | 8.5× faster |
| Plain list: update all 1,000 (5 runs) | 14.661 ms | 483.744 ms | **4.998 ms** | 2.9× faster |
| Live GRIP (4×250): mount 1,000 (1 run) | 92.198 ms | 1,273.580 ms | **63.959 ms** | 1.44× faster |
| Live GRIP: update 1 row GRIP (5 runs) | 0.183 ms | 8.234 ms | **0.034 ms** | 5.4× faster |
| Live GRIP: update 1 row state (5 runs) | 0.093 ms | 7.658 ms | **0.017 ms** | 5.5× faster |
| Live GRIP: update all 1,000 shared (5 runs) | 19.219 ms | 1,022.213 ms | **5.662 ms** | 3.4× faster |

**Limits of the probe:** The probe uses its own narrow shims (`direct_component`, `DirectQt`), omits events, controlled-widget reassertion, `use_effect`, `advertise_mount`, `app_context_override`, and full adapter hooks, and measures offscreen without repaint. **Production headroom hypothesis:** Adding full Direct Mode functionality through the adapter seam described below will add measurable overhead over the probe; achieving Edifice-class performance in production is a hypothesis to be verified at the Slice 2 gate (recording exact Git SHAs, clean/dirty status, package versions, and real-window repaint timings).

---

## 2. Process-Wide Mode Selection & Qt Root Lifecycle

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
- If a component compiled/pickled for one mode is passed to a host running the other mode (e.g., stale metadata without the active mode's entry point), `mount_root` validates the callable **before** allocating any host, store, or widget resources and raises `RuntimeError`.

### 2.3 Qt Root Entry Point, Direct Flush Route & Native Teardown Ownership (`Consistency P2-4`)

`pyrolyze_qt6.native_host.mount_root` preserves its default signature and adds an optional store-configuration callback returning `None` so callers (including ambient GRIP applications) can install app contexts on the host-bound store **before** first mount:

```python
def mount_root(
    component: ComponentRef[...],
    *args: Any,
    configure_store: Callable[[AppContextStore], None] | None = None,
) -> QtRoot: ...
```

*(Note: `Tk` and `DearPyGui` do not ship `mount_root` at their pinned commits and are out of scope for the initial Qt-first gate; see §4.2 for how their adapters fit later slices.)*

**Exact division of flush, host node representation, and native teardown in `QtRoot`:**

| Responsibility | Transactional Mode (`RenderContext`) | Direct Mode (`DirectRenderContext`) |
|---|---|---|
| `QtRoot.post_flush` route | Calls `flush()`, then calls `self.reconcile()` (`reconcile_window_content(self.host, self.context.committed_ui())`). | Calls `flush()` **only** (Direct flush patches native widgets in place through `host.engine._engine`; if the top-level root remounts, `on_root_replaced` refreshes `host.root_node` / `host.root_widget` and reapplies presentation when `host._shown` is `True`); does **not** call `reconcile_window_content` or `committed_ui()`. |
| `host.root_node` & presentation on root remount | `MountedWidgetNode` wrapping the root `MountedMountableNode`; `reconcile_window_content` calls `show()` + `_show_attached_window_chrome(...)` whenever `host._shown` is `True`. | `MountedWidgetNode` wrapping the Direct root’s `MountedMountableNode` (created via `host.engine._to_widget_node(mounted)` after initial mount). On a top-level root remount, `on_root_replaced(node)` runs `host.engine._sync_widget_node(host.root_node, node)`, sets `host.root_widget = host.root_node.widget`, and—**if `host._shown` is `True` and `host.root_widget is not None`**—calls `host.root_widget.show()` and `_show_attached_window_chrome(host.root_widget)` (mirroring `native_host.py:92–104`) before deferred disposal retires the old widget; if `host._shown` is `False`, the replacement stays hidden. |
| **Sole owner of native teardown** | `NativePySide6Host.close()` calls `host.engine.unmount(root_node)` after `context.unmount()`. | **`DirectRenderContext.unmount()` is the sole owner** of fiber teardown, `on_unmount`, `use_effect` cleanups, GRIP unsubscriptions, event deregistration, and `MountedMountableNode` disposal. During `QtRoot._retire()` in Direct Mode: (1) run `self.context.unmount()`, (2) clear `self.host.root_node = None` so `host.close()` does **not** double-unmount, (3) run `self.context.close_app_contexts()`, (4) run `self.host.close()` (which closes the shown `QWidget` window if still valid). |

**Step-by-step Qt root traces:**
1. **Plain Qt app update & repeated `close()` (`hello_ui.hello`):**
   - `mount_root(hello)` validates `hello._pyrolyze_meta.direct_func` before allocating anything, creates `host = create_host()`, `store = AppContextStore(host_app=host.app)`, and `context = DirectRenderContext(engine=host.engine._engine, app_context_store=store, on_root_node_changed=...)`, builds `QtRoot`, binds `context.set_flush_poster(root.post_flush)`, and mounts `hello()`. `host.root_node` is set via `host.engine._to_widget_node(root_mounted)` and `host.root_widget = host.root_node.widget`.
   - User clicks `counter_button` → `set_count` marks `hello`’s fiber dirty → `root.post_flush` queues `_flush` on `QtUiPoster` → GUI thread executes `flush()` (patching `QPushButton.setText("Clicked 1 times")` directly, skipping `reconcile_window_content`) → returns cleanly.
   - Idle `root.close()` marks `root.closed = True`, calls `_retire()`: `context.unmount()` runs `on_unmount`, effect cleanups, and disposes the native widget tree once → sets `host.root_node = None` → `store.close_all()` → `host.close()` closes the window if shown. A second `root.close()` returns immediately as an idempotent no-op.
2. **Ambient GRIP Qt root:**
   ```python
   def setup_grip(store: AppContextStore) -> None:
       install_grip_session(store, grok)

   root = mount_root(dashboard, size, runtime_data, configure_store=setup_grip)
   ```
   `setup_grip(store)` runs on `AppContextStore(host_app=host.app)` before initial mount and returns `None`. `root.close()` releases every GRIP subscription owned by `root`, closes `store`, and closes `host`, leaving caller-owned `grok` open for caller teardown.
3. **Two coexisting Direct Qt roots (`root_a`, `root_b`) & top-level root remount presentation:**
   - Each root owns its own `NativePySide6Host`, `AppContextStore`, `DirectRenderContext`, and `_DirectExecutionFrame`.
   - **Shown top-level remount** (e.g., `root_a.host.show()` called, then `root_a` updates `CQMainWindow.flags` or swaps `QWidget → QMainWindow` without setting an explicit `visible` prop): `direct_remount_node` holds disposal of `old_mountable` in `_deferred_disposals`, calls `on_root_replaced(node)` which refreshes `host.root_node`/`host.root_widget` and—seeing `host._shown is True`—calls `host.root_widget.show()` and `_show_attached_window_chrome(host.root_widget)`, runs replacement `on_mount`, and then retires `old_mountable` **once** from `_deferred_disposals`. The replacement window remains visible with attached chrome.
   - **Unshown top-level remount** (before `host.show()`): `host._shown` is `False`, so `on_root_replaced(node)` refreshes `host.root_node`/`host.root_widget` without calling `show()`, leaving the replacement hidden while retiring `old_mountable` once.
   - Closing the remounted `root_a` runs `root_a._retire()` (sole teardown via `DirectRenderContext.unmount()`, clearing `host.root_node = None`, closing `store` and `root_a`'s shown window); subsequent state or GRIP updates on peer `root_b` continue delivering and updating `root_b`’s widgets normally.

---

## 3. Author Execution Contract (Thin Direct AST Transform)

When `DirectRuntimeMode` is active at import time, the `#@pyrolyze` import hook runs the **existing AST validator** (rejecting unkeyed `for` loops containing component/native/hook calls, invalid hook positions, etc.) and emits a **thin Direct transform** (no `SlotExpr`, no `DirtyStateContext`/`DM`, no YIDL `pass_scope`, and no 60-`MISSING`-kwarg nested wrappers for generated widgets):

```mermaid
flowchart LR
    Src["#@pyrolyze Module Source"] --> Val["Existing AST Validator (rejects unkeyed loops & bad hooks)"]
    Val -->|TransactionalRuntimeMode| TX["Existing v3_14 Transactional Rewrite (SlotExpr + DM + YIDL)"]
    Val -->|DirectRuntimeMode| DX["Thin Direct Rewrite (Explicit Frame Param + Direct Helpers)"]
    TX --> ME["Shared MountableEngine Subclass Seam"]
    DX --> ME
```

### 3.1 Supported Author Forms & Exact Dispatch Rules

| Author form | Direct-transform lowering & runtime dispatch |
|---|---|
| `@pyrolyze def comp(a, b): ...` | Emits `def __pyr_direct_comp(__pyr_frame, a, b): ...` taking the explicit local render frame as its first parameter. The public `comp` symbol remains a wrapper that **always raises `CallFromNonPyrolyzeContext`** (matching `rewrite.py:500–523`) and carries `ComponentMetadata('comp', _func=None, direct_func=__pyr_direct_comp)`. Calls to `comp(x, y)` **inside** a transformed Direct body are rewritten to `__pyr_direct_emit(__pyr_frame, comp, site_id, x, y)`. Foreign or untransformed callers therefore **cannot** emit into an active frame. |
| `call_native(factory)(*args, **kwargs)` | Direct transform lowers `call_native(factory)(*args, **kwargs)` inside a transformed body to `__pyr_direct_call_native(__pyr_frame, site_id, factory, *args, **kwargs)` (and in a `with` header, `__pyr_direct_native_container(__pyr_frame, site_id, factory, *args, **kwargs)`). Calling `call_native(...)` outside a transformed Direct body still raises `CallFromNonPyrolyzeContext`. |
| Generated UI catalog calls (`Qt.CQLabel("Hi")`, `with Qt.CQVBoxLayout(spacing=0):`) | Under `DirectRuntimeMode`, generated catalog classes expose sparse direct-call emission bound against `WIDGET_SPECS`, invoked via `__pyr_direct_emit_widget(__pyr_frame, site_id, widget_desc, *args, **kwargs)` so positional/keyword arguments map directly into a sparse `_NativeEmit` without packing `MISSING` defaults or spawning a nested component fiber. |
| Built-in & custom `SlotRuntimeContext`-annotated / `@pyrolyze_slotted` helpers (`Consistency P2-2`) | Direct transform reuses PyRolyze’s **exact annotation-based parameter resolution** (`runtime_context_param_name` and `call_with_optional_runtime_context` from `pyrolyze.runtime.slot_call_core`). Rather than hard-coding `__pyrolyze_ctx`, it inspects the callee’s `SlotRuntimeContext`-annotated parameter name (e.g., `ctx` for `use_toggle`, `__pyrolyze_ctx` for `use_state`/`use_grip_child_context`, `runtime` for `advertise_mount`), injects `_DirectSlotContext(__pyr_frame)` **only when the caller did not already supply that keyword**, and preserves any explicitly supplied caller argument. Return values are handled uniformly by `__pyr_direct_handle_result(__pyr_frame, result)`: `UseEffectRequest` registers a post-patch effect, `ExternalStoreRef` binds/unwraps a fenced subscription hook and returns `ref.get()`, and `PyrolyzeMountAdvertisementRequest` appends a `_MountAdvertEmit` into the active container’s child list. |
| `for x in keyed(seq, key=fn):` | Lowers to `__pyr_direct_keyed(__pyr_frame, seq, key_fn=fn, loop_site=N)` which pushes `(loop_site, key_val)` onto `__pyr_frame.key_stack`, checks duplicate keys within that loop invocation, and pops on exit. |
| `with mount(*selectors):` & `with app_context_override[KEY](val):` | Lower to `__pyr_direct_mount(__pyr_frame, *selectors)` and `__pyr_direct_override(__pyr_frame, KEY, val)` pushing/popping on `__pyr_frame.mount_stack` / `__pyr_frame.override_stack` in `try/finally`. |

**Explicitly excluded / unchanged:**
- No new `use_external_store` public export is added. Core `pyrolyze.hooks.use_grip(source)` and `grip_pyrolyze.use_grip(grip, ctx=...)` remain distinct existing hooks, both returning `ExternalStoreRef` handled identically by `__pyr_direct_handle_result`.
- Uncompiled `@pyrolyze` functions outside `#@pyrolyze` modules remain rejected (`PyrolyzeNotCompiledError`).

### 3.2 Concrete Author Traces

**Trace A — Published Qt README (`hello_ui.py`: `hello` → `counter_button` → `call_native(UIElement)`):**
1. `mount_root(hello)` creates `frame` and invokes `__pyr_direct_hello(frame)`.
2. `count, set_count = use_state(0)` calls `call_with_optional_runtime_context(use_state, (0,), {}, _DirectSlotContext(frame))` → injects `__pyrolyze_ctx=...`, allocates `_StateHook(0)` at `fiber.hooks[0]`, returns `(0, set_count)`.
3. `with Qt.CQMainWindow(...):` → `with Qt.CQWidget():` → `with Qt.CQVBoxLayout():` push sparse `_NativeEmit` containers onto `frame.emit_stack`.
4. `Qt.CQLabel("Hello from PyRolyze")` appends sparse `_NativeEmit("QLabel", {"text": "Hello from PyRolyze"})`.
5. `counter_button(count, set_count)` executes `__pyr_direct_emit(frame, counter_button, site_id, 0, set_count)`.
6. Reconciler invokes `__pyr_direct_counter_button(child_frame, 0, set_count)`; `call_native(UIElement)(kind=button.kind, props=dict(button.props))` executes `__pyr_direct_call_native`, emitting `_NativeEmit(kind="QPushButton", props=...)`.

**Trace B — Documented custom hook (`docs/user/Hooks_And_State.md`: `use_toggle(False)` with `ctx: SlotRuntimeContext`):**
1. Inside a Direct component, `on, flips, toggle = use_toggle(False)` runs through `call_with_optional_runtime_context`.
2. `runtime_context_param_name(use_toggle)` inspects annotations and finds keyword parameter `"ctx"` (not `"__pyrolyze_ctx"`). Because the caller did not pass `ctx`, Direct Mode passes `ctx=_DirectSlotContext(frame)`.
3. Inside `use_toggle`, `use_state(initial, __pyrolyze_ctx=ctx)` and `use_state(0, __pyrolyze_ctx=ctx)` both receive the explicitly forwarded `ctx` (preserved by `call_with_optional_runtime_context` because `__pyrolyze_ctx` is already supplied!). Each call advances `_DirectSlotContext`’s cursor on the calling fiber, storing `on` at `fiber.hooks[k]` and `flips` at `fiber.hooks[k + 1]`.
4. Likewise, `use_grip_child_context("coins:1")` receives `__pyrolyze_ctx=_DirectSlotContext(frame)` (preserving an explicit `ctx=...` if passed), and `advertise_mount(key="header", target=...)` receives `runtime=_DirectSlotContext(frame)` and emits a `_MountAdvertEmit` via `__pyr_direct_handle_result`.

**Trace C — Nested GRIP helper (`grip_pyrolyze.push_grip_context`):**
1. `push_grip_context("coins:1", coin_panel)` invokes `__pyr_direct_push_grip_context(child_frame, "coins:1", coin_panel)`.
2. `next_ctx = use_grip_child_context("coins:1")` resolves `GRIP_CONTEXT_KEY` (falling back to `GRIP_PYROLYZE_SESSION_KEY.main_presentation_context`) via `_DirectSlotContext` and returns the child `GripContext`.
3. `with app_context_override[GRIP_CONTEXT_KEY](next_ctx):` pushes `(GRIP_CONTEXT_KEY, next_ctx)` onto `child_frame.override_stack`; `coin_panel()` captures that override map on its `_ComponentFiber`.
4. Inside `coin_panel`, `price = use_grip(COIN_PRICE_USD)` returns `ExternalStoreRef(identity=drip, subscribe=..., get=drip.get)`, which `__pyr_direct_handle_result` binds as a fenced `_SubscriptionEntry` at `fiber.hooks[cursor]` and unwraps to `drip.get()`.

---

## 4. Safety, Isolation & Adapter Ownership Contracts

### 4.1 Explicit Frame Passing & Foreign Callback Isolation (`Safety P2-1`)

All active render state lives inside a root-owned `@dataclass(slots=True)` `_DirectExecutionFrame`:
- `runtime: DirectRenderContext`
- `fiber: _ComponentFiber`
- `emit_stack: list[list[_EmitItem]]`
- `key_stack: list[tuple[int, Any]]`
- `mount_stack: list[tuple[SlotSelector, ...]]`
- `override_stack: list[tuple[AppContextKey[Any], Any]]`
- `attempt: _AttemptResourceLog`

**Why foreign callbacks cannot borrow an active render frame:**
- There is **no ambient module/thread-local frame lookup** used by public `@pyrolyze` wrappers or `call_native(...)`.
- Every transformed Direct component body receives `__pyr_frame` strictly as an explicit local parameter (`def __pyr_direct_comp(__pyr_frame, ...)`), and every transformed child/native/hook call inside that body passes `__pyr_frame` explicitly.
- The public module-level symbol `comp(*args, **kwargs)` **always raises `CallFromNonPyrolyzeContext`**.
- **Trace (foreign `QTimer.timeout` callback during Root A’s active render):** Suppose Root A is inside `__pyr_direct_A(frame_a)` with active keyed, mount, and override stacks, and an ordinary Python helper or store getter pumps Qt. An application-owned `QTimer.timeout` callback (connected outside PyRolyze) fires and calls an imported component `other_comp()`. Because `other_comp` is not called through a transformed Direct body carrying `frame_a`, it hits the public wrapper and immediately raises `CallFromNonPyrolyzeContext`—it cannot see or append into `frame_a`. Meanwhile, legitimate transformed calls inside A pass `frame_a` explicitly, and a synchronous nested `mount_root(B)` constructs a brand-new `frame_b` and calls `__pyr_direct_B(frame_b)` independently; even if B raises, `frame_a` is completely untouched.

### 4.2 Adapter-Owned Native Boundary & Child-Only Remount Propagation (`Safety P2-5`, `Consistency P2-6`)

Direct Mode routes **all** native operations through `MountableEngine`’s subclass-hookable methods inside `with engine._operation_scope():`:

1. **`engine.direct_create_node(kind, props, *, slot_id, call_site_id, parent=None, mount_point=None)`**:
   - Resolves `spec`, applies `_with_implicit_parent_constructor_props` when `(parent, mount_point)` are supplied (Tk child parenting), executes inside `_node_scope(slot_id)` (DearPyGui tag scope), constructs the native object, applies props/methods/events through `self._apply_props` / `self._apply_method` / `self._apply_mount_events` (preserving Qt’s `_engine_write` guard), registers `self._event_nodes[id(mountable)] = node`, and returns `MountedMountableNode` (with raw-object fault cleanup specified in §4.7).
2. **`engine.direct_patch_props(node, next_props, *, parent_native=None, sync_parent=None, on_root_replaced=None)`**:
   - Diffs props with `values_changed`, rejects `READONLY`, applies updates through `self._apply_changed_props`, `self._apply_changed_methods`, and `self._apply_mount_events`.
   - If the widget kind changes or a `CREATE_ONLY_REMOUNT` prop changes (e.g., `CQBoxLayout.direction`), delegates to **`direct_remount_node`**.
3. **Child-only remount propagation & deferred disposal (`Safety P2-5`):**
   - Every `_ComponentFiber` and `_NativeFiber` holds a `parent_native: _NativeFiber | None` reference to its nearest enclosing native container (or `None` for the root widget).
   - When an independently dirty descendant triggers `direct_remount_node(node, next_kind, next_props, ...)` under a **clean** parent:
     1. Push a deferred-disposal frame onto `engine._deferred_disposals` (if none is active).
     2. Record `old_mountable = node.mountable`.
     3. Run `on_unmount` on `node`’s old subtree, create the replacement `MountedMountableNode` with `_MountHandlerHold` holding back replacement `on_mount`, swap the replacement into `node` (`_replace_node_mountable`), and place `old_mountable` onto `engine._deferred_disposals[-1]` (NOT disposed yet!).
     4. Because `node.mountable is not old_mountable`:
        - If `parent_native is not None`: immediately invoke `engine.direct_sync_children(parent_native, ...)` which constructs the new `MountState`s containing `node.mountable` and calls `parent_engine._apply_child_mount_states(parent_native.mountable, child_nodes, new_mount_states, old_mount_states)`—where **`old_mount_states` still names `old_mountable` and `new_mount_states` names the replacement**!
        - If `parent_native is None` (top-level root widget remounted): invoke `on_root_replaced(node)` to refresh `host.root_node` (`_sync_widget_node`) and `host.root_widget`, and—if `host._shown` is `True` and `host.root_widget is not None`—call `host.root_widget.show()` and `_show_attached_window_chrome(host.root_widget)` so an already-shown top-level window and its attached chrome remain visible (while an unshown host stays hidden).
     5. Run the held replacement `on_mount`.
     6. Pop and dispose `engine._deferred_disposals[-1]` (`old_mountable` is retired **exactly once**, only after the adapter has detached/replaced it or `on_root_replaced` has presented the replacement!).
   - **Trace (clean `QWidget` parent → independently dirty child updates `CQBoxLayout.direction`):** The child’s fiber reruns without dirtying the parent `QWidget`. `direct_patch_props` sees `direction` is `CREATE_ONLY_REMOUNT` → `direct_remount_node` creates the replacement `QBoxLayout`, holds disposal of the old `QBoxLayout`, and triggers `direct_sync_children` on `parent_native` (`QWidget`). `_PySide6MountableEngine._apply_child_mount_states` receives `old_mount_states` (old `QBoxLayout`) and `new_mount_states` (new `QBoxLayout`), invokes `_release_replaced_widget_layout` to detach/delete the installed layout, calls `QWidget.setLayout(new_layout)`, runs replacement `on_mount`, and then drains deferred disposal.

**Backend admission order:**
- **Initial gate (Qt-first):** `pyrolyze-qt6` (`_PySide6MountableEngine` + `QtRoot` / `mount_root`), verified on layout replacement, child-only `CQBoxLayout` direction remount, `QBoxLayout` reordering, and controlled-widget tests.
- **Later backend slices (Tk & DearPyGui):** Tk admission requires root `master` preparation (`_with_host_master`) plus two-host root/child/explicit-`master`/advert tests; DearPyGui admission requires `_operation_scope`/`_node_scope` host/tag binding tests.

### 4.3 Flush Reentry, Subscription Fencing & Deferred Retirement (`Safety P2-2`)

`DirectRenderContext` enforces both single-active-flush serialization and per-subscription fencing:
- `_active_operation_depth: int` guards mount, flush, native patching, and post-patch effect delivery (one active operation per root); `_rearm_flush: bool` records dirty requests arriving while `_active_operation_depth > 0`.
- **Per-subscription delivery fencing (surviving fiber rebind):**
  - Each bound external-store / GRIP hook stores a unique `@dataclass(slots=True)` `_SubscriptionEntry(identity=ref.identity, unsubscribe=..., active=True)` at `fiber.hooks[idx]`.
  - The listener registered with `ref.subscribe` closes over `(fiber, idx, entry)` and, on both synchronous and posted GUI-thread delivery, checks:
    ```python
    if self._closed or fiber.unmounted or not entry.active:
        return
    if idx >= len(fiber.hooks) or fiber.hooks[idx] is not entry:
        return
    ```
  - When a surviving fiber rebinds hook `idx` from subscription `S1` to `S2` (e.g., `ctx` or `grip` changed), it sets `entry_s1.active = False`, calls `entry_s1.unsubscribe()`, and installs `entry_s2` at `fiber.hooks[idx]`.
  - **Trace (`S1` snapshotted before unsubscribe, replaced by `S2`, then `S1` delivers late):** GRIP `Drip` snapshots `S1`’s listener under lock before `unsubscribe()`. The surviving fiber rebinds to `S2` (`entry_s1.active = False`, `fiber.hooks[idx] = entry_s2`). The queued `S1` callback arrives on the GUI thread, fails `entry_s1.active` and `fiber.hooks[idx] is entry_s1`, and returns without dirtying the fiber (zero redundant rerender and zero spurious `deps=None` effect execution). Subsequent `S2` notifications pass all guards and schedule normally.
- **Reentry & close traces:**
  - `value 1 → nested notification for value 2`: Outer flush (`depth == 1`) patches `value 1`; nested notification marks dirty and sets `_rearm_flush = True` without starting an overlapping flush; on exit to `depth == 0`, one follow-up flush posts and applies `value 2`.
  - `close()` inside nested loop: sets `closed = True`; retirement waits until outermost exit to `depth == 0`, suppresses `_rearm_flush`, runs `_retire()`, and renders any remaining queued callbacks inert.

### 4.4 Nested Keyed Identity & Duplicate Diagnostics (`Safety P2-3`)

- Each `keyed(seq, key=fn)` loop receives a static `loop_site: int` and tracks `seen_keys: set[Any]` per invocation, raising `ValueError(f"duplicate key {key!r} in keyed loop")` before any child patching if duplicated within that loop.
- `frame.key_stack` pushes `(loop_site, key_val)`; each emitted item records `key_path = tuple(frame.key_stack)`, `site_id`, and intra-scope occurrence ordinal, matching children by `(callable_or_kind, site_id, key_path, occurrence)`.
- Two teams sharing member ID `1` flattened into one container receive distinct paths `((1, "A"), (2, 1))` and `((1, "B"), (2, 1))`, preserving state and subscriptions across outer reorders while diagnosing duplicate member ID `1` within one team.

### 4.5 Guarded Author-Value Comparison (`Consistency P2-5`, `Safety P2-4`)

Component memoization and prop/dep comparisons use `pyrolyze.runtime._equality.values_equal` / `values_changed` across both positional `args` and `kwargs`. Same-object reuse takes the identity (`is`) short-circuit without calling `__eq__`; distinct array-like values (`Arr(1)` vs `Arr(2)`) catch ambiguous/raising comparisons, treat them as changed, and re-render cleanly.

### 4.6 Controlled Widgets & Event Ownership (`Safety P2-6`)

`direct_create_node` and `direct_remount_node` maintain `engine._event_nodes[id(mountable)]` and clear it via `_forget_mountable_events` on replacement/disposal:
- **Rejected edit (empty dirty queue):** `after_event_dispatch` schedules `reassert_value_props(mountable)`, finds the live node in `_event_nodes`, and resets the widget inside `_engine_write`.
- **Accepted edit:** Posted flush updates `node.effective_props` before reassertion; Qt skips writing an already-live matching value, preserving cursor/selection.
- **Late signal after replacement:** Old `id(old_mountable)` is absent from `_event_mountables` / `_event_nodes`, making late delivery inert.

### 4.7 Acquisition-Time Resource Ownership & Failure Cleanup (`Safety P2-7`)

Resource cleanup ownership begins **at raw object construction, before any fallible setter or event connector runs**:

1. **Inside `engine.direct_create_node` (local raw-acquisition guard):**
   - Immediately after constructing `mountable = self._instantiate_mountable(spec, init_props)` (before applying props, methods, or event signals), enter a `try / except BaseException:` block that owns `mountable`:
     - Before invoking `_connect_event_signal` for each event, event metadata is registered and tracked; if any prop setter, method call, or event connector raises, the `except` block immediately runs `self._forget_mountable_events(mountable)` (clearing `_event_mountables`, `_event_nodes`, `_event_callbacks`, `_connected_events`) and `self._dispose_mountable(mountable)` **exactly once**, then re-raises.
     - Because `direct_create_node` did not return a node, the outer `_AttemptResourceLog` never receives `mountable` and **cannot double-dispose it**.
   - **Trace (construction succeeds → prop set → 2nd event connector raises):** `mountable` is constructed; prop setter succeeds; 1st event connects; 2nd event connector raises → local `except` removes all event bookkeeping for `id(mountable)` and disposes `mountable` once → exception propagates to outer `_AttemptResourceLog`, which retires only previously completed sibling nodes and subscriptions (each exactly once).
2. **Outer `_AttemptResourceLog` (across siblings in an attempt):**
   - Records every completed `MountedMountableNode` and every subscribed `_SubscriptionEntry` immediately upon acquisition (before parent child-list installation).
   - **Failure during initial mount (e.g., child B fails after child A completed):** `mount` catches the exception, unwinds `_AttemptResourceLog` (disposing child A’s widget, deregistering its events, and setting `active = False` + unsubscribing child A’s subscriptions), closes `AppContextStore`, and re-raises.
   - **Failure mid-attachment or remount (uncertain native state):** Marks `self._retired_on_fault = True`, drains idempotent teardown of all installed fibers and remaining `_AttemptResourceLog` entries (collecting teardown errors into an `ExceptionGroup` per `MountableEngine` rules), closes the host, and re-raises so the caller knows a fresh root is required.
   - **Post-patch lifecycle or `use_effect` failure:** All remaining effects/cleanups drain; errors are collected and raised after the pass completes. The root stays usable unless `close()` was invoked.

---

## 5. Semantic Comparison Matrix

| Semantic Rule | Transactional Mode (`RenderContext` + YIDL) | Direct Mode (`DirectRenderContext`) |
|---|---|---|
| Process selection | Default (`TransactionalRuntimeMode`) | Opt-in at startup (`DirectRuntimeMode`); single mode per process |
| `#@pyrolyze` compilation & AST validation | Required (`PyrolyzeNotCompiledError` if missing) | Required (`PyrolyzeNotCompiledError` if missing); rejects unkeyed loops & bad hooks |
| Supported author forms | Full PyRolyze surface | Full Qt-first surface (`@pyrolyze`, `call_native`, generated `Qt.CQ*`, built-in & custom `SlotRuntimeContext`-annotated hooks, `@pyrolyze_slotted`, `keyed`, `mount`, `advertise_mount`, `app_context_override`, core & GRIP `use_grip`) |
| Statement-level dirt skipping (`DM`) | Yes | No (component-boundary memoization via `values_equal`) |
| Mid-render failure recovery | Candidate graph rollback prior to native reconcile; sibling isolation in posted drain | **No rollback:** initial mount cleans all acquired resources from construction onward; mid-mutation fault retires root cleanly |
| `use_effect` timing | Runs during `flush()` **before** `QtRoot.reconcile()` (reads prior native widget state on update) | Runs **after** native patching within flush (reads **updated** native widget state on update; intentional difference, tested explicitly) |
| Controlled widgets & live value-prop reassertion | Supported (`_event_nodes` + `after_event_dispatch`) | Supported via same `MountableEngine._event_nodes` + `after_event_dispatch` |
| Initial backend scope | Qt, Tk, DearPyGui | Qt-first (`pyrolyze-qt6`); Tk and DearPyGui admitted in separate backend slices |

---

## 6. Phased Implementation & Verification Plan

Verification distinguishes **shared author-facing behavioral fixtures** (executed in separate Transactional and Direct subprocesses so single-mode-per-process is respected) from **mode-specific tests** (compiler AST goldens and YIDL rollback tests stay Transactional-only; Direct effect timing, fault-retirement, and startup mode-lock tests are Direct-specific):

1. **Slice 0 — Process mode configuration, thin Direct AST transform & core fiber runtime (Hydo generic backend)**
   - Implement `TransactionalRuntimeMode` / `DirectRuntimeMode`, `configure_runtime`, mode-keyed bytecode caching, and the thin Direct transform (explicit `__pyr_frame` parameter, `call_with_optional_runtime_context` annotation-based injection, `__pyr_direct_handle_result`).
   - Implement `_DirectExecutionFrame`, `DirectRenderContext`, `_DirectSlotContext`, fenced `_SubscriptionEntry` delivery, nested `key_path` + duplicate-key diagnostics, `values_equal` memoization, raw-acquisition + `_AttemptResourceLog` cleanup, and `MountableEngine` direct adapter methods (`direct_create_node`, `direct_patch_props`, `direct_sync_children`, `direct_remount_node` with parent resync + deferred disposal).
   - Gate: Hydo fixtures for hooks, unchanged `use_toggle(False)` custom hook, `call_native`, nested keyed loops, duplicate keys, array-like props (`test_rr_l03_equality.py` fixture), `advertise_mount`, nested Direct roots (`Direct A → Direct B`), foreign callback rejection during active render, replaced-subscription stale delivery (`S1` after `S2`), and fault-injected creation (event-connector failure) / partial mount / remount retirement.
2. **Slice 1 — Scoped contexts, GRIP integration & `QtRoot` admission**
   - Support `app_context_override`, `use_app_context`, core `use_grip`, and `grip_pyrolyze` (`use_grip`, `push_grip_context`, `use_grip_child_context`).
   - Update `pyrolyze_qt6.native_host.mount_root` (`configure_store`) and `QtRoot` (Direct flush skipping `reconcile_window_content`, `MountedWidgetNode` wrapping, `on_root_replaced` preserving `host._shown` + attached window chrome, single-owner Direct native teardown), and wire sparse direct dispatch on `PySide6UiLibrary`.
   - Gate: Unchanged `pyrolyze-qt6/README.md` `hello_ui.py` fixture, button click + idle/repeated close, shown top-level root remount (e.g. `CQMainWindow.flags` or `QWidget → QMainWindow` staying visible with attached chrome and retiring the old widget once), unshown top-level root remount staying hidden, closing the remounted root while a peer Qt root continues receiving updates, ambient GRIP app setup/close, `QtRoot` reentry/nested-close, parent & child-only `CQBoxLayout` direction remount, `QBoxLayout` reconciliation, controlled widgets (rejected edit / accepted edit / late callback), effect-timing test observing updated widget state, and real-app demos (`grip-py-demo`, File Compare, Financial Charts).
3. **Slice 2 — Paired performance verification**
   - Benchmark Transactional vs Direct vs Edifice on both offscreen 1,000-row fixtures (recording exact Git SHAs, clean/dirty status, and package versions in JSON output) and real-window repaint workloads from `dev-docs/QtUpdateLatency.md`.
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
