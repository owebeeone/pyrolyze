# Build a panel with several mount points

Use one `with panel():` block for a widget made of several parts. In the
reading list below, the panel draws a header, a body and a footer. Its caller
supplies two book titles and a counter. The panel decides where the counter
goes, so it can move the button without asking the caller to rebuild it.

| What the caller writes | Where it appears |
| --- | --- |
| A label directly inside `with panel():` | In the body, the exposed default |
| A counter inside `with mount(mount_key("tools")):` | In the header at first, then in the footer when you move it |

## Run the reading list

Choose one example. Follow [Installation](../getting-started/installation.md)
to set up the import hook. Use matching versions of PyRolyze and your Qt
or Tk backend with support for `advertise_mount(..., expose=True)` and
multi-root containers. If you are trying this feature before release,
use matching source checkouts. The reading list only needs PyRolyze and
the chosen backend. [Live theming with GRIP](#live-theming-with-grip)
is optional.

1. Save the file shown below and run the command for your backend.
2. Click **Read 0** twice. The button now reads **Read 2**.
3. Click **Move counter**. The button moves to the footer and still reads
   **Read 2**. The books stay in the body.
4. Click **Read 2**, then **Move counter** again. Look for **Read 3** in
   the header. Close the window to exit.

### Qt

Save the following module as `panel_qt.py`. Run `python -m panel_qt` from
the same directory. The outer vertical layout accepts all three widgets.
Each widget has its own layout for the controls inside it.

```python
#@pyrolyze
from pyrolyze.api import advertise_mount, default, mount, mount_key, pyrolyze, use_state
from pyrolyze_qt6 import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root


@pyrolyze
def panel() -> None:
    at_top, set_at_top = use_state(True)
    with Qt.CQWidget():
        with Qt.CQHBoxLayout():
            Qt.CQLabel("Reading list")
            if at_top:
                advertise_mount("tools", target=default, expose=True)
    with Qt.CQWidget():
        with Qt.CQVBoxLayout():
            advertise_mount("body", target=default, default=True, expose=True)
    with Qt.CQWidget():
        with Qt.CQHBoxLayout():
            Qt.CQPushButton("Move counter", on_clicked=lambda: set_at_top(not at_top))
            if not at_top:
                advertise_mount("tools", target=default, expose=True)


@pyrolyze
def counter() -> None:
    count, set_count = use_state(0)
    Qt.CQPushButton(f"Read {count}", on_clicked=lambda: set_count(count + 1))


@pyrolyze
def app() -> None:
    with Qt.CQWidget(windowTitle="Books"):
        with Qt.CQVBoxLayout():
            with panel():
                Qt.CQLabel("The Wind in the Willows")
                Qt.CQLabel("The Secret Garden")
                with mount(mount_key("tools")):
                    counter()


def main() -> int:
    root = mount_root(app)
    try:
        return root.host.exec()
    finally:
        root.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

### Tk

Save the following module as `panel_tk.py`. Run `python -m panel_tk` from
the same directory. The outer frame packs three frames in order. Each
frame packs its children using Tk's default placement.

```python
#@pyrolyze
from pyrolyze.api import advertise_mount, default, mount, mount_key, pyrolyze, use_state
from pyrolyze_tk import TkinterUiLibrary as Tk
from pyrolyze_tk.native_host import mount_root


@pyrolyze
def panel() -> None:
    at_top, set_at_top = use_state(True)
    with Tk.CTtkFrame(padding=6):
        Tk.CTtkLabel(text="Reading list")
        if at_top:
            advertise_mount("tools", target=default, expose=True)
    with Tk.CTtkFrame(padding=6):
        advertise_mount("body", target=default, default=True, expose=True)
    with Tk.CTtkFrame(padding=6):
        Tk.CTtkButton(text="Move counter", on_command=lambda: set_at_top(not at_top))
        if not at_top:
            advertise_mount("tools", target=default, expose=True)


@pyrolyze
def counter() -> None:
    count, set_count = use_state(0)
    Tk.CTtkButton(text=f"Read {count}", on_command=lambda: set_count(count + 1))


@pyrolyze
def app() -> None:
    with Tk.CTtkFrame(padding=12):
        with panel():
            Tk.CTtkLabel(text="The Wind in the Willows")
            Tk.CTtkLabel(text="The Secret Garden")
            with mount(mount_key("tools")):
                counter()


def main() -> int:
    root = mount_root(app, title="Books")
    try:
        return root.host.run()
    finally:
        root.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

Both examples work in [Direct and Transactional Mode](../user/Runtime_Modes.md).
To compare them, set `PYROLYZE_RUNTIME_MODE` to `direct` or `transactional`
before starting a new Python process.

## How the caller finds a destination

The panel advertises a key at the place where content should appear.
Three arguments in the body declaration do different jobs.

| Argument | Meaning |
| --- | --- |
| `expose=True` | Callers of this panel can use the key. By default a name belongs to the native container that declares it. |
| `default=True` | Send the caller's ordinary children here. At most one exposed destination can be the default. |
| `target=default` | Let the receiving layout or frame use its normal rules for placing each child. A specific native selector can go here instead. |

If you leave out an exposed default, a single root keeps its native rules.
With several roots, PyRolyze can infer a destination for ordinary content
only when exactly one root offers default attachment. It does not pick
the first root or try each one until the child fits. You can omit a default
if callers name every destination.

Each panel has its own keys. Two panels can both advertise `"tools"`.
To reuse a header component, explicitly
[forward its mount](layout-and-mount-points.md#authored-container-mounts)
on the particular header invocation. This lets the panel publish a stable
name even if the header's internal name changes.

## Moving, hiding and removing content

The example keeps a single `counter()` call in the caller. Its `use_state`
value belongs to that call. The two conditions inside `panel` make exactly
one `"tools"` destination available on every render. The toolkit may replace
the native button during a move. Keep data you need in component or GRIP
state and avoid relying on the old widget object or keyboard focus.

To hide the counter altogether, remove the call and its destination in the
same update. A destination can also exist with no children. Removing a
component ends its local state lifetime. If you need the count again when
the component returns, keep it in a parent that stays mounted or in GRIP.

If the caller still supplies the counter and neither region exposes
`"tools"`, PyRolyze reports a missing destination. During an update the
affected content keeps its last valid placement. An independent update,
such as a change to a menu in a separate slot, can still succeed. Restore
the destination or stop sending the child there, then trigger a valid
update. See [placement errors](troubleshooting.md#panel-placement-errors)
for common messages and fixes.

## Live theming with GRIP

For a panel with editable colors and type sizes, use the
[grip-pyrolyze](https://github.com/owebeeone/grip-pyrolyze) example.
Use a checkout containing both `examples/themed_panel/` and
`src/grip_pyrolyze/appearance.py`, with the matching integration and backend
installed in your environment. From the **grip-pyrolyze repository root**,
run the command for your toolkit.

```sh
python -m examples.themed_panel qt
python -m examples.themed_panel tk
```

Increment the counter, click **Larger title**, then **Switch preset**.
The heading grows and the colors change while the count stays put.
The second panel keeps the toolkit's native appearance. Add `--check`
to either command for an automated run that exits on completion.

The demo uses the same `grip_pyrolyze.appearance.Theme` on both backends.
To adapt it to your own app, follow the data from the model to the widgets.

1. In `examples/themed_panel/theme.py`, `ThemeModel` registers a GRIP atom
   for `PANEL_THEME`. Each of the six roles (`header`, `body`, `footer`,
   `heading`, `text` and `action`) holds an `Appearance` with `background`,
   `foreground` and `text_pt`.
2. In `panel.py`, `use_grip(PANEL_THEME)` subscribes the mounted panel to
   changes. Pass each role to the widgets you want to style. The example
   uses `None` for the unthemed panel.
3. In `qt.py` and `tk.py`, the widgets translate those values to native
   properties. Qt uses widget stylesheets. Tk applies region backgrounds,
   label colors and text sizes. Tk buttons keep their native colors.
4. Change one role or replace the whole preset through the same atom.
   For example, this function takes the demo's `ThemeModel` and increases
   the heading size without changing any other field.

```python
from dataclasses import replace
from examples.themed_panel.theme import ThemeModel


def enlarge_title(model: ThemeModel) -> None:
    heading = model.theme.heading
    model.theme = replace(model.theme, heading=replace(heading, text_pt=heading.text_pt + 2))
    model.tap.set(model.theme)
```

Mount keys control where children appear. Appearance roles control how
widgets draw them. A theme change does not require changing a mount key.
See [State with GRIP](state.md) for session setup and subscriptions.

## Migrating an existing container

- Keep existing single-root components and native-local advertisements
  as they are. Expose only the destinations you intend callers to use.
- Before adding a second root, check the **parent** can accept both.
  A Qt box layout can hold several widgets. A main window has one central
  widget, so put the layout inside that widget.
- Preserve the old destination for plain children by making it the
  exposed default. Use distinct keys for optional regions. Several
  children can share a destination if the native layout allows it.
- Keep the app's initial top-level root. A multi-root panel belongs inside
  that root. To temporarily remove all top-level UI after startup, see
  [allowing an empty root](backends.md#allowing-a-running-app-to-render-no-window).

**Next:** [Lifecycle and native widgets](lifecycle-and-native-widgets.md)
