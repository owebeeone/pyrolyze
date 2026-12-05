"""RT-14: hooks compose inside a custom hook; ``use_unmount`` runs the latest callback."""

from __future__ import annotations

from typing import Any, Callable, cast

from pyrolyze.compiler import load_transformed_namespace
from pyrolyze.hooks import use_memo, use_state
from pyrolyze.runtime import RenderContext, SlotRuntimeContext, dirtyof


def two_counters(
    *,
    __pyrolyze_ctx: SlotRuntimeContext = cast(Any, None),
) -> tuple[int, int, Callable[[int], None], Callable[[int], None], list[str]]:
    lo, set_lo = use_state(0, __pyrolyze_ctx=__pyrolyze_ctx)
    hi, set_hi = use_state(0, __pyrolyze_ctx=__pyrolyze_ctx)
    first = use_memo(lambda: ["first"], deps=(), __pyrolyze_ctx=__pyrolyze_ctx)
    second = use_memo(lambda: ["second", hi], deps=(hi,), __pyrolyze_ctx=__pyrolyze_ctx)
    return lo, hi, set_lo, set_hi, first + second


def _mount(source: str, name: str, globals_dict: dict[str, Any], *args: Any) -> tuple[RenderContext, Any]:
    namespace = load_transformed_namespace(source, module_name=name, globals_dict=globals_dict)
    render = namespace["panel"]._pyrolyze_meta._func
    ctx = RenderContext()
    ctx.mount(lambda: render(ctx, dirtyof(), *args))
    return ctx, namespace


def test_custom_hook_with_two_forwarded_use_state_calls_keeps_two_states() -> None:
    seen: list[tuple[int, int, list[str]]] = []
    setters: dict[str, Callable[[int], None]] = {}

    ctx, _ = _mount(
        '''
from pyrolyze.api import pyrolyze
from tests.test_rr_l03_hook_composition import two_counters

@pyrolyze
def panel():
    lo, hi, set_lo, set_hi, memos = two_counters()
    SETTERS["lo"] = set_lo
    SETTERS["hi"] = set_hi
    SEEN.append((lo, hi, memos))
''',
        "tests.rr_l03.hook_composition_two_states",
        {"SEEN": seen, "SETTERS": setters},
    )
    assert seen == [(0, 0, ["first", "second", 0])]
    assert setters["lo"] is not setters["hi"]

    setters["hi"](50)
    ctx.run_pending_invalidations()
    assert seen[-1] == (0, 50, ["first", "second", 50])

    setters["lo"](3)
    ctx.run_pending_invalidations()
    assert seen[-1] == (3, 50, ["first", "second", 50])


def test_use_unmount_runs_the_latest_callback() -> None:
    log: list[str] = []
    setters: dict[str, Callable[[Any], None]] = {}

    ctx, _ = _mount(
        '''
from pyrolyze.api import pyrolyze, use_state, use_unmount

@pyrolyze
def editor():
    text, set_text = use_state("draft-0")
    SETTERS["text"] = set_text
    use_unmount(lambda: LOG.append("saving " + text))

@pyrolyze
def panel():
    shown, set_shown = use_state(True)
    SETTERS["shown"] = set_shown
    if shown:
        editor()
''',
        "tests.rr_l03.use_unmount_latest",
        {"LOG": log, "SETTERS": setters},
    )
    setters["text"]("draft-1")
    ctx.run_pending_invalidations()
    setters["text"]("draft-2")
    ctx.run_pending_invalidations()
    assert log == []

    setters["shown"](False)
    ctx.run_pending_invalidations()
    assert log == ["saving draft-2"]
