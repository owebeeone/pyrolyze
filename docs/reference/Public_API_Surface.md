# Public API Surface

The `__all__` of each module below is the authoritative list. Names that are
not listed are internal, even when they can be imported.

## Package root (`pyrolyze`)

`import pyrolyze` installs the import hook (see
[../design/Loader_And_Import_Hook.md](../design/Loader_And_Import_Hook.md)) and
re-exports:

- `pyrolyze` (the component decorator, same object as `pyrolyze.api.pyrolyze`)
- `compile_source`, `compile_source_with_env`
- `CompileArtifact`, `CompileMetadata`, `CompileWarning`, `HookRecord`,
  `TransformFlags`
- `PyRolyzeCompileError`
- Runtime mode selection: `configure_runtime`, `active_runtime_mode`,
  `DirectRuntimeMode`, `TransactionalRuntimeMode`,
  `PYROLYZE_RUNTIME_MODE_ENV` (see
  [../user/Runtime_Modes.md](../user/Runtime_Modes.md))

## Source-facing API (`pyrolyze.api`)

Defined in `src/pyrolyze/api.py`.

Decorators and intrinsics:

- `pyrolyze` (component decorator; raises `PyrolyzeNotCompiledError` if the
  module was not transformed)
- `pyrolyze_slotted` (slotted value helper)
- `pyrolyze_component_ref`
- `component(...)`, `slotted(...)` (call-site casts used inside `@pyrolyze`
  bodies)
