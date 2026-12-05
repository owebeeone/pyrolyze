"""Release-readiness lane L09: detector scope boundaries (CMP-10)."""

from __future__ import annotations

import pytest

from pyrolyze.compiler import PyRolyzeCompileError, compile_source, load_transformed_namespace
from pyrolyze.runtime import RenderContext, dirtyof


_PRELUDE = "from pyrolyze.api import pyrolyze\n"


def _render(body: str, component: str, *args: object) -> dict[str, object]:
    namespace = load_transformed_namespace(
        _PRELUDE + body,
        module_name="pkg.boundaries",
        filename="/virtual/pkg/boundaries.py",
    )
    namespace[component]._pyrolyze_meta._func(RenderContext(), dirtyof(), *args)
    return namespace


class _Dialog:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def exec(self) -> int:
        self.calls.append("exec")
        return 1

    def eval(self) -> int:
        self.calls.append("eval")
        return 7


def test_attribute_exec_in_event_handler_is_allowed() -> None:
    body = """
HANDLERS = []

@pyrolyze
def panel(dialog):
    def on_click():
        dialog.exec()
    HANDLERS.append(on_click)
"""
    dialog = _Dialog()
    namespace = _render(body, "panel", dialog)

    namespace["HANDLERS"][0]()
    assert dialog.calls == ["exec"]


def test_attribute_eval_in_component_is_allowed() -> None:
    body = """
SCORES = []

@pyrolyze
def panel(model):
    score = model.eval()
    SCORES.append(score)
"""
    model = _Dialog()
    namespace = _render(body, "panel", model)

    assert namespace["SCORES"] == [7]


def test_ordinary_loop_inside_nested_plain_function_is_allowed() -> None:
    body = """
HANDLERS = []

@pyrolyze
def panel(items):
    def on_click():
        seen = []
        for item in items:
            seen.append(item)
        return seen
    HANDLERS.append(on_click)
"""
    namespace = _render(body, "panel", (1, 2, 3))

    assert namespace["HANDLERS"][0]() == [1, 2, 3]


def test_generator_inside_nested_plain_function_is_allowed() -> None:
    body = """
HANDLERS = []

@pyrolyze
def panel():
    def gen():
        yield 1
        yield from (2, 3)
    HANDLERS.append(gen)
"""
    namespace = _render(body, "panel")

    assert list(namespace["HANDLERS"][0]()) == [1, 2, 3]


def test_class_body_inside_component_is_not_scanned() -> None:
    body = """
CLASSES = []

@pyrolyze
def panel():
    class Helper:
        def run(self, items):
            return [item for item in items]
        def evaluate(self, other):
            return other.eval()
    CLASSES.append(Helper)
"""
    namespace = _render(body, "panel")

    assert namespace["CLASSES"][0]().run((4, 5)) == [4, 5]


@pytest.mark.parametrize(
    ("statement", "reason"),
    [
        pytest.param("    exec('x = 1')\n", "Unsupported call 'exec'", id="bare-exec"),
        pytest.param("    value = eval('1')\n", "Unsupported call 'eval'", id="bare-eval"),
        pytest.param("    yield 1\n", "Unsupported 'yield'", id="yield"),
        pytest.param("    handler = make(exec('1'))\n", "Unsupported call 'exec'", id="nested-bare-exec"),
    ],
)
def test_bare_exec_eval_and_yield_in_component_body_are_rejected(statement: str, reason: str) -> None:
    source = _PRELUDE + "@pyrolyze\ndef panel():\n" + statement

    with pytest.raises(PyRolyzeCompileError) as excinfo:
        compile_source(source, module_name="pkg.boundaries", filename="/virtual/pkg/boundaries.py")

    assert excinfo.value.code == "PYR-E-UNSUPPORTED-SYNTAX"
    assert excinfo.value.line == 4
    assert reason in str(excinfo.value)


def test_unkeyed_loop_in_component_body_is_still_rejected() -> None:
    source = _PRELUDE + "@pyrolyze\ndef panel(items):\n    def ok():\n        pass\n    for item in items:\n        pass\n"

    with pytest.raises(PyRolyzeCompileError) as excinfo:
        compile_source(source, module_name="pkg.boundaries", filename="/virtual/pkg/boundaries.py")

    assert excinfo.value.code == "PYR-E-MISSING-KEY"
    assert excinfo.value.line == 6


def test_exec_in_nested_function_default_argument_is_rejected() -> None:
    source = _PRELUDE + "@pyrolyze\ndef panel():\n    def handler(value=exec('1')):\n        pass\n"

    with pytest.raises(PyRolyzeCompileError) as excinfo:
        compile_source(source, module_name="pkg.boundaries", filename="/virtual/pkg/boundaries.py")

    assert excinfo.value.code == "PYR-E-UNSUPPORTED-SYNTAX"
