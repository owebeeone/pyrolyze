# Backend Examples

These examples focus on backend widgets, layouts and authored `mount(...)`.
For complete applications that keep their state in GRIP, start with the
[Demos](../Demos.md), the [Quick Start](../Quick_Start.md) and the
[Tutorial](../Tutorial.md).

## Dynamic grid example

The grid example in this repository uses the Tk backend (install
`pyrolyze-tk`):

- `examples/grid_app_tkinter.py` (the `#@pyrolyze` component)
- `examples/run_grid_app_tkinter.py` (the host runner)

It shows:

- `use_state`
- nested keyed loops
- container calls and component calls
- authored `mount(...)` with the generated `TkinterUiLibrary`

Each backend repository carries its own examples:

- `pyrolyze-qt6/examples/`: `grid_app_pyside6.py`, `grid_app_unified.py`,
  `unified_hello_pyside6.py` and their `run_*.py` runners, and the `studio/`
  application
- `pyrolyze-tk/examples/`: `grid_app_tkinter.py` and its runner
- `pyrolyze-dearpygui/examples/`: `grid_app_dearpygui.py`,
  `dearpygui_demo_trees.py` and their runners

## Generated native mount examples

End-to-end generated native mount coverage lives in the backend repositories'
tests:

- `pyrolyze-qt6/tests/test_pyside6_native_host.py`
- `pyrolyze-tk/tests/test_tkinter_native_host.py`
- `pyrolyze-dearpygui/tests/test_examples_grid_app_dearpygui_native.py`

Those are the best current source examples for authored `mount(...)` with
generated backend libraries.

## Simple native emitter

```python
#@pyrolyze
from pyrolyze.api import UIElement, call_native, pyrolyze


@pyrolyze
def badge(text: str) -> None:
    call_native(UIElement)(
        kind="badge",
        props={"text": text, "visible": True},
    )
```

## Source-backed compiler examples

For smaller examples, inspect:

- `tests/data/gold_src/`

Those files are useful because they are:

- real source fixtures
- transformed in golden tests
- easier to inspect than inline test strings
