"""Flush scheduler robustness: failed flushes, stale setters and root teardown."""

from __future__ import annotations

from collections.abc import Callable
import gc
from typing import Any

from pyrolyze.compiler import load_transformed_namespace
from pyrolyze.runtime import ExternalStoreRef, RenderContext, dirtyof


class _Harness:
    def __init__(self, src: str, module_name: str, **globals_: Any) -> None:
        self.globals: dict[str, Any] = {"SETTERS": {}, "SEEN": [], "PUMP": self.pump, **globals_}
        self.posted: list[Callable[[], None]] = []
        self.flush_errors: list[BaseException] = []
        namespace = load_transformed_namespace(src, module_name=module_name, globals_dict=self.globals)
        self.ctx = RenderContext()
        self.ctx.set_flush_poster(self.posted.append)
        panel = namespace["panel"]
        self.ctx.mount(lambda: panel._pyrolyze_meta._func(self.ctx, dirtyof()))

    @property
    def setters(self) -> dict[str, Callable[[Any], None]]:
        return self.globals["SETTERS"]

    @property
    def seen(self) -> list[Any]:
        return self.globals["SEEN"]

    def pump(self) -> None:
        """Run posted flushes the way a host event loop would: errors do not stop it."""
        while self.posted:
            try:
                self.posted.pop(0)()
            except Exception as exc:  # noqa: BLE001 - stands in for the host loop
                self.flush_errors.append(exc)


_RT1_SRC = '''
from pyrolyze.api import pyrolyze, use_state

@pyrolyze
def flaky():
    mode, set_mode = use_state("ok")
    SETTERS["flaky"] = set_mode
    if mode == "boom":
        raise ValueError("bug in one component body")

@pyrolyze
def sibling():
    n, set_n = use_state(0)
    SETTERS["sibling"] = set_n
    SEEN.append(("sibling", n))

@pyrolyze
def panel():
    flaky()
    sibling()
'''


def test_failed_flush_keeps_posting_flushes_for_later_updates() -> None:
    harness = _Harness(_RT1_SRC, "tests.rr_l01.rt1_failed_flush")
    harness.seen.clear()

    harness.setters["flaky"]("boom")
    harness.setters["sibling"](100)
    harness.pump()

    assert [type(exc) for exc in harness.flush_errors] == [ValueError]

    posted_counts: list[int] = []
    for value in (1, 2, 3):
        harness.setters["sibling"](value)
        posted_counts.append(len(harness.posted))
        harness.pump()

    assert posted_counts == [1, 1, 1]
    assert ("sibling", 100) in harness.seen
    assert harness.seen[-1] == ("sibling", 3)

    # The failed component is not retried on its own, but recovers on its next update.
    harness.setters["flaky"]("ok")
    assert len(harness.posted) == 1
    harness.pump()
    assert [type(exc) for exc in harness.flush_errors] == [ValueError]


_RT1_NESTED_PUMP_SRC = '''
from pyrolyze.api import pyrolyze, use_effect, use_state

@pyrolyze
def panel():
    n, set_n = use_state(0)
    SEEN.append(n)

    def on_mount():
        set_n(1)
        PUMP()

    use_effect(on_mount, deps=())
'''


def test_flush_pumped_from_a_mount_effect_is_not_lost() -> None:
    # A mount-time effect that sets state and then pumps the host event loop
    # (a modal dialog, processEvents) must not drop the update.
    harness = _Harness(_RT1_NESTED_PUMP_SRC, "tests.rr_l01.rt1_nested_pump")
    harness.pump()

    assert harness.flush_errors == []
    assert harness.seen == [0, 1]


_RT2_SRC = '''
from pyrolyze.api import pyrolyze, use_state

@pyrolyze
def child(name):
    n, set_n = use_state(0)
    SETTERS[name] = set_n
    SEEN.append((name, n))

@pyrolyze
def panel():
    show, set_show = use_state(True)
    SETTERS["show"] = set_show
    if show:
        child("a")
    child("b")
'''


def test_setter_after_unmount_is_ignored() -> None:
    harness = _Harness(_RT2_SRC, "tests.rr_l01.rt2_stale_setter")
    set_a = harness.setters["a"]
    harness.setters["show"](False)
    harness.pump()
    assert harness.flush_errors == []
    harness.seen.clear()

    set_a(5)
    harness.setters["b"](1)
    harness.pump()

    assert harness.flush_errors == []
    assert harness.seen == [("b", 1)]

    posted_counts: list[int] = []
    for value in (2, 3):
        harness.setters["b"](value)
        posted_counts.append(len(harness.posted))
        harness.pump()
    assert posted_counts == [1, 1]
    assert harness.seen[-1] == ("b", 3)


def test_lone_setter_after_unmount_posts_no_flush() -> None:
    harness = _Harness(_RT2_SRC, "tests.rr_l01.rt2_lone_stale_setter")
    set_a = harness.setters["a"]
    harness.setters["show"](False)
    harness.pump()
    harness.seen.clear()

    set_a(5)

    assert harness.posted == []
    assert harness.ctx.debug_pending_boundaries() == ()


