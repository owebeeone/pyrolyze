"""RT-15: a named error for an untransformed ``@pyrolyze``; effect hooks need a context."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any, Callable

import pytest

from pyrolyze.api import PyrolyzeNotCompiledError, pyrolyze
from pyrolyze.hooks import use_effect, use_mount, use_unmount


def _function_in(namespace: dict[str, Any]) -> Callable[[], None]:
    exec("def component():\n    return None\n", namespace)
    return namespace["component"]


def test_error_is_a_named_runtime_error() -> None:
    assert issubclass(PyrolyzeNotCompiledError, RuntimeError)


def test_script_run_as_main_is_explained() -> None:
    component = _function_in({"__name__": "__main__"})
    with pytest.raises(PyrolyzeNotCompiledError, match="__main__") as info:
        pyrolyze(component)
    assert "import" in str(info.value)


def test_module_without_marker_is_explained() -> None:
    def component() -> None:
        return None

    with pytest.raises(PyrolyzeNotCompiledError, match="#@pyrolyze") as info:
        pyrolyze(component)
    assert "first two lines" in str(info.value)
    assert __name__ in str(info.value)


def test_marked_module_imported_without_the_hook_is_explained(tmp_path: Path) -> None:
    module_name = "rr_l03_marked_without_hook"
    source = tmp_path / f"{module_name}.py"
    source.write_text(
        "#@pyrolyze\n"
        "from pyrolyze.api import pyrolyze\n"
        "\n"
        "@pyrolyze\n"
        "def component():\n"
        "    return None\n",
        encoding="utf-8",
    )
    # A plain file loader stands in for "imported before pyrolyze installed its hook".
    spec = importlib.util.spec_from_file_location(module_name, source)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    try:
        with pytest.raises(PyrolyzeNotCompiledError, match="import hook") as info:
            spec.loader.exec_module(module)
    finally:
        sys.modules.pop(module_name, None)
    assert "import pyrolyze" in str(info.value)


def test_runtime_call_in_a_transformed_module_is_explained() -> None:
    component = _function_in({"__name__": "tests.rr_l03.transformed", "__pyr_module_id": object()})
    with pytest.raises(PyrolyzeNotCompiledError, match="not rewritten"):
        pyrolyze(component)


@pytest.mark.parametrize(
    ("hook", "name"),
    (
        (lambda: use_effect(lambda: None), "use_effect"),
        (lambda: use_effect(lambda: None, deps=()), "use_effect"),
        (lambda: use_mount(lambda: None), "use_mount"),
        (lambda: use_unmount(lambda: None), "use_unmount"),
    ),
)
def test_effect_hooks_raise_outside_a_component(hook: Callable[[], Any], name: str) -> None:
    with pytest.raises(RuntimeError, match=rf"{name}\(\) requires a pyrolyze slot runtime context"):
        hook()
