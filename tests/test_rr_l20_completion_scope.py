"""Render completion cost follows the rendered subtree, not the app (RT-9)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from pyrolyze.compiler import load_transformed_namespace
from pyrolyze.runtime import RenderContext, dirtyof
from pyrolyze.runtime.context_state_lcm import render_completion

_ROWS_SRC = '''
from pyrolyze.api import pyrolyze, use_state, keyed

@pyrolyze
def row(i: int):
    n, set_n = use_state(0)
    SETTERS[i] = set_n
    SEEN.append((i, n))

@pyrolyze
def panel(count: int):
    for i in keyed(range(count), key=lambda i: i):
        row(i)
'''


class _App:
    def __init__(self, src: str, name: str, *args: Any, **globals_: Any) -> None:
        self.globals: dict[str, Any] = {"SETTERS": {}, "SEEN": [], **globals_}
        self.posted: list[Callable[[], None]] = []
        namespace = load_transformed_namespace(src, module_name=name, globals_dict=self.globals)
        self.ctx = RenderContext()
        self.ctx.set_flush_poster(self.posted.append)
        panel = self.panel = namespace["panel"]
        self.ctx.mount(lambda: panel._pyrolyze_meta._func(self.ctx, dirtyof(), *args))

    def pump(self) -> None:
        while self.posted:
            self.posted.pop(0)()


def test_leaf_update_completion_does_not_walk_the_whole_graph(monkeypatch: Any) -> None:
    app = _App(_ROWS_SRC, "tests.rr_l20.leaf_update", 200)
    walked: list[int] = []
    original = render_completion._graph_states_counted

    def counting(*args: Any, **kwargs: Any) -> Any:
        result = original(*args, **kwargs)
        walked.append(len(result[0]))
        return result

    monkeypatch.setattr(render_completion, "_graph_states_counted", counting)
    app.globals["SEEN"].clear()
    app.globals["SETTERS"][100](7)
    app.pump()

    assert app.globals["SEEN"] == [(100, 7)]
    assert walked == []


@pytest.mark.parametrize("removed_key", [0, 5, 9])
def test_removing_rows_retires_them_and_keeps_registry_in_step(removed_key: int) -> None:
    src = '''
from pyrolyze.api import pyrolyze, use_state, use_effect, keyed

@pyrolyze
def row(i: int):
    def setup():
        LOG.append(("setup", i))
        return lambda: LOG.append(("cleanup", i))
    use_effect(setup, deps=(i,))

@pyrolyze
def panel():
    keys, set_keys = use_state(tuple(range(10)))
    SETTERS["keys"] = set_keys
    for i in keyed(keys, key=lambda i: i):
        row(i)
'''
    log: list[tuple[str, int]] = []
    app = _App(src, f"tests.rr_l20.remove_rows_{removed_key}", LOG=log)
    assert log == [("setup", i) for i in range(10)]
    log.clear()

    keys = tuple(i for i in range(10) if i != removed_key)
    app.globals["SETTERS"]["keys"](keys)
    app.pump()

    assert log == [("cleanup", removed_key)]
    registered = app.ctx._slots_by_id
    assert all(
        slot_id.key_path[-1:] != (removed_key,) for slot_id in registered
    )
    # The registry still mirrors the published graph after a scoped rebuild.
    published = {}

    def visit(parent: Any) -> None:
        for slot_id, child in parent.current.children_state.items():
            published[slot_id] = child
            visit(child)

    visit(app.ctx)
    assert dict(registered) == published


def test_effect_whose_predecessor_failed_cleanup_starts_on_the_next_completion() -> None:
    src = '''
from pyrolyze.api import pyrolyze, use_state, use_effect

@pyrolyze
def flaky():
    dep, set_dep = use_state(0)
    SETTERS["dep"] = set_dep

    def setup():
        LOG.append(("setup", dep))

        def cleanup():
            LOG.append(("cleanup", dep))
            if dep == 0:
                raise ValueError("cleanup failed")

        return cleanup

    use_effect(setup, deps=(dep,))

@pyrolyze
def other():
    n, set_n = use_state(0)
    SETTERS["other"] = set_n

@pyrolyze
def panel():
    flaky()
    other()
'''
    log: list[tuple[str, int]] = []
    app = _App(src, "tests.rr_l20.deferred_effect", LOG=log)
    assert log == [("setup", 0)]
    log.clear()

    app.globals["SETTERS"]["dep"](1)
    with pytest.raises(ValueError, match="cleanup failed"):
        app.pump()
    # The replacement does not start in the completion whose cleanup failed.
    assert log == [("cleanup", 0)]

    app.globals["SETTERS"]["other"](1)
    app.pump()
    # Any later completion of the same root starts it.
    assert log == [("cleanup", 0), ("setup", 1)]


def test_slot_call_effect_without_deps_reruns_its_call_every_render() -> None:
    from pyrolyze.runtime import context_lifecycle as runtime
    from pyrolyze.runtime.slot_call_semantics import UseEffectRequest

    root = runtime.RenderContext()
    slot_id = runtime.SlotId(runtime.ModuleId("tests.rr_l20.effect_every_render"), 1)
    calls: list[str] = []
    setups: list[str] = []

    def effect() -> None:
        setups.append("setup")

    def source() -> UseEffectRequest:
        calls.append("call")
        return UseEffectRequest(effect, None)

    for _ in range(3):
        with root.pass_scope():
            slot = root._ensure_slot(slot_id, runtime.SlotCallSlotContext)
            slot.evaluate(source, (), {})

    # deps=None means "after every render" (RT-8), so the call is not elided.
    assert calls == ["call", "call", "call"]
    assert setups == ["setup", "setup", "setup"]


def test_context_graph_walking_is_the_visitor_function_only() -> None:
    # RT-12: the RenderContext method always raised; the visitor works.
    from pyrolyze.visitor import walk_context_graph

    assert not hasattr(RenderContext, "walk_context_graph")
    app = _App(_ROWS_SRC, "tests.rr_l20.walk_graph", 2)
    entered: list[object] = []

    class Listener:
        def __getattr__(self, name: str) -> Any:
            def record(*args: Any, **kwargs: Any) -> None:
                entered.append(name)

            return record

    walk_context_graph(app.ctx, Listener())
    assert entered


def test_prod_environment_does_not_change_call_native_checks(monkeypatch: Any) -> None:
    # RT-18 (D4): one behaviour, whatever PYROLYZE_ENV says.
    monkeypatch.setenv("PYROLYZE_ENV", "prod")
    ctx = RenderContext()
    with pytest.raises(TypeError, match="must return UIElement or None"):
        with ctx.pass_scope():
            ctx.call_native(lambda: 42)


def test_unmount_with_failing_effect_cleanup_raises_once_and_root_stays_usable() -> None:
    src = '''
from pyrolyze.api import pyrolyze, use_effect

@pyrolyze
def panel():
    def setup():
        LOG.append("setup")

        def cleanup():
            LOG.append("cleanup")
            if FLAGS["fail"]:
                raise ValueError("cleanup failed")

        return cleanup

    use_effect(setup, deps=())
'''
    log: list[str] = []
    flags = {"fail": True}
    app = _App(src, "tests.rr_l20.unmount_cleanup", LOG=log, FLAGS=flags)
    assert log == ["setup"]

    with pytest.raises(ValueError, match="cleanup failed"):
        app.ctx.unmount()
    assert log == ["setup", "cleanup"]
    # RT-4: the retirement was published, so nothing is latched or rerun.
    completion = app.ctx._field_only_completion
    assert completion.last.published is True
    assert completion._quarantine_cause is None
    app.ctx.unmount()
    assert log == ["setup", "cleanup"]

    flags["fail"] = False
    app.ctx.mount(lambda: app.panel._pyrolyze_meta._func(app.ctx, dirtyof()))
    assert log == ["setup", "cleanup", "setup"]
    app.ctx.unmount()
    assert log == ["setup", "cleanup", "setup", "cleanup"]
