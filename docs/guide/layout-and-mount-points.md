# Layout and mount points

In PyRolyze, **where you nest a widget is where it goes**. You put a label
inside a layout by writing it inside that layout's `with` block, and PyRolyze
picks the right place for it in the parent.

Most of the time that is all you need. When a parent has more than one place a
child could go, such as a grid cell, a tab, a corner of the menu bar or a Tk
`grid` position, you say which place with `with mount(...):`. Those places are
called **mount points**.

This page covers:

- Qt: box layouts, stretch and alignment, window parts (menu bar, central
  widget, status bar), grids, forms, tabs, splitters and scroll areas.
- Tk: `pack`, `grid`, notebook tabs and paned windows.
- Building your own layout component with named places in it.

## Qt: layouts are containers

In Qt you arrange widgets with layouts. In PyRolyze a layout is just another
`with` block:

```python
#@pyrolyze
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root


@pyrolyze
def login_form() -> None:
    with Qt.CQWidget(windowTitle="Sign in", minimumWidth=320):
        with Qt.CQVBoxLayout():
            Qt.CQLabel("Please sign in")
            with Qt.CQHBoxLayout():
                Qt.CQLabel("User:")
                Qt.CQLineEdit(objectName="user")
            with Qt.CQHBoxLayout():
                Qt.CQPushButton("Cancel")
                Qt.CQPushButton("Sign in")


def main() -> int:
    root = mount_root(login_form)
    try:
        return root.host.exec()
    finally:
        root.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

Save it as `login_form.py` and run it with `python -m login_form`. Every
complete example on this page runs the same way: save it under any module name
and run it with `python -m <name>`, not `python <name>.py` (see
[Your first app](../getting-started/first-app.md) for why).

Here is what happens:

- `CQVBoxLayout` inside `CQWidget` becomes that widget's layout.
- The label and the two `CQHBoxLayout` rows inside the vertical layout are
  added to it top to bottom.
- Widgets inside each `CQHBoxLayout` are added left to right.

Children are placed in the order you write them. If you add, remove or
reorder children (with `if` or a keyed `for` loop), PyRolyze updates the layout
to match.

### Stretch and alignment

To give a child **layout options**, such as a stretch factor or alignment,
wrap it in `with mount(Qt.mounts.widget(...)):`:

```python
#@pyrolyze
from PySide6.QtCore import Qt as QtEnum

from pyrolyze.api import mount, pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root


@pyrolyze
def editor() -> None:
    with Qt.CQWidget(windowTitle="Notes", minimumWidth=400):
        with Qt.CQVBoxLayout():
            Qt.CQLabel("Title")
            Qt.CQLineEdit(objectName="title")
            # The text area takes all the spare height.
            with mount(Qt.mounts.widget(stretch=1)):
                Qt.CQPlainTextEdit(objectName="body")
            # Push the button to the right-hand edge.
            with mount(Qt.mounts.widget(alignment=QtEnum.AlignmentFlag.AlignRight)):
                Qt.CQPushButton("Save", objectName="save")


def main() -> int:
    root = mount_root(editor)
    try:
        return root.host.exec()
    finally:
        root.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

`Qt.mounts.widget(stretch=..., alignment=...)` is the same as Qt's
`layout.addWidget(widget, stretch, alignment)`. Both arguments are optional.
The options apply to every widget written directly inside the `mount` block.

!!! note "Why `QtEnum` and not `Qt`?"
    These examples import PyRolyze's widget library as `Qt`, so they import
    PySide6's `Qt` namespace (which holds enums such as `AlignmentFlag`) as
    `QtEnum` to keep the two apart.

## What a mount point is

A **mount point** is a named place in a parent widget where a child can be
attached. A `QMainWindow`, for example, has several:

```mermaid
flowchart LR
    W["CQMainWindow"] --> MB["menu_bar<br/>(one QMenuBar)"]
    W --> CW["central_widget<br/>(one QWidget)"]
    W --> SB["status_bar<br/>(one QStatusBar)"]
    W --> A["action<br/>(any number of QActions)"]
```

