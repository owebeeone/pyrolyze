# UI Libraries And Backend Adapters

## Purpose

Describe how backend packages consume committed UI and turn it into native
widgets.

For the concrete `UiInterface` schema and the current interface families, see
[UI_Interface_Schema.md](UI_Interface_Schema.md).

## Current implementation

PyRolyze core ships no toolkit backend. Three backend packages depend on it:

- `pyrolyze-qt6` (`pyrolyze_qt6`, PySide6)
- `pyrolyze-tk` (`pyrolyze_tk`, tkinter)
- `pyrolyze-dearpygui` (`pyrolyze_dearpygui`, Dear PyGui)

Each package provides:

- a generated library (`generated_library.py`) of `UiWidgetSpec` entries and
  `@pyrolyze` component refs, produced by `pyrolyze_tools/` and the backend's
  `learnings.py`
- an engine (`engine.py`) built on the shared
  `pyrolyze.backends.mountable_engine.MountableEngine`, which creates native
  objects, applies changed props, routes children through mount points and
  disposes removed nodes
- a native host (`native_host.py`) that owns the toolkit window and reconciles
  `ctx.committed_ui()` into it
- a unified adapter (`unified.py`) registered under the `pyrolyze.backends`
  entry point group, used by
  `pyrolyze.unified.get_unified_native_library(backend="qt" | "tk" | "dpg")`

A host mounts a transformed root, sets a flush poster that runs flushes on the
toolkit's event loop, and reconciles `ctx.committed_ui()` after the initial
render and after each flush. `examples/run_grid_app_tkinter.py` is the example
in this repository; each backend repository has its own runners.

The Dear PyGui package also keeps `pyrolyze_dearpygui.legacy_host`, an adapter
for the semantic v1 kinds reconciled by `src/pyrolyze/runtime/mount_reconciler.py`
(see [Reconciler_And_UI_Node_Model.md](Reconciler_And_UI_Node_Model.md)).

## Code map

- spec model and mount helpers
  - `src/pyrolyze/backends/model.py`
  - `src/pyrolyze/backends/mounts.py`
- shared engine
  - `src/pyrolyze/backends/mountable_engine.py`
- lazy generated catalogs and package admission
  - `src/pyrolyze/backends/lazy_library.py`
  - `src/pyrolyze/backends/generated_package.py`
- portable widget API
  - `src/pyrolyze/unified/`
- semantic v1 reconciliation
  - `src/pyrolyze/runtime/mount_reconciler.py`
- example host
  - `examples/run_grid_app_tkinter.py`

## Primary tests

- `tests/backends/pyside6/test_widget_engine.py`
- `tests/backends/tkinter/test_tkinter_widget_engine.py`
- `tests/test_mountable_engine_generic.py`
- `tests/test_mount_reconciler.py`
- `tests/unified/`
- the backend repositories' `tests/`

## Known limitations

- backend coverage is intentionally narrow
- custom UI libraries require generator learnings or explicit spec work

## Future proposals

- more first-party backend packages
- more ergonomic backend authoring helpers
- richer backend diagnostics for reconciliation failures
