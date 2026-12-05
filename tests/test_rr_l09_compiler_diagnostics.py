"""Release-readiness lane L09: compiler diagnostics reach the caller (CMP-3)."""

from __future__ import annotations

import inspect

import pytest

from pyrolyze.compiler import PyRolyzeCompileError, compile_source, compile_source_with_env


_PRELUDE = "from pyrolyze.api import pyrolyze, keyed\n"

_FILENAME = "/virtual/pkg/broken.py"


def _compile(body: str) -> object:
    return compile_source(_PRELUDE + body, module_name="pkg.broken", filename=_FILENAME)


@pytest.mark.parametrize(
    ("body", "code", "line"),
    [
        pytest.param(
            "@pyrolyze\ndef ok():\n    pass\n\n@pyrolyze\nasync def bad():\n    pass\n",
            "PYR-E-ASYNC-UNSUPPORTED",
            7,
            id="async-component",
        ),
        pytest.param(
            "@pyrolyze\ndef bad():\n    try:\n        x = 1\n    except Exception:\n        pass\n",
            "PYR-E-PHASE4-STRUCTURE",
            4,
            id="try",
        ),
        pytest.param(
            "@pyrolyze\ndef bad():\n    while False:\n        pass\n",
            "PYR-E-PHASE4-STRUCTURE",
            4,
            id="while",
        ),
        pytest.param(
            "@pyrolyze\ndef bad(value):\n    match value:\n        case 1:\n            pass\n",
            "PYR-E-PHASE4-STRUCTURE",
            4,
            id="match",
        ),
        pytest.param(
            "@pyrolyze\ndef bad(items):\n"
            "    for item in keyed(items, key=lambda x: x):\n        pass\n    else:\n        pass\n",
            "PYR-E-PHASE4-FOR-ELSE",
            4,
            id="for-else",
        ),
        pytest.param(
            "@pyrolyze\ndef outer():\n    @pyrolyze\n    def inner():\n        pass\n",
            "PYR-E-PHASE4-NESTED-COMPONENT",
            5,
            id="nested-component",
        ),
    ],
)
def test_compile_source_raises_lowering_errors_with_location(body: str, code: str, line: int) -> None:
    with pytest.raises(PyRolyzeCompileError) as excinfo:
        _compile(body)

    error = excinfo.value
    assert error.code == code
    assert error.path == _FILENAME
    assert error.line == line
    assert str(error).startswith(f"{_FILENAME}:{line}: {code}")


def test_component_under_module_level_if_is_rejected_with_location() -> None:
    body = "if True:\n    @pyrolyze\n    def hidden():\n        pass\n"

    with pytest.raises(PyRolyzeCompileError) as excinfo:
        _compile(body)

    error = excinfo.value
    assert error.code == "PYR-E-COMPONENT-PLACEMENT"
    assert error.path == _FILENAME
    assert error.line == 4
    assert "hidden" in str(error)
    assert "'if'" in str(error)


def test_component_under_if_inside_plain_function_is_rejected() -> None:
    body = "def factory(flag):\n    if flag:\n        @pyrolyze\n        def hidden():\n            pass\n"

    with pytest.raises(PyRolyzeCompileError) as excinfo:
        _compile(body)

    assert excinfo.value.code == "PYR-E-COMPONENT-PLACEMENT"
    assert excinfo.value.line == 5


def test_unsupported_syntax_has_no_raw_fallback() -> None:
    assert "enable_raw_fallback" not in inspect.signature(compile_source).parameters


def test_raw_fallback_environment_variable_is_ignored(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PYROLYZE_ENABLE_RAW_FALLBACK", "1")
    source = _PRELUDE + "@pyrolyze\ndef bad():\n    exec('1')\n"

    with pytest.raises(PyRolyzeCompileError) as excinfo:
        compile_source_with_env(source, module_name="pkg.broken", filename=_FILENAME)

    assert excinfo.value.code == "PYR-E-UNSUPPORTED-SYNTAX"


def test_compile_error_str_includes_path_line_and_code() -> None:
    error = PyRolyzeCompileError("boom", code="PYR-E-TEST", path="a/b.py", line=12, column=4)
    assert str(error) == "a/b.py:12: PYR-E-TEST: boom"
    assert error.message == "boom"


def test_compile_error_str_without_line_or_path() -> None:
    assert str(PyRolyzeCompileError("boom", code="PYR-E-TEST", path="a/b.py")) == "a/b.py: PYR-E-TEST: boom"
    assert str(PyRolyzeCompileError("boom", code="PYR-E-TEST")) == "PYR-E-TEST: boom"


def test_detector_errors_report_the_source_filename() -> None:
    body = "@pyrolyze\ndef bad(items):\n    for item in items:\n        pass\n"

    with pytest.raises(PyRolyzeCompileError) as excinfo:
        _compile(body)

    assert excinfo.value.code == "PYR-E-MISSING-KEY"
    assert excinfo.value.path == _FILENAME
    assert str(excinfo.value).startswith(f"{_FILENAME}:4: PYR-E-MISSING-KEY")
