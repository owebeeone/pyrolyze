# Building A UI Library

PyRolyze core ships no toolkit backend. Each backend is its own package that
depends on `pyrolyze`:

- `pyrolyze-qt6` (`pyrolyze_qt6`, PySide6)
- `pyrolyze-tk` (`pyrolyze_tk`, tkinter)
- `pyrolyze-dearpygui` (`pyrolyze_dearpygui`, Dear PyGui)

Read their sources as the reference implementations.

## Current architecture

A backend package has:

- a **generated library** (`generated_library.py`, for example
  `pyrolyze_qt6.generated_library.PySide6UiLibrary`): `UiWidgetSpec` entries
  (props, methods, events, mount points) and the `@pyrolyze` component refs
  authors call. It is produced by the generator in this repository's
  `pyrolyze_tools/` plus the backend's `learnings.py`; see
  [../contributor/Backend_Generation_And_Learnings.md](../contributor/Backend_Generation_And_Learnings.md).
- an **engine** (`engine.py`) built on `pyrolyze.backends.mountable_engine.MountableEngine`.
  The shared engine reconciles emitted `UIElement` trees against the specs:
  it creates native objects, applies changed props, routes children through
  mount points, and disposes what was removed. The backend supplies the
  toolkit-specific pieces (construction, layout hooks, value props).
- a **native host** (`native_host.py`) that owns the toolkit's application
  object and window and reconciles a `RenderContext`'s committed UI into it.
  In Direct Mode the host drives a `DirectRenderContext` instead; see
  [Supporting Direct Mode](#supporting-direct-mode).
- a **unified adapter** (`unified.py`) implementing
  `pyrolyze.unified.UnifiedNativeLibrary`, registered under the
  `pyrolyze.backends` entry point group (`create_provider`), so
  `pyrolyze.unified.get_unified_native_library(backend=...)` can find it.

The spec model lives in `src/pyrolyze/backends/model.py`, the mount-state
helpers in `src/pyrolyze/backends/mounts.py`, and the shared engine in
`src/pyrolyze/backends/mountable_engine.py`.

### Supporting Direct Mode

In Direct Mode (see [Runtime_Modes.md](Runtime_Modes.md)), the backend's
`MountableEngine` patches native widgets while components render, instead of
reconciling a committed UI afterwards. To support it, a backend:

- branches in its `mount_root` on `pyrolyze.runtime.is_direct_mode()` and
  builds a `pyrolyze.runtime.DirectRenderContext` on its engine, with the
  host's `AppContextStore`, instead of a `RenderContext`;
- passes an `on_root_replaced` callback that updates the host's root widget
  when a top-level widget is replaced, and shows the replacement if the host
  was already shown;
- does not reconcile `committed_ui()` after a flush in Direct Mode, because
  there is none;
- lets `DirectRenderContext.unmount()` own native teardown, and clears the
  host's root node before closing the host so the tree is not disposed twice;
- overrides engine creation hooks such as `direct_create_node` when native
  construction needs host context. `pyrolyze_tk.engine` does this to pass the
  Tk master.

The `mount_root` functions in `pyrolyze_qt6`, `pyrolyze_tk` and
`pyrolyze_dearpygui` are the reference implementations. The semantic v1 kinds
below go through a different reconciler and are not used by
`DirectRenderContext`.

### Semantic v1 kinds

The small fixed vocabulary of normalized kinds (`section`, `row`, `badge`,
`button`, `text_field`, `toggle`, `select_field`) is reconciled by
`src/pyrolyze/runtime/mount_reconciler.py`, using the node model in
`src/pyrolyze/runtime/ui_nodes.py`. A backend for these kinds implements
`UiBackendAdapter` and per-kind `UiNodeBinding`s that create native widgets,
update props, place and detach children, and dispose resources. The Dear PyGui
package's `pyrolyze_dearpygui.legacy_host` is the remaining adapter of this
kind.

## Testing a UI library

At minimum:

- engine tests (create, update, reorder, remove)
- mount routing tests for each mount point kind
- one example-host test

Current examples:

- `tests/backends/pyside6/test_widget_engine.py`
- `tests/backends/tkinter/test_tkinter_widget_engine.py`
- `tests/test_mount_reconciler.py`, `tests/test_ui_node_bindings.py`,
  `tests/test_ui_reconciliation.py` (semantic v1 kinds)
- the backend repositories' `tests/` (for example
  `pyrolyze-tk/tests/test_tkinter_native_host.py`)
