# Hooks and Local State

!!! tip "Application state belongs in GRIP"
    Keep the state your app is about in GRIP and read it with
    `grip_pyrolyze.use_grip`; see [State with GRIP](State_With_Grip.md). The
    hooks on this page are for what stays inside one component: small view
    details (`use_state`), cached computations (`use_memo`) and side effects
    (`use_effect`).

The public hooks live in `src/pyrolyze/hooks.py` and are re-exported through
`pyrolyze.api`:

- `use_state`
- `use_memo`
- `use_effect`
- `use_mount`
- `use_unmount`
- `use_grip`
- `use_app_context`

Call hooks inside `@pyrolyze` bodies (or inside a custom hook, below), in the
same order on every render. Each hook call gets its own key within the calling
slot, numbered in call order.

```python
#@pyrolyze
from pyrolyze.api import UIElement, call_native, pyrolyze, use_effect, use_memo, use_state


@pyrolyze
def section(label: str) -> None:
    # Whether this section is open is a detail of this view: local state.
    expanded, set_expanded = use_state(False)
    title = use_memo(lambda: label.upper(), deps=(label,))

    def announce():
        print(title, "expanded" if expanded else "collapsed")
        return lambda: print("leaving", title)

    use_effect(announce, deps=(expanded,))
    call_native(UIElement)(
        kind="button",
        props={
            "label": f"{'▾' if expanded else '▸'} {title}",
            "on_press": lambda: set_expanded(lambda e: not e),
        },
    )
```

## `use_state`

Use `use_state` for details of one view that nothing else needs, such as
whether a section is expanded. For anything other components, the model or
tests care about, use a grip.

`use_state(initial)` returns the current value and a setter. The setter takes
either a replacement value or an updater function `old -> new`. A write that
does not change the value (identical or equal) does nothing; any other write
re-renders the calling slot.

A setter called while a render pass is open (during the first render, from a
child that calls a parent's callback while rendering, or from the component
itself) is rendered: the write is never stored without being shown.

## `use_memo`

`use_memo(factory, deps=(...))` returns `factory()` and recomputes it only when
a dependency changes (each compared by identity, then equality). `deps` is
required; pass `deps=()` to compute the value once for the slot's lifetime, and
leaving it out is an error. The calling slot holds the value while it stays
mounted, so it also keeps an object alive for the component's lifetime.

## `use_effect`

`use_effect(effect, deps=...)` runs `effect` after the render commits. The
effect may return a cleanup callable, which runs before the effect runs again
and when the slot unmounts.

- `deps=None` (the default): the effect runs after every render.
- `deps=(a, b, ...)`: the effect runs on mount and whenever a dependency
  changes.
- `deps=()`: the effect runs once, on mount.

When an effect runs relative to native widgets depends on the runtime mode. In
Transactional Mode, effects run before the host reconciles native widgets, so
on an update an effect still sees the previous widgets. In Direct Mode, effects
run after the widgets are patched, so an effect sees the updated widgets. See
[Runtime_Modes.md](Runtime_Modes.md).

## `use_mount` and `use_unmount`

- `use_mount(effect)` is `use_effect(effect, deps=())`.
- `use_unmount(cleanup)` runs `cleanup` when the slot unmounts. The callback
  passed on the latest render is the one that runs, so it sees the latest
  values it closes over.

## `use_grip` (low-level)

!!! note "Reading a grip? Use `grip_pyrolyze.use_grip`"
    This is the low-level hook in `pyrolyze.api`. To read a GRIP value, use
    `from grip_pyrolyze import use_grip` and write
    `value = use_grip(GRIP, context)`; see [State with GRIP](State_With_Grip.md).
    The two have the same name but different signatures.

`pyrolyze.api.use_grip(source)` expects an `ExternalStoreRef` or an object whose `ref()`
returns one. The runtime subscribes to that store and re-renders the slot when
it changes. A store's `subscribe` must return a callable that unsubscribes;
returning anything else is an error in the render that subscribed.

