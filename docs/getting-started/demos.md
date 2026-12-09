# Demos

The [grip-py-demo](https://github.com/owebeeone/grip-py-demo) repository holds
complete applications built with PyRolyze and GRIP. They use live data, custom
widgets, animation and both released backends, and they keep their state in
GRIP, as [State with GRIP](../guide/state.md) recommends. Each is described in
the repository's README.

Every demo honours `PYROLYZE_RUNTIME_MODE`, so you can run any of them in
either [runtime mode](../user/Runtime_Modes.md).

| Demo | Command | What to look at |
| --- | --- | --- |
| **GRIP PyRolyze demo** (Qt) | `grip-pyrolyze-demo` | The reference app. Pages for a clock, a calculator whose buttons are grips, weather with two independent location panes, and live coin prices. An inspector dock shows the live GRIP graph and the source of the current page. |
| **Tk edition** | `grip-pyrolyze-tk-demo` | The same pages and the same GRIP runtime, rendered with native Tk widgets. |
| **Financial charts** | `grip-financial-charts-demo` | Ticker history in a native Qt chart. Atom taps hold the chart settings, an async tap loads history, and function taps derive the curves. |
| **Harmonic oscillator** | `grip-harmonic-oscillator-demo` | Animation: an async stream tap supplies clock ticks, and function taps derive the curve and the moving marker. |
| **File compare** | `grip-file-compare-demo left.txt right.txt` | Building and registering custom Qt widgets for a two-way text comparison. |
| **File compare, coordinated** | `grip-file-compare-coordination-demo left.txt right.txt` | Coordinating two stock Qt editors through GRIP: differences, selection and linked scrolling. |

## Running the demos

The demos run with [uv](https://docs.astral.sh/uv/) from a checkout of
grip-py-demo, and need PyRolyze 0.1.2 or later. To run the main demo against
the published packages:

```sh
git clone https://github.com/owebeeone/grip-py-demo
cd grip-py-demo
uv run scripts/run_pyrolyze_demo_pypi.py
```

Inside a development workspace that also holds the PyRolyze and GRIP
checkouts, run any demo with `uv run --locked <command>`. Some demos need an
extra, which the README lists:

```sh
uv run --locked --extra tk grip-pyrolyze-tk-demo
uv run --locked --extra financial-charts grip-financial-charts-demo
uv run --locked --extra harmonic-oscillator grip-harmonic-oscillator-demo
```

Choose the runtime mode the usual way:

```sh
PYROLYZE_RUNTIME_MODE=direct uv run --locked grip-pyrolyze-demo
```

On Windows, in PowerShell:

```powershell
$env:PYROLYZE_RUNTIME_MODE = "direct"; uv run --locked grip-pyrolyze-demo
```

## Where to read the code

The GRIP PyRolyze demo is laid out the way [State with GRIP](../guide/state.md)
recommends: grips, a model that owns the taps and the intent methods, and
components that only read grips. Paths are relative to grip-py-demo's `src/`.
The taps are shared with the plain PySide6 demo, so they live in
`grip_py_demo/shared/`.

| File | Pattern |
| --- | --- |
| `grip_pyrolyze_demo/grips.py` | Grip definitions |
| `grip_pyrolyze_demo/demo_runtime.py` | The model: owns the `Grok`, taps, contexts and intent methods |
| `grip_py_demo/shared/taps.py` | A pushed tap (clock), action grips (calculator), a per-pane tap (weather) |
| `grip_py_demo/shared/openmeteo_taps.py` | Background-fetch `BaseTap` subclasses, chained through destination parameters |
| `grip_pyrolyze_demo/coin_scopes.py` | Per-visit matching contexts |
| `grip_pyrolyze_demo/ui.py` | The `@pyrolyze` components |
| `grip_pyrolyze_demo/main.py` | Host wiring, including the runtime mode |

## Backend examples

The backend repositories also have small examples of their own widgets,
including grid layouts and authored `mount(...)`. See
[Examples](../user/Examples.md).
