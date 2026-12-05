# What Is PyRolyze?

PyRolyze is a compile-time reactive Python package.

It lets authors write declarative Python functions marked with `@pyrolyze`,
then lowers those functions into runtime-aware component entry points. The
runtime tracks slot ownership, keyed loop identity, state/effect bindings,
invalidations, committed UI, and backend reconciliation.

In the current package, PyRolyze includes:

- a source API in `src/pyrolyze/api.py`
- a versioned AST compiler in `src/pyrolyze/compiler/`
- a context-graph runtime in `src/pyrolyze/runtime/`
- a shared engine for generated backend libraries; the PySide6, Tkinter and
  Dear PyGui backends are separate packages (`pyrolyze-qt6`, `pyrolyze-tk`,
  `pyrolyze-dearpygui`) that depend on `pyrolyze`
- source-backed golden tests and versioned Python test runs

What it is good for:

- building reactive UI code in Python without manually wiring update logic
- directing emitted native children into explicit backend mount points with `mount(...)`,
  including toolkit attachment sites that would otherwise need imperative setup
- testing AST-lowered output directly
- debugging rerender behavior through committed UI and context-graph tools
- experimenting with backend packages built on a shared, spec-driven engine

What it does not try to be:

- a generic template engine
- a hidden magic runtime with no observable internals
- a framework that treats all Python versions as AST-equivalent

The compiler and runtime are explicit about their boundaries:

- source files opt in with `#@pyrolyze`
- components opt in with `@pyrolyze`
- slotted value helpers opt in with `@pyrolyze_slotted`
- AST kernels are versioned under `src/pyrolyze/compiler/kernels/`

Good starting points:

- [../user/Authoring_Overview.md](../user/Authoring_Overview.md)
- [System_Map.md](System_Map.md)
- [../design/Architecture.md](../design/Architecture.md)
