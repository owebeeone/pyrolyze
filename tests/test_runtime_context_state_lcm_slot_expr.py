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
