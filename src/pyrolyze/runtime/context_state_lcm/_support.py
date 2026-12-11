from __future__ import annotations

import inspect
from collections import OrderedDict
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass, field
from types import FunctionType, MethodType
from typing import TYPE_CHECKING, Any, Callable, Generic, Iterator, TypeVar, cast

from compat_sentinel import sentinel

from pyrolyze.api import (
    MountDirective,
    PyrolyzeMountAdvertisement,
    PyrolyzeMountAdvertisementRequest,
    SlotSelector,
    UIElement,
    validate_mount_selectors,
)

from .._equality import values_changed
from ..app_context import GENERATION_TRACKER_KEY, AppContextKey
from ..authored_mounts import AUTHORED_MOUNT_ENGINE
from ..function_arg_helpers import build_function_arg_dirty_map, pack_function_args
from ..pyro_call import RuntimeSiteMetadata, resolve_runtime_pyro_call
from ..render_state import defer_state_change
from ..slot_call_semantics import ExternalStoreRef
from ..slot_call_core import runtime_context_param_name
from ..slot_kinds import ContextKind
from ..slot_identity import SlotId, SlotIdPath
from .completion_lookup import _completion_of, _require_completion

if TYPE_CHECKING:
    from .render_completion import _KeyedLoopExecution
    from .render_attempt import _LocalRenderScope


T = TypeVar("T")


class _PublicContextClasses:
    """The public context classes, bound once by ``context_lifecycle``.

    State managers construct and recognise public contexts, but the public
    module imports the state managers, so the classes are bound late.
    """

    context_base: type[Any]
    render_context: type[Any]
    slot_context: type[Any]
    event_handler: type[Any]
    slot_expr: type[Any]
    slot_call: type[Any]
    directive: type[Any]
    app_context_override: type[Any]
    container: type[Any]
    component_call: type[Any]
    keyed_loop: type[Any]
    loop_item: type[Any]
    leaf: type[Any]


PUBLIC_CONTEXTS = _PublicContextClasses()


@dataclass(frozen=True, slots=True)
class DirtyStateContext:
    values: dict[str, bool]

    def get(self, name: str, default: bool = False) -> bool:
        return bool(self.values.get(name, default))

    def __getattr__(self, name: str) -> bool:
        return self.get(name)


def dirtyof(**values: bool) -> DirtyStateContext:
    return DirtyStateContext(values={key: bool(value) for key, value in values.items()})


def dirtyof_values(values: dict[str, Any]) -> DirtyStateContext:
    return DirtyStateContext(values={key: bool(value) for key, value in values.items()})


class SlotOwnershipError(RuntimeError):
    """Raised when a slot is visited through a context that does not own it."""


class DuplicateKeyError(RuntimeError):
    """Raised when a keyed loop encounters the same key more than once in one pass."""


class DuplicateMountAdvertisementError(RuntimeError):
    """Raised when one mount advert surface publishes an illegal public shape."""


class MountAdvertisementContextError(RuntimeError):
    """Raised when an advert is published outside a valid structural container."""


class AppContextOverrideStructureError(RuntimeError):
    """Raised when one retained app-context provider changes its fixed structure."""


@dataclass(frozen=True, slots=True)
class _SlotCallResult:
    dirty: Any
    value: Any

    def __iter__(self) -> Any:
        yield self.dirty
        yield self.value


@dataclass(frozen=True, slots=True)
class PendingEventHandlerBinding:
    slot_id: SlotId
    dirty: bool
    callback: Callable[..., Any]


@dataclass(frozen=True, slots=True)
class _CommittedUiEntry:
    generation_id: int
    element: UIElement | MountDirective
    child_position: int = 0
    helper_output: bool = False


