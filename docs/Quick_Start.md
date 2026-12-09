# Quick Start

This builds a Qt counter in three short files. It uses GRIP for state from the
start: the count lives in a **grip**, a **tap** holds its value, and the view
reads it with `use_grip`. That split is how PyRolyze apps are meant to be
written, and it scales from this example to large applications.

Install first if you have not:

```sh
python -m pip install "pyrolyze>=0.1.2" "pyrolyze-qt6>=0.1.2" grip-pyrolyze
```

## 1. The model

The model owns the state and every change to it. Save it as `counter_model.py`:

```python
--8<-- "examples/docs/quick_start/counter_model.py"
```

- `define_grip` names a value and gives its default.
- `create_atom_value_tap` provides the value and lets the model set it.
- `increment` is an **intent**: the only way the UI changes the count.

## 2. The view

Save this as `counter_view.py`. The `#@pyrolyze` marker on the first line tells
PyRolyze to compile the module when it is imported.

```python
--8<-- "examples/docs/quick_start/counter_view.py"
```

- `@pyrolyze` makes `counter` a component.
- `count = use_grip(COUNT, model.context)` reads the current value and
  re-renders the component whenever it changes. Write it as an assignment:
  that is how PyRolyze tracks it.
- `Qt.CQ...` are native Qt widgets. `with` nests children inside containers.
- The button calls the model's intent. The view never changes state itself.

## 3. The app

Save this as `counter_app.py`:

```python
--8<-- "examples/docs/quick_start/counter_app.py"
```

`import pyrolyze` must come before the view is imported, so the view gets
compiled. `mount_root` mounts the component into a Qt window and returns a
root; `root.host.exec()` shows the window and runs Qt's event loop until it
closes.

## Run it

```sh
python counter_app.py
```

A window shows **Clicked 0 times**. Each click on **Click me** goes to the
model, the model updates the grip, and the label re-renders.

The app prints the runtime mode it is using:

```text
PyRolyze runtime mode: TransactionalRuntimeMode
```

Run it in the faster Direct Mode with:

```sh
PYROLYZE_RUNTIME_MODE=direct python counter_app.py
```

```text
PyRolyze runtime mode: DirectRuntimeMode
```

The code is the same in both modes. To make an app default to one mode, see
[Choosing a Runtime Mode](user/Runtime_Modes.md).

## Why a model and grips, not `use_state`?

PyRolyze also has `use_state`, which keeps a value inside one component. It is
the right tool for small details of a single view, such as whether a panel is
expanded. Application state belongs in GRIP:

- any component can read it, without passing values down the tree;
- the model can be tested without a UI;
- derived values, background data and other sources plug in as taps without
  changing the view.

[State with GRIP](user/State_With_Grip.md) explains the model in full.

## Next

- [Tutorial](Tutorial.md): lists, derived values and local view state.
- [Demos](Demos.md): larger applications to run and read.
