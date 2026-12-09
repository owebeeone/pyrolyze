# PyRolyze

PyRolyze is a compile-time reactive UI framework for Python. You write UI
components as ordinary decorated Python functions; when their module is
imported, the PyRolyze compiler rewrites them into explicit runtime calls, and
the runtime re-runs only what changed and reconciles the result into native
widgets (Qt 6 or Tkinter).

- Declarative components with hooks such as `use_state` and `use_effect`
- Compiler output that is inspectable and testable
- A runtime that tracks ownership and invalidation explicitly, with no
  hand-written update code
- Native toolkit backends, installed as separate packages

Supported Python versions: 3.12, 3.13, 3.14 and 3.15.

For UIs backed by application data, pair PyRolyze with
[GRIP–PyRolyze](https://github.com/owebeeone/grip-pyrolyze). Components read
named values, and the app chooses which providers supply them. The
[GRIP quickstart](https://github.com/owebeeone/pyrolyze/blob/main/docs/user/GRIP_Quickstart.md)
shows how to swap a test value for data from a file using the same view.

## Install

`pyrolyze` is the compiler and runtime. Install it with a backend:

```sh
pip install pyrolyze pyrolyze-qt6   # Qt 6 through PySide6
pip install pyrolyze pyrolyze-tk    # Tkinter (needs a Python build with Tcl/Tk)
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
from pyrolyze.api import pyrolyze, use_state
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
from PySide6.QtCore import QTimer

from pyrolyze.api import pyrolyze, use_state
from pyrolyze.runtime import RenderContext, dirtyof
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import create_host, reconcile_window_content


@pyrolyze
def counter() -> None:
    count, set_count = use_state(0)
    with Qt.CQMainWindow(windowTitle="PyRolyze counter", minimumWidth=260):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                Qt.CQLabel(f"Clicked {count} times")
                Qt.CQPushButton("Click me", on_clicked=lambda: set_count(lambda n: n + 1))


def main() -> int:
    host, ctx = create_host(), RenderContext()

    def show_committed_ui() -> None:
        reconcile_window_content(host, ctx.committed_ui())

    # State changes schedule a re-render on the Qt event loop.
    ctx.set_flush_poster(lambda flush: QTimer.singleShot(0, lambda: (flush(), show_committed_ui())))
    ctx.mount(lambda: counter._pyrolyze_meta._func(ctx, dirtyof()))
    show_committed_ui()
    try:
        return host.exec()
    finally:
        ctx.close_app_contexts()


if __name__ == "__main__":
    raise SystemExit(main())
```

## Example: Tkinter

Save as `counter_tk.py`, then run `python -m counter_tk`:

```python
#@pyrolyze
from pyrolyze.api import mount, pyrolyze, use_state
from pyrolyze.runtime import RenderContext, dirtyof
from pyrolyze_tk.generated_library import TkinterUiLibrary as Tk
from pyrolyze_tk.native_host import create_host, reconcile_window_content


@pyrolyze
def counter() -> None:
    count, set_count = use_state(0)
    with Tk.CTtkFrame(padding=12):
        with mount(Tk.mounts.pack(pady=4)):
            Tk.CTtkLabel(text=f"Clicked {count} times")
            Tk.CTtkButton(text="Click me", on_command=lambda: set_count(lambda n: n + 1))


def main() -> int:
    host, ctx = create_host("PyRolyze counter"), RenderContext()

    def show_committed_ui() -> None:
        reconcile_window_content(host, ctx.committed_ui())

    # State changes schedule a re-render on the Tk event loop.
    ctx.set_flush_poster(lambda flush: host.root.after(0, lambda: (flush(), show_committed_ui())))
    ctx.mount(lambda: counter._pyrolyze_meta._func(ctx, dirtyof()))
    show_committed_ui()
    try:
        return host.run()
    finally:
        ctx.close_app_contexts()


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
- [Native widgets and lifecycle callbacks](https://github.com/owebeeone/pyrolyze/blob/main/docs/user/Native_UI_And_UIElement.md)
- [Testing PyRolyze code](https://github.com/owebeeone/pyrolyze/blob/main/docs/user/Testing_Pyrolyze_Code.md)
- [Architecture](https://github.com/owebeeone/pyrolyze/blob/main/docs/design/Architecture.md)
- [Contributor guide](https://github.com/owebeeone/pyrolyze/blob/main/docs/contributor/README.md)

## License

LGPL-2.1-or-later. See
[LICENSE](https://github.com/owebeeone/pyrolyze/blob/main/LICENSE).
