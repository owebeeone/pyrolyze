"""Direct Mode (non-transactional, fiber-anchored) runtime for PyRolyze.

Implements Revision 5 of ``dev-docs/DirectModeDesign.md``:
- Explicit local ``_DirectExecutionFrame`` parameter (zero ambient globals)
- Compiler-assigned ``(site_id, key_path, inner_ordinal)`` hook identity
- ``_ContextProvider`` subscriber propagation across skipped intermediate components
- Pre-mutation component-body error isolation on update
- Fenced ``_SubscriptionEntry`` delivery on surviving fibers
- Single-active-operation flush serialization & deferred retirement on close
- Adapter-owned native creation, prop patching, remount propagation, and
  single-owner teardown through ``MountableEngine.direct_*``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from threading import get_ident
from typing import Any, Callable, Iterator, Mapping, cast

from pyrolyze.api import (
    MISSING,
    CallFromNonPyrolyzeContext,
    ComponentMetadata,
    PyrolyzeMountAdvertisement,
    PyrolyzeMountAdvertisementRequest,
    SlotSelector,
    UIElement,
    _resolve_intrinsic_cast_call,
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
)
from pyrolyze.runtime.slot_call_core import runtime_context_param_name

_NO_ATTR = object()
_CTX_PARAM_CACHE_ATTR = "_pyrolyze_direct_ctx_param"
_BUILTIN_USE_STATE: Any = None


def _get_builtin_use_state() -> Any:
    global _BUILTIN_USE_STATE
    if _BUILTIN_USE_STATE is None:
        from pyrolyze.hooks import use_state

        _BUILTIN_USE_STATE = use_state
    return _BUILTIN_USE_STATE

KeyPath = tuple[tuple[int, Any], ...]
HookKey = tuple[int, KeyPath, int]
SlotLocalKey = tuple[int, KeyPath]


# ---------------------------------------------------------------------------
# Hooks, Providers, Subscriptions & Resource Accounting
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class _StateHook:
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
                self.runtime._schedule_dirty(self.fiber)

        self.setter = _set


@dataclass(slots=True)
class _SubscriptionEntry:
    identity: Any
    unsubscribe: Callable[[], None]
    active: bool = True

    def deactivate_and_unsubscribe(self) -> None:
        if not self.active:
            return
        self.active = False
        self.unsubscribe()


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
    acquired_subscriptions: list[_SubscriptionEntry] = field(default_factory=list)
    committed_nodes: set[int] = field(default_factory=set)
    committed_subscriptions: set[int] = field(default_factory=set)

    def record_node(self, node: MountedMountableNode) -> None:
        self.acquired_nodes.append(node)

    def mark_node_installed(self, node: MountedMountableNode) -> None:
        self.committed_nodes.add(id(node))

    def record_subscription(self, entry: _SubscriptionEntry) -> None:
        self.acquired_subscriptions.append(entry)

    def mark_subscription_committed(self, entry: _SubscriptionEntry) -> None:
        self.committed_subscriptions.add(id(entry))

    def rollback_uncommitted(self, engine: MountableEngine) -> None:
        errors: list[Exception] = []
        for entry in reversed(self.acquired_subscriptions):
            if id(entry) not in self.committed_subscriptions:
                try:
                    entry.deactivate_and_unsubscribe()
                except Exception as exc:
                    errors.append(exc)
        for node in reversed(self.acquired_nodes):
            if id(node) not in self.committed_nodes:
                try:
                    engine.unmount(node)
                except Exception as exc:
                    errors.append(exc)
        self.acquired_subscriptions.clear()
        self.acquired_nodes.clear()
        if errors:
            # Best-effort unwind while preserving the original raising cause.
            pass


# ---------------------------------------------------------------------------
# Emission & Fiber Nodes
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class _ComponentEmit:
    direct_fn: Callable[..., Any]
    public_name: str
    args: tuple[Any, ...]
    kwargs: dict[str, Any]
    site_id: int
    key_path: KeyPath
    mount_selectors: tuple[SlotSelector, ...] | None
    providers: dict[AppContextKey[Any], _ContextProvider]
    is_classmethod_owner: Any = None


@dataclass(slots=True)
class _NativeEmit:
    kind: str
    props: dict[str, Any]
    children: list[_EmitItem]
    site_id: int
    key_path: KeyPath
    mount_selectors: tuple[SlotSelector, ...] | None


@dataclass(slots=True)
class _MountAdvertEmit:
    advertisement: PyrolyzeMountAdvertisement
    site_id: int
    key_path: KeyPath


_EmitItem = _ComponentEmit | _NativeEmit | _MountAdvertEmit


@dataclass(slots=True, eq=False)
class _NativeFiber:
    kind: str
    mounted: MountedMountableNode
    site_id: int
    key_path: KeyPath
    occurrence: int
    mount_selectors: tuple[SlotSelector, ...] | None
    parent_native: _NativeFiber | None
    child_fibers: list[_ChildFiber] = field(default_factory=list)
    has_value_props: bool = False
    subtree_has_value_props: bool = False


@dataclass(slots=True, eq=False)
class _AdvertFiber:
    advertisement: PyrolyzeMountAdvertisement
    site_id: int
    key_path: KeyPath
    occurrence: int


@dataclass(slots=True, eq=False)
class _ComponentFiber:
    direct_fn: Callable[..., Any]
    public_name: str
    args: tuple[Any, ...]
    kwargs: dict[str, Any]
    site_id: int
    key_path: KeyPath
    occurrence: int
    depth: int
    mount_selectors: tuple[SlotSelector, ...] | None
    providers: dict[AppContextKey[Any], _ContextProvider]
    parent_native: _NativeFiber | None
    is_classmethod_owner: Any = None
    hooks: dict[HookKey, Any] = field(default_factory=dict)
    slot_locals: dict[SlotLocalKey, dict[str, Any]] = field(default_factory=dict)
    effects: dict[HookKey, _EffectEntry] = field(default_factory=dict)
    context_providers: dict[SlotLocalKey, _ContextProvider] = field(default_factory=dict)
    subscribed_providers: set[_ContextProvider] = field(default_factory=set)
    child_fibers: list[_ChildFiber] = field(default_factory=list)
    subtree_has_value_props: bool = False
    dirty: bool = True
    unmounted: bool = False


_ChildFiber = _ComponentFiber | _NativeFiber | _AdvertFiber


# ---------------------------------------------------------------------------
# Execution Frame & SlotRuntimeContext Adapter
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class _DirectExecutionFrame:
    runtime: DirectRenderContext
    fiber: _ComponentFiber
    emit_stack: list[list[_EmitItem]]
    key_stack: list[tuple[int, Any]] = field(default_factory=list)
    mount_stack: list[tuple[SlotSelector, ...] | None] = field(default_factory=list)
    provider_stack: list[tuple[AppContextKey[Any], _ContextProvider]] = field(default_factory=list)
    attempt: _AttemptResourceLog = field(default_factory=_AttemptResourceLog)
    # Per-body staged mutations (committed only after component body returns cleanly)
    staged_hooks: dict[HookKey, Any] = field(default_factory=dict)
    staged_slot_locals: dict[SlotLocalKey, dict[str, Any]] = field(default_factory=dict)
    staged_effects: dict[HookKey, _EffectEntry] = field(default_factory=dict)
    staged_providers: dict[SlotLocalKey, _ContextProvider] = field(default_factory=dict)
    staged_provider_updates: list[tuple[_ContextProvider, Any]] = field(default_factory=list)
    tentative_subscriptions: list[_SubscriptionEntry] = field(default_factory=list)
    replaced_subscriptions: list[_SubscriptionEntry] = field(default_factory=list)
    visited_hook_keys: set[HookKey] = field(default_factory=set)
    visited_slot_local_keys: set[SlotLocalKey] = field(default_factory=set)
    visited_effect_keys: set[HookKey] = field(default_factory=set)
    visited_provider_keys: set[SlotLocalKey] = field(default_factory=set)
    read_providers: set[_ContextProvider] = field(default_factory=set)
    committed: bool = False

    def current_key_path(self) -> KeyPath:
        return tuple(self.key_stack) if self.key_stack else ()

    def current_mount_selectors(self) -> tuple[SlotSelector, ...] | None:
        return self.mount_stack[-1] if self.mount_stack else None

    def current_providers_map(self) -> dict[AppContextKey[Any], _ContextProvider]:
        if not self.provider_stack:
            return self.fiber.providers
        merged = dict(self.fiber.providers)
        for key, provider in self.provider_stack:
            merged[key] = provider
        return merged

    def resolve_provider(self, key: AppContextKey[Any]) -> _ContextProvider | None:
        for pkey, provider in reversed(self.provider_stack):
            if pkey is key:
                return provider
        return self.fiber.providers.get(key)

    def get_slot_locals_for_read(self, slot_key: SlotLocalKey) -> dict[str, Any]:
        staged = self.staged_slot_locals.get(slot_key)
        if staged is not None:
            return staged
        existing = self.fiber.slot_locals.get(slot_key)
        copy_map = dict(existing) if existing is not None else {}
        self.staged_slot_locals[slot_key] = copy_map
        return copy_map


@dataclass(slots=True)
class _DirectSlotProxy:
    slot_id: Any
    _runtime_locals: dict[str, Any]
    invoke_dirty: bool = False


class _DirectSlotContext:
    """Lightweight ``SlotRuntimeContext`` implementation for Direct Mode."""

    __slots__ = ("_frame", "_site_id", "_key_path", "_slot_key", "slot", "_inner_ordinal", "_fiber", "_runtime")

    def __init__(self, frame: _DirectExecutionFrame, site_id: int) -> None:
        key_path = frame.current_key_path()
        slot_key = (site_id, key_path)
        self._frame = frame
        self._site_id = site_id
        self._key_path = key_path
        self._slot_key = slot_key
        self._fiber = frame.fiber
        self._runtime = frame.runtime
        self._inner_ordinal = 0
        self.slot = _DirectSlotProxy(slot_id=slot_key, _runtime_locals=None)  # type: ignore[arg-type]

    def _ensure_staged_locals(self) -> dict[str, Any]:
        staged = self.slot._runtime_locals
        if staged is None:
            self._frame.visited_slot_local_keys.add(self._slot_key)
            staged = self._frame.get_slot_locals_for_read(self._slot_key)
            self.slot._runtime_locals = staged
        return staged

    def _live_locals(self) -> dict[str, Any]:
        # During body execution, mutate only the staged dict so a raising body
        # leaves fiber.slot_locals intact. After commit, closures (such as
        # use_state setters built inside custom hooks like use_toggle) read and
        # write the fiber's committed locals dict.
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
        self._runtime._schedule_dirty(self._fiber)

    def stable_local_id(self, key: str) -> tuple[Any, str]:
        return (self._slot_key, key)

    def get_app_context(self, key: AppContextKey[Any]) -> Any:
        return self._runtime.app_context_store.get(key)

    def has_app_context(self, key: AppContextKey[Any]) -> bool:
        return self._runtime.app_context_store.has(key)

    def get_authored_app_context(self, key: AppContextKey[Any]) -> Any:
        provider = self._frame.resolve_provider(key)
        if provider is None:
            raise LookupError(f"no authored app context for key {key.debug_name!r}")
        self._frame.read_providers.add(provider)
        return provider.value

    def has_authored_app_context(self, key: AppContextKey[Any]) -> bool:
        provider = self._frame.resolve_provider(key)
        if provider is not None:
            self._frame.read_providers.add(provider)
            return True
        return False

    def authored_app_context_ref(self, key: AppContextKey[Any]) -> ExternalStoreRef[Any]:
        provider = self._frame.resolve_provider(key)
        if provider is None:
            raise LookupError(f"no authored app context for key {key.debug_name!r}")
        self._frame.read_providers.add(provider)
        # Provider subscriber invalidation already marks this fiber dirty on value change.
        return ExternalStoreRef(
            identity=provider,
            subscribe=lambda _listener: (lambda: None),
            get=lambda: provider.value,
        )

    def current_slot_id(self) -> Any:
        return self._slot_key


# ---------------------------------------------------------------------------
# Context Managers & Transformed Call Helpers
# ---------------------------------------------------------------------------


class _DirectNativeContainerContext:
    __slots__ = ("_frame", "_item")

    def __init__(self, frame: _DirectExecutionFrame, item: _NativeEmit) -> None:
        self._frame = frame
        self._item = item

    def __enter__(self) -> _DirectNativeContainerContext:
        self._frame.emit_stack.append(self._item.children)
        self._frame.mount_stack.append(None)
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self._frame.mount_stack.pop()
        self._frame.emit_stack.pop()


class _DirectMountContext:
    __slots__ = ("_frame", "_selectors")

    def __init__(self, frame: _DirectExecutionFrame, selectors: tuple[SlotSelector, ...]) -> None:
        self._frame = frame
        self._selectors = selectors

    def __enter__(self) -> _DirectMountContext:
        self._frame.mount_stack.append(self._selectors)
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self._frame.mount_stack.pop()


class _DirectOverrideContext:
    __slots__ = ("_frame", "_provider")

    def __init__(self, frame: _DirectExecutionFrame, provider: _ContextProvider) -> None:
        self._frame = frame
        self._provider = provider

    def __enter__(self) -> _DirectOverrideContext:
        self._frame.provider_stack.append((self._provider.key, self._provider))
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self._frame.provider_stack.pop()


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


def _bind_external_store(
    frame: _DirectExecutionFrame,
    site_id: int,
    ref: ExternalStoreRef[Any],
) -> Any:
    key_path = frame.current_key_path()
    hook_key: HookKey = (site_id, key_path, 0)
    frame.visited_hook_keys.add(hook_key)
    existing = frame.staged_hooks.get(hook_key)
    if existing is None:
        existing = frame.fiber.hooks.get(hook_key)
    if isinstance(existing, _SubscriptionEntry) and existing.identity is ref.identity and existing.active:
        frame.staged_hooks[hook_key] = existing
        return ref.get()

    fiber = frame.fiber
    runtime = frame.runtime

    def on_change() -> None:
        if runtime._closed or fiber.unmounted or not entry.active:
            return
        if runtime.post_if_off_render_thread(on_change):
            return
        if runtime._closed or fiber.unmounted or not entry.active:
            return
        if fiber.hooks.get(hook_key) is not entry:
            return
        runtime._schedule_dirty(fiber)

    entry = _SubscriptionEntry(identity=ref.identity, unsubscribe=lambda: None, active=True)
    entry.unsubscribe = ref.subscribe(on_change)
    frame.tentative_subscriptions.append(entry)
    frame.attempt.record_subscription(entry)
    if isinstance(existing, _SubscriptionEntry) and existing.active:
        frame.replaced_subscriptions.append(existing)
    frame.staged_hooks[hook_key] = entry
    return ref.get()


def _bind_effect_request(
    frame: _DirectExecutionFrame,
    site_id: int,
    req: UseEffectRequest,
) -> None:
    key_path = frame.current_key_path()
    hook_key: HookKey = (site_id, key_path, 0)
    frame.visited_effect_keys.add(hook_key)
    existing = frame.fiber.effects.get(hook_key)
    if existing is None:
        entry = _EffectEntry(effect_fn=req.effect_fn, deps=req.deps, cleanup=None, needs_run=True)
    else:
        needs_run = req.deps is None or existing.deps is None or values_changed(existing.deps, req.deps)
        entry = _EffectEntry(
            effect_fn=req.effect_fn,
            deps=req.deps,
            cleanup=existing.cleanup,
            needs_run=needs_run,
        )
    frame.staged_effects[hook_key] = entry


def _handle_direct_result(
    frame: _DirectExecutionFrame,
    site_id: int,
    result: Any,
) -> Any:
    if result is None:
        return None
    if isinstance(result, ExternalStoreRef):
        return _bind_external_store(frame, site_id, result)
    if isinstance(result, UseEffectRequest):
        _bind_effect_request(frame, site_id, result)
        return None
    if isinstance(result, PyrolyzeMountAdvertisementRequest):
        key_path = frame.current_key_path()
        advert = PyrolyzeMountAdvertisement(
            key=result.key,
            selectors=result.selectors,
            default=result.default,
            source_slot_id=(site_id, key_path),
        )
        frame.emit_stack[-1].append(
            _MountAdvertEmit(advertisement=advert, site_id=site_id, key_path=key_path)
        )
        return advert
    return result


def direct_call(
    frame: _DirectExecutionFrame,
    site_id: int,
    callee: Any,
    *args: Any,
    **kwargs: Any,
) -> Any:
    """Universal Direct Mode call helper emitted by ``direct_lower.py``."""
    # Unwrap component(...) / slotted(...) intrinsic casts if present.
    if getattr(callee, "_pyrolyze_intrinsic_cast", False):
        callee, args, kwargs = _resolve_intrinsic_cast_call(callee, args, kwargs)
        if callee is None:
            return None

    # Fast path 1: built-in use_state(initial) directly in a component body.
    if callee is _get_builtin_use_state() and not kwargs and len(args) == 1:
        key_path = frame.current_key_path()
        hook_key: HookKey = (site_id, key_path, 0)
        frame.visited_hook_keys.add(hook_key)
        existing = frame.staged_hooks.get(hook_key)
        if existing is None:
            existing = frame.fiber.hooks.get(hook_key)
        if existing is None:
            existing = _StateHook(value=args[0], fiber=frame.fiber, runtime=frame.runtime)
        frame.staged_hooks[hook_key] = existing
        return existing.value, existing.setter

    # Fast path 2: generated catalog widget (e.g., Qt.CQLabel("hello")).
    raw_fn = getattr(callee, "__func__", callee)
    widget_desc = getattr(raw_fn, "_pyrolyze_direct_widget", None)
    if widget_desc is not None:
        props = _build_sparse_widget_props(widget_desc, args, kwargs)
        frame.emit_stack[-1].append(
            _NativeEmit(
                kind=widget_desc.kind,
                props=props,
                children=[],
                site_id=site_id,
                key_path=frame.current_key_path(),
                mount_selectors=frame.current_mount_selectors(),
            )
        )
        return None

    # Fast path 3: compiled @pyrolyze child component.
    meta = getattr(callee, "_pyrolyze_meta", None)
    if isinstance(meta, ComponentMetadata):
        direct_fn = meta.direct_func
        if direct_fn is None:
            raise RuntimeError(
                f"component {meta.name!r} was not compiled for DirectRuntimeMode"
            )
        cm_owner = getattr(callee, "__self__", None)
        frame.emit_stack[-1].append(
            _ComponentEmit(
                direct_fn=direct_fn,
                public_name=meta.name,
                args=args,
                kwargs=kwargs,
                site_id=site_id,
                key_path=frame.current_key_path(),
                mount_selectors=frame.current_mount_selectors(),
                providers=frame.current_providers_map(),
                is_classmethod_owner=cm_owner,
            )
        )
        return None

    # General path: check annotation-based SlotRuntimeContext injection (cached per callable).
    param_name = runtime_context_param_name(
        callee,
        cache_attr_name=_CTX_PARAM_CACHE_ATTR,
        runtime_context_annotation=SlotRuntimeContext,
    )
    if param_name is not None and param_name not in kwargs:
        call_kwargs = dict(kwargs)
        call_kwargs[param_name] = _DirectSlotContext(frame, site_id)
        result = callee(*args, **call_kwargs)
    else:
        result = callee(*args, **kwargs)
    return _handle_direct_result(frame, site_id, result)


def direct_with(
    frame: _DirectExecutionFrame,
    site_id: int,
    callee: Any,
    *args: Any,
    **kwargs: Any,
) -> Any:
    """Universal Direct Mode ``with`` header helper emitted by ``direct_lower.py``."""
    # 1. mount(*selectors)
    if callee is _mount_fn:
        if kwargs:
            raise TypeError("mount() does not accept keyword arguments")
        selectors = validate_mount_selectors(*args)
        return _DirectMountContext(frame, selectors)

    # 2. app_context_override[KEY](value)
    override_key = getattr(callee, "_pyrolyze_override_key", _NO_ATTR)
    if override_key is not _NO_ATTR:
        if len(args) != 1 or kwargs:
            raise TypeError("app_context_override[key](value) expects exactly one value")
        next_val = args[0]
        prov_key: SlotLocalKey = (site_id, frame.current_key_path())
        frame.visited_provider_keys.add(prov_key)
        existing = frame.fiber.context_providers.get(prov_key)
        if existing is not None and existing.key is override_key:
            provider = existing
            if values_changed(provider.value, next_val):
                # Stage update until fiber body completes (or expose new value to body reads).
                frame.staged_provider_updates.append((provider, next_val))
                provider.value = next_val
        else:
            provider = _ContextProvider(key=override_key, value=next_val)
        frame.staged_providers[prov_key] = provider
        return _DirectOverrideContext(frame, provider)

    # 3. Generated catalog container widget (e.g., with Qt.CQVBoxLayout(...):)
    raw_fn = getattr(callee, "__func__", callee)
    widget_desc = getattr(raw_fn, "_pyrolyze_direct_widget", None)
    if widget_desc is not None:
        props = _build_sparse_widget_props(widget_desc, args, kwargs)
        item = _NativeEmit(
            kind=widget_desc.kind,
            props=props,
            children=[],
            site_id=site_id,
            key_path=frame.current_key_path(),
            mount_selectors=frame.current_mount_selectors(),
        )
        frame.emit_stack[-1].append(item)
        return _DirectNativeContainerContext(frame, item)

    # 4. Plain Python context manager (e.g., contextlib.suppress(...))
    return callee(*args, **kwargs)


def direct_call_native(
    frame: _DirectExecutionFrame,
    site_id: int,
    factory: Callable[..., UIElement | None],
    *args: Any,
    **kwargs: Any,
) -> None:
    """Direct Mode lowering for ``call_native(factory)(*args, **kwargs)``."""
    el = factory(*args, **kwargs)
    if el is None:
        return None
    if not isinstance(el, UIElement):
        raise TypeError(f"call_native() factory must return UIElement or None; got {type(el).__name__}")
    frame.emit_stack[-1].append(
        _NativeEmit(
            kind=el.kind,
            props={k: v for k, v in el.props.items() if v is not MISSING},
            children=[],
            site_id=site_id,
            key_path=frame.current_key_path(),
            mount_selectors=frame.current_mount_selectors(),
        )
    )
    return None


def direct_native_container(
    frame: _DirectExecutionFrame,
    site_id: int,
    factory: Callable[..., UIElement | None],
    *args: Any,
    **kwargs: Any,
) -> _DirectNativeContainerContext:
    """Direct Mode lowering for ``with call_native(factory)(*args, **kwargs):``."""
    el = factory(*args, **kwargs)
    if not isinstance(el, UIElement):
        raise TypeError(
            f"with call_native() factory must return UIElement; got {type(el).__name__}"
        )
    item = _NativeEmit(
        kind=el.kind,
        props={k: v for k, v in el.props.items() if v is not MISSING},
        children=[],
        site_id=site_id,
        key_path=frame.current_key_path(),
        mount_selectors=frame.current_mount_selectors(),
    )
    frame.emit_stack[-1].append(item)
    return _DirectNativeContainerContext(frame, item)


def direct_keyed(
    frame: _DirectExecutionFrame,
    loop_site: int,
    items: Any,
    key_fn: Callable[[Any], Any],
) -> Iterator[Any]:
    """Direct Mode keyed loop with per-loop duplicate key rejection."""
    seen: set[Any] = set()
    for item in items:
        key_val = key_fn(item)
        if key_val in seen:
            raise DuplicateKeyError(f"duplicate key {key_val!r} in keyed loop")
        seen.add(key_val)
        frame.key_stack.append((loop_site, key_val))
        try:
            yield item
        finally:
            frame.key_stack.pop()


# ---------------------------------------------------------------------------
# DirectRenderContext
# ---------------------------------------------------------------------------


class DirectRenderContext:
    """Single-root Direct Mode render context backed by ``MountableEngine``."""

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
        if not isinstance(meta, ComponentMetadata) or meta.direct_func is None:
            raise RuntimeError(
                f"component {getattr(component, '__name__', repr(component))} "
                "was not compiled for DirectRuntimeMode"
            )
        cm_owner = getattr(component, "__self__", None)
        self._render_thread_id = get_ident()
        self._active_operation_depth += 1
        attempt = _AttemptResourceLog()
        root = _ComponentFiber(
            direct_fn=meta.direct_func,
            public_name=meta.name,
            args=args,
            kwargs=kwargs,
            site_id=0,
            key_path=(),
            occurrence=0,
            depth=0,
            mount_selectors=None,
            providers={},
            parent_native=None,
            is_classmethod_owner=cm_owner,
        )
        try:
            self._render_component_fiber(root, attempt=attempt, is_initial=True)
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
            # Drain dirty fibers in ascending depth order; provider updates may
            # enqueue deeper subscribers into self._dirty_fibers mid-flush.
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
                        self._render_component_fiber(fiber, attempt=attempt, is_initial=False)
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
                # Unexpected failure during native mutation/attachment/remount -> retire root cleanly.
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
            # Deferred until outermost mount/flush unwinds.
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
        attempt: _AttemptResourceLog,
        is_initial: bool,
    ) -> bool:
        """Render ``fiber``. Returns ``True`` if its emitted native roots/adverts changed."""
        emitted: list[_EmitItem] = []
        frame = _DirectExecutionFrame(
            runtime=self,
            fiber=fiber,
            emit_stack=[emitted],
            attempt=attempt,
        )
        # Keep previous provider values so we can restore if body raises.
        prev_provider_values: dict[int, tuple[_ContextProvider, Any]] = {
            id(p): (p, p.value) for p in fiber.context_providers.values()
        }
        try:
            if fiber.is_classmethod_owner is not None:
                fiber.direct_fn(fiber.is_classmethod_owner, frame, *fiber.args, **fiber.kwargs)
            else:
                fiber.direct_fn(frame, *fiber.args, **fiber.kwargs)
        except Exception as exc:
            # Unwind ONLY tentative resources acquired inside this failed body call.
            for sub in frame.tentative_subscriptions:
                sub.deactivate_and_unsubscribe()
                attempt.mark_subscription_committed(sub)
            for prov, old_val in prev_provider_values.values():
                prov.value = old_val
            if is_initial:
                raise
            # Update failure before mutating hooks/children/widgets: keep old UI live.
            fiber.dirty = False
            raise _BodyExecutionError(exc) from exc

        # Body succeeded: commit staged hooks, slot locals, effects, and provider subscriptions.
        fiber.dirty = False
        for old_sub in frame.replaced_subscriptions:
            old_sub.deactivate_and_unsubscribe()
        for new_sub in frame.tentative_subscriptions:
            attempt.mark_subscription_committed(new_sub)

        # Retire unvisited hook keys (e.g., removed conditional/keyed-loop hooks).
        for hk in list(fiber.hooks):
            if hk not in frame.visited_hook_keys:
                old_val = fiber.hooks.pop(hk)
                if isinstance(old_val, _SubscriptionEntry):
                    old_val.deactivate_and_unsubscribe()
        fiber.hooks.update(frame.staged_hooks)

        for slk in list(fiber.slot_locals):
            if slk not in frame.visited_slot_local_keys:
                fiber.slot_locals.pop(slk, None)
        fiber.slot_locals.update(frame.staged_slot_locals)
        frame.committed = True

        # Retire unvisited effects; stage remaining effects for post-patch execution.
        for ek in list(fiber.effects):
            if ek not in frame.visited_effect_keys:
                old_eff = fiber.effects.pop(ek)
                if old_eff.cleanup is not None:
                    old_eff.cleanup()
        fiber.effects.update(frame.staged_effects)
        if any(e.needs_run for e in fiber.effects.values()):
            self._pending_effect_fibers.append(fiber)

        # Sync context-provider subscriptions read by this fiber.
        for old_prov in list(fiber.subscribed_providers):
            if old_prov not in frame.read_providers:
                old_prov.subscribers.discard(fiber)
                fiber.subscribed_providers.discard(old_prov)
        for new_prov in frame.read_providers:
            new_prov.subscribers.add(fiber)
            fiber.subscribed_providers.add(new_prov)

        # Commit context providers owned by this fiber & notify subscribers on value change.
        for pk in list(fiber.context_providers):
            if pk not in frame.visited_provider_keys:
                removed_prov = fiber.context_providers.pop(pk)
                removed_prov.active = False
                for sub in list(removed_prov.subscribers):
                    if not sub.unmounted:
                        sub.dirty = True
                        self._dirty_fibers.add(sub)
                removed_prov.subscribers.clear()
        fiber.context_providers.update(frame.staged_providers)
        for updated_prov, _new_val in frame.staged_provider_updates:
            for sub in list(updated_prov.subscribers):
                if not sub.unmounted:
                    sub.dirty = True
                    self._dirty_fibers.add(sub)

        prev_root_snapshot = (
            self._collect_native_entries(fiber.child_fibers, fiber.mount_selectors)
            if not is_initial and fiber.parent_native is not None
            else None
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
        owner: _ComponentFiber | _NativeFiber,
        emitted: list[_EmitItem],
        *,
        parent_native: _NativeFiber | None,
        attempt: _AttemptResourceLog,
        is_initial: bool,
    ) -> bool:
        old_children = owner.child_fibers
        next_depth = owner.depth + 1 if isinstance(owner, _ComponentFiber) else 1

        # Ultra-fast path: single-child match (leaf component -> QLabel, etc.).
        if len(emitted) == 1 and len(old_children) == 1:
            item = emitted[0]
            existing = old_children[0]
            if (
                isinstance(item, _NativeEmit)
                and isinstance(existing, _NativeFiber)
                and existing.site_id == item.site_id
                and existing.key_path == item.key_path
            ):
                remounted = self._update_native_fiber(existing, item, attempt=attempt)
                sel_changed = existing.mount_selectors != item.mount_selectors
                existing.mount_selectors = item.mount_selectors
                return remounted or sel_changed
            if (
                isinstance(item, _ComponentEmit)
                and isinstance(existing, _ComponentFiber)
                and existing.direct_fn is item.direct_fn
                and existing.site_id == item.site_id
                and existing.key_path == item.key_path
            ):
                sel_changed = existing.mount_selectors != item.mount_selectors
                existing.mount_selectors = item.mount_selectors
                existing.providers = item.providers
                child_struct = self._update_component_fiber(existing, item, attempt=attempt)
                return child_struct or sel_changed

        # Initial mount fast path (no previous children).
        if not old_children:
            new_children: list[_ChildFiber] = []
            occ_counts: dict[tuple[Any, int, KeyPath], int] = {}
            for item in emitted:
                occ_key = (_emit_discriminator(item), item.site_id, item.key_path)
                occ = occ_counts.get(occ_key, 0)
                occ_counts[occ_key] = occ + 1
                new_children.append(
                    self._mount_emitted_item(
                        item,
                        occurrence=occ,
                        depth=next_depth,
                        parent_native=parent_native,
                        attempt=attempt,
                        is_initial=is_initial,
                    )
                )
            owner.child_fibers = new_children
            if isinstance(owner, _NativeFiber) and new_children:
                self._sync_native_parent(owner)
            return bool(new_children)

        # General keyed + site_id + occurrence matching.
        old_map: dict[tuple[Any, int, KeyPath, int], _ChildFiber] = {}
        for ch in old_children:
            old_map[(_fiber_discriminator(ch), ch.site_id, ch.key_path, ch.occurrence)] = ch

        occ_counts = {}
        reused: set[int] = set()
        next_children: list[_ChildFiber] = []
        structure_changed = len(emitted) != len(old_children)

        for idx, item in enumerate(emitted):
            disc = _emit_discriminator(item)
            occ_key = (disc, item.site_id, item.key_path)
            occ = occ_counts.get(occ_key, 0)
            occ_counts[occ_key] = occ + 1
            matched = old_map.get((disc, item.site_id, item.key_path, occ))
            if matched is not None and id(matched) not in reused:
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
                else:
                    assert isinstance(item, _MountAdvertEmit) and isinstance(matched, _AdvertFiber)
                    if matched.advertisement != item.advertisement:
                        structure_changed = True
                        matched.advertisement = item.advertisement
                next_children.append(matched)
            else:
                structure_changed = True
                next_children.append(
                    self._mount_emitted_item(
                        item,
                        occurrence=occ,
                        depth=next_depth,
                        parent_native=parent_native,
                        attempt=attempt,
                        is_initial=False,
                    )
                )

        # Unmount removed children (parent-first subscriptions/effects + native unmount).
        removed = [ch for ch in old_children if id(ch) not in reused]
        for ch in removed:
            structure_changed = True
            self._unmount_child_fiber(ch)

        owner.child_fibers = next_children
        if isinstance(owner, _NativeFiber) and structure_changed:
            self._sync_native_parent(owner)
        return structure_changed

    def _mount_emitted_item(
        self,
        item: _EmitItem,
        *,
        occurrence: int,
        depth: int,
        parent_native: _NativeFiber | None,
        attempt: _AttemptResourceLog,
        is_initial: bool,
    ) -> _ChildFiber:
        if isinstance(item, _ComponentEmit):
            cf = _ComponentFiber(
                direct_fn=item.direct_fn,
                public_name=item.public_name,
                args=item.args,
                kwargs=item.kwargs,
                site_id=item.site_id,
                key_path=item.key_path,
                occurrence=occurrence,
                depth=depth,
                mount_selectors=item.mount_selectors,
                providers=item.providers,
                parent_native=parent_native,
                is_classmethod_owner=item.is_classmethod_owner,
            )
            self._render_component_fiber(cf, attempt=attempt, is_initial=True)
            return cf
        if isinstance(item, _MountAdvertEmit):
            return _AdvertFiber(
                advertisement=item.advertisement,
                site_id=item.site_id,
                key_path=item.key_path,
                occurrence=occurrence,
            )
        # Native widget creation via MountableEngine adapter seam.
        slot_id = (item.site_id, item.key_path, occurrence)
        parent_obj = None if parent_native is None else parent_native.mounted.mountable
        mp = None
        if parent_native is not None and item.mount_selectors is None:
            try:
                mp = self.engine._default_mount_point_for_child(
                    parent_native.mounted.spec, self.engine._spec_for(item.kind)
                )
            except Exception:
                mp = None
        mounted = self.engine.direct_create_node(
            item.kind,
            item.props,
            slot_id=slot_id,
            call_site_id=item.site_id,
            parent=parent_obj,
            mount_point=mp,
            fire_on_mount=False,
        )
        attempt.record_node(mounted)
        has_vp = self._node_has_value_props(mounted)
        nf = _NativeFiber(
            kind=item.kind,
            mounted=mounted,
            site_id=item.site_id,
            key_path=item.key_path,
            occurrence=occurrence,
            mount_selectors=item.mount_selectors,
            parent_native=parent_native,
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
            and values_equal(fiber.args, item.args)
            and values_equal(fiber.kwargs, item.kwargs)
        ):
            self._reassert_fiber_value_props(fiber)
            return False
        fiber.args = item.args
        fiber.kwargs = item.kwargs
        return self._render_component_fiber(fiber, attempt=attempt, is_initial=False)

    def _update_native_fiber(
        self,
        nf: _NativeFiber,
        item: _NativeEmit,
        *,
        attempt: _AttemptResourceLog,
    ) -> bool:
        needs_remount = self.engine.direct_patch_props(nf.mounted, item.kind, item.props)
        if needs_remount:
            # Remount in place with deferred disposal; sync parent or root presentation!
            nf.kind = item.kind
            parent_nf = nf.parent_native
            parent_obj = None if parent_nf is None else parent_nf.mounted.mountable
            mp = None
            if parent_nf is not None and nf.mount_selectors is None:
                try:
                    mp = self.engine._default_mount_point_for_child(
                        parent_nf.mounted.spec, self.engine._spec_for(item.kind)
                    )
                except Exception:
                    mp = None

            def after_swap(replaced_node: MountedMountableNode) -> None:
                if item.children or nf.child_fibers:
                    # Old children were disposed by _replace_node_mountable; remount children cleanly.
                    for ch in nf.child_fibers:
                        self._unmount_fiber_subscriptions_and_effects(ch)
                    nf.child_fibers = []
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
        for name in node.effective_props:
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
        elif isinstance(fiber, _ComponentFiber):
            if not fiber.subtree_has_value_props:
                return
            for ch in fiber.child_fibers:
                self._reassert_fiber_value_props(ch)

    def _unmount_child_fiber(self, ch: _ChildFiber) -> None:
        self._unmount_fiber_subscriptions_and_effects(ch)
        if isinstance(ch, _NativeFiber):
            self.engine.unmount(ch.mounted)
        elif isinstance(ch, _ComponentFiber):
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
                if isinstance(val, _SubscriptionEntry):
                    try:
                        val.deactivate_and_unsubscribe()
                    except Exception as exc:
                        errors.append(exc)
            node.hooks.clear()
            node.slot_locals.clear()
        elif isinstance(node, _NativeFiber):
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


def _any_child_has_value_props(children: list[_ChildFiber]) -> bool:
    for ch in children:
        if isinstance(ch, (_NativeFiber, _ComponentFiber)) and ch.subtree_has_value_props:
            return True
    return False


def _emit_discriminator(item: _EmitItem) -> Any:
    if isinstance(item, _ComponentEmit):
        return item.direct_fn
    if isinstance(item, _NativeEmit):
        return ("native", item.kind)
    return ("advert", item.advertisement.key)


def _fiber_discriminator(ch: _ChildFiber) -> Any:
    if isinstance(ch, _ComponentFiber):
        return ch.direct_fn
    if isinstance(ch, _NativeFiber):
        return ("native", ch.kind)
    return ("advert", ch.advertisement.key)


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


__all__ = [
    "DirectRenderContext",
    "direct_call",
    "direct_call_native",
    "direct_keyed",
    "direct_native_container",
    "direct_with",
]
