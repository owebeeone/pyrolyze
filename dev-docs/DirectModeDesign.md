# Direct Mode Design Proposal

**Status:** Design proposal (not yet implemented in production; empirically validated via a local `scratch/` prototype probe).  
**Scope:** Adds an opt-in, per-root **Direct Mode** runtime (`DirectRenderRuntime`) alongside the existing YIDL-backed Transactional Mode (`RenderContext`), reusing the same `@pyrolyze` authoring syntax, `UiWidgetSpec` catalogs, and native backend adapters (`pyrolyze-qt6`, `pyrolyze-tk`, `pyrolyze-dearpygui`).  
**Non-goals:** Does not replace or destabilize Transactional Mode, does not introduce a second PyRolyze compiler or author syntax, and does not introduce unapproved `Enum`s or magic-string mode flags.

---

## 1. Motivation & Empirical Evidence

Profiling representative applications (`grip-py-demo`, File Compare, Financial Charts) and paired 1,000-row Qt benchmarks (CPython 3.12.12, PySide6 6.12.0, Edifice 5.0.1, offscreen Qt) established why Transactional Mode stays 10×–50× slower than Edifice on bulk mounts and updates even after incremental container patching:

1. **Per-row Python call count scales directly with latency.** On the 1,000-row plain-list `update_all` benchmark, Edifice executes ~213 Python function calls/row (`14.7 ms`), whereas Transactional PyRolyze executes ~5,529 calls/row (`484–503 ms`).
2. **Four compounding structural multipliers** create that call count in Transactional Mode:
   - **AST statement lowering**: Every hook and expression lowers into `pass_scope()`, `dm_from_dirty_state()`, `SlotExpr` + 4 lambdas + `LiteralFunctionProvider` + `SlotCallSlotContext`.
   - **Nested `@pyrolyze` wrappers for native widgets**: Every `Qt.CQLabel(...)` call spawns a child `ComponentCallSlotContext` + `RenderContext` and freezes ~60 `MISSING`-default kwargs (`_freeze_call_value` × ~196k per 1,000 rows).
   - **Fine-grained YIDL per-field interception**: Internal runtime contexts route hundreds of attribute reads/writes per row through `_get_group_manager`, `_require_known_group`, `_check_ownership`, and `active_transaction_for`.
   - **Root-down `UIElement` spine & per-boundary completions**: Shared-GRIP updates across 1,000 independent rows run 1,000 separate YIDL transactions and completions.

### Empirical Probe Results (1,000 Rows, Offscreen Qt, Paired Fresh Processes)

A minimal general prototype (~360 lines of pure Python in local `scratch/direct-mode-probe/`) executed the identical 1,000-row plain list and 4-pane 1,000-row live-GRIP dashboard using real `PySide6UiLibrary.WIDGET_SPECS`, real `grip_core` drips/subscriptions, unchanged widget & listener identity checks, and full unmount listener release:

| Workload (1,000 rows, offscreen Qt) | Edifice 5.0.1 | PyRolyze Transactional (`5b8ab4a`) | Direct Mode Probe | Direct vs Edifice |
|---|---:|---:|---:|---:|
| Plain list: mount 1,000 | 47.90 ms | 614.32 ms | **32.66 ms** | **1.47× faster** |
| Plain list: update 1 row | 0.179 ms | 1.04 ms | **0.021 ms** | **8.5× faster** |
| Plain list: update all 1,000 | 14.66 ms | 503.25 ms | **5.00 ms** | **2.9× faster** |
| Live GRIP (4×250): mount 1,000 | 92.20 ms | 1,177.15 ms | **63.96 ms** | **1.44× faster** |
| Live GRIP: update 1 row (GRIP) | 0.183 ms | 1.43 ms | **0.034 ms** | **5.4× faster** |
| Live GRIP: update 1 row (state) | 0.093 ms | 0.99 ms | **0.017 ms** | **5.5× faster** |
| Live GRIP: update all 1,000 (shared) | 19.22 ms | 965.20 ms | **5.66 ms** | **3.4× faster** |

**Why Direct Mode beats Edifice:**
- **No per-component `Container` + `CommandType` allocation**: Edifice wraps every `@component` render in a temporary `Container`, diffs all ~20 base `QtWidgetElement` prop keys, allocates `CommandType` command lists, and runs them in a second pass. Direct Mode diffs only caller-supplied sparse props against retained `_NativeFiber.props` and invokes the spec's compiled setter directly.
- **Direct GRIP subscription hooks**: Edifice bridges GRIP through `use_memo` + `use_state` + `use_effect` + `qasync` dispatch. Direct Mode’s `use_grip` caches `(ctx, grip, drip, unsubscribe)` directly on the fiber hook slot and marks the owning fiber dirty in one call.
- **Expected production headroom**: Adding full event dispatch, value-prop reassertion, `use_effect`, `advertise_mount`, and `app_context_override` adds modest constant overhead while leaving production Direct Mode at or ahead of Edifice parity across all seven workloads.

