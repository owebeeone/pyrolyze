"""CRUFT-11: lowering emits parser-consistent contexts; one analysis per compile."""

from __future__ import annotations

import ast
import textwrap

import pytest

from pyrolyze.compiler import analyze_source, compile_source, facade, lower_plan_to_ast


_DEL_SOURCE = textwrap.dedent(
    """
    from pyrolyze.api import pyrolyze

    @pyrolyze
    def view(value: int) -> None:
        local = value + 1
        del local
    """
)


def _lowered(source: str) -> ast.Module:
    plan = analyze_source(source, module_name="rr_l24_case", filename="rr_l24_case.py")
    return lower_plan_to_ast(plan, filename="rr_l24_case.py")


def test_del_targets_carry_del_context() -> None:
    module_ast = _lowered(_DEL_SOURCE)
    targets = [target for node in ast.walk(module_ast) if isinstance(node, ast.Delete) for target in node.targets]

    assert any(isinstance(target, ast.Attribute) for target in targets), ast.unparse(module_ast)
    for target in targets:
        assert isinstance(target.ctx, ast.Del), ast.dump(target)  # type: ignore[attr-defined]


def test_compile_source_analyses_the_module_once(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    original = facade.analyze_source

    def counting_analyze_source(*args: object, **kwargs: object) -> object:
        calls.append(str(kwargs.get("module_name")))
        return original(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(facade, "analyze_source", counting_analyze_source)

    artifact = compile_source(_DEL_SOURCE, module_name="rr_l24_case", filename="rr_l24_case.py")

    assert calls == ["rr_l24_case"]
    assert artifact.transformed_source is not None
    assert "__pyr_dm.bind.local" in artifact.transformed_source
