"""RT-8 (decision D3): ``use_memo`` requires ``deps``; ``use_effect`` with
``deps=None`` runs on every render whatever the effect callable is."""

from __future__ import annotations

import inspect
from typing import Any, Callable

import pytest

from pyrolyze.compiler import load_transformed_namespace
from pyrolyze.hooks import use_memo
from pyrolyze.runtime import RenderContext, dirtyof


def _mount(source: str, name: str, globals_dict: dict[str, Any]) -> RenderContext:
    namespace = load_transformed_namespace(source, module_name=name, globals_dict=globals_dict)
    render = namespace["panel"]._pyrolyze_meta._func
    ctx = RenderContext()
    ctx.mount(lambda: render(ctx, dirtyof()))
    return ctx


def test_use_memo_signature_requires_deps() -> None:
    parameter = inspect.signature(use_memo).parameters["deps"]
    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
    assert parameter.default is inspect.Parameter.empty


def test_use_memo_without_deps_is_an_error_in_a_component() -> None:
    errors: list[BaseException] = []

    def attempt(factory: Callable[[], Any], *, __pyrolyze_ctx: Any = None) -> None:
        try:
            use_memo(factory, __pyrolyze_ctx=__pyrolyze_ctx)  # type: ignore[call-arg]
        except TypeError as error:
            errors.append(error)

    attempt(lambda: 1, __pyrolyze_ctx=object())
    assert errors and "deps" in str(errors[0])


def test_use_memo_rejects_none_deps() -> None:
    with pytest.raises(TypeError, match="deps"):
        use_memo(lambda: 1, deps=None, __pyrolyze_ctx=object())  # type: ignore[arg-type]


def test_use_effect_without_deps_runs_every_render() -> None:
    runs: dict[str, int] = {"named": 0, "lambda": 0, "named_cleanup": 0}
    setters: dict[str, Callable[[Any], None]] = {}
    seen: list[tuple[int, int]] = []

    def log_render() -> None:
        runs["named"] += 1

    def cleanup_named() -> None:
        runs["named_cleanup"] += 1

    def log_with_cleanup() -> Callable[[], None]:
        return cleanup_named

    ctx = _mount(
        '''
from pyrolyze.api import pyrolyze, use_effect, use_memo, use_state

@pyrolyze
def panel():
    tick, set_tick = use_state(0)
    SETTERS["tick"] = set_tick
    use_effect(log_render)
    use_effect(log_with_cleanup)
    use_effect(lambda: RUNS.__setitem__("lambda", RUNS["lambda"] + 1))
    doubled = use_memo(lambda: tick * 2, deps=(tick,))
    SEEN.append((tick, doubled))
''',
        "tests.rr_l03.hook_deps_every_render",
        {
            "SETTERS": setters,
            "SEEN": seen,
            "RUNS": runs,
            "log_render": log_render,
            "log_with_cleanup": log_with_cleanup,
        },
    )
    setters["tick"](1)
    ctx.run_pending_invalidations()
    setters["tick"](2)
    ctx.run_pending_invalidations()

    assert seen == [(0, 0), (1, 2), (2, 4)]
    assert runs == {"named": 3, "lambda": 3, "named_cleanup": 2}


def test_use_effect_with_deps_still_runs_only_on_change() -> None:
    runs: list[int] = []
    setters: dict[str, Callable[[Any], None]] = {}

    def record(value: int) -> None:
        runs.append(value)

    ctx = _mount(
        '''
from pyrolyze.api import pyrolyze, use_effect, use_state

@pyrolyze
def panel():
    tick, set_tick = use_state(0)
    key, set_key = use_state("a")
    SETTERS["tick"] = set_tick
    SETTERS["key"] = set_key
    use_effect(lambda: record(tick), deps=(key,))
''',
        "tests.rr_l03.hook_deps_with_deps",
        {"SETTERS": setters, "record": record},
    )
    setters["tick"](1)
    ctx.run_pending_invalidations()
    assert runs == [0]
    setters["key"]("b")
    ctx.run_pending_invalidations()
    assert runs == [0, 1]
