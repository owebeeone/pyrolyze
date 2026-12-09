"""Direct Mode (non-transactional, fiber-anchored) runtime for PyRolyze.

Executes the SINGLE existing PyRolyze compiler lowering
(``__pyr_<name>(__pyr_ctx, __pyr_dirty_state, *args)``) by implementing the
compiled ``__pyr_ctx`` protocol directly onto lightweight fiber objects backed
by ``MountableEngine.direct_*`` — with zero YIDL lifecycle or transaction
wrappers.

Preserves all Revision 5/6 safety & semantic guarantees:
- Single unified compiler lowering & single ``.pyrolyze.pyc`` cache
- Exact statement-level dirty skipping, ``@pyrolyze_slotted`` memoization, and
  stable ``event_handler_binding`` callback identity for unchanged inline lambdas
- Compiler-assigned ``(slot_id, key_path)`` hook identity (supports conditional
  hooks, ``keyed(...)`` loops, and custom hooks forwarding ``SlotRuntimeContext``)
- ``_ContextProvider`` subscriber propagation across skipped intermediate components
- Pre-mutation component-body error isolation on update (old UI stays live and
  recovers on the next update)
- Fenced external-store subscription delivery on surviving fibers
- Single-active-operation flush serialization & deferred teardown on ``close()``
- Adapter-owned native creation, prop patching, remount propagation,
  ``on_root_replaced`` root presentation, and single-owner teardown.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import inspect
from threading import get_ident
from typing import Any, Callable, Iterable, Mapping

from pyrolyze.api import (
    MISSING,
    ComponentMetadata,
    PyrolyzeMountAdvertisement,
    PyrolyzeMountAdvertisementRequest,
    SlotSelector,
    UIElement,
    mount as _mount_fn,
    validate_mount_selectors,
)
from pyrolyze.backends.lazy_library import DirectWidgetDescriptor
from pyrolyze.backends.mountable_engine import MountableEngine, MountedMountableNode
from pyrolyze.runtime._equality import values_changed, values_equal
from pyrolyze.runtime.app_context import AppContextKey, AppContextStore
from pyrolyze.runtime.context import (
    DuplicateKeyError,
    ExternalStoreRef,
    SlotRuntimeContext,
    UseEffectRequest,
    dirtyof,
)
from pyrolyze.runtime.context_state_lcm._support import (
    build_function_arg_dirty_map,
    dirtyof_values,
    pack_function_args,
)
from pyrolyze.runtime.slot_call_core import runtime_context_param_name
from pyrolyze.runtime.slot_expr import Args, LiteralFunctionProvider

_CTX_PARAM_CACHE_ATTR = "_pyrolyze_direct_ctx_param"
_CLEAN_DIRTY_CACHE_ATTR = "_pyrolyze_direct_clean_dirty_state"
_BUILTIN_USE_STATE: Any = None
_EMPTY_DIRTY_STATE = dirtyof()


def _clean_dirty_state_for_fiber(fiber: _ComponentFiber) -> Any:
    fn = fiber.meta._func
    cached = getattr(fn, _CLEAN_DIRTY_CACHE_ATTR, None)
    if cached is not None:
        return cached
    skip = 3 if fiber.is_classmethod_owner is not None else 2
    params = list(inspect.signature(fn).parameters.values())[skip:]
    names = {p.name: False for p in params if p.name}
    if fiber.meta.param_names:
        for name in fiber.meta.param_names:
            names[name] = False
    clean = dirtyof_values(names) if names else _EMPTY_DIRTY_STATE
    setattr(fn, _CLEAN_DIRTY_CACHE_ATTR, clean)
    return clean


def _merge_dirty_states(prev: Any, cur: Any) -> Any:
    if prev is None:
        return cur
    pv = getattr(prev, "values", None)
    cv = getattr(cur, "values", None)
    if not isinstance(pv, dict) or not isinstance(cv, dict) or not pv or not cv:
        return _EMPTY_DIRTY_STATE
    return dirtyof_values({k: (pv.get(k, True) or cv.get(k, True)) for k in (pv.keys() | cv.keys())})

KeyPath = tuple[tuple[Any, Any], ...]
SlotKey = tuple[Any, KeyPath]


def _get_builtin_use_state() -> Any:
    global _BUILTIN_USE_STATE
    if _BUILTIN_USE_STATE is None:
        from pyrolyze.hooks import use_state

        _BUILTIN_USE_STATE = use_state
    return _BUILTIN_USE_STATE


class _NoopCM:
    __slots__ = ()

    def __enter__(self) -> None:
        return None

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        return None


_NOOP_CM = _NoopCM()


# ---------------------------------------------------------------------------
# Hooks, Providers, Subscriptions & Resource Accounting
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class _StateHook:
    slot_key: SlotKey
    value: Any
    fiber: _ComponentFiber
    runtime: DirectRenderContext
    setter: Callable[[Any], None] = field(init=False)

    def __post_init__(self) -> None:
        def _set(next_value: Any) -> None:
            if self.runtime._closed or self.fiber.unmounted:
                return
            if self.runtime.post_if_off_render_thread(lambda: _set(next_value)):
                return
            resolved = next_value(self.value) if callable(next_value) else next_value
            if values_changed(self.value, resolved):
                self.value = resolved
                self.fiber.dirty_slots.add(self.slot_key)
                self.runtime._schedule_dirty(self.fiber)

        self.setter = _set


@dataclass(slots=True)
class _SubscriptionHook:
    slot_key: SlotKey
    identity: Any
    get: Callable[[], Any]
    unsubscribe: Callable[[], None]
    last_value: Any
    read_providers: frozenset[_ContextProvider] = frozenset()
    active: bool = True

    def deactivate_and_unsubscribe(self) -> None:
        if not self.active:
            return
        self.active = False
        self.unsubscribe()


@dataclass(slots=True)
class _CachedCallHook:
    last_value: Any


@dataclass(slots=True)
class _EffectEntry:
    effect_fn: Callable[[], Callable[[], None] | None]
    deps: tuple[Any, ...] | None
    cleanup: Callable[[], None] | None = None
    needs_run: bool = True


@dataclass(slots=True, eq=False)
class _ContextProvider:
    key: AppContextKey[Any]
    value: Any
    subscribers: set[_ComponentFiber] = field(default_factory=set)
    active: bool = True


@dataclass(slots=True)
class _AttemptResourceLog:
    """Tracks every native node and subscription acquired during one attempt."""

    acquired_nodes: list[MountedMountableNode] = field(default_factory=list)
    acquired_subscriptions: list[_SubscriptionHook] = field(default_factory=list)
    committed_nodes: set[int] = field(default_factory=set)
    committed_subscriptions: set[int] = field(default_factory=set)

    def record_node(self, node: MountedMountableNode) -> None:
        self.acquired_nodes.append(node)

    def mark_node_installed(self, node: MountedMountableNode) -> None:
        self.committed_nodes.add(id(node))

    def record_subscription(self, entry: _SubscriptionHook) -> None:
        self.acquired_subscriptions.append(entry)

    def mark_subscription_committed(self, entry: _SubscriptionHook) -> None:
        self.committed_subscriptions.add(id(entry))

    def rollback_uncommitted(self, engine: MountableEngine) -> None:
        for entry in reversed(self.acquired_subscriptions):
            if id(entry) not in self.committed_subscriptions:
                try:
                    entry.deactivate_and_unsubscribe()
                except Exception:
                    pass
        for node in reversed(self.acquired_nodes):
            if id(node) not in self.committed_nodes:
                try:
                    engine.unmount(node)
                except Exception:
                    pass
        self.acquired_subscriptions.clear()
        self.acquired_nodes.clear()


# ---------------------------------------------------------------------------
# Emission & Fiber Nodes
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class _NativeEmit:
    slot_id: Any
    key_path: KeyPath
    kind: str
    props: dict[str, Any]
    children: list[_EmitItem]
    mount_selectors: tuple[SlotSelector, ...] | None
    call_site_id: int | str | None = None


@dataclass(slots=True)
class _ComponentEmit:
    slot_id: Any
    key_path: KeyPath
    meta: ComponentMetadata[Any]
    args: tuple[Any, ...]
    kwargs: dict[str, Any]
    dirty_state: Any
    mount_selectors: tuple[SlotSelector, ...] | None
    providers: dict[AppContextKey[Any], _ContextProvider]
    is_classmethod_owner: Any = None
    slot_children: list[_EmitItem] | None = None


@dataclass(slots=True)
class _GroupEmit:
    """Transparent structural slot (``mount(...)``, ``app_context_override``, ``keyed_loop``)."""

    slot_id: Any
    key_path: KeyPath
    children: list[_EmitItem]
    mount_selectors: tuple[SlotSelector, ...] | None = None


@dataclass(slots=True)
class _MountAdvertEmit:
    slot_id: Any
    key_path: KeyPath
    advertisement: PyrolyzeMountAdvertisement


@dataclass(slots=True)
class _RetainEmit:
    slot_id: Any
    key_path: KeyPath


_EmitItem = _NativeEmit | _ComponentEmit | _GroupEmit | _MountAdvertEmit | _RetainEmit


@dataclass(slots=True, eq=False)
class _NativeFiber:
    slot_id: Any
    key_path: KeyPath
    kind: str
    mounted: MountedMountableNode
    mount_selectors: tuple[SlotSelector, ...] | None
    parent_native: _NativeFiber | None
    child_fibers: list[_ChildFiber] = field(default_factory=list)
    child_by_key: dict[tuple[Any, KeyPath], _ChildFiber] = field(default_factory=dict)
    full_path: tuple[Any, ...] = ()
    has_value_props: bool = False
    subtree_has_value_props: bool = False


@dataclass(slots=True, eq=False)
class _GroupFiber:
    slot_id: Any
    key_path: KeyPath
    mount_selectors: tuple[SlotSelector, ...] | None
    parent_native: _NativeFiber | None
    depth: int
    child_fibers: list[_ChildFiber] = field(default_factory=list)
    child_by_key: dict[tuple[Any, KeyPath], _ChildFiber] = field(default_factory=dict)
    full_path: tuple[Any, ...] = ()
    subtree_has_value_props: bool = False


@dataclass(slots=True, eq=False)
class _AdvertFiber:
    slot_id: Any
    key_path: KeyPath
    advertisement: PyrolyzeMountAdvertisement


@dataclass(slots=True, eq=False)
class _ComponentFiber:
    slot_id: Any
    key_path: KeyPath
    meta: ComponentMetadata[Any]
    args: tuple[Any, ...]
    kwargs: dict[str, Any]
    depth: int
    mount_selectors: tuple[SlotSelector, ...] | None
    providers: dict[AppContextKey[Any], _ContextProvider]
    parent_native: _NativeFiber | None
    is_classmethod_owner: Any = None
    hooks: dict[SlotKey, Any] = field(default_factory=dict)
    slot_locals: dict[SlotKey, dict[str, Any]] = field(default_factory=dict)
    effects: dict[SlotKey, _EffectEntry] = field(default_factory=dict)
    event_handlers: dict[SlotKey, Callable[..., Any]] = field(default_factory=dict)
    context_providers: dict[tuple[Any, KeyPath, AppContextKey[Any]], _ContextProvider] = field(
        default_factory=dict
    )
    subscribed_providers: set[_ContextProvider] = field(default_factory=set)
    dirty_slots: set[SlotKey] = field(default_factory=set)
    pending_dirty_state: Any = None
    hook_enclosing_slots: dict[SlotKey, tuple[Any, ...]] = field(default_factory=dict)
    keyed_prev_values: dict[SlotKey, dict[Any, Any]] = field(default_factory=dict)
    child_fibers: list[_ChildFiber] = field(default_factory=list)
    child_by_key: dict[tuple[Any, KeyPath], _ChildFiber] = field(default_factory=dict)
    full_path: tuple[Any, ...] = ()
    subtree_has_value_props: bool = False
    dirty: bool = True
    unmounted: bool = False


_ChildFiber = _ComponentFiber | _NativeFiber | _GroupFiber | _AdvertFiber
_OwnerFiber = _ComponentFiber | _NativeFiber | _GroupFiber


# ---------------------------------------------------------------------------
# Per-render Staging Frame & SlotRuntimeContext Adapter
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class _RenderAttemptFrame:
    """Per-body staged mutations (committed only if the component body returns cleanly)."""

    runtime: DirectRenderContext
    fiber: _ComponentFiber
    attempt: _AttemptResourceLog
    dirty_enclosing_slots: frozenset[Any] = frozenset()
    staged_hooks: dict[SlotKey, Any] | None = None
    staged_hook_enclosing: dict[SlotKey, tuple[Any, ...]] | None = None
    staged_slot_locals: dict[SlotKey, dict[str, Any]] | None = None
    staged_effects: dict[SlotKey, _EffectEntry] | None = None
    staged_event_handlers: dict[SlotKey, Callable[..., Any]] | None = None
    staged_providers: dict[tuple[Any, KeyPath, AppContextKey[Any]], _ContextProvider] | None = None
    staged_provider_updates: list[tuple[_ContextProvider, Any]] | None = None
    staged_keyed_prev_values: dict[SlotKey, dict[Any, Any]] | None = None
    tentative_subscriptions: list[_SubscriptionHook] | None = None
    replaced_subscriptions: list[_SubscriptionHook] | None = None
    visited_hook_keys: set[SlotKey] | None = None
    visited_slot_local_keys: set[SlotKey] | None = None
    visited_effect_keys: set[SlotKey] | None = None
    visited_event_handler_keys: set[SlotKey] | None = None
    visited_provider_keys: set[tuple[Any, KeyPath, AppContextKey[Any]]] | None = None
    read_providers: set[_ContextProvider] | None = None
    committed: bool = False

    def stage_hook(self, key: SlotKey, value: Any) -> None:
        if self.staged_hooks is None:
            self.staged_hooks = {key: value}
        else:
            self.staged_hooks[key] = value

    def visit_hook(self, key: SlotKey) -> None:
        if self.visited_hook_keys is None:
            self.visited_hook_keys = {key}
        else:
            self.visited_hook_keys.add(key)

    def add_read_provider(self, prov: _ContextProvider) -> None:
        if self.read_providers is None:
            self.read_providers = {prov}
        else:
            self.read_providers.add(prov)

    def get_slot_locals_for_read(self, slot_key: SlotKey) -> dict[str, Any]:
        if self.staged_slot_locals is not None:
            staged = self.staged_slot_locals.get(slot_key)
            if staged is not None:
                return staged
        existing = self.fiber.slot_locals.get(slot_key)
        copy_map = dict(existing) if existing is not None else {}
        if self.staged_slot_locals is None:
            self.staged_slot_locals = {slot_key: copy_map}
        else:
            self.staged_slot_locals[slot_key] = copy_map
        return copy_map


class _DirectSlotProxy:
    __slots__ = ("slot_id", "_runtime_locals", "invoke_dirty")

    def __init__(self, slot_id: Any, locals_map: dict[str, Any] | None) -> None:
        self.slot_id = slot_id
        self._runtime_locals = locals_map
        self.invoke_dirty = False


class _DirectSlotContext:
    """Lightweight ``SlotRuntimeContext`` injected into hooks/helpers."""

    __slots__ = ("_frame", "_scope", "_slot_key", "_fiber", "_runtime", "slot")

    def __init__(self, frame: _RenderAttemptFrame, scope: _DirectScopeCtx, slot_key: SlotKey) -> None:
        self._frame = frame
        self._scope = scope
        self._slot_key = slot_key
        self._fiber = frame.fiber
        self._runtime = frame.runtime
        self.slot = _DirectSlotProxy(slot_id=slot_key, locals_map=None)

    def _ensure_staged_locals(self) -> dict[str, Any]:
        staged = self.slot._runtime_locals
        if staged is None:
            if self._frame.visited_slot_local_keys is None:
                self._frame.visited_slot_local_keys = {self._slot_key}
            else:
                self._frame.visited_slot_local_keys.add(self._slot_key)
            staged = self._frame.get_slot_locals_for_read(self._slot_key)
            self.slot._runtime_locals = staged
        return staged

    def _live_locals(self) -> dict[str, Any]:
        if not self._frame.committed:
            return self._ensure_staged_locals()
        live = self._fiber.slot_locals.get(self._slot_key)
        if live is not None:
            return live
        return self._ensure_staged_locals()

    def get_or_init_local(self, key: str, factory: Callable[[], Any]) -> Any:
        locals_map = self._live_locals()
        if key not in locals_map:
            locals_map[key] = factory()
        return locals_map[key]

    def get_local(self, key: str, default: object | None = None) -> object | None:
        return self._live_locals().get(key, default)

    def set_local(self, key: str, value: object) -> None:
        self._live_locals()[key] = value

    def invalidate(self) -> None:
        if self._runtime._closed or self._fiber.unmounted:
            return
        if self._runtime.post_if_off_render_thread(self.invalidate):
            return
        self._fiber.dirty_slots.add(self._slot_key)
        self._runtime._schedule_dirty(self._fiber)

    def stable_local_id(self, key: str) -> tuple[Any, str]:
        return (self._slot_key, key)

    def get_app_context(self, key: AppContextKey[Any]) -> Any:
        return self._runtime.app_context_store.get(key)

    def has_app_context(self, key: AppContextKey[Any]) -> bool:
        return self._runtime.app_context_store.has(key)

    def get_authored_app_context(self, key: AppContextKey[Any]) -> Any:
        provider = self._scope.providers.get(key)
        if provider is None:
            raise LookupError(f"no authored app context for key {key.debug_name!r}")
        self._frame.add_read_provider(provider)
        return provider.value

    def has_authored_app_context(self, key: AppContextKey[Any]) -> bool:
        provider = self._scope.providers.get(key)
        if provider is not None:
            self._frame.add_read_provider(provider)
            return True
        return False

    def authored_app_context_ref(self, key: AppContextKey[Any]) -> ExternalStoreRef[Any]:
        provider = self._scope.providers.get(key)
        if provider is None:
            raise LookupError(f"no authored app context for key {key.debug_name!r}")
        self._frame.add_read_provider(provider)
        # Provider subscriber invalidation already marks this fiber dirty on value change.
        return ExternalStoreRef(
            identity=provider,
            subscribe=lambda _listener: (lambda: None),
            get=lambda: provider.value,
        )

    def current_slot_id(self) -> Any:
        return self._slot_key


# ---------------------------------------------------------------------------
# Direct __pyr_ctx Protocol (Matches Existing Lowering Verbatim)
# ---------------------------------------------------------------------------


def _build_sparse_widget_props(
    desc: DirectWidgetDescriptor,
    args: tuple[Any, ...],
    kwargs: dict[str, Any],
) -> dict[str, Any]:
    if not args:
        return {k: v for k, v in kwargs.items() if v is not MISSING}
    props = {k: v for k, v in kwargs.items() if v is not MISSING}
    for name, val in zip(desc.pos_param_names, args):
        if val is not MISSING:
            props[name] = val
    return props


def _args_any_dirty(dirt_args: Args[Any]) -> bool:
    for v in dirt_args.args:
        if v:
            return True
    for v in dirt_args.kwds.values():
        if v:
            return True
    return False


class _DirectSlotCallHandle:
    __slots__ = ("_value", "_dirty")

    def __init__(self, value: Any, dirty: bool) -> None:
        self._value = value
        self._dirty = dirty

    def eval(self) -> Any:
        return self._value

    def dirty(self) -> bool:
        return self._dirty


class _DirectSlotExpr:
    """Lightweight fluent builder matching the existing lowering's ``slot_expr``."""

    __slots__ = (
        "_scope",
        "_eval_fn",
        "_dirty_fn",
        "_dm",
        "_single_var",
        "_single_handle",
        "_handles",
    )

    def __init__(
        self,
        scope: _DirectScopeCtx,
        eval_fn: Callable[..., Any],
        dirty_fn: Callable[..., Any],
    ) -> None:
        self._scope = scope
        self._eval_fn = eval_fn
        self._dirty_fn = dirty_fn
        self._dm: Any = None
        self._single_var: str | None = None
        self._single_handle: _DirectSlotCallHandle | None = None
        self._handles: dict[str, _DirectSlotCallHandle] | None = None

    def _invoke_provider_builder(
        self,
        builder: Callable[..., Any],
        _label: str,
        *,
        callable_only: bool = False,
    ) -> Any:
        del callable_only
        if self._handles is not None:
            return builder(**self._handles)
        if self._single_handle is not None:
            return builder(**{self._single_var or "__pyr_v1__": self._single_handle})
        return builder()

    def slot_call(
        self,
        var_name: str,
        provider: Any,
        params_fn: Callable[[], Args[Any]],
        params_dirt_fn: Callable[[], Args[Any]],
        *,
        slot_id: Any,
    ) -> _DirectSlotExpr:
        scope = self._scope
        frame = scope.frame
        fiber = frame.fiber
        runtime = frame.runtime
        slot_key: SlotKey = (slot_id, scope.key_path)
        frame.visit_hook(slot_key)
        if scope.enclosing_slots:
            if frame.staged_hook_enclosing is None:
                frame.staged_hook_enclosing = {slot_key: scope.enclosing_slots}
            else:
                frame.staged_hook_enclosing[slot_key] = scope.enclosing_slots

        if isinstance(provider, LiteralFunctionProvider):
            callee = provider.func
            fn_dirty = False
        else:
            callee = provider.get_func(self)
            fn_dirty = bool(provider.get_dirty(self))

        existing = None if frame.staged_hooks is None else frame.staged_hooks.get(slot_key)
        if existing is None:
            existing = fiber.hooks.get(slot_key)

        # Fast path 1: built-in use_state(initial)
        if callee is _get_builtin_use_state():
            if isinstance(existing, _StateHook):
                is_dirty = slot_key in fiber.dirty_slots
                handle = _DirectSlotCallHandle((existing.value, existing.setter), is_dirty)
            else:
                params = params_fn()
                if params.kwds or len(params.args) != 1:
                    # Fallback to general SlotRuntimeContext injection for non-standard kwargs.
                    handle = self._eval_general_slot_call(
                        callee, slot_key, params, existing, fn_dirty=True, params_dirty=True
                    )
                else:
                    hook = _StateHook(
                        slot_key=slot_key,
                        value=params.args[0],
                        fiber=fiber,
                        runtime=runtime,
                    )
                    frame.stage_hook(slot_key, hook)
                    handle = _DirectSlotCallHandle((hook.value, hook.setter), True)
        # Fast path 2: retained ExternalStoreRef subscription (e.g., use_grip) when params didn't change
        elif (
            isinstance(existing, _SubscriptionHook)
            and existing.active
            and not fn_dirty
            and not _args_any_dirty(params_dirt_fn())
            and ("_provider_dirty",) not in fiber.dirty_slots
        ):
            if existing.read_providers:
                if frame.read_providers is None:
                    frame.read_providers = set(existing.read_providers)
                else:
                    frame.read_providers.update(existing.read_providers)
            if slot_key in fiber.dirty_slots:
                new_val = existing.get()
                is_dirty = values_changed(existing.last_value, new_val)
                existing.last_value = new_val
                handle = _DirectSlotCallHandle(new_val, is_dirty)
            else:
                handle = _DirectSlotCallHandle(existing.last_value, False)
        else:
            params_dirty = fn_dirty or _args_any_dirty(params_dirt_fn())
            if (
                isinstance(existing, _CachedCallHook)
                and not params_dirty
                and slot_key not in fiber.dirty_slots
                and slot_key not in fiber.slot_locals
                and slot_key not in fiber.effects
            ):
                handle = _DirectSlotCallHandle(existing.last_value, False)
            else:
                params = params_fn()
                handle = self._eval_general_slot_call(
                    callee, slot_key, params, existing, fn_dirty=fn_dirty, params_dirty=params_dirty
                )

        if self._single_handle is None and self._handles is None:
            self._single_var = var_name
            self._single_handle = handle
        else:
            if self._handles is None:
                assert self._single_var is not None and self._single_handle is not None
                self._handles = {self._single_var: self._single_handle}
                self._single_var = None
                self._single_handle = None
            self._handles[var_name] = handle
        return self

    def _eval_general_slot_call(
        self,
        callee: Any,
        slot_key: SlotKey,
        params: Args[Any],
        existing: Any,
        *,
        fn_dirty: bool,
        params_dirty: bool,
    ) -> _DirectSlotCallHandle:
        del fn_dirty, params_dirty
        scope = self._scope
        frame = scope.frame
        fiber = frame.fiber
        runtime = frame.runtime

        before_providers = set(frame.read_providers) if frame.read_providers else None
        param_name = runtime_context_param_name(
            callee,
            cache_attr_name=_CTX_PARAM_CACHE_ATTR,
            runtime_context_annotation=SlotRuntimeContext,
        )
        if param_name is not None and param_name not in params.kwds:
            kwds = dict(params.kwds)
            kwds[param_name] = _DirectSlotContext(frame, scope, slot_key)
            result = callee(*params.args, **kwds)
        else:
            result = callee(*params.args, **params.kwds)
        if frame.read_providers:
            call_read_providers = (
                frozenset(frame.read_providers - before_providers)
                if before_providers is not None
                else frozenset(frame.read_providers)
            )
        else:
            call_read_providers = frozenset()

        if isinstance(result, ExternalStoreRef):
            if (
                isinstance(existing, _SubscriptionHook)
                and existing.identity is result.identity
                and existing.active
            ):
                new_val = result.get()
                is_dirty = values_changed(existing.last_value, new_val)
                existing.last_value = new_val
                if call_read_providers:
                    existing.read_providers = call_read_providers
                return _DirectSlotCallHandle(new_val, is_dirty)

            def on_change() -> None:
                if runtime._closed or fiber.unmounted or not entry.active:
                    return
                if runtime.post_if_off_render_thread(on_change):
                    return
                if runtime._closed or fiber.unmounted or not entry.active:
                    return
                if fiber.hooks.get(slot_key) is not entry:
                    return
                fiber.dirty_slots.add(slot_key)
                runtime._schedule_dirty(fiber)

            cur_val = result.get()
            entry = _SubscriptionHook(
                slot_key=slot_key,
                identity=result.identity,
                get=result.get,
                unsubscribe=lambda: None,
                last_value=cur_val,
                read_providers=call_read_providers,
                active=True,
            )
            entry.unsubscribe = result.subscribe(on_change)
            if frame.tentative_subscriptions is None:
                frame.tentative_subscriptions = [entry]
            else:
                frame.tentative_subscriptions.append(entry)
            frame.attempt.record_subscription(entry)
            if isinstance(existing, _SubscriptionHook) and existing.active:
                if frame.replaced_subscriptions is None:
                    frame.replaced_subscriptions = [existing]
                else:
                    frame.replaced_subscriptions.append(existing)
            frame.stage_hook(slot_key, entry)
            return _DirectSlotCallHandle(cur_val, True)

        if isinstance(result, UseEffectRequest):
            if frame.visited_effect_keys is None:
                frame.visited_effect_keys = {slot_key}
            else:
                frame.visited_effect_keys.add(slot_key)
            old_eff = fiber.effects.get(slot_key)
            if old_eff is None:
                eff_entry = _EffectEntry(
                    effect_fn=result.effect_fn, deps=result.deps, cleanup=None, needs_run=True
                )
            else:
                needs_run = (
                    result.deps is None
                    or old_eff.deps is None
                    or values_changed(old_eff.deps, result.deps)
                )
                eff_entry = _EffectEntry(
                    effect_fn=result.effect_fn,
                    deps=result.deps,
                    cleanup=old_eff.cleanup,
                    needs_run=needs_run,
                )
            if frame.staged_effects is None:
                frame.staged_effects = {slot_key: eff_entry}
            else:
                frame.staged_effects[slot_key] = eff_entry
            return _DirectSlotCallHandle(None, False)

        if isinstance(result, PyrolyzeMountAdvertisementRequest):
            advert = PyrolyzeMountAdvertisement(
                key=result.key,
                selectors=result.selectors,
                default=result.default,
                source_slot_id=slot_key,
            )
            scope.emit_target.append(
                _MountAdvertEmit(slot_id=slot_key[0], key_path=scope.key_path, advertisement=advert)
            )
            return _DirectSlotCallHandle(advert, True)

        is_dirty = (
            not isinstance(existing, _CachedCallHook)
            or values_changed(existing.last_value, result)
            or slot_key in fiber.dirty_slots
        )
        frame.stage_hook(slot_key, _CachedCallHook(last_value=result))
        return _DirectSlotCallHandle(result, is_dirty)

    def apply_dirt_sink(self, dm: Any) -> _DirectSlotExpr:
        self._dm = dm
        return self

    def evaluate(self, *target_names: str) -> Any:
        if self._single_handle is not None:
            val = self._eval_fn(self._single_handle)
            is_dirty = bool(self._dirty_fn(self._single_handle))
        elif self._handles is not None:
            val = self._eval_fn(**self._handles)
            is_dirty = bool(self._dirty_fn(**self._handles))
        else:
            val = self._eval_fn()
            is_dirty = bool(self._dirty_fn())
        if self._dm is not None and target_names:
            bind = self._dm.bind
            for name in target_names:
                setattr(bind, name, is_dirty)
        return val


