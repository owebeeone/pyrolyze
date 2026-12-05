"""Author-facing state and effect helpers."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Callable, TypeVar, cast

from pyrolyze.runtime._equality import values_changed, values_equal


T = TypeVar("T")


if TYPE_CHECKING:
    from pyrolyze.runtime import AppContextKey, ExternalStoreRef, SlotRuntimeContext, UseEffectRequest


def use_state(
    initial: T,
    *,
    __pyrolyze_ctx: SlotRuntimeContext = cast(Any, None),
) -> tuple[T, Callable[[T | Callable[[T], T]], None]]:
    if __pyrolyze_ctx is None:
        raise RuntimeError("use_state() requires a pyrolyze slot runtime context")

    value_key = "use_state.value"
    setter_key = "use_state.setter"
    value = cast(T, __pyrolyze_ctx.get_or_init_local(value_key, lambda: initial))

    def build_setter() -> Callable[[T | Callable[[T], T]], None]:
        def setter(next_value: T | Callable[[T], T]) -> None:
            current = cast(T, __pyrolyze_ctx.get_local(value_key, initial))
            resolved = next_value(current) if callable(next_value) else next_value
            if values_changed(current, resolved):
                __pyrolyze_ctx.set_local(value_key, resolved)
                __pyrolyze_ctx.slot.invoke_dirty = True
                __pyrolyze_ctx.invalidate()

        return setter

    setter = cast(
        Callable[[T | Callable[[T], T]], None],
        __pyrolyze_ctx.get_or_init_local(setter_key, build_setter),
    )
    return value, setter


def use_memo(
    factory: Callable[[], T],
    *,
    deps: list[Any] | tuple[Any, ...],
    __pyrolyze_ctx: SlotRuntimeContext = cast(Any, None),
) -> T:
    """Return ``factory()``, recomputed only when ``deps`` change.

    ``deps`` is required: pass ``()`` to compute the value once for the
    slot's lifetime. The value is held by the calling slot for as long as it
    stays mounted, so it also serves to keep an object alive for the
    component's lifetime. Dependencies match when each one is identical to,
    or equal to, its previous value.
    """
    if deps is None:
        raise TypeError("use_memo() requires deps; pass deps=() to compute the value once")
    if __pyrolyze_ctx is None:
        raise RuntimeError("use_memo() requires a pyrolyze slot runtime context")

    memo_key = "use_memo.entry"
    next_deps = tuple(deps)
    entry = cast("tuple[tuple[Any, ...], T] | None", __pyrolyze_ctx.get_local(memo_key))
    if entry is not None and _same_deps(entry[0], next_deps):
        return entry[1]
    value = factory()
    __pyrolyze_ctx.set_local(memo_key, (next_deps, value))
    return value


def _same_deps(previous: tuple[Any, ...], current: tuple[Any, ...]) -> bool:
    return values_equal(previous, current)


def use_effect(
    effect: Callable[[], Callable[[], None] | None],
    *,
    deps: list[Any] | tuple[Any, ...] | None = None,
    __pyrolyze_ctx: SlotRuntimeContext = cast(Any, None),
) -> UseEffectRequest:
    """Run ``effect`` after commit.

    With ``deps=None`` (the default) the effect runs after every render. With
    a sequence of deps it runs on mount and whenever a dependency changes;
    ``deps=()`` runs it once on mount.
    """
    from pyrolyze.runtime import UseEffectRequest

    return UseEffectRequest(
        effect_fn=effect,
        deps=None if deps is None else tuple(deps),
    )


def use_mount(
    effect: Callable[[], Callable[[], None] | None] | Callable[[], None],
    *,
    __pyrolyze_ctx: SlotRuntimeContext = cast(Any, None),
) -> UseEffectRequest:
    from pyrolyze.runtime import UseEffectRequest

    return UseEffectRequest(
        effect_fn=cast(Callable[[], Callable[[], None] | None], effect),
        deps=(),
    )


def use_unmount(
    cleanup: Callable[[], None],
    *,
    __pyrolyze_ctx: SlotRuntimeContext = cast(Any, None),
) -> UseEffectRequest:
    from pyrolyze.runtime import UseEffectRequest

    def effect_fn() -> Callable[[], None]:
        return cleanup

    return UseEffectRequest(effect_fn=effect_fn, deps=())


def use_grip(source: ExternalStoreRef[T] | object) -> ExternalStoreRef[T]:
    from pyrolyze.runtime import ExternalStoreRef

    if isinstance(source, ExternalStoreRef):
        return source

    ref_method = getattr(source, "ref", None)
    if callable(ref_method):
        ref = ref_method()
        if isinstance(ref, ExternalStoreRef):
            return ref

    raise TypeError("use_grip() expects an ExternalStoreRef or an object with ref()")


def use_app_context(
    key: AppContextKey[T],
    *,
    __pyrolyze_ctx: SlotRuntimeContext = cast(Any, None),
) -> ExternalStoreRef[T]:
    from pyrolyze.runtime import AppContextKey

    if __pyrolyze_ctx is None:
        raise RuntimeError("use_app_context() requires a pyrolyze slot runtime context")
    if not isinstance(key, AppContextKey):
        raise TypeError("use_app_context() expects an AppContextKey")
    return __pyrolyze_ctx.authored_app_context_ref(key)


__all__ = [
    "use_effect",
    "use_app_context",
    "use_grip",
    "use_memo",
    "use_mount",
    "use_state",
    "use_unmount",
]
