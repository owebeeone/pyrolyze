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
- load data in the background,
- replace `use_state` and `use_effect` with taps.

We recommend keeping all of your state in GRIP, and not using `use_state` or
`use_effect` at all. See
[Why we recommend GRIP for all state](#why-we-recommend-grip-for-all-state).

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

## Why we recommend GRIP for all state

We recommend GRIP for **all** of your state. Don't use `use_state` at all,
and don't use `use_effect` at all. Put everything in GRIP taps: plain values,
values computed from other values, data loaded in the background,
subscriptions, timers and any other side effect.

Your components then do only two things: read grips with `use_grip`, and call
tap setters or model methods from event handlers. That is the whole job of the
view.

There are five reasons:

1. **Your view code has no state of its own.** Done properly, nothing inside a
   component holds or owns data. A component is a function of the grips it
   reads, so it is easy to read, test and change.
2. **Any view can use any state.** A value in a tap is not tied to one
   component or to its position in the tree. Another component, a menu, a
   second window, a test or a background thread can read it or change it
   without any rewiring.
3. **The cost is small.** You write one grip definition and one tap: a few
   lines. And you never have to move the value out of a component later, when
   a second place needs it.
4. **You can finish the UI against mock data.** The view only knows grips, not
   where their values come from. Register a mock tap instead of the real one
   and the view code does not change. You can build a complete, working UI
   before the real data source exists, and keep the mock for demos and tests.
5. **No prop drilling, so less re-rendering.** Without GRIP, a value read at
   the top of the screen has to be passed down as an argument through every
   component in between. When it changes, every one of those components runs
   again just because its argument changed. With GRIP, only the component that
   reads the grip with `use_grip` is notified and runs again; the components
   above and around it are left alone.

```mermaid
flowchart LR
    view["View components<br/>use_grip(USER), use_grip(ORDERS)"] --> grips["Grips<br/>USER, ORDERS"]
    real["Real taps<br/>async tap that calls a service"] -.provides.-> grips
    mock["Mock taps<br/>atom taps with canned data"] -.provides.-> grips
```

For example, take two chains of three components showing the same value. In
the first, the top component reads the grip and passes the value down to a
middle component, which passes it to a leaf that shows it. In the second, only
the leaf calls `use_grip`. When the value changes, the first chain runs all
three components again; the second runs only the leaf.

```mermaid
flowchart TB
    subgraph drilled["Passing the value down"]
        dt["top<br/>use_grip(COUNT)"] -->|count| dm["middle(count)"] -->|count| dl["leaf(count)"]
    end
    subgraph gripped["Reading it where it is shown"]
        gt["top"] --> gm["middle()"] --> gl["leaf<br/>use_grip(COUNT)"]
    end
```

This app shows reason 4. The `shop` component is written once. At startup,
`main()` registers either the real provider or the mock provider. Save it as
`shop_app.py`:

```python
#@pyrolyze
import asyncio
import sys

from grip_core import Grip, Grok, create_async_tap, create_multi_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, install_grip_session, use_grip
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root

USER: Grip[str] = define_grip("Shop.User", value_type=str)  # None until loaded
ORDERS: Grip[tuple] = define_grip("Shop.Orders", ())


# The view. It reads grips and nothing else, so it works with any provider.
@pyrolyze
def shop() -> None:
    user = use_grip(USER)
    orders = use_grip(ORDERS)
    with Qt.CQMainWindow(windowTitle="Orders", minimumWidth=320):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                Qt.CQLabel(f"Signed in as {user}" if user else "Loading...", objectName="user")
                Qt.CQLabel(f"Orders: {', '.join(orders) or 'none'}", objectName="orders")


# The real provider: an async tap that would call your service.
async def fetch_account(params) -> dict:
    await asyncio.sleep(1.0)  # stands in for a slow network call
    return {USER: "ada@example.com", ORDERS: ("Keyboard", "Monitor")}


def provide_real_data(grok: Grok) -> None:
    grok.main_home_context.register_tap(
        create_async_tap(provides=[USER, ORDERS], fetcher=fetch_account)
    )


# The mock provider: canned values, available at once, no service needed.
def provide_mock_data(grok: Grok) -> None:
    grok.main_home_context.register_tap(
        create_multi_atom_value_tap({USER: "Test User", ORDERS: ("Mock A", "Mock B", "Mock C")})
    )


def main() -> int:
    grok = Grok(GRIP_DEFAULT_REGISTRY)
    if "--mock" in sys.argv:
        provide_mock_data(grok)
    else:
        provide_real_data(grok)
    root = mount_root(shop, configure_store=lambda store: install_grip_session(store, grok))
    try:
        return root.host.exec()
    finally:
        root.close()
        grok.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

Run it with the real provider:

```bash
python -m shop_app
```

The window shows `Loading...` and `Orders: none` for a second, then
`Signed in as ada@example.com` and `Orders: Keyboard, Monitor`.

Run it with the mock provider:

```bash
python -m shop_app --mock
```

The window shows `Signed in as Test User` and `Orders: Mock A, Mock B, Mock C`
straight away. The `shop` component did not change.

In a real project, put the view, the real taps and the mock taps in separate
modules, and let `main()` (or a test) pick which taps to register. You can
also give only part of the window mock data, by registering the mock tap in a
child context (see
[Independent copies](#independent-copies-for-parts-of-the-window)).
Or let a matching context pick the mock or the real provider based on another
grip, such as a "demo mode" setting. The
[grip-pyrolyze user guide](https://github.com/owebeeone/grip-pyrolyze/blob/main/docs/UserGuide.md)
explains matching contexts.

The rest of this page shows how to build each kind of state with GRIP. If you
are used to `use_state` and `use_effect` from React, see
[Instead of `use_state` and `use_effect`](#instead-of-use_state-and-use_effect)
for the GRIP version of each common case.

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

## Instead of `use_state` and `use_effect`

PyRolyze still includes `use_state`, `use_effect`, `use_mount` and
`use_unmount` as part of its API, but we don't recommend them, for the
reasons in
[Why we recommend GRIP for all state](#why-we-recommend-grip-for-all-state).
State inside a component is invisible to the rest of the app, is lost when the
component leaves the tree, and can't be swapped for mock data.

This section shows the GRIP version of each common case.

| You would write | Use this instead |
| --- | --- |
| `use_state` for a value one component changes | An atom tap, in a child context if each copy of the component needs its own value |
| `use_effect` that loads data | An async tap (`create_async_tap`) |
| `use_effect` that starts a timer or a subscription and stops it on cleanup | An async stream tap (`create_async_stream_multi_tap`) |
| A value computed from other values | A function tap (`create_function_tap`) |

### A flag for each copy of a component

A section that opens and closes looks like private visual state. Put it in
GRIP anyway: give each section its own context and its own atom tap. Then the
model can open every section at once, and a test can check or set any of
them. Save this as `details_app.py` and run `python -m details_app`:

```python
#@pyrolyze
from functools import partial

from grip_core import AtomValueTap, Grip, GripContext, Grok, create_atom_value_tap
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

EXPANDED: Grip[bool] = define_grip("Details.Expanded", False)

SECTIONS = {"licence": "MIT licensed.", "credits": "Made with PyRolyze."}


class DetailsModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        main = self.grok.main_presentation_context
        # One context per section, each with its own EXPANDED flag.
        self.contexts: dict[str, GripContext] = {}
        self.expanded_taps: dict[str, AtomValueTap] = {}
        for name in SECTIONS:
            ctx = main.get_or_create_child_context(name)
            tap = create_atom_value_tap(EXPANDED, initial=False)
            ctx.register_tap(tap)
            self.contexts[name] = ctx  # keep a reference to the context
            self.expanded_taps[name] = tap

    def toggle(self, name: str) -> None:
        self.expanded_taps[name].update(lambda value: not value)

    def expand_all(self) -> None:
        for tap in self.expanded_taps.values():
            tap.set(True)

    def close(self) -> None:
        self.grok.close()


@pyrolyze
def details(model: DetailsModel, name: str, text: str) -> None:
    expanded = use_grip(EXPANDED)  # this section's own flag
    with Qt.CQWidget():
        with Qt.CQVBoxLayout():
            Qt.CQPushButton(
                ("Hide " if expanded else "Show ") + name,
                objectName=f"{name}:toggle",
                on_clicked=partial(model.toggle, name),
            )
            if expanded:
                Qt.CQLabel(text, objectName=f"{name}:text")


@pyrolyze
def app(model: DetailsModel) -> None:
    with Qt.CQMainWindow(windowTitle="Details", minimumWidth=300):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                Qt.CQPushButton("Expand all", objectName="expand_all", on_clicked=model.expand_all)
                push_grip_context(
                    "licence", details, model=model, name="licence", text=SECTIONS["licence"]
                )
                push_grip_context(
                    "credits", details, model=model, name="credits", text=SECTIONS["credits"]
                )


def main() -> int:
    model = DetailsModel()
    root = mount_root(
        app,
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

The window shows **Expand all**, **Show licence** and **Show credits**.
Clicking **Show credits** opens only that section. **Expand all** opens both,
which `use_state` could not do from outside the components.

This is the [panes](#independent-copies-for-parts-of-the-window) pattern
again: the model creates a named child context per section and registers an
`EXPANDED` tap in it, and `push_grip_context` draws each `details` call in the
context with the same name. Inside `details`, `use_grip(EXPANDED)` finds that
section's own tap.

### Loading data

Use an async tap, not an effect that fetches and stores the result. The tap
runs the fetch when a component first reads the grip, fetches again when its
parameters change, shares one request between all readers, and drops results
that arrive too late. See
[Loading data in the background](#loading-data-in-the-background) for a full
example. As the `shop_app` example above shows, you can register a mock tap
for the same grips during development.

### Timers and subscriptions with cleanup

A timer, a socket or a file watcher needs to start, deliver values, and stop
when nobody needs it. An **async stream tap** does all three. You give it an
async generator; GRIP starts it when the first component reads one of its
grips, and stops it when the last one goes away. Put your cleanup in a
`finally` block.

This app shows a tick count while **Show clock** is checked. Save it as
`clock_app.py` and run `python -m clock_app`:

```python
#@pyrolyze
import asyncio

from grip_core import Grip, Grok, create_async_stream_multi_tap, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, install_grip_session, use_grip
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root

SHOW_CLOCK: Grip[bool] = define_grip("Clock.Show", True)
TICKS: Grip[int] = define_grip("Clock.Ticks", 0)


async def tick_every_200ms(params, cancel_event: asyncio.Event):
    print("timer started")
    try:
        count = 0
        while not cancel_event.is_set():
            await asyncio.sleep(0.2)
            count += 1
            yield count
    finally:
        print("timer stopped")  # your cleanup goes here


class ClockModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        home = self.grok.main_home_context
        self.show_tap = create_atom_value_tap(SHOW_CLOCK, initial=True)
        home.register_tap(self.show_tap)
        home.register_tap(
            create_async_stream_multi_tap(
                provides=[TICKS],
                request_key_of=lambda params: "clock",
                subscribe=tick_every_200ms,
                map_event=lambda params, count: {TICKS: count},
                cleanup_delay_ms=0,  # stop as soon as nobody reads TICKS
            )
        )

    def set_show(self, checked: bool) -> None:
        self.show_tap.set(checked)

    def close(self) -> None:
        self.grok.close()


@pyrolyze
def clock() -> None:
    ticks = use_grip(TICKS)
    Qt.CQLabel(f"Ticks: {ticks}", objectName="ticks")


@pyrolyze
def app(model: ClockModel) -> None:
    show = use_grip(SHOW_CLOCK)
    with Qt.CQMainWindow(windowTitle="Clock", minimumWidth=240):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                Qt.CQCheckBox("Show clock", checked=show, on_toggled=model.set_show, objectName="show")
                if show:
                    clock()


def main() -> int:
    model = ClockModel()
    root = mount_root(
        app,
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

The console prints `timer started` and the label counts up five times a
second. Uncheck **Show clock**: the `clock` component leaves the window,
nothing reads `TICKS` any more, and the console prints `timer stopped`. Check
it again and the timer starts over from 1.

- `subscribe` is your async generator. It receives the parameters and an
  `asyncio.Event` that GRIP sets when the stream should stop. Each value it
  yields is an event.
- `map_event` turns an event into a dict from grip to value.
- `request_key_of` names the stream. Readers whose key is the same share one
  stream. Read parameters from `params.destination_params` and
  `params.home_params`, as in an async tap, when you list
  `destination_param_grips` or `home_param_grips`.
- `cleanup_delay_ms` is how long the stream keeps running after its last
  reader leaves. The default is 1000 ms, which avoids a restart when a
  component is removed and added back quickly.
- The generator runs on GRIP's background loop, like a fetcher, so the
  values reach the screen safely.

You don't need `use_effect` for code that must run when the timer stops: the
`finally` block runs both when the last reader leaves and when the Grok
closes.

!!! note "`on_mount` and `on_unmount` on native widgets are different"
    A widget's `on_mount` handler gives you the real `QWidget` or Tk widget,
    so you can call toolkit methods on it. Keep using those handlers for that
    (see [Lifecycle and native widgets](lifecycle-and-native-widgets.md)).
    If such a handler would set up something stateful, such as a timer or a
    connection, put that in a tap instead.

## Common errors

| Message | Cause | Fix |
| --- | --- | --- |
| `grip-pyrolyze session is not installed; call install_grip_session(store, grok) before rendering` | A component calls `use_grip(GRIP)` without a context, and no session was installed. | Pass `configure_store=lambda store: install_grip_session(store, grok)` to `mount_root`. |
| `a grip-pyrolyze session is already installed on this store` | `install_grip_session` was called twice for one app. | Call it once per `mount_root`. |
| `DuplicateGrip: Grip 'app:Counter.Count' is already registered` | The same grip name was defined twice. | Define grips once, in one module, and import them. |
| `use_grip() requires a pyrolyze plain-call runtime context` | `use_grip` was called inside an expression, or outside a component. | Write `value = use_grip(GRIP)` as its own line in the component body. |
| A label shows `ExternalStoreRef(...)` | Same cause as above, with a context argument. | Same fix. |

## Learn more

For an example of a GRIP value that changes a panel’s colors and text size
while it is mounted, see [Live theming with GRIP](composite-panels.md#live-theming-with-grip).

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
