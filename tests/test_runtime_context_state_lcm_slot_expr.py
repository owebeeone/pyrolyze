from __future__ import annotations

from pyrolyze.runtime import context_lifecycle as runtime


def test_slot_expr_runtime_locals_reuse_per_slot() -> None:
    root = runtime.RenderContext()
    slot_id = runtime.SlotId(runtime.ModuleId("slot-expr-locals"), 1)
    with root.pass_scope():
        state = root.ensure_slot(slot_id, runtime.SlotExprSlotContext)

        first = state.runtime_locals("slot-a")
        second = state.runtime_locals("slot-a")

    assert first is second
    assert state._runtime_locals_by_slot_id["slot-a"] is first


def test_slot_expr_signature_names_avoids_inspect_signature_for_plain_functions(
    monkeypatch,
) -> None:
    import inspect
    from pyrolyze.runtime import slot_expr

    def fail_signature(*_args, **_kwargs):
        raise AssertionError("plain functions/lambdas should read code varnames directly")

    monkeypatch.setattr(inspect, "signature", fail_signature)
    assert slot_expr._signature_names(lambda a, b: (a, b)) == ("a", "b")

    def sample(pos_only, /, normal, *, kw_only=1):
        local_var = normal + kw_only
        return pos_only, local_var

    assert slot_expr._signature_names(sample) == ("pos_only", "normal", "kw_only")


def test_slot_expr_signature_names_honors_an_explicit_signature() -> None:
    from inspect import Parameter, Signature

    from pyrolyze.runtime import slot_expr

    def builder(argument: object) -> object:
        return argument

    builder.__signature__ = Signature([Parameter("bound", Parameter.POSITIONAL_OR_KEYWORD)])

    assert slot_expr._signature_names(builder) == ("bound",)
