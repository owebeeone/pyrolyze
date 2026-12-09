# Runtime Modes

PyRolyze has two runtimes. Both run the same compiled code, so authored source,
compiler diagnostics, hooks and the import-hook bytecode cache are the same in
either mode. They differ in how a render reaches the native widgets.

- **Transactional Mode** (the default) renders into a transaction, rolls it
  back if the render fails, and then reconciles the committed UI into native
  widgets.
- **Direct Mode** patches native widgets directly as each component renders,
  without a transaction. It is much faster for large trees and frequent
  updates, and it has weaker failure guarantees.

Direct Mode is new in PyRolyze 0.1.2 and is provisional: its behavior and its
API may change in a later 0.1.x release. Transactional Mode stays the default.

## Choosing a mode

Set the mode once per process, before the first root is mounted:

```sh
PYROLYZE_RUNTIME_MODE=direct python -m app
```

or in code, before anything mounts:

```python
import pyrolyze

pyrolyze.configure_runtime(pyrolyze.DirectRuntimeMode())
```

- `PYROLYZE_RUNTIME_MODE` accepts `direct` or `transactional`. Unset or empty
  means Transactional Mode, and any other value raises `ValueError`.
- `configure_runtime(...)` takes precedence over the environment variable.
- The mode is fixed the first time it is read, normally by the first
  `mount_root` call. After that, `configure_runtime` with the same mode does
  nothing, and with a different mode raises `RuntimeError`.
- `pyrolyze.active_runtime_mode()` and `pyrolyze.runtime.is_direct_mode()`
  report the current mode.

A process runs one mode. To compare the two, run separate processes.

## Which entry points use the mode

The backend `mount_root` functions read the mode and build the matching render
context:

- `pyrolyze_qt6.native_host.mount_root`, from `pyrolyze-qt6` 0.1.2
- `pyrolyze_tk.native_host.mount_root`, from `pyrolyze-tk` 0.1.1
- `pyrolyze_dearpygui.native_host.mount_root` (the DearPyGui backend is not
  published on PyPI yet)

Earlier backend releases do not read the mode: with them, `mount_root` runs
Transactional Mode even when `PYROLYZE_RUNTIME_MODE=direct` is set.

Code that builds a `RenderContext` itself always runs Transactional Mode,
whatever the setting. Use `mount_root` if you want the mode to be selectable.

The DearPyGui root applies updates posted from other threads (store
notifications, setters called by workers) on the render thread, before a
frame. In both modes, run the frame loop with `root.host.run()`, or call
`root.host.run_frame_callbacks()` once per frame if you drive the loop
yourself. With `dearpygui.start_dearpygui()` those updates are never applied.

```python
#@pyrolyze
from pyrolyze.api import pyrolyze, use_state
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from pyrolyze_qt6.native_host import mount_root


@pyrolyze
def counter() -> None:
    count, set_count = use_state(0)
    with Qt.CQMainWindow(windowTitle="PyRolyze counter"):
        with Qt.CQWidget():
            with Qt.CQVBoxLayout():
                Qt.CQLabel(f"Clicked {count} times")
                Qt.CQPushButton("Click me", on_clicked=lambda: set_count(lambda n: n + 1))


def main() -> int:
    root = mount_root(counter)
    try:
        return root.host.exec()
    finally:
        root.close()
```

## Using `DirectRenderContext` directly

`mount_root` is the usual entry point. To drive Direct Mode yourself, for
example in tests or a custom host, use `pyrolyze.runtime.DirectRenderContext`
with a backend `MountableEngine`:

- `DirectRenderContext(engine=..., app_context_store=..., on_root_replaced=...)`
- `mount(component, *args, **kwargs)` takes the component itself, not a
  callback, and returns the mounted root node. The component must produce
  exactly one root native widget. A context mounts once: `mount()` on a
  context that is already mounted, unmounted or retired raises
  `RuntimeError`. If `mount()` fails, everything it created is released and
  the context is closed.
- `retired` is true once the tree has been torn down, and `retired_on_fault`
  once a native fault retired it. `set_on_retired(callback)` registers a
  callback run after a native fault retires the root; `mount_root` uses it to
  close the host.
- `run_pending_invalidations()`, `set_flush_poster(post)`, `unmount()` and
  `close_app_contexts()` work as on `RenderContext`.
- There is no `committed_ui()`. Direct Mode patches widgets as it renders, so
  there is no separate committed tree to reconcile.

## What differs between the modes

| Behavior | Transactional Mode | Direct Mode |
| --- | --- | --- |
| Native widgets | Reconciled after the flush from the committed UI | Patched during the flush as each component renders |
| When effects run | During the flush, before native widgets are reconciled. On an update, an effect sees the previous widgets. | After all dirty components have rendered and patched their widgets. An effect sees the updated widgets. |
| A component body raises during an update | The render rolls back. The old UI stays, and the component runs again on its next invalidation. Other components in the flush still render. | The component's hooks, children and widgets stay as they were. It keeps its pending changes and runs again on its next invalidation or when its parent renders. Its siblings and every other component in the flush still render. A new component whose first render raises is left out until it renders cleanly. |
| A failure while native widgets are being changed | The root is disabled. Later renders raise `RuntimeError("render completion is not ready for reuse")`. | The root is retired: its tree is torn down and `mount_root` closes the host. Every error from the flush is raised (several as an `ExceptionGroup`), and later updates are ignored. Create a new root. |
| `use_state` setter called off the render thread | Not marshalled. Post the call yourself. | A setter from `use_state` called directly in a component body is posted to the render thread. Setters created inside custom hooks are not. |
| An effect, effect cleanup or `on_mount`/`on_unmount` handler raises | The error is raised from the flush | The error is raised after the flush. The root stays usable. |
| `unmount()` then `mount()` | The root becomes live again | `mount()` raises `RuntimeError`. Create a new `DirectRenderContext`. |
| Tracing (`PYROLYZE_TRACE`) | `flush`, `reconcile` and other channels | No trace records yet |

Hook identity, keyed loops, slotted helper caching, context overrides, mount
points and controlled widgets behave the same in both modes.

## Known issues in Direct Mode

- `current_generation_id()` is not available on the slot runtime context in
  Direct Mode.
- Keyed loops keep an entry for every key they have seen, so a loop whose keys
  keep changing grows over the life of the root.
- `use_state` setters are posted to the render thread only once a flush poster
  is set. `mount_root` sets one; a `DirectRenderContext` you build yourself
  needs `set_flush_poster(...)` before setters are called from other threads.

## Testing in both modes

See [Testing_Pyrolyze_Code.md](Testing_Pyrolyze_Code.md#testing-direct-mode).
