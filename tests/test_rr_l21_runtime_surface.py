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
    import pyrolyze.runtime.context_lifecycle as context_lifecycle
    import pyrolyze.runtime.slot_call_semantics as slot_call_semantics

    assert name not in runtime.__all__
    assert not hasattr(runtime, name)
    assert not hasattr(context_lifecycle, name)
    assert not hasattr(slot_call_semantics, name)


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

    # pytest's assertion rewriting adds "@py_builtins" / "@pytest_ar" when the
    # module is rewritten (an installed pyrolyze registers a pytest11 plugin).
    public = {name for name in vars(context) if not name.startswith(("_", "@"))}
    assert public - {"annotations"} == set(context.__all__)
    for leaked in ("Any", "Callable", "TypeVar", "T", "TESTING_ONLY", "RenderContextStateMgr"):
        assert leaked not in public
    assert not hasattr(context, "__PYROLYZE_CONTEXT_IMPLEMENTATION__")
    import pyrolyze.runtime.context_lifecycle as context_lifecycle

    assert not hasattr(context_lifecycle, "__PYROLYZE_CONTEXT_IMPLEMENTATION__")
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


# CRUFT-10: the supported surface is what generated code, libraries,
# integrations and the docs use.


def test_runtime_all_covers_generated_imports_and_drops_internals() -> None:
    generated = {
        "LiteralFunctionProvider",
        "SlotId",
        "dirtyof",
        "dm_from_dirty_state",
        "module_registry",
        "slot_params",
        "slot_params_dirt",
    }
    assert generated <= set(runtime.__all__)
    for name in runtime.__all__:
        assert hasattr(runtime, name)
    for internal in (
        "BackendId",
        "ContextBase",
        "SlotExpr",
        "CallSiteContextManager",
        "OverlayAppContextLookup",
        "GenerationTracker",
        "UseEffectAsyncRequest",
        "reconcile_owner",
        "FROZEN_V1_REGISTRY",
    ):
        assert internal not in runtime.__all__
    for removed in ("BackendId", "ContextBase", "SlotExpr", "OverlayAppContextLookup", "FROZEN_V1_REGISTRY"):
        assert not hasattr(runtime, removed)


def test_api_drops_dead_aliases_and_runtime_plumbing() -> None:
    import pyrolyze.api as api

    for removed in (
        "reactive_component",
        "PyrolyteHandler",
        "resolve_intrinsic_slotted_cast_call",
        "resolve_intrinsic_component_cast_call",
        "Label",
    ):
        assert not hasattr(api, removed)
    for internal in (
        "pyrolyze_intrinsic_component_cast",
        "pyrolyze_intrinsic_slotted_cast",
        "PyrolyzeEventParam",
        "PyrolyzeSlottedParam",
    ):
        assert internal not in api.__all__
    for name in api.__all__:
        assert hasattr(api, name)
    assert "prototype" not in (api.__doc__ or "")


def test_call_native_does_not_tag_the_unused_factory_attribute() -> None:
    from pyrolyze.api import UIElement, call_native

    emit = call_native(UIElement)
    assert not hasattr(emit, "_pyrolyze_call_native_factory")


def test_advertise_mount_takes_only_a_key() -> None:
    from pyrolyze.api import advertise_mount

    with pytest.raises(TypeError):
        advertise_mount(name="legacy")  # type: ignore[call-arg]
    with pytest.raises(TypeError, match="requires a key"):
        advertise_mount()
    assert advertise_mount("panel").key == "panel"


def test_app_context_module_does_not_export_the_overlay_lookup() -> None:
    import pyrolyze.runtime.app_context as app_context

    assert "OverlayAppContextLookup" not in app_context.__all__
    assert not hasattr(app_context, "OverlayAppContextLookup")


def test_package_docstring_drops_prototype_wording() -> None:
    import pyrolyze

    assert "prototype" not in (pyrolyze.__doc__ or "")


def test_package_does_not_export_the_prototype_component_factory() -> None:
    import pyrolyze

    assert "ComponentFactory" not in pyrolyze.__all__
    assert not hasattr(pyrolyze, "ComponentFactory")
    for name in pyrolyze.__all__:
        assert hasattr(pyrolyze, name)
