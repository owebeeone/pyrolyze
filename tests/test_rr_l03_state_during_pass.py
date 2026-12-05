"""RT-5: a state write made while a render pass is open must be rendered."""

from __future__ import annotations

from typing import Any, Callable

from pyrolyze.compiler import load_transformed_namespace
from pyrolyze.runtime import RenderContext, dirtyof


def _mount_panel(source: str, module_name: str, globals_dict: dict[str, Any]) -> RenderContext:
    namespace = load_transformed_namespace(source, module_name=module_name, globals_dict=globals_dict)
    render = namespace["panel"]._pyrolyze_meta._func
    ctx = RenderContext()
    ctx.mount(lambda: render(ctx, dirtyof()))
    ctx.run_pending_invalidations()
    return ctx


def test_set_state_during_first_render_is_rendered() -> None:
    seen: list[int] = []
    setters: dict[str, Callable[[Any], None]] = {}
    flags: list[int] = []

    ctx = _mount_panel(
        '''
from pyrolyze.api import pyrolyze, use_state

@pyrolyze
def panel():
    count, set_count = use_state(0)
    other, set_other = use_state("x")
    SETTERS["count"] = set_count
    SETTERS["other"] = set_other
    SEEN.append(count)
    if count == 0 and not FLAGS:
        FLAGS.append(1)
        set_count(5)
''',
        "tests.rr_l03.state_during_first_render",
        {"SEEN": seen, "SETTERS": setters, "FLAGS": flags},
    )

    assert seen[-1] == 5

    seen.clear()
    setters["count"](lambda c: c + 1)
    ctx.run_pending_invalidations()
    assert seen == [6]


def test_set_state_during_rerender_is_rendered() -> None:
    seen: list[int] = []
    setters: dict[str, Callable[[Any], None]] = {}
    flags: list[int] = []

    ctx = _mount_panel(
        '''
from pyrolyze.api import pyrolyze, use_state

@pyrolyze
def panel():
    count, set_count = use_state(0)
    tick, set_tick = use_state(0)
    SETTERS["count"] = set_count
    SETTERS["tick"] = set_tick
    SEEN.append(count)
    if tick == 1 and not FLAGS:
        FLAGS.append(1)
        set_count(9)
''',
        "tests.rr_l03.state_during_rerender",
        {"SEEN": seen, "SETTERS": setters, "FLAGS": flags},
    )
    assert seen == [0]

    setters["tick"](1)
    ctx.run_pending_invalidations()
    assert seen[-1] == 9


def test_child_calling_parent_setter_during_render_is_rendered() -> None:
    seen: list[str] = []
    setters: dict[str, Callable[[Any], None]] = {}

    _mount_panel(
        '''
from pyrolyze.api import pyrolyze, use_state

@pyrolyze
def child(report):
    report("from-child")

@pyrolyze
def panel():
    label, set_label = use_state("initial")
    SETTERS["label"] = set_label
    SEEN.append(label)
    if label == "initial":
        child(set_label)
''',
        "tests.rr_l03.child_sets_parent",
        {"SEEN": seen, "SETTERS": setters},
    )
    assert seen[-1] == "from-child"


def test_worker_thread_setter_during_open_pass_is_rendered() -> None:
    import threading

    seen: list[int] = []
    setters: dict[str, Callable[[Any], None]] = {}
    flags: list[int] = []

    def set_from_worker(setter: Callable[[Any], None], value: int) -> None:
        worker = threading.Thread(target=setter, args=(value,))
        worker.start()
        worker.join()

    ctx = _mount_panel(
        '''
from pyrolyze.api import pyrolyze, use_state

@pyrolyze
def panel():
    count, set_count = use_state(0)
    SETTERS["count"] = set_count
    SEEN.append(count)
    if not FLAGS:
        FLAGS.append(1)
        set_from_worker(set_count, 4)
''',
        "tests.rr_l03.worker_sets_during_pass",
        {"SEEN": seen, "SETTERS": setters, "FLAGS": flags, "set_from_worker": set_from_worker},
    )
    ctx.run_pending_invalidations()
    assert seen[-1] == 4
