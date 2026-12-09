# Your first app

In this tutorial you build a small todo list with PyRolyze and Qt. You start
with a static window and add one idea at a time:

1. A static window
2. Components with parameters
3. App state with GRIP
4. Handling input
5. Derived values
6. A keyed list you can remove items from

When you are done, the app looks like this:

![The finished todo app: a text field with an Add button, three todo rows with Done buttons, and a "3 things to do" summary](../assets/images/first-app.png)

You need PyRolyze, the Qt backend and GRIP installed. If you have not done that
yet, follow [Installation](installation.md) first.

## How to run each step

Save each step as `todo_app.py` (replacing the previous step) and run it from
the folder that contains it:

```bash
python -m todo_app
```

!!! warning "Use `python -m`, not `python todo_app.py`"
    PyRolyze compiles a module when it is **imported**, and only if
    `#@pyrolyze` is on its first or second line. `python todo_app.py` runs the
    file as a script without importing it, so you get a
    `PyrolyzeNotCompiledError`. `python -m todo_app` imports it, so it works.

Close the window to quit.

## Step 1: A static window

Start with a window that only shows things:

```python
#@pyrolyze
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root


@pyrolyze
def todo_app() -> None:
    with Qt.CQMainWindow(windowTitle="Todo", minimumWidth=320):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                Qt.CQLabel("My todo list")
                with Qt.CQWidget():
                    with Qt.CQHBoxLayout():
                        Qt.CQLineEdit(placeholderText="What needs doing?")
                        Qt.CQPushButton("Add")
                Qt.CQLabel("Buy milk")
                Qt.CQLabel("Walk the dog")


def main() -> int:
    root = mount_root(todo_app)
    try:
        return root.host.exec()
    finally:
        root.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

Here is what each part does:

- **`#@pyrolyze`** on the first line tells PyRolyze to compile this module.
- **`@pyrolyze`** marks `todo_app` as a *component*: a function that describes
  part of your UI.
- **`Qt.CQ...`** are ready-made wrappers for Qt widgets and layouts.
  `Qt.CQLabel` makes a `QLabel`, `Qt.CQPushButton` makes a `QPushButton`, and so
  on. Their keyword arguments are the Qt properties you already know, such as
  `windowTitle` and `placeholderText`.
- **`with` blocks** nest widgets. Everything inside
  `with Qt.CQVBoxLayout():` is added to that vertical layout, top to bottom. A
  layout inside a `Qt.CQWidget` becomes that widget's layout, and a widget
  inside a `Qt.CQMainWindow` becomes its central widget.
- **`mount_root(todo_app)`** builds the window from your component and
  returns a root object. `root.host.exec()` shows the window and runs the Qt
  event loop. `root.close()` tears everything down when the loop ends.

Notice that you pass the component itself to `mount_root`. You do not call
`todo_app()` yourself.

## Step 2: Components with parameters

The todo rows and the input bar are good candidates for their own components.
A component is just a decorated function, and its parameters work like the
inputs of a widget:

```python
@pyrolyze
def new_todo_bar() -> None:
    with Qt.CQWidget():
        with Qt.CQHBoxLayout():
            Qt.CQLineEdit(placeholderText="What needs doing?")
            Qt.CQPushButton("Add")


@pyrolyze
def todo_row(text: str) -> None:
    with Qt.CQWidget():
        with Qt.CQHBoxLayout():
            Qt.CQLabel(text)
            Qt.CQPushButton("Done")


@pyrolyze
def todo_app(title: str) -> None:
    with Qt.CQMainWindow(windowTitle=title, minimumWidth=320):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                Qt.CQLabel(title)
                new_todo_bar()
                todo_row("Buy milk")
                todo_row("Walk the dog")


def main() -> int:
    root = mount_root(todo_app, "My todo list")
    try:
        return root.host.exec()
    finally:
        root.close()
```

The imports at the top and the `if __name__ == "__main__":` block at the
bottom are the same as in step 1.

- You call a component from another component like a normal function:
  `todo_row("Buy milk")`. Whatever it creates is placed where you called it, so
  each row lands in the vertical layout.
- `todo_app` now takes a `title`. Extra arguments to `mount_root` are passed to
  your component: `mount_root(todo_app, "My todo list")`. Pass them by
  position; `mount_root` does not forward keyword arguments.
- Splitting the UI into small components with clear parameters keeps each
  piece easy to read and reuse. [Components](../guide/components.md) covers
  them in more depth.

