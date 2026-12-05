from __future__ import annotations

from typing import Callable

from pyrolyze.api import use_effect as api_use_effect
from pyrolyze.api import use_state as api_use_state
from pyrolyze.compiler import load_transformed_namespace
from pyrolyze.hooks import use_effect, use_grip, use_mount, use_state, use_unmount
from pyrolyze.runtime import (
    ExternalStoreRef,
    ModuleRegistry,
    RenderContext,
    SlotId,
    UseEffectRequest,
    dirtyof,
)
from tests.slot_expr_test_utils import eval_single_slot_expr


module_registry = ModuleRegistry()
_MODULE_ID = module_registry.module_id("tests.hooks_module")

_STATE_SLOT = SlotId(_MODULE_ID, 1, line_no=10, is_top_level=True)
_EFFECT_SLOT = SlotId(_MODULE_ID, 2, line_no=11, is_top_level=True)
_GRIP_SLOT = SlotId(_MODULE_ID, 3, line_no=12, is_top_level=True)


def test_api_reexports_primary_hooks() -> None:
    assert api_use_state is use_state
    assert api_use_effect is use_effect


def test_use_state_provides_plain_tuple_and_stable_setter() -> None:
    ctx = RenderContext()
    observed: list[tuple[tuple[bool, bool], tuple[int, Callable[[int], None]]]] = []

    def render() -> Callable[[int], None]:
        with ctx.pass_scope():
            dirty_state, pair = eval_single_slot_expr(
                ctx,
                dirtyof(),
                _STATE_SLOT,
                use_state,
                0,
                result_name="pair",
            )
            observed.append((dirty_state, pair))
            return pair[1]

    setter = render()
    same_setter = render()
    setter(7)
    after_update = render()

    assert observed[0][0] == (True, True)
    assert observed[0][1][0] == 0
    assert observed[1][0] == (False, False)
    assert observed[1][1][0] == 0
    assert same_setter is setter
    assert observed[2][0] == (True, False)
    assert observed[2][1][0] == 7
    assert after_update is setter


def test_use_state_invalidation_reruns_sibling_top_level_slots_in_same_context() -> None:
    ctx = RenderContext()
    observed: list[str] = []
    setters: list[Callable[[int], None]] = []

    def derive_label(count: int) -> str:
        return f"value:{count}"

    namespace = load_transformed_namespace(
        '''
from pyrolyze.api import UIElement, call_native, pyrolyze, slotted, use_state

@pyrolyze
def label_ui(label):
    OBSERVED.append(label)
    call_native(UIElement)(kind="label", props={"text": label})

@pyrolyze
def panel():
    count, setter = use_state(0)
    SETTERS[:] = [setter]
    label = slotted(derive_label, count)
    label_ui(label)
''',
        module_name="tests.hooks_module.compiled_state_siblings",
        globals_dict={"OBSERVED": observed, "SETTERS": setters, "derive_label": derive_label},
    )
    render = namespace["panel"]._pyrolyze_meta._func
    ctx.mount(lambda: render(ctx, dirtyof()))
    assert observed == ["value:0"]

    observed.clear()
    setters[0](3)
    ctx.run_pending_invalidations()

    assert observed == ["value:3"]


def test_use_memo_recomputes_only_when_deps_change() -> None:
    from pyrolyze.api import use_memo as api_use_memo
    from pyrolyze.hooks import use_memo

    assert api_use_memo is use_memo

    ctx = RenderContext()
    builds: list[str] = []
    seen: list[object] = []
    setters: dict[str, Callable[[str], None]] = {}

    def build(dep: str) -> list[str]:
        builds.append(dep)
        return [dep]

    namespace = load_transformed_namespace(
        '''
from pyrolyze.api import pyrolyze, use_memo, use_state

@pyrolyze
def panel():
    dep, set_dep = use_state("a")
    noise, set_noise = use_state(0)
    SETTERS["dep"] = set_dep
    SETTERS["noise"] = set_noise
    value = use_memo(lambda: build(dep), deps=(dep,))
    SEEN.append((noise, value))
''',
        module_name="tests.hooks_module.compiled_use_memo",
        globals_dict={"SETTERS": setters, "SEEN": seen, "build": build},
    )
    render = namespace["panel"]._pyrolyze_meta._func
    ctx.mount(lambda: render(ctx, dirtyof()))
    assert builds == ["a"]
    first = seen[-1][1]

    setters["noise"](1)
    ctx.run_pending_invalidations()
    assert seen[-1][0] == 1
    assert builds == ["a"]
    assert seen[-1][1] is first

    setters["dep"]("b")
    ctx.run_pending_invalidations()
    assert builds == ["a", "b"]
    assert seen[-1][1] == ["b"]
    assert seen[-1][1] is not first


def test_use_memo_requires_slot_runtime_context() -> None:
    from pyrolyze.hooks import use_memo

    try:
        use_memo(lambda: 1, deps=())
    except RuntimeError as error:
        assert "use_memo() requires a pyrolyze slot runtime context" in str(error)
    else:
        raise AssertionError("use_memo() outside a slot must raise")


def test_use_effect_helpers_return_runtime_requests() -> None:
    setup_log: list[str] = []

    def effect() -> Callable[[], None]:
        setup_log.append("setup")

        def cleanup() -> None:
            setup_log.append("cleanup")

        return cleanup

    from types import SimpleNamespace

    from pyrolyze.runtime import SlotRuntimeContext

    # Effect hooks now require a runtime context (RT-15); a bare slot with a
    # locals map is enough to build the requests.
    hook_ctx = SlotRuntimeContext(SimpleNamespace(_runtime_locals={}))
    effect_request = use_effect(effect, deps=[1, "a"], __pyrolyze_ctx=hook_ctx)
    mount_request = use_mount(lambda: setup_log.append("mount"), __pyrolyze_ctx=hook_ctx)
    unmount_request = use_unmount(lambda: setup_log.append("unmount"), __pyrolyze_ctx=hook_ctx)

    assert isinstance(effect_request, UseEffectRequest)
    assert effect_request.deps == (1, "a")
    assert effect_request.effect_fn() is not None
    assert setup_log == ["setup"]

    assert isinstance(mount_request, UseEffectRequest)
    assert mount_request.deps == ()
    cleanup = mount_request.effect_fn()
    assert cleanup is None
    assert setup_log == ["setup", "mount"]

    assert isinstance(unmount_request, UseEffectRequest)
    assert unmount_request.deps == ()
    cleanup = unmount_request.effect_fn()
    assert callable(cleanup)
    cleanup()
    assert setup_log == ["setup", "mount", "unmount"]


def test_use_grip_coerces_external_store_refs_and_ref_providers() -> None:
    notifications: list[str] = []

    def subscribe(listener: Callable[[], None]) -> Callable[[], None]:
        notifications.append("subscribe")
        listener()

        def unsubscribe() -> None:
            notifications.append("unsubscribe")

        return unsubscribe

    def get() -> str:
        return "warm"

    direct = ExternalStoreRef(identity="weather", subscribe=subscribe, get=get)

    class GripHandle:
        def ref(self) -> ExternalStoreRef[str]:
            return direct

    assert use_grip(direct) is direct
    assert use_grip(GripHandle()) is direct
