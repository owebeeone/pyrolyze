# PyRolyze

PyRolyze is a compile-time reactive UI framework for Python. You write UI
components as ordinary decorated Python functions; when their module is
imported, the PyRolyze compiler rewrites them into explicit runtime calls, and
the runtime re-runs only what changed and reconciles the result into native
widgets (Qt 6 or Tkinter).

**Documentation: <https://owebeeone.github.io/pyrolyze/>**

- Application state in [GRIP](https://github.com/owebeeone/grip-pyrolyze):
  components read named values, and taps own the data and side effects
- Compiler output that is inspectable and testable
- A runtime that tracks ownership and invalidation explicitly, with no
  hand-written update code
- Native toolkit backends, installed as separate packages

Supported Python versions: 3.12, 3.13, 3.14 and 3.15.

We recommend GRIP for all state. Don't use `use_state` or `use_effect` at all:
keep values, loading, subscriptions, timers and other side effects in GRIP
taps. Your view code then holds no state, any view can share it, it costs only
a grip and a tap, and you can swap in a mock data provider without touching
the view. See
[why we recommend GRIP for all state](https://owebeeone.github.io/pyrolyze/guide/state/#why-we-recommend-grip-for-all-state).
The
[GRIP quickstart](https://github.com/owebeeone/pyrolyze/blob/main/docs/user/GRIP_Quickstart.md)
shows how to swap a test value for data from a file using the same view.

## Install

`pyrolyze` is the compiler and runtime. Install it with a backend and
`grip-pyrolyze` for state:

```sh
pip install pyrolyze pyrolyze-qt6 grip-pyrolyze   # Qt 6 through PySide6
pip install pyrolyze pyrolyze-tk grip-pyrolyze    # Tkinter (needs a Python build with Tcl/Tk)
```

| Backend | Distribution | Native author import |
| --- | --- | --- |
| Qt 6 | `pyrolyze-qt6` | `pyrolyze_qt6.generated_library` |
| Tkinter | `pyrolyze-tk` | `pyrolyze_tk.generated_library` |

## Loading components

PyRolyze compiles a module when it is imported through its import hook, and
only modules marked with a `#@pyrolyze` comment in their first two lines:

```python
#@pyrolyze
from pyrolyze.api import pyrolyze
```

The hook has to be active before the module is loaded:

- **Launching from a Python script:** import `pyrolyze` in the launcher before
  importing your marked component modules.
- **Launching a marked module with `python -m`:** run
  `pyrolyze-import-hook-pth install` once in the virtual environment to load the
  hook at interpreter startup. Remove it with
  `pyrolyze-import-hook-pth remove`.
- **pytest:** the installed `pyrolyze` plugin enables the hook before test
  collection. Disable the plugin with `pytest -p no:pyrolyze`.

The hook leaves unmarked modules alone and caches compiled bytecode next to the
source, so later imports do not recompile.

A script run directly (`python app.py`) is never compiled, because Python does
not import the `__main__` script. Run the module with `python -m app` instead,
or keep the components in a marked module and import it from the script.

## Example: Qt 6

Save as `counter_qt.py`, then run `python -m counter_qt` (with the hook
installed as above):

```python
#@pyrolyze
from grip_core import Grip, Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, install_grip_session, use_grip
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root

COUNT: Grip[int] = define_grip("Counter.Count", 0)


class CounterModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.count_tap = create_atom_value_tap(COUNT, initial=0)
        self.grok.main_home_context.register_tap(self.count_tap)

    def increment(self) -> None:
        self.count_tap.update(lambda n: n + 1)


@pyrolyze
def counter(model: CounterModel) -> None:
    count = use_grip(COUNT)
    with Qt.CQMainWindow(windowTitle="PyRolyze counter", minimumWidth=260):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                Qt.CQLabel(f"Clicked {count} times")
                Qt.CQPushButton("Click me", on_clicked=model.increment)


def main() -> int:
    model = CounterModel()
    root = mount_root(
        counter,
        model,
        configure_store=lambda store: install_grip_session(store, model.grok),
    )
    try:
        return root.host.exec()
    finally:
        root.close()
        model.grok.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

The count lives in a GRIP tap owned by the model. The component only reads it
with `use_grip` and calls `model.increment` when the button is clicked. The
`Grok` is the GRIP graph that holds your taps; `install_grip_session`, passed
as `configure_store`, connects it to the mounted UI. See
[the four pieces](https://owebeeone.github.io/pyrolyze/guide/state/#the-four-pieces)
for the full explanation.

## Example: Tkinter

Save as `counter_tk.py`, then run `python -m counter_tk`:

```python
#@pyrolyze
from grip_core import Grip, Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, install_grip_session, use_grip
from pyrolyze.api import mount, pyrolyze
from pyrolyze_tk.generated_library import TkinterUiLibrary as Tk
from pyrolyze_tk.native_host import mount_root

COUNT: Grip[int] = define_grip("Counter.Count", 0)


class CounterModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.count_tap = create_atom_value_tap(COUNT, initial=0)
        self.grok.main_home_context.register_tap(self.count_tap)

    def increment(self) -> None:
        self.count_tap.update(lambda n: n + 1)


@pyrolyze
def counter(model: CounterModel) -> None:
    count = use_grip(COUNT)
    with Tk.CTtkFrame(padding=12):
        with mount(Tk.mounts.pack(pady=4)):
            Tk.CTtkLabel(text=f"Clicked {count} times")
            Tk.CTtkButton(text="Click me", on_command=model.increment)


def main() -> int:
    model = CounterModel()
    root = mount_root(
        counter,
        model,
        title="PyRolyze counter",
        configure_store=lambda store: install_grip_session(store, model.grok),
    )
    try:
        return root.host.run()
    finally:
        root.close()
        model.grok.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

## Troubleshooting

- **`PyrolyzeNotCompiledError` when a component is called:** its module was not
  compiled. Check that `#@pyrolyze` is in the module's first two lines, that the
  import hook is installed (`pyrolyze-import-hook-pth install`, or pytest with
  the plugin enabled), and that the components are not in the script you ran
  directly. The error message names the likely cause.

## Documentation

The documentation site is <https://owebeeone.github.io/pyrolyze/>.

- [Documentation index](https://github.com/owebeeone/pyrolyze/blob/main/docs/README.md)
- [What is PyRolyze](https://github.com/owebeeone/pyrolyze/blob/main/docs/overview/What_Is_PyRolyze.md)
- [Authoring overview](https://github.com/owebeeone/pyrolyze/blob/main/docs/user/Authoring_Overview.md)
- [Hooks and state](https://github.com/owebeeone/pyrolyze/blob/main/docs/user/Hooks_And_State.md)
- [Runtime modes (Transactional and Direct)](https://github.com/owebeeone/pyrolyze/blob/main/docs/user/Runtime_Modes.md)
- [Mount and mount points](https://github.com/owebeeone/pyrolyze/blob/main/docs/user/Mount_And_Mount_Points.md)
- [Build a composite panel in Qt or Tk](docs/guide/composite-panels.md)
- [Native widgets and lifecycle callbacks](https://github.com/owebeeone/pyrolyze/blob/main/docs/user/Native_UI_And_UIElement.md)
- [Testing PyRolyze code](https://github.com/owebeeone/pyrolyze/blob/main/docs/user/Testing_Pyrolyze_Code.md)
- [Architecture](https://github.com/owebeeone/pyrolyze/blob/main/docs/design/Architecture.md)
- [Contributor guide](https://github.com/owebeeone/pyrolyze/blob/main/docs/contributor/README.md)

## License

LGPL-2.1-or-later. See
[LICENSE](https://github.com/owebeeone/pyrolyze/blob/main/LICENSE).
