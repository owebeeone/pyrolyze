# Testing PyRolyze Code

Use more than one test layer.

## Good test layers

- compiler/golden tests
  - verify transformed source
- runtime tests
  - verify slot ownership, invalidation, effect behavior
- backend tests
  - verify native widget reconciliation
- integrated source-backed tests
  - verify real `@pyrolyze` source through compile + runtime

## Useful places in this repo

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

## `pyrolyze.testing` is provisional

`pyrolyze.testing` and its submodules (`generic_backend`,
`comprehensive_backend`, `hydo`) ship in the wheel so backend packages can
reuse them in their own tests, but they are not part of PyRolyze's stable
public API. They may change or be removed in any release without a deprecation
period.

## Running the suite

The `pyrolyze` pytest plugin is registered through the `pytest11` entry point
and installs the import hook, so `#@pyrolyze` modules imported by tests are
compiled. Disable it with `pytest -p no:pyrolyze`.

## Versioned Python runs

For AST-sensitive work, use the versioned harness:

- `tests/versioned_test_harness.py`

For details, read [../contributor/Versioned_Test_Runs.md](../contributor/Versioned_Test_Runs.md).