---

## 2. Architecture Overview

Direct Mode swaps **only** the component execution, hook storage, and dirty-scheduling layer while sharing **100% of**:
- Author-facing syntax (`@pyrolyze`, `use_state`, `use_memo`, `use_effect`, `use_grip`, `keyed`, `with mount(...)`, `advertise_mount`, `app_context_override`)
- `UiWidgetSpec` catalogs and toolkit adapters (`pyrolyze-qt6`, `pyrolyze-tk`, `pyrolyze-dearpygui`)
- `AppContextStore`, `install_grip_session`, `QtUiPoster`, and `MountableEngine`’s prop/method/event/mount-state primitives

```mermaid
flowchart LR
    Src["Authored @pyrolyze Component Source"] --> Meta["ComponentMetadata (_func + _direct_func)"]
    Meta --> TR["Transactional Mode: RenderContext (YIDL STM + SlotExpr)"]
    Meta --> DR["Direct Mode: DirectRenderRuntime (__slots__ Fiber Tree)"]
    TR --> ME["Shared UiWidgetSpec + MountableEngine Helpers"]
    DR --> ME
    ME --> Backends["PySide6 / Tk / DearPyGui Native Widgets"]
```

### API Surface Separation

Following repository design rules (`AGENTS.md` § PyRolyze Source Rules), the three surfaces remain strictly separated:

1. **Author-facing callable surface (unchanged)**:
   - `@pyrolyze`, `use_state`, `use_memo`, `use_effect`, `use_external_store`, `use_grip`, `keyed`, `mount`, `advertise_mount`, `app_context_override`, and `Qt.CQ*` / `Tk.C*` / `Dpg.C*`.
2. **Registration / manifest surface**:
   - `ComponentMetadata` gains an optional `direct_func: Callable[..., Any] | None = None` alongside the existing compiled `_func`.
   - Generated UI library classes expose their existing `WIDGET_SPECS` mapping plus a thin sparse-prop direct emitter descriptor per widget kind.
3. **Runtime-only helper / host selection surface**:
   - Mode is selected **per mounted root** via an explicit runtime strategy object or dedicated constructor (no magic strings or enums):
     - Default (existing): `mount_root(MyApp, *args)` → `RenderContext` (Transactional Mode).
     - Direct: `mount_root(MyApp, *args, runtime=DirectRuntime())` or `mount_direct_root(MyApp, *args)` → `DirectRenderRuntime`.
   - A Transactional root and a Direct root may coexist in the same process (for A/B testing, paired benchmarks, or pairing a high-frequency dashboard window with a transactionally isolated form).
   - **Tree-homogeneity invariant**: Within a single mounted root tree, all descendant components execute in that root's selected mode for the root's lifetime. Mixing transactional and direct fibers inside one mounted tree is rejected.

---

## 3. Subsystem Design

### 3.1 Compiler & `@pyrolyze` Integration (No New Compiler)

- **Dual-mode `#@pyrolyze` modules**: The existing `v3_14` AST compiler requires only a small addition (~10–15 lines) to emit the original un-lowered function body alongside the compiled `__pyr_<name>` function and pass `direct_func=__pyr_direct_<name>` into `ComponentMetadata`.
- **Zero-compiler Direct-only modules**: When a module omits `#@pyrolyze` and uses `@pyrolyze` as a plain Python decorator, `@pyrolyze` records `direct_func=fn` with `_func=None`. Attempting to mount it in Transactional Mode raises `PyrolyzeNotCompiledError` as today; mounting it in Direct Mode executes `fn` directly with zero import-hook overhead.
- **No compiler-internal names in user code**: `_direct_func` is purely an internal field on `ComponentMetadata`.

### 3.2 Fiber Tree & Batched Depth-Ordered Flush (`pyrolyze.runtime.direct`)

Two small `@dataclass(slots=True)` node types form the persistent runtime tree:

- **`_ComponentFiber`**:
  - `fn`, `args`, `kwargs`, `key`, `depth`, `mount_selectors`
  - `hooks: list[Any]` and `hook_cursor: int`
  - `child_fibers: list[_ComponentFiber | _NativeFiber]`
  - `app_context_overrides: dict[AppContextKey, Any] | None` (lexical snapshot inherited by descendants)
  - `dirty: bool`, `unmounted: bool`
