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

## Which mode am I running?

**Transactional Mode, unless something chooses Direct Mode.** Two things can
choose the mode, and the first one wins:

1. the application calls `pyrolyze.configure_runtime(...)` before the mode is
   first read;
2. otherwise, the `PYROLYZE_RUNTIME_MODE` environment variable, read when the
   mode is first needed.

| `configure_runtime` called first? | `PYROLYZE_RUNTIME_MODE` | Mode |
| --- | --- | --- |
| No | unset, empty, or `transactional` | Transactional |
| No | `direct` | Direct |
| No | anything else | `ValueError` |
| Yes, with `DirectRuntimeMode()` | ignored | Direct |
| Yes, with `TransactionalRuntimeMode()` | ignored | Transactional |

The mode is fixed for the whole process the first time it is read, normally by
the first `mount_root`. After that, calling `configure_runtime` with the same
mode does nothing, and with a different mode raises `RuntimeError`. A process
runs one mode. To compare the two, run separate processes.

### Print the mode at start-up

Make the choice visible. Print or log the mode once the app has mounted:

```python
--8<-- "examples/docs/runtime_mode/mode_patterns.py:report"
```

```python
root = mount_root(app, model)
print("PyRolyze runtime mode:", runtime_mode_name())
```

```text
PyRolyze runtime mode: DirectRuntimeMode
```

`pyrolyze.runtime.is_direct_mode()` gives the same answer as a `bool`. Both
read the mode, so call them after the app has chosen it, not before.

## Setting your app's default

Call one of these at the very start of `main()`, before `mount_root`. Each is
tested in
[`examples/docs/runtime_mode/mode_patterns.py`](../../examples/docs/runtime_mode/mode_patterns.py).
They need these imports:

```python
--8<-- "examples/docs/runtime_mode/mode_patterns.py:imports"
```

=== "Default to Direct"

    Direct Mode, unless `PYROLYZE_RUNTIME_MODE` is set. This is the usual
    choice for an app that wants Direct Mode's speed but should still be
    switchable for debugging.

    ```python
    --8<-- "examples/docs/runtime_mode/mode_patterns.py:default_direct"
    ```

=== "Default to Transactional"

    Transactional Mode, unless `PYROLYZE_RUNTIME_MODE` is set. This is also
    what happens if you do nothing; writing it down tells the next reader the
    choice was deliberate.

    ```python
    --8<-- "examples/docs/runtime_mode/mode_patterns.py:default_transactional"
    ```

=== "Always Direct"

    Direct Mode, whatever the environment says.

    ```python
    --8<-- "examples/docs/runtime_mode/mode_patterns.py:always_direct"
    ```

=== "Always Transactional"

    Transactional Mode, whatever the environment says.

    ```python
    --8<-- "examples/docs/runtime_mode/mode_patterns.py:always_transactional"
    ```

=== "Command-line flag"

    `--runtime direct` or `--runtime transactional`; without the flag, the
    environment decides.

    ```python
    --8<-- "examples/docs/runtime_mode/mode_patterns.py:flag"
    ```

The two defaults test whether the variable is *present*, not whether it is
non-empty. `PYROLYZE_RUNTIME_MODE=` (set but empty) therefore means
Transactional Mode, as it does without any app code.

For a single run, set the variable on the command line:

```sh
PYROLYZE_RUNTIME_MODE=direct python -m app
PYROLYZE_RUNTIME_MODE=transactional python -m app
```

On Windows, in PowerShell:

```powershell
$env:PYROLYZE_RUNTIME_MODE = "direct"; python -m app
```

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

For `mount_root` in a complete app, see
[Your first app](../getting-started/first-app.md) and
[State with GRIP](../guide/state.md). [Qt and Tk backends](../guide/backends.md)
lists each backend's `mount_root` options.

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

## When a panel cannot place a child

Both modes check related changes to [authored container mounts](../guide/composite-panels.md)
together. Two components can exchange destinations in one update if the
result fits. If a requested key is missing or a native slot would be
overfilled, the affected placement keeps its previous widgets. Effects
for the rejected change do not run. An independent update to a different
slot can still succeed.

For example, a panel can move its counter while a menu changes. If the
panel stops exposing the counter's key, the menu can still update. Fix
the declaration or the request and trigger another render. See
[panel placement errors](../guide/troubleshooting.md#panel-placement-errors).
The native failure row above applies to errors while writing widgets,
after placement checks have passed.

## Known issues in Direct Mode

- With nested `app_context_override` blocks for the same key, an inner
  `None` supplies the literal value in Direct Mode. Transactional Mode
  falls back to the outer value. To inherit the outer value in both modes,
  omit the inner override for that key.
- `current_generation_id()` is not available on the slot runtime context in
  Direct Mode.
- Keyed loops keep an entry for every key they have seen, so a loop whose keys
  keep changing grows over the life of the root.
- `use_state` setters are posted to the render thread only once a flush poster
  is set. `mount_root` sets one; a `DirectRenderContext` you build yourself
  needs `set_flush_poster(...)` before setters are called from other threads.

## Testing in both modes

See [Testing_Pyrolyze_Code.md](Testing_Pyrolyze_Code.md#testing-direct-mode).
