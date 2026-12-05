"""RT-7: values whose ``==`` is not a bool must not crash dirty checks."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

import pytest

from pyrolyze.compiler import load_transformed_namespace
from pyrolyze.runtime import RenderContext, dirtyof
from pyrolyze.runtime._equality import values_equal


class _Ambiguous:
    def __bool__(self) -> bool:
        raise ValueError("truth value of an array is ambiguous")


class Arr:
    """Stand-in for an array type: elementwise ``==``/``!=`` with no truth value."""

    def __init__(self, *items: int) -> None:
        self.items = items

    def __eq__(self, other: object) -> Any:  # type: ignore[override]
        return _Ambiguous()

    def __ne__(self, other: object) -> Any:  # type: ignore[override]
        return _Ambiguous()

    __hash__ = object.__hash__

    def __repr__(self) -> str:
        return f"Arr{self.items}"


@dataclass(eq=False)
class _RaisingEq:
    def __eq__(self, other: object) -> bool:  # type: ignore[override]
        raise TypeError("no comparison")

    __hash__ = object.__hash__


def test_values_equal_identity_first_and_guarded() -> None:
    a = Arr(1)
    assert values_equal(a, a)
    assert not values_equal(a, Arr(1))
    raising = _RaisingEq()
    assert values_equal(raising, raising)
    assert not values_equal(raising, _RaisingEq())
    assert values_equal(1, 1.0)
    assert not values_equal(1, 2)
    nan = float("nan")
    assert values_equal(nan, nan)
    assert values_equal((a, 1), (a, 1))
    assert not values_equal((a, 1), (Arr(1), 1))
    assert values_equal([a], [a])
    assert values_equal({"k": a}, {"k": a})
    assert not values_equal({"k": a}, {"j": a})
    assert not values_equal((a,), (a, a))


def _mount(source: str, name: str, globals_dict: dict[str, Any]) -> RenderContext:
    namespace = load_transformed_namespace(source, module_name=name, globals_dict=globals_dict)
    render = namespace["panel"]._pyrolyze_meta._func
    ctx = RenderContext()
    ctx.mount(lambda: render(ctx, dirtyof()))
    return ctx


def test_array_like_state_memo_effect_and_props_update() -> None:
    first = Arr(1)
    second = Arr(2)
    setters: dict[str, Callable[[Any], None]] = {}
    seen: list[tuple[str, Any]] = []
    memo_builds: list[Any] = []
    effect_runs: list[Any] = []

    def build(data: Any) -> tuple[str, Any]:
        memo_builds.append(data)
        return ("memo", data)

    def describe(data: Any) -> str:
        return repr(data)

    ctx = _mount(
        '''
from pyrolyze.api import pyrolyze, slotted, use_effect, use_memo, use_state

@pyrolyze
def child(data):
    SEEN.append(("child", data))

@pyrolyze
def panel():
    data, set_data = use_state(FIRST)
    noise, set_noise = use_state(0)
    SETTERS["data"] = set_data
    SETTERS["noise"] = set_noise
    memo = use_memo(lambda: build(data), deps=(data,))
    use_effect(lambda: EFFECTS.append(data), deps=(data,))
    label = slotted(describe, data)
    SEEN.append(("label", label))
    child(data)
''',
        "tests.rr_l03.equality_end_to_end",
        {
            "FIRST": first,
            "SETTERS": setters,
            "SEEN": seen,
            "EFFECTS": effect_runs,
            "build": build,
            "describe": describe,
        },
    )
    assert ("child", first) in seen
    assert memo_builds == [first]
    assert effect_runs == [first]

    # Same object again: no change anywhere.
    setters["data"](first)
    setters["noise"](1)
    ctx.run_pending_invalidations()
    assert memo_builds == [first]
    assert effect_runs == [first]

    seen.clear()
    setters["data"](second)
    ctx.run_pending_invalidations()
    assert ("label", repr(second)) in seen
    assert ("child", second) in seen
    assert memo_builds == [first, second]
    assert effect_runs == [first, second]


def test_ui_prop_and_reuse_comparisons_tolerate_array_values() -> None:
    from pyrolyze.runtime import ui_nodes

    spec = type("Spec", (), {"diff_mode": "value"})()
    value = Arr(1)
    assert ui_nodes.prop_values_equal(spec, value, value)  # type: ignore[arg-type]
    assert not ui_nodes.prop_values_equal(spec, value, Arr(1))  # type: ignore[arg-type]


@pytest.mark.parametrize("module_name", ["pyrolyze.runtime.ui_nodes", "pyrolyze.runtime.mount_reconciler"])
def test_identity_props_with_array_values_do_not_raise(module_name: str) -> None:
    import importlib

    module = importlib.import_module(module_name)
    shared = Arr(1)

    def node(value: Any) -> Any:
        spec = type("NodeSpec", (), {"node_id": "n", "kind": "k", "props": {"p": value}})()
        return type("Node", (), {"spec": spec})(), spec

    prop = type("Prop", (), {"affects_identity": True})()
    descriptor = type("Descriptor", (), {"child_policy": "none", "props": {"p": prop}})()
    registry = type("Registry", (), {"descriptor_for": lambda self, kind: descriptor})()
    backend = type("Backend", (), {"can_reuse": lambda self, current, nxt: True})()

    current, _ = node(shared)
    _, same_spec = node(shared)
    _, other_spec = node(Arr(1))
    kwargs = {"descriptor": descriptor, "backend": backend, "registry": registry}
    assert module._can_reuse_node(current, same_spec, **kwargs) is True
    assert module._can_reuse_node(current, other_spec, **kwargs) is False
