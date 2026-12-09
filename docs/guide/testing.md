# Testing your UI

You test a PyRolyze UI with ordinary `pytest`. A test mounts the real
component with the same `mount_root` your app uses, clicks and types into
the real widgets, and checks what they show. No window appears on screen, so
the tests run on a laptop or a CI server alike. (Tk tests still need a
display; see [Testing Tk views](#testing-tk-views).)

This page builds a small test suite step by step. The files are shown in
full, except `test_counter_view.py`, which is shown a piece at a time; put the
pieces together and the whole suite passes as printed.

## The short version

1. Put your state in a GRIP model, so you can test it without any UI.
2. Mount the view with `mount_root(view, model)` in a pytest fixture, and close
   it afterwards.
3. Give the widgets you want to check an `objectName=`, and find them with
   `findChild`.
4. Click and type with Qt's own tools (`button.click()`, `QTest.keyClicks`).
5. Updates show up on the next turn of the event loop, so **wait** for the
   expected text, with a timeout.

## What you need

Install `pytest` alongside PyRolyze, your backend (`pyrolyze-qt6` or
`pyrolyze-tk`) and `grip-pyrolyze`. If you followed
[Installation](../getting-started/installation.md), you only need to add
`pytest`:

```bash
pip install pytest
```

You do not need any other pytest plugin.

PyRolyze ships a pytest plugin that loads by itself. It turns on the import
hook, so every `#@pyrolyze` module your tests import is compiled, just as it
is when your app runs.

Here is the example project. The tests sit next to the code to keep it
simple; a `tests/` folder works the same way.

```text
counter/
├── conftest.py
├── counter_model.py        # GRIP grips and the model (plain Python)
├── counter_view.py         # the Qt view (#@pyrolyze)
├── tk_counter_view.py      # the same view for Tk (#@pyrolyze)
├── greeting_view.py        # a view that reads the session context
├── helpers.py              # wait_until()
├── test_counter_model.py
├── test_counter_view.py
├── test_greeting_view.py
├── test_tk_counter_view.py
└── test_direct_mode.py     # optional: runs the view tests in Direct Mode
```

Run the suite from the `counter/` folder:

```bash
python -m pytest
```

## Step 1: keep windows off the screen

`conftest.py` is the first file pytest loads, so it is the place to tell Qt
to draw into memory instead of onto the screen:

```python
# conftest.py
import os

# Must run before anything imports Qt: render widgets without opening windows.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
```

`QT_QPA_PLATFORM=offscreen` must be set **before** anything imports Qt, which
is why it lives at the top of `conftest.py`. `setdefault` lets you override it
from the shell when you want to watch a test run.

## The app under test

The app is a counter with a name field. Its state lives in GRIP, in a plain
Python module with no UI code at all:

```python
# counter_model.py
from grip_core import Grip, GripContext, Grok, create_atom_value_tap, create_function_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip


class CounterGrips:
    COUNT: Grip[int] = define_grip("Counter.Count", 0)
    PARITY: Grip[str] = define_grip("Counter.Parity", "even")
    NAME: Grip[str] = define_grip("Counter.Name", "")


class CounterModel:
    def __init__(self) -> None:
        self.grok = Grok(GRIP_DEFAULT_REGISTRY)
        self.context: GripContext = self.grok.main_presentation_context
        self.count_tap = create_atom_value_tap(CounterGrips.COUNT, initial=0)
        self.name_tap = create_atom_value_tap(CounterGrips.NAME, initial="")
        home = self.grok.main_home_context
        home.register_tap(self.count_tap)
        home.register_tap(self.name_tap)
        home.register_tap(create_function_tap(
            provides=[CounterGrips.PARITY],
            home_param_grips=[CounterGrips.COUNT],
            compute=lambda args: {CounterGrips.PARITY:
                "even" if args.get_home_param(CounterGrips.COUNT) % 2 == 0 else "odd"},
        ))

    def increment(self) -> None:
        self.count_tap.update(lambda n: n + 1)

    def reset(self) -> None:
        self.count_tap.set(0)

    def set_name(self, text: str) -> None:
        self.name_tap.set(text)

    def close(self) -> None:
        self.grok.close()
```

The view only reads grips and calls the model's methods:

```python
#@pyrolyze
# counter_view.py
from grip_pyrolyze import use_grip
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt

from counter_model import CounterGrips, CounterModel


@pyrolyze
def counter_view(model: CounterModel) -> None:
    count = use_grip(CounterGrips.COUNT, model.context)
    parity = use_grip(CounterGrips.PARITY, model.context)
    name = use_grip(CounterGrips.NAME, model.context)
    with Qt.CQWidget(objectName="counter"):
        with Qt.CQVBoxLayout():
            Qt.CQLineEdit(text=name, objectName="name", on_textEdited=model.set_name)
            Qt.CQLabel(f"{name or 'Nobody'} clicked {count} times ({parity})", objectName="summary")
            Qt.CQPushButton("+1", objectName="increment", on_clicked=model.increment)
            Qt.CQPushButton("Reset", objectName="reset", on_clicked=model.reset)
```

If this shape is new to you, [Managing state](state.md) explains grips, taps
and models. The important point for testing is the split: the model holds the
state and the logic, and the view just shows it.

## Step 2: test the model without any UI

Because the model is plain Python, the quickest tests do not need Qt at all:

```python
# test_counter_model.py
import time

from counter_model import CounterGrips, CounterModel


def eventually(predicate, timeout=2.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return predicate()


def test_increment_and_parity():
    model = CounterModel()
    try:
        parity = model.grok.query(CounterGrips.PARITY, model.context)
        assert parity.get() == "even"

        model.increment()
        assert model.count_tap.get() == 1
        assert eventually(lambda: parity.get() == "odd")

        model.reset()
        assert model.count_tap.get() == 0
        assert eventually(lambda: parity.get() == "even")
    finally:
        model.close()
```

Three things to notice:

- `tap.get()` returns the new value as soon as you set it.
- `model.grok.query(grip, context)` gives you a live handle on a grip's
  value. Call `.get()` on it whenever you want the current value.
- A **derived** value, such as the parity from the function tap, may arrive a
  moment later from GRIP's background thread. Do not assert it straight away;
  poll for it with a deadline, as `eventually` does.

!!! tip
    Most of your logic belongs in the model, and most of your tests can be
    model tests like this one. They are fast and never flaky. Keep the UI
    tests for "does the screen show the right thing" and "does this click
    reach the model".

## Step 3: render a component in a test

To test the view, mount it exactly as the app does. Two fixtures do the work:
one builds the model, one mounts the view and cleans up afterwards.

```python
# test_counter_view.py
import pytest
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel, QLineEdit, QPushButton
from pyrolyze_qt6.native_host import mount_root

from counter_model import CounterModel
from counter_view import counter_view
from helpers import wait_until


@pytest.fixture
def model():
    model = CounterModel()
    yield model
    model.close()


@pytest.fixture
def root(model):
    root = mount_root(counter_view, model)
    yield root
    root.close()


def summary(root):
    return root.widget.findChild(QLabel, "summary").text()
```

`mount_root(counter_view, model)` passes `model` to the component as its first
argument. It returns a root object with:

- `root.widget`, the top native widget (here the `QWidget` named `counter`);
- `root.host.app`, the `QApplication`;
- `root.close()`, which unmounts everything and runs cleanups.

The **first render happens inside `mount_root`**, so you can check it straight
away:

```python
def test_first_render(root):
    assert summary(root) == "Nobody clicked 0 times (even)"
```

### Finding widgets

Give any widget you want to look at an `objectName=` in the view, then find it
with Qt's `findChild(type, name)`. The `summary` helper above does this for
the label.

## Step 4: wait for updates

After a click or a model change, PyRolyze schedules a re-render on the Qt
event loop. A test has no running event loop, so it must give Qt a chance to
process events. This small helper does that until the expected state shows
up, or gives up after two seconds:

```python
# helpers.py
import time


def wait_until(app, predicate, timeout=2.0):
    """Let Qt process events until predicate() is true or the timeout runs out."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    return predicate()
```

!!! warning
    Do not replace `wait_until` with a single `app.processEvents()` or a fixed
    `sleep`. GRIP may deliver a change from another thread a little later, and
    a test that does not wait for it passes on your machine and fails on a
    slow CI server.

## Step 5: simulate events

Use Qt's own tools to drive the widgets. A button's `click()` emits `clicked`,
which runs the `on_clicked` handler:

```python
def test_clicking_the_button(root):
    root.widget.findChild(QPushButton, "increment").click()
    assert wait_until(root.host.app, lambda: summary(root) == "Nobody clicked 1 times (odd)")
```

For typing, `QTest.keyClicks` sends real key presses, so the field emits
`textEdited` just as it would for a user:

```python
def test_typing_into_the_name_field(root, model):
    name_field = root.widget.findChild(QLineEdit, "name")
    QTest.keyClicks(name_field, "Ada")
    assert model.name_tap.get() == "Ada"
    assert wait_until(root.host.app, lambda: summary(root) == "Ada clicked 0 times (even)")
    assert name_field.text() == "Ada"
```

The handler `model.set_name` stores the text straight away, so the test can
check the model immediately. The label is re-rendered, so the test waits for
it. The last line checks that the controlled field kept what was typed. See
[Events and input](events-and-input.md) for how `text=` and `on_textEdited`
work together.

## Assert on GRIP state

You can drive the test from the other side, too: change the model, then check
the screen. This is how you test what a user sees when data arrives from a
network call or a background thread:

```python
def test_screen_follows_the_model(root, model):
    model.count_tap.set(41)
    assert wait_until(root.host.app, lambda: summary(root) == "Nobody clicked 41 times (odd)")
    model.reset()
    assert wait_until(root.host.app, lambda: summary(root) == "Nobody clicked 0 times (even)")
```

## Views that use the session context

Some views call `use_grip(GRIP)` without a context, and read from the
session installed with `install_grip_session`. Install the session in the test
the same way the app does, with `configure_store=`:

```python
#@pyrolyze
# greeting_view.py
from grip_core import Grip
from grip_pyrolyze import define_grip, use_grip
from pyrolyze.api import pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt

GREETING: Grip[str] = define_grip("Greeting.Text", "...")


@pyrolyze
def greeting_view() -> None:
    greeting = use_grip(GREETING)  # no context: reads the session's context
    Qt.CQLabel(f"Greeting: {greeting}")
```

```python
# test_greeting_view.py
from grip_core import Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, install_grip_session
from pyrolyze_qt6.native_host import mount_root

from greeting_view import GREETING, greeting_view
from helpers import wait_until


def test_greeting_from_the_session():
    grok = Grok(GRIP_DEFAULT_REGISTRY)
    tap = create_atom_value_tap(GREETING, initial="hello")
    grok.main_home_context.register_tap(tap)
    root = mount_root(greeting_view, configure_store=lambda store: install_grip_session(store, grok))
    try:
        assert root.widget.text() == "Greeting: hello"  # the root widget is the label itself
        tap.set("bonjour")
        assert wait_until(root.host.app, lambda: root.widget.text() == "Greeting: bonjour")
    finally:
        root.close()
        grok.close()
```

When the component's root is a single widget, `root.widget` is that widget
itself (here the label), so there is nothing to search for.

## Testing Tk views

Tk views are tested the same way. The differences:

- Tk widgets have no `objectName`. Find them by walking
  `winfo_children()`, and read their text with `cget("text")`.
- Click a button with `invoke()`.
- Pump Tk's events with `update()` instead of `processEvents()`.

```python
#@pyrolyze
# tk_counter_view.py
from grip_pyrolyze import use_grip
from pyrolyze.api import mount, pyrolyze
from pyrolyze_tk.generated_library import TkinterUiLibrary as Tk

from counter_model import CounterGrips, CounterModel


@pyrolyze
def tk_counter_view(model: CounterModel) -> None:
    count = use_grip(CounterGrips.COUNT, model.context)
    parity = use_grip(CounterGrips.PARITY, model.context)
    with Tk.CTtkFrame(padding=12):
        with mount(Tk.mounts.pack(pady=4)):
            Tk.CTtkLabel(text=f"Clicked {count} times ({parity})")
            Tk.CTtkButton(text="+1", on_command=model.increment)
```

`with mount(Tk.mounts.pack(pady=4)):` places the label and button with Tk's
`pack`; see [Layout and mount points](layout-and-mount-points.md).

```python
# test_tk_counter_view.py
import time
from tkinter import ttk

import pytest
from pyrolyze_tk.native_host import mount_root

from counter_model import CounterModel
from tk_counter_view import tk_counter_view


def wait_until(tk_root, predicate, timeout=2.0):
    """Let Tk process events until predicate() is true or the timeout runs out."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        tk_root.update()
        if predicate():
            return True
        time.sleep(0.01)
    return predicate()


@pytest.fixture
def model():
    model = CounterModel()
    yield model
    model.close()


@pytest.fixture
def root(model):
    root = mount_root(tk_counter_view, model, title="Counter under test")
    yield root
    root.close()


def find(root, widget_type):
    return [w for w in root.widget.winfo_children() if isinstance(w, widget_type)]


def test_clicking_the_tk_button(root):
    (label,) = find(root, ttk.Label)
    (button,) = find(root, ttk.Button)
    assert label.cget("text") == "Clicked 0 times (even)"

    button.invoke()
    assert wait_until(root.host.root, lambda: label.cget("text") == "Clicked 1 times (odd)")
```

The window never appears, because the test never calls `root.host.run()`.

!!! note
    Tk has no offscreen mode, so it needs a display even though the window
    stays hidden. That is fine on Windows and macOS desktops. On a headless
    Linux CI runner you need a virtual display, such as Xvfb.

## Optional: test in both runtime modes

!!! tip "Extra confidence: run the suite in Direct Mode too"
    PyRolyze can run your components in two ways, called runtime modes:
    Transactional (the default) and Direct. You never have to choose one, and
    your components should behave the same in both. If you want extra
    confidence, run the suite once in each. [Runtime modes](../user/Runtime_Modes.md)
    explains the difference.

    A process picks its mode once, at the first `mount_root`, so you run
    pytest once per mode.

    On macOS or Linux:

    ```bash
    python -m pytest
    PYROLYZE_RUNTIME_MODE=direct python -m pytest
    ```

    In Windows PowerShell:

    ```powershell
    python -m pytest
    $env:PYROLYZE_RUNTIME_MODE = "direct"; python -m pytest; Remove-Item Env:PYROLYZE_RUNTIME_MODE
    ```

    To see which mode a run used, add this hook to the end of `conftest.py`:

    ```python
    def pytest_report_header(config):
        import pyrolyze

        return f"pyrolyze runtime mode: {pyrolyze.active_runtime_mode()}"
    ```

    pytest then prints a line like this at the top of the run:

    ```text
    pyrolyze runtime mode: DirectRuntimeMode(cache_tag='direct')
    ```

    If you would rather have one `pytest` command cover both, add a test that
    runs the view tests again in a child process with Direct Mode switched on.
    When the outer run is already in Direct Mode, it skips itself:

    ```python
    # test_direct_mode.py
    import os
    import subprocess
    import sys
    from pathlib import Path

    import pytest


    @pytest.mark.skipif(
        os.environ.get("PYROLYZE_RUNTIME_MODE") == "direct",
        reason="already running in Direct Mode",
    )
    def test_view_tests_pass_in_direct_mode():
        env = {**os.environ, "PYROLYZE_RUNTIME_MODE": "direct"}
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "test_counter_view.py"],
            cwd=Path(__file__).parent,
            env=env,
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, result.stdout + result.stderr
    ```

## Common problems

| Symptom | Cause and fix |
| --- | --- |
| A check passes locally but fails on CI, or passes only sometimes. | The test checked before the re-render arrived. Wait with `wait_until` instead of asserting straight away. |
| `PyrolyzeNotCompiledError` when a test imports a view. | The view module has no `#@pyrolyze` marker in its first two lines. Add it. |
| `DuplicateGrip: Grip '...' is already registered` | A grip is defined inside a test or fixture, so it is defined again on the next test. Define grips once, at module level, as `counter_model.py` does. |
| A window flashes up, or Qt fails on a machine with no display. | `QT_QPA_PLATFORM` was set too late. Set it at the top of `conftest.py`, before anything imports Qt. |
| `findChild` returns `None`. | The widget has no `objectName`, or the root widget is the widget you are looking for (use `root.widget` directly). |
| Tests slow down or leak threads. | Close what you open: `root.close()` and `model.close()` in fixture teardown. |
| `PytestAssertRewriteWarning: Module already imported so cannot be rewritten; pyrolyze` | Harmless. It appears when PyRolyze's import hook is set up before pytest starts. |

## Going deeper

- [Runtime modes](../user/Runtime_Modes.md) covers the two modes in detail.
- [How PyRolyze tests itself (for contributors)](../user/Testing_Pyrolyze_Code.md)
  is about PyRolyze's own test suite, not about testing your app.
- PyRolyze also ships a `pyrolyze.testing` package. It is a provisional
  toolkit for people who build backends; you do not need it to test an app.

---

**Next:** [Troubleshooting](troubleshooting.md)
