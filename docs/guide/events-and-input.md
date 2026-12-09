# Events and input

Buttons get clicked, text gets typed, boxes get ticked. This page shows you
how to react to those events and how to keep input widgets in step with your
app's state.

You will learn how to:

- run your code when the user clicks, ticks, picks or drags,
- find the event names a widget offers and what arguments they pass,
- show a value in a field *and* let the user edit it,
- build a form that checks its input as you type,
- handle the keyboard and double-clicks,
- do the same on Tk.

The examples keep their state in GRIP, as described in
[State with GRIP](state.md). Each one is a complete program. Save it under the
name given and run it with `python -m <name>` from the folder that holds it.

## Your first handlers

Save this as `events_tour.py` and run `python -m events_tour`. The lines
that matter on this page are the four `on_...=` props inside `events_tour`.
The rest (the grip, the model class and `main`) is the same GRIP setup you saw
in [State with GRIP](state.md).

```python
#@pyrolyze
from grip_core import Grip, Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, install_grip_session, use_grip
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root
# PySide6's own Qt namespace (for enums); renamed because `Qt` is the widget library above.
from PySide6.QtCore import Qt as QtNs

LAST_EVENT: Grip[str] = define_grip("Tour.LastEvent", "nothing yet")


class TourModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.last_event = create_atom_value_tap(LAST_EVENT, initial="nothing yet")
        self.grok.main_home_context.register_tap(self.last_event)

    # One intent method per event. Each receives the signal's arguments.
    def clicked(self) -> None:
        self.last_event.set("button clicked")

    def toggled(self, checked: bool) -> None:
        self.last_event.set(f"checkbox is now {'on' if checked else 'off'}")

    def color_chosen(self, text: str) -> None:
        self.last_event.set(f"colour picked: {text}")

    def slider_moved(self, value: int) -> None:
        self.last_event.set(f"slider at {value}")

    def close(self) -> None:
        self.grok.close()


@pyrolyze
def events_tour(model: TourModel) -> None:
    last_event = use_grip(LAST_EVENT)
    with Qt.CQWidget(windowTitle="Events tour", minimumWidth=280):
        with Qt.CQVBoxLayout():
            Qt.CQPushButton("Click me", on_clicked=model.clicked)
            Qt.CQCheckBox("Enable notifications", on_toggled=model.toggled)
            Qt.CQComboBox(items=["red", "green", "blue"], on_textActivated=model.color_chosen)
            Qt.CQSlider(QtNs.Orientation.Horizontal, maximum=10, on_valueChanged=model.slider_moved)
            Qt.CQLabel(f"Last event: {last_event}")


def main() -> int:
    model = TourModel()
    root = mount_root(
        events_tour,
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

Click the button, tick the box, pick a colour or drag the slider. The label
at the bottom tells you what happened.

Every event is a prop whose name starts with `on_`. You pass it a function,
and PyRolyze calls that function when the event fires:

```python
Qt.CQPushButton("Click me", on_clicked=model.clicked)
```

The pattern is always the same:

1. The widget calls a **model method**, here `model.clicked`.
2. The method changes a **tap**, here `self.last_event.set(...)`.
3. Every component that reads that grip draws again.

Your handlers never touch the widgets. They change state, and the screen
follows.

!!! tip "Pass the method, don't call it"
    Write `on_clicked=model.clicked`, not `on_clicked=model.clicked()`. The
    second form calls the method every time the component draws, instead of
    when the button is clicked.

## Event names and their arguments

On Qt widgets, each `on_` prop is named after a Qt signal: the `clicked`
signal becomes `on_clicked`, `textEdited` becomes `on_textEdited`. Your
handler receives whatever the signal sends:

| Widget | Common events | Your handler receives |
| --- | --- | --- |
| `CQPushButton` | `on_clicked`, `on_pressed`, `on_released` | nothing |
| `CQCheckBox`, `CQRadioButton` | `on_toggled` | `checked: bool` |
| `CQLineEdit` | `on_textEdited`, `on_textChanged` | `text: str` |
| `CQLineEdit` | `on_returnPressed`, `on_editingFinished` | nothing |
| `CQComboBox` | `on_currentTextChanged`, `on_textActivated` | `text: str` |
| `CQComboBox` | `on_currentIndexChanged`, `on_activated` | `index: int` |
| `CQSpinBox`, `CQSlider` | `on_valueChanged` | `value: int` |
| `CQSlider` | `on_sliderMoved` | `value: int` |
| `CQListWidget` | `on_itemDoubleClicked`, `on_itemClicked` | the `QListWidgetItem` |
| `CQListWidget` | `on_currentRowChanged` | `row: int` |
| `CQAction` (menu item) | `on_triggered` | nothing |

That is not the full list. To see every event a widget offers, ask Python:

```python
import inspect