@dataclass(frozen=True, slots=True)
class SlotRuntimeContext:
    slot: Any

    def get_or_init_local(self, key: str, factory: Callable[[], T]) -> T:
        locals_map = self.slot._runtime_locals
        if key not in locals_map:
            locals_map[key] = factory()
        return cast(T, locals_map[key])

    def get_local(self, key: str, default: object | None = None) -> object | None:
        return self.slot._runtime_locals.get(key, default)

    def set_local(self, key: str, value: object) -> None:
        self.slot._runtime_locals[key] = value

    def _defer_state_change(self, apply: Callable[[], None]) -> bool:
        return defer_state_change(lambda: self.slot.root_context._scheduler_root, apply)

    def invalidate(self) -> None:
        self.slot._mark_binding_dirty()

    def stable_local_id(self, key: str) -> tuple[SlotId, str]:
        return (self.slot.slot_id, key)

    def get_app_context(self, key: AppContextKey[T]) -> T:
        return self.slot.root_context._scheduler_root._app_context_store.get(key)

    def has_app_context(self, key: AppContextKey[Any]) -> bool:
        return self.slot.root_context._scheduler_root._app_context_store.has(key)

    def get_authored_app_context(self, key: AppContextKey[T]) -> T:
        return self.slot.get_authored_app_context(key)

    def has_authored_app_context(self, key: AppContextKey[Any]) -> bool:
        return self.slot.has_authored_app_context(key)

    def authored_app_context_ref(self, key: AppContextKey[T]) -> ExternalStoreRef[T]:
        return self.slot.authored_app_context_ref(key)

    def current_generation_id(self) -> int:
        tracker = self.get_app_context(GENERATION_TRACKER_KEY)
        return tracker.current()

    def current_slot_id(self) -> SlotId:
        return self.slot.slot_id


@dataclass(slots=True)
class _SlotExprHostSlotProxy:
    _slot_id: SlotId
    _parent_state_mgr: Any
    _render_context_state_mgr: Any
    _invoke_dirty: bool = False

    def current_slot_id(self) -> SlotId:
        return self._slot_id


@dataclass(slots=True)
class _ContextSlotExprHost:
    owner_state_mgr: Any
    slot_id: SlotId
    _proxy: _SlotExprHostSlotProxy = field(init=False)

    def __post_init__(self) -> None:
        is_render_context = self.owner_state_mgr.context_kind() in {
            ContextKind.RENDER_ROOT,
            ContextKind.COMPONENT_RENDER,
        }
        render_context = (
            self.owner_state_mgr if is_render_context else self.owner_state_mgr._render_context_state_mgr
        )
        parent = None if is_render_context else self.owner_state_mgr
        self._proxy = _SlotExprHostSlotProxy(
            _slot_id=self.slot_id,
            _parent_state_mgr=parent,
            _render_context_state_mgr=render_context,
        )

    def queue_slot_call_invalidation(self) -> None:
        self._proxy._render_context_state_mgr.queue_invalidation_from(self._proxy, include_source=False)

    def mark_slot_call_refresh_only(self) -> None:
        self.queue_slot_call_invalidation()

    def publish_slot_call_mount_advertisement(
        self,
        request: PyrolyzeMountAdvertisementRequest,
    ) -> PyrolyzeMountAdvertisement:
        return self._proxy._render_context_state_mgr.publish_mount_advertisement(self._proxy, request)


def _dirty_state_truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, tuple):
        return any(_dirty_state_truthy(item) for item in value)
    return bool(value)


def _unwrap(value: _SlotCallResult | Any) -> tuple[Any, bool]:
    if isinstance(value, _SlotCallResult):
        return value.value, _dirty_state_truthy(value.dirty)
    return value, False


def _project_dirty_state(dirty: bool, result_shape: object | None) -> Any:
    if result_shape is None:
        return dirty
    if isinstance(result_shape, tuple):
        return tuple(_project_dirty_state(dirty, item) for item in result_shape)
    return dirty


@dataclass(frozen=True, slots=True)
class _RuntimeCallSite:
    slot_id: SlotId
    parent: Any


def _slot_site_path(node: object) -> SlotIdPath:
    slot_id = getattr(node, "slot_id", None)
    if not isinstance(slot_id, SlotId):
        return SlotIdPath.empty()
    parent = getattr(node, "parent", None)
    if isinstance(parent, PUBLIC_CONTEXTS.context_base):
        parent_path = _native_emission_slot_identity(parent)
        if parent_path is not None:
            return parent_path.child(slot_id)
    return SlotIdPath((slot_id,))


def _resolve_runtime_site_call(
    node: object,
    func: Any,
    args: tuple[Any, ...],
    kwargs: dict[str, Any],
) -> tuple[Any | None, tuple[Any, ...], dict[str, Any], tuple[RuntimeSiteMetadata[Any], ...]]:
    raw_func, _ = _unwrap(func)
    raw_args = tuple(_unwrap(arg)[0] for arg in args)
    raw_kwargs = {key: _unwrap(value)[0] for key, value in kwargs.items()}
    resolved = resolve_runtime_pyro_call(
        raw_func,
        raw_args,
        raw_kwargs,
        slot_path=_slot_site_path(node),
    )
    return resolved.func, tuple(resolved.args), dict(resolved.kwargs), tuple(resolved.metadata)


