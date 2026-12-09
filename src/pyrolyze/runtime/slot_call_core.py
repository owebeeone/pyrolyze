from __future__ import annotations

from dataclasses import dataclass
import inspect
import sys
import types
from typing import Any, Callable, cast

from compat_sentinel import sentinel

from pyrolyze.api import _resolve_intrinsic_cast_call

from ._equality import values_changed
from .slot_call_semantics import SlotCallBinding


_CALLABLE_CACHE_MISSING = sentinel("_CALLABLE_CACHE_MISSING")


_ANNOTATION_UNRESOLVED = sentinel("_ANNOTATION_UNRESOLVED")


def _normalize_annotation_name(annotation: Any) -> Any:
    annotation_name = getattr(annotation, "__forward_arg__", annotation)
    if isinstance(annotation_name, str):
        return annotation_name.strip("'\"")
    return annotation_name


def _annotation_namespace(func: Callable[..., Any]) -> dict[str, Any]:
    """Names a string annotation on ``func`` may refer to.

    The public runtime names come first so that annotations whose import is
    guarded by ``TYPE_CHECKING`` still resolve; the function's own module
    globals take precedence.
    """
    namespace: dict[str, Any] = {}
    runtime_module = sys.modules.get("pyrolyze.runtime")
    if runtime_module is not None:
        namespace.update(vars(runtime_module))
    target = inspect.unwrap(func)
    func_globals = getattr(target, "__globals__", None)
    if isinstance(func_globals, dict):
        namespace.update(func_globals)
    return namespace


def _resolve_annotation(annotation: Any, namespace: Callable[[], dict[str, Any]]) -> Any:
    normalized = _normalize_annotation_name(annotation)
    if not isinstance(normalized, str):
        return normalized
    try:
        return eval(normalized, namespace())  # noqa: S307 - annotations are author code
    except Exception:
        return _ANNOTATION_UNRESOLVED


def _annotation_matches(
    annotation: Any,
    runtime_context_annotation: type[Any],
    namespace: Callable[[], dict[str, Any]],
) -> bool:
    """Match an annotation by the class it resolves to.

    Any public name bound to ``runtime_context_annotation`` matches, so both
    ``SlotRuntimeContext`` and ``PlainCallRuntimeContext`` work, also as
    strings under ``from __future__ import annotations``. A string that cannot
    be resolved falls back to comparing its last dotted name with the names
    bound to the class.
    """
    if annotation is runtime_context_annotation:
        return True
    if annotation is inspect.Parameter.empty:
        return False
    resolved = _resolve_annotation(annotation, namespace)
    if resolved is not _ANNOTATION_UNRESOLVED:
        return resolved is runtime_context_annotation
    name = str(_normalize_annotation_name(annotation)).rsplit(".", 1)[-1]
    if name == runtime_context_annotation.__name__:
        return True
    runtime_module = sys.modules.get("pyrolyze.runtime")
    return runtime_module is not None and getattr(runtime_module, name, None) is runtime_context_annotation


def _callable_cache_target(
    func: Callable[..., Any],
    attr_name: str,
) -> tuple[object, str]:
    if type(func) is types.MethodType and type(func.__func__) is types.FunctionType:
        return func.__func__, f"{attr_name}__bound"
    return func, attr_name


def _read_callable_annotation_cache(func: Callable[..., Any], attr_name: str) -> object:
    target, target_attr = _callable_cache_target(func, attr_name)
    try:
        return getattr(target, target_attr)
    except AttributeError:
        return _CALLABLE_CACHE_MISSING


def _write_callable_annotation_cache(
    func: Callable[..., Any],
    attr_name: str,
    value: str | None,
) -> None:
    target, target_attr = _callable_cache_target(func, attr_name)
    try:
        setattr(target, target_attr, value)
    except (AttributeError, TypeError):
        return


def runtime_context_param_name(
    func: Callable[..., Any],
    *,
    cache_attr_name: str,
    runtime_context_annotation: type[Any],
) -> str | None:
    cached = _read_callable_annotation_cache(func, cache_attr_name)
    if cached is not _CALLABLE_CACHE_MISSING:
        return cast("str | None", cached)

    found_name: str | None = None
    try:
        signature = inspect.signature(func)
    except (TypeError, ValueError):
        found_name = None
    else:
        namespace_cache: list[dict[str, Any]] = []

        def namespace() -> dict[str, Any]:
            if not namespace_cache:
                namespace_cache.append(_annotation_namespace(func))
            return namespace_cache[0]

        for parameter in signature.parameters.values():
            if _annotation_matches(parameter.annotation, runtime_context_annotation, namespace):
                if found_name is not None:
                    raise TypeError("slot-call runtime context injection supports only one annotated parameter")
                found_name = parameter.name

    _write_callable_annotation_cache(func, cache_attr_name, found_name)
    return found_name


