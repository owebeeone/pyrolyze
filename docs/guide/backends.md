# Qt and Tk backends

PyRolyze builds real native widgets. The toolkit that draws them is called a
*backend*, and you install it as its own package. You write components the same
way for each backend. What changes is the widget library you import and the
function that starts the app.

This page shows how to pick a backend, start and stop an app on each one, find
out what a widget accepts, and do slow work on a background thread.

## The same app on both backends

The app state lives in a plain Python model (no `#@pyrolyze` marker needed). It
holds one GRIP value, `COUNT`, and has an `increment` method. If GRIP is new to
you, read [Managing state](state.md) first.

```python
from grip_core import Grip, Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip

COUNT: Grip[int] = define_grip("Backends.Count", 0)


class CounterModel:
    """Owns the app state. The views only read it and call its methods."""

    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.count_tap = create_atom_value_tap(COUNT, initial=0)
        self.grok.main_home_context.register_tap(self.count_tap)

    def increment(self) -> None:
        self.count_tap.update(lambda n: n + 1)

    def close(self) -> None:
        self.grok.close()
```

Save it as `counter_model.py`. Here is a Qt view of it, in `counter_qt.py`:

```python
#@pyrolyze
from grip_pyrolyze import install_grip_session, use_grip
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root

from counter_model import COUNT, CounterModel


@pyrolyze
def counter(model: CounterModel) -> None:
    count = use_grip(COUNT)
    with Qt.CQMainWindow(windowTitle="Counter (Qt)", minimumWidth=240):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                Qt.CQLabel(f"Count: {count}", objectName="count")
                Qt.CQPushButton("+1", objectName="inc", on_clicked=model.increment)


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
        model.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

And here is the same view for Tk, in `counter_tk.py`:

```python
#@pyrolyze
from grip_pyrolyze import install_grip_session, use_grip
from pyrolyze.api import mount, pyrolyze
from pyrolyze_tk.generated_library import TkinterUiLibrary as Tk
from pyrolyze_tk.native_host import mount_root

from counter_model import COUNT, CounterModel


@pyrolyze
def counter(model: CounterModel) -> None:
    count = use_grip(COUNT)
    with Tk.CTtkFrame(padding=12):
        with mount(Tk.mounts.pack(pady=4)):
            Tk.CTtkLabel(text=f"Count: {count}")
            Tk.CTtkButton(text="+1", on_command=model.increment)


def main() -> int:
    model = CounterModel()
    root = mount_root(
        counter,
        model,
        title="Counter (Tk)",
        configure_store=lambda store: install_grip_session(store, model.grok),
    )
    try:
        return root.host.run()
    finally:
        root.close()
        model.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

`mount(Tk.mounts.pack(pady=4))` places each child with Tk's `pack` geometry
manager; see [Layout and mount points](layout-and-mount-points.md).

Run either one from the folder that holds the three files:

```sh
python -m counter_qt
python -m counter_tk
```

!!! warning "Use `python -m`, not `python counter_qt.py`"
    PyRolyze compiles a module when it is *imported*. Running a file directly
    skips that step, and you get `PyrolyzeNotCompiledError`. See
    [Troubleshooting](troubleshooting.md) for the details.

Notice what stayed the same: the model, `use_grip(COUNT)`, the `@pyrolyze`
function and the `try`/`finally` shape of `main()`. What changed:

| | Qt | Tk |
| --- | --- | --- |
| Widget library | `PySide6UiLibrary as Qt` | `TkinterUiLibrary as Tk` |
| Start function | `pyrolyze_qt6.native_host.mount_root` | `pyrolyze_tk.native_host.mount_root` |
| Run the event loop | `root.host.exec()` | `root.host.run()` |
| Window title | a `windowTitle=` prop on `CQMainWindow` | `title=` argument to `mount_root` |
| Button handler | `on_clicked=` | `on_command=` |
| Layout | layout widgets such as `CQVBoxLayout` | geometry managers through `mount(Tk.mounts.pack(...))` |

## Choosing a backend