Every parent has **default rules**: PyRolyze looks at the type of the child
and picks the matching mount point. A `QMenuBar` goes to the menu bar, a
`QStatusBar` to the status bar, and any other widget becomes the central
widget. That is why most code never mentions mount points at all.

You write `with mount(selector):` when:

- the parent has **no default** for that kind of child (a `QGridLayout` cell,
  a menu action, a corner widget);
- you want to **pass options** (stretch, alignment, grid row and column, a
  tab's text);
- you want to pick a **different place** from the default.

Selectors live under `Qt.mounts` and `Tk.mounts`. Some, such as
`Qt.mounts.status_bar` or `Tk.mounts.pane`, are used as they are. Others,
such as `Qt.mounts.widget(...)` or `Tk.mounts.grid(...)`, are called with
options.

Three rules to remember:

- `mount(...)` applies only to the widgets written **directly** inside it.
  Widgets inside a nested container follow that container's own rules.
- If `mount` blocks are nested, the **innermost** one wins.
- Mount options can come from your app's state. If a grid `row` comes from a
  grip, changing that grip moves the same widget to its new place. See
  [Moving a widget with state](#moving-a-widget-with-state) below.

## Qt: window parts and menus

```python
#@pyrolyze
from PySide6.QtCore import Qt as QtEnum
from PySide6.QtWidgets import QApplication

from pyrolyze.api import mount, pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root


@pyrolyze
def main_window() -> None:
    with Qt.CQMainWindow(windowTitle="Window parts", minimumWidth=400):
        # A menu bar child goes to the window's menu bar.
        with Qt.CQMenuBar():
            with mount(Qt.mounts.action):
                with Qt.CQAction("File"):
                    with Qt.CQMenu("File"):
                        with mount(Qt.mounts.action):
                            Qt.CQAction("Quit", on_triggered=QApplication.quit)
            # A widget in the menu bar's top-right corner.
            with mount(Qt.mounts.corner_widget(corner=QtEnum.Corner.TopRightCorner)):
                Qt.CQLabel("v1.0", objectName="version")

        # A plain widget child becomes the central widget.
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                Qt.CQLabel("This is the central widget")

        # A status bar child goes to the window's status bar.
        with Qt.CQStatusBar():
            Qt.CQLabel("Ready", objectName="status_text")


def main() -> int:
    root = mount_root(main_window)
    try:
        return root.host.exec()
    finally:
        root.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

The menu bar, central widget and status bar use the default rules. Two things
need an explicit mount:

- **Menus.** A menu sits under an action, so the shape is: menu bar, then
  `mount(Qt.mounts.action)`, then a `CQAction` holding a `CQMenu`, whose items
  are again actions in `mount(Qt.mounts.action)`. You need both titles: the
  action's text (`"File"`) is what appears in the menu bar, and the menu's
  title should match it. Putting a `CQMenu` straight
  into a `CQMenuBar` fails with
  `Cannot attach child kind 'QMenu' to parent 'QMenuBar' without an explicit mount`.
- **The corner widget.** A menu bar has no default place for extra widgets, so
  you name `Qt.mounts.corner_widget(corner=...)`.

You can also name a default place explicitly, for example
`with mount(Qt.mounts.status_bar):` around the `CQStatusBar`. The result is the
same.

!!! warning "One central widget"
    A main window holds exactly one central widget. Writing two widgets
    directly in `CQMainWindow` fails with
    `mount point 'central_widget' exceeds max_children=1`. Wrap them in a
    `CQWidget` with a layout, as above.

## Qt: grids and forms

`QGridLayout` and `QFormLayout` have no default place for a widget, because
PyRolyze cannot guess the cell. You always say where each widget goes:

```python
#@pyrolyze
from PySide6.QtWidgets import QFormLayout

from pyrolyze.api import mount, pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root

LABEL = QFormLayout.ItemRole.LabelRole
FIELD = QFormLayout.ItemRole.FieldRole


@pyrolyze
def forms() -> None:
    with Qt.CQWidget(windowTitle="Grid and form", minimumWidth=360):
        with Qt.CQVBoxLayout():
            with Qt.CQGroupBox("Grid"):
                with Qt.CQGridLayout():
                    with mount(Qt.mounts.widget(row=0, column=0, rowSpan=1, columnSpan=2)):
                        Qt.CQLabel("A header across two columns", objectName="header")
                    with mount(Qt.mounts.widget(row=1, column=0, rowSpan=1, columnSpan=1)):
                        Qt.CQPushButton("Left", objectName="left")
                    with mount(Qt.mounts.widget(row=1, column=1, rowSpan=1, columnSpan=1)):
                        Qt.CQPushButton("Right", objectName="right")
            with Qt.CQGroupBox("Form"):
                with Qt.CQFormLayout():
                    with mount(Qt.mounts.widget(row=0, role=LABEL)):
                        Qt.CQLabel("Name:")
                    with mount(Qt.mounts.widget(row=0, role=FIELD)):
                        Qt.CQLineEdit(objectName="name")
                    with mount(Qt.mounts.widget(row=1, role=LABEL)):
                        Qt.CQLabel("Email:")
                    with mount(Qt.mounts.widget(row=1, role=FIELD)):
                        Qt.CQLineEdit(objectName="email")


def main() -> int:
    root = mount_root(forms)
    try:
        return root.host.exec()
    finally:
        root.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

The selector is `Qt.mounts.widget` every time. Its options depend on the
parent:

| Parent | Options for `Qt.mounts.widget(...)` |
| --- | --- |
| `CQVBoxLayout`, `CQHBoxLayout` | `stretch`, `alignment` (both optional) |
| `CQGridLayout` | `row`, `column`, `rowSpan`, `columnSpan` (all required), `alignment` |
| `CQFormLayout` | `row`, `role` (a `QFormLayout.ItemRole`) |
| `CQSplitter`, `CQStatusBar` | `stretch` (optional) |

!!! tip "Grid spans are required"
    For a grid cell, pass `rowSpan=1, columnSpan=1` even for a single cell. If
    you forget the `mount` altogether, the error message lists the mount points
    the parent offers and their required options.

A nested layout can go in a box layout too, which is what `CQHBoxLayout` inside
`CQVBoxLayout` did in the first example. To give a nested layout options, wrap it
in a mount too, for example `with mount(Qt.mounts.layout(stretch=1)):`.

### Moving a widget with state

Mount options are ordinary values, so they can come from your app's state.
Here the label's grid row is a grip. Each click on **Move down** changes the
grip, and PyRolyze moves the same label to the new row:

```python
#@pyrolyze
from grip_core import Grip, Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, install_grip_session, use_grip
from pyrolyze.api import mount, pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root

ROW: Grip[int] = define_grip("Mover.Row", 0)


class MoverModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.row_tap = create_atom_value_tap(ROW, initial=0)
        self.grok.main_home_context.register_tap(self.row_tap)

    def move_down(self) -> None:
        self.row_tap.update(lambda row: (row + 1) % 3)

    def close(self) -> None:
        self.grok.close()


@pyrolyze
def mover(model: MoverModel) -> None:
    row = use_grip(ROW)
    with Qt.CQWidget(windowTitle="Moving a widget", minimumWidth=300):
        with Qt.CQGridLayout():
            with mount(Qt.mounts.widget(row=0, column=0, rowSpan=3, columnSpan=1)):
                Qt.CQPushButton("Move down", objectName="move", on_clicked=model.move_down)
            # The row comes from GRIP, so changing ROW moves this label.
            with mount(Qt.mounts.widget(row=row, column=1, rowSpan=1, columnSpan=1)):
                Qt.CQLabel(f"I am in row {row}", objectName="marker")


def main() -> int:
    model = MoverModel()
    root = mount_root(
        mover,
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

The model, the grip and `use_grip` work as in [State with GRIP](state.md). The
only new part is `row=row` in the mount: the label is not rebuilt, it is moved.

## Qt: tabs, splitters and scroll areas

These containers place each child as a page or pane:

```python
#@pyrolyze
from PySide6.QtCore import Qt as QtEnum

from pyrolyze.api import keyed, mount, pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root

PAGES = ("Inbox", "Sent", "Drafts")


@pyrolyze
def mail_window() -> None:
    with Qt.CQMainWindow(windowTitle="Containers", minimumWidth=500):
        with Qt.CQSplitter(orientation=QtEnum.Orientation.Horizontal, objectName="split"):
            # Left pane: a fixed-size list of folders.
            Qt.CQListWidget(objectName="folders")
            # Right pane gets the extra width.
            with mount(Qt.mounts.widget(stretch=1)):
                with Qt.CQTabWidget(objectName="tabs"):
                    for name in keyed(PAGES, key=lambda page: page):
                        # Each child becomes a tab; its windowTitle is the tab label.
                        with Qt.CQScrollArea(windowTitle=name, widgetResizable=True):
                            Qt.CQLabel(f"Messages in {name}")


def main() -> int:
    root = mount_root(mail_window)
    try:
        return root.host.exec()
    finally:
        root.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

- **`CQSplitter`**: each child widget is a pane, in order. Use
  `mount(Qt.mounts.widget(stretch=...))` to decide which pane grows.
- **`CQTabWidget`**: each child widget is a tab. The tab's label is the
  child's **`windowTitle`**. Driving the tabs from a keyed loop means that
  adding, removing or reordering items in your data adds, removes or reorders
  tabs, and existing tab pages are kept.
- **`CQScrollArea`**: its child becomes the scrolled content.
  `widgetResizable=True` lets the content fill the visible area.

Other Qt mount points you may meet are `Qt.mounts.viewport`,
`Qt.mounts.menu_widget` and `Qt.mounts.title_bar_widget` (for `CQDockWidget`).

## Tk: pack

Tk places widgets with geometry managers. In PyRolyze you pick one with
`mount(...)`. Inside a frame (`CTtkFrame`, `CFrame`, `CLabelframe`), the
default is **`pack`**, so children with no `mount` are stacked top to bottom:

```python
#@pyrolyze
from pyrolyze.api import mount, pyrolyze
from pyrolyze_tk.generated_library import TkinterUiLibrary as Tk
from pyrolyze_tk.native_host import mount_root


@pyrolyze
def sign_in() -> None:
    with Tk.CTtkFrame(padding=12):
        # No mount: children are packed top to bottom.
        Tk.CTtkLabel(text="Please sign in")
        with mount(Tk.mounts.pack(fill="x", pady=6)):
            Tk.CTtkEntry()
        with mount(Tk.mounts.pack(fill="x")):
            with Tk.CTtkFrame():
                # Buttons side by side, pushed to the right.
                with mount(Tk.mounts.pack(side="right", padx=4)):
                    Tk.CTtkButton(text="Sign in")
                    Tk.CTtkButton(text="Cancel")


def main() -> int:
    root = mount_root(sign_in, title="Sign in")
    try:
        return root.host.run()
    finally:
        root.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

`Tk.mounts.pack(...)` takes the usual `pack` options: `side`, `fill`,
`expand`, `padx` and `pady`. Each child in the block is packed with them.
With `side="right"`, the first button is packed against the right edge and the
second sits to its left, just as with plain Tk.

The root widget of your component (the outer `CTtkFrame` here) is packed into
the window for you, filling it.

## Tk: grid

For forms, use **`grid`**. Give each widget a row and column:

```python
#@pyrolyze
from pyrolyze.api import mount, pyrolyze
from pyrolyze_tk.generated_library import TkinterUiLibrary as Tk
from pyrolyze_tk.native_host import mount_root


def stretch_second_column(frame) -> None:
    frame.columnconfigure(1, weight=1)


@pyrolyze
def address_form() -> None:
    with Tk.CTtkFrame(padding=12, on_mount=stretch_second_column):
        with mount(Tk.mounts.grid(row=0, column=0, sticky="w", padx=4, pady=2)):
            Tk.CTtkLabel(text="Name")
        with mount(Tk.mounts.grid(row=0, column=1, sticky="ew", pady=2)):
            Tk.CTtkEntry()
        with mount(Tk.mounts.grid(row=1, column=0, sticky="w", padx=4, pady=2)):
            Tk.CTtkLabel(text="City")
        with mount(Tk.mounts.grid(row=1, column=1, sticky="ew", pady=2)):
            Tk.CTtkEntry()
        with mount(Tk.mounts.grid(row=2, column=0, columnspan=2, sticky="e", pady=6)):
            Tk.CTtkButton(text="Save")


def main() -> int:
    root = mount_root(address_form, title="Address")
    try:
        return root.host.run()
    finally:
        root.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

`Tk.mounts.grid(...)` takes `row` and `column` (required), and `rowspan`,
`columnspan` (both default to 1), `sticky`, `padx` and `pady`.

Column and row **weights** belong to the parent frame, not to a child, so they
are not mount options. Set them on the real Tk frame in its `on_mount`
callback, as `stretch_second_column` does. Now the entries widen when the
window is resized. See
[Lifecycle and native widgets](lifecycle-and-native-widgets.md) for more on
`on_mount`.

!!! note "No `place`"
    The Tk library offers `pack`, `grid`, `tab` and `pane` mount points. There
    is no `place` mount point.

## Tk: notebook tabs and paned windows

```python
#@pyrolyze
from pyrolyze.api import keyed, mount, pyrolyze
from pyrolyze_tk.generated_library import TkinterUiLibrary as Tk
from pyrolyze_tk.native_host import mount_root

PAGES = ("Inbox", "Sent", "Drafts")


@pyrolyze
def mail_window() -> None:
    with Tk.CTtkFrame(padding=8):
        with mount(Tk.mounts.pack(fill="both", expand=True)):
            with Tk.CPanedWindow(orient="horizontal"):
                # Each child of a paned window becomes a pane.
                with Tk.CTtkFrame(padding=4):
                    Tk.CTtkLabel(text="Folders")
                with Tk.CNotebook():
                    for name in keyed(PAGES, key=lambda page: page):
                        # Name the tab mount to give each page a label.
                        with mount(Tk.mounts.tab(text=name)):
                            with Tk.CTtkFrame(padding=8):
                                Tk.CTtkLabel(text=f"Messages in {name}")


def main() -> int:
    root = mount_root(mail_window, title="Mail")
    try:
        return root.host.run()
    finally:
        root.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

- **`CPanedWindow`** (and the ttk `CPanedwindow`): each child is a pane, in
  order. The default mount point is `Tk.mounts.pane`, so you don't need to
  write it.
- **`CNotebook`**: each child is a tab. The default mount gives a tab with no
  label. Use `mount(Tk.mounts.tab(text=...))` to set one. As with Qt, a keyed
  loop keeps the tabs in step with your data.

!!! warning "`orient` on the ttk paned window"
    `Tk.CPanedwindow(orient="horizontal")` (the ttk version) currently fails
    with `TclError: attempt to change read-only option`, because ttk only
    accepts `orient` when the widget is created. Use the classic
    `Tk.CPanedWindow(orient="horizontal")` as above, or leave the ttk one at
    its default (vertical).

## Your own layout component with named places

Sometimes you want a reusable layout, such as "sidebar on the left, content on
the right", that other components fill in. The layout component can publish
**named mount points** with `advertise_mount`, and the content uses
`with mount(name):` without knowing about grid cells:

```python
#@pyrolyze
from pyrolyze.api import ComponentRef, advertise_mount, default, mount, mount_key, pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root

SIDEBAR = mount_key("sidebar")
CONTENT = mount_key("content")


@pyrolyze
def two_column(body: ComponentRef[[]]) -> None:
    """A layout component with two named places to put things."""
    with Qt.CQWidget(windowTitle="Two columns", minimumWidth=400):
        with Qt.CQGridLayout():
            advertise_mount(SIDEBAR, target=Qt.mounts.widget(row=0, column=0, rowSpan=1, columnSpan=1))
            advertise_mount(CONTENT, target=Qt.mounts.widget(row=0, column=1, rowSpan=1, columnSpan=1), default=True)
            body()


@pyrolyze
def page() -> None:
    with mount(SIDEBAR):
        Qt.CQLabel("Navigation", objectName="nav")
    # `default` is the place marked default=True, here CONTENT.
    with mount(default):
        Qt.CQLabel("Main content", objectName="main")


@pyrolyze
def app() -> None:
    two_column(page)


def main() -> int:
    root = mount_root(app)
    try:
        return root.host.exec()
    finally:
        root.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

How it fits together:

- `mount_key("sidebar")` makes a key. Define keys once, at module level, and
  use the same value in `advertise_mount` and in `mount`.
- `advertise_mount(key, target=selector)` is called inside the native
  container whose places you are naming (here the `CQGridLayout`).
- The content is passed in as a component parameter (`ComponentRef`) and
  called inside the container. See
  [Components and composition](components.md) for this pattern.
- `default=True` marks the place that `with mount(default):` uses. In `page`,
  `mount(default)` puts the label in the `CONTENT` cell, exactly as
  `mount(CONTENT)` would. Import `default` from `pyrolyze.api`.
- Widgets written with no `mount` at all still follow the parent's normal
  rules; here that means an error, because a grid has no default cell.
- Each of these places is one grid cell, so it holds one widget. To put
  several widgets in a place, wrap them in a `CQWidget` with a layout.

!!! warning "Use `mount_key`, not a bare string, in `mount`"
    `advertise_mount` accepts a plain string as the key, but `with mount("sidebar"):`
    fails with `TypeError: mount selector terms must be SlotSelector values`.
    Use a `mount_key(...)` value on both sides.

## Authored container mounts

Try [the complete Qt and Tk panel examples](composite-panels.md) to see a
child move between regions. The example below adds another level of nesting.

An authored container can emit a header and body as siblings. Each region can
have an advertised destination for content from the caller. This Qt example
uses a layout for the immediate parent of those two roots.

```python
#@pyrolyze
from pyrolyze.api import advertise_mount, default, mount, mount_key, pyrolyze
from pyrolyze_qt6 import PySide6UiLibrary as Qt


@pyrolyze
def header() -> None:
    with Qt.CQWidget():
        with Qt.CQHBoxLayout():
            Qt.CQLabel("Workspace")
            advertise_mount("actions", target=default, expose=True)


@pyrolyze
def workspace() -> None:
    with header():
        advertise_mount("header_actions", target=mount_key("actions"), expose=True)
    with Qt.CQWidget():
        with Qt.CQVBoxLayout():
            advertise_mount("body", target=default, default=True, expose=True)


@pyrolyze
def app() -> None:
    with Qt.CQWidget():
        with Qt.CQVBoxLayout():
            with workspace():
                Qt.CQLabel("Main content")
                with mount(mount_key("header_actions")):
                    Qt.CQPushButton("Refresh")
```

The label goes to the exposed default. The button goes to the header through
`header_actions`, which forwards the `actions` mount of that specific header
invocation. Each invocation owns its public mount names. Advertisements without
`expose=True` stay native-local.

Without an exposed default, a single root uses its native default rules.
Several roots can infer a host when exactly one root has native default rules.
Named-only content can use a container with no default. A requested destination
must resolve for the proposed layout to take effect. For a forwarding
declaration, this includes reaching the advertised terminal target.

## Common errors

| Message | What to do |
| --- | --- |
| `Cannot attach child kind 'QLabel' to parent 'QGridLayout' without an explicit mount` | Wrap the child in `with mount(...)`. The message lists the mount points the parent offers and their required options. |
| `Cannot attach child kind 'QMenu' to parent 'QMenuBar' without an explicit mount` | Put the menu inside a `CQAction` under `mount(Qt.mounts.action)` (see [menus](#qt-window-parts-and-menus)). |
| `mount point 'central_widget' exceeds max_children=1` (or `'widget'` for a grid cell) | A mount point that holds one widget got two. Wrap them in a container with a layout. |
| `TypeError: mount selector terms must be SlotSelector values` | You passed something that is not a selector, such as a plain string, to `mount`. Use `Qt.mounts.*`, `Tk.mounts.*` or a `mount_key(...)`. |

**Next:** [Build a panel with several mount points](composite-panels.md)
