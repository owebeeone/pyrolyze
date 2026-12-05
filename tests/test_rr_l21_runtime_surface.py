"""Release-readiness lane L21: the runtime's public surface."""

from __future__ import annotations

import dataclasses

import pytest

import pyrolyze.runtime as runtime
from pyrolyze.runtime.dirt import DM
from pyrolyze.runtime.slot_call_semantics import (
    ExternalStoreHandler,
    ExternalStoreRef,
    UseEffectRequest,
    select_slot_call_handler,
)
from pyrolyze.runtime.slot_expr import LiteralFunctionProvider, SlotExpr, slot_params


# CRUFT-7: the standalone slot-call engine is gone.


def test_slot_expr_requires_a_render_completion() -> None:
    expr = SlotExpr.single_call(
        LiteralFunctionProvider(lambda: 1),
        lambda: slot_params(),
        lambda: slot_params(),
    )
    expr.apply_dirt_sink(DM()).apply_slot_context(object())  # type: ignore[arg-type]

    with pytest.raises(RuntimeError, match="render completion"):
        expr.evaluate("value")


@pytest.mark.parametrize(
    "name",
    [
        "ExternalStoreBinding",
        "UseEffectBinding",
        "UseEffectAsyncBinding",
        "PyrolyzeMountAdvertisementBinding",
    ],
)
def test_standalone_bindings_are_not_exported(name: str) -> None:
    assert name not in runtime.__all__
    assert not hasattr(runtime, name)


def test_resource_handlers_only_classify() -> None:
    ref = ExternalStoreRef(identity="store", subscribe=lambda _cb: lambda: None, get=lambda: 1)
    handler = select_slot_call_handler(ref)

    assert type(handler) is ExternalStoreHandler
    with pytest.raises(TypeError, match="render completion"):
        handler.bind(None, ref, None)  # type: ignore[arg-type]


def test_use_effect_request_has_no_phase() -> None:
    assert [field.name for field in dataclasses.fields(UseEffectRequest)] == ["effect_fn", "deps"]


# CRUFT-9: the runtime's Drip is an internal, trimmed copy.


def test_drip_is_not_exported_from_runtime() -> None:
    assert "Drip" not in runtime.__all__
    assert not hasattr(runtime, "Drip")


def test_internal_drip_keeps_only_the_used_operations() -> None:
    from pyrolyze.runtime.drip import Drip

    for retired in ("subscribe", "subscribe_async", "next_threadsafe", "unsubscribe_all"):
        assert not hasattr(Drip, retired)

    drip: Drip[object] = Drip(initial=1, elide_policy="equality")
    seen: list[object] = []
    unsubscribe = drip.subscribe_priority(seen.append)
    drip.next(1)
    drip.next(2)
    unsubscribe()
    drip.next(3)

    assert seen == [1, 2]
    assert drip.get() == 3
    assert not drip.has_subscribers()


# CRUFT-5: runtime.context re-exports an explicit list.


def test_runtime_context_exports_only_its_declared_names() -> None:
    import pyrolyze.runtime.context as context

    public = {name for name in vars(context) if not name.startswith("_")}
    assert public - {"annotations"} == set(context.__all__)
    for leaked in ("Any", "Callable", "TypeVar", "T", "TESTING_ONLY", "RenderContextStateMgr"):
        assert leaked not in public
    assert not hasattr(context, "__PYROLYZE_CONTEXT_IMPLEMENTATION__")
    assert context.PlainCallRuntimeContext is context.SlotRuntimeContext


# AppContextStore.provide: a public way to supply a key's value.


def test_app_context_store_provide_supplies_value_without_factory() -> None:
    from pyrolyze.runtime import AppContextKey, AppContextStore

    closed: list[str] = []

    def factory(_host: object | None) -> str:
        raise AssertionError("factory must not run for a provided value")

    first = AppContextKey("first", factory=lambda _host: "made", close=lambda v: closed.append(v))
    provided = AppContextKey("provided", factory=factory, close=lambda v: closed.append(v))
    store = AppContextStore()

    assert store.get(first) == "made"
    assert store.provide(provided, "given") == "given"
    assert store.has(provided)
    assert store.get(provided) == "given"

    store.close_all()
    assert closed == ["given", "made"]


def test_app_context_store_provide_rejects_existing_value_and_closed_store() -> None:
    from pyrolyze.runtime import AppContextKey, AppContextStore

    key = AppContextKey("key", factory=lambda _host: "made")
    store = AppContextStore()
    store.get(key)
    with pytest.raises(ValueError, match="already has a value"):
        store.provide(key, "other")
    assert store.get(key) == "made"

    store.close_all()
    with pytest.raises(RuntimeError, match="closed"):
        store.provide(AppContextKey("late", factory=lambda _host: None), 1)
