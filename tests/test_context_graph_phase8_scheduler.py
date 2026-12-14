from __future__ import annotations

from dataclasses import dataclass
import threading
from typing import Callable

import pytest

from pyrolyze.api import UIElement
from pyrolyze.runtime.context import (
    ContextBase,
    DirtyStateContext,
    ExternalStoreRef,
    ModuleRegistry,
    RenderContext,
    SlotId,
    UseEffectAsyncRequest,
    dirtyof,
)
from pyrolyze.runtime.trace import TraceChannel, TraceRecord, configure_trace, reset_trace
from tests.testsupport import pyrolyze_test_native
from tests.slot_expr_test_utils import eval_single_slot_expr


module_registry = ModuleRegistry()
_MODULE_ID = module_registry.module_id("tests.context_graph_phase8_scheduler")

_VALUE_SLOT = SlotId(_MODULE_ID, 1, line_no=10)
_BUTTON_SLOT = SlotId(_MODULE_ID, 2, line_no=11)
_HANDLER_SLOT = SlotId(_MODULE_ID, 3, line_no=12)
_ASYNC_SLOT = SlotId(_MODULE_ID, 4, line_no=20)


@dataclass(slots=True)
class _StoreProbe:
    value: str
    listeners: list[Callable[[], None]]

    def ref(self) -> ExternalStoreRef[str]:
        return ExternalStoreRef(
            identity="store",
            subscribe=self.subscribe,
            get=self.get,
        )

    def subscribe(self, listener: Callable[[], None]) -> Callable[[], None]:
        self.listeners.append(listener)

        def unsubscribe() -> None:
            self.listeners.remove(listener)

        return unsubscribe

    def get(self) -> str:
        return self.value

    def notify(self, value: str) -> None:
        self.value = value
        for listener in list(self.listeners):
            listener()


@dataclass(slots=True)
class _AsyncHandle:
    cancelled: bool = False

    def cancel(self) -> None:
        self.cancelled = True


@pyrolyze_test_native
def _pyr_button(ctx: ContextBase, label: str, *, on_press: object) -> None:
    ctx.call_native(
        UIElement,
        kind="button",
        props={"label": label, "on_press": on_press},
    )


def test_host_posting_dedupes_and_defers_rerun_until_posted_flush() -> None:
    ctx = RenderContext()
    posted: list[Callable[[], None]] = []
    log: list[tuple[str, str]] = []
    store = _StoreProbe("cold", [])

    def use_store() -> ExternalStoreRef[str]:
        return store.ref()

    def render(__pyr_dirty_state: DirtyStateContext) -> None:
        _ = __pyr_dirty_state
        with ctx.pass_scope():
            __pyr_value_dirty, value = eval_single_slot_expr(
                ctx,
                dirtyof(),
                _VALUE_SLOT,
                use_store,
                result_name="value",
            )
            log.append(("render", value))
            ctx.component_call(
                _BUTTON_SLOT,
                _pyr_button,
                "refresh",
                on_press=ctx.event_handler(
                    _HANDLER_SLOT,
                    dirty=False,
                    callback=lambda: (
                        store.notify("warm"),
                        store.notify("hot"),
                    ),
                ),
                dirty_state=dirtyof(label=False, on_press=False),
            )

    ctx.set_flush_poster(posted.append)
    ctx.mount(lambda: render(dirtyof()))
    first_ui = ctx.committed_ui()
    dispatch = first_ui[0].props["on_press"]
    assert callable(dispatch)

    log.clear()
    dispatch()

    assert log == []
    assert len(posted) == 1
    assert ctx.committed_ui() == first_ui

    posted.pop()()

    assert log == [("render", "hot")]
    assert posted == []


def test_scheduler_elides_ancestor_without_pairwise_sibling_comparisons() -> None:
    from types import SimpleNamespace

    from pyrolyze.runtime.context_state_lcm._support import _InvalidationScheduler
    from pyrolyze.runtime.context_state_lcm.render_context import RenderContextStateMgr

    comparisons = 0

    class Boundary:
        def __init__(self, parent: Boundary | None = None) -> None:
            self._owner_slot_state_mgr = (
                None if parent is None else SimpleNamespace(_render_context_state_mgr=parent)
            )

        def _is_ancestor_boundary_of(self, other: Boundary) -> bool:
            nonlocal comparisons
            comparisons += 1
            return RenderContextStateMgr._is_ancestor_boundary_of(self, other)

    root = Boundary()
    pane = Boundary(root)
    unrelated = Boundary(root)
    rows = [Boundary(pane) for _ in range(64)]
    scheduler = _InvalidationScheduler()
    scheduler.request(rows[0])
    scheduler.request(unrelated)
    for row in rows[1:]:
        scheduler.request(row)
        scheduler.request(row)
    assert scheduler.queue == [rows[0], unrelated, *rows[1:]]

    scheduler.request(pane)
    assert scheduler.pop_next() is unrelated
    assert scheduler.pop_next() is pane
    assert scheduler.pop_next() is None
    assert comparisons <= len(rows)