## Step 3: App state with GRIP

So far the list is hard-coded. Real apps keep their data in *state* and
redraw when it changes. In PyRolyze you keep app state in
[GRIP](../guide/state.md). There are three ideas:

- A **grip** is a named, typed slot for a value, such as "the todo items". You
  define it once with `define_grip(name, default)`.
- A **tap** provides the value for a grip. An *atom* tap simply holds a value
  that you can `set` or `update`.
- A **`Grok`** is the GRIP engine for your app. It has two contexts you use
  here: a *home* context, where your app provides data by registering taps,
  and a *presentation* context inside it, where the UI reads that data.

A component reads a grip with `use_grip(grip, context)`, passing the
presentation context. When the value changes, the component runs again and
the UI updates.

`define_grip` adds each grip to a shared registry, `GRIP_DEFAULT_REGISTRY`.
Create the `Grok` with that same registry so it knows about your grips.

Put the data in a small model class. The model owns the `Grok` and the taps,
and offers methods such as `add` for the UI to call.

!!! tip "Copy the pattern for now"
    This step has several new names at once. You do not need to understand all
    of them yet: copy the model as it is, and [State with GRIP](../guide/state.md)
    explains each piece when you are ready.

Here is the whole of step 3:

```python
#@pyrolyze
from dataclasses import dataclass

from grip_core import Grip, GripContext, Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, use_grip
from pyrolyze.api import keyed, pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root


@dataclass(frozen=True)
class Todo:
    id: int
    text: str


class TodoGrips:
    ITEMS: Grip[tuple[Todo, ...]] = define_grip("Todo.Items", ())


class TodoModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.context: GripContext = self.grok.main_presentation_context
        self.items = create_atom_value_tap(
            TodoGrips.ITEMS,
            initial=(Todo(1, "Buy milk"), Todo(2, "Walk the dog")),
        )
        home = self.grok.main_home_context
        home.register_tap(self.items)
        self._next_id = 3

    def add(self, text: str) -> None:
        todo = Todo(self._next_id, text)
        self._next_id += 1
        self.items.update(lambda items: items + (todo,))

    def close(self) -> None:
        self.grok.close()


@pyrolyze
def new_todo_bar(model: TodoModel) -> None:
    with Qt.CQWidget():
        with Qt.CQHBoxLayout():
            Qt.CQLineEdit(placeholderText="What needs doing?")
            Qt.CQPushButton("Add", on_clicked=lambda: model.add("Something new"))


@pyrolyze
def todo_row(text: str) -> None:
    with Qt.CQWidget():
        with Qt.CQHBoxLayout():
            Qt.CQLabel(text)
            Qt.CQPushButton("Done")


@pyrolyze
def todo_app(model: TodoModel) -> None:
    items = use_grip(TodoGrips.ITEMS, model.context)
    with Qt.CQMainWindow(windowTitle="Todo", minimumWidth=320):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                Qt.CQLabel("My todo list")
                new_todo_bar(model)
                for todo in keyed(items, key=lambda t: t.id):
                    todo_row(todo.text)


def main() -> int:
    model = TodoModel()
    root = mount_root(todo_app, model)
    try:
        return root.host.exec()
    finally:
        root.close()
        model.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

Run it and click **Add** a few times. A "Something new" row appears each time.

What happened:

1. The **Add** button's `on_clicked` handler calls `model.add(...)`.
2. `model.add` updates the atom tap with a new tuple of items.
3. `todo_app` reads the items with `use_grip`, so it runs again and draws the
   new row.

```mermaid
flowchart LR
    A["Button click"] --> B["model.add()"]
    B --> C["items tap<br/>update"]
    C --> D["use_grip(ITEMS)"]
    D --> E["todo_app runs again<br/>new row appears"]