- **`_NativeFiber`**:
  - `kind`, `spec: UiWidgetSpec`, `mountable: object`
  - `effective_props: dict[str, Any]` (sparse — only non-`MISSING` props)
  - `value_prop_names: tuple[str, ...]`, `subtree_has_value_props: bool`
  - `key`, `mount_selectors`, `mount_states: dict[tuple[object, ...], MountState]`
  - `child_fibers: list[_ComponentFiber | _NativeFiber]`
  - `child_attachments` / `has_mount_advertisements: bool`

**Dirty scheduling and flush:**
1. State setters (`use_state`) and external-store listeners (`use_grip`, `use_external_store`) call `runtime.mark_dirty(fiber)`.
2. Off-GUI-thread notifications marshal onto the UI thread through `poster.post(...)` (`QtUiPoster` on Qt), matching `RenderContext.post_if_off_render_thread`.
3. `mark_dirty` adds `fiber` to `runtime._dirty_fibers` and posts at most **one** flush callback.
4. On flush:
   - Single-fiber fast path: re-renders the one dirty fiber directly without sorting.
   - Multi-fiber batch path: sorts pending fibers by `fiber.depth` ascending (top-down) so if an ancestor re-renders and already updates a dirty descendant with fresh props, the descendant renders **once**, not twice.
5. **Component memoization**: During parent reconciliation, a matched child `_ComponentFiber` is skipped in `O(1)` when `not child.dirty and child.args == next_args and child.kwargs == next_kwargs` (reasserting live value props only if `child` contains any).
6. **Unmount ordering**: When a fiber is removed or the root closes, unmount runs parent-first `on_unmount` handlers, runs `use_effect` cleanups, unsubscribes all external-store/GRIP listeners, unregisters event callbacks, and disposes native mountables—preserving the exact lifecycle contract of `MountableEngine.unmount`.

### 3.3 Hooks & GRIP Integration

When a component runs in Direct Mode, a module-level active-fiber pointer (`_active_runtime`, `_active_fiber`) is bound for the synchronous body execution:

- **`use_state(initial)`**: Indexes `fiber.hooks[cursor]`. First render initializes `_StateHook(value, setter)`; subsequent renders return `(hook.value, hook.setter)` directly with zero dict lookups or string-key formatting.
- **`use_memo(factory, deps=...)`**: Stores `(prev_deps, value)` in `fiber.hooks[cursor]`; recomputes only when `deps` change (`values_changed`).
- **`use_effect(setup, deps=...)`**: Records pending `(setup, cleanup, prev_deps)` in `fiber.hooks[cursor]` and executes cleanups/setups in post-commit order after the flush finishes patching native widgets (matching React, Edifice, and Transactional PyRolyze).
- **`use_external_store(ref)` and `use_grip(grip, ctx=None)`**:
  - In Transactional Mode, `use_grip` returns `ExternalStoreRef` and the compiled `SlotExpr` unwraps it automatically.
  - In Direct Mode (no AST rewriting), `use_grip` detects the active direct fiber, resolves `ctx` from lexical `app_context_overrides` or `GRIP_PYROLYZE_SESSION_KEY`, caches `(resolved_ctx, grip, drip, unsubscribe)` in `fiber.hooks[cursor]` (re-subscribing only if `(resolved_ctx, grip)` changes), and returns **`drip.get()` directly**.
  - Custom author hooks built on `ExternalStoreRef` call `use_external_store(ref)`, which unwraps identically in both modes.

### 3.4 Sparse Direct Native Widget Emission & Shared Backend Reuse

Today, generated `Qt.CQLabel(...)` methods are `@pyrolyze` classmethods with ~60 `MISSING` defaults. In Direct Mode:

- Generated UI library callables detect an active Direct Mode fiber (or bind through a lightweight `DirectWidgetDescriptor` generated from `UiWidgetSpec`) and capture **only caller-supplied positional and keyword arguments**—zero `MISSING` packing, zero nested component fiber, zero `_freeze_call_value`.
- `_NativeFiber` reuses `MountableEngine`’s existing spec machinery:
  - `_create_mountable(spec, effective_props)` for initial creation (including constructor-equivalent methods like `setContentsMargins` and Tk implicit `master`).
  - `_apply_changed_props`, `_apply_changed_methods`, `_apply_mount_events`, and `_value_prop_names_for` for updates.
  - Kind changes or `CREATE_ONLY_REMOUNT` prop changes trigger in-place remount (`on_unmount` → create replacement → swap in parent mount state → `on_mount` → dispose old).