## `use_app_context`

`use_app_context(key)` reads the value of an `AppContextKey` as an
`ExternalStoreRef`, resolved against the nearest `app_context_override(...)`
for that key. See [../design/App_Context_Framework.md](../design/App_Context_Framework.md).

## Custom hooks

A custom hook is a plain function with a keyword parameter annotated
`SlotRuntimeContext`. The runtime passes the calling slot's context in that
parameter; forward it to the built-in hooks as `__pyrolyze_ctx`. A custom hook
may call several hooks, and each call keeps its own state:

```python
from typing import Any, Callable, cast

from pyrolyze.hooks import use_state
from pyrolyze.runtime import SlotRuntimeContext


def use_toggle(
    initial: bool,
    *,
    ctx: SlotRuntimeContext = cast(Any, None),
) -> tuple[bool, int, Callable[[], None]]:
    on, set_on = use_state(initial, __pyrolyze_ctx=ctx)
    flips, set_flips = use_state(0, __pyrolyze_ctx=ctx)

    def toggle() -> None:
        set_on(lambda value: not value)
        set_flips(lambda n: n + 1)

    return on, flips, toggle
```

Call it from a component like any other hook: `on, flips, toggle = use_toggle(False)`.

## When an effect or subscription fails

An exception raised by an effect's setup or cleanup, by a store's `subscribe`
or unsubscribe, or by a post-commit callback is raised once, from the flush
(or `mount()`) that ran it. After that:

- the UI keeps what that render committed;
- side effects that already ran are not undone;
- later updates keep working; the `RenderContext` stays usable.

Because nothing is undone for you, an effect that raises part-way through its
setup must undo its own partial work before raising.

Only an internal failure that leaves the outcome of a render unknown disables
the root. Every later render then raises
`RuntimeError("render completion is not ready for reuse")` with the original
error as its `__cause__`, and the application needs a new `RenderContext`.

These rules describe Transactional Mode. Direct Mode differs:

- A component body that raises during an update leaves the old UI in place,
  and the component runs again on its next invalidation. Other components in
  the same flush still render.
- A failure while native widgets are being changed retires the root. The
  original error is raised and later updates are ignored, so the application
  needs a new root.
- An effect, effect cleanup, unsubscribe or `on_mount`/`on_unmount` handler
  that raises does not retire the root. Its error is raised after the flush,
  and the root keeps rendering.

See [Runtime_Modes.md](Runtime_Modes.md).

## Threading

Render state is not thread-safe. A `RenderContext` renders on one thread, the
thread that calls `mount()` and runs flushes (the render thread).

- Store notifications (`use_grip`, `use_app_context`) may arrive on any thread.
  A notification from another thread is posted through the flush poster set
  with `RenderContext.set_flush_poster(...)` and applied on the render thread.
  Without a flush poster it is applied directly on the notifying thread.
- `use_state` setters are not marshalled. Call them on the render thread; from
  a worker thread, post the call to the host's event loop. In Direct Mode, the
  setter of a `use_state` called directly in a component body posts itself to
  the render thread when a flush poster is set, but setters created inside
  custom hooks do not, so posting the call yourself is still the safe rule.
- To tear a tree down, call `RenderContext.unmount()` on the render thread. It
  retires the whole tree (effect cleanups, `use_unmount` callbacks,
  subscriptions) the same way conditional removal does, then drops pending and
  later updates. It cannot run during a render; a later `mount()` makes the
  root live again. A `DirectRenderContext` cannot be mounted again after
  `unmount()`: create a new one.

## Testing hooks

Good test layers:

- direct runtime tests for hook behavior
- compiled source-backed tests for lowering behavior
- integrated context-graph tests for rerender isolation

See [Testing_Pyrolyze_Code.md](Testing_Pyrolyze_Code.md).