```

A few details worth knowing:

- **Handlers are props named `on_<signal>`.** `on_clicked` is connected to the
  button's `clicked` signal.
- **Store immutable values.** The model builds a *new* tuple instead of
  changing the old one, so GRIP sees a new value.
- **The component never changes state while it draws.** It reads with
  `use_grip`, and handlers call model methods later. Keep it that way.
- **Write `use_grip` as its own assignment** at the top of the component, as
  shown, not inside an f-string or another expression. PyRolyze needs to see
  the call on its own line so that it can run the component again when the
  value changes.
- **Loops need keys.** Every `for` loop in a component must go through
  `keyed(items, key=...)`, so PyRolyze can tell the rows apart. Step 6 shows why
  this matters.
- **Define grips once, at module level.** Defining the same grip name twice
  raises `DuplicateGrip`.
- **Close the `Grok`** when you are done, as `main` does with `model.close()`.

!!! note "Why not `use_state` or `use_effect`?"
    PyRolyze also has `use_state` and `use_effect` hooks, but we recommend
    you do not use them at all. Put every piece of state, including small
    details such as "is this panel expanded", in a GRIP tap. Your components
    then only read grips and call model methods, any other view can use the
    same state, and you can swap in a mock data provider without changing the
    view code. The cost is small: a grip definition and a tap. See
    [Why we recommend GRIP for all state](../guide/state.md#why-we-recommend-grip-for-all-state).

## Step 4: Handling input

Now make the text field do something. Add a second grip, `DRAFT`, for the
text being typed, and two model methods:

```python
class TodoGrips:
    ITEMS: Grip[tuple[Todo, ...]] = define_grip("Todo.Items", ())
    DRAFT: Grip[str] = define_grip("Todo.Draft", "")


class TodoModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.context: GripContext = self.grok.main_presentation_context
        self.items = create_atom_value_tap(
            TodoGrips.ITEMS,
            initial=(Todo(1, "Buy milk"), Todo(2, "Walk the dog")),
        )
        self.draft = create_atom_value_tap(TodoGrips.DRAFT, initial="")
        home = self.grok.main_home_context
        home.register_tap(self.items)
        home.register_tap(self.draft)
        self._next_id = 3

    def set_draft(self, text: str) -> None:
        self.draft.set(text)

    def add_draft(self) -> None:
        text = self.draft.get().strip()
        if not text:
            return
        todo = Todo(self._next_id, text)
        self._next_id += 1
        self.items.update(lambda items: items + (todo,))
        self.draft.set("")

    def close(self) -> None:
        self.grok.close()
```

Then connect the text field and the button to them:

```python
@pyrolyze
def new_todo_bar(model: TodoModel) -> None:
    draft = use_grip(TodoGrips.DRAFT, model.context)
    with Qt.CQWidget():
        with Qt.CQHBoxLayout():
            Qt.CQLineEdit(
                text=draft,
                placeholderText="What needs doing?",
                on_textEdited=model.set_draft,
                on_returnPressed=model.add_draft,
            )
            Qt.CQPushButton("Add", on_clicked=model.add_draft)
```

The rest of the file is the same as step 3. Type a todo and press **Enter** or
click **Add**. The new row appears and the field clears.

This is a **controlled** text field. Two things work together:

- `text=draft` says "the field shows the draft".
- `on_textEdited=model.set_draft` copies each edit the user makes back into
  the draft. Qt passes the new text to the handler.

Because the field always shows the draft, the model is in charge. When
`add_draft` sets the draft to `""`, the field clears by itself. You never touch
the `QLineEdit` directly.

!!! warning "Always feed a controlled value back"
    If you set `text=` but your handler does not update the value it comes
    from, the field is locked: whatever the user types is put back to the
    declared text. The same applies to `value=` on spin boxes and sliders and
    `checked=` on check boxes. If you do not want PyRolyze to control a field,
    leave the property out.

`on_textEdited` fires only for edits made by the user, which is what you
want here. `on_returnPressed` fires when the user presses Enter in the field.
See [Events and input](../guide/events-and-input.md) for the other handlers.

## Step 5: Derived values

Two things in the UI can be *computed* from the state you already have:

- a summary such as "3 things to do", from the items;
- whether **Add** should be enabled, from the draft.

You could compute these inside the components. Putting them in a **function
tap** keeps the logic in your model, where any component can read it and you
can test it without a window. A function tap reads some grips and provides
others.

Add two grips and a function that computes them:

```python
class TodoGrips:
    ITEMS: Grip[tuple[Todo, ...]] = define_grip("Todo.Items", ())
    DRAFT: Grip[str] = define_grip("Todo.Draft", "")
    SUMMARY: Grip[str] = define_grip("Todo.Summary", "")
    CAN_ADD: Grip[bool] = define_grip("Todo.CanAdd", False)


def summarize(args: FunctionTapComputeArgs) -> dict:
    items = args.get_home_param(TodoGrips.ITEMS)
    draft = args.get_home_param(TodoGrips.DRAFT)
    if not items:
        summary = "Nothing to do"
    elif len(items) == 1:
        summary = "1 thing to do"
    else:
        summary = f"{len(items)} things to do"
    return {TodoGrips.SUMMARY: summary, TodoGrips.CAN_ADD: bool(draft.strip())}