- **Direct container attachment**:
  - When a container has no `PyrolyzeMountAdvertisement` children and its native child sequence + mount selectors did not change, **zero mount-state recomputation runs**.
  - When a container *does* contain `PyrolyzeMountAdvertisement` nodes or structural/mount-arg changes, Direct Mode delegates attachment routing to `MountableEngine`’s existing `_build_mount_advert_dag` + `apply_mount_states` helpers so mount semantics stay 100% identical across both modes.

### 3.5 Control Flow, `mount(...)`, `advertise_mount(...)`, and `app_context_override`

- **`keyed(iterable, key=...)`**: Pushes/pops the key on `_active_key_stack` per iteration so emitted `_ComponentEmit` / `_NativeEmit` items carry explicit keys for keyed reconciliation.
- **`with mount(*selectors):`**: Pushes/pops `selectors` on `_active_mount_stack`.
- **`advertise_mount(...)`**: Appends a `PyrolyzeMountAdvertisement` onto the active container’s child list, automatically triggering the shared mount-advertisement DAG router on that container.
- **`with app_context_override[KEY](value):`**: Pushes/pops `(KEY, value)` on the active fiber’s lexical override stack so descendant `use_grip` / `use_app_context` reads see the overridden value; if an override value changes, affected descendants re-render.

---

## 4. Evaluating Transactional Direct Mode (Buffered Commit vs YIDL-in-Backends)

During architectural review, a key question was raised: *Can we get near-Direct-Mode performance **and** keep transactional rollback by placing transactional state directly inside the direct/backend interface classes instead of separate `RenderContext` / `UIElement` layers?*

There are **two distinct ways** to interpret this idea, with very different performance profiles:

### Option A — Embedding existing YIDL `StateMgr` descriptors on backend widget wrappers (Not Recommended)
- **Performance**: Eliminates `UIElement` allocation (~1–11 ms on 1,000 rows), **but keeps 95%+ of the overhead** (`_get_group_manager`, `_check_ownership`, `active_transaction_for`, `*StateMgr.__setattr__`) and spreads it across every widget prop. Bulk 1,000-row updates remain in the hundreds of milliseconds.
- **Coupling**: Hard-wires `yidl-lifecycle` into `pyrolyze-qt6`, `pyrolyze-tk`, and `pyrolyze-dearpygui`, breaking their current YIDL-agnostic `UiWidgetSpec` boundary.
- **Native impedance**: C++ `QWidget` / Tk widgets cannot roll back constructors or mutations natively, so shadow staging dicts are still required.

### Option B — Buffered-Commit / Undo-Log Direct Mode ("Transactional Direct") (Promising Future Follow-On!)
Instead of using YIDL’s per-attribute descriptors or immutable `UIElement` trees, transactional staging lives **directly inside `DirectRenderRuntime`'s lightweight `__slots__` fibers and a flat commit buffer**:

1. **During a dirty flush (staging phase — zero Qt/Tk mutations yet)**:
   - Hook updates (`use_state`, `use_grip` rebindings) record `(hook, old_value)` or `(hook, old_sub, new_sub)` in a tiny per-flush undo log (or per-fiber savepoint slice for sibling failure isolation).
   - `_NativeFiber` diffs new props against `effective_props` and appends `(mountable, prop_spec, new_value)` / `(parent_nf, new_mount_states)` into a flat `pending_native_ops` list instead of mutating Qt immediately.
   - New widgets for newly mounted branches are either deferred until commit or disposed on rollback without ever attaching to a live parent layout.
2. **On commit**:
   - Iterate `pending_native_ops` in one tight loop, update `effective_props`, apply native prop/mount writes to Qt, unsubscribe replaced GRIP hooks, and run `use_effect` callbacks.
3. **On exception (rollback / per-fiber savepoint)**:
   - **Discard** `pending_native_ops` for the failed fiber/flush (zero Qt widgets mutated!), restore touched hook slots from the undo log, unsubscribe any newly created tentative GRIP hooks, and keep previously committed subscriptions and widgets untouched!

### Three-Way Architecture Comparison

| Capability | Existing Transactional Mode (`RenderContext` + YIDL) | Pure Direct Mode (`DirectRenderRuntime`) | Buffered-Commit Direct Mode (Optional Slice 4) |
|---|---:|---:|---:|
| **1,000-row plain `update_all`** | ~480–503 ms | **~5–9 ms** *(measured 5.0 ms in probe)* | **~8–14 ms** *(projected)* |
| **1,000-row live-GRIP `update_all`** | ~965–1,022 ms | **~6–10 ms** *(measured 5.7 ms in probe)* | **~9–16 ms** *(projected)* |
| **Single-row update** | ~1.0 ms (`5b8ab4a`) | **~0.02–0.08 ms** | **~0.04–0.12 ms** |
| **Atomic rollback on render failure** | Full STM (YIDL) | None (fail-fast / error boundary) | **Full commit/rollback + per-fiber savepoints** |
| **Statement-level dirt skipping (`DM`)** | Yes (compiler AST) | No (component memoization) | No (component memoization) |
| **Backend coupling to YIDL** | None | None | None |
| **Implementation complexity** | High (existing) | Low (~600–800 lines) | Medium (+~200–300 lines over Pure Direct) |

