# PyRolyze

PyRolyze is a compile-time reactive Python framework.

Write declarative Python components, compile them into inspectable runtime code,
and reconcile committed UI into native backends without hand-written update
machinery.

> [!WARNING]
> Pre-release status: this repository is active and usable, but the package
> version is currently a local split candidate (`0.0.0+backends.split`).
> The release version and backend compatibility ranges will be selected during
> release verification.

## Why PyRolyze

- Declarative source authoring with explicit opt-in (`#@pyrolyze`, `@pyrolyze`)
- Compiler output that is inspectable and testable
- Runtime model based on explicit context-graph ownership and invalidation
- Version-aware AST kernel strategy for Python interpreter changes

## Quick Start

### Prerequisites

- Python `3.12+`
- [uv](https://docs.astral.sh/uv/)

### Install

Core contains the compiler, runtime, and backend interfaces. Each graphical
backend is a separate distribution.

| Backend | Distribution | Native author import |
| --- | --- | --- |
| Qt 6 | `pyrolyze-qt6` | `pyrolyze_qt6.generated_library` |
| Tkinter | `pyrolyze-tk` | `pyrolyze_tk.generated_library` |
| DearPyGui | `pyrolyze-dearpygui` | `pyrolyze_dearpygui.generated_library` |
| AppKit | `pyrolyze-appkit` | `pyrolyze_appkit.generated_library` |

For the local candidate, use the sibling checkouts from the workspace. From
the Pyrolyze repo, create a clean environment and install core plus your choice
of backend. The example installs Qt 6.

```bash
uv venv --python 3.12
uv pip install -e . -e ../pyrolyze-qt6
.venv/bin/python examples/run_grid_app.py
```

Replace `../pyrolyze-qt6` with `../pyrolyze-tk` or
`../pyrolyze-dearpygui` and use `--backend tkinter` or
`--backend dearpygui` with the example. Tk needs a Python build with Tcl/Tk.
AppKit requires macOS and has a native form example in its repository.

### Run Tests

Run the core integration suite in an environment containing the three
existing backend candidate builds. Toolkit-specific suites live in the
corresponding backend checkouts.

```bash
uv pip install -e ".[test]" -e ../pyrolyze-qt6 -e ../pyrolyze-tk -e ../pyrolyze-dearpygui
.venv/bin/python -m pytest -q
```

## Sentinel Values

PyRolyze uses published `compat-sentinel==0.1.2` for its own fixed sentinel
values. Import the public omission value as `from pyrolyze.api import MISSING`
and compare with `is MISSING`. `MissingType` remains available as an alias to
the compatibility package's sentinel type for existing generated annotations;
use the exported singleton rather than constructing another missing value.

Private sentinels remain distinct module-owned values. Python's
`dataclasses.MISSING` is retained where dataclass field construction requires
that exact marker, and fresh per-operation identity tokens remain fresh objects.
These markers are not aliases of Lifecycle's separate sentinel instances.

## Minimal Example

```python
#@pyrolyze
from pyrolyze.api import UIElement, call_native, pyrolyze, use_state


@pyrolyze
def counter() -> None:
    count, set_count = use_state(0)
    call_native(UIElement)(
        kind="button",
        props={
            "label": f"Count: {count}",
            "enabled": True,
            "tone": "default",
            "visible": True,
            "on_press": lambda: set_count(lambda current: current + 1),
        },
    )
```

The compiler lowers this source into explicit runtime calls, and the runtime
decides what reruns and what committed UI changes.

## What Works Today

- Source opt-in with `#@pyrolyze`
- Component lowering with `@pyrolyze`
- Slotted helper lowering with `@pyrolyze_slotted`
- Versioned AST compiler kernels
- Helper-source emission and checked-in golden tests
- Runtime context graph with:
  - plain-call slots
  - container slots
  - keyed loop slots
  - component-call slots
  - effect and external-store bindings
  - invalidation scheduling
  - committed UI tracking
- Backend adapters for PySide6, Tkinter, and DearPyGui (optional `dpg` extra)
- Graph capture and diff tooling for integrated tests
- Versioned Python test runs through a uv-based harness

Packaged example:

- [`examples/grid_app.py`](examples/grid_app.py)

## Documentation

Primary docs index:

- [`docs/README.md`](docs/README.md)

Suggested reading order:

1. [`docs/overview/What_Is_PyRolyze.md`](docs/overview/What_Is_PyRolyze.md)
2. [`docs/overview/System_Map.md`](docs/overview/System_Map.md)
3. [`docs/user/Authoring_Overview.md`](docs/user/Authoring_Overview.md)
4. [`docs/design/Architecture.md`](docs/design/Architecture.md)
5. [`docs/contributor/Versioned_Test_Runs.md`](docs/contributor/Versioned_Test_Runs.md)

## Maintainer and Contributor Workflow

Contributor entry point:

- [`docs/contributor/README.md`](docs/contributor/README.md)

Versioned AST testing workflow:

- [`tests/README.md`](tests/README.md)
- [`docs/contributor/Versioned_Test_Runs.md`](docs/contributor/Versioned_Test_Runs.md)

Quick commands:

```bash
uv run python tests/versioned_test_harness.py list-versions
uv run python tests/versioned_test_harness.py regen-goldens
uv run python tests/versioned_test_harness.py run-tests --python 3.14 --pytest-args -q
uv run python tests/versioned_test_harness.py run-tests-all --pytest-args -q
uv run python tests/versioned_test_harness.py run-tests-all --show-output --pytest-args -q
```

Current state:

- Minimum supported runtime is Python `3.12`
- Only kernel `v3_14` is checked in today
- Python `3.12`, `3.13`, `3.14`, and `3.15.0a5` have all been verified against
  that same `v3_14` kernel

## Current Scope

PyRolyze is intentionally focused.

- The source contract is explicit and opt-in
- The reconciler ships with a narrow v1 UI node model
- Versioned AST support is treated as an explicit maintenance concern
- Higher-level compiler features are still expanding

The project prioritizes inspectable mechanics, strong testing, and clear
maintenance boundaries.