```

GRIP calls `summarize` with an `args` object. `args.get_home_param(grip)`
returns the current value of each grip listed in `home_param_grips` below.

Replace the `grip_core` import at the top of the file, so it also brings in
`create_function_tap` and `FunctionTapComputeArgs`:

```python
from grip_core import (
    FunctionTapComputeArgs,
    Grip,
    GripContext,
    Grok,
    create_atom_value_tap,
    create_function_tap,
)
```

Then, in `TodoModel.__init__`, add one more `register_tap` call right after
`home.register_tap(self.draft)`:

```python
        home.register_tap(self.draft)
        home.register_tap(
            create_function_tap(
                provides=[TodoGrips.SUMMARY, TodoGrips.CAN_ADD],
                home_param_grips=[TodoGrips.ITEMS, TodoGrips.DRAFT],
                compute=summarize,
            )
        )
        self._next_id = 3
```

- `provides` lists the grips this tap produces.
- `home_param_grips` lists the grips it reads. Whenever one of them changes,
  GRIP calls `compute` again.
- `compute` returns a dictionary with a value for each grip it provides.

Components read derived grips exactly like any other grip:

```python
@pyrolyze
def new_todo_bar(model: TodoModel) -> None:
    draft = use_grip(TodoGrips.DRAFT, model.context)
    can_add = use_grip(TodoGrips.CAN_ADD, model.context)
    with Qt.CQWidget():
        with Qt.CQHBoxLayout():
            Qt.CQLineEdit(
                text=draft,
                placeholderText="What needs doing?",
                on_textEdited=model.set_draft,
                on_returnPressed=model.add_draft,
            )
            Qt.CQPushButton("Add", enabled=can_add, on_clicked=model.add_draft)
```

```python
@pyrolyze
def todo_app(model: TodoModel) -> None:
    items = use_grip(TodoGrips.ITEMS, model.context)
    summary = use_grip(TodoGrips.SUMMARY, model.context)
    with Qt.CQMainWindow(windowTitle="Todo", minimumWidth=320):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                Qt.CQLabel("My todo list")
                new_todo_bar(model)
                for todo in keyed(items, key=lambda t: t.id):
                    todo_row(todo.text)
                Qt.CQLabel(summary)
```

Now **Add** is greyed out while the field is empty or holds only spaces, and
the summary under the list counts your todos. Notice that `new_todo_bar` reads
its own grips. A component can read whatever it needs, so you do not have to
pass every value down from the top.

!!! tip "In tests, wait for the screen to update"
    The window redraws on the next pass of the Qt event loop, not inside your
    handler. If you check a label from a test, wait for it to change.
    [Testing](../guide/testing.md#step-4-wait-for-updates) shows how.

## Step 6: Removing items, and why keys matter

Finally, make the **Done** buttons work. Add a `remove` method to the model:

```python
    def remove(self, todo_id: int) -> None:
        self.items.update(lambda items: tuple(t for t in items if t.id != todo_id))
```

Give `todo_row` the whole `Todo` and the model, so its button knows what to
remove:

```python
@pyrolyze
def todo_row(todo: Todo, model: TodoModel) -> None:
    with Qt.CQWidget():
        with Qt.CQHBoxLayout():
            Qt.CQLabel(todo.text)
            Qt.CQPushButton("Done", on_clicked=lambda: model.remove(todo.id))
```

And pass them in from the loop:

```python
                for todo in keyed(items, key=lambda t: t.id):
                    todo_row(todo, model)
```

Click **Done** on any row and it disappears. The summary updates too.

This is where `keyed` earns its place. The key, `t.id`, is how PyRolyze
recognises each row from one update to the next:

- When you remove "Walk the dog", PyRolyze removes **only** that row's
  widgets. The other rows keep their existing Qt widgets; nothing is rebuilt.
- If the list is reordered, rows move with their keys instead of being
  recreated.
- Because each row keeps its own widgets, anything those widgets hold (such as
  keyboard focus) stays with the right item.

Pick a key that is unique and stable for each item, such as a database id. The
text of a todo is a poor key, because two todos can have the same text.

## The full program

Here is the finished app in one file:

```python
#@pyrolyze
from dataclasses import dataclass

from grip_core import (
    FunctionTapComputeArgs,
    Grip,
    GripContext,
    Grok,
    create_atom_value_tap,
    create_function_tap,
)
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, use_grip
from pyrolyze.api import keyed, pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root