- `call_native`
- `keyed`, `KeyedIterable`
- `mount`, `mount_key`, `default`, `no_emit`
- [`advertise_mount(key, *selectors, target=None, default=False, expose=False)`](../user/Mount_And_Mount_Points.md#advertising-mount-points-advertise_mount)
  names a destination on the current native container. Use positional
  selectors or `target=`. Set `expose=True` to publish the key to callers
  and add `default=True` to receive their ordinary children. See the
  [Qt and Tk examples](../guide/composite-panels.md).
- `app_context_override` (`with app_context_override[KEY](value):`)
- `ui_interface` (binds a `UiInterface` onto a library class)
- `validate_mount_selectors`

Hooks (defined in `src/pyrolyze/hooks.py`, also importable from
`pyrolyze.hooks`):

- `use_state`
- `use_memo`
- `use_effect`
- `use_mount`
- `use_unmount`
- `use_grip`
- `use_app_context`

Types and values:

- `UIElement`
- `ComponentMetadata`, `ComponentRef[...]`
- `SlotCallable[...]`
- `PyrolyzeHandler[...]` (event-boundary callable annotation)
- `MountDirective`, `MountSelector`, `MountKeySelector`, `SlotSelector`
- `PyrolyzeMountAdvertisement` (resolved advert attached in the emitted tree)
- `PyrolyzeMountAdvertisementRequest` (author-time request returned by the
  stub; lowered when compiling `@pyrolyze` code)
- `MISSING`, `MissingType` (sentinel for generated UI libraries)

Errors:

- `PyrolyzeNotCompiledError` — an `@pyrolyze` function ran without being
  compiled. The message names the cause: the module lacks the `#@pyrolyze`
  marker, the component is defined in the `__main__` script (never
  transformed), or the module was imported without the import hook.
- `CallFromNonPyrolyzeContext` — an intrinsic (`mount`, `component`,
  `slotted`, `app_context_override`, a component ref) was called outside a
  transformed `@pyrolyze` body.

## Portable native surface (`pyrolyze.unified`)

**Default path** for backend-agnostic control widgets: import
`get_unified_native_library` (and optionally `mount_keys`, `context_keys`) from
`pyrolyze.unified`. Method names and shared parameters are documented in
[`Unified_Native_Methods.md`](Unified_Native_Methods.md). API version:
`UNIFIED_NATIVE_API_VERSION`.

- **`get_unified_native_library(backend=...)`** — returns a
  `UnifiedNativeLibrary` for `qt` / `tk` / `dpg`. Backends are discovered
  through the `pyrolyze.backends` entry point group, so the matching package
  (`pyrolyze-qt6`, `pyrolyze-tk` or `pyrolyze-dearpygui`) must be installed;
  the other backends are not imported. Without `backend=`, the
  `PYROLYZE_UNIFIED_BACKEND` environment variable selects one (default
  `DEFAULT_UNIFIED_BACKEND`).
- **`pyrolyze.unified.context_keys`** — `UNIFIED_THEME`, `UNIFIED_DENSITY`,
  `UNIFIED_TYPOGRAPHY` (`AppContextKey`) for subtree overrides; authors read
  values and pass them into emitters or element props (mount code does not read
  app context).

**PySide6 structural chrome:** `pyrolyze_qt6.unified.QtUx` (alias of
`QtUnifiedNativeLibrary`, in the `pyrolyze-qt6` package) re-exports the same
generated `CQ*` component refs and `mounts` as `PySide6UiLibrary`, so
`with QtUx.CQMainWindow():` compiles without importing the generated library
by name; use a `QtUnifiedNativeLibrary()` instance for `push_button` /
`text_field` / … plus `call_native(UIElement)`.

**Other backends:** the generated `TkinterUiLibrary`
(`pyrolyze_tk.generated_library`) and `DearPyGuiUiLibrary`
(`pyrolyze_dearpygui.generated_library`) remain the structural entry points.

**Examples** (in the `pyrolyze-qt6` repository): `examples/unified_hello_pyside6.py`
(run via `examples/run_unified_hello_pyside6.py`); larger demo with unified
buttons and fields: `examples/grid_app_unified.py` (run via
`examples/run_grid_app_unified.py`).

## Compiler-facing public API (`pyrolyze.compiler`)

Defined in `src/pyrolyze/compiler/__init__.py`:

- `analyze_source`
- `lower_plan_to_ast`
- `emit_transformed_source`
- `build_debug_artifacts_for_source`
- `load_transformed_namespace`
- `compile_source`
- `compile_source_with_env` (the import hook's entry point; the same as
  `compile_source`, with no behaviour switches of its own)
- `write_debug_artifacts`
- `kernel_loader`
- artifact and plan types: `CompileArtifact`, `CompileMetadata`, `CompileWarning`,
  `ComponentTransformPlan`, `DebugArtifacts`, `HookRecord`,
  `ModuleTransformPlan`, `TransformFlags`
- `PyRolyzeCompileError` — raised for compile errors; each diagnostic reads
  `path:line: CODE: message`

## Runtime-facing public API (`pyrolyze.runtime`)

Defined in `src/pyrolyze/runtime/__init__.py`. Everything not listed here lives
in `pyrolyze.runtime.*` submodules and is internal.

- Render root: `RenderContext` — `mount(callback)`, `run_pending_invalidations()`,
  `set_flush_poster(post)`, `committed_ui()`, `unmount()` (retire the whole
  tree now), `close_app_contexts()`
- Direct Mode render root: `DirectRenderContext(engine=..., app_context_store=...,
  on_root_replaced=...)` — `mount(component, *args, **kwargs)` (returns the
  mounted root node), `root_mounted`, `run_pending_invalidations()`,
  `set_flush_poster(post)`, `unmount()`, `close_app_contexts()`. It has no
  `committed_ui()`.
- Runtime mode: `configure_runtime`, `active_runtime_mode`, `is_direct_mode`,
  `DirectRuntimeMode`, `TransactionalRuntimeMode`, `PYROLYZE_RUNTIME_MODE_ENV`.
  `pyrolyze.api` and the `pyrolyze` package also re-export the mode names. The
  `PYROLYZE_RUNTIME_MODE` environment variable selects the mode; see
  [../user/Runtime_Modes.md](../user/Runtime_Modes.md).
- Direct Mode (`DirectRenderContext`, `DirectRuntimeMode`, `is_direct_mode`)
  is provisional in 0.1.x: it may change in a later 0.1 release. The
  `MountableEngine` methods backends implement for it (`direct_*`,
  `_operation_scope`, `_node_scope`) are internal to the backend packages and
  are not public API.
- Names lowered modules import: `LiteralFunctionProvider`, `SlotId`,
  `SlotIdPath`, `ModuleId`, `ModuleRegistry`, `module_registry`, `dirtyof`,
  `dm_from_dirty_state`, `slot_params`, `slot_params_dirt`
- Hook runtime contexts and carriers: `SlotRuntimeContext`,
  `PlainCallRuntimeContext`, `ContainerCallRuntimeContext`, `ExternalStoreRef`,
  `UseEffectRequest`
- App context: `AppContextKey`, `AppContextStore` (`get`, `has`,
  `provide(key, value)`, `close_all()`)
- Errors raised to authors: `AppContextOverrideStructureError`,
  `DuplicateKeyError`, `DuplicateMountAdvertisementError`,
  `MountAdvertisementContextError`, `SlotOwnershipError`
- Call wrapping: `PyrolyzeWrap`, `PyrolyzeComponentWrap`, `PyrolyzeSlottedWrap`,
  `ResolvedPyrolyzeCall`, `RuntimeSiteMetadata`
- Trace: `TraceChannel`, `TraceRecord`, `TraceSink`, `configure_trace`,
  `configure_trace_from_env`, `disable_trace`, `enable_trace`, `emit_trace`,
  `reset_trace`, `trace_enabled`

The effect-failure policy and threading contract for `RenderContext` are in
[../user/Hooks_And_State.md](../user/Hooks_And_State.md). The differences for
`DirectRenderContext` are in [../user/Runtime_Modes.md](../user/Runtime_Modes.md).

## Provisional: `pyrolyze.testing`

`pyrolyze.testing` and its submodules ship in the wheel so backend packages can
reuse them in their own tests, but are not part of PyRolyze's stable public
API. They may change or be removed in any release without a deprecation period.

## Command-line tools

- `pyrolyze-import-hook-pth install|remove` — write or delete a guarded `.pth`
  file that installs the import hook at interpreter start-up in the active
  virtual environment.
