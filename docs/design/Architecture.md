# Architecture

## Purpose

Describe the current package architecture and the boundaries between source API,
compiler, runtime, backend core, backend packages, and tests.

## Current implementation

The `pyrolyze` package is split into these layers:

- author-facing source API
  - `src/pyrolyze/api.py`
  - `src/pyrolyze/hooks.py`
- compiler and import hook
  - `src/pyrolyze/compiler/`
  - `src/pyrolyze/import_hook.py`, `src/pyrolyze/importer.py`
- runtime
  - `src/pyrolyze/runtime/`
  - `src/pyrolyze/visitor.py`
- backend core
  - `src/pyrolyze/backends/` (spec model, mount helpers, shared
    `MountableEngine`, lazy generated catalogs)
  - `src/pyrolyze/runtime/mount_reconciler.py` (semantic v1 kinds)
  - `src/pyrolyze/unified/` (portable widget API; backends are discovered
    through the `pyrolyze.backends` entry point group)
- generator tools
  - `pyrolyze_tools/`
- verification
  - `examples/`
  - `tests/`

Toolkit backends are separate distributions that depend on `pyrolyze`:
`pyrolyze-qt6` (`pyrolyze_qt6`), `pyrolyze-tk` (`pyrolyze_tk`) and
`pyrolyze-dearpygui` (`pyrolyze_dearpygui`).

The author writes source using `#@pyrolyze`, `@pyrolyze`, and related
annotations. The compiler lowers that source into generated helper functions and
runtime calls; the import hook installed by `import pyrolyze` does this as
modules are imported. The runtime manages slot ownership, invalidation, and
committed UI. A backend's engine reconciles committed UI into native widgets.

## Code map

- Source contract
  - `src/pyrolyze/api.py`
  - `src/pyrolyze/hooks.py`
- Compiler facade
  - `src/pyrolyze/compiler/facade.py`
  - `src/pyrolyze/compiler/kernel_loader.py`
- Runtime core
  - `src/pyrolyze/runtime/context.py`
  - `src/pyrolyze/runtime/context_state_lcm/`
  - `src/pyrolyze/runtime/app_context.py`
  - `src/pyrolyze/runtime/trace.py`
- Backend core
  - `src/pyrolyze/backends/model.py`
  - `src/pyrolyze/backends/mountable_engine.py`
  - `src/pyrolyze/runtime/mount_reconciler.py`, `src/pyrolyze/runtime/ui_nodes.py`
- Graph capture
  - `src/pyrolyze/visitor.py`
- Examples
  - `examples/grid_app_tkinter.py`
  - `examples/run_grid_app_tkinter.py`

## Primary tests

- `tests/test_ast_*`
- `tests/test_context_graph_*`
- `tests/test_runtime_context_state_lcm_*`
- `tests/test_mount_reconciler.py`
- `tests/backends/`
- `tests/test_visitor_context_graph*.py`

## Known limitations

- Only one AST kernel is checked in today: `v3_14`.
- The runtime and source contract are ahead of some author-facing compiler
  features.

## Future proposals

- additional native backends beyond the current three
- additional AST kernels when version-specific behavior diverges
- broader source-level diagnostics and richer emitted debug artifacts
