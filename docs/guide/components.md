# Components and composition

A PyRolyze screen is built from **components**: ordinary Python functions,
marked with `@pyrolyze`, that describe what the UI should look like right
now. You split a screen into small components, give them arguments, and nest
them inside each other, much as you would split any program into functions.

This page shows how to write components, pass data into them, put widgets
inside other widgets, and use `if` and `for` to decide what appears.

## A first component

```python
#@pyrolyze
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root


@pyrolyze
def profile_card(name: str, role: str) -> None:
    with Qt.CQGroupBox(name):
        with Qt.CQVBoxLayout():
            Qt.CQLabel(f"Role: {role}")
            Qt.CQPushButton(f"Message {name}")


@pyrolyze
def team_page(team: str) -> None:
    with Qt.CQMainWindow(windowTitle=team, minimumWidth=300):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                Qt.CQLabel(f"Team {team}")
                profile_card("Ada", "Engineer")
                profile_card("Grace", "Admiral")


def main() -> int:
    root = mount_root(team_page, "Compilers")
    try:
        return root.host.exec()
    finally:
        root.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

Save it as `profile_cards.py` and run it from its folder with
`python -m profile_cards`. You get a window titled "Compilers" with a heading
and two group boxes, "Ada" and "Grace", each holding a label and a button.

What is going on:

- **`#@pyrolyze` on the first line** tells PyRolyze to prepare this module
  when it is imported. Every module that defines components needs it on line 1
  or 2. Run the module with `python -m`, not `python profile_cards.py`
  (see [First app](../getting-started/first-app.md) for why).
- **`@pyrolyze`** turns a function into a component.
- **Arguments are the component's inputs.** `profile_card("Ada", "Engineer")`
  is just a call with two arguments. Use any Python values you like: strings,
  numbers, tuples, your own objects.
- **Calling a component inside another component** places its widgets right
  there. The two cards land in the vertical layout after the heading.
- **`mount_root(team_page, "Compilers")`** starts the whole thing. You pass the
  component itself (not a call) followed by its arguments. Arguments after
  the component are passed to it positionally; you cannot pass keyword
  arguments to the component through `mount_root`.

!!! note
    You never call a component from ordinary Python code. Calling
    `team_page("x")` outside a component raises `CallFromNonPyrolyzeContext`.
    Components are called from other components, and the top one is started
    with `mount_root`.

## Putting widgets inside widgets: `with` blocks

A `with` block means "the widgets created in here go inside this one":

```python
with Qt.CQGroupBox(name):
    with Qt.CQVBoxLayout():
        Qt.CQLabel(f"Role: {role}")
        Qt.CQPushButton(f"Message {name}")
```

The layout becomes the group box's layout, and the label and button are added
to the layout in the order you write them. A widget with no `with` block, such
as `Qt.CQLabel(...)`, is a leaf.

The nesting mirrors the Qt structure you would build by hand: a main window
holds a central `QWidget`, which holds a layout, which holds the widgets.
PyRolyze picks the obvious place for each child. When the obvious place is not
the one you want (a grid cell, a status bar, a menu bar), you say so with
`mount(...)`; that is covered in
[Layout and mount points](layout-and-mount-points.md).

!!! tip "Ordinary context managers still work"
    `with something as name:` is plain Python and behaves as usual. Only the
    form **without** `as` is the PyRolyze "put children inside" syntax.

A component does not have to produce a single widget. It can produce several
siblings, and they all go into whatever container it is called in. The
`settings` component further down adds two check boxes at once.

## Showing and hiding parts: `if`

Use a normal `if` / `elif` / `else`. Whatever the taken branch creates is
shown; whatever the other branch created earlier is removed.

The next example shows a short to-do list. It keeps its list of items in GRIP,
the state library PyRolyze apps use (it is explained properly in
[State](state.md)). For this page all you need to know is: `use_grip(ITEMS)`
reads the current list, and when the model changes the list, the component
runs again with the new value.