class _DirectScopeCtx:
    """Implements the compiled ``__pyr_ctx`` interface onto a ``_RenderAttemptFrame``."""

    __slots__ = (
        "frame",
        "emit_target",
        "key_path",
        "mount_selectors",
        "providers",
        "existing_owner",
        "depth",
        "enclosing_slots",
    )

    def __init__(
        self,
        frame: _RenderAttemptFrame,
        emit_target: list[_EmitItem],
        key_path: KeyPath,
        mount_selectors: tuple[SlotSelector, ...] | None,
        providers: dict[AppContextKey[Any], _ContextProvider],
        existing_owner: _OwnerFiber | None,
        depth: int,
        enclosing_slots: tuple[Any, ...] = (),
    ) -> None:
        self.frame = frame
        self.emit_target = emit_target
        self.key_path = key_path
        self.mount_selectors = mount_selectors
        self.providers = providers
        self.existing_owner = existing_owner
        self.depth = depth
        self.enclosing_slots = enclosing_slots

    def _mark_body_entered(self) -> None:
        pass

    def pass_scope(self) -> Any:
        return _NOOP_CM

    def slot_expr(
        self,
        expr_slot_id: Any,
        eval_fn: Callable[..., Any],
        dirty_fn: Callable[..., Any],
    ) -> _DirectSlotExpr:
        del expr_slot_id
        self._mark_body_entered()
        return _DirectSlotExpr(self, eval_fn, dirty_fn)

    def slot_needs_execution(self, slot_id: Any) -> bool:
        self._mark_body_entered()
        if slot_id in self.frame.dirty_enclosing_slots:
            return True
        if self.existing_owner is None:
            return True
        ch = self.existing_owner.child_by_key.get((slot_id, self.key_path))
        if ch is None:
            return True
        if isinstance(ch, _ComponentFiber):
            return ch.dirty
        return False

    def retain_slot(self, slot_id: Any) -> None:
        self._mark_body_entered()
        self.emit_target.append(_RetainEmit(slot_id=slot_id, key_path=self.key_path))

    def event_handler_binding(
        self,
        slot_id: Any,
        *,
        dirty: bool,
        callback: Callable[..., Any],
    ) -> Callable[..., Any]:
        self._mark_body_entered()
        frame = self.frame
        slot_key: SlotKey = (slot_id, self.key_path)
        if frame.visited_event_handler_keys is None:
            frame.visited_event_handler_keys = {slot_key}
        else:
            frame.visited_event_handler_keys.add(slot_key)
        existing = None if frame.staged_event_handlers is None else frame.staged_event_handlers.get(slot_key)
        if existing is None:
            existing = frame.fiber.event_handlers.get(slot_key)
        if existing is not None and not dirty:
            return existing
        if frame.staged_event_handlers is None:
            frame.staged_event_handlers = {slot_key: callback}
        else:
            frame.staged_event_handlers[slot_key] = callback
        return callback

    def call_native(
        self,
        factory: Callable[..., Any],
        *args: Any,
        **kwargs: Any,
    ) -> None:
        self._mark_body_entered()
        call_site_id = kwargs.pop("__pyr_call_site_id", None)
        result = factory(*args, **kwargs)
        if result is None:
            return None
        if not isinstance(result, UIElement):
            raise TypeError(
                f"call_native factory must return UIElement or None; got {type(result).__name__}"
            )
        slot_id = ("native_call", call_site_id)
        self.emit_target.append(
            _NativeEmit(
                slot_id=slot_id,
                key_path=self.key_path,
                kind=result.kind,
                props={k: v for k, v in result.props.items() if v is not MISSING},
                children=[],
                mount_selectors=self.mount_selectors,
                call_site_id=call_site_id,
            )
        )
        return None

    def component_call(
        self,
        slot_id: Any,
        callee: Any,
        *args: Any,
        dirty_state: Any = None,
        _pyr_param_names: tuple[str, ...] | None = None,
        _pyr_args_dirty: tuple[Any, ...] | None = None,
        _pyr_kwargs_dirty: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        self._mark_body_entered()
        raw_fn = getattr(callee, "__func__", callee)
        widget_desc = getattr(raw_fn, "_pyrolyze_direct_widget", None)
        if widget_desc is not None:
            props = _build_sparse_widget_props(widget_desc, args, kwargs)
            self.emit_target.append(
                _NativeEmit(
                    slot_id=slot_id,
                    key_path=self.key_path,
                    kind=widget_desc.kind,
                    props=props,
                    children=[],
                    mount_selectors=self.mount_selectors,
                )
            )
            return

        meta = getattr(callee, "_pyrolyze_meta", None)
        if isinstance(meta, ComponentMetadata):
            resolved_dirty = _resolve_call_dirty_state(
                meta, dirty_state, _pyr_param_names, _pyr_args_dirty, _pyr_kwargs_dirty
            )
            self.emit_target.append(
                _ComponentEmit(
                    slot_id=slot_id,
                    key_path=self.key_path,
                    meta=meta,
                    args=args,
                    kwargs=kwargs,
                    dirty_state=resolved_dirty,
                    mount_selectors=self.mount_selectors,
                    providers=self.providers,
                    is_classmethod_owner=getattr(callee, "__self__", None),
                )
            )
            return
        raise RuntimeError(f"unsupported component_call target {callee!r}")

    def container_call(
        self,
        slot_id: Any,
        callee: Any,
        *args: Any,
        dirty_state: Any = None,
        _pyr_param_names: tuple[str, ...] | None = None,
        _pyr_args_dirty: tuple[Any, ...] | None = None,
        _pyr_kwargs_dirty: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> _ScopeWrapperCM:
        self._mark_body_entered()
        # 1. mount(*selectors)
        if callee is _mount_fn:
            if kwargs:
                raise TypeError("mount() does not accept keyword arguments")
            selectors = validate_mount_selectors(*args)
            group = _GroupEmit(
                slot_id=slot_id,
                key_path=self.key_path,
                children=[],
                mount_selectors=selectors,
            )
            self.emit_target.append(group)
            existing_grp: _GroupFiber | None = None
            if self.existing_owner is not None:
                found = self.existing_owner.child_by_key.get((slot_id, self.key_path))
                if isinstance(found, _GroupFiber):
                    existing_grp = found
            return _ScopeWrapperCM(
                _DirectScopeCtx(
                    self.frame,
                    group.children,
                    self.key_path,
                    None,  # selectors live on group itself
                    self.providers,
                    existing_grp,
                    self.depth,
                    (*self.enclosing_slots, slot_id),
                )
            )

        # 2. Generated catalog container widget (e.g., Qt.CQWidget, Qt.CQVBoxLayout)
        raw_fn = getattr(callee, "__func__", callee)
        widget_desc = getattr(raw_fn, "_pyrolyze_direct_widget", None)
        if widget_desc is not None:
            props = _build_sparse_widget_props(widget_desc, args, kwargs)
            item = _NativeEmit(
                slot_id=slot_id,
                key_path=self.key_path,
                kind=widget_desc.kind,
                props=props,
                children=[],
                mount_selectors=self.mount_selectors,
            )
            self.emit_target.append(item)
            existing_nf: _NativeFiber | None = None
            if self.existing_owner is not None:
                found = self.existing_owner.child_by_key.get((slot_id, self.key_path))
                if (
                    isinstance(found, _NativeFiber)
                    and not self.frame.runtime.engine.direct_would_remount(
                        found.mounted, widget_desc.kind, props
                    )
                ):
                    existing_nf = found
            return _ScopeWrapperCM(
                _DirectScopeCtx(
                    self.frame,
                    item.children,
                    self.key_path,
                    None,  # mount selectors consumed by container itself
                    self.providers,
                    existing_nf,
                    self.depth,
                    (*self.enclosing_slots, slot_id),
                )
            )

        # 3. Authored @pyrolyze container component (e.g., CBox calling call_native)
        meta = getattr(callee, "_pyrolyze_meta", None)
        if isinstance(meta, ComponentMetadata):
            resolved_dirty = _resolve_call_dirty_state(
                meta, dirty_state, _pyr_param_names, _pyr_args_dirty, _pyr_kwargs_dirty
            )
            slot_children: list[_EmitItem] = []
            self.emit_target.append(
                _ComponentEmit(
                    slot_id=slot_id,
                    key_path=self.key_path,
                    meta=meta,
                    args=args,
                    kwargs=kwargs,
                    dirty_state=resolved_dirty,
                    mount_selectors=self.mount_selectors,
                    providers=self.providers,
                    is_classmethod_owner=getattr(callee, "__self__", None),
                    slot_children=slot_children,
                )
            )
            existing_child_owner: _OwnerFiber | None = None
            if self.existing_owner is not None:
                found = self.existing_owner.child_by_key.get((slot_id, self.key_path))
                if isinstance(found, _ComponentFiber) and len(found.child_fibers) == 1:
                    inner = found.child_fibers[0]
                    if isinstance(inner, _NativeFiber):
                        existing_child_owner = inner
            return _ScopeWrapperCM(
                _DirectScopeCtx(
                    self.frame,
                    slot_children,
                    self.key_path,
                    None,
                    self.providers,
                    existing_child_owner,
                    self.depth,
                    (*self.enclosing_slots, slot_id),
                )
            )
        raise RuntimeError(f"unsupported container_call target {callee!r}")

    def open_app_context_override(
        self,
        slot_id: Any,
        keys: tuple[Any, ...],
        *values: Any,
    ) -> _ScopeWrapperCM:
        self._mark_body_entered()
        if len(keys) != len(values):
            raise TypeError(
                f"app_context_override expected {len(keys)} values; received {len(values)}"
            )
        frame = self.frame
        fiber = frame.fiber
        next_providers = dict(self.providers)
        for key, next_val in zip(keys, values, strict=True):
            prov_key = (slot_id, self.key_path, key)
            if frame.visited_provider_keys is None:
                frame.visited_provider_keys = {prov_key}
            else:
                frame.visited_provider_keys.add(prov_key)
            existing = fiber.context_providers.get(prov_key)
            if existing is not None and existing.key is key:
                provider = existing
                if values_changed(provider.value, next_val):
                    if frame.staged_provider_updates is None:
                        frame.staged_provider_updates = [(provider, next_val)]
                    else:
                        frame.staged_provider_updates.append((provider, next_val))
                    provider.value = next_val
            else:
                provider = _ContextProvider(key=key, value=next_val)
            if frame.staged_providers is None:
                frame.staged_providers = {prov_key: provider}
            else:
                frame.staged_providers[prov_key] = provider
            next_providers[key] = provider

        group = _GroupEmit(
            slot_id=slot_id,
            key_path=self.key_path,
            children=[],
            mount_selectors=None,
        )
        self.emit_target.append(group)
        existing_grp: _GroupFiber | None = None
        if self.existing_owner is not None:
            found = self.existing_owner.child_by_key.get((slot_id, self.key_path))
            if isinstance(found, _GroupFiber):
                existing_grp = found
        return _ScopeWrapperCM(
            _DirectScopeCtx(
                frame,
                group.children,
                self.key_path,
                self.mount_selectors,
                next_providers,
                existing_grp,
                self.depth,
                (*self.enclosing_slots, slot_id),
            )
        )

    def keyed_loop(
        self,
        slot_id: Any,
        items: Iterable[Any],
        *,
        key_fn: Callable[[Any], Any],
    ) -> list[_DirectKeyedIterCtx]:
        self._mark_body_entered()
        frame = self.frame
        loop_key: SlotKey = (slot_id, self.key_path)
        prev_vals = frame.fiber.keyed_prev_values.get(loop_key)
        next_vals: dict[Any, Any] = {}

        loop_group = _GroupEmit(
            slot_id=slot_id,
            key_path=self.key_path,
            children=[],
            mount_selectors=None,
        )
        self.emit_target.append(loop_group)
        existing_loop_grp: _GroupFiber | None = None
        if self.existing_owner is not None:
            found = self.existing_owner.child_by_key.get((slot_id, self.key_path))
            if isinstance(found, _GroupFiber):
                existing_loop_grp = found

        out: list[_DirectKeyedIterCtx] = []
        seen: set[Any] = set()
        for item in items:
            k = key_fn(item)
            if k in seen:
                raise DuplicateKeyError(f"duplicate key {k!r} in keyed loop")
            seen.add(k)
            next_vals[k] = item
            if prev_vals is None or k not in prev_vals:
                val_dirty = _keyed_item_dirty(None, item, has_prev=False)
            else:
                val_dirty = _keyed_item_dirty(prev_vals[k], item, has_prev=True)
            iter_key_path = (*self.key_path, (slot_id, k))
            existing_iter_grp: _GroupFiber | None = None
            if existing_loop_grp is not None:
                found_iter = existing_loop_grp.child_by_key.get((slot_id, iter_key_path))
                if isinstance(found_iter, _GroupFiber):
                    existing_iter_grp = found_iter
            out.append(
                _DirectKeyedIterCtx(
                    frame=frame,
                    loop_emit_target=loop_group.children,
                    loop_slot_id=slot_id,
                    key_path=iter_key_path,
                    mount_selectors=self.mount_selectors,
                    providers=self.providers,
                    existing_owner=existing_iter_grp,
                    depth=self.depth,
                    enclosing_slots=(*self.enclosing_slots, slot_id),
                    item_value=item,
                    item_dirty=val_dirty,
                )
            )
        if frame.staged_keyed_prev_values is None:
            frame.staged_keyed_prev_values = {loop_key: next_vals}
        else:
            frame.staged_keyed_prev_values[loop_key] = next_vals
        return out


class _DirectKeyedIterCtx(_DirectScopeCtx):
    __slots__ = (
        "_loop_emit_target",
        "_loop_slot_id",
        "_item_value",
        "_item_dirty",
        "_iter_group",
        "_skipped_candidate",
        "_body_entered",
    )

    def __init__(
        self,
        *,
        frame: _RenderAttemptFrame,
        loop_emit_target: list[_EmitItem],
        loop_slot_id: Any,
        key_path: KeyPath,
        mount_selectors: tuple[SlotSelector, ...] | None,
        providers: dict[AppContextKey[Any], _ContextProvider],
        existing_owner: _GroupFiber | None,
        depth: int,
        enclosing_slots: tuple[Any, ...],
        item_value: Any,
        item_dirty: bool,
    ) -> None:
        iter_group = _GroupEmit(
            slot_id=loop_slot_id,
            key_path=key_path,
            children=[],
            mount_selectors=None,
        )
        super().__init__(
            frame,
            iter_group.children,
            key_path,
            mount_selectors,
            providers,
            existing_owner,
            depth,
            enclosing_slots,
        )
        self._loop_emit_target = loop_emit_target
        self._loop_slot_id = loop_slot_id
        self._item_value = item_value
        self._item_dirty = item_dirty
        self._iter_group = iter_group
        self._skipped_candidate = False
        self._body_entered = False

    def _mark_body_entered(self) -> None:
        self._body_entered = True

    def pass_scope(self) -> _KeyedIterPassCM:
        return _KeyedIterPassCM(self)

    def current_value(self) -> tuple[bool, Any]:
        return self._item_dirty, self._item_value

    def visit_self_and_dirty(self) -> bool:
        self._skipped_candidate = True
        if _any_dirty_tree(self._item_dirty) or self.existing_owner is None:
            return True
        # Check if any hook/slot directly inside this keyed iteration was invalidated.
        prefix = self.key_path
        plen = len(prefix)
        for sk in self.frame.fiber.dirty_slots:
            if isinstance(sk, tuple) and len(sk) == 2:
                kp = sk[1]
                if isinstance(kp, tuple) and len(kp) >= plen and kp[:plen] == prefix:
                    return True
        return False

    def _finish_iter(self) -> None:
        if self._skipped_candidate and not self._body_entered and self.existing_owner is not None:
            # The lowered loop took ``continue`` without running the iteration body:
            # retain the existing iteration group and preserve its hooks!
            self._preserve_iter_hooks()
            self._loop_emit_target.append(
                _RetainEmit(slot_id=self._loop_slot_id, key_path=self.key_path)
            )
        else:
            self._loop_emit_target.append(self._iter_group)

    def _preserve_iter_hooks(self) -> None:
        prefix = self.key_path
        plen = len(prefix)
        frame = self.frame
        fiber = frame.fiber
        if fiber.hooks:
            for hk in fiber.hooks:
                if len(hk[1]) >= plen and hk[1][:plen] == prefix:
                    frame.visit_hook(hk)
        if fiber.slot_locals:
            for slk in fiber.slot_locals:
                if len(slk[1]) >= plen and slk[1][:plen] == prefix:
                    if frame.visited_slot_local_keys is None:
                        frame.visited_slot_local_keys = {slk}
                    else:
                        frame.visited_slot_local_keys.add(slk)
        if fiber.effects:
            for ek in fiber.effects:
                if len(ek[1]) >= plen and ek[1][:plen] == prefix:
                    if frame.visited_effect_keys is None:
                        frame.visited_effect_keys = {ek}
                    else:
                        frame.visited_effect_keys.add(ek)
        if fiber.event_handlers:
            for ehk in fiber.event_handlers:
                if len(ehk[1]) >= plen and ehk[1][:plen] == prefix:
                    if frame.visited_event_handler_keys is None:
                        frame.visited_event_handler_keys = {ehk}
                    else:
                        frame.visited_event_handler_keys.add(ehk)
        if fiber.context_providers:
            for pk in fiber.context_providers:
                if len(pk[1]) >= plen and pk[1][:plen] == prefix:
                    if frame.visited_provider_keys is None:
                        frame.visited_provider_keys = {pk}
                    else:
                        frame.visited_provider_keys.add(pk)


class _KeyedIterPassCM:
    __slots__ = ("_iter_ctx",)

    def __init__(self, iter_ctx: _DirectKeyedIterCtx) -> None:
        self._iter_ctx = iter_ctx

    def __enter__(self) -> None:
        return None

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if exc_type is None:
            self._iter_ctx._finish_iter()
        return None


class _ScopeWrapperCM:
    __slots__ = ("_child_scope",)

    def __init__(self, child_scope: _DirectScopeCtx) -> None:
        self._child_scope = child_scope

    def __enter__(self) -> _DirectScopeCtx:
        return self._child_scope

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        return None


def _resolve_call_dirty_state(
    meta: ComponentMetadata[Any],
    dirty_state: Any,
    param_names: tuple[str, ...] | None,
    args_dirty: tuple[Any, ...] | None,
    kwargs_dirty: dict[str, Any] | None,
) -> Any:
    if dirty_state is not None and getattr(dirty_state, "values", None):
        return dirty_state
    effective_param_names = param_names or meta.param_names
    if effective_param_names and (args_dirty or kwargs_dirty):
        return dirtyof_values(
            build_function_arg_dirty_map(
                effective_param_names,
                args_dirty or (),
                kwargs_dirty or {},
            )
        )
    return dirty_state if dirty_state is not None else _EMPTY_DIRTY_STATE


# ---------------------------------------------------------------------------
# DirectRenderContext
# ---------------------------------------------------------------------------


class DirectRenderContext:
    """Single-root Direct Mode render context executing the unified lowering."""

    def __init__(
        self,
        *,
        engine: MountableEngine,
        app_context_store: AppContextStore | None = None,
        on_root_replaced: Callable[[MountedMountableNode], None] | None = None,
    ) -> None:
        self.engine = engine
        self.app_context_store = app_context_store or AppContextStore()
        self._on_root_replaced = on_root_replaced
        self._flush_poster: Callable[[Callable[[], None]], None] | None = None
        self._render_thread_id: int | None = get_ident()
        self._root_fiber: _ComponentFiber | None = None
        self._root_mounted: MountedMountableNode | None = None
        self._dirty_fibers: set[_ComponentFiber] = set()
        self._flush_posted = False
        self._active_operation_depth = 0
        self._rearm_flush = False
        self._closed = False
        self._retired = False
        self._retired_on_fault = False
        self._pending_effect_fibers: list[_ComponentFiber] = []

    @property
    def root_mounted(self) -> MountedMountableNode | None:
        return self._root_mounted

    def set_flush_poster(self, post: Callable[[Callable[[], None]], None]) -> None:
        self._flush_poster = post

    def post_if_off_render_thread(self, callback: Callable[[], None]) -> bool:
        post = self._flush_poster
        if post is None or self._render_thread_id is None or self._render_thread_id == get_ident():
            return False
        post(callback)
        return True

    def _schedule_dirty(self, fiber: _ComponentFiber) -> None:
        if self._closed or self._retired_on_fault or fiber.unmounted:
            return
        fiber.dirty = True
        self._dirty_fibers.add(fiber)
        if self._active_operation_depth > 0:
            self._rearm_flush = True
            return
        if self._flush_poster is not None and not self._flush_posted:
            self._flush_posted = True
            self._flush_poster(self.run_pending_invalidations)

    def mount(self, component: Any, *args: Any, **kwargs: Any) -> MountedMountableNode:
        meta = getattr(component, "_pyrolyze_meta", None)
        if not isinstance(meta, ComponentMetadata) or meta._func is None:
            raise RuntimeError(
                f"component {getattr(component, '__name__', repr(component))} "
                "was not compiled by PyRolyze"
            )
        cm_owner = getattr(component, "__self__", None)
        self._render_thread_id = get_ident()
        self._active_operation_depth += 1
        attempt = _AttemptResourceLog()
        root = _ComponentFiber(
            slot_id=0,
            key_path=(),
            meta=meta,
            args=args,
            kwargs=kwargs,
            depth=0,
            mount_selectors=None,
            providers={},
            parent_native=None,
            is_classmethod_owner=cm_owner,
            full_path=("root",),
        )
        try:
            self._render_component_fiber(
                root,
                dirty_state=_EMPTY_DIRTY_STATE,
                attempt=attempt,
                is_initial=True,
                slot_children=None,
            )
            collected = self._collect_native_entries(root.child_fibers, None)
            native_nodes = [
                item for item, _ in collected if isinstance(item, MountedMountableNode)
            ]
            if len(native_nodes) != 1:
                raise ValueError(
                    f"DirectRenderContext requires exactly one root native widget; received {len(native_nodes)}"
                )
            self._root_fiber = root
            self._root_mounted = native_nodes[0]
            self._run_pending_effects()
            return self._root_mounted
        except BaseException:
            attempt.rollback_uncommitted(self.engine)
            self._unmount_fiber_subscriptions_and_effects(root)
            raise
        finally:
            self._active_operation_depth -= 1
            if self._closed and self._active_operation_depth == 0:
                self.unmount()
            elif self._rearm_flush and self._active_operation_depth == 0 and not self._closed:
                self._rearm_flush = False
                if self._flush_poster is not None and not self._flush_posted and self._dirty_fibers:
                    self._flush_posted = True
                    self._flush_poster(self.run_pending_invalidations)

    def run_pending_invalidations(self) -> None:
        self._flush_posted = False
        if self._closed or self._retired_on_fault or not self._dirty_fibers:
            return
        if self._active_operation_depth > 0:
            self._rearm_flush = True
            return
        self._render_thread_id = get_ident()
        self._active_operation_depth += 1
        attempt = _AttemptResourceLog()
        body_errors: list[Exception] = []
        try:
            with self.engine.direct_defer_disposals():
                while self._dirty_fibers:
                    if len(self._dirty_fibers) == 1:
                        batch = [self._dirty_fibers.pop()]
                    else:
                        batch = sorted(self._dirty_fibers, key=lambda f: f.depth)
                        self._dirty_fibers.clear()
                    for fiber in batch:
                        if self._closed or self._retired_on_fault:
                            break
                        if fiber.unmounted or not fiber.dirty:
                            continue
                        try:
                            self._render_component_fiber(
                                fiber,
                                dirty_state=_clean_dirty_state_for_fiber(fiber),
                                attempt=attempt,
                                is_initial=False,
                                slot_children=None,
                            )
                        except _BodyExecutionError as wrapped:
                            body_errors.append(wrapped.original)
            effect_errors = self._run_pending_effects(collect_errors=True)
            all_errors = [*body_errors, *effect_errors]
            if len(all_errors) == 1:
                raise all_errors[0]
            if all_errors:
                raise ExceptionGroup("direct flush failures", all_errors)
        except Exception as err:
            if not body_errors and not self._retired_on_fault and not isinstance(err, ExceptionGroup):
                self._fault_retire(attempt)
            raise
        finally:
            self._active_operation_depth -= 1
            if self._closed and self._active_operation_depth == 0:
                self.unmount()
            elif self._rearm_flush and self._active_operation_depth == 0 and not self._closed:
                self._rearm_flush = False
                if self._flush_poster is not None and not self._flush_posted and self._dirty_fibers:
                    self._flush_posted = True
                    self._flush_poster(self.run_pending_invalidations)

    def _fault_retire(self, attempt: _AttemptResourceLog) -> None:
        self._retired_on_fault = True
        self._closed = True
        self._dirty_fibers.clear()
        attempt.rollback_uncommitted(self.engine)
        try:
            self.unmount()
        except Exception:
            pass

    def unmount(self) -> None:
        """Sole owner of Direct Mode fiber, effect, subscription, and native teardown."""
        self._closed = True
        self._dirty_fibers.clear()
        self._rearm_flush = False
        if self._retired:
            return
        if self._active_operation_depth > 0:
            return
        self._retired = True
        errors: list[Exception] = []
        root = self._root_fiber
        root_mounted = self._root_mounted
        self._root_fiber = None
        self._root_mounted = None
        if root is not None:
            errors.extend(self._unmount_fiber_subscriptions_and_effects(root))
        if root_mounted is not None:
            try:
                self.engine.unmount(root_mounted)
            except Exception as exc:
                errors.append(exc)
        if len(errors) == 1:
            raise errors[0]
        if errors:
            raise ExceptionGroup("direct unmount errors", errors)

    def close_app_contexts(self) -> None:
        self.app_context_store.close_all()

    # ----------------------------------------------------------------- Fiber rendering

    def _render_component_fiber(
        self,
        fiber: _ComponentFiber,
        *,
        dirty_state: Any,
        attempt: _AttemptResourceLog,
        is_initial: bool,
        slot_children: list[_EmitItem] | None,
    ) -> bool:
        """Render ``fiber``. Returns ``True`` if its emitted native roots/adverts changed."""
        emitted: list[_EmitItem] = []
        dirty_enclosing: set[Any] = set()
        if fiber.dirty_slots and fiber.hook_enclosing_slots:
            for sk in fiber.dirty_slots:
                enc = fiber.hook_enclosing_slots.get(sk)
                if enc:
                    dirty_enclosing.update(enc)
        frame = _RenderAttemptFrame(
            runtime=self,
            fiber=fiber,
            attempt=attempt,
            dirty_enclosing_slots=frozenset(dirty_enclosing) if dirty_enclosing else frozenset(),
        )
        scope = _DirectScopeCtx(
            frame=frame,
            emit_target=emitted,
            key_path=(),
            mount_selectors=None,
            providers=fiber.providers,
            existing_owner=None if is_initial else fiber,
            depth=fiber.depth,
        )
        prev_provider_values = (
            {id(p): (p, p.value) for p in fiber.context_providers.values()}
            if fiber.context_providers
            else None
        )
        effective_dirty_state = _merge_dirty_states(fiber.pending_dirty_state, dirty_state)
        try:
            meta = fiber.meta
            if meta.packed_kwargs:
                packed = pack_function_args(
                    meta.packed_kwarg_param_names, fiber.args, fiber.kwargs
                )
                if fiber.is_classmethod_owner is not None:
                    meta._func(fiber.is_classmethod_owner, scope, effective_dirty_state, **packed)
                else:
                    meta._func(scope, effective_dirty_state, **packed)
            elif fiber.is_classmethod_owner is not None:
                meta._func(fiber.is_classmethod_owner, scope, effective_dirty_state, *fiber.args, **fiber.kwargs)
            else:
                meta._func(scope, effective_dirty_state, *fiber.args, **fiber.kwargs)
        except Exception as exc:
            if frame.tentative_subscriptions:
                for sub in frame.tentative_subscriptions:
                    sub.deactivate_and_unsubscribe()
                    attempt.mark_subscription_committed(sub)
            if prev_provider_values:
                for prov, old_val in prev_provider_values.values():
                    prov.value = old_val
            if is_initial:
                raise
            fiber.dirty = False
            fiber.pending_dirty_state = effective_dirty_state
            raise _BodyExecutionError(exc) from exc

        # If this fiber was invoked as an authored container (``with CBox(...):``),
        # attach the caller's slot_children onto the emitted root _NativeEmit.
        if slot_children is not None and len(emitted) == 1 and isinstance(emitted[0], _NativeEmit):
            emitted[0].children = slot_children

        # Body succeeded: commit staged hooks, slot locals, effects, handlers, and providers.
        fiber.dirty = False
        fiber.dirty_slots.clear()
        fiber.pending_dirty_state = None
        if frame.replaced_subscriptions:
            for old_sub in frame.replaced_subscriptions:
                old_sub.deactivate_and_unsubscribe()
        if frame.tentative_subscriptions:
            for new_sub in frame.tentative_subscriptions:
                attempt.mark_subscription_committed(new_sub)

        if fiber.hooks:
            visited_hk = frame.visited_hook_keys
            if visited_hk is None:
                for old_val in fiber.hooks.values():
                    if isinstance(old_val, _SubscriptionHook):
                        old_val.deactivate_and_unsubscribe()
                fiber.hooks.clear()
                fiber.hook_enclosing_slots.clear()
            elif len(visited_hk) != len(fiber.hooks) or not visited_hk.issuperset(fiber.hooks):
                for hk in list(fiber.hooks):
                    if hk not in visited_hk:
                        old_val = fiber.hooks.pop(hk)
                        fiber.hook_enclosing_slots.pop(hk, None)
                        if isinstance(old_val, _SubscriptionHook):
                            old_val.deactivate_and_unsubscribe()
        if frame.staged_hooks:
            fiber.hooks.update(frame.staged_hooks)
        if frame.staged_hook_enclosing:
            fiber.hook_enclosing_slots.update(frame.staged_hook_enclosing)

        if fiber.slot_locals:
            visited_slk = frame.visited_slot_local_keys
            if visited_slk is None:
                fiber.slot_locals.clear()
            else:
                for slk in list(fiber.slot_locals):
                    if slk not in visited_slk:
                        fiber.slot_locals.pop(slk, None)
        if frame.staged_slot_locals:
            fiber.slot_locals.update(frame.staged_slot_locals)
        frame.committed = True

        if fiber.event_handlers:
            visited_ehk = frame.visited_event_handler_keys
            if visited_ehk is None:
                fiber.event_handlers.clear()
            else:
                for ehk in list(fiber.event_handlers):
                    if ehk not in visited_ehk:
                        fiber.event_handlers.pop(ehk, None)
        if frame.staged_event_handlers:
            fiber.event_handlers.update(frame.staged_event_handlers)

        if frame.staged_keyed_prev_values:
            fiber.keyed_prev_values.update(frame.staged_keyed_prev_values)

        if fiber.effects:
            visited_ek = frame.visited_effect_keys
            if visited_ek is None:
                for old_eff in fiber.effects.values():
                    if old_eff.cleanup is not None:
                        old_eff.cleanup()
                fiber.effects.clear()
            else:
                for ek in list(fiber.effects):
                    if ek not in visited_ek:
                        old_eff = fiber.effects.pop(ek)
                        if old_eff.cleanup is not None:
                            old_eff.cleanup()
        if frame.staged_effects:
            fiber.effects.update(frame.staged_effects)
            if any(e.needs_run for e in fiber.effects.values()):
                self._pending_effect_fibers.append(fiber)

        if fiber.subscribed_providers or frame.read_providers:
            read_provs = frame.read_providers
            if read_provs is None:
                for old_prov in list(fiber.subscribed_providers):
                    old_prov.subscribers.discard(fiber)
                fiber.subscribed_providers.clear()
            else:
                for old_prov in list(fiber.subscribed_providers):
                    if old_prov not in read_provs:
                        old_prov.subscribers.discard(fiber)
                        fiber.subscribed_providers.discard(old_prov)
                for new_prov in read_provs:
                    if new_prov not in fiber.subscribed_providers:
                        new_prov.subscribers.add(fiber)
                        fiber.subscribed_providers.add(new_prov)

        if fiber.context_providers:
            visited_pk = frame.visited_provider_keys
            for pk in list(fiber.context_providers):
                if visited_pk is None or pk not in visited_pk:
                    removed_prov = fiber.context_providers.pop(pk)
                    removed_prov.active = False
                    for sub in list(removed_prov.subscribers):
                        if not sub.unmounted:
                            sub.dirty = True
                            sub.dirty_slots.add(("_provider_dirty",))
                            self._dirty_fibers.add(sub)
                    removed_prov.subscribers.clear()
        if frame.staged_providers:
            fiber.context_providers.update(frame.staged_providers)
        if frame.staged_provider_updates:
            for updated_prov, _new_val in frame.staged_provider_updates:
                for sub in list(updated_prov.subscribers):
                    if not sub.unmounted:
                        sub.dirty = True
                        sub.dirty_slots.add(("_provider_dirty",))
                        self._dirty_fibers.add(sub)

        # Ultra-fast leaf path: single direct _NativeFiber child (e.g., row -> CQLabel)
        # avoids collecting/comparing two native entry lists on every prop-only update!
        single_leaf_nf = (
            fiber.child_fibers[0]
            if not is_initial
            and fiber.parent_native is not None
            and len(fiber.child_fibers) == 1
            and isinstance(fiber.child_fibers[0], _NativeFiber)
            else None
        )
        prev_root_snapshot = (
            None
            if single_leaf_nf is not None or is_initial or fiber.parent_native is None
            else self._collect_native_entries(fiber.child_fibers, fiber.mount_selectors)
        )
        structure_changed = self._reconcile_children(
            fiber,
            emitted,
            parent_native=fiber.parent_native,
            attempt=attempt,
            is_initial=is_initial,
        )
        fiber.subtree_has_value_props = _any_child_has_value_props(fiber.child_fibers)
        if not is_initial and fiber.parent_native is not None:
            if single_leaf_nf is not None:
                if structure_changed or len(fiber.child_fibers) != 1 or fiber.child_fibers[0] is not single_leaf_nf:
                    self._sync_native_parent(fiber.parent_native)
                    return True
                return False
            next_root_snapshot = self._collect_native_entries(fiber.child_fibers, fiber.mount_selectors)
            if structure_changed or _entries_differ(prev_root_snapshot, next_root_snapshot):
                self._sync_native_parent(fiber.parent_native)
                return True
        elif not is_initial and fiber.parent_native is None and self._root_fiber is not None:
            collected = self._collect_native_entries(self._root_fiber.child_fibers, None)
            native_nodes = [
                item for item, _ in collected if isinstance(item, MountedMountableNode)
            ]
            if len(native_nodes) != 1:
                raise ValueError(
                    f"DirectRenderContext requires exactly one root native widget; received {len(native_nodes)}"
                )
            next_root = native_nodes[0]
            if next_root is not self._root_mounted:
                self._root_mounted = next_root
                if self._on_root_replaced is not None:
                    self._on_root_replaced(next_root)
                return True
        return structure_changed

    def _reconcile_children(
        self,
        owner: _OwnerFiber,
        emitted: list[_EmitItem],
        *,
        parent_native: _NativeFiber | None,
        attempt: _AttemptResourceLog,
        is_initial: bool,
    ) -> bool:
        old_children = owner.child_fibers
        next_depth = owner.depth + 1 if isinstance(owner, _ComponentFiber) else (
            owner.depth if isinstance(owner, _GroupFiber) else 1
        )

        # Ultra-fast path: single-child match (e.g., leaf row -> CQLabel).
        if len(emitted) == 1 and len(old_children) == 1:
            item = emitted[0]
            existing = old_children[0]
            if isinstance(item, _RetainEmit):
                self._reassert_fiber_value_props(existing)
                return False
            if (
                isinstance(item, _NativeEmit)
                and isinstance(existing, _NativeFiber)
                and existing.slot_id == item.slot_id
                and existing.key_path == item.key_path
            ):
                remounted = self._update_native_fiber(existing, item, attempt=attempt)
                sel_changed = existing.mount_selectors != item.mount_selectors
                existing.mount_selectors = item.mount_selectors
                changed = remounted or sel_changed
                if changed and isinstance(owner, _NativeFiber):
                    self._sync_native_parent(owner)
                return changed
            if (
                isinstance(item, _ComponentEmit)
                and isinstance(existing, _ComponentFiber)
                and existing.meta._func is item.meta._func
                and existing.slot_id == item.slot_id
                and existing.key_path == item.key_path
            ):
                sel_changed = existing.mount_selectors != item.mount_selectors
                existing.mount_selectors = item.mount_selectors
                existing.providers = item.providers
                child_struct = self._update_component_fiber(existing, item, attempt=attempt)
                changed = child_struct or sel_changed
                if changed and isinstance(owner, _NativeFiber):
                    self._sync_native_parent(owner)
                return changed
            if (
                isinstance(item, _GroupEmit)
                and isinstance(existing, _GroupFiber)
                and existing.slot_id == item.slot_id
                and existing.key_path == item.key_path
            ):
                sel_changed = existing.mount_selectors != item.mount_selectors
                existing.mount_selectors = item.mount_selectors
                grp_struct = self._reconcile_children(
                    existing,
                    item.children,
                    parent_native=parent_native,
                    attempt=attempt,
                    is_initial=False,
                )
                existing.subtree_has_value_props = _any_child_has_value_props(existing.child_fibers)
                changed = grp_struct or sel_changed
                if changed and isinstance(owner, _NativeFiber):
                    self._sync_native_parent(owner)
                return changed

        # Initial mount fast path (no previous children).
        if not old_children:
            new_children: list[_ChildFiber] = []
            by_key: dict[tuple[Any, KeyPath], _ChildFiber] = {}
            for item in emitted:
                if isinstance(item, _RetainEmit):
                    continue
                ch = self._mount_emitted_item(
                    item,
                    depth=next_depth,
                    owner_path=owner.full_path,
                    parent_native=parent_native,
                    attempt=attempt,
                    is_initial=is_initial,
                )
                new_children.append(ch)
                by_key[(ch.slot_id, ch.key_path)] = ch
            owner.child_fibers = new_children
            owner.child_by_key = by_key
            if isinstance(owner, _NativeFiber) and new_children:
                self._sync_native_parent(owner)
            return bool(new_children)

        # General keyed + slot_id matching.
        old_map = owner.child_by_key
        reused: set[int] = set()
        next_children: list[_ChildFiber] = []
        next_by_key: dict[tuple[Any, KeyPath], _ChildFiber] = {}
        structure_changed = len(emitted) != len(old_children)

        for idx, item in enumerate(emitted):
            key = (item.slot_id, item.key_path)
            matched = old_map.get(key)
            if isinstance(item, _RetainEmit):
                if matched is None:
                    continue
                reused.add(id(matched))
                if not structure_changed and old_children[idx] is not matched:
                    structure_changed = True
                self._reassert_fiber_value_props(matched)
                next_children.append(matched)
                next_by_key[key] = matched
                continue

            if matched is not None and id(matched) not in reused and _compatible_fiber(matched, item):
                reused.add(id(matched))
                if not structure_changed and old_children[idx] is not matched:
                    structure_changed = True
                if isinstance(item, _ComponentEmit):
                    assert isinstance(matched, _ComponentFiber)
                    if matched.mount_selectors != item.mount_selectors:
                        structure_changed = True
                        matched.mount_selectors = item.mount_selectors
                    matched.providers = item.providers
                    if self._update_component_fiber(matched, item, attempt=attempt):
                        structure_changed = True
                elif isinstance(item, _NativeEmit):
                    assert isinstance(matched, _NativeFiber)
                    if matched.mount_selectors != item.mount_selectors:
                        structure_changed = True
                        matched.mount_selectors = item.mount_selectors
                    if self._update_native_fiber(matched, item, attempt=attempt):
                        structure_changed = True
                elif isinstance(item, _GroupEmit):
                    assert isinstance(matched, _GroupFiber)
                    if matched.mount_selectors != item.mount_selectors:
                        structure_changed = True
                        matched.mount_selectors = item.mount_selectors
                    if self._reconcile_children(
                        matched,
                        item.children,
                        parent_native=parent_native,
                        attempt=attempt,
                        is_initial=False,
                    ):
                        structure_changed = True
                    matched.subtree_has_value_props = _any_child_has_value_props(matched.child_fibers)
                else:
                    assert isinstance(item, _MountAdvertEmit) and isinstance(matched, _AdvertFiber)
                    if matched.advertisement != item.advertisement:
                        structure_changed = True
                        matched.advertisement = item.advertisement
                next_children.append(matched)
                next_by_key[key] = matched
            else:
                structure_changed = True
                ch = self._mount_emitted_item(
                    item,
                    depth=next_depth,
                    owner_path=owner.full_path,
                    parent_native=parent_native,
                    attempt=attempt,
                    is_initial=False,
                )
                next_children.append(ch)
                next_by_key[key] = ch

        for ch in old_children:
            if id(ch) not in reused:
                structure_changed = True
                self._unmount_child_fiber(ch)

        owner.child_fibers = next_children
        owner.child_by_key = next_by_key
        if isinstance(owner, _NativeFiber) and structure_changed:
            self._sync_native_parent(owner)
        return structure_changed

    def _mount_emitted_item(
        self,
        item: _NativeEmit | _ComponentEmit | _GroupEmit | _MountAdvertEmit,
        *,
        depth: int,
        owner_path: tuple[Any, ...],
        parent_native: _NativeFiber | None,
        attempt: _AttemptResourceLog,
        is_initial: bool,
    ) -> _ChildFiber:
        child_path = (owner_path, item.slot_id, item.key_path)
        if isinstance(item, _ComponentEmit):
            cf = _ComponentFiber(
                slot_id=item.slot_id,
                key_path=item.key_path,
                meta=item.meta,
                args=item.args,
                kwargs=item.kwargs,
                depth=depth,
                mount_selectors=item.mount_selectors,
                providers=item.providers,
                parent_native=parent_native,
                is_classmethod_owner=item.is_classmethod_owner,
                full_path=child_path,
            )
            self._render_component_fiber(
                cf,
                dirty_state=_EMPTY_DIRTY_STATE,
                attempt=attempt,
                is_initial=True,
                slot_children=item.slot_children,
            )
            return cf

        if isinstance(item, _GroupEmit):
            gf = _GroupFiber(
                slot_id=item.slot_id,
                key_path=item.key_path,
                mount_selectors=item.mount_selectors,
                parent_native=parent_native,
                depth=depth,
                full_path=child_path,
            )
            if item.children:
                self._reconcile_children(
                    gf,
                    item.children,
                    parent_native=parent_native,
                    attempt=attempt,
                    is_initial=is_initial,
                )
                gf.subtree_has_value_props = _any_child_has_value_props(gf.child_fibers)
            return gf

        if isinstance(item, _MountAdvertEmit):
            return _AdvertFiber(
                slot_id=item.slot_id,
                key_path=item.key_path,
                advertisement=item.advertisement,
            )

        slot_id = child_path
        parent_obj = None if parent_native is None else parent_native.mounted.mountable
        mp = self._resolve_mount_point_for_create(parent_native, item.kind, item.mount_selectors)
        mounted = self.engine.direct_create_node(
            item.kind,
            item.props,
            slot_id=slot_id,
            call_site_id=item.call_site_id,
            parent=parent_obj,
            mount_point=mp,
            fire_on_mount=False,
        )
        attempt.record_node(mounted)
        has_vp = self._node_has_value_props(mounted)
        nf = _NativeFiber(
            slot_id=item.slot_id,
            key_path=item.key_path,
            kind=item.kind,
            mounted=mounted,
            mount_selectors=item.mount_selectors,
            parent_native=parent_native,
            full_path=child_path,
            has_value_props=has_vp,
            subtree_has_value_props=has_vp,
        )
        if item.children:
            self._reconcile_children(
                nf,
                item.children,
                parent_native=nf,
                attempt=attempt,
                is_initial=is_initial,
            )
            nf.subtree_has_value_props = has_vp or _any_child_has_value_props(nf.child_fibers)
        attempt.mark_node_installed(mounted)
        self.engine.direct_fire_on_mount(mounted)
        return nf

    def _update_component_fiber(
        self,
        fiber: _ComponentFiber,
        item: _ComponentEmit,
        *,
        attempt: _AttemptResourceLog,
    ) -> bool:
        if (
            not fiber.dirty
            and fiber.pending_dirty_state is None
            and not fiber.dirty_slots
            and item.slot_children is None
            and values_equal(fiber.args, item.args)
            and values_equal(fiber.kwargs, item.kwargs)
        ):
            self._reassert_fiber_value_props(fiber)
            return False
        prev_args = fiber.args
        prev_kwargs = fiber.kwargs
        fiber.args = item.args
        fiber.kwargs = item.kwargs
        try:
            return self._render_component_fiber(
                fiber,
                dirty_state=item.dirty_state if item.dirty_state is not None else _EMPTY_DIRTY_STATE,
                attempt=attempt,
                is_initial=False,
                slot_children=item.slot_children,
            )
        except _BodyExecutionError:
            fiber.args = prev_args
            fiber.kwargs = prev_kwargs
            raise

    def _update_native_fiber(
        self,
        nf: _NativeFiber,
        item: _NativeEmit,
        *,
        attempt: _AttemptResourceLog,
    ) -> bool:
        needs_remount = self.engine.direct_patch_props(nf.mounted, item.kind, item.props)
        if needs_remount:
            nf.kind = item.kind
            parent_nf = nf.parent_native
            parent_obj = None if parent_nf is None else parent_nf.mounted.mountable
            eff_sel = item.mount_selectors if item.mount_selectors is not None else nf.mount_selectors
            mp = self._resolve_mount_point_for_create(parent_nf, item.kind, eff_sel)

            def after_swap(replaced_node: MountedMountableNode) -> None:
                if item.children or nf.child_fibers:
                    for ch in nf.child_fibers:
                        self._unmount_fiber_subscriptions_and_effects(ch)
                    nf.child_fibers = []
                    nf.child_by_key = {}
                    self._reconcile_children(
                        nf, item.children, parent_native=nf, attempt=attempt, is_initial=False
                    )
                if parent_nf is not None:
                    self._sync_native_parent(parent_nf)
                else:
                    self._root_mounted = replaced_node
                    if self._on_root_replaced is not None:
                        self._on_root_replaced(replaced_node)

            self.engine.direct_remount_node(
                nf.mounted,
                item.kind,
                item.props,
                parent=parent_obj,
                mount_point=mp,
                after_swap=after_swap,
            )
            nf.has_value_props = self._node_has_value_props(nf.mounted)
            nf.subtree_has_value_props = nf.has_value_props or _any_child_has_value_props(nf.child_fibers)
            return True

        nf.has_value_props = self._node_has_value_props(nf.mounted)
        if item.children or nf.child_fibers:
            self._reconcile_children(
                nf,
                item.children,
                parent_native=nf,
                attempt=attempt,
                is_initial=False,
            )
        nf.subtree_has_value_props = nf.has_value_props or _any_child_has_value_props(nf.child_fibers)
        return False

    def _resolve_mount_point_for_create(
        self,
        parent_native: _NativeFiber | None,
        kind: str,
        selectors: tuple[SlotSelector, ...] | None,
    ) -> Any:
        if parent_native is None:
            return None
        try:
            if selectors is None:
                return self.engine._default_mount_point_for_child(
                    parent_native.mounted.spec,
                    self.engine._spec_for(kind),
                )
            mp, _ = self.engine._resolve_child_mount(
                parent_native.mounted.spec,
                UIElement(kind=kind, props={}),
                selectors,
            )
            return mp
        except Exception:
            return None

    def _collect_native_entries(
        self,
        fibers: list[_ChildFiber],
        inherited_selectors: tuple[SlotSelector, ...] | None,
    ) -> list[tuple[MountedMountableNode | PyrolyzeMountAdvertisement, tuple[SlotSelector, ...] | None]]:
        out: list[tuple[MountedMountableNode | PyrolyzeMountAdvertisement, tuple[SlotSelector, ...] | None]] = []
        self._collect_native_entries_into(fibers, inherited_selectors, out)
        return out

    def _collect_native_entries_into(
        self,
        fibers: list[_ChildFiber],
        inherited_selectors: tuple[SlotSelector, ...] | None,
        out: list[tuple[MountedMountableNode | PyrolyzeMountAdvertisement, tuple[SlotSelector, ...] | None]],
    ) -> None:
        for ch in fibers:
            if isinstance(ch, _AdvertFiber):
                out.append((ch.advertisement, None))
            elif isinstance(ch, _NativeFiber):
                eff = ch.mount_selectors if ch.mount_selectors is not None else inherited_selectors
                out.append((ch.mounted, eff))
            else:
                eff = ch.mount_selectors if ch.mount_selectors is not None else inherited_selectors
                self._collect_native_entries_into(ch.child_fibers, eff, out)

    def _sync_native_parent(self, parent_nf: _NativeFiber) -> None:
        entries = self._collect_native_entries(parent_nf.child_fibers, None)
        self.engine.direct_sync_children(parent_nf.mounted, entries)

    def _node_has_value_props(self, node: MountedMountableNode) -> bool:
        spec = node.spec
        mountable = node.mountable
        declared = node.element.props
        for name in node.effective_props:
            if declared.get(name, MISSING) is MISSING:
                continue
            prop = spec.props.get(name)
            if prop is not None and self.engine._is_value_prop(mountable, spec, prop):
                return True
        return False

    def _reassert_fiber_value_props(self, fiber: _ChildFiber) -> None:
        if isinstance(fiber, _NativeFiber):
            if not fiber.subtree_has_value_props:
                return
            if fiber.has_value_props:
                self.engine.reassert_value_props(fiber.mounted.mountable)
            for ch in fiber.child_fibers:
                self._reassert_fiber_value_props(ch)
        elif isinstance(fiber, (_ComponentFiber, _GroupFiber)):
            if not fiber.subtree_has_value_props:
                return
            for ch in fiber.child_fibers:
                self._reassert_fiber_value_props(ch)

    def _unmount_child_fiber(self, ch: _ChildFiber) -> None:
        self._unmount_fiber_subscriptions_and_effects(ch)
        if isinstance(ch, _NativeFiber):
            self.engine.unmount(ch.mounted)
        elif isinstance(ch, (_ComponentFiber, _GroupFiber)):
            for item, _ in self._collect_native_entries(ch.child_fibers, None):
                if isinstance(item, MountedMountableNode):
                    self.engine.unmount(item)

    def _unmount_fiber_subscriptions_and_effects(self, node: _ChildFiber) -> list[Exception]:
        errors: list[Exception] = []
        if isinstance(node, _ComponentFiber):
            node.unmounted = True
            for ch in node.child_fibers:
                errors.extend(self._unmount_fiber_subscriptions_and_effects(ch))
            for prov in list(node.subscribed_providers):
                prov.subscribers.discard(node)
            node.subscribed_providers.clear()
            for prov in node.context_providers.values():
                prov.active = False
                prov.subscribers.clear()
            node.context_providers.clear()
            for eff in node.effects.values():
                if eff.cleanup is not None:
                    try:
                        eff.cleanup()
                    except Exception as exc:
                        errors.append(exc)
                    finally:
                        eff.cleanup = None
            node.effects.clear()
            for val in node.hooks.values():
                if isinstance(val, _SubscriptionHook):
                    try:
                        val.deactivate_and_unsubscribe()
                    except Exception as exc:
                        errors.append(exc)
            node.hooks.clear()
            node.slot_locals.clear()
            node.event_handlers.clear()
            node.keyed_prev_values.clear()
        elif isinstance(node, (_NativeFiber, _GroupFiber)):
            for ch in node.child_fibers:
                errors.extend(self._unmount_fiber_subscriptions_and_effects(ch))
        return errors

    def _run_pending_effects(self, *, collect_errors: bool = False) -> list[Exception]:
        errors: list[Exception] = []
        while self._pending_effect_fibers:
            fibers = self._pending_effect_fibers
            self._pending_effect_fibers = []
            for fiber in fibers:
                if fiber.unmounted or self._closed:
                    continue
                for eff in list(fiber.effects.values()):
                    if not eff.needs_run:
                        continue
                    eff.needs_run = False
                    if eff.cleanup is not None:
                        try:
                            eff.cleanup()
                        except Exception as exc:
                            errors.append(exc)
                        finally:
                            eff.cleanup = None
                    try:
                        cleanup = eff.effect_fn()
                        eff.cleanup = cleanup if callable(cleanup) else None
                    except Exception as exc:
                        errors.append(exc)
        if not collect_errors:
            if len(errors) == 1:
                raise errors[0]
            if errors:
                raise ExceptionGroup("direct effect errors", errors)
        return errors


class _BodyExecutionError(Exception):
    __slots__ = ("original",)

    def __init__(self, original: Exception) -> None:
        super().__init__(str(original))
        self.original = original


def _keyed_item_dirty(prev: Any, cur: Any, *, has_prev: bool) -> Any:
    if isinstance(cur, tuple):
        if has_prev and isinstance(prev, tuple) and len(prev) == len(cur):
            return tuple(_keyed_item_dirty(p, c, has_prev=True) for p, c in zip(prev, cur, strict=True))
        return tuple(_keyed_item_dirty(None, c, has_prev=False) for c in cur)
    if not has_prev:
        return True
    return values_changed(prev, cur)


def _any_dirty_tree(dirt: Any) -> bool:
    if isinstance(dirt, tuple):
        return any(_any_dirty_tree(x) for x in dirt)
    return bool(dirt)


def _compatible_fiber(existing: _ChildFiber, item: _EmitItem) -> bool:
    if isinstance(item, _ComponentEmit):
        return isinstance(existing, _ComponentFiber) and existing.meta._func is item.meta._func
    if isinstance(item, _NativeEmit):
        return isinstance(existing, _NativeFiber)
    if isinstance(item, _GroupEmit):
        return isinstance(existing, _GroupFiber)
    if isinstance(item, _MountAdvertEmit):
        return isinstance(existing, _AdvertFiber)
    return False


def _any_child_has_value_props(children: list[_ChildFiber]) -> bool:
    for ch in children:
        if isinstance(ch, (_NativeFiber, _ComponentFiber, _GroupFiber)) and ch.subtree_has_value_props:
            return True
    return False


def _entries_differ(
    old: list[tuple[MountedMountableNode | PyrolyzeMountAdvertisement, tuple[SlotSelector, ...] | None]] | None,
    new: list[tuple[MountedMountableNode | PyrolyzeMountAdvertisement, tuple[SlotSelector, ...] | None]],
) -> bool:
    if old is None or len(old) != len(new):
        return True
    for (o_item, o_sel), (n_item, n_sel) in zip(old, new, strict=True):
        if o_sel != n_sel:
            return True
        if isinstance(o_item, MountedMountableNode) and isinstance(n_item, MountedMountableNode):
            if o_item.mountable is not n_item.mountable:
                return True
        elif o_item != n_item:
            return True
    return False


__all__ = ["DirectRenderContext"]
