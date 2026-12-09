"""Run the documentation examples in examples/docs/ headless, in both runtime modes.

The documentation site includes these files verbatim, so a failure here means a
published example is broken. Each scenario runs in its own process because the
runtime mode is fixed per process.
"""

from __future__ import annotations

import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

pytest.importorskip("grip_pyrolyze")
pytest.importorskip("pyrolyze_qt6")

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "docs"
MODES = ("transactional", "direct")

# Shared helpers for the scenario scripts: pump Qt until a condition holds.
_PRELUDE = textwrap.dedent(
    """
    import sys, time
    from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QCheckBox

    def settle(predicate, timeout=5.0):
        app = QApplication.instance()
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            app.processEvents()
            if predicate():
                return
            time.sleep(0.01)
        app.processEvents()
        assert predicate(), "condition not reached before the deadline"

    def child(root, kind, name):
        found = root.widget.findChild(kind, name)
        assert found is not None, f"no {kind.__name__} named {name!r}"
        return found
    """
)


def _run(example_dir: str, script: str, mode: str | None, extra_env: dict[str, str] | None = None) -> str:
    env = {k: v for k, v in os.environ.items() if k != "PYROLYZE_RUNTIME_MODE"}
    env["QT_QPA_PLATFORM"] = "offscreen"
    if mode is not None:
        env["PYROLYZE_RUNTIME_MODE"] = mode
    env.update(extra_env or {})
    result = subprocess.run(
        [sys.executable, "-c", _PRELUDE + textwrap.dedent(script)],
        cwd=EXAMPLES / example_dir,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    return result.stdout


@pytest.mark.parametrize("mode", MODES)
def test_quick_start_counter(mode: str) -> None:
    out = _run(
        "quick_start",
        """
        sys.path.insert(0, ".")
        import pyrolyze
        from counter_app import build
        from counter_model import CounterModel

        model = CounterModel()
        root = build(model)
        try:
            label = child(root, QLabel, "count")
            assert label.text() == "Clicked 0 times", label.text()
            child(root, QPushButton, "increment").click()
            settle(lambda: label.text() == "Clicked 1 times")
            print("mode", type(pyrolyze.active_runtime_mode()).__name__)
        finally:
            root.close()
            model.close()
        """,
        mode,
    )
    expected = "DirectRuntimeMode" if mode == "direct" else "TransactionalRuntimeMode"
    assert f"mode {expected}" in out


_BOARD_SCENARIO = """
sys.path.insert(0, ".")
import pyrolyze
from board_app import build
from board_model import BoardModel

model = BoardModel()
root = build(model)
try:
    total = child(root, QLabel, "total")
    add = child(root, QPushButton, "add")
    add.click()
    add.click()
    settle(lambda: root.widget.findChild(QLabel, "value:2") is not None)
    child(root, QPushButton, "inc:1").click()
    settle(lambda: child(root, QLabel, "value:1").text() == "Counter 1: 1")
    child(root, QPushButton, "inc:2").click()
    child(root, QPushButton, "inc:2").click()
    settle(lambda: total.text() == "Total: 3")
    child(root, QPushButton, "dec:2").click()
    settle(lambda: total.text() == "Total: 2")
    child(root, QPushButton, "remove:1").click()
    settle(lambda: root.widget.findChild(QLabel, "value:1") is None and total.text() == "Total: 1")

    # Local view state: compact view hides the row buttons; the counters stay.
    compact = child(root, QPushButton, "compact")
    compact.click()
    settle(lambda: root.widget.findChild(QPushButton, "inc:2") is None)
    assert child(root, QLabel, "value:2").text() == "Counter 2: 1"
    compact.click()
    settle(lambda: root.widget.findChild(QPushButton, "inc:2") is not None)
    print("mode", type(pyrolyze.active_runtime_mode()).__name__)
finally:
    root.close()
    model.close()
"""


@pytest.mark.parametrize("mode", MODES)
def test_tutorial_board(mode: str) -> None:
    out = _run("tutorial", _BOARD_SCENARIO, mode)
    expected = "DirectRuntimeMode" if mode == "direct" else "TransactionalRuntimeMode"
    assert f"mode {expected}" in out


@pytest.mark.parametrize(
    ("env_mode", "expected"),
    [(None, "DirectRuntimeMode"), ("transactional", "TransactionalRuntimeMode"), ("direct", "DirectRuntimeMode")],
)
def test_tutorial_app_defaults_to_direct_with_env_override(env_mode: str | None, expected: str) -> None:
    out = _run(
        "tutorial",
        """
        sys.path.insert(0, ".")
        import pyrolyze
        from board_app import choose_runtime_mode
        choose_runtime_mode()
        print("mode", type(pyrolyze.active_runtime_mode()).__name__)
        """,
        env_mode,
    )
    assert f"mode {expected}" in out


@pytest.mark.parametrize(
    ("pattern", "env_mode", "expected"),
    [
        ("always_direct()", None, "DirectRuntimeMode"),
        ("always_direct()", "transactional", "DirectRuntimeMode"),
        ("always_transactional()", "direct", "TransactionalRuntimeMode"),
        ("default_direct()", None, "DirectRuntimeMode"),
        ("default_direct()", "transactional", "TransactionalRuntimeMode"),
        ("default_transactional()", None, "TransactionalRuntimeMode"),
        ("default_transactional()", "direct", "DirectRuntimeMode"),
        ("from_command_line(['--runtime', 'direct'])", "transactional", "DirectRuntimeMode"),
        ("from_command_line(['--runtime', 'transactional'])", None, "TransactionalRuntimeMode"),
        ("from_command_line([])", "direct", "DirectRuntimeMode"),
        ("from_command_line([])", None, "TransactionalRuntimeMode"),
        ("None", "", "TransactionalRuntimeMode"),
    ],
)
def test_runtime_mode_patterns(pattern: str, env_mode: str | None, expected: str) -> None:
    out = _run(
        "runtime_mode",
        f"""
        sys.path.insert(0, ".")
        from mode_patterns import *
        {pattern}
        print("mode", runtime_mode_name())
        """,
        env_mode,
    )
    assert f"mode {expected}" in out


def test_runtime_mode_change_after_first_read_is_refused() -> None:
    _run(
        "runtime_mode",
        """
        sys.path.insert(0, ".")
        from mode_patterns import *
        assert runtime_mode_name() == "TransactionalRuntimeMode"
        always_transactional()  # same mode: allowed, does nothing
        try:
            always_direct()
        except RuntimeError:
            pass
        else:
            raise AssertionError("switching mode after it was read should raise")
        """,
        None,
    )


def test_tutorial_model_test_file_passes() -> None:
    """The model test shipped with the tutorial passes as written."""
    _run(
        "tutorial",
        """
        sys.path.insert(0, ".")
        from test_board_model import test_counters_and_total
        test_counters_and_total()
        """,
        None,
    )


def test_home_page_code_matches_the_quick_start_view() -> None:
    """docs/README.md shows the Quick Start view inline (it is also read on GitHub)."""
    home = (EXAMPLES.parents[1] / "docs" / "README.md").read_text(encoding="utf-8")
    block = home.split("```python\n", 1)[1].split("```", 1)[0]
    view = (EXAMPLES / "quick_start" / "counter_view.py").read_text(encoding="utf-8")

    def component(text: str) -> str:
        return text[text.index("@pyrolyze\ndef"):].strip()

    assert component(block) == component(view)
