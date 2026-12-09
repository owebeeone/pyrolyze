# Backends

A backend turns PyRolyze components into native widgets. Each one is a
separate package with a generated widget library and a `mount_root` function.
Your components, GRIP model and runtime mode choice are the same whichever
backend you use. Only the widget calls and the run loop differ.

| Backend | Package | Widget library | Run loop |
| --- | --- | --- | --- |
| Qt 6 | `pyrolyze-qt6` | `from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt` | `root.host.exec()` |
| Tkinter | `pyrolyze-tk` | `from pyrolyze_tk.generated_library import TkinterUiLibrary as Tk` | `root.host.run()` |
| Dear PyGui | `pyrolyze-dearpygui` | `from pyrolyze_dearpygui.pyrolyze_library import DearPyGuiPyrolyzeUiLibrary as Dpg` | `root.host.run()` |
| AppKit (macOS) | `pyrolyze-appkit` | `from pyrolyze_appkit.generated_library import AppKitUiLibrary` | `root.show()`, then the PyObjC event loop (`AppHelper.runEventLoop()`) |

The [Install](../Install.md) page lists which are released.

## `mount_root`

Every backend's `mount_root(component, *args, ...)` does the same job:

1. reads the runtime mode (fixing it, if nothing has yet) and builds the
   matching render context;
2. mounts `component(*args)`;
3. sets up the flush poster, so updates from other threads, including GRIP's
   worker thread, are applied on the UI thread;
4. returns a root whose `close()` tears it down. For Qt, Tkinter and Dear PyGui,
   `root.host` runs the app (see the table). The AppKit host has no run method:
   call `root.show()` and run the PyObjC event loop yourself.

The options differ by backend:

| Backend | Signature |
| --- | --- |
| Qt 6 | `mount_root(component, *args, configure_store=None, host=None)` |
| Tkinter | `mount_root(component, *args, title="PyRolyze tkinter", configure_store=None)` |
| Dear PyGui | `mount_root(component, *args, title="PyRolyze", width=800, height=600, show_viewport=True, vsync=False, configure_store=None, host=None)` |
| AppKit | `mount_root(component, *args, post=None, content_rect=((0, 0), (480, 240)), title="", report_error=None, configure_store=None)` |

`configure_store` is called with the root's `AppContextStore` before mounting.
Use it to install a GRIP session when components read grips without passing a
context (see [State with GRIP](State_With_Grip.md#ambient-context)):

```python
root = mount_root(
    app_view,
    model,
    configure_store=lambda store: install_grip_session(store, model.grok),
)
```

Always close the root, then the GRIP graph:

```python
root = mount_root(app_view, model)
try:
    root.host.exec()
finally:
    root.close()
    model.close()
```

## Notes by backend

- **Qt 6.** Widget props are Qt property names (`objectName`, `enabled`) and
  signals are `on_<signal>` (`on_clicked`). Give interactive widgets stable
  `objectName`s. For editable text, see the
  [GRIP–PyRolyze user guide](https://github.com/owebeeone/grip-pyrolyze/blob/main/docs/UserGuide.md).
- **Tkinter.** Uses the Tcl/Tk bundled with Python. `python -m tkinter` checks
  it works.
- **Dear PyGui.** Updates posted from other threads are applied before each
  frame. Run with `root.host.run()`, or call `root.host.run_frame_callbacks()`
  once per frame if you drive the loop yourself. With
  `dearpygui.start_dearpygui()` those updates are never applied.
- **AppKit.** Work in progress. See the
  [pyrolyze-appkit README](https://github.com/owebeeone/pyrolyze-appkit) for
  its current scope. In Direct Mode its `mount_root` does not close the window
  after a native fault (see
  [Choosing a Runtime Mode](Runtime_Modes.md#known-issues-in-direct-mode)).

## Widget reference

The generated reference lists every widget and property:
[PySide6](../reference/generated/pyside6/entities.md),
[Tkinter](../reference/generated/tkinter/entities.md) and
[Dear PyGui](../reference/generated/dearpygui/entities.md).

To write a backend of your own, see [Building a UI Library](Building_A_UI_Library.md).