def _unwrap_native_value(value: Any) -> Any:
    if isinstance(value, _SlotCallResult):
        return _unwrap_native_value(value.value)
    if isinstance(value, dict):
        return {key: _unwrap_native_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_unwrap_native_value(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_unwrap_native_value(item) for item in value)
    return value


_NATIVE_CONTEXT_ANNOTATIONS = {
    "ContextBase",
    "ContainerSlotContext",
    "LeafSlotContext",
    "RenderContext",
}


def _plain_first_parameter(func: Callable[..., Any]) -> tuple[str, object] | None:
    """Read the current first annotation for ordinary Python callables."""
    bound = type(func) is MethodType
    function = func.__func__ if bound else func
    if type(function) is not FunctionType:
        return None
    metadata = function.__dict__
    if "__signature__" in metadata or "__wrapped__" in metadata or "__text_signature__" in metadata:
        return None
    code = function.__code__
    first_index = int(bound)
    if code.co_argcount <= first_index:
        return None
    name = code.co_varnames[first_index]
    if not name.isidentifier():
        return None
    annotations = function.__annotations__
    if type(annotations) is not dict:
        return None
    annotation = annotations.get(name, inspect.Parameter.empty)
    if type(annotation) is str or annotation is inspect.Parameter.empty:
        return name, annotation
    return None


def _native_context_param_name(func: Callable[..., Any]) -> str | None:
    try:
        first = _plain_first_parameter(func)
        if first is None:
            parameter = next(iter(inspect.signature(func).parameters.values()), None)
            if parameter is None:
                return None
            first = parameter.name, parameter.annotation
    except (TypeError, ValueError):
        return None
    name, annotation = first
    annotation_name = getattr(annotation, "__forward_arg__", annotation)
    if annotation_name in _NATIVE_CONTEXT_ANNOTATIONS:
        return name
    if isinstance(annotation, type) and getattr(annotation, "__name__", None) in _NATIVE_CONTEXT_ANNOTATIONS:
        return name
    return None


def _container_runtime_context_param_name(func: Callable[..., Any]) -> str | None:
    return runtime_context_param_name(
        func,
        cache_attr_name="_pyrolyze_container_runtime_ctx_param",
        runtime_context_annotation=ContainerCallRuntimeContext,
    )


_BOUND_METHOD_SELF_MISSING = sentinel("_BOUND_METHOD_SELF_MISSING")


def _component_call_key(component: object) -> tuple[object, object]:
    underlying = getattr(component, "__func__", None)
    if underlying is not None:
        metadata = getattr(underlying, "_pyrolyze_meta", None)
        if metadata is not None:
            bound_self = getattr(component, "__self__", _BOUND_METHOD_SELF_MISSING)
            return metadata, bound_self

    metadata = getattr(component, "_pyrolyze_meta", None)
    if metadata is not None:
        return metadata, _BOUND_METHOD_SELF_MISSING

    return None, _BOUND_METHOD_SELF_MISSING


def _clean_dirty_state(previous: DirtyStateContext | None) -> DirtyStateContext:
    if previous is None:
        return dirtyof()
    return dirtyof(**{key: False for key in previous.values})


def _resolve_runtime_component_func(runtime_func: object) -> Callable[..., Any] | None:
    if isinstance(runtime_func, (classmethod, staticmethod)):
        candidate = runtime_func.__func__
        return candidate if callable(candidate) else None
    if callable(runtime_func):
        return cast("Callable[..., Any]", runtime_func)
    return None


def _native_emission_slot_identity(context: Any) -> SlotIdPath | None:
    current_slot_id = context.current_slot_id()
    owner_slot_path: list[SlotId] = []
    current: object | None = getattr(context, "render_context", None)
    if current is None:
        current = context
    while current is not None:
        owner_slot = getattr(current, "_owner_slot", None)
        if owner_slot is None:
            break
        slot_id = getattr(owner_slot, "slot_id", None)
        if isinstance(slot_id, SlotId):
            owner_slot_path.append(slot_id)
        current = getattr(owner_slot, "render_context", None)
    if owner_slot_path:
        owner_slot_path.reverse()
        if isinstance(current_slot_id, SlotId):
            owner_slot_path.append(current_slot_id)
        return SlotIdPath(tuple(owner_slot_path))
    if isinstance(current_slot_id, SlotId):
        return SlotIdPath((current_slot_id,))
    return None


def _bind_pending_event_plain_value(owner: Any, value: Any) -> Any:
    if isinstance(value, PendingEventHandlerBinding):
        if hasattr(owner, "materialize_pending_event_handler"):
            return owner.materialize_pending_event_handler(value)
        return owner._materialize_pending_event_handler(value)
    return value


def _resolve_mount_advertisement_owner(parent: Any) -> Any:
    current: Any = parent
    while current is not None:
        context_kind = current.context_kind()
        if context_kind == ContextKind.CONTAINER:
            return current
        if context_kind not in {
            ContextKind.RENDER_ROOT,
            ContextKind.COMPONENT_RENDER,
        }:
            current = current.parent if hasattr(current, "parent") else current._parent_state_mgr
            continue
        return None
    return None


def _finish_context_pass(
    context: Any, *, commit: bool, cause: BaseException | None = None
) -> None:
    if not commit:
        if cause is not None:
            completion = _completion_of(context)
            if completion is not None and completion.active is not None:
                completion.active.fail(cause)
        context.rollback_pass()
        return
    try:
        context.end_pass()
    except BaseException:
        if context.is_scope_active():
            context.rollback_pass()
        raise


class ContainerCallRuntimeContext:
    slot: Any

    def __init__(self, slot: Any) -> None:
        self.slot = slot

    def open_directive(self, *selectors: SlotSelector) -> Any:
        return _DirectiveCallHandle(
            slot=self.slot,
            directive_fn=validate_mount_selectors,
            args=selectors,
            kwargs={},
        )


@dataclass(slots=True)
class _ContainerCallHandle(AbstractContextManager[Any]):
    slot: Any
    container_fn: Callable[..., Any]
    args: tuple[Any, ...]
    kwargs: dict[str, Any]
    _host_context: Any = None
    require_original: Callable[[], None] | None = None

    def __enter__(self) -> Any:
        if self.require_original is not None:
            self.require_original()
        bound_args = tuple(_bind_pending_event_plain_value(self.slot, value) for value in self.args)
        bound_kwargs = {
            key: _bind_pending_event_plain_value(self.slot, value)
            for key, value in self.kwargs.items()
        }
        if self.require_original is not None:
            self.require_original()
        self._host_context = self.container_fn(*bound_args, **bound_kwargs)
        if self.require_original is not None:
            self.require_original()
        host_enter = getattr(self._host_context, "__enter__", None)
        if callable(host_enter):
            host_enter()
        # Host effects are lexical, not transactional. Fence reentry before
        # starting candidate bookkeeping and still unwind an entered host.
        try:
            if self.require_original is not None:
                self.require_original()
            self.slot._begin_scope_pass()
        except BaseException as error:
            host_exit = getattr(self._host_context, "__exit__", None)
            if callable(host_exit):
                host_exit(type(error), error, error.__traceback__)
            raise
        return self.slot

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        suppress = False
        try:
            _finish_context_pass(self.slot, commit=exc_type is None, cause=exc)
        finally:
            host_exit = getattr(self._host_context, "__exit__", None)
            if callable(host_exit):
                suppress = bool(host_exit(exc_type, exc, tb))
        return suppress


@dataclass(slots=True)
class _DirectiveCallHandle(AbstractContextManager[Any]):
    slot: Any
    directive_fn: Callable[..., Any]
    args: tuple[Any, ...]
    kwargs: dict[str, Any]

    def __enter__(self) -> Any:
        self.slot._begin_scope_pass()
        try:
            self.slot.evaluate_directive(self.directive_fn, self.args, self.kwargs)
        except BaseException:
            self.slot._rollback_scope_pass()
            raise
        return self.slot

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        if exc_type is not None:
            _finish_context_pass(self.slot, commit=False)
            return False
        try:
            selectors = self.slot.pending_selectors()
            if (
                len(selectors) == 1
                and getattr(selectors[0], "kind", None) == "no_emit"
                and self.slot.has_pending_emitted_children()
            ):
                raise RuntimeError("mount(no_emit) does not allow emitted children")
            _finish_context_pass(self.slot, commit=True)
        except BaseException:
            if self.slot.is_scope_active():
                _finish_context_pass(self.slot, commit=False)
            raise
        return False


@dataclass(slots=True)
class _MountContainerCallHandle(AbstractContextManager[Any]):
    slot: Any
    container_fn: Callable[..., Any]
    args: tuple[Any, ...]
    kwargs: dict[str, Any]
    context_param: str
    _host_context: Any = None

    def __enter__(self) -> Any:
        bound_args = tuple(_bind_pending_event_plain_value(self.slot, value) for value in self.args)
        bound_kwargs = {
            key: _bind_pending_event_plain_value(self.slot, value)
            for key, value in self.kwargs.items()
        }
        if self.context_param not in bound_kwargs:
            bound_kwargs[self.context_param] = ContainerCallRuntimeContext(self.slot)
        self._host_context = self.container_fn(*bound_args, **bound_kwargs)
        _require_completion(self.slot).require_container_host(self._host_context)
        host_enter = getattr(self._host_context, "__enter__", None)
        if not callable(host_enter):
            raise TypeError("mount() container helpers must return a context manager")
        entered = host_enter()
        if isinstance(entered, PUBLIC_CONTEXTS.directive):
            return entered
        return self.slot

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        host_exit = getattr(self._host_context, "__exit__", None)
        if not callable(host_exit):
            raise RuntimeError("mount() container helper host context is missing __exit__")
        return bool(host_exit(exc_type, exc, tb))


@dataclass(slots=True)
class _AppContextOverrideHandle(AbstractContextManager[Any]):
    slot: Any
    keys: tuple[Any, ...]
    values: tuple[Any, ...]

    def __enter__(self) -> Any:
        self.slot.stage_override(self.keys, self.values)
        self.slot._begin_scope_pass()
        return self.slot

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        _finish_context_pass(self.slot, commit=exc_type is None)
        return False


@dataclass(slots=True)
class _NativeContainerCallHandle(AbstractContextManager[Any]):
    slot: Any
    container_fn: Callable[..., Any]
    args: tuple[Any, ...]
    kwargs: dict[str, Any]
    context_param: str

    def __enter__(self) -> Any:
        self.slot.expects_native_root = True
        self.slot._begin_scope_pass()
        try:
            self.slot._authored_invocation = False
            bound_args = tuple(_bind_pending_event_plain_value(self.slot, value) for value in self.args)
            bound_kwargs = {
                key: _bind_pending_event_plain_value(self.slot, value)
                for key, value in self.kwargs.items()
            }
            _ = self.context_param
            result = self.container_fn(self.slot, *bound_args, **bound_kwargs)
            if result is not None:
                raise TypeError("@pyrolyze functions must return None")
            self.slot.helper_root()
        except BaseException as error:
            _finish_context_pass(self.slot, commit=False, cause=error)
            self.slot.expects_native_root = False
            raise
        return self.slot

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        try:
            _finish_context_pass(self.slot, commit=exc_type is None, cause=exc)
        finally:
            self.slot.expects_native_root = False
        return False


@dataclass(slots=True)
class _PyrolyzeContainerCallHandle(AbstractContextManager[Any]):
    slot: Any
    component_name: str
    authored: bool
    runtime_func: Callable[..., Any]
    bound_receiver: object
    args: tuple[Any, ...]
    kwargs: dict[str, Any]
    dirty_state: DirtyStateContext
    param_names: tuple[str, ...] = ()
    dynamic_param_names: tuple[str, ...] | None = None
    dynamic_args_dirty: tuple[Any, ...] | None = None
    dynamic_kwargs_dirty: dict[str, Any] | None = None
    packed_kwargs: bool = False
    packed_kwarg_param_names: tuple[str, ...] = ()

    def __enter__(self) -> Any:
        self.slot.expects_native_root = True
        self.slot._begin_scope_pass()
        try:
            self.slot._authored_invocation = self.authored
            self.slot._authored_component_name = self.component_name
            dirty_state = self.dirty_state
            effective_param_names = self.dynamic_param_names or self.param_names
            if effective_param_names and not dirty_state.values:
                dirty_state = dirtyof_values(
                    build_function_arg_dirty_map(
                        effective_param_names,
                        self.dynamic_args_dirty or (),
                        self.dynamic_kwargs_dirty or {},
                    )
                )
            bound_args = tuple(_bind_pending_event_plain_value(self.slot, value) for value in self.args)
            bound_kwargs = {
                key: _bind_pending_event_plain_value(self.slot, value)
                for key, value in self.kwargs.items()
            }
            if self.packed_kwargs:
                packed_kwargs = pack_function_args(
                    self.packed_kwarg_param_names,
                    bound_args,
                    bound_kwargs,
                )
                if self.bound_receiver is _BOUND_METHOD_SELF_MISSING:
                    result = self.runtime_func(self.slot, dirty_state, **packed_kwargs)
                else:
                    result = self.runtime_func(self.bound_receiver, self.slot, dirty_state, **packed_kwargs)
            else:
                if self.bound_receiver is _BOUND_METHOD_SELF_MISSING:
                    result = self.runtime_func(self.slot, dirty_state, *bound_args, **bound_kwargs)
                else:
                    result = self.runtime_func(
                        self.bound_receiver,
                        self.slot,
                        dirty_state,
                        *bound_args,
                        **bound_kwargs,
                    )
            if result is not None:
                raise TypeError("@pyrolyze functions must return None")
            if not self.authored or not self.slot.has_app_context(AUTHORED_MOUNT_ENGINE):
                self.slot.helper_root()
        except BaseException:
            self.slot._rollback_scope_pass()
            self.slot.expects_native_root = False
            raise
        return self.slot

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        try:
            _finish_context_pass(self.slot, commit=exc_type is None)
        finally:
            self.slot.expects_native_root = False
        return False


@dataclass(slots=True)
class _PendingBoundaries:
    entries: OrderedDict[int, tuple[Any, tuple[int, ...]]] = field(default_factory=OrderedDict)
    ancestor_counts: dict[int, int] = field(default_factory=dict)
    covered: dict[int, dict[int, Any]] = field(default_factory=dict)

    def __bool__(self) -> bool:
        return bool(self.entries)

    def __iter__(self) -> Iterator[Any]:
        return (boundary for boundary, _ in self.entries.values())

    def add(self, boundary: Any, *, remember_covered: bool = False) -> None:
        key = id(boundary)
        if key in self.entries:
            return
        # A boundary's owning render stays fixed throughout its lifetime.
        parents: list[int] = []
        owner = boundary._owner_slot_state_mgr
        while owner is not None:
            parent = owner._render_context_state_mgr
            parent_id = id(parent)
            if parent_id in self.entries:
                if remember_covered:
                    self._cover(parent_id, boundary)
                return
            parents.append(parent_id)
            owner = parent._owner_slot_state_mgr

        if key in self.ancestor_counts:
            for queued, ancestors in tuple(self.entries.values()):
                if key in ancestors:
                    if remember_covered:
                        self._cover(key, queued)
                    self.discard(queued)
        self.entries[key] = (boundary, tuple(parents))
        for parent_id in parents:
            self.ancestor_counts[parent_id] = self.ancestor_counts.get(parent_id, 0) + 1

    def discard(self, boundary: Any) -> None:
        entry = self.entries.pop(id(boundary), None)
        if entry is not None:
            self._remove_ancestors(entry[1])
        self.covered.pop(id(boundary), None)

    def _cover(self, owner_id: int, boundary: Any) -> None:
        covered = self.covered.setdefault(owner_id, {})
        covered[id(boundary)] = boundary
        covered.update(self.covered.pop(id(boundary), {}))

    def take_covered(self, boundary: Any) -> tuple[Any, ...]:
        return tuple(self.covered.pop(id(boundary), {}).values())

    def pop_next(self) -> Any | None:
        if not self.entries:
            return None
        _, (boundary, ancestors) = self.entries.popitem(last=False)
        self._remove_ancestors(ancestors)
        return boundary

    def _remove_ancestors(self, ancestors: tuple[int, ...]) -> None:
        for key in ancestors:
            remaining = self.ancestor_counts[key] - 1
            if remaining:
                self.ancestor_counts[key] = remaining
            else:
                del self.ancestor_counts[key]


@dataclass(slots=True)
class _InvalidationScheduler:
    _queue: _PendingBoundaries = field(default_factory=_PendingBoundaries)
    _deferred: _PendingBoundaries = field(default_factory=_PendingBoundaries)
    active: list[Any] = field(default_factory=list)
    remember_covered: bool = False

    @property
    def queue(self) -> list[Any]:
        return list(self._queue)

    @property
    def deferred(self) -> list[Any]:
        return list(self._deferred)

    def request(self, boundary: Any) -> None:
        if self._is_blocked_by_active(boundary):
            self._deferred.add(boundary, remember_covered=self.remember_covered)
            return
        self._queue.add(boundary, remember_covered=self.remember_covered)

    def enter_active(self, boundary: Any) -> None:
        self.active.append(boundary)

    def exit_active(self, boundary: Any) -> None:
        if self.active and self.active[-1] is boundary:
            self.active.pop()
        else:
            self.active = [active for active in self.active if active is not boundary]
        self._promote_deferred()

    def pop_next(self) -> Any | None:
        return self._queue.pop_next()

    def take_covered(self, boundary: Any) -> tuple[Any, ...]:
        return self._queue.take_covered(boundary)

    def has_pending_work(self) -> bool:
        return bool(self._queue or self._deferred)

    def remove(self, boundary: Any) -> None:
        self._queue.discard(boundary)
        self._deferred.discard(boundary)
        self.active = [active for active in self.active if active is not boundary]

    def _promote_deferred(self) -> None:
        if self._deferred:
            for boundary in tuple(self._deferred):
                if not self._is_blocked_by_active(boundary):
                    covered = self._deferred.take_covered(boundary)
                    self._deferred.discard(boundary)
                    self._queue.add(boundary, remember_covered=self.remember_covered)
                    for other in covered:
                        self.request(other)

    def _is_blocked_by_active(self, boundary: Any) -> bool:
        return any(active._is_ancestor_boundary_of(boundary) for active in self.active)


def _structured_dirty_projection(
    *,
    previous: Any,
    current: Any,
    initialized: bool,
) -> Any:
    if not initialized:
        return _all_dirty_projection(current)
    if isinstance(current, tuple) and isinstance(previous, tuple) and len(current) == len(previous):
        return tuple(
            _structured_dirty_projection(previous=prev_item, current=current_item, initialized=True)
            for prev_item, current_item in zip(previous, current, strict=False)
        )
    return values_changed(previous, current)


def _all_dirty_projection(value: Any) -> Any:
    if isinstance(value, tuple):
        return tuple(_all_dirty_projection(item) for item in value)
    return True


@dataclass(slots=True)
class _KeyedLoopIterable(Generic[T]):
    owner_state_mgr: Any
    values: tuple[T, ...]
    key_fn: Callable[[T], Any]
    execution: _KeyedLoopExecution
    _execution_scope: _LocalRenderScope | None = field(default=None, init=False, repr=False)

    @contextmanager
    def pass_scope(self) -> Iterator[_KeyedLoopIterable[T]]:
        with self.execution.scope(self.owner_state_mgr) as scope:
            self._execution_scope = scope
            try:
                yield self
            finally:
                self._execution_scope = None

    def __iter__(self) -> Iterator[Any]:
        # Capture at iter(), not first next(): even an unstarted iterator belongs
        # to the execution scope in which it was acquired.
        return self._iterate(self._execution_scope)

    def _iterate(self, scope: _LocalRenderScope | None) -> Iterator[Any]:
        if scope is not None:
            self._require_iteration_scope(scope)
            yield from self._iter_items(scope=scope)
            return
        with self.pass_scope():
            try:
                yield from self._iter_items(scope=self._execution_scope)
            except GeneratorExit:
                # Disposal is not evidence of a failed loop body. Compiled
                # loops report body exceptions through their explicit scope.
                return

    def _require_iteration_scope(self, scope: _LocalRenderScope | None) -> None:
        self.execution.require_active()
        if scope is not None and self._execution_scope is not scope:
            self.execution.completion.reject("original loop execution scope has exited")

    def _iter_items(self, *, scope: _LocalRenderScope | None = None) -> Iterator[Any]:
        seen_keys: set[Any] = set()
        for value in self.values:
            self._require_iteration_scope(scope)
            key = self.key_fn(value)
            self.execution.require_active()
            owner_slot_id = self.owner_state_mgr.current_slot_id()
            duplicate = key in seen_keys
            self.execution.require_active()
            if duplicate:
                raise DuplicateKeyError(f"duplicate key {key!r} for loop slot {owner_slot_id!r}")
            seen_keys.add(key)
            self.execution.require_active()
            item_slot = SlotId(
                module_id=owner_slot_id.module_id,
                slot_index=owner_slot_id.slot_index,
                key_path=(key,),
                line_no=owner_slot_id.line_no,
            )
            item = self.owner_state_mgr.ensure_slot(item_slot, PUBLIC_CONTEXTS.loop_item)
            self.execution.require_active()
            item.update_current(value)
            yield item
            self._require_iteration_scope(scope)
