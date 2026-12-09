# Tutorial: a counter board

This tutorial builds a small Qt app: a board of named counters with a running
total. Along the way it covers how a PyRolyze app is put together:

1. grips and taps hold the application state
2. a model owns every change to that state
3. components read grips and call the model
4. keyed loops render lists
5. derived values come from function taps
6. local view state uses `use_state`
7. the app chooses its runtime mode

The finished code is in
[`examples/docs/tutorial/`](../examples/docs/tutorial/): `board_model.py`,
`board_view.py`, `board_app.py`, and a model test, `test_board_model.py`. The
steps below show excerpts. To run the app, copy the complete files (or clone
the repository). It assumes the [Quick Start](Quick_Start.md) setup.

## 1. Name the state with grips

A **grip** names a value the UI needs, with a default. Define grips once, at
import time, in the model module:

```python
--8<-- "examples/docs/tutorial/board_model.py:grips"
```

`COUNTERS` is a tuple of immutable `Counter` records. Immutable values make
changes easy to detect: an update builds a new tuple rather than editing the
old one. `TOTAL` has no default (`value_type=int`), so it reads as `None` until
something provides it.

## 2. Provide the state with taps

A **tap** provides values for grips. The model creates its taps and registers
them on a context in a `Grok`, the GRIP graph:

```python
--8<-- "examples/docs/tutorial/board_model.py:taps"
```

- `create_atom_value_tap` holds a value the model can set: here, the counters.
- `create_function_tap` computes values from other grips. With
  `home_param_grips=[COUNTERS]`, GRIP recomputes `TOTAL` whenever `COUNTERS`
  changes. No component has to remember to update the total.

## 3. Change state through intents

The model's methods are the only way state changes. Each builds a new value
from the old one:

```python
--8<-- "examples/docs/tutorial/board_model.py:intents"
```

Because all changes go through the model, you can test the app's behavior
without a UI: call `add_counter()` and read
`model.grok.query(COUNTERS, model.context).get()`.

## 4. Render a list with a component per row

Each counter gets its own `counter_row` component:

```python
--8<-- "examples/docs/tutorial/board_view.py:row"
```

- A component is a function decorated with `@pyrolyze`. Its arguments are its
  inputs: when they change, it re-renders.
- `partial(model.change, counter.id, 1)` binds the intent to this row.
- `if not compact:` is ordinary Python. When it flips, the buttons are created
  or removed.
- `objectName` gives widgets stable names, which tests use to find them.

## 5. Read grips in the board

```python
--8<-- "examples/docs/tutorial/board_view.py:board"
```

- `counters = use_grip(COUNTERS, model.context)` subscribes the board to the
  list. Adding, changing or removing a counter re-renders it.
- `for counter in keyed(counters, key=lambda c: c.id):` renders one row per
  counter. The key tells PyRolyze which row is which, so removing counter 1
  removes exactly that row and leaves the others' widgets in place. A loop
  over a changing list must use `keyed`. The compiler rejects one that does
  not.
- `TOTAL` is computed on GRIP's worker thread, so it arrives just after the
  counters change. The view shows `-` until it has a value. PyRolyze applies
  the update on the UI thread for you.

## 6. Keep view details in local state

Whether rows show their buttons is a detail of this one view. Nothing else in
the app cares, and it does not need to survive the window closing. That is the
case for `use_state`:

```python
compact, set_compact = use_state(False)
```

`use_state` returns the value and a setter. The setter takes a new value, or a
function from the old value to the new one, as in
`set_compact(lambda c: not c)`. Changing it re-renders the board.

The rule of thumb:

| State | Where it lives |
| --- | --- |
| Anything the app is *about*: data, selections other views react to, settings | A grip, changed through the model |
| Derived from other state | A function tap |
| A detail of one view: expanded, hovered, which tab of a panel is showing | `use_state` |

When in doubt, use a grip. Moving state from `use_state` into GRIP later means
changing every component that passes it around.

## 7. Choose the runtime mode and run

PyRolyze has two runtimes. They run the same code but apply updates to the
widgets differently. Direct Mode is faster, and Transactional Mode has stronger
guarantees when a render fails. This app makes Direct Mode its default, while
still letting `PYROLYZE_RUNTIME_MODE` override it:

```python
--8<-- "examples/docs/tutorial/board_app.py:mode"
```

```python
--8<-- "examples/docs/tutorial/board_app.py:main"
```

The mode must be chosen before the first `mount_root`, which fixes it for the
process. Run the app:

```sh
python board_app.py
```

```text
PyRolyze runtime mode: DirectRuntimeMode
```

Force Transactional Mode for one run:

```sh
PYROLYZE_RUNTIME_MODE=transactional python board_app.py
```

[Choosing a Runtime Mode](user/Runtime_Modes.md) covers the other ways to set
it and what differs between the modes.

## Testing it

The tests for this tutorial are in
[`tests/test_doc_examples.py`](../tests/test_doc_examples.py). They run the
app with Qt offscreen in both modes, click the buttons by `objectName` and
wait for the labels to change. [Testing](user/Testing_Pyrolyze_Code.md)
describes the approach.

## Next

- [State with GRIP](user/State_With_Grip.md): contexts, per-pane state,
  background data and swapping data sources.
- [Demos](Demos.md): larger apps built the same way.
