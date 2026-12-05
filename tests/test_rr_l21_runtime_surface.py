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
