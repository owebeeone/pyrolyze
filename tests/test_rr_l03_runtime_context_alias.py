"""RT-6: runtime-context injection matches the annotation by resolved class."""

from __future__ import annotations

from typing import Any, Callable, cast

from pyrolyze.compiler import load_transformed_namespace
from pyrolyze.runtime import PlainCallRuntimeContext, RenderContext, SlotRuntimeContext, dirtyof
from pyrolyze.runtime.slot_call_core import runtime_context_param_name


def _hook_real(*, __pyrolyze_ctx: SlotRuntimeContext = cast(Any, None)) -> int:
    if __pyrolyze_ctx is None:
        raise RuntimeError("_hook_real: no runtime context injected")
    return 2


def _hook_alias(*, __pyrolyze_ctx: PlainCallRuntimeContext = cast(Any, None)) -> int:
    if __pyrolyze_ctx is None:
        raise RuntimeError("_hook_alias: no runtime context injected")
    return 2


def _define_without_runtime_import(annotation: str) -> Callable[..., int]:
    """Define a helper whose module imports the alias only under TYPE_CHECKING."""
    namespace: dict[str, Any] = {"__name__": __name__}
    source = "\n".join(
        (
            "from __future__ import annotations",
            "from typing import TYPE_CHECKING, Any, cast",
            "if TYPE_CHECKING:",
            "    from pyrolyze import runtime",
            "    from pyrolyze.runtime import PlainCallRuntimeContext",
            f"def hook(*, __pyrolyze_ctx: {annotation} = cast(Any, None)) -> int:",
            "    if __pyrolyze_ctx is None:",
            "        raise RuntimeError('no runtime context injected')",
            "    return 2",
        )
    )
    exec(source, namespace)
    return cast(Callable[..., int], namespace["hook"])


_hook_type_checking_alias = _define_without_runtime_import("PlainCallRuntimeContext")
_hook_type_checking_dotted = _define_without_runtime_import("runtime.PlainCallRuntimeContext")


class _Unrelated:
    pass


def _not_a_hook(value: _Unrelated | None = None) -> int:
    return 0


def test_alias_annotations_are_plain_strings_here() -> None:
    assert PlainCallRuntimeContext is SlotRuntimeContext
    assert _hook_alias.__annotations__["__pyrolyze_ctx"] == "PlainCallRuntimeContext"


def test_param_name_found_for_both_public_names() -> None:
    for func in (_hook_real, _hook_alias, _hook_type_checking_alias, _hook_type_checking_dotted):
        assert (
            runtime_context_param_name(
                func,
                cache_attr_name="_rr_l03_probe",
                runtime_context_annotation=SlotRuntimeContext,
            )
            == "__pyrolyze_ctx"
        ), func
    assert (
        runtime_context_param_name(
            _not_a_hook,
            cache_attr_name="_rr_l03_probe",
            runtime_context_annotation=SlotRuntimeContext,
        )
        is None
    )


def test_render_injects_context_for_alias_annotated_helper() -> None:
    seen: list[tuple[int, int, int]] = []
    namespace = load_transformed_namespace(
        '''
from pyrolyze.api import pyrolyze
from tests.test_rr_l03_runtime_context_alias import (
    _hook_alias as hook_alias,
    _hook_real as hook_real,
    _hook_type_checking_alias as hook_type_checking_alias,
)

@pyrolyze
def panel():
    real = hook_real()
    alias = hook_alias()
    type_checking_alias = hook_type_checking_alias()
    SEEN.append((real, alias, type_checking_alias))
''',
        module_name="tests.rr_l03.runtime_context_alias",
        globals_dict={"SEEN": seen},
    )
    render = namespace["panel"]._pyrolyze_meta._func
    ctx = RenderContext()
    ctx.mount(lambda: render(ctx, dirtyof()))
    assert seen == [(2, 2, 2)]
