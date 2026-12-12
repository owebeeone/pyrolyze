# PyRolyze

PyRolyze lets you build desktop user interfaces in Python by writing ordinary
decorated functions that describe what the window should look like. You get real
Qt or Tk widgets that update themselves when your data changes, with no manual
widget bookkeeping.

## See it in action

Here is a complete temperature converter. Type in the box and the Fahrenheit
value follows as you type. Click **Boiling** and the text box and the result
both change.

![The temperature converter window](assets/images/home-example.png)

Save this as `temperature.py`:

```python
#@pyrolyze
from grip_core import Grip, Grok, create_atom_value_tap, create_function_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, use_grip
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root

# Grips name the pieces of state your app shares.
CELSIUS: Grip[str] = define_grip("Temp.Celsius", "")
FAHRENHEIT: Grip[str] = define_grip("Temp.Fahrenheit", "")


def to_fahrenheit(args) -> dict:
    # args gives this function the current values of the grips it depends on.
    text = args.get_home_param(CELSIUS)
    try:
        return {FAHRENHEIT: f"{float(text) * 9 / 5 + 32:.1f} °F"}
    except ValueError:
        return {FAHRENHEIT: "Type a number"}


@pyrolyze
def converter(ctx, celsius_tap) -> None:
    celsius = use_grip(CELSIUS, ctx)
    fahrenheit = use_grip(FAHRENHEIT, ctx)
    with Qt.CQMainWindow(windowTitle="Temperature", minimumWidth=280):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                Qt.CQLabel("Degrees Celsius:")
                Qt.CQLineEdit(text=celsius, on_textEdited=celsius_tap.set)
                Qt.CQLabel(f"= {fahrenheit}")
                Qt.CQPushButton("Boiling", on_clicked=lambda: celsius_tap.set("100"))


# One-time wiring: create the state engine and say where each value comes from.
def main() -> int:
    grok = Grok(GRIP_DEFAULT_REGISTRY)
    ctx = grok.main_home_context
    celsius_tap = create_atom_value_tap(CELSIUS, initial="20")
    ctx.register_tap(celsius_tap)
    ctx.register_tap(
        create_function_tap(
            provides=[FAHRENHEIT], home_param_grips=[CELSIUS], compute=to_fahrenheit
        )
    )
    root = mount_root(converter, ctx, celsius_tap)
    try:
        return root.host.exec()
    finally:
        root.close()
        grok.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

Then, inside a virtual environment, install and run it. You need Python 3.12
or newer; `pyrolyze-qt6` installs PySide6 (Qt) for you, which is a large
download.

```bash
pip install pyrolyze pyrolyze-qt6 grip-pyrolyze
pyrolyze-import-hook-pth install
python -m temperature
```

!!! note "Two details to remember"
    The `#@pyrolyze` comment on the first line tells PyRolyze to prepare the
    module when it is imported. That is why you start the app with
    `python -m temperature` and not `python temperature.py`.
    The `pyrolyze-import-hook-pth install` step only needs to be done once per
    virtual environment.

### What just happened

- **`converter` describes the window.** The nested `with` blocks mirror the
  widget tree: a main window holding a widget, holding a vertical layout of a
  label, a text box, a result label and a button.
- **The state lives in GRIP.** `CELSIUS` holds what you typed. `FAHRENHEIT` is
  computed from it by `to_fahrenheit`. The component reads both with
  `use_grip` and never stores anything itself. The second argument to
  `define_grip` is only a fallback for when nothing supplies the grip; the app
  starts at `"20"` because that is what the Celsius tap holds.
- **`main()` does the one-time setup.** `Grok` is the GRIP engine that holds
  your state. A *tap* is what supplies a grip's value: an atom tap holds a value
  you set (`celsius_tap.set(...)`), and a function tap computes one from other
  grips. `ctx` is the place the taps are registered and where the component
  looks grips up. [State with GRIP](guide/state.md) explains each piece.
- **Changes flow one way.** Typing calls `celsius_tap.set`, the Fahrenheit value
  is recomputed, and PyRolyze updates only the widgets whose values changed. The
  same `QLabel` and `QLineEdit` objects stay on screen the whole time.
- **`mount_root` shows the window.** It creates the Qt application, calls
  `converter(ctx, celsius_tap)` to build the window, and keeps it up to date.
  `root.host.exec()` runs the Qt event loop until you close the window.

## What you can do

| | |
| --- | --- |
| **[Native widgets](guide/lifecycle-and-native-widgets.md)** | Every widget is a real `PySide6` or `tkinter` widget. Native look, native behaviour, and you can still reach the widget object when you need it. |
| **[Reactive state with GRIP](guide/state.md)** | Keep application state in named grips. Values can be plain, derived from other values, or fetched in the background, and the UI follows automatically, even when updates come from another thread. GRIP also has [React](https://github.com/owebeeone/grip-react) and [Vue](https://github.com/owebeeone/grip-vue) versions in TypeScript with almost the same model, so you learn it once and use it on the desktop and the web. |
| **[Plain Python control flow](guide/components.md#showing-and-hiding-parts-if)** | Use `if` to show or hide parts of the UI and keyed `for` loops to render lists that keep their widgets when items move. |
| **[Qt and Tk backends](guide/backends.md)** | Write the same style of code for Qt 6 (through PySide6) or for Tk. |
| **[Mount points for layouts](guide/layout-and-mount-points.md)** | Place children into grid cells, tabs, menu bars, status bars and other slots with a single `with mount(...)` line. |
| **[Reusable components](guide/components.md)** | Split your UI into small `@pyrolyze` functions that take arguments, just like any other Python function. |
| **[Testable components](guide/testing.md)** | Mount a component in a pytest test, change its state, and check the widgets, with Qt running offscreen. |

## Where next

Start here and read in order:

1. [Installation](getting-started/installation.md): set up a virtual environment
   and pick a backend.
2. [Your first app](getting-started/first-app.md): build and run a small app step
   by step.
3. [Demos](getting-started/demos.md): complete GRIP apps to run and read.

Then use the guide when you need it:

- [Components](guide/components.md): split your UI into functions.
- [State with GRIP](guide/state.md): grips, taps and how the UI reads them.
- [Events and input](guide/events-and-input.md): buttons, text fields and other
  input widgets.
- [Layout and mount points](guide/layout-and-mount-points.md): grids, tabs, menus
  and where children go.
- [Build a composite panel](guide/composite-panels.md) with a movable counter,
  named destinations and optional live GRIP theming.
- [Lifecycle and native widgets](guide/lifecycle-and-native-widgets.md): run code
  when widgets appear or go away, and reach the real widget objects.
- [Backends](guide/backends.md): Qt or Tk, and how to host your app.
- [Testing](guide/testing.md): check your UI in pytest.
- [Troubleshooting](guide/troubleshooting.md): common errors and what they mean.

## Under the hood

Curious about how PyRolyze turns functions into live widgets? See
[What is PyRolyze](overview/What_Is_PyRolyze.md) and the
[Architecture](design/Architecture.md) notes. You do not need them to build
apps.

**Next:** [Installation](getting-started/installation.md)
