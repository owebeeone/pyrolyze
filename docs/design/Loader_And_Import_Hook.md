# Loader And Import Hook

## Purpose

Explain how PyRolyze decides whether to transform a module, how transformed
code is executed, and how it is cached.

## Current implementation

The import path is built around:

- `src/pyrolyze/import_hook.py`
- `src/pyrolyze/importer.py`

### Installation

The hook is a meta-path finder (`PyRolyzeFinder`) placed at
`sys.meta_path[0]`. It is installed:

- by `import pyrolyze` (and so by importing any `pyrolyze.*` module), through
  `src/pyrolyze/bootstrap_compiler_import_hook.py`;
- by the pytest plugin `pyrolyze`, registered through the `pytest11` entry
  point and therefore auto-loaded in every pytest run of an environment where
  pyrolyze is installed. It installs the hook in `pytest_configure`, after
  pytest's assertion rewriter, so compilation wins. Disable it with
  `pytest -p no:pyrolyze`;
- optionally at interpreter start-up, by a `.pth` file written with
  `pyrolyze-import-hook-pth install` (removed with
  `pyrolyze-import-hook-pth remove`). The `.pth` line is guarded: once
  pyrolyze is uninstalled it does nothing instead of failing every start-up.

`pyrolyze.import_hook.install_import_hook(...)` and `uninstall_import_hook()`
are available for tests and tools that need a different compiler or cache.

### Eligibility

For every import, the finder asks the standard `PathFinder` for a spec. Only
`.py` sources are considered. It reads just the first lines of the file, as
bytes, and transforms the module only when `#@pyrolyze` is on line 1 or 2, or
on line 3 after a shebang and a PEP 263 coding line. Unmarked modules are left
to the normal loaders without being read in full or decoded.

Sourceless deployments (`.pyc`-only, no `.py`) are not supported: a marked
module must be importable from its source.

### Loading

The loader (`_PyRolyzeLoader`, a `SourceLoader`):

1. reads the source bytes;
2. lowers the module with the active AST kernel and compiles the lowered AST
   directly, so line numbers in tracebacks match the authored source;
3. executes the transformed code as the module (the raw source of a marked
   module never runs, including after a failed transform, which raises
   `PyRolyzeCompileError` as `path:line: CODE: message`);
4. exposes the compile artifact as `module.__pyrolyze_artifact__`, computed
   lazily on first access.

### Bytecode cache

Transformed bytecode is written to its own file next to the interpreter's
`.pyc`: `__pycache__/<name>.<cache_tag>.pyrolyze.pyc` (it follows
`PYTHONPYCACHEPREFIX` and the optimisation level). A plain `.pyc` produced by
`compileall` or a hook-less interpreter is never mistaken for transformed code.

The cache header is keyed by a digest of the module name, the active
transformer fingerprint and the source bytes. It also records the
modification stamps of the modules whose definitions the lowering looked at
(the targets of top-level `from X import ...`), so changing a dependency
recompiles its dependents. Cache writes are atomic, and a damaged cache file is
ignored and rewritten.

Setting `PYROLYZE_ENABLE_CACHE=1` (with optional `PYROLYZE_CACHE_DIR`) adds a
persistent artifact cache; `PYROLYZE_DUMP_TRANSFORMED_PY=1` (with optional
`PYROLYZE_DUMP_TRANSFORMED_DIR`) writes the transformed source for debugging.

## Code map

- eligibility, marker check and cache helpers
  - `src/pyrolyze/importer.py`
- meta-path finder and loader
  - `src/pyrolyze/import_hook.py`
- installation on `import pyrolyze`
  - `src/pyrolyze/bootstrap_compiler_import_hook.py`
- pytest plugin
  - `src/pyrolyze/compiler/pytest_plugin.py`
- `.pth` installer (`pyrolyze-import-hook-pth`)
  - `src/pyrolyze/pyrolyze_tools/import_hook_pth.py`
- compiler entry point used by the hook
  - `src/pyrolyze/compiler/facade.py`
- transformer fingerprint source
  - `src/pyrolyze/compiler/kernel_loader.py`

## Primary tests

- `tests/test_compiler_markers.py`
- `tests/test_compiler_import_hook_bootstrap.py`
- `tests/test_import_hook_cache.py`
- `tests/test_import_hook_loader_protocol.py`
- `tests/test_import_hook_reentry.py`
- `tests/test_import_hook_transitive.py`
- `tests/test_importer_cache_fingerprint.py`
- `tests/test_rr_l10_import_hook.py`

## Known limitations

- transformation is keyed only off the source marker, not richer project policy
- sourceless (`.pyc`-only) deployments are not supported

## Future proposals

- richer eligibility filters
