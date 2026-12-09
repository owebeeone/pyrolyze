# Testing PyRolyze Code

## Testing an application

Test a PyRolyze app in two layers:

1. **The model, without a UI.** Call its intents and read grips with
   `grok.query(GRIP, context).get()`. Values derived on GRIP's worker thread
   arrive shortly after their inputs change, so wait for them with a deadline.
   [`examples/docs/tutorial/test_board_model.py`](../../examples/docs/tutorial/test_board_model.py)
   is a complete example.
2. **The UI, headless.** Set `QT_QPA_PLATFORM=offscreen` before Qt loads, mount
   the app with `mount_root`, find widgets by `objectName`, act on them, and
   process events until the expected text appears.
   [`tests/test_doc_examples.py`](../../tests/test_doc_examples.py) does this
   for the Quick Start and Tutorial apps.

The runtime mode is fixed per process, so to test both modes run each mode's
scenario in its own process with `PYROLYZE_RUNTIME_MODE` set, as
`tests/test_doc_examples.py` does. See [Testing Direct Mode](#testing-direct-mode).

## Testing PyRolyze itself

Use more than one test layer.

### Good test layers

- compiler/golden tests
  - verify transformed source
- runtime tests
  - verify slot ownership, invalidation, effect behavior
- backend tests
  - verify native widget reconciliation
- integrated source-backed tests
  - verify real `@pyrolyze` source through compile + runtime

### Useful places in this repo

- golden source and expected output
  - `tests/data/gold_src/`
  - `tests/data/v3_14/goldens/`
- runtime/context tests
  - `tests/test_context_graph_*`
- integrated graph tests
  - `tests/test_visitor_context_graph.py`
  - `tests/test_visitor_context_graph_integrated.py`
- generated-backend engine tests
  - `tests/backends/pyside6/`, `tests/backends/tkinter/`
  - example host tests live in the backend repositories (for example
    `pyrolyze-tk/tests/test_examples_grid_app_tkinter.py`)
- dynamic mount and mount-advert behavior
  - many scenarios use `pyrolyze.testing.generic_backend` to generate minimal
    `@pyrolyze` component APIs for tests; see
    [../contributor/Generic_Backend_Testing.md](../contributor/Generic_Backend_Testing.md)
- shared test helpers for this repository's own suite
  - `tests/testsupport/`

### `pyrolyze.testing` is provisional

`pyrolyze.testing` and its submodules (`generic_backend`,
`comprehensive_backend`, `hydo`) ship in the wheel so backend packages can
reuse them in their own tests, but they are not part of PyRolyze's stable
public API. They may change or be removed in any release without a deprecation
period.

### Running the suite

The `pyrolyze` pytest plugin is registered through the `pytest11` entry point
and installs the import hook, so `#@pyrolyze` modules imported by tests are
compiled. Disable it with `pytest -p no:pyrolyze`.

## Testing Direct Mode

The runtime mode is fixed once per process (see
[Runtime_Modes.md](Runtime_Modes.md)), and the test process normally runs
Transactional Mode. Run Direct Mode scenarios in their own process:

- start a subprocess with `PYROLYZE_RUNTIME_MODE=direct`, or call
  `pyrolyze.configure_runtime(pyrolyze.DirectRuntimeMode())` in it before
  anything mounts;
- drive the component with `pyrolyze.runtime.DirectRenderContext` and a
  `MountableEngine`, or with the backend's `mount_root`.

`tests/test_direct_mode.py` follows this pattern: each scenario runs in a
subprocess with a small fake engine, so the main pytest process stays in
Transactional Mode.

Compiler and golden tests cover both modes, because both run the same compiled
code. The runtime context-graph tests (`tests/test_context_graph_*`) exercise
Transactional Mode only. For behavior both modes should share, run the same
scenario once per mode.

## Versioned Python runs

For AST-sensitive work, use the versioned harness:

- `tests/versioned_test_harness.py`

For details, read [../contributor/Versioned_Test_Runs.md](../contributor/Versioned_Test_Runs.md).
