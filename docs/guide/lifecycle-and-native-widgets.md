# Lifecycle and native widgets

Most of the time you describe widgets and PyRolyze creates, updates and
removes them for you. Sometimes you need the real thing: the actual
`QLineEdit` or `ttk.Entry`, so you can call a method that has no prop, bind
an event, start a timer, or put a widget from another library on screen.

This page shows how to do that safely:

- run code when a widget appears or goes away (`on_mount`, `on_unmount`);
- run side effects that belong to a component, with cleanup (`use_effect`,
  `use_mount`, `use_unmount`);
- wrap a widget that PyRolyze knows nothing about;
- find widgets from outside the component tree.

!!! tip "Run the examples with `python -m`"
    Save each example under the file name given below it and run it with
    `python -m name` from the same folder, not `python name.py`. PyRolyze
    compiles a module when it is imported, and `python name.py` does not
    import your file. See [Installation](../getting-started/installation.md).

## Do something when a widget appears

Every `Qt.C...` and `Tk.C...` widget accepts an `on_mount` prop. PyRolyze calls it once,
with the native widget, right after it creates the widget.

Here a search box gets a `QCompleter` (there is no `completer=` prop) and the
keyboard focus:

```python
#@pyrolyze
from PySide6.QtWidgets import QCompleter, QLineEdit

from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root

CITIES = ["Amsterdam", "Berlin", "Lisbon", "Oslo", "Paris", "Sydney"]


def setup_search(edit: QLineEdit) -> None:
    # There is no completer= prop, so attach a QCompleter to the real widget.
    edit.setCompleter(QCompleter(CITIES, edit))
    edit.setFocus()


@pyrolyze
def city_search() -> None:
    with Qt.CQMainWindow(windowTitle="City search", minimumWidth=280):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                Qt.CQLineEdit(
                    placeholderText="Start typing a city...",
                    objectName="city",
                    on_mount=setup_search,
                )


def main() -> int:
    root = mount_root(city_search)
    try:
        return root.host.exec()
    finally:
        root.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

Save it as `city_search.py` and run it with `python -m city_search`.

What `on_mount` gives you:

- **The real widget.** In Qt you get the `QWidget` subclass (here a
  `QLineEdit`). In Tk you get the tkinter widget (a `ttk.Entry` subclass for
  `Tk.CTtkEntry`).
- **One call per widget.** It is not called again when the component
  re-renders and the same widget is updated. It runs again only if PyRolyze
  creates a new widget, for example after an `if` brings it back.
- **Children first.** When a container mounts, its children's `on_mount`
  handlers run before the container's own, so the container can see its
  finished contents.

!!! warning "Props you declare belong to PyRolyze"
    If you set something in `on_mount` that you also declare as a prop,
    PyRolyze wins the next time that prop's value changes. For example, a
    label declared with `f"n={n}"` that you change with `setText("patched")`
    in `on_mount` shows "patched" until `n` changes, then shows `n=1`.
    Use `on_mount` for things that have no prop, and change declared
    values through state.

## Clean up when a widget goes away

`on_unmount` is the mirror of `on_mount`. PyRolyze calls it with the native
widget just before it destroys the widget:

- when an `if` stops rendering it;
- when its item disappears from a `keyed(...)` loop;
- when you call `root.close()`.

The widget still exists when `on_unmount` runs, so you can read from it or
disconnect from it. Forget any reference you kept to it, because it is about
to be deleted. For a container, the container's `on_unmount` runs first,
then its children's.

You will see `on_unmount` used in [Wrap a third-party widget](#wrap-a-third-party-widget)
below.

## Bind a native event that has no prop

The Qt and Tk widget sets expose the most common events as `on_...` props (see
[Events and input](events-and-input.md)). For anything else, connect to the
widget yourself in `on_mount`.

Tk is the usual case, because its widgets only have `on_command` and
`on_key_release` events. This Tk app adds an item when you press Return in the entry:

```python
#@pyrolyze
from tkinter import ttk

from grip_core import Grip, Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, use_grip
from pyrolyze.api import mount, pyrolyze
from pyrolyze_tk.generated_library import TkinterUiLibrary as Tk
from pyrolyze_tk.native_host import mount_root


# The model is the same pattern as in the State page; the lifecycle part is
# bind_return in quick_add below.
class TodoGrips:
    ITEMS: Grip[tuple] = define_grip("Todo.Items", ())


class TodoModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.context = self.grok.main_presentation_context
        self.items_tap = create_atom_value_tap(TodoGrips.ITEMS, initial=())
        self.grok.main_home_context.register_tap(self.items_tap)

    def add(self, text: str) -> None:
        if text.strip():
            self.items_tap.update(lambda items: items + (text.strip(),))

    def close(self) -> None:
        self.grok.close()


@pyrolyze
def quick_add(model: TodoModel) -> None:
    items = use_grip(TodoGrips.ITEMS, model.context)

    def bind_return(entry: ttk.Entry) -> None:
        def submit(event) -> None:
            model.add(entry.get())
            entry.delete(0, "end")

        entry.bind("<Return>", submit)
        entry.focus_set()

    with Tk.CTtkFrame(padding=12):
        with mount(Tk.mounts.pack(fill="x", pady=4)):
            Tk.CTtkEntry(on_mount=bind_return)
            summary = f"{len(items)} item(s)"
            if items:
                summary += ": " + ", ".join(items)
            Tk.CTtkLabel(text=summary)


def main() -> int:
    model = TodoModel()
    root = mount_root(quick_add, model, title="Quick add")
    try:
        return root.host.run()
    finally:
        root.close()
        model.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

Save it as `tk_quick_add.py` and run it with `python -m tk_quick_add`. Type something and press Return.

Notes:

- The entry has no `text=` prop, so it is **uncontrolled**: the widget owns
  its text, and clearing it directly with `entry.delete(...)` is fine. If you
  declare `text=`, change the text through state instead (see
  [Events and input](events-and-input.md)).
- The list of items lives in GRIP, as in [State](state.md). The binding only
  calls a model method.
- In Qt, the same idea applies to signals that have no `on_` prop:
  `widget.someSignal.connect(...)` in `on_mount`.

## Side effects that belong to a component

Some work is not about one widget but about a component being on screen:
polling a server, running a timer, listening to something outside PyRolyze.
Use `use_effect` for that. The effect function runs after the component
renders. If it returns a function, PyRolyze calls that function to clean up.

This app refreshes once every half second, but only while "Live updates" is
ticked:

