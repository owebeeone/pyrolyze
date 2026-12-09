# Lifecycle and native widgets

Most of the time you describe widgets and PyRolyze creates, updates and
removes them for you. Sometimes you need the real thing: the actual
`QLineEdit` or `ttk.Entry`, so you can call a method that has no prop, bind
an event, or put a widget from another library on screen.

This page shows how to do that safely:

- run code when a widget appears or goes away (`on_mount`, `on_unmount`);
- run timers, subscriptions and background loading in GRIP taps, so they
  start when the screen needs them and stop when it doesn't;
- wrap a widget that PyRolyze knows nothing about;
- find widgets from outside the component tree.

The split is simple. `on_mount` and `on_unmount` are for the **native
widget**: things you can only do with the real `QWidget` or Tk widget in
your hand. Everything that holds state or runs over time belongs in a
**GRIP tap**, not in your components. See
[Why we recommend GRIP for all state](state.md#why-we-recommend-grip-for-all-state).

You may meet `use_effect`, `use_mount` and `use_unmount` in existing code.
We don't recommend them. The last section,
[Not recommended](#not-recommended-use_effect-use_mount-use_unmount),
explains what they do and what to use instead.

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

## Timers, polling and subscriptions: put them in a tap

Some work is not about one widget but about something running while part
of the screen is visible: polling a server, running a timer, listening to
something outside PyRolyze. Put that work in a GRIP **async stream tap**,
not in a component.

The tap starts your code when the first component reads one of its grips,
and stops it when the last one goes away. Your components only read the
grip. They don't start or stop anything, and they don't hold anything.

This app refreshes twice a second while **Live updates** is ticked, or ten
times a second if **Fast** is ticked too:

```python
#@pyrolyze
import asyncio

from grip_core import Grip, Grok, create_async_stream_multi_tap, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, install_grip_session, use_grip
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root

LIVE: Grip[bool] = define_grip("Refresh.Live", False)
FAST: Grip[bool] = define_grip("Refresh.Fast", False)
REFRESHES: Grip[int] = define_grip("Refresh.Count", 0)


async def refresh_while_shown(params, cancel_event: asyncio.Event):
    interval = 0.1 if params.home_params[FAST] else 0.5
    print(f"refreshing every {interval} s")
    count = 0
    try:
        while not cancel_event.is_set():
            await asyncio.sleep(interval)
            count += 1  # a real app would fetch fresh data here
            yield count
    finally:
        print(f"stopped after {count} refreshes")  # your cleanup goes here


class RefreshModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        home = self.grok.main_home_context
        self.live_tap = create_atom_value_tap(LIVE, initial=False)
        self.fast_tap = create_atom_value_tap(FAST, initial=False)
        home.register_tap(self.live_tap)
        home.register_tap(self.fast_tap)
        home.register_tap(
            create_async_stream_multi_tap(
                provides=[REFRESHES],
                home_param_grips=[FAST],
                # A new key starts a new stream, so changing FAST restarts it.
                request_key_of=lambda params: f"fast={params.home_params[FAST]}",
                subscribe=refresh_while_shown,
                map_event=lambda params, count: {REFRESHES: count},
                cleanup_delay_ms=0,  # stop as soon as nobody reads REFRESHES
            )
        )

    def set_live(self, live: bool) -> None:
        self.live_tap.set(live)

    def set_fast(self, fast: bool) -> None:
        self.fast_tap.set(fast)

    def close(self) -> None:
        self.grok.close()


@pyrolyze
def live_panel() -> None:
    refreshes = use_grip(REFRESHES)
    Qt.CQLabel(f"Refreshed {refreshes} times", objectName="refresh:count")


@pyrolyze
def refresh_window(model: RefreshModel) -> None:
    live = use_grip(LIVE)
    fast = use_grip(FAST)
    with Qt.CQMainWindow(windowTitle="Auto refresh", minimumWidth=260):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                Qt.CQCheckBox("Live updates", checked=live, on_toggled=model.set_live)
                Qt.CQCheckBox("Fast", checked=fast, on_toggled=model.set_fast)
                if live:
                    live_panel()
                else:
                    Qt.CQLabel("Paused", objectName="refresh:paused")


def main() -> int:
    model = RefreshModel()
    root = mount_root(
        refresh_window,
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

Save it as `auto_refresh.py` and run it with `python -m auto_refresh`. Tick
**Live updates**. The console prints `refreshing every 0.5 s` and the count
goes up twice a second. Tick **Fast**: the console prints
`stopped after ... refreshes`, then `refreshing every 0.1 s`, and the count
starts over, faster. Untick **Live updates**: the `if` removes `live_panel`,
nothing reads `REFRESHES` any more, and the console prints
`stopped after ... refreshes`.

How it fits together:

- **`refresh_while_shown`** is an async generator. Each value it yields is
  one refresh. The `finally` block is your cleanup. It runs when the last
  reader goes away and when the Grok closes.
- **`request_key_of`** names the stream. When the key changes, GRIP stops
  the old stream and starts a new one. Here the key includes `FAST`, so
  changing the speed restarts the timer with the new interval.
- **`home_param_grips=[FAST]`** makes `FAST` available as
  `params.home_params[FAST]`, and tells the tap to look again when it
  changes.
- **`live_panel`** only reads `REFRESHES`. It does not know a timer exists.
  You could show the same count in a status bar or a second window, and
  they would share the one stream.
- The generator runs on GRIP's background loop. `use_grip` brings each
  value to the UI thread for you, so don't touch Qt or Tk widgets from
  inside the generator.

The same tap works for any source that delivers values over time: a socket,
a file watcher, a message queue. To load data once, or again when a
parameter changes, use an async tap instead. See
[Loading data in the background](state.md#loading-data-in-the-background)
and [Timers and subscriptions with cleanup](state.md#timers-and-subscriptions-with-cleanup).

!!! tip "`on_mount` or a tap?"
    Use `on_mount` / `on_unmount` when the work needs a particular **widget**
    (attach a completer, bind an event). Put everything else in a **tap**:
    values, timers, subscriptions, data loading. `use_grip` already
    subscribes when a component appears and unsubscribes when it goes away,
    so the tap knows when its work is needed.

## When things run

When a component first appears, children's `on_mount` always runs before
their container's.

Removal and shutdown always happen in this order:

1. `on_unmount`, container first, then its children;
2. the native widgets are destroyed.

`root.close()` runs every `on_unmount` before it returns. (The order can
differ between PyRolyze's [runtime modes](../user/Runtime_Modes.md), if you
are curious.)

A tap's work follows its readers, not the widgets. When the last component
that reads a stream tap's grip goes away, the stream stops after
`cleanup_delay_ms` (1000 ms by default; the example above uses 0). Closing
the Grok with `grok.close()` stops every stream that is still running.

## Wrap a third-party widget

Say you have a widget class that has no `Qt.C...` component, from
another package or your own code. The simplest way to use it is to render an
empty `Qt.CQWidget` as a placeholder and put your widget inside it in
`on_mount`.

Here `Sparkline` stands in for that third-party widget. The `sparkline`
component wraps it, and the widget takes its values straight from a grip:

```python
#@pyrolyze
import math

from PySide6.QtCore import QObject, QPointF, Signal
from PySide6.QtGui import QPainter, QPolygonF
from PySide6.QtWidgets import QVBoxLayout, QWidget

from grip_core import Grip, Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, install_grip_session, use_grip
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root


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


class GripFeed(QObject):
    """Sends each new value of a grip to a widget method, on the UI thread."""

    arrived = Signal(object)

    def __init__(self, drip, method, parent: QObject) -> None:
        super().__init__(parent)
        # GRIP can report changes from its own thread. A Qt signal hands
        # them to the widget on the UI thread.
        self.arrived.connect(method)
        self._unsubscribe = drip.subscribe(self.arrived.emit)

    def stop(self) -> None:
        self._unsubscribe()


VALUES: Grip[tuple] = define_grip("Chart.Values", ())


class ChartModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.values_tap = create_atom_value_tap(VALUES, initial=(0.0, 1.0))
        self.grok.main_home_context.register_tap(self.values_tap)

    def add_point(self) -> None:
        self.values_tap.update(lambda values: values + (math.sin(len(values)),))

    def close(self) -> None:
        self.grok.close()


@pyrolyze
def sparkline(model: ChartModel, grip: Grip[tuple]) -> None:
    def attach(host: QWidget) -> None:
        chart = Sparkline()
        layout = QVBoxLayout(host)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(chart)
        GripFeed(model.grok.query(grip), chart.set_values, parent=chart)

    def detach(host: QWidget) -> None:
        host.findChild(GripFeed).stop()

    Qt.CQWidget(objectName="sparkline:host", on_mount=attach, on_unmount=detach)


@pyrolyze
def chart_window(model: ChartModel) -> None:
    values = use_grip(VALUES)
    with Qt.CQMainWindow(windowTitle="Sparkline"):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                Qt.CQLabel(f"{len(values)} points", objectName="chart:count")
                sparkline(model, VALUES)
                Qt.CQPushButton("Add point", objectName="chart:add", on_clicked=model.add_point)


def main() -> int:
    model = ChartModel()
    root = mount_root(
        chart_window,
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

Save it as `sparkline_app.py` and run it with `python -m sparkline_app`. Click
"Add point". The line grows, and the same `Sparkline` object is updated each
time; it is not rebuilt.

How the `sparkline` component works:

- **`attach` (on_mount)** creates the `Sparkline`, puts it in the
  placeholder's layout, and connects it to the grip with a `GripFeed`.
- **`GripFeed`** asks GRIP for the grip's live value with
  `model.grok.query(grip)` and subscribes to it. The subscription calls
  `chart.set_values` once straight away with the current value, then again
  each time the value changes. GRIP can report a change from its own
  background thread, so the feed sends the value through a Qt signal, which
  delivers it on the UI thread. The feed is a child of the chart, so Qt
  deletes it with the chart.
- **`detach` (on_unmount)** finds the feed and stops the subscription.
  The chart is a child of the placeholder, so Qt deletes it together with
  the placeholder.

The component holds no data of its own. The values live in a tap, and the
widget follows the grip directly, so `sparkline` never re-renders when a
point is added. Any other part of the app can read or change `VALUES` too:
here the label above the chart reads the same grip. Nothing outside
`sparkline` knows that a hand-made widget is involved.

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
- Do not keep a widget after its `on_unmount` has run. If `on_mount`
  subscribed the widget to something, stop that subscription in
  `on_unmount`.
- Put all state in GRIP taps, including timers, subscriptions and data
  loading. Don't use `use_state` or `use_effect`.
- Handlers and `on_mount` code call model methods or tap setters. They
  don't hold data of their own.
- Anything a tap starts (a timer, a stream, a connection) stops in the
  `finally` block of its generator.

## Not recommended: `use_effect`, `use_mount`, `use_unmount`

PyRolyze still has these hooks, and you may find them in existing code. We
don't recommend them, for the reasons in
[Why we recommend GRIP for all state](state.md#why-we-recommend-grip-for-all-state):
work started inside a component is tied to that component, no other view
can share it, and you can't swap it for mock data. This section tells you
what they do, so you can read that code and move it to GRIP.

All three import from `pyrolyze.api` and run on the UI thread.

### `use_effect`

`use_effect(fn, deps=...)` runs `fn` after the component renders. If `fn`
returns a function, PyRolyze calls it to clean up. `deps=` says when `fn`
runs again:

| Code you may see | `fn` runs | The cleanup runs |
| --- | --- | --- |
| `use_effect(fn)` | after every render of the component | before each re-run, and on removal |
| `use_effect(fn, deps=())` | once, when the component first appears | on removal |
| `use_effect(fn, deps=(a, b))` | when it first appears, and again whenever `a` or `b` changes | before each re-run, and on removal |

A typical use is a timer that a component starts and stops. In existing code
it looks like this fragment:

```python
def start_timer():
    timer = QTimer()
    timer.timeout.connect(model.refresh)
    timer.start(interval_ms)
    return timer.stop  # cleanup

use_effect(start_timer, deps=(interval_ms,))
```

**Use instead:**

- For a timer, a poll or a subscription: an async stream tap, as in
  [Timers, polling and subscriptions](#timers-polling-and-subscriptions-put-them-in-a-tap).
  The cleanup goes in the generator's `finally` block. What was in `deps=`
  goes into `request_key_of`, read from home or destination param grips.
- For loading data: an async tap (`create_async_tap`). See
  [Loading data in the background](state.md#loading-data-in-the-background).
- For a value computed from other values: a function tap. See
  [Derived values](state.md#derived-values).
- For pushing values into a native widget: subscribe the widget to the grip
  in `on_mount`, as in [Wrap a third-party widget](#wrap-a-third-party-widget).

### `use_mount`

`use_mount(fn)` is the same as `use_effect(fn, deps=())`: it runs `fn` once,
when the component first appears, and calls the function `fn` returns, if
any, when the component goes away.

**Use instead:** `on_mount` if the work needs a widget. Otherwise a tap: an
async tap to load something once, or a stream tap to start something that
runs until nobody needs it.

### `use_unmount`

`use_unmount(fn)` runs `fn` only when the component is removed. The latest
`fn` you passed is the one that runs, so it sees current values. Existing
code uses it for "do this once when I go away" work, such as saving a draft.

**Use instead:** keep the draft (or whatever needs saving) in a tap while the
user edits it, so it is never only inside a component. Save it from a model
method, for example when the user closes the window or presses a button.
Cleanup for something running in the background goes in the `finally` block
of a stream tap's generator. If the work needs the widget itself, use
`on_unmount`.

On removal and shutdown, effect cleanups and `use_unmount` callbacks run
before `on_unmount`. On the first render, do not rely on whether an effect
runs before or after `on_mount`.

For the full details behind this page, see
[Hooks and state](../user/Hooks_And_State.md) and
[Native UI and UIElement](../user/Native_UI_And_UIElement.md).

---

**Next:** [Backends: Qt and Tk](backends.md)
