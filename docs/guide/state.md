# State with GRIP

Your app has data: a count, a user name, the selected city, a forecast loaded
from the network. In PyRolyze you keep that data in **GRIP**, a small library
of named, shared values. Components read those values. When a value changes,
every component that reads it redraws.

This page shows you how to:

- define a value and give it a starting point,
- read it in a component,
- change it from a button or a text field,
- compute one value from another,
- give two parts of the window their own independent copies,
- load data in the background.

You need the `grip-pyrolyze` package. It brings in `grip-core-py`, which you
import as `grip_core`. See [Installation](../getting-started/installation.md).

## A counter that keeps its state in GRIP

Save this as `counter_app.py`:

```python
#@pyrolyze
from grip_core import Grip, Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, install_grip_session, use_grip
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root

# 1. A grip names a value and gives it a type and a default.
COUNT: Grip[int] = define_grip("Counter.Count", 0)


# 2. A model owns the state. Taps hold the values; methods change them.
class CounterModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.count_tap = create_atom_value_tap(COUNT, initial=0)
        self.grok.main_home_context.register_tap(self.count_tap)

    def increment(self) -> None:
        self.count_tap.update(lambda n: n + 1)

    def reset(self) -> None:
        self.count_tap.set(0)

    def close(self) -> None:
        self.grok.close()


# 3. A component reads grips and calls model methods.
@pyrolyze
def counter(model: CounterModel) -> None:
    count = use_grip(COUNT)
    with Qt.CQMainWindow(windowTitle="GRIP counter", minimumWidth=260):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                Qt.CQLabel(f"Count: {count}", objectName="count_label")
                Qt.CQPushButton("+1", objectName="inc", on_clicked=model.increment)
                Qt.CQPushButton("Reset", objectName="reset", on_clicked=model.reset)


# 4. Wire the model into the app when you mount it.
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

Run it from the folder that holds the file:

```bash
python -m counter_app
```

Click **+1** and the label counts up. Click **Reset** and it goes back to 0.

Every Qt example on this page ends with a `main()` like this one: create the
model, mount with `install_grip_session`, run, then close. Only the grips, the
model and the component change, so focus on those parts.

!!! note "Use `python -m`, not `python counter_app.py`"
    PyRolyze compiles a module when it is *imported*. `python -m counter_app`
    imports it; `python counter_app.py` does not, and you get a
    `PyrolyzeNotCompiledError`. See [Your first app](../getting-started/first-app.md).

!!! tip "Learn GRIP once, use it on the web too"
    GRIP also has a TypeScript version with React and Vue bindings:
    [`@owebeeone/grip-core`](https://github.com/owebeeone/grip-core),
    [`@owebeeone/grip-react`](https://github.com/owebeeone/grip-react) and
    [`@owebeeone/grip-vue`](https://github.com/owebeeone/grip-vue) on npm.
    Grips, taps, contexts and drips work almost the same way there, with
    JavaScript naming (`useGrip`, `createAtomValueTap`). What you learn here
    carries over to a React or Vue front end, and the reverse.

## The four pieces

GRIP has four ideas. The counter uses all of them.

```mermaid
flowchart LR
    button["Button click"] --> model["Model method<br/>increment()"]
    model --> tap["Tap<br/>holds COUNT"]
    tap --> ctx["Context<br/>where COUNT is provided"]
    ctx --> comp["Component<br/>count = use_grip(COUNT)"]
    comp --> label["Label redraws"]