**Qt 6 (through PySide6)** is the richer choice. It has around a hundred
widgets, menus, tool bars, tabs, docks, and an event prop for almost every Qt
signal. Pick it for a full desktop application.

**Tkinter** ships with most Python installs, so it has no large binary
dependency. It has fewer widgets and fewer event props (see
[Finding a widget's props and events](#finding-a-widgets-props-and-events)).
Pick it for small tools, or where installing Qt is not an option.

Your models and GRIP state do not depend on the backend, so moving an app from
one to the other means rewriting only the view functions.

!!! note "Other backends"
    DearPyGui and macOS AppKit backends are in development but are **not
    published yet**. Only `pyrolyze-qt6` and `pyrolyze-tk` are available from
    PyPI.

## Installing a backend

Install the core `pyrolyze` package together with one backend, plus
`grip-pyrolyze` for state:

```sh
pip install pyrolyze pyrolyze-qt6 grip-pyrolyze   # Qt 6 through PySide6
pip install pyrolyze pyrolyze-tk grip-pyrolyze    # Tkinter
```

- `pyrolyze-qt6` pulls in PySide6 for you.
- `pyrolyze-tk` needs a Python built with Tcl/Tk. Most installers include it.
  Some Linux distributions package it separately (for example `python3-tk`).

[Installation](../getting-started/installation.md) covers virtual environments
and the import hook.

## The widget libraries and their names

Each backend has a *generated library*: one class whose attributes are
component versions of the toolkit's widgets. By convention you import it under
a short name:

```python
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_tk.generated_library import TkinterUiLibrary as Tk
```

The names follow the toolkit's own class names with a `C` (for *component*) in
front:

| Toolkit class | PyRolyze name |
| --- | --- |
| `QPushButton`, `QLabel`, `QLineEdit` | `Qt.CQPushButton`, `Qt.CQLabel`, `Qt.CQLineEdit` |
| `tkinter.ttk.Button`, `ttk.Label`, `ttk.Entry` | `Tk.CTtkButton`, `Tk.CTtkLabel`, `Tk.CTtkEntry` |
| `tkinter.Button`, `tkinter.Label` (classic Tk) | `Tk.CButton`, `Tk.CLabel` |
| `ttk.Combobox`, `ttk.Notebook`, `ttk.Treeview` | `Tk.CCombobox`, `Tk.CNotebook`, `Tk.CTreeview` |

On Tk, a ttk widget that has a classic twin gets `CTtk...`, and a widget that
exists only in ttk keeps the plain `C...` name. Prefer the ttk versions: they
look native on every platform.

Keyword arguments use the toolkit's own names. On Qt they are the Qt property
names (`windowTitle=`, `objectName=`, `minimumWidth=`). On Tk they are the
widget options (`text=`, `padding=`), with `text=` added for ttk entries
(`CTtkEntry`) and `checked=` for ttk check and radio buttons
(`CTtkCheckbutton`, `CTtkRadiobutton`); spin boxes and combo boxes use
`value=`. The classic `CEntry` and `CCheckbutton` do not have these, which is
another reason to prefer the ttk widgets. Each library also has a `mounts` attribute (`Qt.mounts`,
`Tk.mounts`) for placing children; see
[Layout and mount points](layout-and-mount-points.md).

## Finding a widget's props and events

The full lists are in the generated reference pages, one entry per widget:

- Qt: [widgets](../reference/generated/pyside6/entities.md) and
  [all props](../reference/generated/pyside6/properties.md). For example,
  [`CQLineEdit`](../reference/generated/pyside6/entities.md#entity-cqlineedit).
- Tk: [widgets](../reference/generated/tkinter/entities.md) and
  [all props](../reference/generated/tkinter/properties.md). For example,
  [`CTtkEntry`](../reference/generated/tkinter/entities.md#entity-cttkentry).

The library you have installed is the final word. Every widget has a real
Python signature, so your editor's autocomplete works, and so does `inspect`:

```python
import inspect

from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_tk.generated_library import TkinterUiLibrary as Tk

qt_params = inspect.signature(Qt.CQLineEdit).parameters
print([name for name in qt_params if name.startswith("on_")])

tk_params = inspect.signature(Tk.CTtkEntry).parameters
print([name for name in tk_params if name.startswith("on_")])
```

This prints:

```text
['on_cursorPositionChanged', 'on_editingFinished', 'on_inputRejected', 'on_returnPressed', 'on_selectionChanged', 'on_textChanged', 'on_textEdited', 'on_mount', 'on_unmount']
['on_key_release', 'on_mount', 'on_unmount']
```

The difference between the two lines is the main practical difference between
the backends:

- **Qt** has an `on_<signal>` prop for each Qt signal, and the handler gets the
  signal's arguments. `on_clicked` gets none; `on_textEdited` gets the new text.
- **Tk** has only two event props: `on_command` on buttons, and
  `on_key_release` (which gets the tkinter event) on entries, combo boxes and
  spin boxes. Check buttons, radio buttons and spin boxes use the plain
  `command=` option. For any other Tk
  event, bind it yourself in `on_mount`; see
  [Events and input](events-and-input.md) and
  [Lifecycle and native widgets](lifecycle-and-native-widgets.md).

Every widget on both backends also has `on_mount` and `on_unmount`.

!!! note
    The Tk reference pages also list `tkinter.tix` widgets that the shipped
    library does not include. If `inspect` or autocomplete does not show a
    widget, it is not available.

## Starting an app with `mount_root`

Both backends have a `mount_root` function in their `native_host` module. It
creates the window, renders your component once and returns a *root* object.

```python
# Qt
mount_root(component, *args, configure_store=None, host=None, allow_empty_root=False)
# Tk
mount_root(component, *args, title="PyRolyze tkinter", configure_store=None, allow_empty_root=False)
```

- Pass the component itself, not a call: `mount_root(counter, model)`, never
  `mount_root(counter(model))`.
- Arguments for the component go after it and are **positional only**.
- `configure_store` is called once, before the first render. Use it to install
  the GRIP session, as in the examples above.
- On Qt, `mount_root` creates the `QApplication`, or reuses the one you already
  made. `host=` is for advanced setups, such as adding your own widget types.
- On Tk, `mount_root` always creates a new `tkinter.Tk` window and gives it
  `title`.

The root object has the same basics on both backends:

| | Qt (`QtRoot`) | Tk (`TkRoot`) |
| --- | --- | --- |
| The top native widget | `root.widget` (for example the `QMainWindow`) | `root.widget` (for example the `ttk.Frame`) |
| The toolkit app | `root.host.app` (the `QApplication`) | `root.host.root` (the `tkinter.Tk`) |
| Show and run the event loop | `root.host.exec()` | `root.host.run()` |
| Tear everything down | `root.close()` | `root.close()` |

For Tk window settings, call the `tkinter.Tk` directly after `mount_root`
returns. For example, in the Tk `main()` above:

```python
    root.host.root.geometry("320x200")
    root.host.root.resizable(False, False)
```

The first render is finished when `mount_root` returns, so `root.widget` is
ready to use straight away. The first render must produce one top-level
element. A [composite panel](composite-panels.md) can emit several sibling
widgets **inside** that element. On Qt and Tk, a
[`WindowRoot`](../user/Mount_And_Mount_Points.md#application-and-owned-windows)
can stay mounted while its child windows come and go. In that case the
app still has a root even when no windows are visible.

### Allowing a running app to render no window

On Qt and Tk, pass `allow_empty_root=True` to `mount_root` to let a running
app temporarily emit no top-level UI element. The initial render still needs
one root. On an empty update, the window unmounts and `root.widget` becomes
`None`. The application keeps its render state and can mount a new window
on a later update while the event loop is running.

The flag defaults to `False`. Qt's quit-on-last-window policy still applies.
If a Qt app should reopen a window after the last one closes, configure its
`QApplication` with `setQuitOnLastWindowClosed(False)`. Tk keeps its
application window withdrawn during the empty interval.

## Closing cleanly

Always pair `mount_root` with `root.close()` in a `finally` block, as in the
examples. `root.close()` unmounts every component, which runs its cleanups
(such as `on_unmount` callbacks), and then closes the window. Calling it
twice is safe.

Close your own model after the root, so nothing renders after its state is
gone. In the examples, `model.close()` closes the `Grok`, which also stops
any streams and timers your taps are running.

**When the user closes the window:**

- On Qt, `exec()` returns once the last window is closed, and your `finally`
  block runs.
- On Tk, `mount_root` wires the window's close button to `root.close()`, which
  destroys the Tk window and makes `run()` return.

**To quit from code** (a Quit menu item, for example):

- On Qt, call `root.host.app.quit()`. `exec()` returns and your `finally` block
  closes the root. `root.close()` on its own tears down the UI, but it does not
  reliably stop the Qt event loop.
- On Tk, call `root.close()`. `run()` returns.

## Background threads

Toolkits only allow their widgets to be touched from the UI thread (the thread
that runs `exec()` or `run()`). PyRolyze always renders on that thread. Your
job is to make sure that slow work runs somewhere else, and that results come
back safely.

**With GRIP, setting a tap from any thread is safe.** The tap records the new
value, and PyRolyze schedules the re-render on the UI thread for you. This is
the main reason to keep app state in GRIP.

Sometimes a worker also needs to call the toolkit directly: use the clipboard,
open a dialog, or call a method on a native widget. Those calls must be sent to
the UI thread.

### Qt: `QtUiPoster`

`QtUiPoster.instance().post(callback)` runs `callback` on the Qt UI thread. It
is safe to call from any thread, and callbacks run in the order they were
posted. `on_ui_thread()` tells you which thread you are on.

```python
#@pyrolyze
import threading
import time

from grip_core import Grip, Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, install_grip_session, use_grip
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import QtUiPoster, mount_root, on_ui_thread
from PySide6.QtWidgets import QApplication

STATUS: Grip[str] = define_grip("QtWorker.Status", "Idle")


class LoaderModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.status_tap = create_atom_value_tap(STATUS, initial="Idle")
        self.grok.main_home_context.register_tap(self.status_tap)

    def start_load(self) -> None:
        self.status_tap.set("Loading...")
        threading.Thread(target=self._load, daemon=True).start()

    def _load(self) -> None:
        time.sleep(0.2)  # slow work, off the UI thread
        result = "Loaded 42 rows"
        self.status_tap.set(result)  # GRIP taps are safe to set from any thread
        QtUiPoster.instance().post(lambda: self._copy_to_clipboard(result))

    def _copy_to_clipboard(self, text: str) -> None:
        assert on_ui_thread()  # posted callbacks run on the Qt UI thread
        QApplication.clipboard().setText(text)

    def close(self) -> None:
        self.grok.close()


@pyrolyze
def loader(model: LoaderModel) -> None:
    status = use_grip(STATUS)
    with Qt.CQMainWindow(windowTitle="Loader", minimumWidth=240):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                Qt.CQLabel(status, objectName="status")
                Qt.CQPushButton("Load", objectName="load", on_clicked=model.start_load)


def main() -> int:
    model = LoaderModel()
    root = mount_root(
        loader,
        model,
        configure_store=lambda store: install_grip_session(store, model.grok),
    )
    try:
        return root.host.exec()
    finally:
        root.close()
        model.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

Clicking **Load** shows "Loading...", then "Loaded 42 rows", and the result
ends up on the clipboard. A posted callback that raises is logged and dropped,
so one bad callback does not stop the ones after it.

### Tk: queue the call yourself

Tk has no poster class. GRIP taps are still safe to set from a worker thread,
so the status label works the same way. For direct Tk calls, put callbacks in a
queue and drain it on the Tk thread with `after`:

```python
#@pyrolyze
import queue
import threading
import time

from grip_core import Grip, Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, install_grip_session, use_grip
from pyrolyze.api import mount, pyrolyze
from pyrolyze_tk.generated_library import TkinterUiLibrary as Tk
from pyrolyze_tk.native_host import mount_root

STATUS: Grip[str] = define_grip("TkWorker.Status", "Idle")


class LoaderModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.status_tap = create_atom_value_tap(STATUS, initial="Idle")
        self.grok.main_home_context.register_tap(self.status_tap)
        self.ui_calls: queue.SimpleQueue = queue.SimpleQueue()
        self.tk_root = None  # set by main() once the window exists

    def start_load(self) -> None:
        self.status_tap.set("Loading...")
        threading.Thread(target=self._load, daemon=True).start()

    def _load(self) -> None:
        time.sleep(0.2)  # slow work, off the UI thread
        result = "Loaded 42 rows"
        self.status_tap.set(result)  # GRIP taps are safe to set from any thread
        self.ui_calls.put(lambda: self._copy_to_clipboard(result))

    def _copy_to_clipboard(self, text: str) -> None:
        self.tk_root.clipboard_clear()
        self.tk_root.clipboard_append(text)

    def pump_ui_calls(self) -> None:
        """Runs queued callbacks on the Tk thread, then checks again in 50 ms."""
        while not self.ui_calls.empty():
            self.ui_calls.get()()
        self.tk_root.after(50, self.pump_ui_calls)

    def close(self) -> None:
        self.grok.close()


@pyrolyze
def loader(model: LoaderModel) -> None:
    status = use_grip(STATUS)
    with Tk.CTtkFrame(padding=12):
        with mount(Tk.mounts.pack(pady=4)):
            Tk.CTtkLabel(text=status)
            Tk.CTtkButton(text="Load", on_command=model.start_load)


def main() -> int:
    model = LoaderModel()
    root = mount_root(
        loader,
        model,
        title="Loader",
        configure_store=lambda store: install_grip_session(store, model.grok),
    )
    model.tk_root = root.host.root
    model.pump_ui_calls()
    try:
        return root.host.run()
    finally:
        root.close()
        model.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

!!! note "Workers update taps, not hooks"
    A worker thread can set a tap, as above. Do not reach for `use_state` or
    `use_effect` for this, or for anything else: we recommend keeping all
    state in GRIP. See
    [Why we recommend GRIP for all state](state.md#why-we-recommend-grip-for-all-state).

## Runtime modes

PyRolyze has two ways of applying a render to the native widgets. Your
components are the same in both; only speed and error handling differ.

- **Transactional Mode** is the default. Each update is prepared first and
  applied only if the render succeeds, so a failing render leaves the old UI
  in place.
- **Direct Mode** updates the widgets as each component renders. It is much
  faster for large trees and frequent updates, but it gives weaker guarantees
  when something fails. It is **provisional**: its behavior may change in a
  later release.

To try Direct Mode, set an environment variable before you start the app.

On macOS or Linux:

```sh
PYROLYZE_RUNTIME_MODE=direct python -m counter_qt
```

On Windows, in PowerShell:

```powershell
$env:PYROLYZE_RUNTIME_MODE = "direct"; python -m counter_qt
```

On Windows, in `cmd`:

```bat
set PYROLYZE_RUNTIME_MODE=direct
python -m counter_qt
```

Or choose it in code, in a small launcher:

```python
import pyrolyze

pyrolyze.configure_runtime(pyrolyze.DirectRuntimeMode())  # before anything mounts

from counter_qt import main

if __name__ == "__main__":
    raise SystemExit(main())
```

Save this as `run_direct.py` next to `counter_qt.py` and run it with
`python run_direct.py`. It runs as a plain script because it defines no
components itself.

The mode is chosen once per process, at the first mount (or the first
`configure_runtime` call). Choosing a different mode after that raises
`RuntimeError`, so call `configure_runtime` before anything mounts.
To make Direct or Transactional Mode your app's default while still letting
`PYROLYZE_RUNTIME_MODE` override it, or to add a `--runtime` flag, see
[Setting your app's default](../user/Runtime_Modes.md#setting-your-apps-default).
[Runtime Modes](../user/Runtime_Modes.md) has the full comparison.

## Next

[Testing your UI](testing.md)