@dataclass(frozen=True, slots=True)
class SlotCallPreparedInvocation:
    raw_func: Callable[..., Any]
    raw_args: tuple[Any, ...]
    raw_kwargs: dict[str, Any]
    kwargs_items: tuple[tuple[str, Any], ...]
    schema: tuple[int, tuple[str, ...]]
    func_dirty: bool
    input_dirty: bool


@dataclass(frozen=True, slots=True)
class SlotCallStateSnapshot:
    invoke_dirty: bool
    function_identity: Any
    schema: tuple[int, tuple[str, ...]]
    last_args: tuple[Any, ...]
    last_kwargs: tuple[tuple[str, Any], ...]
    has_binding: bool
    reinvoke_every_render: bool = False


@dataclass(frozen=True, slots=True)
class SlotCallCommitResult:
    current_value: Any
    result_dirty: bool
    binding: SlotCallBinding
    function_identity: Any
    schema: tuple[int, tuple[str, ...]]
    last_args: tuple[Any, ...]
    last_kwargs: tuple[tuple[str, Any], ...]


def prepare_slot_call(
    func: Any,
    args: tuple[Any, ...],
    kwargs: dict[str, Any],
    *,
    unwrap: Callable[[Any], tuple[Any, bool]],
) -> SlotCallPreparedInvocation:
    raw_func, func_dirty = unwrap(func)
    normalized_args = tuple(unwrap(arg) for arg in args)
    normalized_kwargs = {key: unwrap(value) for key, value in kwargs.items()}

    raw_args = tuple(value for value, _ in normalized_args)
    raw_kwargs = {key: value for key, (value, _) in normalized_kwargs.items()}
    raw_func, raw_args, raw_kwargs = _resolve_intrinsic_cast_call(raw_func, raw_args, raw_kwargs)
    kwargs_items = tuple(sorted(raw_kwargs.items()))
    schema = (len(raw_args), tuple(sorted(raw_kwargs)))
    input_dirty = any(dirty for _, dirty in normalized_args) or any(dirty for _, dirty in normalized_kwargs.values())

    return SlotCallPreparedInvocation(
        raw_func=cast(Callable[..., Any], raw_func),
        raw_args=raw_args,
        raw_kwargs=raw_kwargs,
        kwargs_items=kwargs_items,
        schema=schema,
        func_dirty=func_dirty,
        input_dirty=input_dirty,
    )


def should_invoke_slot_call(
    state: SlotCallStateSnapshot,
    prepared: SlotCallPreparedInvocation,
) -> bool:
    return (
        state.invoke_dirty
        or state.reinvoke_every_render
        or prepared.func_dirty
        or prepared.input_dirty
        or not state.has_binding
        or state.function_identity is not prepared.raw_func
        or state.schema != prepared.schema
        or values_changed(state.last_args, prepared.raw_args)
        or values_changed(state.last_kwargs, prepared.kwargs_items)
    )


def binding_reinvokes_every_render(binding: object) -> bool:
    """Whether the call that produced ``binding`` must run on every render.

    An effect request with ``deps=None`` asks to run after every render, so
    the hook call that builds it cannot be skipped because its arguments
    (for example the same named effect function) did not change.
    """
    from .slot_call_semantics import UseEffectAsyncRequest, UseEffectRequest

    request = getattr(binding, "request", None)
    return isinstance(request, (UseEffectRequest, UseEffectAsyncRequest)) and request.deps is None


def call_with_optional_runtime_context(
    prepared: SlotCallPreparedInvocation,
    *,
    cache_attr_name: str,
    runtime_context_annotation: type[Any],
    runtime_context_factory: Callable[[], Any] | None = None,
) -> Any:
    call_kwargs = dict(prepared.raw_kwargs)
    if runtime_context_factory is not None:
        param_name = runtime_context_param_name(
            prepared.raw_func,
            cache_attr_name=cache_attr_name,
            runtime_context_annotation=runtime_context_annotation,
        )
        if param_name is not None and param_name not in call_kwargs:
            call_kwargs[param_name] = runtime_context_factory()
    return prepared.raw_func(*prepared.raw_args, **call_kwargs)


def refresh_slot_call_binding(binding: SlotCallBinding) -> tuple[Any, bool] | None:
    return binding.refresh()
