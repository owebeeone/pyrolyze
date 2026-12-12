# Troubleshooting and FAQ

This page collects the problems people hit most often. Find the symptom you
see; each entry shows the code that causes it and the fix.

Jump to the symptom you see:

- [`PyrolyzeNotCompiledError` when you start the app](#pyrolyzenotcompilederror-when-you-start-the-app)
- [The import fails with a `PYR-E-...` code](#the-import-fails-with-a-pyr-e-code)
- [Nothing updates when the state changes](#nothing-updates-when-the-state-changes)
- [A text field won't accept typing](#a-text-field-wont-accept-typing)
- [A button handler uses an old value](#a-button-handler-uses-an-old-value)
- [Widgets don't appear, or you get "without an explicit mount"](#widgets-dont-appear)
- [A panel cannot place a child](#panel-placement-errors)
- [Updating the UI from a background thread](#updating-the-ui-from-a-background-thread)
- ["unsupported prop" when you pass a handler](#unsupported-prop-when-you-pass-a-handler)
- [Mixing Qt and Tk widgets](#mixing-qt-and-tk-widgets)
- [Seeing what's going on](#seeing-whats-going-on)

---

## `PyrolyzeNotCompiledError` when you start the app

You run your app and get this as soon as Python reaches `@pyrolyze`:

```text
pyrolyze.api.PyrolyzeNotCompiledError: @pyrolyze function 'hello' is defined in
the __main__ script, which pyrolyze never transforms: the compiler only rewrites
modules as they are imported. Move the components into a module whose first two
lines include '#@pyrolyze' and import it from the script.
```

PyRolyze turns your component functions into reactive code **when the module is
imported**. It only does this for modules that have `#@pyrolyze` in their first
two lines. Two things commonly get in the way.

**1. You ran the file directly.** `python hello.py` runs the file as a script,
not as an imported module, so it is never compiled. Take this app:

```python
#@pyrolyze
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root


@pyrolyze
def hello() -> None:
    Qt.CQLabel("Hello from PyRolyze", objectName="hello")


def main() -> int:
    root = mount_root(hello)
    try:
        return root.host.exec()
    finally:
        root.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

`python hello.py` fails with the error above. Either of these works:

- Run it as a module, from the folder that holds it: `python -m hello`. This
  needs the startup hook, which you install once per virtual environment with
  `pyrolyze-import-hook-pth install` (see
  [Installation](../getting-started/installation.md)).
- Keep `hello.py` as it is and start the app from a small, unmarked launcher
  script. Importing `pyrolyze` first turns the import hook on:

  ```python
  import pyrolyze  # noqa: F401  turns on the import hook before the next import
  from hello import main

  if __name__ == "__main__":
      raise SystemExit(main())
  ```

  Save it as `launch_hello.py` and run `python launch_hello.py`.

**2. The marker is too far down.** The marker must be on line 1 or line 2. A
docstring and a blank line above it push it to line 3, and the module is not
compiled:

```python
"""Hello, but the marker is on line 3."""

#@pyrolyze
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt


@pyrolyze
def hello() -> None:
    Qt.CQLabel("Hello from PyRolyze")
```

The error tells you so: "...lacks the '#@pyrolyze' marker. Add '#@pyrolyze' as
one of the first two lines of the module." Put `#@pyrolyze` first and the
docstring after it.

!!! tip "Calling a component like a function"
    A component only runs inside PyRolyze. Calling `hello()` from ordinary
    Python raises `pyrolyze.api.CallFromNonPyrolyzeContext`. To show a
    component, pass it to `mount_root` (`mount_root(hello)`), or call it from
    another component.

---

## The import fails with a `PYR-E-...` code

A component body is ordinary Python with a few rules. Breaking one stops the
import with a `PyRolyzeCompileError` that names the file, the line and a code.
These are the ones you will meet first:

| Code | What it means | Fix |
| --- | --- | --- |
| `PYR-E-MISSING-KEY` | A `for` loop in a component has no keys. | Loop over `keyed(items, key=...)`. |
| `PYR-E-PHASE4-STRUCTURE` | `while`, `try`/`except`, `match`, `async for` or `async with` in a component body. | Move that code into a plain helper function. |
| `PYR-E-IMPORT-PRELUDE` | Code runs before the last import of the module. | Put every import at the top, then your constants. |
| `PYR-E-PHASE4-NESTED-COMPONENT` | A `@pyrolyze` function defined inside another one. | Define components at module level. |

**Loops need keys.** This fails with
`PYR-E-MISSING-KEY: Mutable loop must use keyed(items, key=...)`:

```python
@pyrolyze
def fruit_list(fruits: tuple[str, ...]) -> None:
    with Qt.CQWidget():
        with Qt.CQVBoxLayout():
            for fruit in fruits:
                Qt.CQLabel(fruit)
```

Give each item a key so PyRolyze can tell items apart when the list changes:

```python
#@pyrolyze
from pyrolyze.api import keyed, pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt


@pyrolyze
def fruit_list(fruits: tuple[str, ...]) -> None:
    with Qt.CQWidget():
        with Qt.CQVBoxLayout():
            for fruit in keyed(fruits, key=lambda name: name):
                Qt.CQLabel(fruit)
```

**`try` belongs in a helper.** A `try`/`except` inside the component fails with
`PYR-E-PHASE4-STRUCTURE`. Plain functions have no such rules, so move the
logic there and call it:

```python
#@pyrolyze
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt


def parse_price(text: str) -> float:
    try:
        return float(text)
    except ValueError:
        return 0.0


@pyrolyze
def price_label(text: str) -> None:
    price = parse_price(text)
    Qt.CQLabel(f"Price: {price:.2f}")
```

**Imports first.** This module fails with `PYR-E-IMPORT-PRELUDE`, because
`TITLE = ...` runs before the second import:

```python
#@pyrolyze
from pyrolyze.api import pyrolyze

TITLE = "Prices"
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
```

Move the assignment below the last import.

---

## Nothing updates when the state changes

You change a value and the window stays the same. Work through these causes in
order. The examples share this model, which keeps a tuple of items and a list
of tags in two [GRIP](state.md) atom taps:

```python
#@pyrolyze
from grip_core import Grip, Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, use_grip
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt

ITEMS: Grip[tuple] = define_grip("Trouble.Items", ())
TAGS: Grip[list] = define_grip("Trouble.Tags", value_type=list)


class ShoppingModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.ctx = self.grok.main_presentation_context
        self.items_tap = create_atom_value_tap(ITEMS, initial=())
        self.tags_tap = create_atom_value_tap(TAGS, initial=[])
        self.grok.main_home_context.register_tap(self.items_tap)
        self.grok.main_home_context.register_tap(self.tags_tap)
        self.status = "idle"  # a plain attribute, not a grip

    def add_item(self, name: str) -> None:
        self.items_tap.update(lambda items: items + (name,))

    def add_tag_wrong(self, tag: str) -> None:
        tags = self.tags_tap.get()
        tags.append(tag)  # changes the list the tap already holds
        self.tags_tap.set(tags)  # same object: no change is seen

    def add_tag(self, tag: str) -> None:
        self.tags_tap.set(self.tags_tap.get() + [tag])  # a new list

    def close(self) -> None:
        self.grok.close()
```

### `use_grip` is not on its own line

`use_grip` must be the right-hand side of an assignment. Used inline, the
component never subscribes. The label shows something like
`Items: ExternalStoreRef(identity=Drip(...))` and never changes:

```python
@pyrolyze
def inline_view(model: ShoppingModel) -> None:
    Qt.CQLabel(f"Items: {use_grip(ITEMS, model.ctx)}", objectName="label")
```

Assign it first, then use the variable:

```python
@pyrolyze
def items_view(model: ShoppingModel) -> None:
    items = use_grip(ITEMS, model.ctx)
    Qt.CQLabel(f"Items: {', '.join(items)}", objectName="label")
```

After `model.add_item("milk")` this label reads `Items: milk`.

### You changed a value in place

Show the tags with this component:

```python
@pyrolyze
def tags_view(model: ShoppingModel) -> None:
    tags = use_grip(TAGS, model.ctx)
    Qt.CQLabel(f"Tags: {', '.join(tags)}", objectName="label")
```

`model.add_tag_wrong("red")` appends to the list the tap already holds and
sets the same object back. The tap sees no change, so the label stays at
`Tags: ` even though the list now contains `'red'`.

Always give a tap a **new** value. `add_tag` builds a new list, so after
`model.add_tag("blue")` the label reads `Tags: red, blue`. Tuples make this
natural (`items + (name,)`, as in `add_item`).

### The value is not a grip

A component re-renders when something it reads through `use_grip` changes.
A plain attribute is invisible to PyRolyze:

```python
@pyrolyze
def status_view(model: ShoppingModel) -> None:
    items = use_grip(ITEMS, model.ctx)
    Qt.CQLabel(f"{model.status}: {len(items)} items", objectName="label")
```

Setting `model.status = "busy"` left the label at `idle: 0 items`. The new
status only appeared later, when an unrelated grip changed. If the UI shows a
value, make it a grip.

### The view reads from a different Grok

If your components call `use_grip(GRIP)` **without** a context, they read from
the context that `install_grip_session` set up. If you install the session
without passing your Grok, it uses a separate default Grok that has none of
your taps, and every value shows its default.

You only need a session for this style. The other examples on this page pass
`model.ctx` to `use_grip`, so they work without one.

```python
#@pyrolyze
from grip_core import Grip, Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, install_grip_session, use_grip
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root

CITY: Grip[str] = define_grip("Trouble.City", "(no city)")


class WeatherModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.city_tap = create_atom_value_tap(CITY, initial="Sydney")
        self.grok.main_home_context.register_tap(self.city_tap)

    def close(self) -> None:
        self.grok.close()


@pyrolyze
def city_label() -> None:
    city = use_grip(CITY)  # no context: reads the session's context
    Qt.CQLabel(f"City: {city}")


def main() -> int:
    model = WeatherModel()
    root = mount_root(city_label, configure_store=lambda store: install_grip_session(store, model.grok))
    try:
        return root.host.exec()
    finally:
        root.close()
        model.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

The `configure_store=` line passes your Grok to the session. With `install_grip_session(store)` the label read `City: (no city)`. With
`install_grip_session(store, model.grok)` it read `City: Sydney`. If you
install no session at all, `mount_root` raises
`RuntimeError: grip-pyrolyze session is not installed; call install_grip_session(store, grok) before rendering`.

### The event loop is not running

Updates are applied on the next turn of the GUI event loop, not at the moment
you call `tap.set(...)`. In a running app you never notice. In a test or a
script that checks the widget straight after a change, the old text is still
there. Let the loop run first; [Testing](testing.md#step-4-wait-for-updates)
shows a small `wait_until` helper for this.

---

## A text field won't accept typing

You type into a line edit and the text snaps back. The field is
**controlled**: `text=name` tells PyRolyze what the field must show. When you
type, the handler runs and PyRolyze renders again. If `name` did not change,
the field is put back to `name`.

```python
#@pyrolyze
from grip_core import Grip, Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, use_grip
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt

NAME: Grip[str] = define_grip("Trouble.Name", "")


class NameModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.ctx = self.grok.main_presentation_context
        self.name_tap = create_atom_value_tap(NAME, initial="Ada")
        self.grok.main_home_context.register_tap(self.name_tap)
        self.draft = ""  # a plain attribute, not a grip

    def set_name(self, text: str) -> None:
        self.name_tap.set(text)

    def remember_draft(self, text: str) -> None:
        self.draft = text  # NAME never changes

    def close(self) -> None:
        self.grok.close()


@pyrolyze
def locked_field(model: NameModel) -> None:
    name = use_grip(NAME, model.ctx)
    Qt.CQLineEdit(text=name, on_textEdited=model.remember_draft, objectName="name")
```

Typing `line` at the end of `Ada` leaves the field showing `Ada`. The handler
stores the text somewhere PyRolyze does not watch, so `NAME` is still `Ada`.

**Fix:** feed the edit back into the value the field displays. Here the
handler writes the grip that `text=` reads:

```python
@pyrolyze
def name_field(model: NameModel) -> None:
    name = use_grip(NAME, model.ctx)
    with Qt.CQWidget():
        with Qt.CQVBoxLayout():
            Qt.CQLineEdit(text=name, on_textEdited=model.set_name, objectName="name")
            Qt.CQLabel(f"Hello, {name}!", objectName="greeting")
```

Now the field shows `Adaline`, the grip holds `Adaline`, and the label says
`Hello, Adaline!`.

The opposite mistake is `text=name` with **no** handler at all:

```python
@pyrolyze
def unwired_field(model: NameModel) -> None:
    name = use_grip(NAME, model.ctx)
    Qt.CQLineEdit(text=name, objectName="name")  # no handler: NAME never sees typing
```

Typing seems to work (the field shows `Adaline`), but `NAME` is still `Ada`,
and the next time `NAME` changes your typing is replaced.

!!! tip "Which handler?"
    Use `on_textEdited` for Qt line edits. It fires only for the user's edits,
    not when PyRolyze sets the text. If you want a field PyRolyze never
    controls, leave out `text=` and just listen to `on_textChanged`.
    [Events and input](events-and-input.md) covers both patterns, and the Tk
    equivalents.

The same rule applies to `value=` on spin boxes and sliders and `checked=` on
check boxes.

---

## A button handler uses an old value

You click "+1" three times quickly and the count goes up by one. The handler
captured `count` when the component last rendered:

```python
#@pyrolyze
from grip_core import Grip, Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, use_grip
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt

COUNT: Grip[int] = define_grip("Trouble.Count", 0)


class CounterModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.ctx = self.grok.main_presentation_context
        self.count_tap = create_atom_value_tap(COUNT, initial=0)
        self.grok.main_home_context.register_tap(self.count_tap)

    def increment(self) -> None:
        self.count_tap.update(lambda n: n + 1)

    def close(self) -> None:
        self.grok.close()


@pyrolyze
def stale_counter(model: CounterModel) -> None:
    count = use_grip(COUNT, model.ctx)
    with Qt.CQWidget():
        with Qt.CQVBoxLayout():
            Qt.CQLabel(f"Count: {count}", objectName="label")
            # WRONG: `count` is the value from the last render
            Qt.CQPushButton("+1", on_clicked=lambda: model.count_tap.set(count + 1), objectName="inc")
```

All three clicks ran before the next render, so each one set `0 + 1`. The
label ended at `Count: 1`.

**Fix:** compute the new value from the current one, not from the rendered
copy. `tap.update(fn)` does that. Putting it in a model method also keeps the
component simple:

```python
@pyrolyze
def counter(model: CounterModel) -> None:
    count = use_grip(COUNT, model.ctx)
    with Qt.CQWidget():
        with Qt.CQVBoxLayout():
            Qt.CQLabel(f"Count: {count}", objectName="label")
            Qt.CQPushButton("+1", on_clicked=model.increment, objectName="inc")
```

Three quick clicks now give `Count: 3`.

If you hit this with a `use_state` setter, the answer is the same: move
the value into a tap and update it with `tap.update(fn)`. We recommend GRIP
for all state; see
[Why we recommend GRIP for all state](state.md#why-we-recommend-grip-for-all-state).

---

## Widgets don't appear

The snippets in this section assume these imports:

```python
#@pyrolyze
from pyrolyze.api import mount, pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_tk.generated_library import TkinterUiLibrary as Tk
```

### "Cannot attach child ... without an explicit mount"

PyRolyze puts each child where its parent naturally holds it: a layout's
widgets go into the layout, a widget's layout becomes its layout, and so on.
When there is no natural place, you get a `ValueError` that lists the places
that would work.

**A widget needs a layout to hold other widgets.** This fails with
`Cannot attach child kind 'QLabel' to parent 'QWidget' without an explicit mount`:

```python
@pyrolyze
def no_layout() -> None:
    with Qt.CQWidget(objectName="page"):
        Qt.CQLabel("First", objectName="first")
        Qt.CQLabel("Second", objectName="second")
```

Add a layout between them:

```python
@pyrolyze
def with_layout() -> None:
    with Qt.CQWidget(objectName="page"):
        with Qt.CQVBoxLayout():
            Qt.CQLabel("First", objectName="first")
            Qt.CQLabel("Second", objectName="second")
```

**A grid needs to know where each cell goes.** Widgets in a `CQGridLayout`
fail with "explicit mount is required" until you give each one a position:

```python
@pyrolyze
def grid_with_mount() -> None:
    with Qt.CQWidget(objectName="page"):
        with Qt.CQGridLayout():
            with mount(Qt.mounts.widget(row=0, column=0, rowSpan=1, columnSpan=1)):
                Qt.CQLabel("Name", objectName="first")
            with mount(Qt.mounts.widget(row=0, column=1, rowSpan=1, columnSpan=1)):
                Qt.CQLineEdit(objectName="second")
```

The same goes for menus inside a menu bar. See
[Layout and mount points](layout-and-mount-points.md) for these and the other
mount points.

### The window opens empty

A layout placed directly inside `CQMainWindow` raises no error, but its
widgets never show up. A main window holds a **central widget**, not a layout:

```python
@pyrolyze
def window_layout() -> None:
    with Qt.CQMainWindow(windowTitle="Layout"):
        with Qt.CQVBoxLayout():
            Qt.CQLabel("First", objectName="first")
```

Wrap the layout in a `CQWidget`, which becomes the central widget:
`with Qt.CQMainWindow(...): with Qt.CQWidget(): with Qt.CQVBoxLayout(): ...`.

### "requires exactly one root"

The first render of `mount_root` requires one top-level element. Put a
multi-root panel inside a Qt widget with a layout or a Tk frame. The panel
can then emit all its regions as siblings. To let a running app temporarily
emit no top-level element, see [`allow_empty_root`](backends.md#allowing-a-running-app-to-render-no-window).

### Panel placement errors

In the reading list example, changing only the caller's key from
`"tools"` to `"missing"` produces an error that starts with
`panel [default, mount_key('missing')]: no exposed mount matched`.
The labels use the default. Check the counter's key against the name
the header or footer exposes in that render.

| Message fragment | What to check |
| --- | --- |
| `no exposed mount matched` | Check spelling and `expose=True`. If you removed a conditional region, move or remove its caller content in the same update. |
| `has no forwarded destination` | Check the [forward on the nested call](layout-and-mount-points.md#authored-container-mounts). Its target must exist on that invocation. |
| `duplicate exposed mount` | Make sure two branches cannot expose the same key at the same time. |
| `duplicate exposed default mount` | Keep `default=True` on only one exposed destination. |
| `authored container default requires exactly one eligible root` | Choose one destination with `expose=True, default=True` or name a destination for every child. |
| `exceeds max_children=1` | A native slot is full. Group the controls in one compatible container or use separate slots. |
| `requires a host with authored mount planning` | Check that your backend supports the multi-root feature. With an older host, keep one native root and local mounts. |

During an update the affected placement stays as it was. Fix the route,
then trigger the update again. Other independent changes can still appear.
At startup there is no previous layout to keep. Correct the declaration
before mounting again. See the [working panel examples](composite-panels.md).

### Tk: "cannot use geometry manager grid inside ..."

Tk does not allow `pack` and `grid` in the same frame. Children of a
`CTtkFrame` are packed unless you say otherwise, so mixing one default child
with one grid child fails:

```python
@pyrolyze
def mixed_managers() -> None:
    with Tk.CTtkFrame(padding=12):
        Tk.CTtkLabel(text="Title")  # packed (the frame's default)
        with mount(Tk.mounts.grid(row=1, column=0)):
            Tk.CTtkEntry()  # gridded into the same frame
```

```text
_tkinter.TclError: cannot use geometry manager grid inside .!frame which already has slaves managed by pack
```

Pick one manager per frame:

```python
@pyrolyze
def one_manager() -> None:
    with Tk.CTtkFrame(padding=12):
        with mount(Tk.mounts.grid(row=0, column=0)):
            Tk.CTtkLabel(text="Title")
        with mount(Tk.mounts.grid(row=1, column=0)):
            Tk.CTtkEntry()
```

---

## Updating the UI from a background thread

**Set a tap. That's it.** GRIP taps are safe to set from any thread. The
change is delivered to the GUI thread for you, and the component renders
there. This app does slow work on a worker thread and reports back through a
grip:

```python
#@pyrolyze
import threading
import time

from grip_core import Grip, Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, use_grip
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root

STATUS: Grip[str] = define_grip("Trouble.Status", "idle")


class JobModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.ctx = self.grok.main_presentation_context
        self.status_tap = create_atom_value_tap(STATUS, initial="idle")
        self.grok.main_home_context.register_tap(self.status_tap)

    def start(self) -> None:
        self.status_tap.set("working...")
        threading.Thread(target=self._work, daemon=True).start()

    def _work(self) -> None:
        time.sleep(0.2)  # pretend to do something slow
        self.status_tap.set("done")  # safe from any thread

    def close(self) -> None:
        self.grok.close()


@pyrolyze
def job_view(model: JobModel) -> None:
    status = use_grip(STATUS, model.ctx)
    with Qt.CQWidget():
        with Qt.CQVBoxLayout():
            Qt.CQLabel(f"Status: {status}", objectName="status")
            Qt.CQPushButton("Start", on_clicked=model.start, objectName="start")


def main() -> int:
    model = JobModel()
    root = mount_root(job_view, model)
    try:
        return root.host.exec()
    finally:
        root.close()
        model.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

Run it with `python -m worker_status`. Clicking Start shows
`Status: working...` and then `Status: done`. The same works on Tk.

What is **not** safe from a worker thread:

- Calling methods on native widgets (for example a `QLabel` you kept from
  `on_mount`). Qt and Tk widgets belong to the GUI thread.
- Calling a `use_state` setter. It is not guaranteed to run on the GUI
  thread. Use a tap instead; we recommend GRIP for all state (see
  [Why we recommend GRIP for all state](state.md#why-we-recommend-grip-for-all-state)).

If you really need to run something on the Qt GUI thread, post it:

```python
#@pyrolyze
import threading

from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import QtUiPoster, mount_root, on_ui_thread


def report(where: str) -> None:
    print(where, "on GUI thread:", on_ui_thread())


def worker() -> None:
    report("worker")
    QtUiPoster.instance().post(lambda: report("posted"))


@pyrolyze
def app() -> None:
    Qt.CQLabel("Posting from a thread")


def main() -> int:
    root = mount_root(app)  # this also creates the QApplication
    threading.Thread(target=worker, daemon=True).start()
    try:
        return root.host.exec()
    finally:
        root.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

This prints `worker on GUI thread: False` and then
`posted on GUI thread: True`. `QtUiPoster.instance().post(callback)` can be
called from any thread, and `callback` runs on the GUI thread. It needs the
`QApplication` to exist, so start your threads after `mount_root`. Tk has no
public equivalent, so on Tk route background results through a grip.

---

## "unsupported prop" when you pass a handler

You wire a Tk button the way plain tkinter does, with `command=`:

```python
@pyrolyze
def save_button() -> None:
    Tk.CTtkButton(text="Save", command=lambda: print("saved"))
```

It fails when it mounts:

```text
ValueError: unsupported prop 'command' for mountable kind 'ttk_Button'
```

Event handlers use PyRolyze's `on_` names: the native signal or option name
with `on_` in front. Here that is `on_command`:

```python
@pyrolyze
def save_button() -> None:
    Tk.CTtkButton(text="Save", on_command=lambda: print("saved"))
```

Qt works the same way: `on_clicked=`, not `clicked=` (which fails with
`unsupported prop 'clicked' for mountable kind 'QPushButton'`). These
snippets use the imports from [Widgets don't appear](#widgets-dont-appear).
[Events and input](events-and-input.md) lists the common event names.

---

## Mixing Qt and Tk widgets

You can't. Each app uses one backend, and `mount_root` comes from the same
backend as the widgets. Putting a Tk widget in a Qt app (or the other way
round) fails when it mounts:

```text
ValueError: unsupported mountable kind 'ttk_Label'
```

```text
ValueError: unsupported mountable kind 'QLabel'
```

Check that every `Qt.` widget is mounted with
`pyrolyze_qt6.native_host.mount_root`, and every `Tk.` widget with
`pyrolyze_tk.native_host.mount_root`. Your models and grips don't depend on the
backend, so they can be shared between a Qt and a Tk front end. See
[Backends](backends.md).

---

## Seeing what's going on

To see when PyRolyze redraws, turn on its trace log. Take the worker app from
[Updating the UI from a background thread](#updating-the-ui-from-a-background-thread)
and add two lines: `import logging` with the other imports, and
`logging.basicConfig(level=logging.INFO)` as the first line of `main()`. Then
set `PYROLYZE_TRACE=flush` when you start it:

```bash
PYROLYZE_TRACE=flush python -m worker_status
```

On Windows PowerShell, run `$env:PYROLYZE_TRACE = "flush"` first, then
`python -m worker_status`.

Nothing prints when the window opens. Click **Start** and you get one pair of
lines each time PyRolyze redraws after a change, once for `working...` and once
for `done`:

```text
INFO:pyrolyze.trace:flush.start queued=(None,)
INFO:pyrolyze.trace:flush.end queued=()
INFO:pyrolyze.trace:flush.start queued=(None,)
INFO:pyrolyze.trace:flush.end queued=()
```

If a change you expect to see prints no pair, PyRolyze never heard about it:
go back to [Nothing updates when the state changes](#nothing-updates-when-the-state-changes).

!!! note
    The trace stays silent if you run with `PYROLYZE_RUNTIME_MODE=direct`. Other
    channels exist; the [tracing notes](../contributor/Tracing_And_Debugging.md)
    (for maintainers) describe them.

---

**Next:** you've reached the end of the guide.
[Back to the start](../index.md). When you need exact names and signatures, the
[API reference](../reference/Public_API_Surface.md) lists them.