from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt

params = inspect.signature(Qt.CQLineEdit).parameters
print([name for name in params if name.startswith("on_")])
```

It prints:

```text
['on_cursorPositionChanged', 'on_editingFinished', 'on_inputRejected', 'on_returnPressed', 'on_selectionChanged', 'on_textChanged', 'on_textEdited', 'on_mount', 'on_unmount']
```

Your editor's autocomplete shows the same names. `on_mount` and `on_unmount`
are on every widget. They run when the widget is created and destroyed (see
[Lifecycle and native widgets](lifecycle-and-native-widgets.md)).

Some signals have a "user only" twin. Pick the one that matches what you
mean:

- `on_textEdited` fires only when the **user** types. `on_textChanged` also
  fires when your code changes the text.
- `on_textActivated` fires only when the **user** picks an item.
  `on_currentTextChanged` also fires when your code changes the current item.

The events tour uses `on_textActivated` because it reports what the user did.

!!! tip "Need extra data in the handler?"
    If several widgets share one method, wrap the call:
    `on_clicked=lambda: model.choose("red")`, or use `functools.partial`.

## Showing a value the user can edit

Most input widgets have a prop that sets what they show: `text=` on a line
edit, `checked=` on a check box, `value=` on a spin box or slider,
`currentText=` on a combo box. When you pass that prop, the widget is
**controlled**: it always shows the value you declared.

You met this in
[State with GRIP](state.md#text-fields-and-other-inputs). Here is why it works,
and what goes wrong without it.

A controlled field has a consequence that surprises everyone once. This
program shows a name in a field, but its handler only logs what was typed.
Save it as `locked_field.py` and run `python -m locked_field`:

```python
#@pyrolyze
from grip_core import Grip, Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, install_grip_session, use_grip
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root

NAME: Grip[str] = define_grip("Locked.Name", "")


class LockedModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.name = create_atom_value_tap(NAME, initial="Ada")
        self.grok.main_home_context.register_tap(self.name)

    def log_edit(self, text: str) -> None:
        print("user typed:", text)  # ...but never stores it

    def set_name(self, text: str) -> None:
        self.name.set(text)  # stores every edit

    def close(self) -> None:
        self.grok.close()


@pyrolyze
def locked_field(model: LockedModel) -> None:
    name = use_grip(NAME)
    with Qt.CQWidget(windowTitle="Locked field", minimumWidth=280):
        with Qt.CQVBoxLayout():
            # BUG: the field shows `name`, but the handler never changes `name`.
            Qt.CQLineEdit(text=name, on_textEdited=model.log_edit)
            Qt.CQLabel(f"name is {name!r}")


