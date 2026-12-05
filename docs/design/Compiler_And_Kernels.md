# Compiler And Kernels

## Purpose

Describe the compiler facade, versioned kernel model, and emitted debug
artifacts.

## Current implementation

The compiler entry point is the facade in `src/pyrolyze/compiler/facade.py`.
It provides:

- `analyze_source(...)`
- `lower_plan_to_ast(...)`
- `emit_transformed_source(...)`
- `build_debug_artifacts_for_source(...)`
- `load_transformed_namespace(...)`
- `compile_source(...)`
- `compile_source_with_env(...)` (the entry point the import hook calls; it is
  the same as `compile_source(...)` and has no behaviour switches of its own;
  both honour only the debug-dump variables `PYROLYZE_DUMP_TRANSFORMED_PY` /
  `PYROLYZE_DUMP_TRANSFORMED_DIR`)

The facade delegates parsing, detection, planning, rewrite, validation, and
execution to a versioned AST kernel selected by
`src/pyrolyze/compiler/kernel_loader.py`.

Current kernel policy:

- prefer exact `v<major>_<minor>` match
- otherwise fall back to the newest kernel that is not newer than the
  interpreter (only an interpreter older than every kernel gets the oldest one)

Today only `src/pyrolyze/compiler/kernels/v3_14/` is checked in, so Python
`3.12`, `3.13`, `3.14`, and `3.15` all currently route through the same kernel.

Compile errors are raised as `PyRolyzeCompileError`; each diagnostic carries
its location and code and reads `path:line: CODE: message`. Warnings are
returned on the artifact as `CompileWarning` values.

The compiler also emits helper-source debug artifacts through
`src/pyrolyze/compiler/debug.py`.

## Code map

- public compiler exports
  - `src/pyrolyze/compiler/__init__.py`
- facade
  - `src/pyrolyze/compiler/facade.py`
- artifact models
  - `src/pyrolyze/compiler/artifacts.py`
- diagnostics
  - `src/pyrolyze/compiler/diagnostics.py`
- kernel protocol
  - `src/pyrolyze/compiler/kernel_api.py`
- kernel selection
  - `src/pyrolyze/compiler/kernel_loader.py`
- current kernel
  - `src/pyrolyze/compiler/kernels/v3_14/`
- debug artifact writing
  - `src/pyrolyze/compiler/debug.py`
- packed UI-interface kwds lowering
  - [Packed_Kwds_UI_Interface_Optimization.md](Packed_Kwds_UI_Interface_Optimization.md)

## Primary tests

- `tests/test_ast_compiler_facade.py`
- `tests/test_ast_kernel_selection.py`
- `tests/test_ast_goldens.py`
- `tests/test_versioned_test_harness.py`
- `tests/test_ast_phase3_base_rewrite.py`
- `tests/test_ast_phase4_structural_rewrite.py`
- `tests/test_ast_phase5_component_call_rewrite.py`
- `tests/test_ast_phase5_state_effect_rewrite.py`
- `tests/test_ast_phase7_native_call_rewrite.py`

## Known limitations

- only one kernel is checked in
- some source-language features are still partial or evolving

## Future proposals

- additional kernels when AST behavior diverges
- richer warning/error reporting
- more structured source-map and provenance tooling
