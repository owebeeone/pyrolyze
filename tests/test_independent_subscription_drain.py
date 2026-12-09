"""Independent subscribed siblings commit through a rejected subtree update."""

from __future__ import annotations

from collections.abc import Callable, Hashable

import pytest
from yidl_lifecycle.transaction_yidl import TransactionManager

from pyrolyze.compiler import load_transformed_namespace
from pyrolyze.runtime import RenderContext, SlotIdPath, dirtyof
from pyrolyze.runtime.context_state_lcm.render_attempt import _RenderAttempt
from tests.external_store_test_utils import StoreProbe


_UiSnapshot = tuple[tuple[str, str, str, SlotIdPath], ...]


_SOURCE = """
from pyrolyze.api import UIElement, call_native, keyed, pyrolyze, use_effect, use_grip


@pyrolyze
def pane(name: str) -> None:
    value = use_grip(sources[name])
    label, rows = value
    rendered.append((name, label))
    if name == "middle":
        resource = use_grip(middle_resources[label == "broken"])
    use_effect(lambda: setup_effect(name, label), deps=(label,))
    for row in keyed(rows, key=lambda row: row):
        call_native(UIElement)(kind="text", props={"pane": name, "row": row, "value": label})
    if label == "broken":
        capture_failure_ui()
        raise rejection


@pyrolyze
def panel() -> None:
    pane("first")
    pane("middle")
    pane("last")
"""


def test_failed_subscription_boundary_keeps_its_committed_subtree(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    names = ("first", "middle", "last")
    rows = ("a", "b")
    store_log: list[tuple[object, ...]] = []
    stores = {name: StoreProbe(name, ("initial", rows), store_log) for name in names}
    kept_resource = StoreProbe("kept resource", "accepted", store_log)
    rejected_resource = StoreProbe("rejected resource", "candidate", store_log)
    rendered: list[tuple[str, str]] = []
    active_effects: dict[str, str] = {}
    effects: list[tuple[str, str, str]] = []
    failure_ui: list[_UiSnapshot] = []
    rejection = ValueError("middle snapshot rejected")
    ctx = RenderContext()

    def setup_effect(name: str, label: str) -> Callable[[], None]:
        assert name not in active_effects
        active_effects[name] = label
        effects.append(("setup", name, label))

        def cleanup() -> None:
            assert active_effects.pop(name) == label
            effects.append(("cleanup", name, label))

        return cleanup

    def snapshot() -> _UiSnapshot:
        return tuple(
            (node.props["pane"], node.props["row"], node.props["value"], node.slot_id)
            for node in ctx.committed_ui()
        )

    def capture_failure_ui() -> None:
        failure_ui.append(snapshot())

    namespace = load_transformed_namespace(
        _SOURCE,
        module_name="tests.independent_subscription_drain",
        globals_dict={
            "sources": {name: store.ref() for name, store in stores.items()},
            "middle_resources": {False: kept_resource.ref(), True: rejected_resource.ref()},
            "rendered": rendered,
            "setup_effect": setup_effect,
            "capture_failure_ui": capture_failure_ui,
            "rejection": rejection,
        },
    )
    attempts: list[_RenderAttempt] = []
    start_attempt = _RenderAttempt.start

    def track_attempt(
        _cls: type[_RenderAttempt], manager: TransactionManager, tx_key: Hashable,
    ) -> _RenderAttempt:
        attempt = start_attempt(manager, tx_key)
        attempts.append(attempt)
        return attempt

    monkeypatch.setattr(_RenderAttempt, "start", classmethod(track_attempt))

    panel = namespace["panel"]
    try:
        ctx.mount(lambda: panel._pyrolyze_meta._func(ctx, dirtyof()))
        before = snapshot()
        first, middle, last = names
        assert [(name, row, label) for name, row, label, _ in before] == [
            (name, row, "initial") for name in names for row in rows
        ]
        listeners = {name: tuple(store.listeners) for name, store in stores.items()}
        assert all(len(callbacks) == 1 for callbacks in listeners.values())
        (resource_listener,) = kept_resource.listeners
        assert not rejected_resource.listeners
        rendered.clear()
        effects.clear()
        attempts.clear()

        stores[first].notify(("first update", rows))
        stores[middle].notify(("broken", ("b", "new", "a")))
        stores[last].notify(("last update", rows))
        with pytest.raises(ValueError, match="middle snapshot rejected") as error:
            ctx.run_pending_invalidations()
        batch_outcomes = tuple(attempt.published for attempt in attempts)
        assert error.value is rejection
        assert rendered == [(first, "first update"), (middle, "broken"), (last, "last update")]
        committed = {first: "first update", middle: "initial", last: "last update"}
        assert snapshot() == tuple((name, row, committed[name], slot) for name, row, _, slot in before)
        assert active_effects == committed
        assert all(name != middle for _, name, _ in effects)
        assert {name: tuple(store.listeners) for name, store in stores.items()} == listeners
        assert ("get", rejected_resource.key, rejected_resource.initial_value) in store_log
        assert kept_resource.listeners == [resource_listener] and not rejected_resource.listeners

        rendered.clear()
        ctx.run_pending_invalidations()
        assert rendered == []
        stores[last].notify(("unrelated", rows))
        ctx.run_pending_invalidations()
        assert rendered == [(last, "unrelated")]

        rendered.clear()
        stores[middle].notify(("superseded", rows))
        stores[middle].notify(("recovered", ("b", "a")))
        ctx.run_pending_invalidations()
        assert rendered == [(middle, "recovered")]
        assert [(row, label, slot) for name, row, label, slot in snapshot() if name == middle] == [
            (row, "recovered", slot)
            for name, row, _, slot in reversed(before)
            if name == middle
        ]
        assert [event for event in effects if event[1] == middle] == [
            ("cleanup", middle, "initial"),
            ("setup", middle, "recovered"),
        ]
        assert tuple(stores[middle].listeners) == listeners[middle]
    finally:
        ctx.unmount()
    assert active_effects == {}
    assert all(not store.listeners for store in stores.values())
    assert not kept_resource.listeners and not rejected_resource.listeners
    assert batch_outcomes == (True, False, True)
    first_committed = tuple(
        (name, row, "first update" if name == first else label, slot)
        for name, row, label, slot in before
    )
    assert failure_ui == [first_committed]