**Key takeaway:** Pure Direct Mode should be built first as the clean, minimal foundation. Because all native writes already flow through `_update_native_fiber` / `_sync_native_attachments`, adding an optional **Buffered-Commit / Savepoint layer** directly on top of Direct Mode (Slice 4) can later be benchmarked empirically to validate the conjecture that PyRolyze can deliver **both Edifice-beating speed (~10–15 ms) and transactional failure isolation**.

---

## 5. Semantic Differences & Tradeoffs Matrix

| Semantic Rule | Transactional Mode | Direct Mode |
|---|---|---|
| Author syntax (`@pyrolyze`, hooks, `with Qt.CQ*`, `keyed`, `mount`, `advertise_mount`, `app_context_override`) | Supported | Supported |
| Hooks call order | Fixed order per component (`_hook_local_key`) | Fixed order per component (Rules of Hooks) |
| Unkeyed dynamic list reordering | Keyed loops recommended; AST slot fallback | Positional `(callable, key)` matching; `keyed(...)` required for stable identity across reorders |
| Conditional branch identity (`if c: A() else: B()`) | Distinct AST `SlotId` per branch | Distinct by `(fn, key)` (if same component appears in both branches and must reset, attach distinct `key`) |
| Intra-component statement skipping | AST `DM` skips unchanged statements | Re-runs component function body; skips unchanged child components via `(args, kwargs)` memoization |
| Live value-prop reassertion (reversing rejected user edits in `QLineEdit`, etc.) | Supported (`_reassert_unchanged_subtree`) | Supported via `_NativeFiber.subtree_has_value_props` |
| Mid-render exception rollback | Full YIDL rollback | Pure Direct: none (Buffered-Commit Slice 4: full rollback + sibling savepoints) |

---

## 6. Phased Implementation & Verification Plan

Each slice follows strict TDD (`red → green → refactor`) and keeps Transactional Mode 100% intact:

1. **Slice 0 — Dual-callable metadata & core `DirectRenderRuntime` (Hydo generic backend)**
   - Add optional `direct_func` to `ComponentMetadata` and emit it in `v3_14` kernel.
   - Implement `DirectRenderRuntime`, `_ComponentFiber`, `_NativeFiber`, `use_state`, `use_memo`, `use_effect`, `keyed`, `mount`, and `advertise_mount` routing against `HYDO_MOUNTABLE_SPECS`.
   - Verify mount, prop updates, keyed reordering, kind remounts, `on_mount`/`on_unmount`, and error handling.
2. **Slice 1 — Scoped contexts, `use_external_store`, & `grip-pyrolyze` Direct Mode**
   - Support `app_context_override` lexical propagation and `use_external_store` / `use_grip` direct hook caching + thread-safe off-GUI-thread marshaling + unmount subscription release.
   - Verify 100% GRIP listener stability and release on close.
3. **Slice 2 — Sparse direct widget emission & native events / value-prop reassertion**
   - Add sparse direct emitter descriptors to `pyrolyze-qt6` (then `pyrolyze-tk`, `pyrolyze-dearpygui`), reusing `UiWidgetSpec` events, `after_event_dispatch`, and live value-prop reassertion.
   - Add per-root selection on `pyrolyze_qt6.native_host.mount_root`.
4. **Slice 3 — Parameterized Dual-Mode Test Matrix & Real-App Validation**
   - Parameterize existing non-rollback integration tests over `[transactional, direct]` so behavior never drifts.
   - Run real-app demos (`grip-py-demo`, File Compare, Financial Charts) and paired 1,000-row benchmarks in Direct Mode and record measured latency gains before considering any default change.
5. **Slice 4 (Research / Optional) — Buffered-Commit & Per-Fiber Savepoints on Direct Mode**
   - Prototype buffered native writes + hook/subscription undo logs directly inside `DirectRenderRuntime`.
   - Benchmark against Pure Direct Mode and Edifice on the 1,000-row fixtures and verify the three-sibling failure-isolation probe (`middle` fails, healthy siblings publish, failed row recovers).