_RT10_SRC = '''
from pyrolyze.api import pyrolyze, use_state

@pyrolyze
def panel():
    n, set_n = use_state(0)
    SETTERS["n"] = set_n
'''


def test_flushed_invalidations_are_not_retained() -> None:
    from pyrolyze.runtime.context_state_lcm._support import _SlotExprHostSlotProxy

    def live_proxies() -> int:
        gc.collect()
        return sum(1 for obj in gc.get_objects() if type(obj) is _SlotExprHostSlotProxy)

    harness = _Harness(_RT10_SRC, "tests.rr_l01.rt10_retention")
    harness.setters["n"](1)
    harness.pump()
    baseline = live_proxies()

    for value in range(2, 202):
        harness.setters["n"](value)
        harness.pump()

    assert harness.flush_errors == []
    assert live_proxies() <= baseline


class _Store:
    def __init__(self, log: list[str]) -> None:
        self.value = "v0"
        self.listeners: list[Callable[[], None]] = []
        self._log = log

    def ref(self) -> ExternalStoreRef[str]:
        return ExternalStoreRef(identity="store", subscribe=self.subscribe, get=lambda: self.value)

    def subscribe(self, listener: Callable[[], None]) -> Callable[[], None]:
        self._log.append("sub")
        self.listeners.append(listener)

        def unsubscribe() -> None:
            self._log.append("unsub")
            self.listeners.remove(listener)

        return unsubscribe


_RT13_SRC = '''
from pyrolyze.api import pyrolyze, use_effect, use_grip, use_state, use_unmount

@pyrolyze
def leaf(name):
    n, set_n = use_state(0)
    SETTERS[name] = set_n
    def setup():
        LOG.append(name + " effect setup")
        return lambda: LOG.append(name + " effect cleanup")
    use_effect(setup, deps=())
    use_unmount(lambda: LOG.append(name + " use_unmount"))

@pyrolyze
def panel():
    value = use_grip(STORE_REF)
    n, set_n = use_state(0)
    SETTERS["root"] = set_n
    SEEN.append((value, n))
    leaf("a")
    leaf("b")
'''


def _rt13_harness(module_name: str) -> tuple[_Harness, list[str], _Store]:
    log: list[str] = []
    store = _Store(log)
    harness = _Harness(_RT13_SRC, module_name, LOG=log, STORE_REF=store.ref())
    return harness, log, store


def test_root_unmount_runs_cleanups_and_unsubscribes_without_gc() -> None:
    harness, log, store = _rt13_harness("tests.rr_l01.rt13_unmount")
    assert sorted(log) == ["a effect setup", "b effect setup", "sub"]
    log.clear()

    gc.disable()
    try:
        harness.ctx.unmount()
        assert sorted(log) == [
            "a effect cleanup",
            "a use_unmount",
            "b effect cleanup",
            "b use_unmount",
            "unsub",
        ]
    finally:
        gc.enable()
    assert store.listeners == []
    assert harness.ctx.committed_ui() == ()


def test_root_unmount_is_idempotent_and_drops_later_updates() -> None:
    harness, log, store = _rt13_harness("tests.rr_l01.rt13_after_unmount")
    set_a = harness.setters["a"]
    harness.ctx.unmount()
    log.clear()
    harness.seen.clear()

    harness.ctx.unmount()
    set_a(5)
    harness.setters["root"](5)
    harness.pump()

    assert log == []
    assert harness.posted == []
    assert harness.flush_errors == []
    assert harness.seen == []
    assert harness.ctx.debug_pending_boundaries() == ()


def test_root_unmount_cancels_pending_flush_work() -> None:
    harness, log, store = _rt13_harness("tests.rr_l01.rt13_pending")
    harness.setters["a"](1)
    assert len(harness.posted) == 1
    harness.seen.clear()

    harness.ctx.unmount()
    harness.pump()

    assert harness.flush_errors == []
    assert harness.seen == []
    assert harness.ctx.debug_pending_boundaries() == ()


def test_posted_drain_reconciles_successful_sibling_before_reporting_failures() -> None:
    import pytest

    failures = {key: ValueError(key) for key in ("first", "last")}
    harness = _Harness(
        """
from pyrolyze.api import pyrolyze, use_state

@pyrolyze
def row(key):
    value, setter = use_state(0)
    SETTERS[key] = setter
    if value < 0:
        if key == "first":
            setter(3)
        raise FAILURES[key]
    SEEN.append((key, value))

@pyrolyze
def panel():
    row("first")
    row("healthy")
    row("last")
""",
        "tests.rr_l01.posted_batch_failures",
        FAILURES=failures,
    )
    harness.seen.clear()
    harness.setters["first"](-1)
    harness.setters["healthy"](2)
    harness.setters["last"](-1)
    # Native hosts reconcile only after the posted callback returns normally.
    harness.posted.pop(0)()
    assert harness.seen == [("healthy", 2)]
    assert len(harness.posted) == 2
    with pytest.raises(ExceptionGroup) as caught:
        harness.posted.pop(0)()
    assert caught.value.exceptions == (failures["first"], failures["last"])
    harness.posted.pop(0)()
    assert harness.seen == [("healthy", 2), ("first", 3)]
    assert not harness.posted
