from __future__ import annotations

from typing import Any

import pytest

from pyrolyze.api import UIElement, advertise_mount
from pyrolyze.runtime import context_lifecycle as runtime
from pyrolyze.runtime.context_lifecycle import ContextBase
from pyrolyze.runtime.context_state_lcm.context_base import PASS_TX_KEY
from pyrolyze.runtime.context_state_lcm._support import (
    DuplicateMountAdvertisementError,
    MountAdvertisementContextError,
)
from pyrolyze.runtime.dirt import DM
from pyrolyze.runtime.slot_call_semantics import UseEffectRequest
from pyrolyze.runtime.slot_expr import (
    LiteralFunctionProvider,
    slot_params,
    slot_params_dirt,
)
from tests.test_runtime_context_state_lcm_expression_effects import _evaluate as _effect


def _id(index: int) -> Any:
    return runtime.SlotId(runtime.ModuleId("tests.expression_mount_faults"), index)


def _root() -> Any:
    root = runtime.RenderContext()
    return root


def _native(ctx: ContextBase) -> None:
    ctx.own_ui_state = (UIElement(kind="section", props={}),)


def _select(container: Any, key: Any, *, default: bool = False, index: int = 2) -> Any:
    expression = container.slot_expr(
        _id(index), lambda v: v.eval(), lambda v: v.dirty()
    )
    expression.slot_call(
        "v",
        LiteralFunctionProvider(advertise_mount),
        lambda: slot_params(key, default=default),
        lambda: slot_params_dirt(),
        slot_id=_id(9),
    )
    expression.apply_dirt_sink(DM()).evaluate()
    return expression.call_site_context_manager


@pytest.mark.parametrize("collision", ("key", "default"))
def test_surface_validation_combines_expression_and_ordinary_calls(
    collision: str,
) -> None:
    root = _root()
    events: list[str] = []
    with root.pass_scope():
        with root.container_call(_id(1), _native) as container:
            _select(container, "accepted")
    with pytest.raises(DuplicateMountAdvertisementError):
        with root.pass_scope():
            with root.container_call(_id(1), _native) as container:
                _select(container, "candidate", default=collision == "default")
                slot = container._ensure_slot(_id(9), runtime.SlotCallSlotContext)
                slot.evaluate(
                    advertise_mount,
                    ("candidate" if collision == "key" else "other",),
                    {"default": collision == "default"},
                )
                _effect(container, UseEffectRequest(lambda: events.append("setup")))
    assert [item.key for item in root.debug_mount_advertisements()] == ["accepted"]
    assert root.debug_ui()[0].children[0].key == "accepted"
    assert events == []
    assert root._field_only_completion.last.published is False


def test_separate_expression_collections_cannot_overwrite_duplicate_entries() -> None:
    root = _root()
    with pytest.raises(DuplicateMountAdvertisementError):
        with root.pass_scope():
            with root.container_call(_id(1), _native) as container:
                _select(container, "same", index=2)
                _select(container, "same", index=3)
    assert root.debug_mount_advertisements() == ()


def test_missing_native_owner_rejects_expression_before_publication() -> None:
    root = _root()
    with pytest.raises(MountAdvertisementContextError, match="native container owner"):
        with root.pass_scope():
            _select(root, "invalid")
    assert root.debug_mount_advertisements() == ()
    assert root._field_only_completion.last.published is False


def test_key_comparison_replacing_token_cannot_publish_candidate_surface() -> None:
    root = _root()
    manager = root._transaction_manager
    replacement: Any = None
    with root.pass_scope():
        with root.container_call(_id(1), _native) as container:
            collection = _select(container, "accepted")
    accepted = collection.iter_current()[0]

    class Key:
        def __eq__(self, other: object) -> bool:
            nonlocal replacement
            manager.rollback(PASS_TX_KEY)
            replacement = manager.begin(PASS_TX_KEY)
            return False

    with pytest.raises((RuntimeError, BaseExceptionGroup)):
        with root.pass_scope():
            with root.container_call(_id(1), _native) as container:
                _select(container, "first", index=2)
                _select(container, Key(), index=3)
    assert manager.active_transaction_for(PASS_TX_KEY) is replacement
    assert collection.iter_current()[0] is accepted
    assert [item.key for item in root.debug_mount_advertisements()] == ["accepted"]
    manager.rollback(PASS_TX_KEY)


