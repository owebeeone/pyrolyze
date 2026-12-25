# Mount And Mount Points

`mount(...)` is the source-level way to select an explicit backend attachment
site for emitted native children.

Use it when a parent mountable exposes more than one child-attachment site, or
when the generated default attach behavior is not the place you want.

This is also how PyRolyze can manage UI toolkit features that are traditionally
wired up imperatively. A mount point turns a backend-specific attachment site
such as a menu bar, corner widget, tab, or pane into something authored code
can drive through normal reactive rerenders and state updates.

## Source shape

The current supported form is a `with` block:

```python
with mount(selector):
    ...
```

Supported variants:

- `with mount(selector):`
- `with mount(selector_a, selector_b):`
- `with mount(*selectors):`
- `with mount(default):`
- `with mount(no_emit):`

Current validation rules:

- selector terms are positional only
- `no_emit` must be the only selector term
- selector values must be `SlotSelector` / `MountSelector` values

## Where selectors come from

Generated native UI libraries expose selector artifacts under a `mounts`
namespace.

Examples:

```python
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_tk.generated_library import TkinterUiLibrary as Tk

Qt.mounts.menu_bar
Qt.mounts.corner_widget(corner=...)
Qt.mounts.widget(row=0, column=1, rowSpan=1, columnSpan=1)

Tk.mounts.tab
Tk.mounts.pane
```

These selector names are backend-specific. They come from the generated backend
schema, not from one global hard-coded list.

## What `mount(...)` means

Without an explicit `mount(...)`, the runtime uses the parent mountable's
generated default attach rules.

With `mount(...)`, directly emitted native children in that block attach
through the selected mount point instead.

That means:

- explicit `mount(...)` overrides default attach for directly emitted children
- nested `mount(...)` blocks are allowed
- the innermost active selector list wins
- backend attachment that would normally be manual stays under reactive update
  control

## Examples

### PySide6 explicit menu-bar attachment

```python
#@pyrolyze
from PySide6.QtCore import Qt as NativeQt
from pyrolyze.api import mount, pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt


@pyrolyze
def mounted_window() -> None:
    with Qt.CQMainWindow(windowTitle="Explicit Mount"):
        with mount(Qt.mounts.menu_bar):
            with Qt.CQMenuBar(objectName="main_menu"):
                with mount(Qt.mounts.corner_widget(corner=NativeQt.Corner.TopLeftCorner)):
                    Qt.CQPushButton("Corner", objectName="corner_button")
```

### Tkinter notebook-tab attachment

```python
#@pyrolyze
from pyrolyze.api import keyed, mount, pyrolyze, use_state
from pyrolyze_tk.generated_library import TkinterUiLibrary as Tk


@pyrolyze
def notebook_example() -> None:
    count, _set_count = use_state(2)

    with Tk.CNotebook():
        for index in keyed(range(count), key=lambda value: value):
            with mount(Tk.mounts.tab):
                Tk.CTtkFrame()
```

## `default` and `no_emit`

`default` resets selection back to normal generated attach behavior:

```python
with mount(default):
    ...
```

`no_emit` creates a non-emitting barrier:

```python
with mount(no_emit):
    ...
```

Invalid:

```python
with mount(no_emit, some_selector):
    ...
```

## Advertising mount points (`advertise_mount`)

Backend mount selectors carry toolkit details such as grid coordinates. Use
`advertise_mount(key, target=selector)` to give a destination a stable key.
Select it with `with mount(mount_key(key)):`.

- `key` is the advertised key. Supply `target=` or pass selector terms after
  the key.
- `expose=False` is the default. The advertisement is native-local to
  the container that owns it.
- `expose=True` publishes the destination to callers of the authored
  component. A nested component's public keys reach an outer caller through
  an explicit forward in the body of the nested `with` invocation.
- `default=True` matches `mount(default)`. An exposed default also receives
  ordinary caller children. Native-local defaults keep the container's
  existing rules for ordinary children.

A grid widget mount requires `row`, `column`, `rowSpan`, and `columnSpan`.

