# PyRolyze

PyRolyze lets you write desktop user interfaces as plain Python functions. You
describe what the window should show; PyRolyze compiles the functions when they
are imported and keeps native Qt, Tkinter, Dear PyGui or AppKit widgets in step
with your application's state.

Application state lives in [GRIP](user/State_With_Grip.md): named values that
components subscribe to. A component reads the values it needs and re-renders
when they change. Events call methods on a model, never on widgets.

```python
#@pyrolyze
from grip_pyrolyze import use_grip
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt

from counter_model import COUNT, CounterModel


@pyrolyze
def counter(model: CounterModel) -> None:
    count = use_grip(COUNT, model.context)  # re-renders when COUNT changes
    with Qt.CQMainWindow(windowTitle="PyRolyze counter"):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                Qt.CQLabel(f"Clicked {count} times", objectName="count")
                Qt.CQPushButton("Click me", objectName="increment", on_clicked=model.increment)
```

The [Quick Start](Quick_Start.md) runs this in three short files.

## Why PyRolyze

- **Plain Python.** Components are functions; lists are `for` loops; conditions
  are `if`. No templates and no widget bookkeeping.
- **Native widgets.** Real Qt, Tk, Dear PyGui and AppKit widgets, with their full
  property sets from generated libraries.
- **State in one place.** GRIP keeps state, derived values and background data
  out of the view, so models are testable without a UI.
- **Two runtimes, one codebase.** Direct Mode patches widgets as it renders
  and is fast. Transactional Mode applies each render as a whole, with stronger
  failure guarantees. Choose per app or per run; see
  [Choosing a Runtime Mode](user/Runtime_Modes.md).

## Start here

| If you want to | Read |
| --- | --- |
| Install it | [Install](Install.md) |
| See it work in five minutes | [Quick Start](Quick_Start.md) |
| Learn the way PyRolyze apps are built | [Tutorial](Tutorial.md) |
| Run larger apps | [Demos](Demos.md) |
| Understand state and data flow | [State with GRIP](user/State_With_Grip.md) |
| Pick Direct or Transactional Mode | [Choosing a Runtime Mode](user/Runtime_Modes.md) |
| Use Tkinter, Dear PyGui or AppKit | [Backends](user/Backends.md) |
| Look up an API | [Public API](reference/Public_API_Surface.md) |

## Project

- Source: [github.com/owebeeone/pyrolyze](https://github.com/owebeeone/pyrolyze)
- GRIP integration: [github.com/owebeeone/grip-pyrolyze](https://github.com/owebeeone/grip-pyrolyze)
- Demos: [github.com/owebeeone/grip-py-demo](https://github.com/owebeeone/grip-py-demo)
- License: LGPL-2.1-or-later

How the compiler and runtime work inside is covered under **Internals**,
starting with [Architecture](design/Architecture.md).