```python
#@pyrolyze
from grip_core import Grip, Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, install_grip_session, use_grip
from pyrolyze.api import keyed, pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root

ITEMS: Grip[tuple[str, ...]] = define_grip("Todo.Items", ())


class TodoModel:
    """Owns the list of items and the ways to change it."""

    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.items = create_atom_value_tap(ITEMS, initial=("milk", "eggs", "bread"))
        self.grok.main_home_context.register_tap(self.items)

    def remove(self, item: str) -> None:
        self.items.update(lambda items: tuple(i for i in items if i != item))

    def reverse(self) -> None:
        self.items.update(lambda items: items[::-1])

    def close(self) -> None:
        self.grok.close()


@pyrolyze
def todo_row(model: TodoModel, item: str) -> None:
    with Qt.CQWidget():
        with Qt.CQHBoxLayout():
            Qt.CQLabel(item)
            Qt.CQPushButton("Done", on_clicked=lambda: model.remove(item))


@pyrolyze
def todo_list(model: TodoModel) -> None:
    items = use_grip(ITEMS)
    with Qt.CQMainWindow(windowTitle="To do", minimumWidth=260):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                if items:
                    Qt.CQLabel(f"{len(items)} things to do")
                    for item in keyed(items, key=lambda i: i):
                        todo_row(model, item)
                    Qt.CQPushButton("Reverse", on_clicked=model.reverse)
                else:
                    Qt.CQLabel("All done!")


def main() -> int:
    model = TodoModel()
    root = mount_root(
        todo_list,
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

In short: `ITEMS` names a piece of shared state, the list of to-do items.
`TodoModel` creates the store that holds it (the `Grok`), puts the starting
list in it, and offers `remove` and `reverse` to change it. The
`configure_store=` line in `main` connects that store to the app, and
`use_grip(ITEMS)` reads the list and re-runs `todo_list` whenever it changes.
[State](state.md) walks through each of these lines.

`on_clicked=` connects the button's `clicked` signal to a Python callable;
see [Events and input](events-and-input.md) for more.

Run it with `python -m todo_list`. It starts as "3 things to do" followed by
milk, eggs and bread, each with a **Done** button, and a **Reverse** button at
the bottom. Click **Done** on every row and the whole list is replaced by
"All done!": the `if items:` branch is removed and the `else:` branch appears.

## Repeating parts: `for` with `keyed`

To show one row per item, loop over the items. In a component, every `for`
loop must wrap its items in `keyed(...)` and say how to tell items apart:

```python
for item in keyed(items, key=lambda i: i):
    todo_row(model, item)
```

The **key** is a value that identifies each item and stays the same while the
item exists. Here the item text is the key. In a real app you would usually use
a record id, for example `key=lambda task: task.id`.

### Why keys matter

Keys are how PyRolyze knows which row is which when the list changes:

- **Reordering keeps the widgets.** Click **Reverse** in the example. The rows
  move to bread, eggs, milk, but they are the same `QLabel` and `QPushButton`
  objects as before, just moved. Anything the user had done to them (focus,
  scroll position, a half-typed entry) stays with the right row.
- **Removing an item removes only its row.** Click **Done** next to "eggs".
  The eggs row is destroyed; the milk and bread rows are left alone.
- **Adding an item creates only the new row.** The example has no **Add**
  button, but if the model gained an `add` method, the existing rows would
  be left alone and one new row would appear.

Without keys, a list change would have no reliable way to match old rows to
new ones, so PyRolyze refuses to compile an unkeyed loop:

```text
PYR-E-MISSING-KEY: Mutable loop must use keyed(items, key=...)
```

!!! warning "Keys must be unique"
    Two items with the same key in one loop raise `DuplicateKeyError` when the
    list is rendered. In the example above, adding "milk" twice would do that.
    The error appears in the log (or console) when the update is processed,
    and the list stops updating; your code that changed the state does not
    get the exception. Pick a key that really is unique, such as an id.

List comprehensions are fine anywhere in a component, for example
`labels = [x.upper() for x in items]` or passing `items=[...]` to a combo box.
The `keyed` rule applies only to `for` statements.

## Reusable pieces that take other components

Sometimes you want a reusable frame (a panel, a card, a dialog body) and let
the caller decide what goes inside. Pass the inner component as an argument,
typed as `ComponentRef`:

```python
#@pyrolyze
from pyrolyze.api import ComponentRef, pyrolyze, pyrolyze_slotted
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root


@pyrolyze_slotted
def initials(name: str) -> str:
    return "".join(part[0] for part in name.split()).upper()


@pyrolyze
def panel(title: str, body: ComponentRef[[]]) -> None:
    with Qt.CQGroupBox(title):
        with Qt.CQVBoxLayout():
            body()


@pyrolyze
def about() -> None:
    short = initials("Ada Lovelace")
    Qt.CQLabel(f"Written by {short}")


@pyrolyze
def settings() -> None:
    Qt.CQCheckBox("Dark mode")
    Qt.CQCheckBox("Show hints")


@pyrolyze
def app() -> None:
    with Qt.CQMainWindow(windowTitle="Panels"):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                panel("About", about)
                panel("Settings", settings)


def main() -> int:
    root = mount_root(app)
    try:
        return root.host.exec()
    finally:
        root.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

This shows two group boxes: "About" with the label "Written by AL", and
"Settings" with two check boxes.

- `ComponentRef[[]]` means "a component that takes no arguments". For a
  component that takes a string, write `ComponentRef[[str]]`.
- `panel` calls `body()` wherever it wants the content to go.
- The caller can choose the content at run time, for example
  `panel("Main", greeting if polite else farewell)`. When the choice changes,
  the old content is removed and the new content appears inside the panel.