The Qt example below advertises a native-local destination for a menu bar.

```python
#@pyrolyze
from pyrolyze.api import advertise_mount, mount, mount_key, pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt


@pyrolyze
def shell() -> None:
    with Qt.CQMainWindow(windowTitle="Advert"):
        advertise_mount("menu", target=Qt.mounts.menu_bar, default=True)
        with mount(mount_key("menu")):
            Qt.CQMenuBar(objectName="main_menu")
```

See [authored container mounts](../guide/layout-and-mount-points.md#authored-container-mounts)
for a multi-root example with an exposed default and a forward to a
specific nested invocation. For a runnable example on both backends, see
[Build a panel with several mount points](../guide/composite-panels.md).

### Choosing a destination

| Caller | How PyRolyze chooses |
| --- | --- |
| Plain child of an authored container | Use the exposed default. Otherwise preserve native routing for a single root, or infer the only root with native default attachment rules. |
| `with mount(mount_key("tools")):` | Request the advertised key on this invocation. A child component's exposed key needs an explicit forward to reach an outer caller. |
| `with mount(default):` | Request the default explicitly. A native-local default only affects the surface where it is declared. |

Each invocation can expose a key once and have at most one exposed
default. Several caller children can target that key if its native
destination accepts them. When a nested caller and an outer caller
both contribute through a forward, the inner content comes first.
A native limit still applies, such as one status bar per Qt main window.
Use a layout to group several controls in a single destination.

## Relationship to generated UI libraries

For native backends, `mount(...)` works with the generated library's mount
metadata:

- `UiInterface`
- `UiWidgetSpec`
- `MountPointSpec`

That is why the backend libraries expose both public component callables and
`mounts.*` selector artifacts.

## Application and Owned Windows

Qt, AppKit, and Tk support `WindowRoot`, `Window`, and `child_windows` from
`pyrolyze.windows`. Pass a component that emits `WindowRoot` to the backend's
usual `mount_root` function. Use sibling `Window` calls inside it for independent
top-level windows. An `if` can add or remove a window, and a keyed loop can
associate windows with stable application IDs. A component with just one window
can emit `Window` as its root.

Use `Window("File Compare", center=True)` to center the window when it opens.
Changing `center` from false to true centers the existing window again.
Subsequent renders with the same value leave its position alone.

Use `min_width` and `min_height` for reactive limits on the window's content
size. A value of zero clears the authored limit on that axis.

A `Window` accepts one content widget through its default mount. Use
`with mount(child_windows):` inside a window to attach owned windows that have
their own frames. Removing the owning window also removes the owned subtree.

Use `with mount(window_icon):` to give a window its icon, and render
`WindowIcon(images)` inside it. `images` lists files of one picture at
different sizes. PNG works with every toolkit. Changing or removing the
`WindowIcon` updates the window. Owned windows show their owner's icon unless
they mount their own. macOS windows have no icon, so AppKit sets the
application's Dock icon instead. A component that emits the window can
advertise the mount with `advertise_mount(key, target=window_icon, expose=True)`
so that its caller supplies the icon.

Supply `on_close_requested=lambda: set_close_pending(True)` to keep the window
open while the application decides what to do. The action can update local
state or write to a GRIP value. For example, a true `close_pending` can render
an owned confirmation window. Cancel clears `close_pending`. Confirm removes
the original window from the authored tree. Omitting `on_close_requested`
lets the toolkit close the window immediately. Tk withdraws the window and keeps
its widgets alive until PyRolyze removes it. The Tk application root can remain
active with zero visible windows.

## Current scope

- explicit `mount(...)` is part of the supported authored source surface
- `advertise_mount(...)` is part of the supported authored source surface for
  native containers
- generated PySide6 mount coverage is broader than generated Tkinter coverage
- generated Tkinter mount coverage currently centers on the families present in
  `TkinterUiLibrary`
- not every native toolkit API should or does become a mount point

For backend-internal design history and longer rationale, see the mount design
documents under `dev-docs/`.