```python
#@pyrolyze
from PySide6.QtCore import QTimer

from grip_core import Grip, Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, use_grip
from pyrolyze.api import pyrolyze, use_effect, use_unmount
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root


# The model is the same pattern as in the State page; the lifecycle part is
# live_panel below.
class RefreshGrips:
    LIVE: Grip[bool] = define_grip("Refresh.Live", False)
    COUNT: Grip[int] = define_grip("Refresh.Count", 0)


class RefreshModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.context = self.grok.main_presentation_context
        self.live_tap = create_atom_value_tap(RefreshGrips.LIVE, initial=False)
        self.count_tap = create_atom_value_tap(RefreshGrips.COUNT, initial=0)
        self.grok.main_home_context.register_tap(self.live_tap)
        self.grok.main_home_context.register_tap(self.count_tap)

    def set_live(self, live: bool) -> None:
        self.live_tap.set(live)

    def refresh(self) -> None:
        # A real app would fetch fresh data here.
        self.count_tap.update(lambda n: n + 1)

    def close(self) -> None:
        self.grok.close()


@pyrolyze
def live_panel(model: RefreshModel, interval_ms: int) -> None:
    refreshes = use_grip(RefreshGrips.COUNT, model.context)

    def start_timer():
        timer = QTimer()
        timer.timeout.connect(model.refresh)
        timer.start(interval_ms)
        return timer.stop  # cleanup: runs when the panel goes away

    use_effect(start_timer, deps=(interval_ms,))
    use_unmount(lambda: print(f"Stopped at count {refreshes}"))
    Qt.CQLabel(f"Refreshed {refreshes} times", objectName="refresh:count")


@pyrolyze
def refresh_window(model: RefreshModel) -> None:
    live = use_grip(RefreshGrips.LIVE, model.context)
    with Qt.CQMainWindow(windowTitle="Auto refresh", minimumWidth=260):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                Qt.CQCheckBox("Live updates", checked=live, on_toggled=model.set_live)
                if live:
                    live_panel(model, 500)
                else:
                    Qt.CQLabel("Paused", objectName="refresh:paused")


def main() -> int:
    model = RefreshModel()
    root = mount_root(refresh_window, model)
    try:
        return root.host.exec()
    finally:
        root.close()
        model.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

Save it as `auto_refresh.py` and run it with `python -m auto_refresh`. Tick the box. The count goes up
twice a second. Untick it and the count stops, because the `if` removes
`live_panel`, and removing it runs the cleanup, `timer.stop`. The
`use_unmount` line also prints how many refreshes there were (see below).

The `deps=` argument says when the effect should run again:

| You write | The effect runs | The cleanup runs |
| --- | --- | --- |
| `use_effect(fn)` | after every render of the component | before each re-run, and on removal |
| `use_effect(fn, deps=())` | once, when the component first appears | on removal |
| `use_effect(fn, deps=(a, b))` | when it first appears, and again whenever `a` or `b` changes | before each re-run, and on removal |

In the example, `deps=(interval_ms,)` means that if the parent passed a
different interval, PyRolyze would stop the old timer (cleanup) and start a
new one with the new interval.

Two shortcuts:

- `use_mount(fn)` is the same as `use_effect(fn, deps=())`.
- `use_unmount(fn)` runs `fn` only when the component is removed. The latest
  `fn` you passed is the one that runs, so it sees current values.

`live_panel` above uses it:

```python
use_unmount(lambda: print(f"Stopped at count {refreshes}"))
```

When you untick the box, this prints the count at that moment, not the 0 it
had on the first render. Choose `use_unmount` for "do this once when I go
away" work that needs the latest values, such as saving a draft through a
model method. Choose an effect cleanup when the cleanup undoes what that
effect started, like `timer.stop` above.

All of these import from `pyrolyze.api`. Effects run on the UI thread, so it
is safe to create Qt or Tk objects in them, as the `QTimer` above does.

!!! tip "Effects or on_mount?"
    Use `on_mount` / `on_unmount` when the work needs a particular **widget**
    (attach a completer, bind an event). Use `use_effect` when the work
    belongs to the **component** being on screen (a timer, a subscription).
    For shared application data, you usually need neither: `use_grip`
    already subscribes when the component appears and unsubscribes when it
    goes away.

## When things run

Removal and shutdown always happen in this order:

1. effect cleanups and `use_unmount` callbacks;
2. `on_unmount`, container first, then its children;
3. the native widgets are destroyed.

When a component first appears, children's `on_mount` always runs before
their container's.

Do not rely on whether an effect runs before or after `on_mount` on the first
render. Write each one so it works either way. If both need to share
something, make each one cope with the other not having run yet. The next
example shows how.

`root.close()` runs every cleanup, `use_unmount` and `on_unmount` before it
returns. (The order can differ between PyRolyze's
[runtime modes](../user/Runtime_Modes.md), if you are curious.)

## Wrap a third-party widget

Say you have a widget class that has no `Qt.C...` component, from
another package or your own code. The simplest way to use it is to render an
empty `Qt.CQWidget` as a placeholder and put your widget inside it in
`on_mount`.

Here `Sparkline` stands in for that third-party widget. The `sparkline`
component wraps it so the rest of the app can treat it like any other
component that takes a value:

```python
#@pyrolyze
import math

from PySide6.QtCore import QPointF
from PySide6.QtGui import QPainter, QPolygonF
from PySide6.QtWidgets import QVBoxLayout, QWidget

from grip_core import Grip, Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, use_grip
from pyrolyze.api import pyrolyze, use_effect, use_memo
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root


# Sparkline stands in for the third-party widget. ChartModel is the same
# pattern as in the State page. The lifecycle part is the sparkline component.
class Sparkline(QWidget):
    """Stands in for a third-party widget that PyRolyze knows nothing about."""

    def __init__(self) -> None:
        super().__init__()
        self._values: tuple[float, ...] = ()
        self.setMinimumSize(240, 60)

    def set_values(self, values: tuple[float, ...]) -> None:
        self._values = values
        self.update()

    def values(self) -> tuple[float, ...]:
        return self._values

    def paintEvent(self, event) -> None:
        if len(self._values) < 2:
            return
        low, high = min(self._values), max(self._values)
        span = (high - low) or 1.0
        step = (self.width() - 1) / (len(self._values) - 1)
        height = self.height() - 1
        points = [
            QPointF(i * step, height - (v - low) * height / span)
            for i, v in enumerate(self._values)
        ]
        QPainter(self).drawPolyline(QPolygonF(points))


class ChartGrips:
    VALUES: Grip[tuple] = define_grip("Chart.Values", ())


class ChartModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.context = self.grok.main_presentation_context
        self.values_tap = create_atom_value_tap(ChartGrips.VALUES, initial=(0.0, 1.0))
        self.grok.main_home_context.register_tap(self.values_tap)

    def add_point(self) -> None:
        self.values_tap.update(lambda values: values + (math.sin(len(values)),))

    def close(self) -> None:
        self.grok.close()