```

| Piece | What it is | In the counter |
| --- | --- | --- |
| **Grip** | A name, a type and a default for one value. | `COUNT = define_grip("Counter.Count", 0)` |
| **Tap** | Something that provides a value for a grip. | `create_atom_value_tap(COUNT, initial=0)` |
| **Context** | A place where taps are registered. Components look values up from a context. | Taps go in `model.grok.main_home_context`; components read from `model.grok.main_presentation_context`. |
| **Grok** | The engine that owns the contexts and delivers changes. | `Grok(GRIP_DEFAULT_REGISTRY)` |

A component never holds the count itself. It asks for `COUNT`, and GRIP
finds the nearest tap that provides it.

A Grok starts with two contexts:

- `main_home_context` is where you register app-wide taps.
- `main_presentation_context` is its child. Components read from it by
  default.

Because the presentation context is a child of home, components see every tap
you register in home. You only need the presentation context when you want to
give part of the window its own values (see
[Independent copies](#independent-copies-for-parts-of-the-window)).

### 1. Define grips once

```python
COUNT: Grip[int] = define_grip("Counter.Count", 0)
```

- The first argument is a unique name. A dotted prefix such as `Counter.`
  keeps names from clashing.
- The second argument is the default. A component sees the default until a tap
  provides a value.
- If a value can be "not there yet", give a type instead of a default:
  `define_grip("Weather.Forecast", value_type=str)`. Its default is `None`.

Define each grip once, at the top level of a module, after the imports.
Defining the same name twice raises `DuplicateGrip`.

### 2. Hold values in taps

An **atom tap** is a box you can set:

```python
self.count_tap = create_atom_value_tap(COUNT, initial=0)
self.grok.main_home_context.register_tap(self.count_tap)
```

You change it with `set` (replace the value) or `update` (compute a new value
from the current one), and read it with `get`:

```python
def increment(self) -> None:
    self.count_tap.update(lambda n: n + 1)

def reset(self) -> None:
    self.count_tap.set(0)
```

Put taps on a **model** class, as the counter does. The model creates the
`Grok`, registers the taps, and offers methods such as `increment()` and
`reset()`. Your components stay simple: they read grips and call model
methods. The model is also easy to use from tests and scripts, because it is
plain Python.

!!! warning "Don't change taps while drawing"
    Create taps in the model, and change them in event handlers or background
    work, not in the body of a component. Setting a tap there does not break
    anything immediately, because PyRolyze queues the change notification
    instead of acting on it at once. But the body runs again every time the
    component redraws, so:

    - If the new value depends on something the component read, the change
      redraws the component, which sets the tap again, and so on forever. The
      UI stops responding.
    - Components that already drew in this pass show the old value first, then
      draw a second time with the new one.

    To compute one value from others, use a [function tap](#derived-values)
    instead; it updates only when its inputs change.

### 3. Read values with `use_grip`

```python
count = use_grip(COUNT)
```

`use_grip` returns the current value and subscribes the component to it.
When the value changes, the component draws again with the new value.

!!! warning "`use_grip` must be on the right of an assignment"
    Write `count = use_grip(COUNT)` and then use `count`. Calling it inside a
    larger expression, such as `f"{use_grip(COUNT)}"`, does not subscribe the
    component: you get an error or a strange object instead of the value.

### 4. Wire the model in when you mount

```python
root = mount_root(
    counter,
    model,
    configure_store=lambda store: install_grip_session(store, model.grok),
)
```

`install_grip_session` tells the app which `Grok` to use. After that,
`use_grip(COUNT)` with no other argument looks the value up in the Grok's
`main_presentation_context`, and from there in `main_home_context`. If you forget this step, mounting fails with
`grip-pyrolyze session is not installed; call install_grip_session(store, grok) before rendering`.

You can also name the context yourself: `use_grip(COUNT, some_context)`. That
form does not need a session.

When the app ends, close the root first, then the model. `grok.close()`
detaches all taps.

## Text fields and other inputs

A text field shows a value from GRIP and writes edits back to it. This example
also computes a greeting from the name. Save it as `greeter_app.py` and run
`python -m greeter_app`:

```python
#@pyrolyze
from grip_core import Grip, Grok, create_atom_value_tap, create_function_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, install_grip_session, use_grip
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root

NAME: Grip[str] = define_grip("Greeter.Name", "")
GREETING: Grip[str] = define_grip("Greeter.Greeting", "")


def make_greeting(args) -> dict:
    name = args.get_home_param(NAME).strip()
    return {GREETING: f"Hello, {name}!" if name else "Type your name"}


class GreeterModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        home = self.grok.main_home_context
        self.name_tap = create_atom_value_tap(NAME, initial="Ada")
        home.register_tap(self.name_tap)
        home.register_tap(
            create_function_tap(
                provides=[GREETING],
                home_param_grips=[NAME],
                compute=make_greeting,
            )
        )

    def set_name(self, text: str) -> None:
        self.name_tap.set(text)

    def clear(self) -> None:
        self.name_tap.set("")

    def close(self) -> None:
        self.grok.close()


