# Demos

Two sets of runnable code show PyRolyze and GRIP working together.

- **Small examples** in this repository, which the documentation includes and
  the test suite runs in both runtime modes.
- **Full demo applications** in
  [grip-py-demo](https://github.com/owebeeone/grip-py-demo), which use live
  data, custom widgets, animation and several backends.

All of them keep application state in GRIP and use `use_state` only for small
details of one view.

## Small examples

| Example | What it shows | Code |
| --- | --- | --- |
| Quick Start counter | One grip, one atom tap, one intent; the model/view/app split | [`examples/docs/quick_start/`](../examples/docs/quick_start/) |
| Tutorial counter board | Keyed lists, a component per row, a derived total from a function tap, local view state, an app that defaults to Direct Mode | [`examples/docs/tutorial/`](../examples/docs/tutorial/) |
| Runtime mode patterns | Defaulting to either mode, forcing a mode, a command-line flag, reporting the mode | [`examples/docs/runtime_mode/`](../examples/docs/runtime_mode/) |

They are not part of the installed packages. Clone the repository, then run
them from their directory after the [install](Install.md):

```sh
git clone https://github.com/owebeeone/pyrolyze
cd pyrolyze/examples/docs/tutorial
python board_app.py
```

## Full demo applications

The [grip-py-demo](https://github.com/owebeeone/grip-py-demo) repository holds
larger apps. Each is described in its README, and each one honours
`PYROLYZE_RUNTIME_MODE`, so you can run any of them in either runtime mode.

| Demo | Command | What to look at |
| --- | --- | --- |
| **GRIP PyRolyze demo** (Qt) | `grip-pyrolyze-demo` | The reference app. Pages for a clock, a calculator whose buttons are grips, weather with two independent location panes, and live coin prices. An inspector dock shows the live GRIP graph and the source of the current page. |
| **Tk edition** | `grip-pyrolyze-tk-demo` | The same pages and the same GRIP runtime, rendered with native Tk widgets. |
| **Financial charts** | `grip-financial-charts-demo` | Ticker history in a native Qt chart. Atom taps hold the chart settings, an async tap loads history, and function taps derive the curves. |
| **Harmonic oscillator** | `grip-harmonic-oscillator-demo` | Animation: an async stream tap supplies clock ticks, and function taps derive the curve and the moving marker. |
| **File compare** | `grip-file-compare-demo left.txt right.txt` | Building and registering custom Qt widgets for a two-way text comparison. |
| **File compare, coordinated** | `grip-file-compare-coordination-demo left.txt right.txt` | Coordinating two stock Qt editors through GRIP: differences, selection and linked scrolling. |

### Running the demos

The demos run with [uv](https://docs.astral.sh/uv/) from a checkout of
grip-py-demo, and need PyRolyze 0.1.2 or later. To run the main demo against
the published packages:

```sh
git clone https://github.com/owebeeone/grip-py-demo
cd grip-py-demo
uv run scripts/run_pyrolyze_demo_pypi.py
```

Inside a development workspace that also holds the PyRolyze and GRIP
checkouts, run any demo with `uv run --locked <command>`; the README lists the
extras some of them need (for example `--extra financial-charts`). Choose the
runtime mode the usual way:

```sh
PYROLYZE_RUNTIME_MODE=direct uv run --locked grip-pyrolyze-demo
```

### Where to read the code

The GRIP PyRolyze demo is laid out the way the [State with GRIP](user/State_With_Grip.md)
guide recommends. Paths are relative to grip-py-demo's `src/`. The taps are
shared with the plain PySide6 demo, so they live in `grip_py_demo/shared/`.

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

Each backend repository also has examples of its own widgets, including grid
layouts and authored `mount(...)`. See [Backend Examples](user/Examples.md).