@dataclass(frozen=True)
class Todo:
    id: int
    text: str


class TodoGrips:
    ITEMS: Grip[tuple[Todo, ...]] = define_grip("Todo.Items", ())
    DRAFT: Grip[str] = define_grip("Todo.Draft", "")
    SUMMARY: Grip[str] = define_grip("Todo.Summary", "")
    CAN_ADD: Grip[bool] = define_grip("Todo.CanAdd", False)


def summarize(args: FunctionTapComputeArgs) -> dict:
    items = args.get_home_param(TodoGrips.ITEMS)
    draft = args.get_home_param(TodoGrips.DRAFT)
    if not items:
        summary = "Nothing to do"
    elif len(items) == 1:
        summary = "1 thing to do"
    else:
        summary = f"{len(items)} things to do"
    return {TodoGrips.SUMMARY: summary, TodoGrips.CAN_ADD: bool(draft.strip())}


class TodoModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.context: GripContext = self.grok.main_presentation_context
        self.items = create_atom_value_tap(
            TodoGrips.ITEMS,
            initial=(Todo(1, "Buy milk"), Todo(2, "Walk the dog")),
        )
        self.draft = create_atom_value_tap(TodoGrips.DRAFT, initial="")
        home = self.grok.main_home_context
        home.register_tap(self.items)
        home.register_tap(self.draft)
        home.register_tap(
            create_function_tap(
                provides=[TodoGrips.SUMMARY, TodoGrips.CAN_ADD],
                home_param_grips=[TodoGrips.ITEMS, TodoGrips.DRAFT],
                compute=summarize,
            )
        )
        self._next_id = 3

    def set_draft(self, text: str) -> None:
        self.draft.set(text)

    def add_draft(self) -> None:
        text = self.draft.get().strip()
        if not text:
            return
        todo = Todo(self._next_id, text)
        self._next_id += 1
        self.items.update(lambda items: items + (todo,))
        self.draft.set("")

    def remove(self, todo_id: int) -> None:
        self.items.update(lambda items: tuple(t for t in items if t.id != todo_id))

    def close(self) -> None:
        self.grok.close()


@pyrolyze
def new_todo_bar(model: TodoModel) -> None:
    draft = use_grip(TodoGrips.DRAFT, model.context)
    can_add = use_grip(TodoGrips.CAN_ADD, model.context)
    with Qt.CQWidget():
        with Qt.CQHBoxLayout():
            Qt.CQLineEdit(
                text=draft,
                placeholderText="What needs doing?",
                on_textEdited=model.set_draft,
                on_returnPressed=model.add_draft,
            )
            Qt.CQPushButton("Add", enabled=can_add, on_clicked=model.add_draft)


@pyrolyze
def todo_row(todo: Todo, model: TodoModel) -> None:
    with Qt.CQWidget():
        with Qt.CQHBoxLayout():
            Qt.CQLabel(todo.text)
            Qt.CQPushButton("Done", on_clicked=lambda: model.remove(todo.id))


@pyrolyze
def todo_app(model: TodoModel) -> None:
    items = use_grip(TodoGrips.ITEMS, model.context)
    summary = use_grip(TodoGrips.SUMMARY, model.context)
    with Qt.CQMainWindow(windowTitle="Todo", minimumWidth=320):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                Qt.CQLabel("My todo list")
                new_todo_bar(model)
                for todo in keyed(items, key=lambda t: t.id):
                    todo_row(todo, model)
                Qt.CQLabel(summary)


def main() -> int:
    model = TodoModel()
    root = mount_root(todo_app, model)
    try:
        return root.host.exec()
    finally:
        root.close()
        model.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

## What you learned

- A **component** is a `@pyrolyze` function in a `#@pyrolyze` module. It
  describes widgets with `with` blocks and calls other components like
  functions.
- **`mount_root`** turns a component into a running window.
- **GRIP** holds app state: grips name the values, taps provide them, and
  components read them with `use_grip`. Handlers call model methods that
  update taps.
- A **controlled field** shows a value from state and writes every edit back.
- **Function taps** compute derived values from other grips.
- **`keyed`** loops let PyRolyze keep each row's widgets as the list changes.

Want the same app in Tk instead? The ideas carry over directly; see
[Backends](../guide/backends.md).

For complete applications built the same way, see the [Demos](demos.md).

**Next:** [Components](../guide/components.md)
