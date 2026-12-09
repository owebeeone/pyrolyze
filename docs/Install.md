# Install

PyRolyze needs Python 3.12 or later (3.12 to 3.15 are supported). Install it into
a virtual environment together with one backend, the package that turns
components into native widgets, and GRIP for application state.

## Qt 6 (recommended)

```sh
python -m pip install "pyrolyze>=0.1.2" "pyrolyze-qt6>=0.1.2" grip-pyrolyze
```

`pyrolyze-qt6` brings in PySide6. `grip-pyrolyze` brings in `grip-core-py`,
the GRIP state graph (imported as `grip_core`). This is the set the
[Quick Start](Quick_Start.md) and [Tutorial](Tutorial.md) use.

## Other backends

| Backend | Install | Status |
| --- | --- | --- |
| Qt 6 (PySide6) | `pip install "pyrolyze-qt6>=0.1.2"` | Released |
| Tkinter | `pip install "pyrolyze-tk>=0.1.1"` | Released. Uses the Tcl/Tk that ships with Python. |
| Dear PyGui | `pip install "pyrolyze-dearpygui @ git+https://github.com/owebeeone/pyrolyze-dearpygui"` | Not yet on PyPI |
| AppKit (macOS) | `pip install "pyrolyze-appkit @ git+https://github.com/owebeeone/pyrolyze-appkit"` | Not yet on PyPI |

Each backend has a `mount_root` function that mounts a component and returns a
root you run and close. See [Backends](user/Backends.md) for what differs
between them.

## Versions

- These docs describe **PyRolyze 0.1.2** with **pyrolyze-qt6 0.1.2** and
  **pyrolyze-tk 0.1.1**, or later. Those releases add Direct Mode, runtime mode
  selection (`configure_runtime`, `PYROLYZE_RUNTIME_MODE`) and the `mount_root`
  options the guides use. Earlier backend releases always run Transactional
  Mode: pyrolyze-qt6 0.1.1's `mount_root` takes only the component and its
  arguments, and pyrolyze-tk 0.1.0 has no `mount_root`. See
  [Choosing a Runtime Mode](user/Runtime_Modes.md).
- PyRolyze is in beta. Pin compatible versions, for example
  `pyrolyze>=0.1.2,<0.2`.

## Check the install

```sh
python -c "import pyrolyze, grip_pyrolyze, pyrolyze_qt6; print(type(pyrolyze.active_runtime_mode()).__name__)"
```

It prints the runtime mode this process would use: `TransactionalRuntimeMode`
unless `PYROLYZE_RUNTIME_MODE` says otherwise.

## Loading compiled components

PyRolyze compiles modules marked `#@pyrolyze` as they are imported. Importing
`pyrolyze` (or `grip_pyrolyze`) installs the import hook, so import it before
your components. Components cannot live in the script you run directly, because
Python never imports that file as a module: put them in a module and import it.
The [Quick Start](Quick_Start.md) shows the layout.

To have every interpreter in an environment install the hook at start-up, run
this once:

```sh
pyrolyze-import-hook-pth install
```

Under pytest, PyRolyze's plugin installs the hook for you.

## Next

- [Quick Start](Quick_Start.md): a working app in three short files.
- [Tutorial](Tutorial.md): a larger app, step by step.
