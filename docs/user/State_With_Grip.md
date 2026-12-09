# State with GRIP

In a PyRolyze app, application state lives in **GRIP**, a graph of named values
that components subscribe to. Components read values and render. Events call
methods on a model, the model changes the graph, and the components that read
the changed values re-render. Data flows one way:

```text
event → model intent → tap → grip value → component re-renders
```

This page covers what you need for most apps. The
[GRIP–PyRolyze user guide](https://github.com/owebeeone/grip-pyrolyze/blob/main/docs/UserGuide.md)
goes further: matching contexts, provider selection and custom taps.

## The pieces

| Term | What it is | API |
| --- | --- | --- |
| Grip | The name of a value, with a default | `define_grip("Area.Name", default)`, or `define_grip(name, value_type=T)` for a value that starts as `None` |
| Tap | Something that provides values for grips | `create_atom_value_tap`, `create_function_tap`, `create_async_tap`, or a `BaseTap` subclass |
| Grok | The graph that holds taps and contexts | `Grok(GRIP_DEFAULT_REGISTRY)` |
| Context | Where taps are registered and grips are read | `grok.main_home_context`, `grok.main_presentation_context` and children |
| `use_grip` | Reads a grip in a component and subscribes to it | `value = use_grip(GRIP, context)` |

`define_grip`, `use_grip` and `GRIP_DEFAULT_REGISTRY` come from `grip_pyrolyze`.
`Grok` and the tap factories come from `grip_core`.

## The model

Put the `Grok`, the taps and every change to state in one model object. The
[Tutorial](../Tutorial.md) builds one in full:

```python
--8<-- "examples/docs/tutorial/board_model.py:taps"
```

- Create taps and contexts in the model, once. Never create them in a
  component body: a component runs on every render.
- Give the model **intent** methods (`add_counter`, `change`) that set taps.
  Components call intents; they never set taps themselves.
- Close the model's `Grok` when the app exits, after closing the root.

## Grips

Define each grip once, at import time, in a module the model and the views
both import. Use namespaced names (`"Weather.TempC"`). Defining the same name
twice raises `DuplicateGrip`.

Prefer immutable values (tuples, frozen dataclasses). An update then builds a
new value, and PyRolyze sees that it changed.

## Taps

| You need | Use |
| --- | --- |
| A value the model sets | `create_atom_value_tap(GRIP, initial=...)`, then `.set(value)` or `.update(fn)` |
| Several related values set together, or action callables | `MultiAtomValueTap({grip: value, ...})` |
| A value computed from other grips | `create_function_tap(provides=[...], home_param_grips=[...], compute=...)` |
| A value pushed from outside (a clock, a socket) | a `BaseTap` subclass that calls `self.produce()` when its source changes |
| A value fetched in the background | `create_async_tap(...)` |
| A different value per pane | a tap with `destination_param_grips` (see [Per-pane state](#per-pane-state)) |

Function taps recompute on GRIP's worker thread, so a derived value arrives
shortly after its inputs change. Render a placeholder while it is `None`:

```python
total = use_grip(TOTAL, model.context)
Qt.CQLabel(f"Total: {'-' if total is None else total}")
```

## Reading grips in components

```python
value = use_grip(GRIP, context)
```

- **Write it as an assignment** in the component body. PyRolyze tracks hooks by
  their position in the body. Used anywhere else (inside an f-string, as an
  argument, in a condition), the call is not tracked: with a context it returns
  a raw store reference instead of the value and never updates.
- Pass the context explicitly, as above, or use the
  [ambient context](#ambient-context).
- Components format values. They do not compute state or set taps while
  rendering.

## Per-pane state

The same grip can have different values in different parts of the UI. Register
a child context per pane in the model, and give each its own input:

```python
pane_a = model.grok.main_presentation_context.get_or_create_child_context("weather:A")
pane_a.register_tap(create_atom_value_tap(LOCATION, initial="Sydney"))
```

A tap registered higher up with `destination_param_grips=[LOCATION]` then
computes its output separately for each pane that reads it, and a component
reads `use_grip(TEMP_C, pane_a)`. Changing pane A's location recomputes pane A
only. The [GRIP PyRolyze demo](../Demos.md)'s weather page works this way.

The context cache does not keep a child alive: the model must hold the child
contexts it creates.

## Ambient context

Instead of passing a context to every component, install a GRIP session on
the root's app context store. `use_grip(GRIP)` without a context then reads
from the session's presentation context, or from a context pushed for a
subtree:

```python
from grip_pyrolyze import install_grip_session, push_grip_context, use_grip

root = mount_root(
    app_view,
    model,
    configure_store=lambda store: install_grip_session(store, model.grok),
)


@pyrolyze
def leaf(label: str) -> None:
    temp = use_grip(TEMP_C)  # reads from the pushed "weather:A" context
    Qt.CQLabel(f"{label}: {temp}")


@pyrolyze
def panes() -> None:
    push_grip_context("weather:A", leaf, label="A")
    push_grip_context("weather:B", leaf, label="B")
```

Passing contexts explicitly is easier to follow in a small app. The ambient
context avoids threading a context through deep trees.

## Threading

GRIP delivers some updates on its own threads: function and async taps, and any
tap you call from a worker. `mount_root` sets up a flush poster, so those
updates are applied on the UI thread in both runtime modes. Do not touch
widgets from a tap.

## When to use `use_state` instead

`use_state` keeps a value inside one component. Use it for details of a single
view that nothing else needs: whether a section is expanded, which sub-tab of
a panel is showing, a hover highlight. Everything the app is *about* belongs in
GRIP. See [Hooks and Local State](Hooks_And_State.md).

## Testing the model

Test the model without a UI: call intents and read values.

```python
--8<-- "examples/docs/tutorial/test_board_model.py:test"
```

Derived values arrive asynchronously, so wait for them with a deadline. To test
the UI as well, render with Qt offscreen and find widgets by `objectName`, as
[`tests/test_doc_examples.py`](../../tests/test_doc_examples.py) does. See
[Testing](Testing_Pyrolyze_Code.md).

## Common mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| A value is `None` or the default | No tap provides it in the context's lineage, or the wrong context was passed | Register the tap at or above the context you read from |
| All panes show the same value | The input was registered above the panes | Give each pane its own input tap, and use `destination_param_grips` |
| The component never updates | `use_grip` was not written as an assignment | `value = use_grip(GRIP, ctx)`, then use `value` |
| State resets on every render | Taps or contexts created in a component | Create them in the model |
| `DuplicateGrip` | A grip name defined twice | Define grips once, in a shared module |
| `RuntimeError` naming `install_grip_session` | `use_grip(GRIP)` without a context and no session installed | Pass a context, or install a session with `configure_store` |