def test_nested_boundary_rerun_without_child_components_rejects_duplicate_mount_rebind() -> None:
    from pyrolyze.backends.model import TypeRef
    from pyrolyze.compiler import load_transformed_namespace
    from pyrolyze.runtime import dirtyof
    from pyrolyze.testing.generic_backend import (
        BuildPyroNodeBackend,
        MountInterfaceKind,
        MountSpec,
        NodeGenSpec,
        ParamSpec,
    )
    from tests.external_store_test_utils import StoreProbe

    backend = BuildPyroNodeBackend(
        (
            NodeGenSpec(
                name="node",
                constructor=(ParamSpec(name="name", annotation=TypeRef("str")),),
            ),
            NodeGenSpec(
                name="row",
                base_name="node",
                constructor=(ParamSpec(name="name", annotation=TypeRef("str")),),
                mounts=(
                    MountSpec(
                        name="child",
                        accepted_base="node",
                        interface=MountInterfaceKind.ORDERED,
                        default=True,
                    ),
                ),
            ),
        ),
        module_name="tests.generic_backend.nested_dup_rebind",
    )
    backend.source_namespace()
    store = StoreProbe("mount-key", ("initial", "side"), [])
    effects: list[str] = []
    namespace = load_transformed_namespace(
        f"""
from pyrolyze.api import advertise_mount, pyrolyze, use_effect, use_grip
from {backend.module_name} import row

@pyrolyze
def child() -> None:
    title, key = use_grip(source)
    use_effect(lambda: effects.append(title), deps=(title,))
    with row(title):
        advertise_mount("fixed")
        advertise_mount(key)

@pyrolyze
def panel() -> None:
    with row("root"):
        child()
""",
        module_name="tests.nested_duplicate_mount_rebind",
        globals_dict={"source": store.ref(), "effects": effects},
    )
    root = _root()
    panel = namespace["panel"]
    try:
        root.mount(lambda: panel._pyrolyze_meta._func(root, dirtyof()))
        before = root.committed_ui()
        assert effects == ["initial"]
        effects.clear()

        store.notify(("colliding", "fixed"))
        with pytest.raises(DuplicateMountAdvertisementError, match="duplicate mount advertisement key"):
            root.run_pending_invalidations()
        assert root.committed_ui() == before
        assert effects == []

        store.notify(("recovered", "alt"))
        root.run_pending_invalidations()
        assert effects == ["recovered"]
    finally:
        root.unmount()


def test_complete_mounts_skips_local_walk_for_renders_without_advertisements(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from pyrolyze.compiler import load_transformed_namespace
    from pyrolyze.runtime import dirtyof
    from pyrolyze.runtime.context_state_lcm import render_completion
    from tests.external_store_test_utils import StoreProbe

    store = StoreProbe("text", "v0", [])
    namespace = load_transformed_namespace(
        """
from pyrolyze.api import UIElement, call_native, pyrolyze, use_grip

@pyrolyze
def panel() -> None:
    value = use_grip(source)
    call_native(UIElement)(kind="label", props={"text": value})
""",
        module_name="tests.no_mount_advert_walk_skip",
        globals_dict={"source": store.ref()},
    )
    walks: list[object] = []
    orig_adverts = render_completion._RenderCompletion._advertisements_for

    def count_adverts(self: Any, render: Any, **kwargs: Any) -> Any:
        walks.append(render)
        return orig_adverts(self, render, **kwargs)

    monkeypatch.setattr(render_completion._RenderCompletion, "_advertisements_for", count_adverts)
    root = _root()
    panel = namespace["panel"]
    try:
        root.mount(lambda: panel._pyrolyze_meta._func(root, dirtyof()))
        assert walks == []
        store.notify("v1")
        root.run_pending_invalidations()
        assert walks == []
        assert root.committed_ui()[0].props["text"] == "v1"
    finally:
        root.unmount()