def test_store_notification_from_another_thread_is_applied_on_the_render_thread() -> None:
    # Stores may notify from their own thread (grip does, from its asyncio
    # loop). Marking render state dirty there races the render thread's flush
    # and can lose the refresh for good, so the invalidation must be posted to
    # the render thread instead of applied where the notification arrives.
    ctx = RenderContext()
    posted: list[Callable[[], None]] = []
    rendered: list[str] = []
    queued_on: list[int] = []
    store = _StoreProbe("cold", [])

    def use_store() -> ExternalStoreRef[str]:
        return store.ref()

    def render(__pyr_dirty_state: DirtyStateContext) -> None:
        _ = __pyr_dirty_state
        with ctx.pass_scope():
            __pyr_value_dirty, value = eval_single_slot_expr(
                ctx,
                dirtyof(),
                _VALUE_SLOT,
                use_store,
                result_name="value",
            )
            rendered.append(value)

    def record(record: TraceRecord) -> None:
        if record.event == "queued":
            queued_on.append(threading.get_ident())

    ctx.set_flush_poster(posted.append)
    ctx.mount(lambda: render(dirtyof()))
    configure_trace(enabled=[TraceChannel.INVALIDATION], sink=record)
    try:
        worker = threading.Thread(target=store.notify, args=("hot",))
        worker.start()
        worker.join()

        assert queued_on == []
        assert len(posted) == 1

        while posted:
            posted.pop(0)()
    finally:
        reset_trace()

    assert queued_on == [threading.get_ident()]
    assert rendered == ["cold", "hot"]


def test_deactivated_handler_raises_whatever_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    ctx = RenderContext()

    def render(show: bool, __pyr_dirty_state: DirtyStateContext) -> Callable[..., None] | None:
        _ = __pyr_dirty_state
        with ctx.pass_scope():
            if show:
                return ctx.event_handler(
                    _HANDLER_SLOT,
                    dirty=True,
                    callback=lambda: None,
                )
        return None

    dispatch = render(True, dirtyof(show=True))
    assert dispatch is not None
    render(False, dirtyof(show=True))

    with pytest.raises(RuntimeError, match="inactive"):
        dispatch()

    # RT-18 (D4): PYROLYZE_ENV=prod no longer turns this into a no-op.
    monkeypatch.setenv("PYROLYZE_ENV", "prod")
    with pytest.raises(RuntimeError, match="inactive"):
        dispatch()


def test_committed_ui_exposes_non_debug_snapshot_api() -> None:
    ctx = RenderContext()

    with ctx.pass_scope():
        ctx.component_call(
            _BUTTON_SLOT,
            _pyr_button,
            "run",
            on_press=lambda: None,
            dirty_state=dirtyof(label=False, on_press=False),
        )

    committed = ctx.committed_ui()
    assert len(committed) == 1
    assert committed[0].kind == "button"
    assert committed[0].props["label"] == "run"
    assert callable(committed[0].props["on_press"])


def test_async_effect_completion_posts_invalidation_and_replacement_cancels_previous() -> None:
    ctx = RenderContext()
    posted: list[Callable[[], None]] = []
    starts: list[tuple[str, Callable[[], None], _AsyncHandle]] = []
    cleanups: list[str] = []
    renders: list[str] = []
    state = {"label": "alpha", "dirty": True}

    def register_async(label: str) -> UseEffectAsyncRequest:
        def start(on_complete: Callable[[], None]) -> _AsyncHandle:
            handle = _AsyncHandle()
            starts.append((label, on_complete, handle))
            return handle

        return UseEffectAsyncRequest(
            start=start,
            deps=(label,),
            cleanup=lambda: cleanups.append(label),
        )

    def render(label: str, __pyr_dirty_state: DirtyStateContext) -> None:
        _ = __pyr_dirty_state
        with ctx.pass_scope():
            renders.append(label)
            eval_single_slot_expr(
                ctx,
                dirtyof(),
                _ASYNC_SLOT,
                register_async,
                label,
                result_name="async_effect",
            )

    def root_render() -> None:
        render(state["label"], dirtyof(label=state["dirty"]))
        state["dirty"] = False

    ctx.set_flush_poster(posted.append)
    ctx.mount(root_render)
    assert [entry[0] for entry in starts] == ["alpha"]

    state["label"] = "beta"
    state["dirty"] = True
    root_render()
    assert [entry[0] for entry in starts] == ["alpha", "beta"]
    assert starts[0][2].cancelled is True
    assert cleanups == ["alpha"]

    renders.clear()
    starts[-1][1]()

    assert renders == []
    assert len(posted) == 1

    posted.pop()()

    assert renders == ["beta"]