@pyrolyze
def sparkline(values: tuple[float, ...]) -> None:
    holder = use_memo(dict, deps=())  # one dict for the component's lifetime

    def attach(host: QWidget) -> None:
        chart = Sparkline()
        chart.set_values(values)
        layout = QVBoxLayout(host)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(chart)
        holder["chart"] = chart

    def detach(host: QWidget) -> None:
        holder.pop("chart", None)

    def push_values() -> None:
        chart = holder.get("chart")
        if chart is not None:
            chart.set_values(values)

    use_effect(push_values, deps=(values,))
    Qt.CQWidget(objectName="sparkline:host", on_mount=attach, on_unmount=detach)


@pyrolyze
def chart_window(model: ChartModel) -> None:
    values = use_grip(ChartGrips.VALUES, model.context)
    with Qt.CQMainWindow(windowTitle="Sparkline"):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                Qt.CQLabel(f"{len(values)} points", objectName="chart:count")
                sparkline(values)
                Qt.CQPushButton("Add point", objectName="chart:add", on_clicked=model.add_point)


def main() -> int:
    model = ChartModel()
    root = mount_root(chart_window, model)
    try:
        return root.host.exec()
    finally:
        root.close()
        model.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

Save it as `sparkline_app.py` and run it with `python -m sparkline_app`. Click "Add point". The line grows,
and the same `Sparkline` object is updated each time; it is not rebuilt.

How the `sparkline` component works:

- **`use_memo(dict, deps=())`** gives the component one private dict for as
  long as it is on screen. PyRolyze has no `use_ref` hook, so a memoized
  dict is the simplest place to keep a reference to a native widget between
  renders. Use it for widget references only; application data still
  belongs in GRIP.
- **`attach` (on_mount)** creates the `Sparkline`, gives it the current
  values, puts it in the placeholder's layout and remembers it.
- **`push_values` (an effect with `deps=(values,)`)** sends new values to the
  widget whenever they change. It checks that the widget exists, because on
  the first render the effect can run before `on_mount` (see
  [When things run](#when-things-run)). That is also why `attach` sets the
  first values itself.
- **`detach` (on_unmount)** forgets the widget. Qt deletes it together with
  the placeholder, because it is a child of the placeholder.

The parent passes `values` like any other argument, and they come from GRIP.
Nothing outside `sparkline` knows that a hand-made widget is involved.

!!! note "A deeper integration"
    You can also teach the Qt backend about a new widget class, so it gets
    its own `C...` component with props and events. That takes a widget
    spec and a custom host passed to `mount_root(..., host=...)`. See
    [Building a UI library](../user/Building_A_UI_Library.md). The wrapper
    above is enough for most apps.

## Reach widgets from outside the tree

Outside your components you can still get at widgets:

- `root.widget` is the root native widget returned by `mount_root`: the
  `QMainWindow` for a `CQMainWindow` root, or the top frame in Tk.
- In Qt, give a widget an `objectName=` and look it up with `findChild`.
  This script mounts the city search example from the top of the page,
  finds its line edit by name and checks the completer:

  ```python
  from PySide6.QtWidgets import QLineEdit

  from city_search import city_search
  from pyrolyze_qt6.native_host import mount_root

  root = mount_root(city_search)
  edit = root.widget.findChild(QLineEdit, "city")
  print(edit.completer().model().rowCount())  # 6
  root.close()
  ```

  Save it as `find_city.py` next to `city_search.py` and run
  `python -m find_city`. It closes straight away, because it never starts the
  event loop.

- In Tk there is no `objectName`. Walk `root.widget.winfo_children()`, or
  keep the widget you get in `on_mount`.

This is mostly useful in tests; see [Testing](testing.md).

## Rules of thumb

- Reach for `on_mount` only when there is no prop or `on_` event for what
  you need.
- Do not delete, re-parent or re-layout widgets that PyRolyze created. It
  owns them. Add your own widgets inside them instead, as `sparkline` does.
- Do not keep a widget after its `on_unmount` has run.
- Every effect that starts something (a timer, a thread, a subscription)
  should return a cleanup that stops it.
- Keep application data in GRIP. Handlers, effects and `on_mount` code
  should call model methods rather than hold data of their own.

For the full details behind this page, see
[Hooks and state](../user/Hooks_And_State.md) and
[Native UI and UIElement](../user/Native_UI_And_UIElement.md).

---

**Next:** [Backends: Qt and Tk](backends.md)