@pyrolyze
def greeter(model: GreeterModel) -> None:
    name = use_grip(NAME)
    greeting = use_grip(GREETING)
    with Qt.CQMainWindow(windowTitle="Greeter", minimumWidth=300):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                Qt.CQLineEdit(text=name, on_textEdited=model.set_name, objectName="name")
                Qt.CQLabel(greeting, objectName="greeting")
                Qt.CQPushButton("Clear", on_clicked=model.clear, objectName="clear")


def main() -> int:
    model = GreeterModel()
    root = mount_root(
        greeter,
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

The line edit is **controlled**: `text=name` means "this field shows the value
of `NAME`". Each edit calls `model.set_name`, which stores the new text in the
tap, so the field and the grip agree. The cursor stays where you are typing.
**Clear** sets the tap to `""`, and the field empties.

!!! tip "Always feed a controlled value back"
    If you pass `text=`, `value=` or `checked=`, the handler must store the
    new value. If it doesn't, the widget snaps back to the declared value and
    looks locked. If you don't want PyRolyze to control the field at all,
    leave the prop out. See [Events and input](events-and-input.md).

## Derived values

`GREETING` above is not set by anyone. A **function tap** computes it from
`NAME`:

```python
create_function_tap(
    provides=[GREETING],
    home_param_grips=[NAME],
    compute=make_greeting,
)
```

- `provides` lists the grips this tap outputs.
- `home_param_grips` lists the grips it reads. Read them in `compute` with
  `args.get_home_param(NAME)`.
- `compute` returns a dict from grip to value.

Whenever `NAME` changes, GRIP calls `compute` again, and components reading
`GREETING` redraw. Keep `compute` quick and free of side effects.

Derived values can arrive a moment after their inputs change. Don't rely on
reading `GREETING` right after setting `NAME`; let the component redraw.

## Independent copies for parts of the window

Contexts form a tree. When a component asks for a grip, GRIP looks in the
component's context first, then its parent, and so on up the tree. **The
nearest provider wins.**

Remember the two starting contexts: you register app-wide taps in
`main_home_context`, and components read from its child,
`main_presentation_context`. To give part of the window its own values, create
a child context under `main_presentation_context` and register taps there.

That lets you give two panes their own value under the same grip. Save this as
`panes_app.py` and run `python -m panes_app`:

```python
#@pyrolyze
from functools import partial

from grip_core import Grip, GripContext, Grok, create_atom_value_tap
from grip_pyrolyze import (
    GRIP_DEFAULT_REGISTRY,
    define_grip,
    install_grip_session,
    push_grip_context,
    use_grip,
)
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root

COUNT: Grip[int] = define_grip("Panes.Count", 0)


class PanesModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        main = self.grok.main_presentation_context
        # A shared count for anyone who has no closer provider.
        self.shared_tap = create_atom_value_tap(COUNT, initial=100)
        self.grok.main_home_context.register_tap(self.shared_tap)
        # Each pane gets its own context with its own count.
        self.pane_contexts: dict[str, GripContext] = {}
        self.pane_taps = {}
        for name in ("left", "right"):
            ctx = main.get_or_create_child_context(name)
            tap = create_atom_value_tap(COUNT, initial=0)
            ctx.register_tap(tap)
            self.pane_contexts[name] = ctx  # keep a reference: see the note below
            self.pane_taps[name] = tap

    def increment(self, pane: str) -> None:
        self.pane_taps[pane].update(lambda n: n + 1)

    def close(self) -> None:
        self.grok.close()


@pyrolyze
def counter_pane(model: PanesModel, name: str) -> None:
    count = use_grip(COUNT)  # resolved in this pane's context
    with Qt.CQGroupBox(name):
        with Qt.CQVBoxLayout():
            Qt.CQLabel(f"Count: {count}", objectName=f"{name}:label")
            Qt.CQPushButton(
                "+1",
                objectName=f"{name}:inc",
                on_clicked=partial(model.increment, name),
            )


@pyrolyze
def panes(model: PanesModel) -> None:
    shared = use_grip(COUNT)  # resolved in the main context
    with Qt.CQMainWindow(windowTitle="Two panes"):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                Qt.CQLabel(f"Shared: {shared}", objectName="shared:label")
                with Qt.CQWidget():
                    with Qt.CQHBoxLayout():
                        push_grip_context("left", counter_pane, model=model, name="left")
                        push_grip_context("right", counter_pane, model=model, name="right")


def main() -> int:
    model = PanesModel()
    root = mount_root(
        panes,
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

The window shows `Shared: 100` and two panes at `Count: 0`. Clicking **+1** in
the right pane changes only the right pane.

```mermaid
flowchart TD
    home["main_home_context<br/>COUNT = 100"] --> main["main_presentation_context<br/>(no COUNT of its own)"]
    main --> left["Context 'left'<br/>COUNT = 0"]
    main --> right["Context 'right'<br/>COUNT = 0"]
    main -.reads.-> shared["Label 'Shared: 100'"]
    left -.reads.-> lp["Left pane"]
    right -.reads.-> rp["Right pane"]
```

How it works:

- The model registers the shared tap in `main_home_context`, as in the
  counter.
- It creates a named child context for each pane under
  `main_presentation_context` with `main.get_or_create_child_context(name)`,
  and registers the pane's own tap there.
- The `panes` component reads from `main_presentation_context`. That context
  has no `COUNT` of its own, so the lookup goes up to home and finds 100.
- In the component tree, `push_grip_context("left", counter_pane, ...)` draws
  `counter_pane` with the `"left"` child as its context. It is the same
  context object the model created, because the name matches.
- Inside `counter_pane`, `use_grip(COUNT)` finds the pane's own tap first.
- A pushed context with no tap of its own falls back to its parent. A third
  pane pushed as `"middle"` with no tap would show 100.
- Pass the component's arguments to `push_grip_context` as keyword arguments.

!!! note "Keep a reference to the contexts you create"
    GRIP holds named child contexts weakly. If nothing else refers to one, it
    can be garbage-collected, and the next lookup creates a fresh, empty one.
    The model above keeps them in `self.pane_contexts`.

Inside a component you can also reach contexts directly:
`use_grip_child_context("name")` returns a named child of the current context,
and `use_grip_app_context()` returns the current context itself.

## Loading data in the background

An **async tap** runs an `async` function to fetch a value, and provides the
result when it arrives. Save this as `weather_app.py` and run
`python -m weather_app`:

```python
#@pyrolyze
import asyncio

from grip_core import Grip, Grok, create_async_tap, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, install_grip_session, use_grip
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root

CITIES = ("Sydney", "Paris", "Oslo")
CITY: Grip[str] = define_grip("Weather.City", "Sydney")
FORECAST: Grip[str] = define_grip("Weather.Forecast", value_type=str)  # None until loaded

FAKE_TEMPERATURES = {"Sydney": 22, "Paris": 9, "Oslo": -3}


async def fetch_forecast(params) -> dict:
    city = params.destination_params[CITY]
    await asyncio.sleep(0.5)  # stands in for a real network call
    return {FORECAST: f"{city}: {FAKE_TEMPERATURES[city]} °C"}


class WeatherModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        home = self.grok.main_home_context
        self.city_tap = create_atom_value_tap(CITY, initial="Sydney")
        home.register_tap(self.city_tap)
        home.register_tap(
            create_async_tap(
                provides=[FORECAST],
                destination_param_grips=[CITY],
                fetcher=fetch_forecast,
            )
        )

    def choose_city(self, city: str) -> None:
        self.city_tap.set(city)

    def close(self) -> None:
        self.grok.close()


@pyrolyze
def weather(model: WeatherModel) -> None:
    city = use_grip(CITY)
    forecast = use_grip(FORECAST)
    with Qt.CQMainWindow(windowTitle="Weather", minimumWidth=260):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                Qt.CQComboBox(
                    items=CITIES,
                    currentText=city,
                    on_currentTextChanged=model.choose_city,
                    objectName="city",
                )
                Qt.CQLabel(forecast or "Loading...", objectName="forecast")


def main() -> int:
    model = WeatherModel()
    root = mount_root(
        weather,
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

The window first shows `Loading...`, then `Sydney: 22 °C`. Pick **Oslo** and
it shows `Loading...` again, then `Oslo: -3 °C`.

- `fetcher` is your `async` function. It receives the parameters and returns a
  dict from grip to value, like a function tap's `compute`.
- `destination_param_grips=[CITY]` lists the grips the fetch depends on.
  Read them in the fetcher with `params.destination_params[CITY]`.
- Requests with the same parameters are shared. If two parts of the window
  ask for Paris at once, the fetcher runs once.
- Until the first result arrives, the grip has its default. Here that is
  `None`, which the component shows as `Loading...`.

### Home params and destination params

Taps that compute values can read their inputs in two ways. Pick the one that
matches who should decide the input:

| Kind | Where the value is read | Use it when | Read it with |
| --- | --- | --- | --- |
| `home_param_grips` | The context where the tap is registered. Everyone gets the same input. | The input is app-wide, such as the user name in the greeter. | `args.get_home_param(NAME)` in a function tap, `params.home_params[NAME]` in a fetcher |
| `destination_param_grips` | The context of the component that is asking. Each asker can see a different input. | Parts of the window may differ, such as one city per pane. | `params.destination_params[CITY]` in a fetcher |

In the weather app there is only one city, so both kinds would work. With
`destination_param_grips`, the same single tap can also serve the panes layout
above: give each pane its own `CITY` tap, and each pane gets its own forecast.

### More async tap options

`create_async_tap` takes more keyword arguments. The most useful are:

| Option | Meaning |
| --- | --- |
| `cache_ttl_ms=60_000` | Reuse a result for this many milliseconds instead of fetching again. `0` (the default) turns caching off. |
| `deadline_ms=5_000` | Give up on a fetch that takes longer than this many milliseconds. |
| `retry=RetryConfig(max_retries=3)` | Retry a failed fetch, waiting longer each time. Import `RetryConfig` from `grip_core`. |
| `keep_stale_data_on_transition=True` | Keep showing the old result while a new one loads, instead of going back to the default. |

## Threads: update from anywhere

You can call `tap.set(...)` or `tap.update(...)` from any thread. GRIP
delivers the change, and PyRolyze redraws on the UI thread. You don't need to
post anything to the UI thread yourself.

This app counts up from a worker thread. Save it as `ticker_app.py` and run
`python -m ticker_app`:

```python
#@pyrolyze
import threading

from grip_core import Grip, Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, install_grip_session, use_grip
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root

TICKS: Grip[int] = define_grip("Ticker.Ticks", 0)


class TickerModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.ticks_tap = create_atom_value_tap(TICKS, initial=0)
        self.grok.main_home_context.register_tap(self.ticks_tap)
        self._stop = threading.Event()
        self._worker = threading.Thread(target=self._run, daemon=True)

    def start(self) -> None:
        self._worker.start()

    def _run(self) -> None:
        # Runs on a background thread. Setting a tap here is safe.
        while not self._stop.wait(0.2):
            self.ticks_tap.update(lambda n: n + 1)

    def close(self) -> None:
        self._stop.set()
        self._worker.join()
        self.grok.close()


@pyrolyze
def ticker() -> None:
    ticks = use_grip(TICKS)
    Qt.CQLabel(f"Ticks: {ticks}", objectName="ticks", minimumWidth=200)


def main() -> int:
    model = TickerModel()
    root = mount_root(
        ticker,
        configure_store=lambda store: install_grip_session(store, model.grok),
    )
    model.start()
    try:
        return root.host.exec()
    finally:
        root.close()
        model.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

The label shows `Ticks: 1`, `Ticks: 2`, and so on, five times a second.

The one new piece of wiring is `model.start()`. Call it after `mount_root(...)`
and before `root.host.exec()`, so the window exists before the first tick.
`close()` stops the thread before closing the Grok.

The async tap's `fetcher` also runs on a background thread, and its results
reach the screen the same way.

Two things to expect:

- **Redraws are not instant.** After `tap.set(...)`, the component redraws on
  the next turn of the event loop, not inside the `set` call. In tests, wait
  for the widget to change instead of checking right away. See
  [Testing](testing.md).
- **Handlers run on the UI thread.** Button clicks and text edits call your
  model methods on the UI thread, as in plain Qt or Tk.

## The same code on Tk

GRIP doesn't care which toolkit draws the window. Only the widgets and the
mount import change. This is the counter on Tk (`tk_counter_app.py`, run with
`python -m tk_counter_app`):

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

    def reset(self) -> None:
        self.count_tap.set(0)

    def close(self) -> None:
        self.grok.close()


@pyrolyze
def counter(model: CounterModel) -> None:
    count = use_grip(COUNT)
    with Tk.CTtkFrame(padding=12):
        with mount(Tk.mounts.pack(pady=4)):
            Tk.CTtkLabel(text=f"Count: {count}")
            Tk.CTtkButton(text="+1", on_command=model.increment)
            Tk.CTtkButton(text="Reset", on_command=model.reset)


def main() -> int:
    model = CounterModel()
    root = mount_root(
        counter,
        model,
        title="GRIP counter",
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

The model class is identical to the Qt one. It is repeated here so the file
runs on its own.

!!! note "Sharing one model between Qt and Tk"
    Because the model is plain Python, one model can serve both a Qt app and
    a Tk app. In a real project, put the grips and the model class in a plain
    module (for example `counter_model.py`, with no `#@pyrolyze` line) and
    import it from both apps. Don't copy `define_grip` calls into two files:
    loading both in one process raises `DuplicateGrip`.
    [Backends](backends.md) shows this layout.

## Common errors

| Message | Cause | Fix |
| --- | --- | --- |
| `grip-pyrolyze session is not installed; call install_grip_session(store, grok) before rendering` | A component calls `use_grip(GRIP)` without a context, and no session was installed. | Pass `configure_store=lambda store: install_grip_session(store, grok)` to `mount_root`. |
| `a grip-pyrolyze session is already installed on this store` | `install_grip_session` was called twice for one app. | Call it once per `mount_root`. |
| `DuplicateGrip: Grip 'app:Counter.Count' is already registered` | The same grip name was defined twice. | Define grips once, in one module, and import them. |
| `use_grip() requires a pyrolyze plain-call runtime context` | `use_grip` was called inside an expression, or outside a component. | Write `value = use_grip(GRIP)` as its own line in the component body. |
| A label shows `ExternalStoreRef(...)` | Same cause as above, with a context argument. | Same fix. |

## Escape hatch: private visual state with `use_state`

Keep application state in GRIP. This section covers the one exception.

Sometimes a value is purely visual and private to one widget: is this section
expanded? Which tab is hovered? Nobody else needs to know. For that, PyRolyze
has `use_state`. Save this as `details_app.py` and run `python -m details_app`:

```python
#@pyrolyze
from pyrolyze.api import pyrolyze, use_state
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root


@pyrolyze
def details(summary: str, text: str) -> None:
    expanded, set_expanded = use_state(False)  # private, purely visual
    with Qt.CQWidget():
        with Qt.CQVBoxLayout():
            Qt.CQPushButton(
                ("Hide " if expanded else "Show ") + summary,
                objectName=f"{summary}:toggle",
                on_clicked=lambda: set_expanded(lambda value: not value),
            )
            if expanded:
                Qt.CQLabel(text, objectName=f"{summary}:text")


@pyrolyze
def app() -> None:
    with Qt.CQMainWindow(windowTitle="Details", minimumWidth=300):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                details("licence", "MIT licensed.")
                details("credits", "Made with PyRolyze.")


def main() -> int:
    root = mount_root(app)
    try:
        return root.host.exec()
    finally:
        root.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

Each `details` call has its own `expanded` flag. Clicking **Show licence**
opens only that section.

`use_state` is easy to reach for, and easy to misuse. Before you use it, check
these caveats:

- **It is invisible to everything else.** No other component, no model method,
  no test and no background thread can read or change it. Once a second place
  needs the value, move it into GRIP.
- **It belongs to the component's position.** The value lives as long as that
  call stays at the same place in the tree. If an `if` removes the component,
  or a keyed loop drops its item, the value is gone and comes back as the
  initial value.
- **Handlers can see stale values.** A lambda captures the value from the draw
  that created it. Two quick clicks on
  `on_clicked=lambda: set_count(count + 1)` both compute from the same old
  `count`, so the count goes up by one, not two. Use the updater form, which
  always gets the latest value:

    ```python
    on_clicked=lambda: set_expanded(lambda value: not value)
    ```

!!! tip "Rule of thumb"
    If the value is application data, or anything a model, a test or another
    component might care about, put it in GRIP. Use `use_state` only for small,
    private, visual details.

## Learn more

- [GRIP quickstart](../user/GRIP_Quickstart.md) and
  [Hooks and state](../user/Hooks_And_State.md) in the reference section.
- The [grip-pyrolyze user guide](https://github.com/owebeeone/grip-pyrolyze/blob/main/docs/UserGuide.md)
  covers matching contexts, which pick between several providers (for example
  a real data source and a mock) based on other grips.
- GRIP for TypeScript: [grip-core](https://github.com/owebeeone/grip-core)
  (the shared model and its design notes),
  [grip-react](https://github.com/owebeeone/grip-react) and
  [grip-vue](https://github.com/owebeeone/grip-vue).

**Next:** [Events and input](events-and-input.md)