def main() -> int:
    model = LockedModel()
    root = mount_root(
        locked_field,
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

Type into that field and your letters vanish as soon as you type them. The
field looks locked. Here is why:

1. You declared `text=name`, and `name` is `"Ada"`.
2. The user types `x`. The handler `log_edit` runs, but it only prints. `name`
   is still `"Ada"`.
3. After the handler, PyRolyze puts the declared value back. The field shows
   `"Ada"` again.

The fix is to feed every edit back into the state the field shows. The model
already has a `set_name` method that stores the text in the tap. Change the
line edit to use it:

```python
Qt.CQLineEdit(text=name, on_textEdited=model.set_name)
```

Run it again. Now step 3 puts back the text the user just typed, and nothing
visibly happens: the edit sticks, the label follows, and the cursor stays
where it was.

!!! warning "No handler at all is worse"
    If you declare `text=name` and give no handler, typing seems to work at
    first. But the next time the component draws again for any other reason,
    the field is reset to `name` and the user's text is gone.

Each controlled prop pairs with an event that reports the user's change:

| Controlled prop | Widget | Feed it back from |
| --- | --- | --- |
| `text=` | `CQLineEdit` | `on_textEdited(text)` |
| `checked=` | `CQCheckBox` | `on_toggled(checked)` |
| `value=` | `CQSpinBox`, `CQSlider` | `on_valueChanged(value)` |
| `currentText=` | `CQComboBox` | `on_currentTextChanged(text)` |

If you don't need to control a widget, leave the prop out. The widget then
keeps whatever the user enters, and you can still listen to its events.

## The draft pattern: edit, then save

Often you don't want every keystroke to change the "real" value. You want the
user to type, then press **Save** or Return. Keep two grips: the saved value
and a draft. The field shows the draft.

Save this as `rename_form.py` and run `python -m rename_form`:

```python
#@pyrolyze
from grip_core import Grip, Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, install_grip_session, use_grip
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root

SAVED_NAME: Grip[str] = define_grip("Rename.SavedName", "")
DRAFT_NAME: Grip[str] = define_grip("Rename.DraftName", "")


class RenameModel:
    def __init__(self, name: str) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.saved = create_atom_value_tap(SAVED_NAME, initial=name)
        self.draft = create_atom_value_tap(DRAFT_NAME, initial=name)
        home = self.grok.main_home_context
        home.register_tap(self.saved)
        home.register_tap(self.draft)

    def edit_draft(self, text: str) -> None:
        self.draft.set(text)                  # keep every keystroke

    def save(self) -> None:
        self.saved.set(self.draft.get().strip())

    def revert(self) -> None:
        self.draft.set(self.saved.get())      # pushes the old text back into the field

    def close(self) -> None:
        self.grok.close()


@pyrolyze
def rename_form(model: RenameModel) -> None:
    saved = use_grip(SAVED_NAME)
    draft = use_grip(DRAFT_NAME)
    with Qt.CQWidget(windowTitle="Rename", minimumWidth=300):
        with Qt.CQVBoxLayout():
            Qt.CQLineEdit(
                text=draft,
                placeholderText="Type a name",
                on_textEdited=model.edit_draft,
                on_returnPressed=model.save,
            )
            with Qt.CQHBoxLayout():
                Qt.CQPushButton("Save", enabled=draft != saved, on_clicked=model.save)
                Qt.CQPushButton("Revert", enabled=draft != saved, on_clicked=model.revert)
            Qt.CQLabel(f"Saved name: {saved}")


def main() -> int:
    model = RenameModel("Ada")
    root = mount_root(
        rename_form,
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

What each piece does:

- `text=draft` with `on_textEdited=model.edit_draft` keeps the field and the
  `DRAFT_NAME` grip in step on every keystroke. You can type anywhere in the
  text; the cursor stays put.
- `on_returnPressed=model.save` and the **Save** button copy the draft into
  `SAVED_NAME`.
- **Revert** sets the draft from your code. Because the field is controlled,
  the new text appears in it at once.
- `enabled=draft != saved` greys out both buttons when there is nothing to
  save. Any prop can depend on state, not only the controlled ones.

!!! note "Changing the text in the handler"
    A handler may store something other than what was typed, for example
    `self.draft.set(text.upper())`. The field then shows the changed text,
    but the cursor jumps to the end. Do that kind of clean-up when saving
    instead, as `save` does with `.strip()`.

## Forms with validation

To check a form, compute the problems from the input with a **function tap**
(see [Derived values](state.md#derived-values)). The form shows the problems
and only enables the submit button when there are none.

Save this as `signup_form.py` and run `python -m signup_form`:

```python
#@pyrolyze
from grip_core import Grip, Grok, create_atom_value_tap, create_function_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, install_grip_session, use_grip
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root


USERNAME: Grip[str] = define_grip("Signup.Username", "")
AGE: Grip[int] = define_grip("Signup.Age", 18)
AGREED: Grip[bool] = define_grip("Signup.Agreed", False)
PROBLEMS: Grip[tuple] = define_grip("Signup.Problems", ())
STATUS: Grip[str] = define_grip("Signup.Status", "")


# `args` gives the current values of the home_param_grips listed in
# SignupModel below (see Derived values on the State with GRIP page).
def find_problems(args) -> dict:
    username = args.get_home_param(USERNAME)
    problems = []
    if len(username) < 3:
        problems.append("Username needs at least 3 characters.")
    if args.get_home_param(AGE) < 13:
        problems.append("You must be 13 or older.")
    if not args.get_home_param(AGREED):
        problems.append("Please accept the terms.")
    return {PROBLEMS: tuple(problems)}


class SignupModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.username = create_atom_value_tap(USERNAME, initial="")
        self.age = create_atom_value_tap(AGE, initial=18)
        self.agreed = create_atom_value_tap(AGREED, initial=False)
        self.status = create_atom_value_tap(STATUS, initial="")
        home = self.grok.main_home_context
        for tap in (self.username, self.age, self.agreed, self.status):
            home.register_tap(tap)
        home.register_tap(create_function_tap(
            provides=[PROBLEMS],
            home_param_grips=[USERNAME, AGE, AGREED],
            compute=find_problems,
        ))

    def edit_username(self, text: str) -> None:
        if " " in text:
            return                     # refuse the edit: the field snaps back
        self.username.set(text)

    def set_age(self, age: int) -> None:
        self.age.set(age)

    def set_agreed(self, agreed: bool) -> None:
        self.agreed.set(agreed)

    def submit(self) -> None:
        self.status.set(f"Welcome, {self.username.get()}!")

    def close(self) -> None:
        self.grok.close()


@pyrolyze
def signup_form(model: SignupModel) -> None:
    username = use_grip(USERNAME)
    age = use_grip(AGE)
    agreed = use_grip(AGREED)
    problems = use_grip(PROBLEMS)
    status = use_grip(STATUS)
    with Qt.CQWidget(windowTitle="Sign up", minimumWidth=320):
        with Qt.CQVBoxLayout():
            Qt.CQLineEdit(text=username, placeholderText="Username (no spaces)",
                          on_textEdited=model.edit_username)
            Qt.CQSpinBox(value=age, minimum=0, maximum=120, prefix="Age: ",
                         on_valueChanged=model.set_age)
            Qt.CQCheckBox("I accept the terms", checked=agreed, on_toggled=model.set_agreed)
            Qt.CQLabel("\n".join(problems) or "Looks good.", styleSheet="color: #a33")
            Qt.CQPushButton("Create account", enabled=not problems, on_clicked=model.submit)
            Qt.CQLabel(status)


def main() -> int:
    model = SignupModel()
    root = mount_root(
        signup_form,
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

Try it:

- At first the form lists two problems and **Create account** is greyed out.
- Set the age below 13 and a third problem appears.
- Type a space in the username. It never appears, because `edit_username`
  refuses the edit and the controlled field snaps back. This is the same
  mechanism that locks a field by mistake, used on purpose.
- Fix everything and the button turns on. Click it to see the welcome line.

The grips here are module-level constants, as in the other examples. You can
also group them in a class (for example `Signup.USERNAME`) if you prefer; it
makes no difference to GRIP.

The problems are a grip like any other. `find_problems` runs whenever one of
its inputs changes, and the label and button follow. The rules live in one
plain function, so you can test them without any UI (see
[Testing](testing.md)).

## Keyboard and mouse

Save this as `notes_keys.py` and run `python -m notes_keys`:

```python
#@pyrolyze
from grip_core import Grip, Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, install_grip_session, use_grip
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root

FRUITS = ["apple", "banana", "cherry"]
MESSAGE: Grip[str] = define_grip("Keys.Message", "")


class KeysModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.message = create_atom_value_tap(MESSAGE, initial="Double-click a fruit or press Ctrl+S")
        self.grok.main_home_context.register_tap(self.message)

    def open_item(self, item) -> None:          # item is a QListWidgetItem
        self.message.set(f"Opened {item.text()}")

    def save(self) -> None:
        self.message.set("Saved")

    def close(self) -> None:
        self.grok.close()


@pyrolyze
def notes_keys(model: KeysModel) -> None:
    message = use_grip(MESSAGE)
    with Qt.CQWidget(windowTitle="Keys and mouse", minimumWidth=280):
        with Qt.CQVBoxLayout():
            Qt.CQListWidget(
                on_mount=lambda widget: widget.addItems(FRUITS),
                on_itemDoubleClicked=model.open_item,
            )
            Qt.CQPushButton("Save", shortcut="Ctrl+S", on_clicked=model.save)
            Qt.CQLabel(message)


def main() -> int:
    model = KeysModel()
    root = mount_root(
        notes_keys,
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

- **Shortcuts.** `shortcut="Ctrl+S"` on a button clicks it when you press
  Ctrl+S anywhere in the window. Menu items (`CQAction`) take `shortcut=` too.
- **Return in a text field.** Use `on_returnPressed`, as in the rename form.
- **Double-click.** List, tree and table widgets have
  `on_itemDoubleClicked`; tables also have `on_cellDoubleClicked(row, column)`.
  The handler gets the native item, so `item.text()` gives you its label.

`CQListWidget` has no prop for its rows, so this example fills it in
`on_mount`, which receives the real `QListWidget`.

For an event that has no `on_` prop at all, such as a raw key press or a
right-click on a plain widget, connect to the native widget in `on_mount`. See
[Bind a native event that has no prop](lifecycle-and-native-widgets.md#bind-a-native-event-that-has-no-prop).

## Events on Tk

The Tk library has fewer event props. These are all of them:

| Event prop | Widgets | Your handler receives |
| --- | --- | --- |
| `on_command` | `CButton`, `CTtkButton` | nothing |
| `on_key_release` | `CEntry`, `CTtkEntry`, `CCombobox`, `CTtkSpinbox` | the tkinter `Event` |

Check buttons, radio buttons and scales use Tk's own `command=` option
instead. For everything else, bind in `on_mount`.

Save this as `tk_rename.py` and run `python -m tk_rename`:

```python
#@pyrolyze
from grip_core import Grip, Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, install_grip_session, use_grip
from pyrolyze.api import mount, pyrolyze
from pyrolyze_tk.generated_library import TkinterUiLibrary as Tk
from pyrolyze_tk.native_host import mount_root

SAVED_NAME: Grip[str] = define_grip("TkRename.SavedName", "")
DRAFT_NAME: Grip[str] = define_grip("TkRename.DraftName", "")
SHOUT: Grip[bool] = define_grip("TkRename.Shout", False)


class RenameModel:
    def __init__(self, name: str) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.saved = create_atom_value_tap(SAVED_NAME, initial=name)
        self.draft = create_atom_value_tap(DRAFT_NAME, initial=name)
        self.shout = create_atom_value_tap(SHOUT, initial=False)
        home = self.grok.main_home_context
        for tap in (self.saved, self.draft, self.shout):
            home.register_tap(tap)

    def key_released(self, event) -> None:      # a tkinter Event
        self.draft.set(event.widget.get())

    def toggle_shout(self) -> None:
        self.shout.update(lambda on: not on)

    def save(self) -> None:
        self.saved.set(self.draft.get().strip())

    def close(self) -> None:
        self.grok.close()


@pyrolyze
def rename_form(model: RenameModel) -> None:
    saved = use_grip(SAVED_NAME)
    draft = use_grip(DRAFT_NAME)
    shout = use_grip(SHOUT)
    shown = saved.upper() if shout else saved
    with Tk.CTtkFrame(padding=12):
        with mount(Tk.mounts.pack(fill="x", pady=4)):
            Tk.CTtkEntry(
                text=draft,
                on_key_release=model.key_released,
                on_mount=lambda entry: entry.bind("<Return>", lambda event: model.save()),
            )
            Tk.CTtkCheckbutton(text="Shout", checked=shout, command=model.toggle_shout)
            Tk.CTtkButton(text="Save", on_command=model.save)
            Tk.CTtkLabel(text=f"Saved name: {shown}")


def main() -> int:
    model = RenameModel("Ada")
    root = mount_root(
        rename_form,
        model,
        title="Rename",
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

- The entry is controlled with `text=draft`. Tk has no "text edited" signal,
  so `on_key_release` reads the entry's text with `event.widget.get()` and
  stores it.
- The **Shout** check button is controlled with `checked=shout`. Its plain
  `command=` toggles the grip.
- The **Save** button uses `on_command`.
- `mount(Tk.mounts.pack(fill="x", pady=4))` tells Tk how to place the
  children inside the frame (Tk needs a geometry manager such as `pack`). See
  [Layout and mount points](layout-and-mount-points.md).
- Return in the entry is bound by hand in `on_mount`, which receives the real
  ttk entry.

## Handlers, threads and timing

- Handlers run on the UI thread, so they can do anything a normal Qt or Tk
  callback can do.
- The screen does not change while your handler runs. PyRolyze redraws just
  after it, on the next turn of the event loop.
- A tap may also be set from a worker thread. PyRolyze still redraws on the
  UI thread (see [Threads: update from anywhere](state.md#threads-update-from-anywhere)).
- Keep handlers short. Slow work belongs in a background task that sets a tap
  when it is done (see
  [Loading data in the background](state.md#loading-data-in-the-background)).

!!! note "Why not `use_state` or `use_effect`?"
    We recommend you do not use `use_state` or `use_effect` at all, even for
    a purely visual detail such as whether a panel is expanded. Keep that in a
    tap too, and let the handler call a model method, as shown on this page.
    See [Why we recommend GRIP for all state](state.md#why-we-recommend-grip-for-all-state),
    and [Instead of `use_state` and `use_effect`](state.md#instead-of-use_state-and-use_effect)
    for a per-instance toggle.

## Learn more

- [State with GRIP](state.md): grips, taps and models, which every handler
  on this page relies on.
- [Hooks and state (technical reference)](../user/Hooks_And_State.md): the
  hook APIs in detail, written for library authors.
- [Public API surface](../reference/Public_API_Surface.md): every public name.

**Next:** [Layout and mount points](layout-and-mount-points.md)