### Your own `with` containers

You can use your own component with `with`. In this single-widget example,
the widget becomes the container and receives everything inside the
`with` block.

```python
#@pyrolyze
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root


@pyrolyze
def panel(title: str) -> None:
    Qt.CQGroupBox(title=title)


@pyrolyze
def app() -> None:
    with Qt.CQMainWindow(windowTitle="Panels"):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                with panel("About"):
                    with Qt.CQVBoxLayout():
                        Qt.CQLabel("Written by AL")
                with panel("Settings"):
                    with Qt.CQVBoxLayout():
                        Qt.CQCheckBox("Dark mode")
                        Qt.CQCheckBox("Show hints")


def main() -> int:
    root = mount_root(app)
    try:
        return root.host.exec()
    finally:
        root.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

- `panel` makes one widget, a group box. The `with panel(...)` block puts its
  contents inside it (here, a layout with the label or check boxes).
- If the component itself already puts something inside its widget, the
  `with` block's contents come after it.
- An authored container can emit several sibling widgets in Qt and Tk. Its
  roots must come from direct widget emissions or component calls. A keyed loop
  or mount directive can supply content inside a root. The enclosing parent
  still determines which roots it can attach.
- Expose destinations to the caller with `advertise_mount(..., expose=True)`.
  Plain content uses the exposed default, or a unique root with ordinary native
  defaults. See [authored container mounts](layout-and-mount-points.md#authored-container-mounts)
  for named destinations and nested forwarding. For a complete example,
  [move a counter between two regions](composite-panels.md) while keeping
  its value.
- Use `with` when the caller writes the content inline. Use a `ComponentRef`
  argument, as above, when the caller wants to pass a ready-made component.

### Helper functions

You can call ordinary Python functions from a component, for formatting,
filtering, or anything else. They simply run each time the component runs.

If a helper is expensive, mark it `@pyrolyze_slotted`, like `initials` above.
PyRolyze then remembers its result and only calls it again when its arguments
change. Write the call as its own assignment (`short = initials(name)`). If the
call is buried inside a bigger expression, the caching may not apply.

## What runs again when something changes

When a value a component reads changes (a grip it uses, or one of its
arguments), PyRolyze runs that component again. Child components that get the
same arguments as last time are usually skipped. The widgets themselves are kept: a
label whose text changed is the same `QLabel` with new text, not a new label.
Widgets are normally created or destroyed only when an `if` branch switches or
a keyed item comes or goes. (A few props that Qt can only set when a widget is
created, such as a combo box's `items`, also replace the widget when they
change.) See [How PyRolyze works](../concepts/how-it-works.md) for the full
picture. So write a component body as a cheap description of the
screen, and keep slow work and side effects (file or network access, changing
state) out of it; put them in event handlers, your model, or the hooks on
[Lifecycle and native widgets](lifecycle-and-native-widgets.md).

## Rules for component modules

PyRolyze reads your component code ahead of time, so a few Python forms are
not allowed in a component body. Most of these are reported when the module is
imported, naming the file and line; a few only show up when the component
runs, as noted in the table.

| Rule | What to do instead |
| --- | --- |
| `#@pyrolyze` must be on line 1 or 2 of the module. | Put it first, before any docstring. If it is missing or too low, the import succeeds but you get `PyrolyzeNotCompiledError` when the component first runs. |
| All imports come first, before any other code. | Put constants such as `ITEMS = ...` after the last import. |
| Every `for` needs `keyed(items, key=...)`; `for ... else` is not allowed. | See [above](#repeating-parts-for-with-keyed). |
| No `while`, `try`/`except`, `match`, `async for` or `async with` in a component body. | Do that work in a plain helper function or in your model, and call it. |
| No `@pyrolyze` function defined inside another one. | Define all components at module level. |
| Hooks such as `use_grip(...)` must be the right-hand side of an assignment. | `items = use_grip(ITEMS)`, then use `items`. **Warning:** if you use it inline, you get no error; the widget shows a strange internal object instead of your value. |
| A component used as `with my_component(...):` must emit at least one eligible root. | Emit widgets directly or through component calls. With several roots, expose a default destination when more than one root can accept plain content. |

!!! tip "Tk works the same way"
    Components, arguments, `if`, `for` with `keyed`, and `ComponentRef` work
    the same with the Tk backend. The widgets and how they are arranged
    differ: Tk uses frames with pack or grid instead of Qt layouts, so the
    examples above cannot be ported just by renaming widgets. See
    [Backends](backends.md).

## Further reading

The precise rules for components, cached helpers and plain functions, and the
other type annotations, are in the reference pages
[Components, containers and function semantics](../user/Components_Containers_And_Function_Semantics.md)
and [Decorators and annotations](../user/Decorators_And_Annotations.md).

**Next:** [State](state.md)
